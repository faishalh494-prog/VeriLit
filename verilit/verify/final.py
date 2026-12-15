"""Independent deterministic final-report validator.

The validator is intentionally conservative: it verifies provenance and
claim-level support against the immutable source registry. It does not claim
to establish scientific truth beyond the supplied abstract evidence.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from pydantic import BaseModel, Field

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
from verilit.verify.numeric import content_word_recall, numbers_match, entity_tokens


class FinalValidationResult(BaseModel):
    valid: bool
    is_valid: bool
    errors: list[str] = Field(default_factory=list)
    safe_abstention: bool = False


_URL_OR_CONTACT = re.compile(
    r"https?://|www\.|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", re.IGNORECASE
)
_DOI = re.compile(r"\b10\.\d{4,9}/\S+", re.IGNORECASE)
_WORDS = re.compile(r"\b[\w'-]+\b")
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")
_SAFE_ABSTENTION_TEXT = {
    "No verified evidence was available.",
    "No verified evidence was available.",
    "No verified evidence remained eligible for synthesis.",
}
_SAFE_SCOPE_SENTENCES = {
    "Evidence is limited to retrieved paper abstracts; no full-text analysis was performed.",
    "No full-text analysis was performed.",
    "This is not a systematic review.",
    "Semantic support was not assessed for at least one included claim.",
    "At least one included claim received partial semantic support.",
    "Semantic support was partial or not assessed.",
}


def _claim_identifier(claim: Claim, index: int) -> str | int:
    return claim.claim_id if claim.claim_id is not None else index


def _normal_words(value: str) -> list[str]:
    return [w.casefold() for w in _WORDS.findall(value or "")]


def _sentences(value: str) -> list[str]:
    return [part.strip() for part in _SENTENCE_SPLIT.split(value or "") if part.strip()]


def _flatten_strings(value: object) -> Iterable[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for nested in value.values():
            yield from _flatten_strings(nested)
    elif isinstance(value, (list, tuple)):
        for nested in value:
            yield from _flatten_strings(nested)


class FinalReportValidator:
    """Validate every factual report field against approved source claims."""

    def validate(
        self,
        report: LiteratureBrief,
        registry: SourceRegistry,
        approved_claim_ids: set[int | str] | list[int | str],
        approved_claims: list[Claim] | None = None,
        *,
        rejected_claim_ids: set[int | str] | list[int | str] | None = None,
        verification_results: list[VerificationResult] | None = None,
    ) -> FinalValidationResult:
        errors: list[str] = []
        approved_ids = set(approved_claim_ids)
        rejected_ids = set(rejected_claim_ids or [])
        claims = list(approved_claims or [])
        claim_by_id = {
            _claim_identifier(claim, index): claim
            for index, claim in enumerate(claims)
        }

        if len(claim_by_id) != len(claims):
            errors.append("Approved claims contain duplicate stable claim IDs.")
        if approved_ids.intersection(rejected_ids):
            errors.append("A claim ID is simultaneously marked approved and rejected.")

        try:
            LiteratureBrief.model_validate(report.model_dump())
        except Exception:
            return FinalValidationResult(
                valid=False,
                is_valid=False,
                errors=["Report does not match the LiteratureBrief schema."],
                safe_abstention=True,
            )

        rejected_texts = [
            item.claim_text
            for item in (verification_results or [])
            if item.outcome != VerificationOutcome.ACCEPTED
        ]
        rejected_texts.extend(
            claim.claim_text
            for index, claim in enumerate(claims)
            if _claim_identifier(claim, index) in rejected_ids
        )

        # Abstention is a safe terminal output and must not carry factual claims.
        if report.is_abstention:
            if report.evidence_statements:
                errors.append("Abstention cannot contain evidence statements.")
            if not (report.abstention_reason or "").strip():
                errors.append("Abstention is missing a reason.")
            if report.approved_claim_count != 0:
                errors.append("Abstention must report zero approved claims.")
            if report.thematic_summary not in _SAFE_ABSTENTION_TEXT:
                errors.append("Abstention contains non-standard narrative text.")
            return self._result(errors)

        if not report.evidence_statements:
            errors.append("Non-abstention report has no evidence statements.")
        if not claims and report.evidence_statements:
            errors.append("Approved claim records are required to validate a factual report.")

        # Validate each accepted claim's actual source span against the
        # immutable registered abstract before allowing it into a report.
        for claim_id, claim in claim_by_id.items():
            self._validate_claim_span(claim_id, claim, registry, errors)

        for index, statement in enumerate(report.evidence_statements):
            if not statement.claim_ids:
                errors.append(f"Evidence statement {index} has no claim ID.")
            referenced: list[tuple[str | int, Claim]] = []
            for claim_id in statement.claim_ids:
                if claim_id not in approved_ids:
                    errors.append(
                        f"Evidence statement {index} references unknown or unapproved claim ID {claim_id}."
                    )
                if claim_id in rejected_ids:
                    errors.append(f"Evidence statement {index} references rejected claim ID {claim_id}.")
                claim = claim_by_id.get(claim_id)
                if claim is None:
                    errors.append(f"Evidence statement {index} cannot resolve claim ID {claim_id}.")
                else:
                    referenced.append((claim_id, claim))

            if not statement.source_paper_ids:
                errors.append(f"Evidence statement {index} has no source citation.")
            resolved_sources = {}
            for source_id in statement.source_paper_ids:
                paper = self._resolve_paper(source_id, registry)
                if paper is None:
                    errors.append(f"Evidence statement {index} has unknown source ID {source_id}.")
                else:
                    resolved_sources[source_id] = paper
                    if paper.is_retracted:
                        errors.append(f"Evidence statement {index} cites a retracted source.")

            for claim_id, claim in referenced:
                claim_paper = registry.resolve(claim.source_paper_id)
                if claim_paper is None:
                    errors.append(f"Approved claim {claim_id} points to an unknown source.")
                    continue
                if not any(
                    self._same_source(claim_paper.openalex_id, source_id)
                    or self._same_source(claim_paper.doi or "", source_id)
                    for source_id in statement.source_paper_ids
                ):
                    errors.append(
                        f"Citation-to-source mapping mismatch for claim ID {claim_id}."
                    )

            self._validate_grounded_text(
                f"Evidence statement {index}",
                statement.text,
                [claim for _, claim in referenced],
                errors,
            )
            self._reject_leakage(
                f"Evidence statement {index}", statement.text, rejected_texts, errors
            )

        # Every narrative field that can carry factual statements is checked.
        narrative_fields: list[tuple[str, str]] = [
            ("thematic_summary", report.thematic_summary),
            ("overview", report.overview or ""),
        ]
        narrative_fields.extend(("agreements", value) for value in report.agreements)
        narrative_fields.extend(("differences", value) for value in report.differences)
        narrative_fields.extend(
            ("sub_question_summaries", value)
            for value in _flatten_strings(report.sub_question_summaries)
        )
        narrative_fields.extend(
            ("comparison_table", value)
            for value in _flatten_strings(report.comparison_table)
        )

        for field_name, text in narrative_fields:
            if not text.strip():
                continue
            self._validate_grounded_text(
                field_name, text, list(claim_by_id.values()), errors
            )
            self._reject_leakage(field_name, text, rejected_texts, errors)
            self._reject_untrusted_markers(field_name, text, errors)

        # Method/scope notes are deliberately constrained to known, neutral
        # system statements; model-authored factual limitations are not trusted.
        if report.qualifications_and_limitations:
            for sentence in _sentences(report.qualifications_and_limitations):
                if sentence not in _SAFE_SCOPE_SENTENCES:
                    errors.append(
                        "Qualifications/limitations contain an unapproved factual statement."
                    )
                    break
        if report.evidence_coverage_note not in {
            "Evidence is limited to paper abstracts retrieved from OpenAlex. "
            "No full-text analysis was performed. This is not a systematic review.",
            "Evidence coverage is limited to the source records retrieved for this run.",
        }:
            errors.append("Evidence coverage note is not an approved scope statement.")

        # Counts are checked when claims are available; counts are metadata, not prose.
        if report.approved_claim_count > len(claims):
            errors.append("Approved claim count exceeds the approved claim records supplied.")
        if report.total_candidate_count < report.approved_claim_count:
            errors.append("Total candidate count is lower than the approved claim count.")

        return self._result(errors)

    def _validate_claim_span(
        self,
        claim_id: str | int,
        claim: Claim,
        registry: SourceRegistry,
        errors: list[str],
    ) -> None:
        if claim.evidence_span is None:
            errors.append(f"Approved claim {claim_id} has no evidence span.")
            return
        claim_paper = registry.resolve(claim.source_paper_id)
        span_paper = registry.resolve(claim.evidence_span.paper_openalex_id)
        if claim_paper is None or span_paper is None:
            errors.append(f"Approved claim {claim_id} references an unknown source.")
            return
        if self._normal_id(claim_paper.openalex_id) != self._normal_id(span_paper.openalex_id):
            errors.append(f"Approved claim {claim_id} evidence span belongs to another source.")
        abstract = span_paper.abstract
        if not abstract:
            errors.append(f"Approved claim {claim_id} source has no abstract to verify its span.")
            return
        span = claim.evidence_span
        if span.char_start is None or span.char_end is None:
            errors.append(f"Approved claim {claim_id} evidence span offsets are missing.")
            return
        if span.char_end <= span.char_start or span.char_end > len(abstract):
            errors.append(f"Approved claim {claim_id} evidence span offsets are out of range.")
            return
        if abstract[span.char_start:span.char_end] != span.span_text:
            errors.append(f"Approved claim {claim_id} evidence span does not match the registered abstract.")
        if not (0 <= abstract.find(span.span_text) == span.char_start):
            errors.append(f"Approved claim {claim_id} evidence span does not point to the exact source occurrence.")

    def _validate_grounded_text(
        self,
        field_name: str,
        text: str,
        claims: list[Claim],
        errors: list[str],
    ) -> None:
        if _URL_OR_CONTACT.search(text) or _DOI.search(text):
            errors.append(f"{field_name} contains an unverified URL, DOI, or email.")
        if not claims:
            errors.append(f"{field_name} has no approved evidence available for grounding.")
            return
        for sentence in _sentences(text):
            # Editorial framing is not a factual claim. Remove it before
            # measuring overlap so it cannot dilute the actual factual clause.
            sentence = re.sub(r"^Evidence-backed findings\s*:\s*", "", sentence, flags=re.IGNORECASE).strip()
            if not sentence:
                continue
            if sentence.casefold().strip(" :") in {"evidence-backed findings", "findings"}:
                continue
            supported = False
            for claim in claims:
                span = claim.evidence_span.span_text if claim.evidence_span else ""
                if (
                    content_word_recall(sentence, claim.claim_text) >= 0.60
                    or (span and content_word_recall(sentence, span) >= 0.60)
                ):
                    if span:
                        nums_ok, _ = numbers_match(sentence, span)
                        if nums_ok:
                            missing_entities = [
                                entity for entity in entity_tokens(sentence)
                                if entity.casefold() not in span.casefold()
                            ]
                            if not missing_entities:
                                supported = True
                                break
                    elif not entity_tokens(sentence):
                        supported = True
                        break
            if not supported:
                errors.append(f"{field_name} contains an unsupported factual sentence.")

    @staticmethod
    def _reject_leakage(
        field_name: str,
        text: str,
        rejected_texts: list[str],
        errors: list[str],
    ) -> None:
        candidate = " ".join(_normal_words(text))
        for rejected in rejected_texts:
            rejected_norm = " ".join(_normal_words(rejected))
            if not rejected_norm:
                continue
            # Catch exact short claims and any shared eight-word sequence.
            if len(rejected_norm.split()) >= 4 and rejected_norm in candidate:
                errors.append(f"{field_name} contains rejected-claim text.")
                return
            candidate_words = candidate.split()
            rejected_words = rejected_norm.split()
            if len(rejected_words) >= 8:
                candidate_shingles = {
                    tuple(candidate_words[i:i + 8])
                    for i in range(max(0, len(candidate_words) - 7))
                }
                if any(
                    tuple(rejected_words[i:i + 8]) in candidate_shingles
                    for i in range(max(0, len(rejected_words) - 7))
                ):
                    errors.append(f"{field_name} contains rejected-claim text.")
                    return

    @staticmethod
    def _reject_untrusted_markers(field_name: str, text: str, errors: list[str]) -> None:
        if _URL_OR_CONTACT.search(text) or _DOI.search(text):
            errors.append(f"{field_name} contains an unverified URL, DOI, or email.")

    @staticmethod
    def _normal_id(value: str) -> str:
        return normalize_openalex_id(value) or normalize_doi(value) or value.strip().casefold()

    @classmethod
    def _same_source(cls, left: str, right: str) -> bool:
        return cls._normal_id(left) == cls._normal_id(right)

    @staticmethod
    def _resolve_paper(source_id: str, registry: SourceRegistry):
        return registry.resolve(source_id)

    @staticmethod
    def _result(errors: list[str]) -> FinalValidationResult:
        return FinalValidationResult(
            valid=not errors,
            is_valid=not errors,
            errors=errors,
            safe_abstention=bool(errors),
        )

    def validate_report(self, *args, **kwargs) -> FinalValidationResult:
        return self.validate(*args, **kwargs)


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
