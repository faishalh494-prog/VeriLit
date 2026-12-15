"""VeriLit — evidence-first research intelligence workspace."""

from __future__ import annotations

import logging
from pathlib import Path

import streamlit as st

from verilit.config import load_config
from verilit.orchestrator import Orchestrator
from verilit.report.render import render_markdown
from verilit.ui.sections import (
    empty_state,
    render_claims,
    render_downloads,
    render_plan_trace,
    render_report,
    render_run_health,
    render_sources,
    render_verification,
)
from verilit.ui.theme import CSS
from verilit.verify.identity import SourceRegistry


APP_VERSION = "1.0.0"
logger = logging.getLogger("verilit.app")

st.set_page_config(
    page_title="VeriLit | Research Intelligence",
    page_icon="V",
    layout="wide",
    initial_sidebar_state="expanded",
)
st.markdown(CSS, unsafe_allow_html=True)


def _session_init() -> None:
    defaults = {
        "registry": SourceRegistry(),
        "active_result": None,
        "active_question": "",
        "active_mode": None,
        "research_question": "",
        "session_run_count": 0,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


_session_init()
config = load_config()
if "run_limit_tracker" not in st.session_state:
    from verilit.observability.usage import RunLimitTracker
    st.session_state.run_limit_tracker = RunLimitTracker(
        config.max_runs_per_session,
        config.daily_run_cap,
        db_path=config.run_limit_db_path,
    )
credentials_missing = not bool(config.watsonx_api_key and config.watsonx_project_id)
# Fail safely into fixtures when live credentials are absent. Never switch a
# failed live run into fixture output silently.
demo_mode = bool(config.demo_mode or credentials_missing)
mode_label = "DEMO MODE" if demo_mode else "LIVE MODE"
mode_css = "demo" if demo_mode else "live"

with st.sidebar:
    st.markdown(
        '<div class="verilit-brand"><span class="verilit-brand-mark">V</span>VeriLit</div>'
        '<div class="verilit-subtitle">EVIDENCE-FIRST RESEARCH INTELLIGENCE</div>',
        unsafe_allow_html=True,
    )
    st.write("")
    st.markdown(
        f'<div class="verilit-mode {mode_css}"><span class="verilit-dot"></span>{mode_label}</div>',
        unsafe_allow_html=True,
    )
    if demo_mode:
        st.caption("Fixture-backed workspace. No live provider result is shown.")
    else:
        st.caption(f"Provider: IBM Granite · {config.watsonx_model_id}")
    st.divider()
    section = st.radio(
        "Workspace",
        [
            "Overview",
            "Plan Trace",
            "Sources",
            "Claims & Evidence",
            "Final Report",
            "Verification Dashboard",
            "Run Health",
            "Downloads",
        ],
        label_visibility="collapsed",
    )
    st.divider()
    if st.button("Load fixture demo", use_container_width=True, type="secondary"):
        question = "Does the demo treatment improve outcomes?"
        st.session_state.registry = SourceRegistry()
        try:
            orchestrator = Orchestrator(
                st.session_state.registry,
                demo_mode=True,
            )
            with st.spinner("Replaying the deterministic fixture workflow…"):
                st.session_state.active_result = orchestrator.run_demo(question)
            st.session_state.active_question = question
            st.session_state.active_mode = "DEMO_MODE"
            st.session_state.session_run_count += 1
            st.success("Fixture run loaded.")
        except Exception as exc:  # noqa: BLE001
            logger.error("Fixture run failed (%s).", type(exc).__name__)
            st.error(f"Fixture run failed: {type(exc).__name__}")
    if st.session_state.active_result is not None:
        if st.button("Clear current run", use_container_width=True):
            st.session_state.active_result = None
            st.session_state.active_question = ""
            st.session_state.active_mode = None
            st.session_state.registry = SourceRegistry()
    st.divider()
    st.caption(f"Version {APP_VERSION} · Evidence-governed research")
    st.caption("A semantic Judge is advisory; deterministic checks remain authoritative.")

st.markdown(
    '<div class="verilit-shell-header">'
    '<div><div class="verilit-shell-title">Research intelligence workspace</div>'
    '<div class="verilit-shell-subtitle">Discover literature. Inspect evidence. Validate every claim.</div></div>'
    f'<div class="verilit-mode {mode_css}"><span class="verilit-dot"></span>{mode_label}</div>'
    '</div>',
    unsafe_allow_html=True,
)


def _make_live_orchestrator(registry: SourceRegistry) -> Orchestrator:
    """Build the real IBM Granite + OpenAlex research pipeline."""
    if config.errors:
        raise ValueError("Live configuration is incomplete: " + "; ".join(config.errors))
    from verilit.agents.evidence_reader import EvidenceReader
    from verilit.agents.judge import SemanticJudge
    from verilit.agents.planner import ResearchPlanner
    from verilit.agents.synthesizer import GroundedSynthesizer
    from verilit.llm.watsonx import client_from_config
    from verilit.tools.openalex import discover_papers

    client = client_from_config(config)
    planner = ResearchPlanner(client)
    reader = EvidenceReader(client)
    judge = SemanticJudge(client)
    synthesizer = GroundedSynthesizer(client)

    def discover(query: str, *, registry: SourceRegistry):
        return discover_papers(
            query,
            api_key=config.openalex_api_key,
            max_results=6,
            registry=registry,
        )

    return Orchestrator(
        registry,
        planner=planner,
        reader=reader,
        judge=judge,
        synthesizer=synthesizer,
        discover_fn=discover,
        demo_mode=False,
        config=config,
        run_limit_tracker=st.session_state.run_limit_tracker,
    )


def _start_research(question: str) -> None:
    cleaned = question.strip()
    if len(cleaned) < 10:
        st.warning("Please enter a research question with at least 10 characters.")
        return
    st.session_state.registry = SourceRegistry()
    try:
        if demo_mode:
            orchestrator = Orchestrator(st.session_state.registry, demo_mode=True)
            with st.spinner("Running the deterministic fixture workflow…"):
                result = orchestrator.run_demo(cleaned)
            st.session_state.active_mode = "DEMO_MODE"
        else:
            orchestrator = _make_live_orchestrator(st.session_state.registry)
            from verilit.models import ResearchRequest
            with st.spinner("Running IBM Granite research workflow…"):
                result = orchestrator.run_research(ResearchRequest(question=cleaned))
            st.session_state.active_mode = "LIVE_MODE"
        st.session_state.active_result = result
        st.session_state.active_question = cleaned
        st.session_state.session_run_count += 1
    except Exception as exc:  # noqa: BLE001
        # Do not log raw provider exceptions or switch a failed live run to demo.
        logger.error("Research run failed (%s).", type(exc).__name__)
        st.error(f"Research run could not be completed: {type(exc).__name__}.")
        if not demo_mode:
            st.info("No fixture result was substituted. Select Load fixture demo to inspect the offline workflow.")


result = st.session_state.active_result
registry = st.session_state.registry

if section == "Overview":
    st.markdown('<div class="verilit-kicker">Workspace / Overview</div>', unsafe_allow_html=True)
    st.title("Research, with evidence attached.")
    st.write(
        "VeriLit orchestrates source discovery, claim extraction, deterministic evidence checks, "
        "advisory semantic review, and independently validated synthesis."
    )
    with st.form("research_form", clear_on_submit=False):
        question = st.text_area(
            "Research question",
            key="research_question",
            height=112,
            placeholder="Example: What evidence compares retrieval-augmented generation with standalone language models?",
        )
        submitted = st.form_submit_button(
            "Run fixture research" if demo_mode else "Start IBM Granite research",
            type="primary",
            disabled=not question.strip(),
        )
    if submitted:
        _start_research(question)
        result = st.session_state.active_result
        registry = st.session_state.registry

    if result is None:
        st.markdown('<div class="verilit-card">', unsafe_allow_html=True)
        st.markdown('<div class="verilit-card-title">How a run is governed</div>', unsafe_allow_html=True)
        cols = st.columns(4)
        for col, number, label in zip(
            cols,
            ("01", "02", "03", "04"),
            ("Discover sources", "Extract evidence", "Verify claims", "Validate report"),
        ):
            col.markdown(
                f'<div class="verilit-stat"><div class="verilit-stat-label">STEP {number}</div>'
                f'<div class="verilit-stat-value" style="font-size:1rem">{label}</div></div>',
                unsafe_allow_html=True,
            )
        st.markdown('</div>', unsafe_allow_html=True)
        if demo_mode:
            st.info("Demo mode is active. Load the fixture demo to inspect a fully offline example.")
        else:
            st.caption("Live requests are made only after you submit a research question.")
    else:
        brief = result.brief
        state = getattr(result, "run_state", None)
        st.subheader("Latest research run")
        st.caption(st.session_state.active_question)
        if brief.demo_mode:
            st.warning("DEMO_MODE — this result uses committed fixtures, not a live IBM or OpenAlex response.")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Sources", len(state.papers) if state else 0)
        m2.metric("Candidate claims", len(state.claims) if state else 0)
        m3.metric("Verified claims", sum(v.outcome.value == "ACCEPTED" for v in result.verification_results))
        m4.metric("Final report", "Abstained" if brief.is_abstention else ("Validated" if result.validated else "Not validated"))
        if brief.is_abstention:
            st.warning(brief.abstention_reason or "Evidence was insufficient.")
        else:
            st.markdown("### Executive overview")
            st.write(brief.overview or brief.thematic_summary)
            st.markdown("### Evidence-backed findings")
            for item in brief.evidence_statements[:4]:
                st.markdown(f'<div class="verilit-evidence">{item.text}</div>', unsafe_allow_html=True)
            if len(brief.evidence_statements) > 4:
                st.caption(f"{len(brief.evidence_statements) - 4} more statements available in Final Report.")

elif section == "Plan Trace":
    render_plan_trace(result, st.session_state.active_question)
elif section == "Sources":
    render_sources(result, registry)
elif section == "Claims & Evidence":
    render_claims(result, registry)
elif section == "Final Report":
    render_report(result, registry)
elif section == "Verification Dashboard":
    render_verification(result)
elif section == "Run Health":
    render_run_health(result)
elif section == "Downloads":
    render_downloads(result, registry)
