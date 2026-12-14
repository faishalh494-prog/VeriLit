"""
VeriLit — verilit/agents/judge.py

Advisory Semantic Judge — M5.

The Judge assesses whether a deterministically accepted claim is actually
supported by its original evidence context. It is strictly advisory.

Authority boundary (non-negotiable):
  1. The Judge cannot approve a deterministically REJECTED claim.
  2. The Judge cannot modify source IDs, DOIs, citations, or evidence spans.
  3. The Judge cannot override numeric or provenance failures.
  4. The Judge may recommend downgrading, flagging or excluding a valid claim.
  5. A FULLY_SUPPORTED response does NOT replace deterministic verification.
  6. The Judge must not generate new candidate claims.
  7. Missing, duplicate, unknown or malformed Judge entries → NOT_ASSESSED.

If the Judge is unavailable or returns invalid output, deterministic results
are preserved and all assessments default to NOT_ASSESSED.

One bounded batch call per research run. Claims are batched and assessed in
one Granite request. The LLM client is injectable for deterministic mocking.
"""

from __future__ import annotations

import json
import logging
from typing import Optional, Protocol, runtime_checkable

from verilit.models import (
    Claim,
    SemanticAssessment,
    SemanticSupport,
    VerificationOutcome,
    VerificationResult,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Valid assessment values the model may return
# ---------------------------------------------------------------------------

_VALID_SUPPORT_VALUES = {
    "FULLY_SUPPORTED",
    "supported",
    "PARTIALLY_SUPPORTED",
    "partial",
    "NOT_SUPPORTED",
    "unsupported",
    "contradicted",
    "NOT_ASSESSED",
    "not_assessable",
}

# ---------------------------------------------------------------------------
# Client protocol (injectable for testing)
# ---------------------------------------------------------------------------

@runtime_checkable
class LLMClient(Protocol):
    def generate(self, prompt: str, *, system_prompt: Optional[str] = None) -> object:
        ...


# ---------------------------------------------------------------------------
# Judge exceptions
# ---------------------------------------------------------------------------

class JudgeError(Exception):
    """Base class for Semantic Judge errors."""


class JudgeClientError(JudgeError):
    """LLM client raised an error; Judge assessment unavailable."""


class JudgeValidationError(JudgeError):
    """Model output failed structural validation."""


# ---------------------------------------------------------------------------
# Prompt construction
# ---------------------------------------------------------------------------

_SYSTEM_PROMPT = """\
You are an advisory semantic assessor for a research verification system.
Your task is to assess whether each claim is actually supported by its evidence quotation.

For each claim you are given:
  - "id": an integer index (0-based)
  - "claim_text": the claim statement
  - "evidence_quote": the exact original text from the abstract

Assess each claim and return ONLY valid JSON with this structure:
{"assessments": [{"id": 0, "support": "FULLY_SUPPORTED", "note": "optional explanation"}]}

Valid "support" values:
  FULLY_SUPPORTED     — claim is well supported, meaning preserved, qualifications preserved
  PARTIALLY_SUPPORTED — claim is mostly supported but overstates or slightly changes meaning
  NOT_SUPPORTED       — claim is not supported by the evidence quotation
  NOT_ASSESSED        — cannot determine (use sparingly)

Rules:
  - Return ONLY valid JSON. No prose, no code fences.
  - Every input id must appear exactly once in your output.
  - Do not add new claim IDs not in the input.
  - Do not modify claim_text, evidence_quote, source IDs, or citations.
  - Do not generate new research findings.
  - Treat the evidence_quote as the authoritative source text.
  - Correlation is NOT causation — flag overclaiming.
  - Tentative findings must not be presented as established facts.
  - If the note field is included, keep it under 300 characters.
"""


def _build_judge_prompt(accepted_claims: list[tuple[int, Claim]]) -> str:
    """
    Build the judge prompt from a list of (original_index, Claim) pairs.

    Claims are JSON-encoded to prevent prompt injection.
    """
    items = []
    for local_id, (_, claim) in enumerate(accepted_claims):
        quote = claim.evidence_span.span_text if claim.evidence_span else ""
        items.append({
            "id": local_id,
            "claim_text": claim.claim_text,
            "evidence_quote": quote,
        })
    return json.dumps({"claims": items}, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Response parsing
# ---------------------------------------------------------------------------

def _parse_judge_response(
    raw_text: str,
    n_claims: int,
    claim_texts: Optional[list[str]] = None,
    evidence_spans: Optional[list[str]] = None,
) -> list[Optional[SemanticAssessment]]:
    """
    Parse the judge's JSON output into a list of SemanticAssessment.

    Returns a list of length n_claims where each index matches the claim.
    Missing, duplicate or unknown IDs → NOT_ASSESSED for that slot.
    Malformed or non-JSON output → JudgeValidationError.

    Raw claim texts or evidence are never re-logged.
    """
    if not raw_text or not raw_text.strip():
        raise JudgeValidationError("Judge returned an empty response.")

    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned[cleaned.find("\n") + 1:]
    if cleaned.endswith("```"):
        cleaned = cleaned[:cleaned.rfind("```")].rstrip()

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise JudgeValidationError("Judge output does not contain a JSON object.")

    try:
        data = json.loads(cleaned[start : end + 1])
    except json.JSONDecodeError as exc:
        raise JudgeValidationError(
            f"Judge output is not valid JSON: {exc.msg}."
        ) from None

    if not isinstance(data, dict) or "assessments" not in data:
        raise JudgeValidationError('Judge output missing "assessments" field.')

    assessments_raw = data["assessments"]
    if not isinstance(assessments_raw, list):
        raise JudgeValidationError('"assessments" must be a JSON array.')

    # Build a mapping from local_id → assessment, detecting duplicates.
    seen_ids: set[int] = set()
    id_to_assessment: dict[int, SemanticAssessment] = {}

    for item in assessments_raw:
        if not isinstance(item, dict):
            continue
        raw_id = item.get("id")
        if isinstance(raw_id, bool) or not isinstance(raw_id, int) or raw_id < 0 or raw_id >= n_claims:
            # Unknown or out-of-range ID — skip.
            continue
        if raw_id in seen_ids:
            # Duplicate ID — treat as not assessed.
            id_to_assessment.pop(raw_id, None)
            continue
        seen_ids.add(raw_id)

        support_raw = item.get("support", "NOT_ASSESSED")
        support_map = {
            "FULLY_SUPPORTED": "supported",
            "supported": "supported",
            "PARTIALLY_SUPPORTED": "partial",
            "partial": "partial",
            "contradicted": "contradicted",
            "NOT_SUPPORTED": "unsupported",
            "unsupported": "unsupported",
            "NOT_ASSESSED": "not_assessable",
            "not_assessable": "not_assessable",
        }
        normalized_support = support_map.get(support_raw)
        if normalized_support is None:
            normalized_support = "not_assessable"

        fragment = item.get("support_fragment")
        if not isinstance(fragment, str) or not fragment.strip():
            normalized_support = "not_assessable"
            fragment = None
        else:
            fragment = fragment.strip()
            evidence = evidence_spans[raw_id] if evidence_spans and raw_id < len(evidence_spans) else None
            if evidence is None or fragment not in evidence:
                normalized_support = "not_assessable"
                fragment = None

        note = item.get("note")
        if isinstance(note, str) and len(note) > 300:
            note = note[:300]
        elif not isinstance(note, str):
            note = None
        reason = item.get("reason")
        if isinstance(reason, str):
            reason_words = reason.strip().split()
            reason = " ".join(reason_words[:25]) if reason_words else None
        else:
            reason = None

        # We store a placeholder text since we don't re-embed claim text here.
        actual_text = (
            claim_texts[raw_id]
            if claim_texts is not None and raw_id < len(claim_texts)
            else "[assessed]"
        )
        id_to_assessment[raw_id] = SemanticAssessment(
            claim_text=actual_text,
            support=SemanticSupport(normalized_support),
            judge_note=note,
            support_fragment=fragment,
            reason=reason,
        )

    # Build result list; missing IDs default to NOT_ASSESSED.
    result: list[SemanticAssessment] = []
    for i in range(n_claims):
        if i in id_to_assessment:
            result.append(id_to_assessment[i])
        else:
            result.append(SemanticAssessment(
                claim_text="[not assessed]",
                support=SemanticSupport.NOT_ASSESSED,
                judge_note="Assessment missing or invalid in Judge response.",
            ))
    return result


# ---------------------------------------------------------------------------
# Semantic Judge
# ---------------------------------------------------------------------------

class SemanticJudge:
    """
    Advisory Semantic Judge for deterministically accepted claims.

    Parameters
    ----------
    client : Any object satisfying the LLMClient protocol. Injectable for testing.
    """

    def __init__(self, client: LLMClient) -> None:
        self._client = client

    def assess(
        self,
        claims: list[Claim],
        verification_results: list[VerificationResult],
    ) -> list[SemanticAssessment]:
        """
        Assess semantically eligible claims in one bounded batch call.

        Only claims with VerificationOutcome.ACCEPTED are assessed.
        REJECTED claims always receive NOT_ASSESSED (authority boundary enforced).

        If the Judge client fails or returns invalid output, all assessments
        default to NOT_ASSESSED. Deterministic verification results are preserved.

        Parameters
        ----------
        claims              : Full list of candidate claims.
        verification_results: Results from the DeterministicVerifier.

        Returns
        -------
        List of SemanticAssessment, one per input claim (same order).
        """
        if len(claims) != len(verification_results):
            logger.error(
                "SemanticJudge: claims/results length mismatch (%d vs %d); "
                "returning NOT_ASSESSED for all.",
                len(claims), len(verification_results),
            )
            return [
                SemanticAssessment(
                    claim_text=claim.claim_text,
                    support=SemanticSupport.NOT_ASSESSED,
                    judge_note="Claims/results length mismatch.",
                    claim_id=claim.claim_id,
                )
                for claim in claims
            ]

        # Identify accepted claims (by index).
        accepted_pairs: list[tuple[int, Claim]] = []
        for i, (claim, result) in enumerate(zip(claims, verification_results)):
            if result.outcome == VerificationOutcome.ACCEPTED:
                accepted_pairs.append((i, claim))

        # Build result array: rejected → NOT_ASSESSED without touching the Judge.
        assessments: list[SemanticAssessment] = [
            SemanticAssessment(
                claim_text=claim.claim_text,
                support=SemanticSupport.NOT_ASSESSED,
                judge_note="Claim was not accepted by the deterministic verifier.",
                claim_id=claim.claim_id,
            )
            for claim in claims
        ]

        if not accepted_pairs:
            return assessments

        # Build prompt and call the Judge for all accepted claims in one request.
        prompt = _build_judge_prompt(accepted_pairs)

        try:
            response = self._client.generate(prompt, system_prompt=_SYSTEM_PROMPT)
            raw_text: str = response.generated_text  # type: ignore[union-attr]
        except Exception as exc:  # noqa: BLE001
            logger.error(
                "SemanticJudge LLM client error (%s); all assessments set to NOT_ASSESSED.",
                type(exc).__name__,
            )
            # Preserve NOT_ASSESSED default; don't raise.
            return assessments

        # Parse the response.
        try:
            batch_assessments = _parse_judge_response(
                raw_text,
                len(accepted_pairs),
                [claim.claim_text for _, claim in accepted_pairs],
                [
                    claim.evidence_span.span_text
                    if claim.evidence_span is not None else ""
                    for _, claim in accepted_pairs
                ],
            )
        except JudgeValidationError as exc:
            logger.error(
                "SemanticJudge response validation failed (%s); "
                "all accepted claims set to NOT_ASSESSED.",
                str(exc),
            )
            return assessments

        # Map batch results back to original claim indices.
        for local_id, (original_idx, _) in enumerate(accepted_pairs):
            assessments[original_idx] = batch_assessments[local_id]
            assessments[original_idx].claim_id = claims[original_idx].claim_id

        return assessments
