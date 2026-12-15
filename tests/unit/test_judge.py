from dataclasses import dataclass

from verilit.agents.judge import SemanticJudge, _parse_judge_response
from verilit.models import (
    Claim,
    EvidenceSpan,
    SemanticSupport,
    VerificationOutcome,
    VerificationResult,
)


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


def make_claim(text="Caffeine improved attention.", source="W123"):
    return Claim(
        claim_text=text,
        source_paper_id=source,
        evidence_span=EvidenceSpan(
            paper_openalex_id=source,
            span_text="Caffeine improved attention by 15%.",
            char_start=0,
            char_end=36,
        ),
    )


def accepted():
    return VerificationResult(
        claim_text="Caffeine improved attention.",
        source_paper_id="W123",
        outcome=VerificationOutcome.ACCEPTED,
    )


def rejected():
    return VerificationResult(
        claim_text="Caffeine improved attention.",
        source_paper_id="W123",
        outcome=VerificationOutcome.REJECTED,
    )


def test_supported_assessment():
    client = MockClient('{"assessments":[{"id":0,"support":"FULLY_SUPPORTED","support_fragment":"Caffeine improved attention","note":"Supported"}]}')
    assessments = SemanticJudge(client).assess([make_claim()], [accepted()])
    assert assessments[0].support == SemanticSupport.FULLY_SUPPORTED
    assert client.call_count == 1


def test_partially_supported_assessment():
    client = MockClient('{"assessments":[{"id":0,"support":"PARTIALLY_SUPPORTED","support_fragment":"Caffeine improved attention"}]}')
    result = SemanticJudge(client).assess([make_claim()], [accepted()])
    assert result[0].support == SemanticSupport.PARTIALLY_SUPPORTED


def test_not_supported_assessment():
    client = MockClient('{"assessments":[{"id":0,"support":"NOT_SUPPORTED","support_fragment":"Caffeine improved attention"}]}')
    result = SemanticJudge(client).assess([make_claim()], [accepted()])
    assert result[0].support == SemanticSupport.NOT_SUPPORTED


def test_rejected_claim_never_sent_to_judge():
    client = MockClient('{"assessments":[{"id":0,"support":"FULLY_SUPPORTED"}]}')
    result = SemanticJudge(client).assess([make_claim()], [rejected()])
    assert result[0].support == SemanticSupport.NOT_ASSESSED
    assert client.call_count == 0


def test_unknown_assessment_id_is_not_assessed():
    result = _parse_judge_response(
        '{"assessments":[{"id":99,"support":"FULLY_SUPPORTED"}]}',
        1,
        ["Caffeine improved attention."],
    )
    assert result[0].support == SemanticSupport.NOT_ASSESSED


def test_duplicate_assessment_id_is_not_assessed():
    result = _parse_judge_response(
        '{"assessments":[{"id":0,"support":"FULLY_SUPPORTED"},{"id":0,"support":"NOT_SUPPORTED"}]}',
        1,
    )
    assert result[0].support == SemanticSupport.NOT_ASSESSED


def test_missing_assessment_is_not_assessed():
    result = _parse_judge_response('{"assessments":[]}', 1)
    assert result[0].support == SemanticSupport.NOT_ASSESSED


def test_malformed_output_falls_back():
    client = MockClient("not json")
    result = SemanticJudge(client).assess([make_claim()], [accepted()])
    assert result[0].support == SemanticSupport.NOT_ASSESSED


def test_provider_failure_falls_back():
    class FailingClient:
        def generate(self, prompt, *, system_prompt=None):
            raise RuntimeError("provider unavailable")

    result = SemanticJudge(FailingClient()).assess([make_claim()], [accepted()])
    assert result[0].support == SemanticSupport.NOT_ASSESSED


def test_claim_and_results_length_mismatch_fallback():
    client = MockClient('{"assessments":[{"id":0,"support":"FULLY_SUPPORTED"}]}')
    result = SemanticJudge(client).assess([make_claim()], [])
    assert result[0].support == SemanticSupport.NOT_ASSESSED
    assert client.call_count == 0


def test_assessment_does_not_mutate_provenance():
    claim = make_claim()
    before = claim.model_copy(deep=True)
    client = MockClient('{"assessments":[{"id":0,"support":"FULLY_SUPPORTED"}]}')
    SemanticJudge(client).assess([claim], [accepted()])
    assert claim.source_paper_id == before.source_paper_id
    assert claim.evidence_span == before.evidence_span
