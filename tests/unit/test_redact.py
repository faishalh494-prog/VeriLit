"""
Unit tests for verilit.security.redact — M1
"""

import pytest
from verilit.security.redact import redact_url, redact_bearer, redact_text


# ---------------------------------------------------------------------------
# Redaction Test 1: API key in URL query parameter is redacted
# ---------------------------------------------------------------------------

def test_redact_url_query_param():
    url = "https://api.openalex.org/works?search=AI&api_key=supersecretkey123"
    result = redact_url(url)
    assert "supersecretkey123" not in result
    assert "api_key=[REDACTED]" in result
    # Non-secret parts are preserved
    assert "search=AI" in result


def test_redact_url_no_key_unchanged():
    url = "https://api.openalex.org/works?search=climate+change"
    result = redact_url(url)
    assert result == url


def test_redact_url_apikey_variant():
    """apikey= (no underscore) is also redacted."""
    url = "https://example.com/api?apikey=abc123xyz&page=1"
    result = redact_url(url)
    assert "abc123xyz" not in result
    assert "page=1" in result


# ---------------------------------------------------------------------------
# Redaction Test 2: Bearer token is redacted
# ---------------------------------------------------------------------------

def test_redact_bearer_in_header():
    text = "Authorization: Bearer eyJhbGciOiJSUzI1NiJ9.payloadpart.sigpart"
    result = redact_bearer(text)
    assert "eyJhbGciOiJSUzI1NiJ9" not in result
    assert "Bearer [REDACTED]" in result


def test_redact_bearer_case_insensitive():
    text = "authorization: bearer TOKENVALUE123"
    result = redact_bearer(text)
    assert "TOKENVALUE123" not in result
    assert "[REDACTED]" in result


# ---------------------------------------------------------------------------
# Redaction Test 3: Exception / log text containing credential material
# ---------------------------------------------------------------------------

def test_redact_text_exception_with_url_key():
    """
    Simulates an exception message that includes the full request URL with the
    API key embedded as a query parameter.
    """
    exc_text = (
        "HTTPError 429: Too Many Requests for url: "
        "https://api.openalex.org/works?search=AI&api_key=REAL_SECRET_KEY"
    )
    result = redact_text(exc_text)
    assert "REAL_SECRET_KEY" not in result
    assert "[REDACTED]" in result
    # Useful diagnostic context is preserved
    assert "429" in result
    assert "Too Many Requests" in result


def test_redact_text_bearer_in_exception():
    exc_text = "Request failed: Authorization: Bearer realtoken99 — 401 Unauthorized"
    result = redact_text(exc_text)
    assert "realtoken99" not in result
    assert "401 Unauthorized" in result


def test_redact_text_plain_text_no_creds():
    text = "Retrieved 5 papers from OpenAlex for query 'climate change'."
    result = redact_text(text)
    assert result == text
