"""
VeriLit — verilit/llm/watsonx.py

IBM watsonx.ai Runtime client for Granite model invocation.

Authentication:
  IBM Cloud IAM: POST https://iam.cloud.ibm.com/identity/token
  → access_token used as Bearer token for the watsonx.ai REST API.

Text generation endpoint (non-deployed foundation model):
  POST {WATSONX_URL}/ml/v1/text/generation?version={WATSONX_API_VERSION}
  Body: { "model_id": str, "project_id": str, "input": str, "parameters": {...} }
  Auth: Authorization: Bearer <iam_access_token>

Ref: IBM watsonx.ai documentation — "Generating text" REST API.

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
_MAX_NEW_TOKENS = 512
_TEMPERATURE = 0.2         # Low temperature for structured output

# HTTP status codes eligible for a single retry.
_RETRYABLE_STATUS = frozenset({429, 500, 502, 503, 504})

# ---------------------------------------------------------------------------
# Typed response
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class GraniteResponse:
    """Normalised response from a single Granite text generation call."""

    generated_text: str
    model_id: str
    input_token_count: int
    generated_token_count: int
    stop_reason: str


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
# Inference call
# ---------------------------------------------------------------------------

def _call_generation(
    *,
    base_url: str,
    api_version: str,
    bearer_token: str,
    model_id: str,
    project_id: str,
    prompt: str,
    max_new_tokens: int = _MAX_NEW_TOKENS,
    timeout: int = _INFERENCE_TIMEOUT,
) -> dict[str, Any]:
    """
    POST to /ml/v1/text/generation and return the parsed JSON body.

    Raises WatsonxAuthError on 401/403.
    Raises WatsonxRequestError on 400 and other 4xx.
    Raises WatsonxTransientError on 429, 5xx and network errors.
    Raises WatsonxResponseError on non-JSON or malformed response.
    Never logs the bearer_token value.
    """
    url = f"{base_url.rstrip('/')}/ml/v1/text/generation"
    params = {"version": api_version}
    payload: dict[str, Any] = {
        "model_id": model_id,
        "project_id": project_id,
        "input": prompt,
        "parameters": {
            "max_new_tokens": max_new_tokens,
            "temperature": _TEMPERATURE,
            "decoding_method": "greedy",
        },
    }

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
            f"watsonx.ai returned HTTP 400 (bad request)."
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
    except ValueError as exc:
        raise WatsonxResponseError(
            "watsonx.ai returned a non-JSON response."
        ) from None


# ---------------------------------------------------------------------------
# Response normalisation
# ---------------------------------------------------------------------------

def _parse_response(raw: dict[str, Any], model_id: str) -> GraniteResponse:
    """
    Extract the generated text and usage metrics from the raw API JSON.

    Raises WatsonxResponseError if required fields are absent or empty.
    """
    try:
        results = raw["results"]
        if not isinstance(results, list) or not results:
            raise WatsonxResponseError(
                "watsonx.ai response 'results' is missing or empty."
            )
        first = results[0]
        generated_text: str = first["generated_text"]
        stop_reason: str = first.get("stop_reason", "unknown")
        input_token_count: int = int(first.get("input_token_count", 0))
        generated_token_count: int = int(first.get("generated_token_count", 0))
    except (KeyError, TypeError, IndexError) as exc:
        raise WatsonxResponseError(
            f"Unexpected watsonx.ai response structure: {type(exc).__name__}."
        ) from None

    if not isinstance(generated_text, str):
        raise WatsonxResponseError("generated_text is not a string.")

    return GraniteResponse(
        generated_text=generated_text,
        model_id=model_id,
        input_token_count=input_token_count,
        generated_token_count=generated_token_count,
        stop_reason=stop_reason,
    )


# ---------------------------------------------------------------------------
# Public client interface
# ---------------------------------------------------------------------------

class GraniteClient:
    """
    Minimal watsonx.ai client for Granite model text generation.

    Instantiation is cheap and makes no network calls.
    Call `generate()` to invoke the model.

    Parameters
    ----------
    api_key      : IBM Cloud API key (read from Config; never stored in URLs).
    project_id   : watsonx.ai project UUID.
    base_url     : watsonx.ai service URL (e.g. https://us-south.ml.cloud.ibm.com).
    model_id     : Granite model identifier (e.g. ibm/granite-4-h-small).
    api_version  : API version date string (e.g. 2024-03-19).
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

    def generate(
        self,
        prompt: str,
        *,
        max_new_tokens: int = _MAX_NEW_TOKENS,
    ) -> GraniteResponse:
        """
        Generate text using the configured Granite model.

        Acquires a fresh IAM token, calls the generation endpoint, and
        returns a normalised GraniteResponse.

        Retries once on WatsonxTransientError. Does not retry on
        WatsonxAuthError, WatsonxRequestError, or WatsonxResponseError.

        Raises
        ------
        WatsonxAuthError       — authentication failed; do not retry.
        WatsonxRequestError    — client error (bad request); do not retry.
        WatsonxTransientError  — transient error that persisted after retry.
        WatsonxResponseError   — provider returned unexpected output.
        """
        if not prompt or not prompt.strip():
            raise ValueError("prompt must not be empty.")

        attempt = 0
        last_error: Optional[Exception] = None

        while attempt < 2:
            try:
                token = _fetch_iam_token(self._api_key)
                raw = _call_generation(
                    base_url=self._base_url,
                    api_version=self._api_version,
                    bearer_token=token,
                    model_id=self._model_id,
                    project_id=self._project_id,
                    prompt=prompt,
                    max_new_tokens=max_new_tokens,
                )
                return _parse_response(raw, self._model_id)

            except WatsonxTransientError as exc:
                last_error = exc
                if attempt == 0:
                    logger.warning(
                        "watsonx.ai transient error on attempt %d, retrying once: %s",
                        attempt + 1, str(exc),
                    )
                    time.sleep(1)
                attempt += 1

            except (WatsonxAuthError, WatsonxRequestError, WatsonxResponseError):
                raise

        # Only reachable if two transient errors occurred.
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
