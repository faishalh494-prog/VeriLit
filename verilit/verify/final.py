"""Independent deterministic final-report validator."""

from __future__ import annotations

from pydantic import BaseModel
import re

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

        url_re = re.compile(r"https?://|www\.|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
        doi_re = re.compile(r"\b10\.\d{4,9}/\S+", re.IGNORECASE)
        rejected_texts = [
            result.claim_text
            for result in (verification_results or [])
            if result.outcome == VerificationOutcome.REJECTED
        ]
        if url_re.search(report.thematic_summary) or doi_re.search(report.thematic_summary):
            errors.append("Thematic summary contains untrusted URL, DOI or email text.")
        thematic_words = re.findall(r"\b[\w'-]+\b", report.thematic_summary.lower())
        for start in range(max(0, len(thematic_words) - 7)):
            shingle = " ".join(thematic_words[start:start + 8])
            for rejected_text in rejected_texts:
                rejected_words = re.findall(r"\b[\w'-]+\b", rejected_text.lower())
                for rejected_start in range(max(0, len(rejected_words) - 7)):
                    if shingle == " ".join(rejected_words[rejected_start:rejected_start + 8]):
                        errors.append("Thematic summary contains rejected-claim text.")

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

                factual_text = statement.text
                if url_re.search(factual_text) or doi_re.search(factual_text):
                    errors.append(f"Evidence statement {index} contains untrusted URL, DOI or email text.")

                # Independently inspect every sentence. No appended sentence
                # inherits approval from another sentence in the statement.
                from verilit.verify.numeric import content_word_recall

                referenced_claims = []
                for claim_id in statement.claim_ids:
                    if approved_claims is not None:
                        for candidate_index, claim in enumerate(approved_claims):
                            candidate_id = claim.claim_id if claim.claim_id is not None else candidate_index
                            if candidate_id == claim_id:
                                referenced_claims.append(claim)
                sentence_units = [
                    item.strip()
                    for item in re.split(r"(?<=[.!?])\s+", factual_text.strip())
                    if item.strip()
                ]
                for sentence in sentence_units:
                    grounded = any(
                        content_word_recall(sentence, claim.claim_text) >= 0.5
                        or content_word_recall(sentence, claim.evidence_span.span_text) >= 0.5
                        for claim in referenced_claims
                        if claim.evidence_span is not None
                    )
                    if not grounded:
                        errors.append(
                            f"Evidence statement {index} contains an unsupported factual sentence."
                        )

                rejected_shingle_sources = []
                rejected_shingle_sources.extend(rejected_texts)
                if rejected_claim_ids is not None and approved_claims is not None:
                    rejected_shingle_sources = [
                        claim.claim_text
                        for claim_index, claim in enumerate(approved_claims)
                        if (claim.claim_id if claim.claim_id is not None else claim_index) in rejected
                    ]
                words = re.findall(r"\b[\w'-]+\b", factual_text.lower())
                for start in range(max(0, len(words) - 7)):
                    shingle = " ".join(words[start:start + 8])
                    for rejected_text in rejected_shingle_sources:
                        rejected_words = re.findall(r"\b[\w'-]+\b", rejected_text.lower())
                        for rejected_start in range(max(0, len(rejected_words) - 7)):
                            if shingle == " ".join(rejected_words[rejected_start:rejected_start + 8]):
                                errors.append(
                                    f"Evidence statement {index} contains rejected-claim text."
                                )

                if approved_claims is not None:
                    for claim_id in statement.claim_ids:
                        claim = next(
                            (
                                candidate
                                for candidate_index, candidate in enumerate(approved_claims)
                                if (candidate.claim_id if candidate.claim_id is not None else candidate_index) == claim_id
                            ),
                            None,
                        )
                        if claim is not None:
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
                            if approved_claims is not None:
                                claim = next(
                                    (
                                        candidate
                                        for candidate_index, candidate in enumerate(approved_claims)
                                        if (candidate.claim_id if candidate.claim_id is not None else candidate_index) == claim_id
                                    ),
                                    None,
                                )
                                if claim is None:
                                    continue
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
