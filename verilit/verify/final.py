"""Independent deterministic final-report validator."""

from __future__ import annotations

from pydantic import BaseModel

from verilit.models import (
    Claim,
    LiteratureBrief,
    VerificationOutcome,
    VerificationResult,
)
from verilit.verify.identity import (
    SourceRegistry,
    normalize_doi,
    normalize_openalex_id,
)


class FinalValidationResult(BaseModel):
    valid: bool
    is_valid: bool
    errors: list[str] = []
    safe_abstention: bool = False


class FinalReportValidator:
    def validate(
        self,
        report: LiteratureBrief,
        registry: SourceRegistry,
        approved_claim_ids: set[int] | list[int],
        approved_claims: list[Claim] | None = None,
        *,
        rejected_claim_ids: set[int] | list[int] | None = None,
        verification_results: list[VerificationResult] | None = None,
    ) -> FinalValidationResult:
        errors: list[str] = []
        approved = set(approved_claim_ids)
        rejected = set(rejected_claim_ids or [])

        try:
            LiteratureBrief.model_validate(report.model_dump())
        except Exception as exc:
            errors.append("Report does not match the LiteratureBrief schema.")
            return FinalValidationResult(valid=False, is_valid=False, errors=errors, safe_abstention=True)

        if report.is_abstention:
            if report.evidence_statements:
                errors.append("Abstention cannot contain evidence statements.")
            if not report.abstention_reason:
                errors.append("Abstention is missing a reason.")
        else:
            if not report.evidence_statements and not report.is_abstention:
                errors.append("Non-abstention report has no evidence statements.")

            for index, statement in enumerate(report.evidence_statements):
                if not statement.claim_ids:
                    errors.append(f"Evidence statement {index} has no claim ID.")
                for claim_id in statement.claim_ids:
                    if claim_id not in approved:
                        errors.append(f"Evidence statement {index} references unknown or unapproved claim ID {claim_id}.")
                    if claim_id in rejected:
                        errors.append(f"Evidence statement {index} references rejected claim ID {claim_id}.")

                if approved_claims is not None:
                    for claim_id in statement.claim_ids:
                        if 0 <= claim_id < len(approved_claims):
                            claim = approved_claims[claim_id]
                            if statement.text != claim.claim_text and claim.claim_text not in statement.text:
                                errors.append(
                                    f"Evidence statement {index} is not grounded in claim ID {claim_id}."
                                )

                if not statement.source_paper_ids:
                    errors.append(f"Evidence statement {index} has no source citation.")
                for source_id in statement.source_paper_ids:
                    paper = self._resolve_paper(source_id, registry)
                    if paper is None:
                        errors.append(f"Evidence statement {index} has unknown source ID {source_id}.")
                    elif statement.claim_ids:
                        for claim_id in statement.claim_ids:
                            if approved_claims is not None and 0 <= claim_id < len(approved_claims):
                                claim = approved_claims[claim_id]
                                norm_claim = normalize_openalex_id(claim.source_paper_id)
                                norm_source = normalize_openalex_id(source_id)
                                norm_claim_doi = normalize_doi(claim.source_paper_id)
                                norm_source_doi = normalize_doi(source_id)
                                if norm_source_doi and norm_claim_doi:
                                    matches = norm_source_doi == norm_claim_doi
                                else:
                                    matches = bool(norm_claim and norm_source and norm_claim == norm_source)
                                if not matches:
                                    errors.append(
                                        f"Citation-to-source mapping mismatch for claim ID {claim_id}."
                                    )

        valid = not errors
        return FinalValidationResult(
            valid=valid,
            is_valid=valid,
            errors=errors,
            safe_abstention=not valid,
        )

    def validate_report(self, *args, **kwargs) -> FinalValidationResult:
        return self.validate(*args, **kwargs)

    @staticmethod
    def _resolve_paper(source_id: str, registry: SourceRegistry):
        norm_oa = normalize_openalex_id(source_id)
        if norm_oa:
            paper = registry.get(f"oa:{norm_oa}")
            if paper is not None:
                return paper
        norm_doi = normalize_doi(source_id)
        if norm_doi:
            paper = registry.get(f"doi:{norm_doi}")
            if paper is not None:
                return paper
        for sid in registry.all_ids():
            paper = registry.get(sid)
            if paper is None:
                continue
            if norm_oa and normalize_openalex_id(paper.openalex_id) == norm_oa:
                return paper
            if norm_doi and normalize_doi(paper.doi) == norm_doi:
                return paper
        return None


def safe_abstention(question: str, reason: str) -> LiteratureBrief:
    return LiteratureBrief(
        research_question=question,
        thematic_summary="No verified evidence was available.",
        is_abstention=True,
        abstention_reason=reason[:500],
        approved_claim_count=0,
        total_candidate_count=0,
    )


FinalValidator = FinalReportValidator
