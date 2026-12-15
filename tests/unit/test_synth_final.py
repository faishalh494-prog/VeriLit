from dataclasses import dataclass

from verilit.agents.synthesizer import GroundedSynthesizer
from verilit.models import (
    Claim,
    EvidenceSpan,
    LiteratureBrief,
    SemanticAssessment,
    SemanticSupport,
    VerificationOutcome,
    VerificationResult,
)
from verilit.verify.final import FinalReportValidator, safe_abstention
from verilit.verify.identity import SourceRegistry
from verilit.models import PaperRecord


def make_paper():
    return PaperRecord(
        openalex_id="W123",
        doi="10.1234/test",
        title="Test paper",
        year=2025,
        abstract="The dose was 200mg.",
        authors=["A"],
    )


def make_claim():
    return Claim(
        claim_text="The dose was 200mg.",
        source_paper_id="W123",
        evidence_span=EvidenceSpan(
            paper_openalex_id="W123",
            span_text="The dose was 200mg.",
            char_start=0,
            char_end=19,
        ),
    )


def make_registry():
    registry = SourceRegistry()
    registry.register(make_paper())
    return registry


def accepted_result():
    return VerificationResult(
        claim_text="The dose was 200mg.",
        source_paper_id="W123",
        outcome=VerificationOutcome.ACCEPTED,
    )


def assessment(support=SemanticSupport.FULLY_SUPPORTED):
    return SemanticAssessment(
        claim_text="The dose was 200mg.",
        support=support,
    )


def test_synthesizer_deterministic_fallback():
    brief = GroundedSynthesizer().synthesize(
        "What dose was used?",
        [make_claim()],
        [accepted_result()],
        [assessment()],
        make_registry(),
    )
    assert not brief.is_abstention
    assert brief.evidence_statements[0].claim_ids == [0]
    assert brief.evidence_statements[0].source_paper_ids == ["W123"]


def test_synthesizer_excludes_rejected_claims():
    rejected = VerificationResult(
        claim_text="Fabricated.",
        source_paper_id="W123",
        outcome=VerificationOutcome.REJECTED,
    )
    brief = GroundedSynthesizer().synthesize(
        "What dose was used?",
        [make_claim()],
        [rejected],
        [assessment(SemanticSupport.FULLY_SUPPORTED)],
        make_registry(),
    )
    assert brief.is_abstention
    assert brief.evidence_statements == []


def test_synthesizer_excludes_not_supported_semantics():
    brief = GroundedSynthesizer().synthesize(
        "What dose was used?",
        [make_claim()],
        [accepted_result()],
        [assessment(SemanticSupport.NOT_SUPPORTED)],
        make_registry(),
    )
    assert brief.is_abstention


def test_synthesizer_preserves_not_assessed_limitation():
    brief = GroundedSynthesizer().synthesize(
        "What dose was used?",
        [make_claim()],
        [accepted_result()],
        [assessment(SemanticSupport.NOT_ASSESSED)],
        make_registry(),
    )
    assert "not assessed" in (brief.qualifications_and_limitations or "").lower()


def test_empty_evidence_abstains():
    brief = GroundedSynthesizer().synthesize(
        "What dose was used?",
        [],
        [],
        [],
        make_registry(),
    )
    assert brief.is_abstention
    assert brief.approved_claim_count == 0


@dataclass
class Response:
    generated_text: str


class MockClient:
    def __init__(self, text):
        self.text = text
        self.call_count = 0

    def generate(self, prompt, *, system_prompt=None):
        self.call_count += 1
        return Response(self.text)


def test_synthesizer_uses_one_bounded_llm_call():
    client = MockClient(
        '{"thematic_summary":"The evidence reports a dose.",'
        '"evidence_statements":[{"text":"The dose was 200mg.","claim_ids":[0]}]}'
    )
    brief = GroundedSynthesizer(client).synthesize(
        "What dose was used?",
        [make_claim()],
        [accepted_result()],
        [assessment()],
        make_registry(),
    )
    assert client.call_count == 1
    assert brief.evidence_statements[0].claim_ids == [0]


def test_valid_final_report_passes():
    brief = GroundedSynthesizer().synthesize(
        "What dose was used?",
        [make_claim()],
        [accepted_result()],
        [assessment()],
        make_registry(),
    )
    result = FinalReportValidator().validate(
        brief,
        make_registry(),
        [0],
        [make_claim()],
    )
    assert result.valid


def test_unknown_claim_id_fails():
    brief = LiteratureBrief(
        research_question="What dose was used?",
        thematic_summary="A finding from evidence.",
        evidence_statements=[
            {
                "text": "The dose was 200mg.",
                "claim_ids": [99],
                "source_paper_ids": ["W123"],
            }
        ],
    )
    result = FinalReportValidator().validate(brief, make_registry(), [0], [make_claim()])
    assert not result.valid


def test_rejected_claim_id_fails():
    brief = LiteratureBrief(
        research_question="What dose was used?",
        thematic_summary="A finding from evidence.",
        evidence_statements=[
            {
                "text": "The dose was 200mg.",
                "claim_ids": [0],
                "source_paper_ids": ["W123"],
            }
        ],
    )
    result = FinalReportValidator().validate(
        brief,
        make_registry(),
        [0],
        [make_claim()],
        rejected_claim_ids=[0],
    )
    assert not result.valid


def test_fabricated_doi_fails():
    brief = LiteratureBrief(
        research_question="What dose was used?",
        thematic_summary="A finding from evidence.",
        evidence_statements=[
            {
                "text": "The dose was 200mg.",
                "claim_ids": [0],
                "source_paper_ids": ["W123"],
            }
        ],
    )
    registry = make_registry()
    claim = make_claim()
    claim.evidence_span.paper_openalex_id = "W123"
    brief.evidence_statements[0].source_paper_ids = ["10.9999/fabricated"]
    result = FinalReportValidator().validate(brief, registry, [0], [claim])
    assert not result.valid


def test_invalid_abstention_fails():
    brief = LiteratureBrief(
        research_question="What dose was used?",
        thematic_summary="Evidence claim.",
        is_abstention=True,
        evidence_statements=[
            {
                "text": "The dose was 200mg.",
                "claim_ids": [0],
                "source_paper_ids": ["W123"],
            }
        ],
    )
    result = FinalReportValidator().validate(brief, make_registry(), [0], [make_claim()])
    assert not result.valid


def test_safe_abstention_helper():
    brief = safe_abstention("What dose was used?", "No approved claims.")
    assert brief.is_abstention
    assert brief.approved_claim_count == 0


def test_final_rejects_unsupported_thematic_summary_even_when_evidence_statement_is_valid():
    report = GroundedSynthesizer().synthesize(
        "What dose was used?", [make_claim()], [accepted_result()], [assessment()], make_registry()
    )
    report.thematic_summary = "The intervention reduced mortality by 50 percent across all populations."
    result = FinalReportValidator().validate(report, make_registry(), [0], [make_claim()])
    assert not result.valid
    assert any("thematic_summary" in error for error in result.errors)


def test_final_rejects_unsupported_overview():
    report = GroundedSynthesizer().synthesize(
        "What dose was used?", [make_claim()], [accepted_result()], [assessment()], make_registry()
    )
    report.overview = "The intervention eliminated all adverse events."
    result = FinalReportValidator().validate(report, make_registry(), [0], [make_claim()])
    assert not result.valid
    assert any("overview" in error for error in result.errors)


def test_final_rejects_unsupported_comparison_and_conclusion_fields():
    report = GroundedSynthesizer().synthesize(
        "What dose was used?", [make_claim()], [accepted_result()], [assessment()], make_registry()
    )
    report.agreements = ["All studies independently confirmed a 50 percent mortality reduction."]
    report.differences = ["The placebo group had zero adverse events."]
    result = FinalReportValidator().validate(report, make_registry(), [0], [make_claim()])
    assert not result.valid


def test_final_rejects_rejected_claim_leakage_in_summary():
    report = GroundedSynthesizer().synthesize(
        "What dose was used?", [make_claim()], [accepted_result()], [assessment()], make_registry()
    )
    rejected_text = "The experimental therapy cured every participant across all clinical sites."
    report.thematic_summary = rejected_text
    rejected = VerificationResult(
        claim_text=rejected_text,
        source_paper_id="W123",
        outcome=VerificationOutcome.REJECTED,
        claim_id="R0001",
    )
    result = FinalReportValidator().validate(
        report, make_registry(), [0], [make_claim()],
        rejected_claim_ids=["R0001"], verification_results=[accepted_result(), rejected],
    )
    assert not result.valid


def test_final_rejects_claim_span_that_does_not_match_registered_abstract():
    claim = make_claim()
    claim.evidence_span.char_start = 1
    report = GroundedSynthesizer().synthesize(
        "What dose was used?", [make_claim()], [accepted_result()], [assessment()], make_registry()
    )
    result = FinalReportValidator().validate(report, make_registry(), [0], [claim])
    assert not result.valid
    assert any("evidence span" in error for error in result.errors)


def test_final_rejects_unapproved_factual_limitations():
    report = GroundedSynthesizer().synthesize(
        "What dose was used?", [make_claim()], [accepted_result()], [assessment()], make_registry()
    )
    report.qualifications_and_limitations = "The trial included 900 participants and lasted 18 months."
    result = FinalReportValidator().validate(report, make_registry(), [0], [make_claim()])
    assert not result.valid


def test_final_rejects_report_without_approved_claim_records():
    report = LiteratureBrief(
        research_question="What dose was used?",
        thematic_summary="The dose was 200mg.",
        evidence_statements=[{
            "text": "The dose was 200mg.",
            "claim_ids": [0],
            "source_paper_ids": ["W123"],
        }],
    )
    result = FinalReportValidator().validate(report, make_registry(), [0], None)
    assert not result.valid


def test_final_rejects_untrusted_doi_in_narrative():
    report = GroundedSynthesizer().synthesize(
        "What dose was used?", [make_claim()], [accepted_result()], [assessment()], make_registry()
    )
    report.thematic_summary = "The dose was 200mg. See DOI 10.9999/fabricated."
    result = FinalReportValidator().validate(report, make_registry(), [0], [make_claim()])
    assert not result.valid
