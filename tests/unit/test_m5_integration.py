from verilit.models import (
    Claim,
    EvidenceSpan,
    PaperRecord,
)
from verilit.orchestrator import Orchestrator
from verilit.verify.identity import SourceRegistry


def test_m5_pipeline_runs_verifier_before_synthesis():
    paper = PaperRecord(
        openalex_id="W100",
        doi="10.1234/m5",
        title="M5 paper",
        year=2025,
        abstract="The treatment improved outcomes by 20%.",
    )
    claim = Claim(
        claim_text="Outcomes improved by 20%.",
        source_paper_id="W100",
        evidence_span=EvidenceSpan(
            paper_openalex_id="W100",
            span_text="improved outcomes by 20%",
            char_start=14,
            char_end=38,
        ),
    )
    registry = SourceRegistry()
    registry.register(paper)
    result = Orchestrator(registry).run_m5(
        "Did the treatment improve outcomes?",
        [claim],
    )
    assert len(result.verification_results) == 1
    assert result.brief.is_abstention is False
    assert result.validated is True
