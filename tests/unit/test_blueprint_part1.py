import ast
from pathlib import Path

import pytest
from pydantic import ValidationError

from verilit.models import (
    Claim,
    EvidenceSpan,
    LiteratureBrief,
    PaperRecord,
    VerificationOutcome,
    VerificationResult,
)
from verilit.orchestrator import Orchestrator
from verilit.verify.abstain import EvidenceStats, apply_abstention_policy, build_abstention
from verilit.verify.claim_verifier import DeterministicVerifier
from verilit.verify.evidence import normalize_text, normalized_word_count
from verilit.verify.final import FinalReportValidator
from verilit.verify.identity import SourceRegistry, normalize_doi, validate_doi, validate_openalex_id
from verilit.verify.numeric import analyze_claim, content_word_recall


def paper(openalex_id="W100", abstract=None, doi="10.1234/test", title="A study", year=2025, retracted=False):
    return PaperRecord(
        openalex_id=openalex_id,
        doi=doi,
        title=title,
        year=year,
        abstract=abstract,
        is_retracted=retracted,
    )


def claim(claim_id, text="The treatment improved outcomes by 20 percent in the study.",
          source="W100", quote="The treatment improved outcomes by 20 percent in the study."):
    return Claim(
        claim_id=claim_id,
        claim_text=text,
        source_paper_id=source,
        evidence_span=EvidenceSpan(
            paper_openalex_id=source,
            span_text=quote,
            char_start=0,
            char_end=len(quote),
        ),
    )


def test_final_rejects_fabricated_appended_sentence():
    registry = SourceRegistry()
    registry.register(paper(abstract="The treatment improved outcomes by 20 percent in the study."))
    approved = claim("C0001")
    brief = LiteratureBrief(
        research_question="Did the treatment improve outcomes?",
        thematic_summary="The treatment improved outcomes.",
        evidence_statements=[{
            "text": "The treatment helps people. It cures every disease in all populations.",
            "claim_ids": ["C0001"],
            "source_paper_ids": ["W100"],
        }],
    )
    result = FinalReportValidator().validate(
        brief,
        registry,
        ["C0001"],
        [approved],
    )
    assert not result.valid
    assert any("unsupported factual sentence" in error for error in result.errors)


def test_claim_id_collision_rejected_then_accepted():
    registry = SourceRegistry()
    registry.register(paper(abstract="The treatment improved outcomes by 20 percent in the study."))
    rejected = claim("C0001", text="The treatment caused every disease to disappear.",
                      quote="This quote is not in the registered source abstract.")
    accepted = claim("C0002")
    result = Orchestrator(registry).run_m5("Did the treatment improve outcomes?", [rejected, accepted])
    assert result.verification_results[0].outcome == VerificationOutcome.REJECTED
    assert result.verification_results[1].outcome == VerificationOutcome.ACCEPTED
    assert result.verification_results[1].claim_id == "C0001" or result.verification_results[1].claim_id == "C0002"


def test_claim_id_collision_accepted_then_rejected():
    registry = SourceRegistry()
    registry.register(paper(abstract="The treatment improved outcomes by 20 percent in the study."))
    accepted = claim("C0001")
    rejected = claim("C0002", text="The treatment caused every disease to disappear.",
                     quote="This quote is not in the registered source abstract.")
    result = Orchestrator(registry).run_m5("Did the treatment improve outcomes?", [accepted, rejected])
    assert result.verification_results[0].claim_id == "C0001"
    assert result.verification_results[1].claim_id == "C0002"


def test_duplicate_claim_ids_rejected():
    registry = SourceRegistry()
    registry.register(paper(abstract="The treatment improved outcomes by 20 percent in the study."))
    with pytest.raises(ValueError, match="Duplicate"):
        Orchestrator(registry).run_m5(
            "Did the treatment improve outcomes?",
            [claim("DUP"), claim("DUP")],
        )


def test_registry_mutation_is_blocked():
    source = paper(abstract="Stable abstract.")
    with pytest.raises(Exception):
        source.abstract = "Mutated abstract."


def test_registry_hash_verified():
    registry = SourceRegistry()
    registry.register(paper(abstract="Stable abstract."))
    assert registry.verify_abstract_hash("oa:W100")


def test_doi_normalization_and_validation():
    assert normalize_doi("https://doi.org/10.1038/NATURE12345.") == "10.1038/nature12345"
    assert validate_doi("10.1038/nature12345")
    assert not validate_doi("not-a-doi")


def test_openalex_format_validation():
    assert validate_openalex_id("W2741809807")
    assert not validate_openalex_id("not-an-openalex-id")


def test_session_citation_id_and_deduplication():
    registry = SourceRegistry()
    assert registry.register(paper(openalex_id="W100")) == "doi:10.1234/test"
    assert registry.register(paper(openalex_id="W100")) == "doi:10.1234/test"
    assert registry.get("S001").openalex_id == "W100"
    assert len(registry) == 1


def test_retracted_source():
    registry = SourceRegistry()
    registry.register(paper(retracted=True))
    assert len(registry.retracted_sources()) == 1


def test_normalization_unifies_unicode_case_whitespace_and_dashes():
    assert normalize_text("Efficient ﬁnding — ２０") == "efficient finding - 20"
    assert normalized_word_count("A small evidence fragment") == 4


def test_evidence_span_minimum_is_not_claimed_by_verifier():
    registry = SourceRegistry()
    abstract = "One sentence has enough evidence words for the verification policy."
    registry.register(paper(abstract=abstract))
    short = claim("C1", text="Evidence words.", source="W100",
                  quote="Evidence words.")
    result = DeterministicVerifier(registry).verify_claim(short)
    assert result.outcome == VerificationOutcome.REJECTED


def test_numeric_number_mismatch():
    result = analyze_claim("The dose was 300 mg.", "The dose was 200 mg.")
    assert not result.accepted
    assert result.reason == "NUMBER_NOT_IN_SPAN"


def test_entity_downgrade():
    result = analyze_claim("Pfizer improved outcomes.", "A company improved outcomes.")
    assert not result.accepted
    assert result.reason == "ENTITY_NOT_IN_SPAN"


def test_low_overlap():
    result = analyze_claim("Quantum penguins govern Martian oceans.", "A treatment improved outcomes.")
    assert not result.accepted
    assert result.reason == "LOW_OVERLAP"


def test_rejection_shingle_in_final_report():
    registry = SourceRegistry()
    registry.register(paper(abstract="The treatment improved outcomes by 20 percent in the study."))
    rejected_text = "The treatment caused every disease to disappear completely across all populations."
    approved = claim("C0001")
    brief = LiteratureBrief(
        research_question="Did the treatment improve outcomes?",
        thematic_summary="A finding.",
        evidence_statements=[{
            "text": rejected_text,
            "claim_ids": ["C0001"],
            "source_paper_ids": ["W100"],
        }],
    )
    result = FinalReportValidator().validate(
        brief,
        registry,
        ["C0001"],
        [approved],
        rejected_claim_ids=["C0001"],
    )
    assert not result.valid


def test_limited_evidence_abstention_template():
    results = [
        VerificationResult(claim_text="one", source_paper_id="W100", outcome=VerificationOutcome.ACCEPTED),
    ]
    brief = apply_abstention_policy(
        "Main question",
        results,
        source_count=1,
        queries=("treatment outcomes",),
        retrieved_papers=2,
        papers_with_abstracts=1,
    )
    assert brief.is_abstention
    assert "LIMITED EVIDENCE" in (brief.abstention_reason or "")


def test_zero_subquestion_abstention():
    brief = apply_abstention_policy(
        "Sub-question",
        [],
        source_count=0,
        sub_question=True,
    )
    assert brief.is_abstention
    assert "sub-question" in (brief.abstention_reason or "")


def test_verifier_package_import_purity():
    forbidden = ("requests", "watsonx", "ibm_watsonx", "langchain", "openai")
    verify_dir = Path("verilit") / "verify"
    for path in verify_dir.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
        imported_roots = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported_roots.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported_roots.add(node.module.split(".")[0])
        assert not (imported_roots & set(forbidden)), (path, imported_roots)
