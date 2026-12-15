"""
VeriLit — verilit/verify/claim_verifier.py

Deterministic Verifier — M5.

Independently verifies every candidate Claim from the Evidence Reader before
it may enter the Synthesizer.

Authority: This component is the SOLE deterministic authority for provenance
and structural validity. It never makes LLM calls, network calls, or external
service requests. Its output is reproducible from the same structured inputs.

Checks performed for each Claim (in order):

  A. Source identity — the claim's source_paper_id must exist in the SourceRegistry
     and have a valid stable identifier.

  B. Evidence span — the EvidenceSpan must be present, have valid end-exclusive
     offsets, and the original abstract at [char_start:char_end] must equal the
     stored span_text exactly.

  C. Numeric consistency — every numeric value in the claim_text must appear in
     the evidence_quote. When parsing is ambiguous, the claim is FLAGGED rather
     than silently accepted.

  D. Citation consistency — the source_paper_id must exist in the registry and
     the span must reference the same paper_openalex_id as source_paper_id.

Outcomes:
  ACCEPTED — passed all checks; eligible for synthesis.
  REJECTED — failed one or more checks with a clear RejectionReason.
  FLAGGED  — deterministic checks could not safely resolve an issue.

No LLM. No network. No fuzzy matching.
"""

from __future__ import annotations

import logging
import re
from typing import Optional

from verilit.models import (
    Claim,
    ClaimStatus,
    RejectionReason,
    VerificationOutcome,
    VerificationResult,
)
from verilit.verify.identity import (
    SourceRegistry,
    normalize_doi,
    normalize_openalex_id,
)
from verilit.verify.evidence import verify_exact_span, normalize_text, normalized_word_count
from verilit.verify.numeric import analyze_claim

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Numeric extraction helpers
# ---------------------------------------------------------------------------

# Matches integers, decimals, negatives, percentages:
# e.g. "15%", "-3.14", "200mg" (the numeric part), "0.001"
_NUMERIC_RE = re.compile(r'-?\d+(?:\.\d+)?(?:\s*%)?')


def _extract_numbers(text: str) -> list[str]:
    """
    Return a list of raw numeric tokens (with optional % suffix) from text.

    Tokens are stripped and deduplicated while preserving order.
    """
    seen: set[str] = set()
    result: list[str] = []
    for m in _NUMERIC_RE.finditer(text):
        token = m.group().strip()
        if token not in seen:
            seen.add(token)
            result.append(token)
    return result


def _numbers_grounded_in_quote(claim_text: str, evidence_quote: str) -> tuple[bool, Optional[str]]:
    """
    Check that every numeric token in claim_text appears in evidence_quote.

    Returns (True, None) if all numerics are grounded.
    Returns (False, missing_token) if a numeric in the claim is absent from the quote.
    Returns (True, None) when claim has no numerics (nothing to check).

    Uses exact string containment — no tolerance or approximation.
    When a numeric appears in the claim but not the quote, the claim MUST be rejected.
    """
    ambiguous = re.search(
        r"\b(approximately|about|roughly|around|more than|less than|over|under)\b",
        claim_text,
        re.IGNORECASE,
    )
    if ambiguous:
        # Ambiguous wording is conservatively resolved only if already present
        # verbatim in the evidence; otherwise the caller will reject/flag it.
        if ambiguous.group(0).lower() not in evidence_quote.lower():
            return False, ambiguous.group(0)

    claim_nums = _extract_numbers(claim_text)
    if not claim_nums:
        return True, None
    for num in claim_nums:
        if num not in evidence_quote:
            return False, num

    unit_re = re.compile(
        r"-?\d+(?:\.\d+)?\s*(%|mg|kg|g|ml|l|mmol|mol|mM|ms|mm|cm|m|s|hours?|days?|weeks?|months?|years?)\b",
        re.IGNORECASE,
    )
    claim_units = [m.group(0).strip().lower() for m in unit_re.finditer(claim_text)]
    quote_units = [m.group(0).strip().lower() for m in unit_re.finditer(evidence_quote)]
    for unit in claim_units:
        if unit not in quote_units:
            return False, unit
    return True, None


# ---------------------------------------------------------------------------
# Individual check functions
# ---------------------------------------------------------------------------

def _check_source_identity(
    claim: Claim,
    registry: SourceRegistry,
) -> Optional[VerificationResult]:
    """
    Returns a REJECTED result if source identity is invalid or unknown.
    Returns None if the check passes.
    """
    if not claim.source_paper_id or not claim.source_paper_id.strip():
        return VerificationResult(
            claim_text=claim.claim_text,
            source_paper_id=claim.source_paper_id or "",
            outcome=VerificationOutcome.REJECTED,
            rejection_reason=RejectionReason.SOURCE_IDENTITY_MISSING,
            note="source_paper_id is empty or missing.",
        )

    found = False
    norm_doi = normalize_doi(claim.source_paper_id)
    if norm_doi:
        found = registry.get(f"doi:{norm_doi}") is not None

    norm_id = normalize_openalex_id(claim.source_paper_id)
    if not found and norm_id:
        found = registry.is_registered(f"oa:{norm_id}")

    if not found:
        for sid in registry.all_ids():
            entry_paper = registry.get(sid)
            if entry_paper is None:
                continue
            if norm_id and normalize_openalex_id(entry_paper.openalex_id) == norm_id:
                found = True
                break
            if norm_doi and normalize_doi(entry_paper.doi) == norm_doi:
                found = True
                break

    if not found:
        return VerificationResult(
            claim_text=claim.claim_text,
            source_paper_id=claim.source_paper_id,
            outcome=VerificationOutcome.REJECTED,
            rejection_reason=RejectionReason.SOURCE_NOT_IN_REGISTRY,
            note="source_paper_id not found in source registry.",
        )
    paper = _get_paper_from_registry(claim.source_paper_id, registry)
    if paper is not None and paper.is_retracted:
        return VerificationResult(
            claim_text=claim.claim_text,
            source_paper_id=claim.source_paper_id,
            outcome=VerificationOutcome.REJECTED,
            rejection_reason=RejectionReason.RETRACTED_SOURCE,
            note="Source record is marked retracted.",
        )
    return None


def _check_evidence_span(
    claim: Claim,
    registry: SourceRegistry,
) -> Optional[VerificationResult]:
    """
    Returns a REJECTED result if the evidence span is invalid.
    Returns None if the check passes.

    Checks:
    - EvidenceSpan must be present.
    - char_start and char_end must both be set.
    - char_start >= 0, char_end > char_start (end-exclusive).
    - paper_openalex_id on the span must match source_paper_id.
    - The original abstract at [char_start:char_end] must equal span_text exactly.
    """
    span = claim.evidence_span
    if span is None:
        return VerificationResult(
            claim_text=claim.claim_text,
            source_paper_id=claim.source_paper_id,
            outcome=VerificationOutcome.REJECTED,
            rejection_reason=RejectionReason.SPAN_MISSING,
            note="Evidence span is missing.",
        )

    # Cross-paper attribution check.
    if span.paper_openalex_id != claim.source_paper_id:
        # Also check normalized versions.
        norm_span = normalize_openalex_id(span.paper_openalex_id)
        norm_src = normalize_openalex_id(claim.source_paper_id)
        if norm_span != norm_src:
            return VerificationResult(
                claim_text=claim.claim_text,
                source_paper_id=claim.source_paper_id,
                outcome=VerificationOutcome.REJECTED,
                rejection_reason=RejectionReason.CROSS_PAPER_ATTRIBUTION,
                note=(
                    f"Span paper_openalex_id does not match claim source_paper_id."
                ),
            )

    # Offset validity.
    if span.char_start is None or span.char_end is None:
        return VerificationResult(
            claim_text=claim.claim_text,
            source_paper_id=claim.source_paper_id,
            outcome=VerificationOutcome.REJECTED,
            rejection_reason=RejectionReason.SPAN_OFFSET_INVALID,
            note="char_start or char_end is None.",
        )
    if span.char_start < 0 or span.char_end <= span.char_start:
        return VerificationResult(
            claim_text=claim.claim_text,
            source_paper_id=claim.source_paper_id,
            outcome=VerificationOutcome.REJECTED,
            rejection_reason=RejectionReason.SPAN_OFFSET_INVALID,
            note=f"Invalid offsets: char_start={span.char_start}, char_end={span.char_end}.",
        )

    # Retrieve the original abstract from the registry.
    source_paper = _get_paper_from_registry(claim.source_paper_id, registry)
    if source_paper is None or not source_paper.abstract:
        # Cannot verify without the original abstract — flag rather than blindly accept.
        return VerificationResult(
            claim_text=claim.claim_text,
            source_paper_id=claim.source_paper_id,
            outcome=VerificationOutcome.FLAGGED,
            rejection_reason=RejectionReason.OTHER,
            note="Original abstract not available for span verification.",
        )

    abstract = source_paper.abstract
    if span.char_end > len(abstract):
        return VerificationResult(
            claim_text=claim.claim_text,
            source_paper_id=claim.source_paper_id,
            outcome=VerificationOutcome.REJECTED,
            rejection_reason=RejectionReason.SPAN_OFFSET_INVALID,
            note=f"char_end={span.char_end} exceeds abstract length={len(abstract)}.",
        )

    valid, reason = verify_exact_span(source_paper, span)
    if not valid:
        if reason == "SPAN_TEXT_MISMATCH":
            for sid in registry.all_ids():
                other = registry.get(sid)
                if other is None or other.openalex_id == source_paper.openalex_id:
                    continue
                if not other.abstract or not other.abstract_sha256:
                    continue
                other_valid, _ = verify_exact_span(other, span)
                if other_valid:
                    reason = "SPAN_IN_OTHER_SOURCE"
                    break
        reason_enum = (
            RejectionReason.SPAN_IN_OTHER_SOURCE if reason == "SPAN_IN_OTHER_SOURCE"
            else RejectionReason.SPAN_TOO_SHORT if reason == "SPAN_TOO_SHORT"
            else RejectionReason.ABSTRACT_MUTATION if reason == "ABSTRACT_MUTATION"
            else RejectionReason.SPAN_OFFSET_INVALID if reason == "SPAN_OFFSET_INVALID"
            else RejectionReason.SPAN_TEXT_MISMATCH
        )
        return VerificationResult(
            claim_text=claim.claim_text,
            source_paper_id=claim.source_paper_id,
            outcome=VerificationOutcome.REJECTED,
            rejection_reason=reason_enum,
            note=f"Evidence verification failed: {reason}.",
        )

    if normalized_word_count(span.span_text) < 8:
        return VerificationResult(
            claim_text=claim.claim_text,
            source_paper_id=claim.source_paper_id,
            outcome=VerificationOutcome.REJECTED,
            rejection_reason=RejectionReason.SPAN_TOO_SHORT,
            note="Evidence span contains fewer than eight normalized words.",
        )
    return None


def _check_numeric_consistency(claim: Claim) -> Optional[VerificationResult]:
    """
    Returns REJECTED if a numeric in claim_text is not grounded in the evidence_quote.
    Returns FLAGGED if the claim has no span (cannot check).
    Returns None if the check passes.
    """
    span = claim.evidence_span
    if span is None:
        # Span missing — handled by span check; skip numeric here.
        return None

    ambiguous = re.search(
        r"\b(approximately|about|roughly|around|more than|less than|over|under)\b",
        claim.claim_text,
        re.IGNORECASE,
    )
    if ambiguous and ambiguous.group(0).lower() not in span.span_text.lower():
        return VerificationResult(
            claim_text=claim.claim_text,
            source_paper_id=claim.source_paper_id,
            outcome=VerificationOutcome.FLAGGED,
            rejection_reason=RejectionReason.NUMERIC_UNSUPPORTED,
            note="Ambiguous numerical qualification cannot be resolved from evidence.",
        )

    analysis = analyze_claim(claim.claim_text, span.span_text)
    if not analysis.accepted:
        reason = (
            RejectionReason.NUMBER_NOT_IN_SPAN if analysis.reason == "NUMBER_NOT_IN_SPAN"
            else RejectionReason.ENTITY_NOT_IN_SPAN if analysis.reason == "ENTITY_NOT_IN_SPAN"
            else RejectionReason.LOW_OVERLAP
        )
        return VerificationResult(
            claim_text=claim.claim_text,
            source_paper_id=claim.source_paper_id,
            outcome=VerificationOutcome.FLAGGED if analysis.reason in {"ENTITY_NOT_IN_SPAN","LOW_OVERLAP"} else VerificationOutcome.REJECTED,
            rejection_reason=reason,
            note=(
                f"{analysis.reason}: {analysis.entity_missing}"
                if analysis.entity_missing
                else f"{analysis.reason}."
            ),
        )
    return None


def _check_citation_consistency(
    claim: Claim,
    registry: SourceRegistry,
) -> Optional[VerificationResult]:
    """
    Returns REJECTED if the citation (source_paper_id) cannot be validated.
    Returns None if the check passes.
    """
    if not claim.source_paper_id:
        return VerificationResult(
            claim_text=claim.claim_text,
            source_paper_id="",
            outcome=VerificationOutcome.REJECTED,
            rejection_reason=RejectionReason.CITATION_UNKNOWN,
            note="source_paper_id is empty; citation cannot be validated.",
        )

    paper = _get_paper_from_registry(claim.source_paper_id, registry)
    if paper is None:
        return VerificationResult(
            claim_text=claim.claim_text,
            source_paper_id=claim.source_paper_id,
            outcome=VerificationOutcome.REJECTED,
            rejection_reason=RejectionReason.CITATION_UNKNOWN,
            note="Citation source not found in registry.",
        )
    return None


# ---------------------------------------------------------------------------
# Registry lookup helper
# ---------------------------------------------------------------------------

def _get_paper_from_registry(openalex_id: str, registry: SourceRegistry):
    """
    Look up a paper by its OpenAlex ID in the registry.

    Tries both the raw ID and normalized OA-prefixed stable ID.
    Returns the PaperRecord or None.
    """
    # Try normalized stable ID.
    norm = normalize_openalex_id(openalex_id)
    if norm:
        paper = registry.get(f"oa:{norm}")
        if paper is not None:
            return paper
    norm_doi = normalize_doi(openalex_id)
    if norm_doi:
        paper = registry.get(f"doi:{norm_doi}")
        if paper is not None:
            return paper

    # Try scanning all entries (covers DOI-keyed papers too).
    for sid in registry.all_ids():
        paper = registry.get(sid)
        if paper is not None:
            if paper.openalex_id == openalex_id:
                return paper
            if norm_doi and normalize_doi(paper.doi) == norm_doi:
                return paper
            norm_stored = normalize_openalex_id(paper.openalex_id)
            norm_query = normalize_openalex_id(openalex_id)
            if norm_stored and norm_query and norm_stored == norm_query:
                return paper
    return None


# ---------------------------------------------------------------------------
# Public verifier interface
# ---------------------------------------------------------------------------

class DeterministicVerifier:
    """
    Deterministic Verifier for candidate claims produced by the Evidence Reader.

    No LLM calls. No network calls. Pure Python, fully reproducible.

    Parameters
    ----------
    registry : The SourceRegistry populated during the Discovery phase.
    """

    def __init__(self, registry: SourceRegistry) -> None:
        self._registry = registry

    def verify_claim(self, claim: Claim) -> VerificationResult:
        """
        Verify a single candidate Claim.

        Runs checks A–D in order. Returns on the first failure.
        Returns ACCEPTED if all checks pass.

        Parameters
        ----------
        claim : A Claim produced by the Evidence Reader.

        Returns
        -------
        VerificationResult with outcome ACCEPTED, REJECTED, or FLAGGED.
        """
        # A. Source identity
        result = _check_source_identity(claim, self._registry)
        if result is not None:
            claim.status = ClaimStatus.ABSTAIN
            claim.verifier_note = result.note
            return result

        # B. Evidence span
        result = _check_evidence_span(claim, self._registry)
        if result is not None:
            claim.status = (
                ClaimStatus.SPAN_NOT_FOUND
                if result.outcome == VerificationOutcome.REJECTED
                else ClaimStatus.ABSTAIN
            )
            claim.verifier_note = result.note
            return result

        # C. Numeric consistency
        result = _check_numeric_consistency(claim)
        if result is not None:
            claim.status = (
                ClaimStatus.CONTRADICTED
                if result.outcome == VerificationOutcome.REJECTED
                else ClaimStatus.ABSTAIN
            )
            claim.verifier_note = result.note
            return result

        # D. Citation consistency
        result = _check_citation_consistency(claim, self._registry)
        if result is not None:
            claim.status = ClaimStatus.ABSTAIN
            claim.verifier_note = result.note
            return result

        result = VerificationResult(
            claim_text=claim.claim_text,
            source_paper_id=claim.source_paper_id,
            outcome=VerificationOutcome.ACCEPTED,
        )
        claim.status = ClaimStatus.SPAN_VERIFIED
        claim.verifier_note = "Deterministically verified provenance and exact evidence span."
        return result

    def verify_claims(self, claims: list[Claim]) -> list[VerificationResult]:
        """
        Verify a list of candidate Claims.

        Each claim is verified independently. Order is preserved.

        Parameters
        ----------
        claims : List of Claim objects from the Evidence Reader.

        Returns
        -------
        List of VerificationResult, one per input claim.
        """
        return [self.verify_claim(c) for c in claims]
