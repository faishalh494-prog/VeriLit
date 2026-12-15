"""
Unit tests for verilit.tools.openalex — M2

All tests use mocked HTTP responses. No live OpenAlex quota is consumed.
"""
import logging
import unittest.mock as mock

import pytest
import requests

from verilit.tools.openalex import (
    MAX_RESULTS_LIMIT,
    discover_papers,
    reconstruct_abstract,
)
from verilit.verify.identity import SourceRegistry

FAKE_API_KEY = "FAKE_OA_KEY_M2_TEST_ABCDEF123456"

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_work(openalex_id: str, doi: str | None = None, title: str | None = None,
               year: int | None = None, inverted_index: dict | None = None) -> dict:
    return {
        "id": openalex_id,
        "doi": doi,
        "title": title or f"Paper {openalex_id}",
        "publication_year": year or 2023,
        "abstract_inverted_index": inverted_index,
        "authorships": [{"author": {"display_name": "Alice Smith"}}],
        "cited_by_count": 10,
    }


def _mock_response(works: list[dict], status: int = 200) -> mock.Mock:
    resp = mock.Mock(spec=requests.Response)
    resp.status_code = status
    resp.json.return_value = {"results": works, "meta": {"count": len(works)}}
    if status >= 400:
        resp.raise_for_status.side_effect = requests.HTTPError(
            f"HTTP {status}", response=resp
        )
    else:
        resp.raise_for_status.return_value = None
    return resp


# ---------------------------------------------------------------------------
# Abstract reconstruction
# ---------------------------------------------------------------------------

def test_reconstruct_abstract_basic():
    index = {"The": [0], "quick": [1], "fox": [2]}
    result = reconstruct_abstract(index)
    assert result == "The quick fox"


def test_reconstruct_abstract_none_on_empty():
    assert reconstruct_abstract(None) is None
    assert reconstruct_abstract({}) is None


def test_reconstruct_abstract_handles_malformed():
    # Malformed: positions not a list
    assert reconstruct_abstract({"word": "not_a_list"}) is None


def test_reconstruct_abstract_handles_non_int_positions():
    index = {"The": [0], "quick": ["bad", 1]}
    result = reconstruct_abstract(index)
    # Only valid integer positions used
    assert "The" in result


# ---------------------------------------------------------------------------
# Successful mocked response
# ---------------------------------------------------------------------------

def test_discover_papers_returns_paper_records():
    work = _make_work("W1111111", doi="10.1234/test.001", title="CRISPR advances")
    with mock.patch("requests.get", return_value=_mock_response([work])):
        papers = discover_papers("CRISPR gene editing")

    assert len(papers) == 1
    assert papers[0].openalex_id == "W1111111"
    assert papers[0].title == "CRISPR advances"


def test_discover_papers_api_key_in_header_not_url(caplog):
    work = _make_work("W2222222", doi="10.1234/test.002")
    captured = {}

    def capture_get(url, params=None, headers=None, **kw):
        captured["url"] = url
        captured["params"] = dict(params or {})
        captured["headers"] = dict(headers or {})
        return _mock_response([work])

    with mock.patch("requests.get", side_effect=capture_get):
        discover_papers("test query", api_key=FAKE_API_KEY)

    # Key must NOT appear in URL or params
    assert FAKE_API_KEY not in captured["url"]
    param_str = " ".join(str(v) for v in captured["params"].values())
    assert FAKE_API_KEY not in param_str
    # Key MUST be in Authorization header
    assert FAKE_API_KEY in captured["headers"].get("Authorization", "")


# ---------------------------------------------------------------------------
# Abstract via inverted index
# ---------------------------------------------------------------------------

def test_discover_papers_reconstructs_abstract():
    inverted = {"Deep": [0], "learning": [1], "works": [2]}
    work = _make_work("W3333333", doi="10.1234/test.003", inverted_index=inverted)
    with mock.patch("requests.get", return_value=_mock_response([work])):
        papers = discover_papers("deep learning")

    assert papers[0].abstract == "Deep learning works"


def test_discover_papers_missing_abstract_is_none():
    work = _make_work("W4444444", doi="10.1234/test.004", inverted_index=None)
    with mock.patch("requests.get", return_value=_mock_response([work])):
        papers = discover_papers("test")

    assert papers[0].abstract is None


# ---------------------------------------------------------------------------
# Duplicate results
# ---------------------------------------------------------------------------

def test_discover_papers_deduplicates():
    work1 = _make_work("W5555555", doi="10.1234/dup")
    work2 = _make_work("W6666666", doi="https://doi.org/10.1234/dup")  # same DOI
    with mock.patch("requests.get", return_value=_mock_response([work1, work2])):
        papers = discover_papers("duplicate test")

    assert len(papers) == 1  # second record deduplicated


def test_discover_papers_uses_provided_registry():
    registry = SourceRegistry()
    work = _make_work("W7777777", doi="10.1234/reg")
    with mock.patch("requests.get", return_value=_mock_response([work])):
        papers = discover_papers("test", registry=registry)

    assert len(registry) == 1
    assert papers[0].openalex_id == "W7777777"


# ---------------------------------------------------------------------------
# HTTP errors (429, other)
# ---------------------------------------------------------------------------

def test_discover_papers_raises_on_429(caplog):
    resp = _mock_response([], status=429)

    with mock.patch("requests.get", return_value=resp):
        with caplog.at_level(logging.DEBUG):
            with pytest.raises(RuntimeError, match="HTTP error"):
                discover_papers("test 429")

    # API key must not appear in any log
    for record in caplog.records:
        assert FAKE_API_KEY not in record.getMessage()


def test_discover_papers_raises_on_network_error(caplog):
    with mock.patch("requests.get",
                    side_effect=requests.ConnectionError("Network unreachable")):
        with caplog.at_level(logging.DEBUG):
            with pytest.raises(RuntimeError, match="network error"):
                discover_papers("test network error")


def test_discover_papers_api_key_not_in_exception(caplog):
    """API key must never appear in the RuntimeError message or logs."""
    resp = _mock_response([], status=429)

    with mock.patch("requests.get", return_value=resp):
        with caplog.at_level(logging.DEBUG):
            with pytest.raises(RuntimeError) as exc_info:
                discover_papers("test", api_key=FAKE_API_KEY)

    assert FAKE_API_KEY not in str(exc_info.value)
    for record in caplog.records:
        assert FAKE_API_KEY not in record.getMessage()


# ---------------------------------------------------------------------------
# Result limit
# ---------------------------------------------------------------------------

def test_discover_papers_respects_max_limit():
    works = [_make_work(f"W{i:07d}", doi=f"10.1234/p{i}") for i in range(1, 10)]
    with mock.patch("requests.get", return_value=_mock_response(works)):
        papers = discover_papers("test", max_results=3)

    # max_results=3 is requested; result must not exceed that or the hard cap
    assert len(papers) <= 3
    assert len(papers) <= MAX_RESULTS_LIMIT


# ---------------------------------------------------------------------------
# M2.1 — User-Agent branding verification
# ---------------------------------------------------------------------------

def test_user_agent_references_verilit_not_citetrail():
    """
    The active _USER_AGENT string must reference VeriLit, not the legacy CiteTrail name.
    This confirms M2.1 rebranding — the User-Agent must not contain 'CiteTrail'.
    """
    from verilit.tools.openalex import _USER_AGENT
    assert "CiteTrail" not in _USER_AGENT
    assert "VeriLit" in _USER_AGENT


def test_user_agent_references_correct_github_url():
    """The User-Agent must contain the VeriLit GitHub repository URL."""
    from verilit.tools.openalex import _USER_AGENT
    assert "faishalh494-prog/VeriLit" in _USER_AGENT


def test_user_agent_sent_in_discover_papers():
    """discover_papers() must include the VeriLit User-Agent header in its HTTP request."""
    works = [_make_work("W0000001", doi="10.1234/test")]
    with mock.patch("requests.get", return_value=_mock_response(works)) as mock_get:
        discover_papers("test query")

    headers_sent = mock_get.call_args[1]["headers"]
    ua = headers_sent.get("User-Agent", "")
    assert "CiteTrail" not in ua
    assert "VeriLit" in ua
