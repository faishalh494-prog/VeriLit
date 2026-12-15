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
import random
import time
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
_ALLOWED_HOSTS = {"api.openalex.org"}
_SELECT_FIELDS = (
    "id,doi,title,publication_year,authorships,abstract_inverted_index,"
    "cited_by_count,is_retracted,locations,primary_location,type"
)


class OpenAlexCircuitBreaker:
    def __init__(self, failure_threshold: int = 3, open_seconds: float = 60.0,
                 clock=time.monotonic) -> None:
        self.failure_count = 0
        self.failure_threshold = failure_threshold
        self.open_seconds = open_seconds
        self._opened_at: float | None = None
        self._clock = clock

    @property
    def open(self) -> bool:
        if self._opened_at is None:
            return False
        if self._clock() - self._opened_at >= self.open_seconds:
            self._opened_at = None
            self.failure_count = 0
            return False
        return True

    def success(self) -> None:
        self.failure_count = 0
        self._opened_at = None

    def failure(self) -> None:
        self.failure_count += 1
        if self.failure_count >= self.failure_threshold:
            self._opened_at = self._clock()


class DiscoveryResult(list):
    def __init__(self, papers=None, *, partial=False, retried=0):
        super().__init__(papers or [])
        self.partial = partial
        self.retried = retried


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
    is_retracted = bool(work.get("is_retracted", False))
    work_type = str(work.get("type") or "").lower()
    is_preprint = work_type in {"preprint", "posted-content"}
    primary = work.get("primary_location") or {}
    source = primary.get("source") or {}
    source_type = str(source.get("type") or "").lower()
    if source_type in {"repository"}:
        is_preprint = True
    source_url = primary.get("landing_page_url") or work.get("id")

    return PaperRecord(
        openalex_id=openalex_id,
        doi=doi,
        title=title,
        authors=authors,
        year=year,
        abstract=abstract_text,
        cited_by_count=cited_by_count,
        source_url=source_url,
        is_retracted=is_retracted,
        is_preprint=is_preprint,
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
    max_search_calls: int = 6,
    circuit_breaker: Optional[OpenAlexCircuitBreaker] = None,
    sleep=time.sleep,
    jitter=random.uniform,
) -> DiscoveryResult:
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
    if max_search_calls < 1:
        raise RuntimeError("OpenAlex per-run search-call cap exhausted.")
    breaker = circuit_breaker or OpenAlexCircuitBreaker()
    if breaker.open:
        raise RuntimeError("OpenAlex circuit breaker is open.")

    headers: dict[str, str] = {"User-Agent": _USER_AGENT}
    if api_key and api_key.strip():
        headers["Authorization"] = f"Bearer {api_key.strip()}"

    params: dict[str, object] = {
        "search": query,
        "per-page": max_results,
        "filter": "is_retracted:false,has_abstract:true",
        "select": _SELECT_FIELDS,
    }
    url = _OPENALEX_WORKS_URL
    from urllib.parse import urlparse
    if urlparse(url).hostname not in _ALLOWED_HOSTS:
        raise RuntimeError("OpenAlex host is not allowed.")

    retried = 0
    for attempt in range(3):
        try:
            resp = requests.get(
                url,
                params=params,
                headers=headers,
                timeout=(5, 20),
            )
            resp.raise_for_status()
            breaker.success()
            break
        except requests.HTTPError as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None)
            breaker.failure()
            if status in (401, 403) or (status is not None and 400 <= status < 500 and status != 429):
                raise RuntimeError("OpenAlex authentication or request failed.") from None
            if status not in (429, 500, 502, 503, 504) or attempt >= 2:
                raise RuntimeError("OpenAlex HTTP error.") from None
            retry_after = getattr(getattr(exc, "response", None), "headers", {}).get("Retry-After")
            delay = float(retry_after) if str(retry_after or "").isdigit() else 0.25 * (2 ** attempt) + jitter(0, 0.1)
            retried += 1
            sleep(delay)
            continue
        except requests.RequestException:
            breaker.failure()
            if attempt >= 2:
                raise RuntimeError("OpenAlex network error.") from None
            retried += 1
            sleep(0.25 * (2 ** attempt) + jitter(0, 0.1))
            continue
    else:
        raise RuntimeError("OpenAlex request failed after bounded retries.")

    try:
        data = resp.json()
    except Exception:  # noqa: BLE001
        raise RuntimeError("OpenAlex returned a non-JSON response.") from None

    if not isinstance(data, dict) or not isinstance(data.get("results"), list):
        raise RuntimeError("OpenAlex returned malformed response.")

    results: DiscoveryResult = DiscoveryResult(partial=False, retried=retried)
    meta = data.get("meta") if isinstance(data.get("meta"), dict) else {}
    meta_count = meta.get("count")
    if isinstance(meta_count, int) and meta_count > max_results:
        results.partial = True
    for work in data.get("results", []):
        if len(results) >= max_results:
            break
        paper = _parse_work(work)
        if paper is None:
            continue
        if paper.is_retracted:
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
