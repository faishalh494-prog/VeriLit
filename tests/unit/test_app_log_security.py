"""
Regression tests: app.py exception logging security boundary — M1 correction

Verifies that the redact_text() function used in app.py's except block correctly
handles all credential leak scenarios before the message reaches the logger.

Tests the _logging boundary_ (the redact_text call) directly, not the Streamlit
UI module (which requires a live server to import safely).
"""

import logging
import uuid

import pytest

from verilit.security.redact import redact_text

FAKE_API_KEY = "FAKE_SECRET_KEY_APPLOG_99887766"
FAKE_BEARER  = "eyJhbGciOiJSUzI1NiJ9.FakeBearerToken"


def _simulate_app_log(exc: Exception, logger_name: str, caplog) -> tuple[list, str]:
    """
    Reproduce the exact logging call used in app.py's except block and
    return (log_records, user_facing_message).
    This isolates the security boundary without importing the full Streamlit app.
    """
    app_logger = logging.getLogger(logger_name)
    ui_error_parts: list[str] = []

    with caplog.at_level(logging.DEBUG, logger=logger_name):
        trace_id = uuid.uuid4().hex[:8]
        app_logger.error(
            "Pipeline error [trace=%s] (%s): %s",
            trace_id,
            type(exc).__name__,
            redact_text(str(exc)),
        )
        ui_error_parts.append(
            f"The research pipeline encountered an error. "
            f"If this persists, contact support with trace ID: **{trace_id}**"
        )

    return caplog.records, ui_error_parts[0]


# ---------------------------------------------------------------------------
# Test 1: Exception containing API key in URL query string — key not in logs
# ---------------------------------------------------------------------------

def test_app_log_redacts_api_key_in_url(caplog):
    exc = RuntimeError(
        f"HTTPError 429 for url: "
        f"https://api.openalex.org/works?search=AI&api_key={FAKE_API_KEY}"
    )
    records, user_msg = _simulate_app_log(exc, "app.test1", caplog)

    assert records, "Expected at least one log record"
    full_log = " ".join(r.getMessage() for r in records)
    assert FAKE_API_KEY not in full_log, f"API key leaked in log: {full_log}"
    assert "[REDACTED]" in full_log
    # Exception type name preserved for diagnostics
    assert "RuntimeError" in full_log


# ---------------------------------------------------------------------------
# Test 2: Exception containing bearer token — token not in logs
# ---------------------------------------------------------------------------

def test_app_log_redacts_bearer_token(caplog):
    exc = RuntimeError(
        f"Unauthorized: Authorization: Bearer {FAKE_BEARER} rejected by watsonx"
    )
    records, user_msg = _simulate_app_log(exc, "app.test2", caplog)

    full_log = " ".join(r.getMessage() for r in records)
    assert FAKE_BEARER not in full_log, f"Bearer token leaked in log: {full_log}"
    assert "[REDACTED]" in full_log
    assert "RuntimeError" in full_log


# ---------------------------------------------------------------------------
# Test 3: Ordinary exception — useful diagnostics preserved, no over-redaction
# ---------------------------------------------------------------------------

def test_app_log_preserves_ordinary_diagnostics(caplog):
    exc = ValueError("Invalid research question: empty input")
    records, user_msg = _simulate_app_log(exc, "app.test3", caplog)

    full_log = " ".join(r.getMessage() for r in records)
    assert "ValueError" in full_log
    assert "Invalid research question" in full_log
    # No credential pattern → no spurious redaction
    assert "[REDACTED]" not in full_log


# ---------------------------------------------------------------------------
# Test 4: User-facing message is generic and contains no exception text or creds
# ---------------------------------------------------------------------------

def test_app_user_error_is_generic(caplog):
    exc = RuntimeError(f"Connection failed api_key={FAKE_API_KEY}")
    records, user_msg = _simulate_app_log(exc, "app.test4", caplog)

    # User message must not contain the raw exception text
    assert FAKE_API_KEY not in user_msg
    assert "Connection failed" not in user_msg
    # Must contain trace ID reference
    assert "trace ID" in user_msg
