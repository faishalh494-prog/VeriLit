import pytest

from verilit.models import (
    Claim,
    EvidenceSpan,
    PaperRecord,
    RejectionReason,
    VerificationOutcome,
)
from verilit.verify.claim_verifier import DeterministicVerifier
from verilit.verify.identity import SourceRegistry


def make_paper(
    openalex_id="W123",
    doi="10.1234/test",
    abstract="Participants in this study received 200mg and showed a significant 15% improvement.",
):
    return PaperRecord(
        openalex_id=openalex_id,
        doi=doi,
        title="Test",
        year=2025,
        abstract=abstract,
    )


def make_claim(paper, quote=None, claim_text=None, start=0, end=None):
    quote = quote or "Participants in this study received 200mg and showed"
    if start == 0:
        found = paper.abstract.find(quote)
        if found >= 0:
            start = found
    end = end if end is not None else start + len(quote)
    return Claim(
        claim_text=claim_text or "The group received 200mg.",
        source_paper_id=paper.openalex_id,
        evidence_span=EvidenceSpan(
            paper_openalex_id=paper.openalex_id,
            span_text=quote,
            char_start=start,
            char_end=end,
        ),
    )


def registry_for(paper):
    registry = SourceRegistry()
    registry.register(paper)
    return registry


def test_valid_claim_is_accepted():
    paper = make_paper()
    quote = "Participants in this study received 200mg and showed"
    start = paper.abstract.index(quote)
    claim = make_claim(paper, quote=quote, start=start)
    claim.evidence_span.char_end = start + len(quote)
    claim.claim_text = "The dose was 200mg."
    result = DeterministicVerifier(registry_for(paper)).verify_claim(claim)
    assert result.outcome == VerificationOutcome.ACCEPTED


@pytest.mark.parametrize("source_id", ["W999", "", "https://openalex.org/W999"])
def test_unknown_or_missing_source_is_rejected(source_id):
    paper = make_paper()
    claim = make_claim(paper)
    claim.source_paper_id = source_id
    claim.evidence_span.paper_openalex_id = source_id or paper.openalex_id
    result = DeterministicVerifier(registry_for(paper)).verify_claim(claim)
    assert result.outcome == VerificationOutcome.REJECTED
    assert result.rejection_reason in {
        RejectionReason.SOURCE_IDENTITY_MISSING,
        RejectionReason.SOURCE_NOT_IN_REGISTRY,
    }


def test_end_exclusive_offset_is_valid():
    paper = make_paper()
    quote = "Participants in this study received 200mg and showed"
    start = paper.abstract.index(quote)
    claim = make_claim(paper, quote=quote, claim_text="Dose was 200mg.", start=start)
    claim.evidence_span.char_end = start + len(quote)
    result = DeterministicVerifier(registry_for(paper)).verify_claim(claim)
    assert result.outcome == VerificationOutcome.ACCEPTED


@pytest.mark.parametrize("start,end", [(-1, 5), (3, 3), (0, 999)])
def test_invalid_offsets_are_rejected(start, end):
    paper = make_paper()
    claim = make_claim(paper)
    claim.evidence_span.char_start = start
    claim.evidence_span.char_end = end
    result = DeterministicVerifier(registry_for(paper)).verify_claim(claim)
    assert result.outcome == VerificationOutcome.REJECTED
    assert result.rejection_reason == RejectionReason.SPAN_OFFSET_INVALID


def test_wrong_quote_is_rejected():
    paper = make_paper()
    claim = make_claim(paper, quote="300mg", claim_text="Dose was 300mg.", start=0, end=5)
    result = DeterministicVerifier(registry_for(paper)).verify_claim(claim)
    assert result.outcome == VerificationOutcome.REJECTED
    assert result.rejection_reason in {RejectionReason.SPAN_TEXT_MISMATCH, RejectionReason.NUMERIC_UNSUPPORTED}


def test_wrong_paper_attribution_is_rejected():
    paper = make_paper()
    claim = make_claim(paper)
    claim.evidence_span.paper_openalex_id = "W456"
    result = DeterministicVerifier(registry_for(paper)).verify_claim(claim)
    assert result.outcome == VerificationOutcome.REJECTED
    assert result.rejection_reason == RejectionReason.CROSS_PAPER_ATTRIBUTION


def test_numeric_mismatch_is_rejected():
    paper = make_paper()
    claim = make_claim(paper)
    claim.claim_text = "Dose was 300mg."
    result = DeterministicVerifier(registry_for(paper)).verify_claim(claim)
    assert result.outcome == VerificationOutcome.REJECTED
    assert result.rejection_reason == RejectionReason.NUMBER_NOT_IN_SPAN


def test_percentage_mismatch_is_rejected():
    paper = make_paper()
    quote = "Participants in this study received 200mg and showed"
    start = paper.abstract.index(quote)
    claim = make_claim(paper, quote=quote, claim_text="Improvement was 16%.", start=start)
    claim.evidence_span.char_end = start + len(quote)
    result = DeterministicVerifier(registry_for(paper)).verify_claim(claim)
    assert result.outcome == VerificationOutcome.REJECTED
    assert result.rejection_reason == RejectionReason.NUMBER_NOT_IN_SPAN


def test_unit_mismatch_is_rejected():
    paper = make_paper()
    claim = make_claim(paper)
    claim.claim_text = "The dose was 200kg."
    result = DeterministicVerifier(registry_for(paper)).verify_claim(claim)
    assert result.outcome == VerificationOutcome.REJECTED
    assert result.rejection_reason == RejectionReason.NUMBER_NOT_IN_SPAN


def test_ambiguous_number_is_flagged():
    paper = make_paper()
    quote = "Participants in this study received 200mg and showed"
    start = paper.abstract.index(quote)
    claim = make_claim(paper, quote=quote, claim_text="About 200mg was received.", start=start)
    claim.evidence_span.char_end = start + len(quote)
    result = DeterministicVerifier(registry_for(paper)).verify_claim(claim)
    assert result.outcome == VerificationOutcome.FLAGGED


def test_doi_registry_lookup_accepts_normalized_doi():
    paper = make_paper(openalex_id="WDOI", doi="https://doi.org/10.1234/TEST")
    registry = registry_for(paper)
    claim = make_claim(paper)
    claim.source_paper_id = "WDOI"
    result = DeterministicVerifier(registry).verify_claim(claim)
    assert result.outcome == VerificationOutcome.ACCEPTED


def test_repeatability():
    paper = make_paper()
    claim = make_claim(paper)
    verifier = DeterministicVerifier(registry_for(paper))
    first = verifier.verify_claim(claim)
    second = verifier.verify_claim(claim)
    assert first == second
