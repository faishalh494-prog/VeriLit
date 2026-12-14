"""
tests/unit/test_watsonx.py

Unit tests for verilit/llm/watsonx.py — Text Chat API (M3.2 final correction).

All tests use mocked HTTP (unittest.mock.patch) — no real IBM network calls,
no IBM quota consumed.

Coverage:
  - Module import makes no network calls.
  - GraniteClient construction: valid, missing credentials.
  - generate() sends request to /ml/v1/text/chat endpoint.
  - generate() includes correct version query parameter (2025-10-25).
  - generate() sends correct model_id, project_id and messages.
  - generate() builds messages from prompt (and optional system_prompt).
  - Successful generate(): extracts choices[0].message.content.
  - Successful generate(): extracts usage.prompt_tokens, usage.completion_tokens.
  - max_completion_tokens is present in request body.
  - max_tokens is NOT present in request body.
  - _CHAT_API_VERSION constant is 2025-10-25.
  - IAM token: form data contains grant_type and apikey (not in URL).
  - IAM 400/401/403 → WatsonxAuthError (not retried).
  - IAM server error → WatsonxTransientError → one retry.
  - Inference 401/403 → WatsonxAuthError (not retried).
  - Inference 400 → WatsonxRequestError (not retried).
  - Inference 429/503 → WatsonxTransientError → one retry.
  - Two consecutive transient errors → raises WatsonxTransientError.
  - IAM Timeout → WatsonxTransientError.
  - Inference Timeout → WatsonxTransientError.
  - Missing choices → WatsonxResponseError.
  - Empty choices list → WatsonxResponseError.
  - Missing message in choice → WatsonxResponseError.
  - Missing message.content → WatsonxResponseError.
  - Empty message.content → WatsonxResponseError.
  - Bearer token and API key absent from raised exception messages.
  - client_from_config() happy path and missing-credential paths.
  - Empty prompt raises ValueError (no network call).
  - Planner compatibility: generate() returns GraniteResponse with generated_text.
"""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

import pytest
import requests

from verilit.llm.watsonx import (
    GraniteClient,
    GraniteResponse,
    WatsonxAuthError,
    WatsonxRequestError,
    WatsonxResponseError,
    WatsonxTransientError,
    _fetch_iam_token,
    _call_chat,
    _parse_chat_response,
    client_from_config,
    _CHAT_API_VERSION,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

FAKE_API_KEY = "fake-api-key-for-testing"
FAKE_PROJECT_ID = "fake-project-id-1234"
FAKE_BASE_URL = "https://us-south.ml.cloud.ibm.com"
FAKE_MODEL_ID = "ibm/granite-4-h-small"
FAKE_API_VERSION = "2025-10-25"
FAKE_IAM_TOKEN = "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.fake.token"

# Canonical chat API response (documented IBM response structure).
VALID_CHAT_RESPONSE = {
    "id": "chat-abc123",
    "model_id": FAKE_MODEL_ID,
    "choices": [
        {
            "index": 0,
            "message": {
                "role": "assistant",
                "content": '{"queries": [{"query_text": "test query"}]}',
            },
            "finish_reason": "stop",
        }
    ],
    "usage": {
        "prompt_tokens": 42,
        "completion_tokens": 18,
        "total_tokens": 60,
    },
}

VALID_IAM_RESPONSE = {"access_token": FAKE_IAM_TOKEN}

FAKE_MESSAGES = [{"role": "user", "content": "What is quantum computing?"}]


def _make_client() -> GraniteClient:
    return GraniteClient(
        api_key=FAKE_API_KEY,
        project_id=FAKE_PROJECT_ID,
        base_url=FAKE_BASE_URL,
        model_id=FAKE_MODEL_ID,
        api_version=FAKE_API_VERSION,
    )


def _mock_response(status_code: int, json_data: dict | None = None, text: str = "") -> Mock:
    resp = Mock(spec=requests.Response)
    resp.status_code = status_code
    resp.ok = (200 <= status_code < 300)
    resp.text = text
    if json_data is not None:
        resp.json.return_value = json_data
    else:
        resp.json.side_effect = ValueError("not JSON")
    return resp


# ---------------------------------------------------------------------------
# 1. Module import makes no network calls
# ---------------------------------------------------------------------------

def test_import_makes_no_network_calls():
    """Importing watsonx module must not trigger any HTTP activity."""
    with patch("requests.post") as mock_post:
        import verilit.llm.watsonx  # noqa: F401
        mock_post.assert_not_called()


# ---------------------------------------------------------------------------
# 2. GraniteClient construction
# ---------------------------------------------------------------------------

def test_client_construction_valid():
    client = _make_client()
    assert client._model_id == FAKE_MODEL_ID
    assert client._api_version == FAKE_API_VERSION


def test_client_construction_empty_api_key():
    with pytest.raises(ValueError, match="api_key must not be empty"):
        GraniteClient(
            api_key="",
            project_id=FAKE_PROJECT_ID,
            base_url=FAKE_BASE_URL,
            model_id=FAKE_MODEL_ID,
            api_version=FAKE_API_VERSION,
        )


def test_client_construction_empty_project_id():
    with pytest.raises(ValueError, match="project_id must not be empty"):
        GraniteClient(
            api_key=FAKE_API_KEY,
            project_id="",
            base_url=FAKE_BASE_URL,
            model_id=FAKE_MODEL_ID,
            api_version=FAKE_API_VERSION,
        )


def test_client_construction_empty_base_url():
    with pytest.raises(ValueError, match="base_url must not be empty"):
        GraniteClient(
            api_key=FAKE_API_KEY,
            project_id=FAKE_PROJECT_ID,
            base_url="",
            model_id=FAKE_MODEL_ID,
            api_version=FAKE_API_VERSION,
        )


def test_client_construction_no_network():
    """Construction must not make network calls."""
    with patch("requests.post") as mock_post:
        _make_client()
        mock_post.assert_not_called()


# ---------------------------------------------------------------------------
# 3. Correct endpoint: /ml/v1/text/chat
# ---------------------------------------------------------------------------

def test_generate_uses_chat_endpoint():
    """generate() must POST to /ml/v1/text/chat, not /ml/v1/text/generation."""
    gen_resp = _mock_response(200, VALID_CHAT_RESPONSE)
    iam_resp = _mock_response(200, VALID_IAM_RESPONSE)

    with patch("requests.post", side_effect=[iam_resp, gen_resp]) as mock_post:
        client = _make_client()
        client.generate("What is quantum computing?")

    # Second call is the inference call.
    inference_call_url = mock_post.call_args_list[1][0][0]
    assert "/ml/v1/text/chat" in inference_call_url
    assert "/ml/v1/text/generation" not in inference_call_url


def test_call_chat_hits_correct_path():
    """_call_chat() must POST to exactly {base_url}/ml/v1/text/chat."""
    gen_resp = _mock_response(200, VALID_CHAT_RESPONSE)
    with patch("requests.post", return_value=gen_resp) as mock_post:
        _call_chat(
            base_url=FAKE_BASE_URL,
            api_version=FAKE_API_VERSION,
            bearer_token=FAKE_IAM_TOKEN,
            model_id=FAKE_MODEL_ID,
            project_id=FAKE_PROJECT_ID,
            messages=FAKE_MESSAGES,
        )
    url = mock_post.call_args[0][0]
    assert url == f"{FAKE_BASE_URL}/ml/v1/text/chat"


# ---------------------------------------------------------------------------
# 4. Correct version query parameter and _CHAT_API_VERSION constant
# ---------------------------------------------------------------------------

def test_chat_api_version_constant_is_2025_10_25():
    """_CHAT_API_VERSION must equal 2025-10-25 (Granite 4.0 documented value)."""
    assert _CHAT_API_VERSION == "2025-10-25"


def test_generate_sends_correct_version_param():
    gen_resp = _mock_response(200, VALID_CHAT_RESPONSE)
    with patch("requests.post", return_value=gen_resp) as mock_post:
        _call_chat(
            base_url=FAKE_BASE_URL,
            api_version=FAKE_API_VERSION,
            bearer_token=FAKE_IAM_TOKEN,
            model_id=FAKE_MODEL_ID,
            project_id=FAKE_PROJECT_ID,
            messages=FAKE_MESSAGES,
        )
    params = mock_post.call_args[1]["params"]
    assert params["version"] == FAKE_API_VERSION


# ---------------------------------------------------------------------------
# 5. Correct model_id, project_id and messages in request body
# ---------------------------------------------------------------------------

def test_call_chat_sends_correct_body_fields():
    gen_resp = _mock_response(200, VALID_CHAT_RESPONSE)
    with patch("requests.post", return_value=gen_resp) as mock_post:
        _call_chat(
            base_url=FAKE_BASE_URL,
            api_version=FAKE_API_VERSION,
            bearer_token=FAKE_IAM_TOKEN,
            model_id=FAKE_MODEL_ID,
            project_id=FAKE_PROJECT_ID,
            messages=FAKE_MESSAGES,
        )
    body = mock_post.call_args[1]["json"]
    assert body["model_id"] == FAKE_MODEL_ID
    assert body["project_id"] == FAKE_PROJECT_ID
    assert body["messages"] == FAKE_MESSAGES
    assert "max_completion_tokens" in body
    assert "max_tokens" not in body


def test_generate_builds_user_message():
    client = _make_client()
    captured: list[dict] = []

    def capture_call(**kwargs):
        captured.append(kwargs)
        return VALID_CHAT_RESPONSE

    with patch("verilit.llm.watsonx._fetch_iam_token", return_value=FAKE_IAM_TOKEN):
        with patch("verilit.llm.watsonx._call_chat", side_effect=capture_call):
            client.generate("Test research question.")

    messages = captured[0]["messages"]
    assert any(m["role"] == "user" and "Test research question." in m["content"]
               for m in messages)


def test_generate_includes_system_prompt_when_provided():
    client = _make_client()
    captured: list[dict] = []

    def capture_call(**kwargs):
        captured.append(kwargs)
        return VALID_CHAT_RESPONSE

    with patch("verilit.llm.watsonx._fetch_iam_token", return_value=FAKE_IAM_TOKEN):
        with patch("verilit.llm.watsonx._call_chat", side_effect=capture_call):
            client.generate("User question.", system_prompt="You are a helpful assistant.")

    messages = captured[0]["messages"]
    roles = [m["role"] for m in messages]
    assert roles[0] == "system"
    assert roles[-1] == "user"
    assert messages[0]["content"] == "You are a helpful assistant."


def test_generate_no_system_prompt_by_default():
    client = _make_client()
    captured: list[dict] = []

    def capture_call(**kwargs):
        captured.append(kwargs)
        return VALID_CHAT_RESPONSE

    with patch("verilit.llm.watsonx._fetch_iam_token", return_value=FAKE_IAM_TOKEN):
        with patch("verilit.llm.watsonx._call_chat", side_effect=capture_call):
            client.generate("User question only.")

    messages = captured[0]["messages"]
    assert len(messages) == 1
    assert messages[0]["role"] == "user"


# ---------------------------------------------------------------------------
# 6. Correct IAM token request
# ---------------------------------------------------------------------------

def test_fetch_iam_token_posts_correct_data():
    iam_resp = _mock_response(200, VALID_IAM_RESPONSE)
    with patch("requests.post", return_value=iam_resp) as mock_post:
        token = _fetch_iam_token(FAKE_API_KEY)

    assert token == FAKE_IAM_TOKEN
    call_kwargs = mock_post.call_args
    # API key must NOT appear in the URL.
    url_arg = call_kwargs[0][0]
    assert FAKE_API_KEY not in url_arg
    # API key must be in form data, not in URL.
    data = call_kwargs[1]["data"]
    assert data["apikey"] == FAKE_API_KEY
    assert data["grant_type"] == "urn:ibm:params:oauth:grant-type:apikey"


# ---------------------------------------------------------------------------
# 7. Correct response extraction: choices[0].message.content
# ---------------------------------------------------------------------------

def test_generate_extracts_choices_message_content():
    client = _make_client()

    with patch("verilit.llm.watsonx._fetch_iam_token", return_value=FAKE_IAM_TOKEN):
        with patch("verilit.llm.watsonx._call_chat", return_value=VALID_CHAT_RESPONSE):
            result = client.generate("What is quantum computing?")

    assert isinstance(result, GraniteResponse)
    assert result.generated_text == '{"queries": [{"query_text": "test query"}]}'
    assert result.model_id == FAKE_MODEL_ID
    assert result.input_token_count == 42
    assert result.generated_token_count == 18
    assert result.stop_reason == "stop"


def test_parse_chat_response_extracts_usage():
    result = _parse_chat_response(VALID_CHAT_RESPONSE, FAKE_MODEL_ID)
    assert result.input_token_count == 42
    assert result.generated_token_count == 18


def test_parse_chat_response_missing_usage_is_unknown():
    raw = {
        "choices": [{"message": {"content": "some text"}, "finish_reason": "stop"}]
    }
    result = _parse_chat_response(raw, FAKE_MODEL_ID)
    assert result.input_token_count is None
    assert result.generated_token_count is None


def test_parse_chat_response_preserves_native_tool_call():
    raw = {
        "choices": [{
            "message": {
                "content": "",
                "tool_calls": [{
                    "id": "call-1",
                    "function": {
                        "name": "openalex_search",
                        "arguments": '{"query":"caffeine attention","per_page":6}',
                    },
                }],
            },
            "finish_reason": "tool_calls",
        }],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
    }
    result = _parse_chat_response(raw, FAKE_MODEL_ID)
    assert result.tool_calls == [{
        "id": "call-1",
        "name": "openalex_search",
        "arguments": {"query": "caffeine attention", "per_page": 6},
    }]


def test_parse_chat_response_rejects_malformed_tool_arguments():
    raw = {
        "choices": [{
            "message": {
                "content": "",
                "tool_calls": [{
                    "id": "call-1",
                    "function": {"name": "openalex_search", "arguments": "not-json"},
                }],
            },
            "finish_reason": "tool_calls",
        }],
    }
    with pytest.raises(WatsonxResponseError):
        _parse_chat_response(raw, FAKE_MODEL_ID)


# ---------------------------------------------------------------------------
# 8. Bearer token in Authorization header; never in URL
# ---------------------------------------------------------------------------

def test_call_chat_sends_bearer_in_header():
    gen_resp = _mock_response(200, VALID_CHAT_RESPONSE)
    with patch("requests.post", return_value=gen_resp) as mock_post:
        _call_chat(
            base_url=FAKE_BASE_URL,
            api_version=FAKE_API_VERSION,
            bearer_token=FAKE_IAM_TOKEN,
            model_id=FAKE_MODEL_ID,
            project_id=FAKE_PROJECT_ID,
            messages=FAKE_MESSAGES,
        )
    headers = mock_post.call_args[1]["headers"]
    assert headers["Authorization"] == f"Bearer {FAKE_IAM_TOKEN}"
    # Token must not appear in URL.
    url = mock_post.call_args[0][0]
    assert FAKE_IAM_TOKEN not in url


def test_call_chat_sends_tool_schema_and_choice():
    gen_resp = _mock_response(200, VALID_CHAT_RESPONSE)
    tools = [{
        "type": "function",
        "function": {
            "name": "openalex_search",
            "description": "Search OpenAlex",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
        },
    }]
    with patch("requests.post", return_value=gen_resp) as mock_post:
        _call_chat(
            base_url=FAKE_BASE_URL,
            api_version=FAKE_API_VERSION,
            bearer_token=FAKE_IAM_TOKEN,
            model_id=FAKE_MODEL_ID,
            project_id=FAKE_PROJECT_ID,
            messages=FAKE_MESSAGES,
            tools=tools,
            tool_choice="auto",
        )
    payload = mock_post.call_args[1]["json"]
    assert payload["tools"] == tools
    assert payload["tool_choice"] == "auto"


# ---------------------------------------------------------------------------
# 9. IAM authentication failures
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("status_code", [400, 401, 403])
def test_fetch_iam_token_auth_error(status_code: int):
    resp = _mock_response(status_code, {})
    with patch("requests.post", return_value=resp):
        with pytest.raises(WatsonxAuthError):
            _fetch_iam_token(FAKE_API_KEY)


def test_fetch_iam_token_auth_error_does_not_expose_key():
    resp = _mock_response(401, {})
    with patch("requests.post", return_value=resp):
        try:
            _fetch_iam_token(FAKE_API_KEY)
        except WatsonxAuthError as exc:
            assert FAKE_API_KEY not in str(exc)
            assert FAKE_IAM_TOKEN not in str(exc)


# ---------------------------------------------------------------------------
# 10. IAM transient failure → one retry
# ---------------------------------------------------------------------------

def test_generate_retries_once_on_iam_transient_error():
    client = _make_client()
    call_count = {"n": 0}

    def flaky_iam(api_key):
        call_count["n"] += 1
        if call_count["n"] == 1:
            raise WatsonxTransientError("IAM 503")
        return FAKE_IAM_TOKEN

    with patch("verilit.llm.watsonx._fetch_iam_token", side_effect=flaky_iam):
        with patch("verilit.llm.watsonx._call_chat", return_value=VALID_CHAT_RESPONSE):
            with patch("time.sleep"):
                result = client.generate("Research question here.")

    assert call_count["n"] == 2
    assert isinstance(result, GraniteResponse)


def test_generate_raises_after_two_transient_errors():
    client = _make_client()
    with patch(
        "verilit.llm.watsonx._fetch_iam_token",
        side_effect=WatsonxTransientError("persistent error"),
    ):
        with patch("time.sleep"):
            with pytest.raises(WatsonxTransientError):
                client.generate("Research question here.")


def test_generate_does_not_retry_more_than_once():
    """Exactly two attempts are made when both fail with transient error."""
    client = _make_client()
    attempts = {"n": 0}

    def counting_iam(api_key):
        attempts["n"] += 1
        raise WatsonxTransientError("always fails")

    with patch("verilit.llm.watsonx._fetch_iam_token", side_effect=counting_iam):
        with patch("time.sleep"):
            with pytest.raises(WatsonxTransientError):
                client.generate("Any question at all.")

    assert attempts["n"] == 2  # initial + exactly one retry


# ---------------------------------------------------------------------------
# 11. Inference HTTP errors
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("status_code", [401, 403])
def test_generate_inference_auth_error(status_code: int):
    client = _make_client()
    with patch("verilit.llm.watsonx._fetch_iam_token", return_value=FAKE_IAM_TOKEN):
        with patch(
            "verilit.llm.watsonx._call_chat",
            side_effect=WatsonxAuthError(f"HTTP {status_code}"),
        ):
            with pytest.raises(WatsonxAuthError):
                client.generate("What is machine learning?")


def test_generate_inference_bad_request_not_retried():
    client = _make_client()
    attempts = {"n": 0}

    def bad_req_gen(**kwargs):
        attempts["n"] += 1
        raise WatsonxRequestError("HTTP 400")

    with patch("verilit.llm.watsonx._fetch_iam_token", return_value=FAKE_IAM_TOKEN):
        with patch("verilit.llm.watsonx._call_chat", side_effect=bad_req_gen):
            with pytest.raises(WatsonxRequestError):
                client.generate("What is ML?")

    assert attempts["n"] == 1  # not retried


@pytest.mark.parametrize("status_code", [429, 503])
def test_inference_retryable_status_raises_transient(status_code: int):
    gen_resp = _mock_response(status_code, None)
    with patch("requests.post", return_value=gen_resp):
        with pytest.raises(WatsonxTransientError):
            _call_chat(
                base_url=FAKE_BASE_URL,
                api_version=FAKE_API_VERSION,
                bearer_token=FAKE_IAM_TOKEN,
                model_id=FAKE_MODEL_ID,
                project_id=FAKE_PROJECT_ID,
                messages=FAKE_MESSAGES,
            )


# ---------------------------------------------------------------------------
# 12. Timeout behaviour
# ---------------------------------------------------------------------------

def test_iam_timeout_raises_transient():
    with patch("requests.post", side_effect=requests.Timeout):
        with pytest.raises(WatsonxTransientError, match="timed out"):
            _fetch_iam_token(FAKE_API_KEY)


def test_inference_timeout_raises_transient():
    with patch("requests.post", side_effect=requests.Timeout):
        with pytest.raises(WatsonxTransientError, match="timed out"):
            _call_chat(
                base_url=FAKE_BASE_URL,
                api_version=FAKE_API_VERSION,
                bearer_token=FAKE_IAM_TOKEN,
                model_id=FAKE_MODEL_ID,
                project_id=FAKE_PROJECT_ID,
                messages=FAKE_MESSAGES,
            )


def test_iam_connection_error_raises_transient():
    with patch("requests.post", side_effect=requests.ConnectionError):
        with pytest.raises(WatsonxTransientError):
            _fetch_iam_token(FAKE_API_KEY)


# ---------------------------------------------------------------------------
# 13. Malformed / unexpected provider responses
# ---------------------------------------------------------------------------

def test_parse_chat_response_missing_choices_key():
    with pytest.raises(WatsonxResponseError, match="choices"):
        _parse_chat_response({}, FAKE_MODEL_ID)


def test_parse_chat_response_empty_choices_list():
    with pytest.raises(WatsonxResponseError, match="choices"):
        _parse_chat_response({"choices": []}, FAKE_MODEL_ID)


def test_parse_chat_response_choices_not_list():
    with pytest.raises(WatsonxResponseError):
        _parse_chat_response({"choices": "not a list"}, FAKE_MODEL_ID)


def test_parse_chat_response_missing_message():
    raw = {"choices": [{"index": 0, "finish_reason": "stop"}]}
    with pytest.raises(WatsonxResponseError, match="message"):
        _parse_chat_response(raw, FAKE_MODEL_ID)


def test_parse_chat_response_missing_content():
    raw = {"choices": [{"message": {"role": "assistant"}, "finish_reason": "stop"}]}
    with pytest.raises(WatsonxResponseError, match="content"):
        _parse_chat_response(raw, FAKE_MODEL_ID)


def test_parse_chat_response_empty_content():
    raw = {"choices": [{"message": {"content": ""}, "finish_reason": "stop"}]}
    with pytest.raises(WatsonxResponseError, match="empty"):
        _parse_chat_response(raw, FAKE_MODEL_ID)


def test_inference_non_json_response_raises_response_error():
    gen_resp = _mock_response(200, None, text="not json at all")
    with patch("requests.post", return_value=gen_resp):
        with pytest.raises(WatsonxResponseError):
            _call_chat(
                base_url=FAKE_BASE_URL,
                api_version=FAKE_API_VERSION,
                bearer_token=FAKE_IAM_TOKEN,
                model_id=FAKE_MODEL_ID,
                project_id=FAKE_PROJECT_ID,
                messages=FAKE_MESSAGES,
            )


# ---------------------------------------------------------------------------
# 14. Secret and bearer-token redaction
# ---------------------------------------------------------------------------

def test_auth_error_does_not_expose_token():
    """WatsonxAuthError message must not contain the bearer token."""
    gen_resp = _mock_response(401, {})
    with patch("requests.post", return_value=gen_resp):
        try:
            _call_chat(
                base_url=FAKE_BASE_URL,
                api_version=FAKE_API_VERSION,
                bearer_token=FAKE_IAM_TOKEN,
                model_id=FAKE_MODEL_ID,
                project_id=FAKE_PROJECT_ID,
                messages=FAKE_MESSAGES,
            )
        except WatsonxAuthError as exc:
            assert FAKE_IAM_TOKEN not in str(exc)
            assert FAKE_API_KEY not in str(exc)


def test_transient_error_does_not_expose_key():
    """WatsonxTransientError from IAM must not contain the API key."""
    resp = _mock_response(503, {})
    with patch("requests.post", return_value=resp):
        try:
            _fetch_iam_token(FAKE_API_KEY)
        except WatsonxTransientError as exc:
            assert FAKE_API_KEY not in str(exc)


# ---------------------------------------------------------------------------
# 15. client_from_config()
# ---------------------------------------------------------------------------

def test_client_from_config_happy_path():
    cfg = SimpleNamespace(
        watsonx_api_key=FAKE_API_KEY,
        watsonx_project_id=FAKE_PROJECT_ID,
        watsonx_url=FAKE_BASE_URL,
        watsonx_model_id=FAKE_MODEL_ID,
        watsonx_api_version=FAKE_API_VERSION,
    )
    client = client_from_config(cfg)
    assert isinstance(client, GraniteClient)
    assert client._model_id == FAKE_MODEL_ID


def test_client_from_config_missing_api_key():
    cfg = SimpleNamespace(
        watsonx_api_key=None,
        watsonx_project_id=FAKE_PROJECT_ID,
        watsonx_url=FAKE_BASE_URL,
        watsonx_model_id=FAKE_MODEL_ID,
        watsonx_api_version=FAKE_API_VERSION,
    )
    with pytest.raises(ValueError, match="WATSONX_API_KEY"):
        client_from_config(cfg)


def test_client_from_config_missing_project_id():
    cfg = SimpleNamespace(
        watsonx_api_key=FAKE_API_KEY,
        watsonx_project_id=None,
        watsonx_url=FAKE_BASE_URL,
        watsonx_model_id=FAKE_MODEL_ID,
        watsonx_api_version=FAKE_API_VERSION,
    )
    with pytest.raises(ValueError, match="WATSONX_PROJECT_ID"):
        client_from_config(cfg)


# ---------------------------------------------------------------------------
# 16. Empty prompt raises ValueError without network call
# ---------------------------------------------------------------------------

def test_generate_empty_prompt_raises_value_error():
    client = _make_client()
    with patch("requests.post") as mock_post:
        with pytest.raises(ValueError, match="prompt must not be empty"):
            client.generate("")
        mock_post.assert_not_called()


def test_generate_whitespace_prompt_raises_value_error():
    client = _make_client()
    with patch("requests.post") as mock_post:
        with pytest.raises(ValueError, match="prompt must not be empty"):
            client.generate("   ")
        mock_post.assert_not_called()


# ---------------------------------------------------------------------------
# 17. Planner compatibility — generate() returns GraniteResponse.generated_text
# ---------------------------------------------------------------------------

def test_planner_compatibility_generated_text_accessible():
    """
    The Planner accesses response.generated_text; ensure it is set correctly
    from the chat response choices[0].message.content.
    """
    client = _make_client()
    expected_text = '{"queries": [{"query_text": "test planner query"}]}'
    chat_resp = {
        "choices": [{"message": {"content": expected_text}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
    }
    with patch("verilit.llm.watsonx._fetch_iam_token", return_value=FAKE_IAM_TOKEN):
        with patch("verilit.llm.watsonx._call_chat", return_value=chat_resp):
            result = client.generate("Research question for planner.")

    assert result.generated_text == expected_text
