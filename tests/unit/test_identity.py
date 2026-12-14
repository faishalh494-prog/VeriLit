"""
Unit tests for verilit.verify.identity — M2
"""
import pytest
from verilit.models import PaperRecord
from verilit.verify.identity import (
    SourceRegistry,
    normalize_doi,
    normalize_openalex_id,
    stable_id,
)


# ---------------------------------------------------------------------------
# DOI normalization
# ---------------------------------------------------------------------------

def test_normalize_doi_strips_resolver():
    assert normalize_doi("https://doi.org/10.1038/nature12345") == "10.1038/nature12345"


def test_normalize_doi_dx_prefix():
    assert normalize_doi("https://dx.doi.org/10.1038/nature12345") == "10.1038/nature12345"


def test_normalize_doi_lowercases():
    assert normalize_doi("10.1038/NATURE12345") == "10.1038/nature12345"


def test_normalize_doi_none_on_empty():
    assert normalize_doi(None) is None
    assert normalize_doi("") is None
    assert normalize_doi("   ") is None


# ---------------------------------------------------------------------------
# OpenAlex ID normalization
# ---------------------------------------------------------------------------

def test_normalize_openalex_strips_url():
    assert normalize_openalex_id("https://openalex.org/W2741809807") == "W2741809807"


def test_normalize_openalex_uppercases():
    assert normalize_openalex_id("w2741809807") == "W2741809807"


def test_normalize_openalex_none_on_empty():
    assert normalize_openalex_id(None) is None
    assert normalize_openalex_id("") is None


# ---------------------------------------------------------------------------
# stable_id: DOI preferred over OpenAlex ID
# ---------------------------------------------------------------------------

def test_stable_id_prefers_doi():
    paper = PaperRecord(
        openalex_id="W2741809807",
        doi="https://doi.org/10.1038/nature12345",
    )
    sid = stable_id(paper)
    assert sid == "doi:10.1038/nature12345"


def test_stable_id_falls_back_to_openalex():
    paper = PaperRecord(openalex_id="W9999999999")
    sid = stable_id(paper)
    assert sid == "oa:W9999999999"


# ---------------------------------------------------------------------------
# Deduplication
# ---------------------------------------------------------------------------

def test_registry_deduplicates_same_doi():
    registry = SourceRegistry()
    p1 = PaperRecord(openalex_id="W1111", doi="10.1038/test", title="Paper A", year=2020)
    p2 = PaperRecord(openalex_id="W2222", doi="https://doi.org/10.1038/test", title="Paper A", year=2020)
    registry.register(p1)
    registry.register(p2)
    # Same normalized DOI → deduplicated
    assert len(registry) == 1


def test_registry_deduplicates_same_openalex_id():
    registry = SourceRegistry()
    p1 = PaperRecord(openalex_id="https://openalex.org/W5555")
    p2 = PaperRecord(openalex_id="W5555")
    registry.register(p1)
    registry.register(p2)
    assert len(registry) == 1


def test_registry_different_ids_not_merged():
    registry = SourceRegistry()
    p1 = PaperRecord(openalex_id="W1111", title="Paper A")
    p2 = PaperRecord(openalex_id="W2222", title="Paper B")
    registry.register(p1)
    registry.register(p2)
    assert len(registry) == 2


def test_registry_similar_titles_not_merged():
    """Two papers with similar titles but different IDs must NOT be merged."""
    registry = SourceRegistry()
    p1 = PaperRecord(openalex_id="W1001", title="Deep learning for medical imaging")
    p2 = PaperRecord(openalex_id="W1002", title="Deep learning for medical imaging")
    registry.register(p1)
    registry.register(p2)
    # Different openalex_id → different stable_id → NOT merged
    assert len(registry) == 2


def test_registry_records_title_conflict():
    registry = SourceRegistry()
    p1 = PaperRecord(openalex_id="W1111", doi="10.1038/test", title="Paper A", year=2020)
    p2 = PaperRecord(openalex_id="W2222", doi="10.1038/test", title="Paper B", year=2021)
    registry.register(p1)
    sid = registry.register(p2)
    conflicts = registry.conflicts(sid)
    assert any("Title mismatch" in c for c in conflicts)
    assert any("Year mismatch" in c for c in conflicts)


def test_registered_source_not_verified():
    """Registering a source does not set any verified status on the PaperRecord."""
    registry = SourceRegistry()
    paper = PaperRecord(openalex_id="W9999")
    registry.register(paper)
    retrieved = registry.get("oa:W9999")
    # PaperRecord has no 'verified' field — this is intentional
    assert not hasattr(retrieved, "verified")
