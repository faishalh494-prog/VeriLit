"""Deterministic Markdown and sanitized JSON report rendering."""

from __future__ import annotations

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
