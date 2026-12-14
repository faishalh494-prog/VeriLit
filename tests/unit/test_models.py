"""
Unit tests for verilit.models — M2
"""
import pytest
from pydantic import ValidationError
from verilit.models import (
    Claim,
    ClaimStatus,
    EvidenceSpan,
    PaperRecord,
    ResearchRequest,
    SearchPlan,
    SearchQuery,
)


# ---------------------------------------------------------------------------
# ResearchRequest
# ---------------------------------------------------------------------------

def test_valid_research_request():
    req = ResearchRequest(question="What are recent advances in CRISPR gene editing?")
    assert req.question == "What are recent advances in CRISPR gene editing?"
    assert req.max_papers == 6  # default


def test_research_request_strips_whitespace():
    req = ResearchRequest(question="  climate change effects on coral reefs  ")
    assert req.question == "climate change effects on coral reefs"


def test_research_request_too_short():
    with pytest.raises(ValidationError):
        ResearchRequest(question="short")


def test_research_request_blank_whitespace():
    with pytest.raises(ValidationError):
        ResearchRequest(question="          ")


def test_research_request_max_papers_bounded():
    req = ResearchRequest(question="deep learning for medical imaging studies", max_papers=4)
    assert req.max_papers == 4

def test_research_request_max_papers_exceeds_bound():
    with pytest.raises(ValidationError):
        ResearchRequest(question="deep learning for medical imaging studies", max_papers=15)


# ---------------------------------------------------------------------------
# PaperRecord
# ---------------------------------------------------------------------------

def test_valid_paper_record():
    paper = PaperRecord(
        openalex_id="W2741809807",
        doi="https://doi.org/10.1038/nature12345",
        title="Advances in CRISPR gene editing",
        authors=["Alice Smith", "Bob Jones"],
        year=2023,
        abstract="This paper describes...",
        cited_by_count=42,
    )
    assert paper.openalex_id == "W2741809807"
    assert paper.year == 2023
    assert paper.abstract == "This paper describes..."


def test_paper_record_missing_optional_fields():
    # title, doi, abstract, year all optional
    paper = PaperRecord(openalex_id="W9999")
    assert paper.doi is None
    assert paper.title is None
    assert paper.abstract is None
    assert paper.year is None
    assert paper.authors == []


def test_paper_record_blank_openalex_id_rejected():
    with pytest.raises(ValidationError):
        PaperRecord(openalex_id="   ")


def test_paper_record_missing_openalex_id_rejected():
    with pytest.raises(ValidationError):
        PaperRecord()  # openalex_id is required


# ---------------------------------------------------------------------------
# EvidenceSpan and Claim status distinction
# ---------------------------------------------------------------------------

def test_evidence_span_keeps_exact_text():
    span = EvidenceSpan(
        paper_openalex_id="W2741809807",
        span_text="CRISPR-Cas9 achieved 95% efficiency in targeted gene knockout.",
    )
    assert span.span_text == "CRISPR-Cas9 achieved 95% efficiency in targeted gene knockout."


def test_claim_starts_unverified():
    claim = Claim(
        claim_text="CRISPR showed high efficiency.",
        source_paper_id="W2741809807",
    )
    assert claim.status == ClaimStatus.UNVERIFIED


def test_span_verified_distinct_from_semantically_supported():
    assert ClaimStatus.SPAN_VERIFIED != ClaimStatus.SEMANTICALLY_SUPPORTED


def test_claim_with_evidence_span():
    span = EvidenceSpan(
        paper_openalex_id="W2741809807",
        span_text="CRISPR-Cas9 achieved 95% efficiency.",
    )
    claim = Claim(
        claim_text="CRISPR showed 95% efficiency.",
        source_paper_id="W2741809807",
        evidence_span=span,
        status=ClaimStatus.SPAN_VERIFIED,
    )
    assert claim.status == ClaimStatus.SPAN_VERIFIED
    assert claim.evidence_span is not None
    assert claim.evidence_span.span_text != claim.claim_text  # separate fields


def test_all_claim_statuses_defined():
    statuses = {s.value for s in ClaimStatus}
    assert "UNVERIFIED" in statuses
    assert "SPAN_VERIFIED" in statuses
    assert "SEMANTICALLY_SUPPORTED" in statuses
    assert "ABSTAIN" in statuses
