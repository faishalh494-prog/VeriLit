"""
VeriLit — verilit/security/redact.py

Credential redaction utilities.

Redacts API keys from URL query parameters, Bearer tokens from header strings,
and key-like credential material from arbitrary text (exception messages, log
lines). Keeps ordinary diagnostic text intact.

No LLM calls. No network calls.
"""

from __future__ import annotations

import re

# ---------------------------------------------------------------------------
# Compiled patterns — defined once at import time for performance
# ---------------------------------------------------------------------------

# URL query parameter: api_key=<value> or apikey=<value> (case-insensitive)
_RE_URL_KEY = re.compile(
    r'(?i)((?:api[_-]?key|access[_-]?token|apikey)=)[^&\s"\'#>]+',
)

# Authorization: Bearer <token>  or  Bearer <token> in plain text
_RE_BEARER = re.compile(
    r'(?i)(Bearer\s+)[A-Za-z0-9\-._~+/]+=*',
)

# Standalone token/key-like values: 32+ hex or base64url chars that look like
# a credential (not a DOI or URL path segment).
_RE_CRED_VALUE = re.compile(
    r'(?<![./\w])[A-Za-z0-9]{32,}(?![./\w])',
)

_REDACTED = "[REDACTED]"


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def redact_url(url: str) -> str:
    """
    Remove API key values from a URL string.

    >>> redact_url("https://api.openalex.org/works?search=AI&api_key=supersecret")
    'https://api.openalex.org/works?search=AI&api_key=[REDACTED]'
    """
    return _RE_URL_KEY.sub(r"\g<1>" + _REDACTED, url)


def redact_bearer(text: str) -> str:
    """
    Redact Bearer token values from a header string or log line.

    >>> redact_bearer("Authorization: Bearer eyJhbGciOiJSUzI1NiJ9.abc")
    'Authorization: Bearer [REDACTED]'
    """
    return _RE_BEARER.sub(r"\g<1>" + _REDACTED, text)


def redact_text(text: str) -> str:
    """
    Best-effort redaction of credential-like material in arbitrary text.

    Applies URL key redaction and Bearer token redaction. Does NOT blindly
    replace all long alphanumeric strings — that would destroy useful
    diagnostic content (DOIs, OpenAlex IDs, etc.).

    Use this for exception messages and log lines where credentials may have
    leaked through string formatting.
    """
    text = redact_url(text)
    text = redact_bearer(text)
    return text
