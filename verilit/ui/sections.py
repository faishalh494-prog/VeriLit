"""Presentation renderers for VeriLit's seven M6 sections."""

from __future__ import annotations

import html
from typing import Iterable

import streamlit as st

from verilit.models import VerificationOutcome
from verilit.report.render import (
    render_audit_manifest, render_evidence_ledger_csv, render_json, render_markdown,
)
from verilit.verify.identity import SourceRegistry


def empty_state(title: str, detail: str) -> None:
    st.markdown(
        f'<div class="verilit-source"><strong>{html.escape(title)}</strong>'
        f'<div class="verilit-muted">{html.escape(detail)}</div></div>',
        unsafe_allow_html=True,
    )


def render_plan_trace(result, question: str) -> None:
    st.markdown('<span class="verilit-section-kicker">Research planning</span>', unsafe_allow_html=True)
    st.subheader("Plan Trace")
    st.text(question or "No research question available.")
    state = getattr(result, "run_state", None)
    if state is None:
        empty_state("No run trace", "Start a DEMO or live research run to inspect execution.")
        return
    trace = getattr(result, "trace", None)
    steps = [
        ("Input guard", "completed"),
        ("Planner", "completed" if getattr(state, "search_plan", None) else "fallback"),
        ("OpenAlex discovery", "completed"),
        ("Evidence Reader", "completed"),
        ("Deterministic verification", "completed"),
        ("Semantic Judge", "completed"),
        ("Synthesizer", "completed"),
        ("Final validation", "completed"),
    ]
    for name, status in steps:
        st.markdown(
            f'<div class="verilit-source"><strong>{html.escape(name)}</strong>'
            f' <span class="verilit-muted">{html.escape(status)}</span></div>',
            unsafe_allow_html=True,
        )
    if trace:
        with st.expander("Technical trace"):
            st.text(trace.trace_id)
            for event in trace.events:
                st.text(f"{event.stage}: {event.outcome} ({event.elapsed_ms} ms)")


def render_sources(result, registry: SourceRegistry) -> None:
    st.markdown('<span class="verilit-section-kicker">Source registry</span>', unsafe_allow_html=True)
    st.subheader("Sources")
    state = getattr(result, "run_state", None)
    papers = list(getattr(state, "papers", []) or []) if state else []
    if not papers:
        empty_state("No discovered sources", "A completed discovery stage may add source records.")
        return
    query = st.text_input("Filter sources", key="source_filter")
    lowered = query.lower().strip()
    shown = [
        paper for paper in papers
        if not lowered or lowered in " ".join([
            paper.title or "", str(paper.year or ""), paper.openalex_id,
        ]).lower()
    ]
    for paper in shown:
        marker = paper.session_citation_id
        if marker is None:
            marker = registry.resolve(paper.openalex_id)
            marker = getattr(marker, "session_citation_id", None) if marker else None
        marker = marker or "Unresolved"
        title = paper.title or "Untitled source"
        st.markdown(
            f'<div class="verilit-source"><strong>[{html.escape(marker)}] {html.escape(title)}</strong>'
            f'<div class="verilit-muted">{html.escape(paper.openalex_id)}'
            f'{(" · " + str(paper.year)) if paper.year else " · Year not provided"}</div></div>',
            unsafe_allow_html=True,
        )
        cols = st.columns(3)
        cols[0].text(f"DOI: {paper.doi or 'Not provided'}")
        cols[1].text("Preprint: " + ("Yes" if paper.is_preprint else "No"))
        cols[2].text("Retracted: " + ("Yes" if paper.is_retracted else "No"))
        if paper.abstract:
            with st.expander("Inspect abstract"):
                st.text(paper.abstract)
        else:
            st.caption("Abstract not available.")


def render_claims(result, registry: SourceRegistry) -> None:
    st.markdown('<span class="verilit-section-kicker">Extracted evidence</span>', unsafe_allow_html=True)
    st.subheader("Claims & Evidence")
    claims = list(getattr(getattr(result, "run_state", None), "claims", []) or [])
    verification = list(getattr(result, "verification_results", []) or [])
    assessments = list(getattr(result, "semantic_assessments", []) or [])
    if not claims:
        empty_state("No extracted claims", "No claim candidates were available after evidence reading.")
        return
    accepted = []
    rejected = []
    for index, claim in enumerate(claims):
        vr = verification[index] if index < len(verification) else None
        outcome = vr.outcome if vr else None
        (accepted if outcome == VerificationOutcome.ACCEPTED else rejected).append((claim, vr, assessments[index] if index < len(assessments) else None))
    tab_names = ["Accepted", "Rejected / unavailable"]
    tabs = st.tabs(tab_names)
    for tab, items in zip(tabs, (accepted, rejected)):
        with tab:
            if not items:
                empty_state("No claims in this section", "This run has no matching claim status.")
                continue
            for claim, vr, assessment in items:
                span = claim.evidence_span
                if vr and vr.outcome == VerificationOutcome.ACCEPTED:
                    css = "verilit-evidence"
                else:
                    css = "verilit-rejected"
                st.markdown(
                    f'<div class="{css}"><strong>{html.escape(str(claim.claim_id or "ID unavailable"))}</strong>'
                    f' · {html.escape(str(vr.outcome.value if vr else "UNAVAILABLE"))}</div>',
                    unsafe_allow_html=True,
                )
                st.text(claim.claim_text)
                if span:
                    source_paper = registry.resolve(span.paper_openalex_id)
                    marker = (
                        source_paper.session_citation_id
                        if source_paper and source_paper.session_citation_id
                        else span.paper_openalex_id
                    )
                    st.caption(
                        f"Source: [{marker}] {span.paper_openalex_id} · "
                        f"Offsets: {span.char_start if span.char_start is not None else 'N/A'}–"
                        f"{span.char_end if span.char_end is not None else 'N/A'}"
                    )
                    st.markdown('<div class="verilit-quote"><strong>Evidence quotation</strong></div>', unsafe_allow_html=True)
                    st.code(span.span_text)
                if vr and vr.rejection_reason:
                    st.error(f"Deterministic rejection: {vr.rejection_reason.value}")
                if assessment:
                    st.caption(
                        f"Advisory Judge: {assessment.support.value}"
                        + (f" · {assessment.reason}" if assessment.reason else "")
                    )


def render_report(result, registry: SourceRegistry) -> None:
    st.markdown('<span class="verilit-section-kicker">Validated output</span>', unsafe_allow_html=True)
    st.subheader("Final Report")
    report = getattr(result, "brief", None)
    if report is None:
        empty_state("No report", "Run the demo or live pipeline to generate a validated report.")
        return
    st.caption(report.research_question)
    if report.demo_mode:
        st.info("DEMO_MODE — fixture replay; this is not a live provider result.")
    if report.is_abstention:
        st.markdown(
            '<div class="verilit-abstain"><strong>Abstention</strong></div>',
            unsafe_allow_html=True,
        )
        st.write(report.abstention_reason or "Evidence was insufficient.")
        return
    st.markdown(f"### {html.escape(report.overview or 'Research overview')}")
    st.write(report.thematic_summary)
    for statement in report.evidence_statements:
        source_markers = " ".join(
            f"[S{paper.session_citation_id[1:] if paper and paper.session_citation_id else '?'}]"
            for paper in [
                registry.resolve(source_id) for source_id in statement.source_paper_ids
            ]
        )
        st.markdown(f"{html.escape(statement.text)} {source_markers}")
        st.caption("Claim IDs: " + ", ".join(str(value) for value in statement.claim_ids))
    if report.qualifications_and_limitations:
        st.warning(report.qualifications_and_limitations)


def render_verification(result) -> None:
    st.markdown('<span class="verilit-section-kicker">Evidence integrity</span>', unsafe_allow_html=True)
    st.subheader("Verification Dashboard")
    verification = list(getattr(result, "verification_results", []) or [])
    if not verification:
        empty_state("No verification data", "Deterministic results appear after the Evidence Reader stage.")
        return
    accepted = sum(v.outcome == VerificationOutcome.ACCEPTED for v in verification)
    rejected = sum(v.outcome == VerificationOutcome.REJECTED for v in verification)
    st.caption(f"Accepted: {accepted} · Rejected: {rejected} · Total: {len(verification)}")
    for vr in verification:
        if vr.outcome == VerificationOutcome.ACCEPTED:
            st.success(f"{vr.claim_id or 'Claim'} — deterministic verification accepted")
        else:
            st.error(
                f"{vr.claim_id or 'Claim'} — "
                f"{vr.rejection_reason.value if vr.rejection_reason else 'REJECTED'}"
            )
    st.divider()
    st.markdown("**Advisory Semantic Judge**")
    assessments = list(getattr(result, "semantic_assessments", []) or [])
    if not assessments:
        st.caption("Not assessed")
    for assessment in assessments:
        st.caption(
            f"{assessment.claim_id or 'Claim'} · model-assessed "
            f"{assessment.support.value}"
            + (f" · {assessment.reason}" if assessment.reason else "")
        )


def render_run_health(result) -> None:
    st.markdown('<span class="verilit-section-kicker">Runtime telemetry</span>', unsafe_allow_html=True)
    st.subheader("Run Health")
    state = getattr(result, "run_state", None)
    if state is None:
        empty_state("No run health data", "Start a research run to populate state and usage.")
        return
    cols = st.columns(4)
    cols[0].text(f"Status: {state.status.value}")
    cols[1].text(f"Run ID: {state.run_id}")
    cols[2].text(f"Sources: {len(state.papers)}")
    cols[3].text(f"Model / tool calls: {state.usage.llm_call_count} / {state.usage.tool_call_count}")
    st.caption(
        f"Papers retrieved: {state.usage.papers_retrieved} · "
        f"Claims extracted: {state.usage.claims_extracted} · "
        f"Claims verified: {state.usage.claims_verified}"
    )
    st.caption(
        "Measured prompt/completion/total tokens: "
        f"{state.usage.prompt_tokens if state.usage.prompt_tokens is not None else 'unknown'} / "
        f"{state.usage.completion_tokens if state.usage.completion_tokens is not None else 'unknown'} / "
        f"{state.usage.total_tokens_used if state.usage.total_tokens_used is not None else 'unknown'}"
    )
    if state.warnings:
        st.markdown("**Run warnings**")
        for warning in state.warnings:
            st.warning(warning)
    trace = getattr(result, "trace", None)
    if trace:
        with st.expander("Trace and incidents"):
            st.text(trace.trace_id)
            for event in trace.events:
                st.text(f"{event.stage}: {event.outcome}")


def render_downloads(result, registry: SourceRegistry) -> None:
    st.markdown('<span class="verilit-section-kicker">Export validated output</span>', unsafe_allow_html=True)
    st.subheader("Downloads")
    report = getattr(result, "brief", None)
    if report is None:
        empty_state("No downloadable artifact", "A validated or abstention report must exist before export.")
        return
    markdown = render_markdown(report, registry)
    st.download_button(
        "Download Markdown report",
        data=markdown,
        file_name="verilit_research_brief.md",
        mime="text/markdown",
        key="download_markdown",
    )
    st.download_button(
        "Download sanitized JSON",
        data=render_json(report),
        file_name="verilit_research_brief.json",
        mime="application/json",
        key="download_json",
    )
    st.download_button(
        "Download evidence ledger (CSV)",
        data=render_evidence_ledger_csv(result, registry),
        file_name="verilit_evidence_ledger.csv",
        mime="text/csv",
        key="download_evidence_ledger",
    )
    st.download_button(
        "Download run audit manifest (JSON)",
        data=render_audit_manifest(result, registry),
        file_name="verilit_run_manifest.json",
        mime="application/json",
        key="download_audit_manifest",
    )
