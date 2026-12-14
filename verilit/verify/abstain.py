"""Deterministic evidence insufficiency and abstention policy."""

from dataclasses import dataclass
from collections import Counter

from verilit.models import LiteratureBrief, RejectionReason, VerificationOutcome, VerificationResult


@dataclass(frozen=True)
class EvidenceStats:
    queries: tuple[str, ...]
    filters: tuple[str, ...]
    retrieved_papers: int
    papers_with_abstracts: int
    proposed_claims: int
    accepted_claims: int
    source_count: int
    rejection_counts: dict[str, int]


def build_abstention(
    question: str,
    stats: EvidenceStats,
    *,
    sub_question: bool = False,
) -> LiteratureBrief:
    if sub_question or stats.accepted_claims == 0:
        reason = "ABSTAINED: no accepted claims support this sub-question."
    elif stats.accepted_claims < 3 or stats.source_count < 2:
        reason = "LIMITED EVIDENCE: fewer than three accepted claims from at least two sources."
    else:
        reason = "Evidence threshold met."

    counts = ", ".join(
        f"{name}: {count}"
        for name, count in sorted(stats.rejection_counts.items())
    ) or "none"
    queries = ", ".join(stats.queries) if stats.queries else "none recorded"
    filters = ", ".join(stats.filters) if stats.filters else "none recorded"
    text = (
        f"{reason}\n"
        f"Queries searched: {queries}. Filters searched: {filters}. "
        f"Retrieved papers: {stats.retrieved_papers}. "
        f"Papers with abstracts: {stats.papers_with_abstracts}. "
        f"Proposed claims: {stats.proposed_claims}. "
        f"Accepted claims: {stats.accepted_claims}. "
        f"Rejected counts: {counts}. "
        "Additional research: seek more independent source abstracts addressing the question."
    )
    return LiteratureBrief(
        research_question=question,
        thematic_summary="No verified evidence was available.",
        is_abstention=True,
        abstention_reason=text[:500],
        approved_claim_count=stats.accepted_claims,
        total_candidate_count=stats.proposed_claims,
    )


def apply_abstention_policy(
    question: str,
    verification_results: list[VerificationResult],
    *,
    source_count: int,
    queries: tuple[str, ...] = (),
    filters: tuple[str, ...] = (),
    retrieved_papers: int = 0,
    papers_with_abstracts: int = 0,
    sub_question: bool = False,
) -> LiteratureBrief:
    accepted = sum(
        result.outcome == VerificationOutcome.ACCEPTED
        for result in verification_results
    )
    rejected = Counter(
        result.rejection_reason.value
        for result in verification_results
        if result.outcome == VerificationOutcome.REJECTED
        and result.rejection_reason is not None
    )
    stats = EvidenceStats(
        queries=queries,
        filters=filters,
        retrieved_papers=retrieved_papers,
        papers_with_abstracts=papers_with_abstracts,
        proposed_claims=len(verification_results),
        accepted_claims=accepted,
        source_count=source_count,
        rejection_counts=dict(rejected),
    )
    return build_abstention(question, stats, sub_question=sub_question)
