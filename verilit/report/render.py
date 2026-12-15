"""Deterministic Markdown and sanitized JSON report rendering."""

from __future__ import annotations

import csv
import hashlib
import io
import json

from verilit.models import LiteratureBrief
from verilit.verify.identity import SourceRegistry


def render_markdown(report: LiteratureBrief, registry: SourceRegistry) -> str:
    lines = [
        "# VeriLit Research Brief",
        "",
        f"**Research question:** {report.research_question}",
        "",
    ]
    if report.demo_mode:
        lines += ["**Mode:** DEMO_MODE fixture replay", ""]
    if report.is_abstention:
        lines += [
            "## Abstention",
            "",
            report.abstention_reason or "Evidence was insufficient.",
            "",
        ]
        return "\n".join(lines)

    lines += ["## Overview", "", report.overview or report.thematic_summary, "", "## Evidence", ""]
    for statement in report.evidence_statements:
        sources = "".join(f"[{marker}]" for marker in statement.source_paper_ids)
        claim_ids = ", ".join(str(claim_id) for claim_id in statement.claim_ids)
        lines += [f"- {statement.text} {sources}  ", f"  *Claim IDs: {claim_ids}*"]

    if report.qualifications_and_limitations:
        lines += ["", "## Qualifications and limitations", "", report.qualifications_and_limitations]
    lines += ["", "## References", ""]
    seen: set[str] = set()
    for marker in sorted(
        {source_id for statement in report.evidence_statements for source_id in statement.source_paper_ids}
    ):
        if marker in seen:
            continue
        seen.add(marker)
        paper = registry.resolve(marker)
        if paper is None:
            continue
        citation = paper.title or "Untitled source"
        if paper.year:
            citation += f" ({paper.year})"
        if paper.doi:
            citation += f". DOI: {paper.doi}"
        lines.append(f"- {marker}: {citation}")
    return "\n".join(lines)


def render_json(report: LiteratureBrief) -> str:
    return json.dumps(report.model_dump(mode="json"), ensure_ascii=False, indent=2)


def render_evidence_ledger_csv(result, registry: SourceRegistry) -> str:
    """Export a row-per-claim provenance ledger without exporting raw abstracts."""
    state = getattr(result, "run_state", None)
    claims = list(getattr(state, "claims", []) or []) if state is not None else []
    verifications = list(getattr(result, "verification_results", []) or [])
    assessments = list(getattr(result, "semantic_assessments", []) or [])
    verification_by_id = {str(v.claim_id): v for v in verifications if v.claim_id is not None}
    assessment_by_id = {str(a.claim_id): a for a in assessments if a.claim_id is not None}
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow([
        "run_id", "mode", "final_validator_pass", "claim_id", "claim_text",
        "source_id", "source_title", "source_year", "doi", "abstract_sha256",
        "evidence_span", "char_start", "char_end_exclusive", "claim_status",
        "deterministic_outcome", "rejection_reason", "judge_support", "judge_reason",
    ])
    mode = "DEMO_MODE" if getattr(getattr(result, "brief", None), "demo_mode", False) else "LIVE_MODE"
    for claim in claims:
        cid = str(claim.claim_id) if claim.claim_id is not None else ""
        source_id = claim.source_paper_id
        paper = registry.resolve(source_id)
        verification = verification_by_id.get(cid)
        assessment = assessment_by_id.get(cid)
        span = claim.evidence_span
        abstract_hash = None
        if paper is not None:
            abstract_hash = paper.abstract_sha256
            if not abstract_hash and paper.abstract:
                abstract_hash = hashlib.sha256(paper.abstract.encode("utf-8")).hexdigest()
        writer.writerow([
            getattr(state, "run_id", "") if state is not None else "",
            mode,
            bool(getattr(result, "validated", False)),
            cid,
            claim.claim_text,
            source_id,
            paper.title if paper else "",
            paper.year if paper else "",
            paper.doi if paper else "",
            abstract_hash or "unknown",
            span.span_text if span else "",
            span.char_start if span else "",
            span.char_end if span else "",
            str(claim.status.value if hasattr(claim.status, "value") else claim.status),
            verification.outcome.value if verification else "NOT_ASSESSED",
            verification.rejection_reason.value if verification and verification.rejection_reason else "",
            assessment.support.value if assessment else "NOT_ASSESSED",
            assessment.reason if assessment else "",
        ])
    return output.getvalue()


def render_audit_manifest(result, registry: SourceRegistry) -> str:
    """Export a sanitized run manifest for reproducibility and evidence inspection."""
    state = getattr(result, "run_state", None)
    brief = getattr(result, "brief", None)
    papers = list(getattr(state, "papers", []) or []) if state is not None else []
    claims = list(getattr(state, "claims", []) or []) if state is not None else []
    prompt = getattr(getattr(state, "request", None), "question", "") if state is not None else ""
    sources = []
    for paper in papers:
        digest = paper.abstract_sha256
        if not digest and paper.abstract:
            digest = hashlib.sha256(paper.abstract.encode("utf-8")).hexdigest()
        sources.append({
            "openalex_id": paper.openalex_id,
            "doi": paper.doi,
            "title": paper.title,
            "year": paper.year,
            "is_retracted": paper.is_retracted,
            "is_preprint": paper.is_preprint,
            "abstract_sha256": digest or None,
        })
    verifications = list(getattr(result, "verification_results", []) or [])
    assessments = list(getattr(result, "semantic_assessments", []) or [])
    manifest = {
        "manifest_version": "1.0",
        "run_id": getattr(state, "run_id", None) if state is not None else None,
        "created_at": getattr(state, "created_at", None).isoformat() if state is not None and getattr(state, "created_at", None) else None,
        "mode": "DEMO_MODE" if getattr(brief, "demo_mode", False) else "LIVE_MODE",
        "research_question_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest() if prompt else None,
        "final_validator_pass": bool(getattr(result, "validated", False)),
        "abstention": bool(getattr(brief, "is_abstention", False)),
        "source_count": len(papers),
        "candidate_claim_count": len(claims),
        "accepted_claim_count": sum(v.outcome.value == "ACCEPTED" for v in verifications),
        "rejected_or_flagged_claim_count": sum(v.outcome.value != "ACCEPTED" for v in verifications),
        "usage": {
            "model_calls": getattr(getattr(state, "usage", None), "llm_call_count", None),
            "tool_calls": getattr(getattr(state, "usage", None), "tool_call_count", None),
            "prompt_tokens": getattr(getattr(state, "usage", None), "prompt_tokens", None),
            "completion_tokens": getattr(getattr(state, "usage", None), "completion_tokens", None),
            "total_tokens": getattr(getattr(state, "usage", None), "total_tokens_used", None),
        },
        "sources": sources,
        "claims": [{
            "claim_id": str(claim.claim_id) if claim.claim_id is not None else None,
            "claim_text": claim.claim_text,
            "source_id": claim.source_paper_id,
            "span_text": claim.evidence_span.span_text if claim.evidence_span else None,
            "char_start": claim.evidence_span.char_start if claim.evidence_span else None,
            "char_end_exclusive": claim.evidence_span.char_end if claim.evidence_span else None,
        } for claim in claims],
        "deterministic_verifications": [{
            "claim_id": str(v.claim_id) if v.claim_id is not None else None,
            "outcome": v.outcome.value,
            "rejection_reason": v.rejection_reason.value if v.rejection_reason else None,
        } for v in verifications],
        "advisory_semantic_assessments": [{
            "claim_id": str(a.claim_id) if a.claim_id is not None else None,
            "support": a.support.value,
            "reason": a.reason,
        } for a in assessments],
        "warnings": list(getattr(state, "warnings", []) or []) if state is not None else [],
        "raw_abstracts_included": False,
        "credential_material_included": False,
    }
    return json.dumps(manifest, ensure_ascii=False, indent=2)
