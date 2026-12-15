"""Grounded literature synthesizer for deterministically approved claims."""

from __future__ import annotations

import json
import logging
from typing import Optional, Protocol

from verilit.models import (
    Claim,
    EvidenceStatement,
    LiteratureBrief,
    SemanticAssessment,
    SemanticSupport,
    VerificationOutcome,
    VerificationResult,
)
from verilit.verify.identity import SourceRegistry, normalize_doi, normalize_openalex_id

logger = logging.getLogger(__name__)


class LLMClient(Protocol):
    def generate(self, prompt: str, *, system_prompt: Optional[str] = None) -> object:
        ...


_SYSTEM_PROMPT = """\
You synthesize a grounded literature brief only from the supplied approved claims.
Return ONLY valid JSON:
{"thematic_summary":"...", "evidence_statements":[{"text":"...","claim_ids":[0],"has_semantic_limitation":false}], "qualifications_and_limitations":"..."}
Do not add papers, authors, DOI values, publication years, citations, or findings.
Reference only supplied claim_ids. Preserve qualifications and uncertainty.
"""


class GroundedSynthesizer:
    def __init__(self, client: Optional[LLMClient] = None) -> None:
        self._client = client

    def synthesize(
        self,
        research_question: Optional[str] = None,
        approved_claims: Optional[list[Claim]] = None,
        verification_results: Optional[list[VerificationResult]] = None,
        semantic_assessments: Optional[list[SemanticAssessment]] = None,
        registry: Optional[SourceRegistry] = None,
        *,
        question: Optional[str] = None,
        claims: Optional[list[Claim]] = None,
        results: Optional[list[VerificationResult]] = None,
        assessments: Optional[list[SemanticAssessment]] = None,
        source_registry: Optional[SourceRegistry] = None,
        revision_errors: Optional[list[str]] = None,
    ) -> LiteratureBrief:
        research_question = research_question or question
        approved_claims = approved_claims or claims or []
        verification_results = verification_results or results or []
        semantic_assessments = semantic_assessments or assessments or []
        registry = registry or source_registry
        if not research_question:
            return LiteratureBrief(
                research_question="[unspecified]",
                thematic_summary="No verified evidence was available.",
                is_abstention=True,
                abstention_reason="Research question is missing.",
                approved_claim_count=0,
                total_candidate_count=len(approved_claims),
            )
        if registry is None:
            return LiteratureBrief(
                research_question=research_question,
                thematic_summary="No verified evidence was available.",
                is_abstention=True,
                abstention_reason="Trusted source registry is unavailable.",
                approved_claim_count=0,
                total_candidate_count=len(approved_claims),
            )

        eligible: list[tuple[int, Claim, Optional[SemanticAssessment]]] = []
        for original_index, claim in enumerate(approved_claims):
            source = registry.resolve(claim.source_paper_id)
            if source is not None and source.is_retracted:
                continue
            result = (
                verification_results[original_index]
                if original_index < len(verification_results)
                else None
            )
            assessment = (
                semantic_assessments[original_index]
                if original_index < len(semantic_assessments)
                else None
            )
            if result is not None and result.outcome != VerificationOutcome.ACCEPTED:
                continue
            if assessment is not None and assessment.support == SemanticSupport.NOT_SUPPORTED:
                continue
            eligible.append((original_index, claim, assessment))

        if not eligible:
            return LiteratureBrief(
                research_question=research_question,
                thematic_summary="No verified evidence remained eligible for synthesis.",
                is_abstention=True,
                abstention_reason="No deterministic and semantically eligible claims remain.",
                approved_claim_count=0,
                total_candidate_count=len(approved_claims),
            )

        approved_claim_count = len(eligible)
        if self._client is not None:
            brief = self._try_synthesize_with_llm(
                research_question,
                eligible,
                registry,
                len(approved_claims),
            )
            if brief is not None:
                return brief

        statements: list[EvidenceStatement] = []
        limitations: list[str] = []
        for claim_index, (approved_index, claim, assessment) in enumerate(eligible):
            stable_id = claim.claim_id if claim.claim_id is not None else approved_index
            limitation = (
                assessment is not None
                and assessment.support in {
                    SemanticSupport.PARTIALLY_SUPPORTED,
                    SemanticSupport.NOT_ASSESSED,
                }
            )
            if assessment is not None and assessment.support == SemanticSupport.NOT_ASSESSED:
                limitations.append("Semantic support was not assessed for at least one included claim.")
            elif assessment is not None and assessment.support == SemanticSupport.PARTIALLY_SUPPORTED:
                limitations.append("At least one included claim received partial semantic support.")
            statements.append(EvidenceStatement(
                text=claim.claim_text,
                claim_ids=[stable_id] if isinstance(stable_id, int) else [stable_id],
                claim_texts=[claim.claim_text],
                source_paper_ids=[claim.source_paper_id],
                has_semantic_limitation=limitation,
            ))

        summary = "Evidence-backed findings: " + " ".join(
            statement.text for statement in statements
        )
        limitation_text = " ".join(dict.fromkeys(limitations)) or (
            "Evidence is limited to retrieved paper abstracts; no full-text analysis was performed."
        )
        return LiteratureBrief(
            research_question=research_question,
            thematic_summary=summary[:4000],
            overview=summary[:120],
            evidence_statements=statements,
            qualifications_and_limitations=limitation_text[:2000],
            approved_claim_count=approved_claim_count,
            total_candidate_count=len(approved_claims),
        )

    def _try_synthesize_with_llm(
        self,
        research_question: str,
        eligible: list[tuple[int, Claim, Optional[SemanticAssessment]]],
        registry: SourceRegistry,
        total_candidate_count: int,
    ) -> Optional[LiteratureBrief]:
        items = []
        for local_id, (_, claim, assessment) in enumerate(eligible):
            stable_id = claim.claim_id if claim.claim_id is not None else local_id
            items.append({
                "id": stable_id,
                "claim_text": claim.claim_text,
                "evidence_quote": claim.evidence_span.span_text if claim.evidence_span else "",
                "source_paper_id": claim.source_paper_id,
                "semantic_support": (
                    assessment.support.value if assessment is not None
                    else SemanticSupport.NOT_ASSESSED.value
                ),
            })
        prompt = json.dumps(
            {"research_question": research_question, "approved_claims": items},
            ensure_ascii=False,
        )
        try:
            response = self._client.generate(prompt, system_prompt=_SYSTEM_PROMPT)
            raw = response.generated_text
            start = raw.find("{")
            end = raw.rfind("}")
            data = json.loads(raw[start:end + 1]) if start >= 0 and end > start else None
            if not isinstance(data, dict):
                return None
            summary = data.get("thematic_summary")
            raw_statements = data.get("evidence_statements")
            if not isinstance(summary, str) or not isinstance(raw_statements, list):
                return None
            statements: list[EvidenceStatement] = []
            limitations: list[str] = []
            for item in raw_statements:
                if not isinstance(item, dict):
                    continue
                ids = item.get("claim_ids")
                text = item.get("text")
                if not isinstance(ids, list) or not isinstance(text, str):
                    continue
                if not ids:
                    continue
                id_to_claim = {
                    (claim.claim_id if claim.claim_id is not None else local_id): (claim, assessment)
                    for local_id, (_, claim, assessment) in enumerate(eligible)
                }
                if any(claim_id not in id_to_claim for claim_id in ids):
                    continue
                source_ids = []
                claim_texts = []
                for claim_id in ids:
                    claim = id_to_claim[claim_id][0]
                    claim_texts.append(claim.claim_text)
                    if claim.source_paper_id not in source_ids:
                        source_ids.append(claim.source_paper_id)
                semantic_limitation = any(
                    id_to_claim[claim_id][1] is not None
                    and id_to_claim[claim_id][1].support in {
                        SemanticSupport.PARTIALLY_SUPPORTED,
                        SemanticSupport.NOT_ASSESSED,
                    }
                    for claim_id in ids
                )
                if semantic_limitation:
                    for claim_id in ids:
                        entry = id_to_claim.get(claim_id)
                        if entry is None or entry[1] is None:
                            continue
                        if entry[1].support == SemanticSupport.NOT_ASSESSED:
                            limitations.append("Semantic support was not assessed for at least one included claim.")
                        elif entry[1].support == SemanticSupport.PARTIALLY_SUPPORTED:
                            limitations.append("At least one included claim received partial semantic support.")
                statements.append(EvidenceStatement(
                    text=text,
                    claim_ids=ids,
                    claim_texts=claim_texts,
                    source_paper_ids=source_ids,
                    has_semantic_limitation=semantic_limitation,
                ))
            if not statements:
                return None
            # Limitations are system-authored, not model-authored. The model
            # cannot add unsupported methodology or scope claims here.
            qualification = " ".join(dict.fromkeys(limitations)) or (
                "Evidence is limited to retrieved paper abstracts; no full-text analysis was performed."
            )
            return LiteratureBrief(
                research_question=research_question,
                thematic_summary=summary,
                evidence_statements=statements,
                qualifications_and_limitations=qualification or None,
                approved_claim_count=len(eligible),
                total_candidate_count=total_candidate_count,
            )
        except Exception as exc:  # noqa: BLE001
            logger.error("Grounded synthesizer client error (%s); using deterministic fallback.", type(exc).__name__)
            return None


LiteratureSynthesizer = GroundedSynthesizer
