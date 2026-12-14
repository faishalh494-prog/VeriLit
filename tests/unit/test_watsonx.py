"""
tests/unit/test_watsonx.py

Unit tests for verilit/llm/watsonx.py.

All tests use mocked HTTP (unittest.mock.patch) — no real IBM network calls,
no IBM quota consumed.

Coverage:
  - Module import makes no network calls.
  - GraniteClient construction: valid, missing credentials.
  - Successful generate() call: response normalisation, usage fields.
  - Correct IAM and inference request construction.
  - IAM 401/403 → WatsonxAuthError (not retried).
  - IAM 400 → WatsonxAuthError (not retried).
  - IAM server error → WatsonxTransientError → one retry.
  - Inference 401/403 → WatsonxAuthError (not retried).
  - Inference 400 → WatsonxRequestError (not retried).
  - Inference 429/503 → WatsonxTransientError → one retry.
  - Two consecutive transient errors → raises WatsonxTransientError.
  - IAM Timeout → WatsonxTransientError.
  - Inference Timeout → WatsonxTransientError.
  - Malformed provider response (missing 'results') → WatsonxResponseError.
  - Bearer token and API key are absent from raised exception messages.
  - client_from_config() happy path and missing-credential paths.
  - Empty prompt raises ValueError (no network call).
"""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, call, patch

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
    _call_generation,
    _parse_response,
    client_from_config,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

FAKE_API_KEY = "fake-api-key-for-testing"
FAKE_PROJECT_ID = "fake-project-id-1234"
FAKE_BASE_URL = "https://us-south.ml.cloud.ibm.com"
FAKE_MODEL_ID = "ibm/granite-4-h-small"
FAKE_API_VERSION = "2024-03-19"
FAKE_IAM_TOKEN = "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.fake.token"

VALID_GENERATION_RESPONSE = {
    "results": [
        {
            "generated_text": '{"queries": [{"query_text": "test query"}]}',
            "stop_reason": "eos_token",
            "input_token_count": 42,
            "generated_token_count": 18,
        }
    ]
}

VALID_IAM_RESPONSE = {"access_token": FAKE_IAM_TOKEN}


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
# 3. Successful generate() — response normalisation
# ---------------------------------------------------------------------------

def test_generate_success_returns_granite_response():
    client = _make_client()

    with patch("verilit.llm.watsonx._fetch_iam_token", return_value=FAKE_IAM_TOKEN):
        with patch("verilit.llm.watsonx._call_generation", return_value=VALID_GENERATION_RESPONSE):
            result = client.generate("What is quantum computing?")

    assert isinstance(result, GraniteResponse)
    assert result.model_id == FAKE_MODEL_ID
    assert result.input_token_count == 42
    assert result.generated_token_count == 18
    assert result.stop_reason == "eos_token"
    assert result.generated_text != ""


def test_generate_uses_correct_model_id():
    client = _make_client()
    captured: list[dict] = []

    def mock_call(**kwargs):
        captured.append(kwargs)
        return VALID_GENERATION_RESPONSE

    with patch("verilit.llm.watsonx._fetch_iam_token", return_value=FAKE_IAM_TOKEN):
        with patch("verilit.llm.watsonx._call_generation", side_effect=mock_call):
            client.generate("Test prompt here please.")

    assert captured[0]["model_id"] == FAKE_MODEL_ID
    assert captured[0]["project_id"] == FAKE_PROJECT_ID
    assert captured[0]["base_url"] == FAKE_BASE_URL


# ---------------------------------------------------------------------------
# 4. Correct IAM and inference request construction (HTTP level)
# ---------------------------------------------------------------------------

def test_fetch_iam_token_posts_correct_data():
    iam_resp = _mock_response(200, VALID_IAM_RESPONSE)
    with patch("requests.post", return_value=iam_resp) as mock_post:
        token = _fetch_iam_token(FAKE_API_KEY)

    assert token == FAKE_IAM_TOKEN
    call_kwargs = mock_post.call_args
    # API key must NOT appear in the URL positional arg.
    url_arg = call_kwargs[0][0] if call_kwargs[0] else call_kwargs[1].get("url", "")
    assert "apikey" not in url_arg or "fake-api" not in url_arg
    # API key must be in form data, not in URL.
    data = call_kwargs[1].get("data") or (call_kwargs[0][1] if len(call_kwargs[0]) > 1 else {})
    assert data.get("apikey") == FAKE_API_KEY


def test_call_generation_sends_bearer_in_header():
    gen_resp = _mock_response(200, VALID_GENERATION_RESPONSE)
    with patch("requests.post", return_value=gen_resp) as mock_post:
        _call_generation(
            base_url=FAKE_BASE_URL,
            api_version=FAKE_API_VERSION,
            bearer_token=FAKE_IAM_TOKEN,
            model_id=FAKE_MODEL_ID,
            project_id=FAKE_PROJECT_ID,
            prompt="Test prompt.",
        )

    headers = mock_post.call_args[1]["headers"]
    assert headers["Authorization"] == f"Bearer {FAKE_IAM_TOKEN}"
    # Token must not appear in URL.
    url = mock_post.call_args[0][0]
    assert FAKE_IAM_TOKEN not in url


# ---------------------------------------------------------------------------
# 5. IAM authentication failures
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
# 6. IAM transient failure → one retry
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
        with patch("verilit.llm.watsonx._call_generation", return_value=VALID_GENERATION_RESPONSE):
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
# 7. Inference HTTP errors
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("status_code", [401, 403])
def test_generate_inference_auth_error(status_code: int):
    client = _make_client()
    with patch("verilit.llm.watsonx._fetch_iam_token", return_value=FAKE_IAM_TOKEN):
        with patch(
            "verilit.llm.watsonx._call_generation",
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
        with patch("verilit.llm.watsonx._call_generation", side_effect=bad_req_gen):
            with pytest.raises(WatsonxRequestError):
                client.generate("What is ML?")

    assert attempts["n"] == 1  # not retried


@pytest.mark.parametrize("status_code", [429, 503])
def test_inference_retryable_status_raises_transient(status_code: int):
    gen_resp = _mock_response(status_code, None)
    with patch("requests.post", return_value=gen_resp):
        with pytest.raises(WatsonxTransientError):
            _call_generation(
                base_url=FAKE_BASE_URL,
                api_version=FAKE_API_VERSION,
                bearer_token=FAKE_IAM_TOKEN,
                model_id=FAKE_MODEL_ID,
                project_id=FAKE_PROJECT_ID,
                prompt="prompt",
            )


# ---------------------------------------------------------------------------
# 8. Timeout behaviour
# ---------------------------------------------------------------------------

def test_iam_timeout_raises_transient():
    with patch("requests.post", side_effect=requests.Timeout):
        with pytest.raises(WatsonxTransientError, match="timed out"):
            _fetch_iam_token(FAKE_API_KEY)


def test_inference_timeout_raises_transient():
    with patch("requests.post", side_effect=requests.Timeout):
        with pytest.raises(WatsonxTransientError, match="timed out"):
            _call_generation(
                base_url=FAKE_BASE_URL,
                api_version=FAKE_API_VERSION,
                bearer_token=FAKE_IAM_TOKEN,
                model_id=FAKE_MODEL_ID,
                project_id=FAKE_PROJECT_ID,
                prompt="prompt",
            )


def test_iam_connection_error_raises_transient():
    with patch("requests.post", side_effect=requests.ConnectionError):
        with pytest.raises(WatsonxTransientError):
            _fetch_iam_token(FAKE_API_KEY)


# ---------------------------------------------------------------------------
# 9. Malformed / unexpected provider responses
# ---------------------------------------------------------------------------

def test_parse_response_missing_results_key():
    with pytest.raises(WatsonxResponseError):
        _parse_response({}, FAKE_MODEL_ID)


def test_parse_response_empty_results_list():
    with pytest.raises(WatsonxResponseError):
        _parse_response({"results": []}, FAKE_MODEL_ID)


def test_parse_response_missing_generated_text():
    raw = {"results": [{"stop_reason": "eos_token"}]}
    with pytest.raises(WatsonxResponseError):
        _parse_response(raw, FAKE_MODEL_ID)


def test_parse_response_valid_minimal():
    raw = {
        "results": [
            {
                "generated_text": "some output",
                "stop_reason": "eos_token",
            }
        ]
    }
    result = _parse_response(raw, FAKE_MODEL_ID)
    assert result.generated_text == "some output"
    assert result.input_token_count == 0
    assert result.generated_token_count == 0


def test_inference_non_json_response_raises_response_error():
    gen_resp = _mock_response(200, None, text="not json at all")
    with patch("requests.post", return_value=gen_resp):
        with pytest.raises(WatsonxResponseError):
            _call_generation(
                base_url=FAKE_BASE_URL,
                api_version=FAKE_API_VERSION,
                bearer_token=FAKE_IAM_TOKEN,
                model_id=FAKE_MODEL_ID,
                project_id=FAKE_PROJECT_ID,
                prompt="prompt",
            )


# ---------------------------------------------------------------------------
# 10. Secret and bearer-token redaction
# ---------------------------------------------------------------------------

def test_auth_error_does_not_expose_token():
    """WatsonxAuthError message must not contain the bearer token."""
    gen_resp = _mock_response(401, {})
    with patch("requests.post", return_value=gen_resp):
        try:
            _call_generation(
                base_url=FAKE_BASE_URL,
                api_version=FAKE_API_VERSION,
                bearer_token=FAKE_IAM_TOKEN,
                model_id=FAKE_MODEL_ID,
                project_id=FAKE_PROJECT_ID,
                prompt="prompt",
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
# 11. client_from_config()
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
# 12. Empty prompt raises ValueError without network call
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
