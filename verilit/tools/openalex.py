"""
VeriLit — verilit/tools/openalex.py

Bounded, testable OpenAlex Works API client for VeriLit discovery.

Retrieves academic works for a given search query, parses them into
PaperRecord contracts, and deduplicates using the SourceRegistry.

Design rules:
  - API key transmitted as Authorization: Bearer header only. Never in URLs.
  - Explicit request timeouts on all network calls.
  - 429 and other HTTP errors are caught and re-raised with redacted messages.
  - Missing or malformed abstracts are handled gracefully (None, not crash).
  - Results are limited to MAX_RESULTS_LIMIT papers per query.
  - Duplicate records (same stable_id) are silently dropped from results.
  - Full-text retrieval is out of scope; only abstract metadata is returned.
  - There is no claim that all returned papers are peer-reviewed.

No LLM calls.
"""

from __future__ import annotations

import logging
from typing import Optional

import requests

from verilit.models import PaperRecord
from verilit.security.redact import redact_text
from verilit.verify.identity import SourceRegistry, stable_id

logger = logging.getLogger(__name__)

# Hard limit: MVP cap per query
MAX_RESULTS_LIMIT = 6

_OPENALEX_WORKS_URL = "https://api.openalex.org/works"
_DEFAULT_TIMEOUT = 20  # seconds
_USER_AGENT = "VeriLit-ResearchAgent/1.0 (https://github.com/faishalh494-prog/VeriLit)"


# ---------------------------------------------------------------------------
# Abstract reconstruction
# ---------------------------------------------------------------------------

def reconstruct_abstract(inverted_index: Optional[dict]) -> Optional[str]:
    """
    Reconstruct plain text from an OpenAlex abstract_inverted_index payload.

    Returns None if the index is absent, empty, or malformed.
    Does not raise on malformed input.
    """
    if not inverted_index or not isinstance(inverted_index, dict):
        return None
    try:
        position_word: dict[int, str] = {}
        for word, positions in inverted_index.items():
            if not isinstance(positions, list):
                continue
            for pos in positions:
                if isinstance(pos, int):
                    position_word[pos] = word
        if not position_word:
            return None
        return " ".join(position_word[i] for i in sorted(position_word))
    except Exception:  # noqa: BLE001
        return None


# ---------------------------------------------------------------------------
# Response parsing
# ---------------------------------------------------------------------------

def _parse_work(work: dict) -> Optional[PaperRecord]:
    """
    Parse a single OpenAlex work dict into a PaperRecord.

    Returns None if the openalex_id is missing (required field).
    """
    openalex_id: Optional[str] = work.get("id")
    if not openalex_id:
        return None

    doi: Optional[str] = work.get("doi") or None

    title: Optional[str] = work.get("title") or None

    authors: list[str] = [
        a.get("author", {}).get("display_name")
        for a in work.get("authorships", [])[:5]
        if a.get("author", {}).get("display_name")
    ]

    year: Optional[int] = work.get("publication_year") or None

    abstract_text = reconstruct_abstract(work.get("abstract_inverted_index"))

    cited_by_count: int = int(work.get("cited_by_count") or 0)

    return PaperRecord(
        openalex_id=openalex_id,
        doi=doi,
        title=title,
        authors=authors,
        year=year,
        abstract=abstract_text,
        cited_by_count=cited_by_count,
    )


# ---------------------------------------------------------------------------
# Public discovery function
# ---------------------------------------------------------------------------

def discover_papers(
    query: str,
    *,
    api_key: Optional[str] = None,
    max_results: int = MAX_RESULTS_LIMIT,
    registry: Optional[SourceRegistry] = None,
    timeout: int = _DEFAULT_TIMEOUT,
) -> list[PaperRecord]:
    """
    Search OpenAlex for papers matching query and return a deduplicated list.

    Parameters
    ----------
    query       : Search string sent to OpenAlex.
    api_key     : Optional OpenAlex API key (transmitted as Authorization header only).
    max_results : Maximum papers to return; capped at MAX_RESULTS_LIMIT.
    registry    : SourceRegistry for deduplication. A fresh one is used if None.
    timeout     : HTTP request timeout in seconds.

    Returns
    -------
    List of PaperRecord (deduplicated). May be shorter than max_results if
    duplicates or malformed records are encountered.

    Raises
    ------
    RuntimeError with a redacted trace message on HTTP or network errors.
    """
    if registry is None:
        registry = SourceRegistry()

    max_results = max(1, min(int(max_results), MAX_RESULTS_LIMIT))

    headers: dict[str, str] = {"User-Agent": _USER_AGENT}
    if api_key and api_key.strip():
        headers["Authorization"] = f"Bearer {api_key.strip()}"

    params: dict[str, object] = {
        "search": query,
        "per-page": max_results,
    }

    try:
        resp = requests.get(
            _OPENALEX_WORKS_URL,
            params=params,
            headers=headers,
            timeout=timeout,
        )
        resp.raise_for_status()
    except requests.HTTPError as exc:
        import uuid
        trace_id = uuid.uuid4().hex[:8]
        logger.error(
            "OpenAlex HTTP error [trace=%s] (%s): %s",
            trace_id, type(exc).__name__, redact_text(str(exc)),
        )
        raise RuntimeError(
            f"OpenAlex request failed with HTTP error (trace {trace_id})."
        ) from None
    except requests.RequestException as exc:
        import uuid
        trace_id = uuid.uuid4().hex[:8]
        logger.error(
            "OpenAlex network error [trace=%s] (%s): %s",
            trace_id, type(exc).__name__, redact_text(str(exc)),
        )
        raise RuntimeError(
            f"OpenAlex request failed with network error (trace {trace_id})."
        ) from None

    try:
        data = resp.json()
    except Exception:  # noqa: BLE001
        raise RuntimeError("OpenAlex returned a non-JSON response.") from None

    results: list[PaperRecord] = []
    for work in data.get("results", []):
        if len(results) >= max_results:
            break
        paper = _parse_work(work)
        if paper is None:
            continue
        try:
            sid = stable_id(paper)
        except ValueError:
            continue
        if registry.is_registered(sid):
            logger.debug("Skipping duplicate paper: %s", sid)
            continue
        registry.register(paper)
        results.append(paper)

    return results
