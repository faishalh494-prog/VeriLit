"""
Regression test: legacy CiteTrail OpenAlex security patch — M1

Verifies that:
- The API key does NOT appear in URL query parameters on requests.
- A 429/error response does NOT expose the API key in the exception message
  or in any captured log output.
"""

import logging
import unittest.mock as mock

import pytest
import requests

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

FAKE_API_KEY = "FAKE_SECRET_OPENALEX_KEY_12345"


def _make_error_response(status_code: int) -> requests.Response:
    """Build a fake requests.Response that raises HTTPError on raise_for_status()."""
    resp = requests.Response()
    resp.status_code = status_code
    resp.url = "https://api.openalex.org/works?search=test"
    return resp


# ---------------------------------------------------------------------------
# Regression Test: API key not in query parameters
# ---------------------------------------------------------------------------

def test_openalex_api_key_not_in_query_params(monkeypatch, caplog):
    """
    After the M1 security patch, the OpenAlex API key must be sent as an
    Authorization header — NOT as a URL query parameter.
    """
    monkeypatch.setenv("OPENALEX_API_KEY", FAKE_SECRET_OPENALEX_KEY_12345 := FAKE_API_KEY)

    import importlib
    import agent as agent_mod
    importlib.reload(agent_mod)

    captured_requests = []

    def mock_get(url, params=None, headers=None, timeout=None):
        captured_requests.append({"url": url, "params": params or {}, "headers": headers or {}})
        # Return a valid-looking empty response
        resp = requests.Response()
        resp.status_code = 200
        resp._content = b'{"results": [], "meta": {"count": 0}}'
        return resp

    with mock.patch("requests.get", side_effect=mock_get):
        with caplog.at_level(logging.DEBUG):
            agent_mod.search_openalex_papers("climate change", max_results=1)

    assert len(captured_requests) == 1
    req = captured_requests[0]

    # API key must NOT be in query params
    param_values = " ".join(str(v) for v in req["params"].values())
    assert FAKE_API_KEY not in param_values, (
        "API key was found in URL query parameters — patch did not apply correctly."
    )

    # API key SHOULD be in the Authorization header
    auth_header = req["headers"].get("Authorization", "")
    assert FAKE_API_KEY in auth_header, (
        "API key was not found in Authorization header — patch may not have applied."
    )

    # API key must not appear in any captured log output
    for record in caplog.records:
        assert FAKE_API_KEY not in record.getMessage(), (
            f"API key leaked in log message: {record.getMessage()}"
        )


# ---------------------------------------------------------------------------
# Regression Test: Error response does not expose API key
# ---------------------------------------------------------------------------

def test_openalex_429_does_not_expose_api_key(monkeypatch, caplog):
    """
    A 429 Too Many Requests error must not expose the API key in the
    raised exception message or in captured log output.
    """
    monkeypatch.setenv("OPENALEX_API_KEY", FAKE_API_KEY)

    import importlib
    import agent as agent_mod
    importlib.reload(agent_mod)

    def mock_get(url, params=None, headers=None, timeout=None):
        resp = _make_error_response(429)
        resp.url = url
        # Simulate that the URL itself does NOT contain the key (it's in headers)
        return resp

    with mock.patch("requests.get", side_effect=mock_get):
        with mock.patch.object(requests.Response, "raise_for_status",
                               side_effect=requests.HTTPError("429 Too Many Requests")):
            with caplog.at_level(logging.DEBUG):
                with pytest.raises(RuntimeError) as exc_info:
                    agent_mod.search_openalex_papers("test query", max_results=1)

    # The raised RuntimeError must not contain the API key
    assert FAKE_API_KEY not in str(exc_info.value), (
        "API key appeared in the RuntimeError message."
    )

    # No log record must contain the API key
    for record in caplog.records:
        assert FAKE_API_KEY not in record.getMessage(), (
            f"API key leaked in log: {record.getMessage()}"
        )
