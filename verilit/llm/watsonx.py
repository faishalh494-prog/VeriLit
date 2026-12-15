"""
VeriLit — verilit/llm/watsonx.py

IBM watsonx.ai Runtime client for Granite model invocation.

Authentication:
  IBM Cloud IAM: POST https://iam.cloud.ibm.com/identity/token
  with form-encoded body: grant_type=urn:ibm:params:oauth:grant-type:apikey&apikey=<key>
  → access_token used as Bearer token for the watsonx.ai REST API.

Text Chat endpoint (non-deployed foundation model):
  POST {WATSONX_URL}/ml/v1/text/chat?version={WATSONX_API_VERSION}
  Body: { "model_id": str, "project_id": str, "messages": [...], "max_completion_tokens": int }
  Auth: Authorization: Bearer <iam_access_token>

Request message format:
  [{"role": "system", "content": str}, {"role": "user", "content": str}]

Response structure:
  {
    "id": str,
    "model_id": str,
    "choices": [{"index": 0, "message": {"role": "assistant", "content": str},
                 "finish_reason": str}],
    "usage": {"prompt_tokens": int, "completion_tokens": int, "total_tokens": int}
  }

Ref: IBM watsonx.ai documentation — "Adding generative chat function to your
applications with the chat API" (version 2025-10-25 used in Granite 4.0 examples).

Design:
  - No SDK dependency; uses `requests` (already in requirements.txt).
  - Lazy initialization: importing this module makes no network calls.
  - One retry on eligible transient failures (HTTP 429, 500, 502, 503, 504,
    network errors). No retry on 400, 401, 403 or other client errors.
  - Bounded request timeouts (IAM: 15s, inference: 30s).
  - Bearer tokens and API keys are never logged or included in exception text.
  - All credential material is sourced from Config; no defaults here.
"""

from __future__ import annotations

import logging
import time
import json
from dataclasses import dataclass
from typing import Any, Optional

import requests

from verilit.security.redact import redact_bearer, redact_text

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

_IAM_TOKEN_URL = "https://iam.cloud.ibm.com/identity/token"
_IAM_GRANT_TYPE = "urn:ibm:params:oauth:grant-type:apikey"
_IAM_TIMEOUT = 15          # seconds
_INFERENCE_TIMEOUT = 30    # seconds
_MAX_COMPLETION_TOKENS = 512  # max_completion_tokens for the chat endpoint
_TEMPERATURE = 0              # Deterministic generation for structured output

# API version confirmed in IBM watsonx.ai documentation for /ml/v1/text/chat.
# 2025-10-25 is used in the official Granite 4.0 / reasoning-model examples.
_CHAT_API_VERSION = "2025-10-25"

# HTTP status codes eligible for a single retry.
_RETRYABLE_STATUS = frozenset({429, 500, 502, 503, 504})


# ---------------------------------------------------------------------------
# Typed response
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class GraniteResponse:
    """Normalised response from a single Granite chat call."""

    generated_text: str
    model_id: str
    input_token_count: Optional[int]
    generated_token_count: Optional[int]
    stop_reason: str
    total_token_count: Optional[int] = None
    tool_calls: Optional[list[dict[str, Any]]] = None


# ---------------------------------------------------------------------------
# Typed exceptions
# ---------------------------------------------------------------------------

class WatsonxError(Exception):
    """Base class for all watsonx client errors."""


class WatsonxAuthError(WatsonxError):
    """IAM authentication failure. Never retry."""


class WatsonxRequestError(WatsonxError):
    """Non-retryable client error (e.g. HTTP 400, 403, invalid request)."""


class WatsonxTransientError(WatsonxError):
    """Transient provider/network error. Caller may retry once."""


class WatsonxResponseError(WatsonxError):
    """Unexpected or malformed response from the provider."""


# ---------------------------------------------------------------------------
# IAM token exchange
# ---------------------------------------------------------------------------

def _fetch_iam_token(api_key: str, timeout: int = _IAM_TIMEOUT) -> str:
    """
    Exchange an IBM Cloud API key for a short-lived IAM Bearer token.

    Raises WatsonxAuthError on HTTP 400/401/403.
    Raises WatsonxTransientError on network or server errors.
    Never logs the api_key value or the returned token.
    """
    try:
        resp = requests.post(
            _IAM_TOKEN_URL,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            data={
                "grant_type": _IAM_GRANT_TYPE,
                "apikey": api_key,
            },
            timeout=timeout,
        )
    except requests.Timeout:
        raise WatsonxTransientError(
            "IAM token request timed out."
        ) from None
    except requests.ConnectionError:
        raise WatsonxTransientError(
            "IAM token request failed: network connection error."
        ) from None
    except requests.RequestException as exc:
        raise WatsonxTransientError(
            f"IAM token request failed: {type(exc).__name__}."
        ) from None

    if resp.status_code in (400, 401, 403):
        raise WatsonxAuthError(
            f"IAM authentication failed (HTTP {resp.status_code})."
        )
    if resp.status_code != 200:
        raise WatsonxTransientError(
            f"IAM token endpoint returned HTTP {resp.status_code}."
        )

    try:
        token: str = resp.json()["access_token"]
    except (KeyError, ValueError, TypeError) as exc:
        raise WatsonxResponseError(
            f"IAM response missing access_token: {type(exc).__name__}."
        ) from None

    if not isinstance(token, str) or not token.strip():
        raise WatsonxResponseError("IAM access_token is empty or not a string.")

    return token


# ---------------------------------------------------------------------------
# Chat inference call
# ---------------------------------------------------------------------------

def _call_chat(
    *,
    base_url: str,
    api_version: str,
    bearer_token: str,
    model_id: str,
    project_id: str,
    messages: list[dict[str, Any]],
    max_completion_tokens: int = _MAX_COMPLETION_TOKENS,
    timeout: int = _INFERENCE_TIMEOUT,
    tools: Optional[list[dict[str, Any]]] = None,
    tool_choice: Optional[str] = None,
) -> dict[str, Any]:
    """
    POST to /ml/v1/text/chat and return the parsed JSON body.

    Endpoint documented at IBM watsonx.ai — "Adding generative chat function
    to your applications with the chat API" (version 2025-10-25).

    Raises WatsonxAuthError on 401/403.
    Raises WatsonxRequestError on 400 and other non-retryable 4xx.
    Raises WatsonxTransientError on 429, 5xx and network errors.
    Raises WatsonxResponseError on non-JSON or malformed response.
    Never logs the bearer_token value.
    """
    url = f"{base_url.rstrip('/')}/ml/v1/text/chat"
    params = {"version": api_version}
    payload: dict[str, Any] = {
        "model_id": model_id,
        "project_id": project_id,
        "messages": messages,
        "max_completion_tokens": max_completion_tokens,
        "temperature": _TEMPERATURE,
    }
    if tools is not None:
        payload["tools"] = tools
    if tool_choice is not None:
        payload["tool_choice"] = tool_choice

    try:
        resp = requests.post(
            url,
            params=params,
            json=payload,
            headers={
                "Authorization": f"Bearer {bearer_token}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            timeout=timeout,
        )
    except requests.Timeout:
        raise WatsonxTransientError(
            "watsonx.ai inference request timed out."
        ) from None
    except requests.ConnectionError:
        raise WatsonxTransientError(
            "watsonx.ai inference request failed: network connection error."
        ) from None
    except requests.RequestException as exc:
        raise WatsonxTransientError(
            f"watsonx.ai inference request failed: {type(exc).__name__}."
        ) from None

    if resp.status_code in (401, 403):
        raise WatsonxAuthError(
            f"watsonx.ai authentication failed (HTTP {resp.status_code})."
        )
    if resp.status_code == 400:
        # 400 is a client error (bad model_id, bad project_id, bad params).
        # Log redacted response text; do not retry.
        safe_body = redact_text(resp.text[:300])
        logger.error(
            "watsonx.ai bad request (HTTP 400): %s", safe_body
        )
        raise WatsonxRequestError(
            "watsonx.ai returned HTTP 400 (bad request)."
        )
    if resp.status_code in _RETRYABLE_STATUS:
        raise WatsonxTransientError(
            f"watsonx.ai returned HTTP {resp.status_code}."
        )
    if not resp.ok:
        raise WatsonxRequestError(
            f"watsonx.ai returned HTTP {resp.status_code}."
        )

    try:
        return resp.json()
    except ValueError:
        raise WatsonxResponseError(
            "watsonx.ai returned a non-JSON response."
        ) from None


# ---------------------------------------------------------------------------
# Response normalisation
# ---------------------------------------------------------------------------

def _parse_chat_response(raw: dict[str, Any], model_id: str) -> GraniteResponse:
    """
    Extract the generated text and usage metrics from the chat API JSON response.

    Expected structure (documented by IBM watsonx.ai):
      {
        "choices": [{"message": {"content": str}, "finish_reason": str}],
        "usage": {"prompt_tokens": int, "completion_tokens": int}
      }

    Raises WatsonxResponseError if required fields are absent, wrong type, or empty.
    """
    try:
        choices = raw.get("choices")
        if not isinstance(choices, list) or not choices:
            raise WatsonxResponseError(
                "watsonx.ai chat response 'choices' is missing or empty."
            )
        first_choice = choices[0]
        if not isinstance(first_choice, dict):
            raise WatsonxResponseError(
                "watsonx.ai chat response choices[0] is not an object."
            )
        message = first_choice.get("message")
        if not isinstance(message, dict):
            raise WatsonxResponseError(
                "watsonx.ai chat response choices[0].message is missing or not an object."
            )
        content = message.get("content")
        raw_tool_calls = message.get("tool_calls")
        tool_calls: list[dict[str, Any]] | None = None
        if raw_tool_calls is not None:
            if not isinstance(raw_tool_calls, list):
                raise WatsonxResponseError(
                    "watsonx.ai chat response message.tool_calls is not an array."
                )
            tool_calls = []
            for call in raw_tool_calls:
                if not isinstance(call, dict):
                    raise WatsonxResponseError(
                        "watsonx.ai chat response contains a malformed tool call."
                    )
                function = call.get("function")
                if not isinstance(function, dict):
                    raise WatsonxResponseError(
                        "watsonx.ai chat response tool call is missing function metadata."
                    )
                name = function.get("name")
                arguments = function.get("arguments")
                if not isinstance(name, str) or not name.strip():
                    raise WatsonxResponseError(
                        "watsonx.ai chat response tool call name is missing."
                    )
                if not isinstance(arguments, str):
                    raise WatsonxResponseError(
                        "watsonx.ai chat response tool call arguments are malformed."
                    )
                try:
                    parsed_arguments = json.loads(arguments)
                except (TypeError, ValueError):
                    raise WatsonxResponseError(
                        "watsonx.ai chat response tool call arguments are not valid JSON."
                    ) from None
                if not isinstance(parsed_arguments, dict):
                    raise WatsonxResponseError(
                        "watsonx.ai chat response tool call arguments are not an object."
                    )
                tool_calls.append({
                    "id": call.get("id"),
                    "name": name,
                    "arguments": parsed_arguments,
                })
        if not isinstance(content, str):
            content = ""
        if not content and not tool_calls:
            raise WatsonxResponseError(
                "watsonx.ai chat response content is empty and no tool call was returned."
            )
        finish_reason: str = first_choice.get("finish_reason", "unknown")
    except WatsonxResponseError:
        raise
    except (TypeError, KeyError, IndexError) as exc:
        raise WatsonxResponseError(
            f"Unexpected watsonx.ai chat response structure: {type(exc).__name__}."
        ) from None

    usage = raw.get("usage")
    if not isinstance(usage, dict):
        input_token_count = None
        generated_token_count = None
        total_token_count = None
    else:
        prompt = usage.get("prompt_tokens")
        completion = usage.get("completion_tokens")
        total = usage.get("total_tokens")
        input_token_count = int(prompt) if isinstance(prompt, int) else None
        generated_token_count = int(completion) if isinstance(completion, int) else None
        total_token_count = int(total) if isinstance(total, int) else (
            input_token_count + generated_token_count
            if input_token_count is not None and generated_token_count is not None
            else None
        )

    return GraniteResponse(
        generated_text=content,
        model_id=model_id,
        input_token_count=input_token_count,
        generated_token_count=generated_token_count,
        total_token_count=total_token_count,
        stop_reason=finish_reason,
        tool_calls=tool_calls,
    )


# ---------------------------------------------------------------------------
# Public client interface
# ---------------------------------------------------------------------------

class GraniteClient:
    """
    Minimal watsonx.ai client for Granite model text generation via the Chat API.

    Instantiation is cheap and makes no network calls.
    Call `generate()` to invoke the model.

    Parameters
    ----------
    api_key      : IBM Cloud API key (read from Config; never stored in URLs).
    project_id   : watsonx.ai project UUID.
    base_url     : watsonx.ai service URL (e.g. https://us-south.ml.cloud.ibm.com).
    model_id     : Granite model identifier (e.g. ibm/granite-4-h-small).
    api_version  : API version date string (e.g. 2024-10-08).
    """

    def __init__(
        self,
        *,
        api_key: str,
        project_id: str,
        base_url: str,
        model_id: str,
        api_version: str,
    ) -> None:
        # Validate at construction time — no network calls.
        if not api_key or not api_key.strip():
            raise ValueError("api_key must not be empty.")
        if not project_id or not project_id.strip():
            raise ValueError("project_id must not be empty.")
        if not base_url or not base_url.strip():
            raise ValueError("base_url must not be empty.")

        self._api_key = api_key
        self._project_id = project_id
        self._base_url = base_url
        self._model_id = model_id
        self._api_version = api_version
        self.runtime_budget = None
        self.usage_records: list[GraniteResponse] = []

    def generate(
        self,
        prompt: str,
        *,
        max_new_tokens: int = _MAX_COMPLETION_TOKENS,
        system_prompt: Optional[str] = None,
        tools: Optional[list[dict[str, Any]]] = None,
        tool_choice: Optional[str] = None,
    ) -> GraniteResponse:
        """
        Generate text using the configured Granite model via the Text Chat API.

        Builds a messages list from the optional system_prompt and the user
        prompt. Acquires a fresh IAM token, calls the chat endpoint, and
        returns a normalised GraniteResponse.

        Retries once on WatsonxTransientError. Does not retry on
        WatsonxAuthError, WatsonxRequestError, or WatsonxResponseError.

        Parameters
        ----------
        prompt          : User-role message content (required, non-empty).
        max_new_tokens  : Maximum completion tokens sent as max_completion_tokens (default 512).
        system_prompt   : Optional system-role message prepended to the conversation.

        Raises
        ------
        WatsonxAuthError       — authentication failed; do not retry.
        WatsonxRequestError    — client error (bad request); do not retry.
        WatsonxTransientError  — transient error that persisted after retry.
        WatsonxResponseError   — provider returned unexpected output.
        """
        if not prompt or not prompt.strip():
            raise ValueError("prompt must not be empty.")

        messages: list[dict[str, Any]] = []
        if system_prompt and system_prompt.strip():
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        attempt = 0
        last_error: Optional[Exception] = None
        prompt_chars = len(prompt) + len(system_prompt or "")

        while attempt < 2:
            reservation = None
            if self.runtime_budget is not None:
                reservation = self.runtime_budget.reserve_model_call(
                    prompt_chars=prompt_chars,
                    max_completion_tokens=max_new_tokens,
                )
            try:
                token = _fetch_iam_token(self._api_key)
                raw = _call_chat(
                    base_url=self._base_url,
                    api_version=self._api_version,
                    bearer_token=token,
                    model_id=self._model_id,
                    project_id=self._project_id,
                    messages=messages,
                    max_completion_tokens=max_new_tokens,
                    tools=tools,
                    tool_choice=tool_choice,
                )
                response = _parse_chat_response(raw, self._model_id)
                self.usage_records.append(response)
                if self.runtime_budget is not None and reservation is not None:
                    self.runtime_budget.finish_model_call(
                        reservation, response.total_token_count
                    )
                return response

            except WatsonxTransientError as exc:
                last_error = exc
                if self.runtime_budget is not None and reservation is not None:
                    self.runtime_budget.finish_model_call(reservation, None)
                if attempt == 0:
                    logger.warning(
                        "watsonx.ai transient error on attempt %d, retrying once: %s",
                        attempt + 1, str(exc),
                    )
                    time.sleep(1)
                attempt += 1

            except (WatsonxAuthError, WatsonxRequestError, WatsonxResponseError):
                if self.runtime_budget is not None and reservation is not None:
                    self.runtime_budget.finish_model_call(reservation, None)
                raise

        raise last_error  # type: ignore[misc]


# ---------------------------------------------------------------------------
# Factory — builds GraniteClient from the application Config
# ---------------------------------------------------------------------------

def client_from_config(cfg: "Any") -> GraniteClient:  # noqa: ANN401
    """
    Build a GraniteClient from the application Config object.

    Raises ValueError if live-mode credentials are absent.
    Call load_config() before calling this.

    Parameters
    ----------
    cfg : verilit.config.Config instance.
    """
    if not cfg.watsonx_api_key:
        raise ValueError(
            "WATSONX_API_KEY is not configured. "
            "Set it in the environment or .env file."
        )
    if not cfg.watsonx_project_id:
        raise ValueError(
            "WATSONX_PROJECT_ID is not configured. "
            "Set it in the environment or .env file."
        )

    return GraniteClient(
        api_key=cfg.watsonx_api_key,
        project_id=cfg.watsonx_project_id,
        base_url=cfg.watsonx_url,
        model_id=cfg.watsonx_model_id,
        api_version=cfg.watsonx_api_version,
    )
