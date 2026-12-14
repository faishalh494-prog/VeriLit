import streamlit as st

from verilit.config import load_config
from verilit.orchestrator import Orchestrator
from verilit.ui.sections import (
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


st.set_page_config(
    page_title="VeriLit — Research Intelligence Workspace",
    page_icon="V",
    layout="wide",
)

st.markdown(CSS, unsafe_allow_html=True)

if "registry" not in st.session_state:
    st.session_state.registry = SourceRegistry()
if "active_result" not in st.session_state:
    st.session_state.active_result = None
if "active_question" not in st.session_state:
    st.session_state.active_question = ""

config = load_config()
credentials_missing = not bool(config.watsonx_api_key and config.watsonx_project_id)
demo_mode = bool(config.demo_mode or credentials_missing)

with st.sidebar:
    st.markdown(
        '<div class="verilit-brand">V / VeriLit</div>'
        '<div class="verilit-subtitle">Research Intelligence Workspace</div>',
        unsafe_allow_html=True,
    )
    st.divider()
    mode_label = "DEMO MODE" if demo_mode else "LIVE MODE"
    st.markdown(f'<div class="verilit-mode">{mode_label}</div>', unsafe_allow_html=True)
    if credentials_missing:
        st.caption("IBM credentials unavailable. Live execution is disabled.")
    st.divider()
    section = st.radio(
        "Workspace",
        [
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
    st.caption("Evidence-governed research")
    st.caption("No live provider calls at startup")
    if st.button("Load fixture demo", use_container_width=True):
        st.session_state.active_question = "Does the demo treatment improve outcomes?"
        st.session_state.registry = SourceRegistry()
        orchestrator = Orchestrator(
            st.session_state.registry,
            demo_mode=True,
            config=config,
        )
        st.session_state.active_result = orchestrator.run_demo(
            st.session_state.active_question
        )

st.markdown(
    '<div class="verilit-shell-header">'
    '<div><div class="verilit-brand">VeriLit Research Workspace</div>'
    '<div class="verilit-subtitle">Evidence-first academic intelligence</div></div>'
    f'<div class="verilit-mode">{mode_label}</div>'
    '</div>',
    unsafe_allow_html=True,
)

if st.session_state.active_result is None:
    st.subheader("Frame a research question")
    st.write(
        "VeriLit separates source discovery, deterministic verification, advisory assessment "
        "and final report validation."
    )
    example_prompts = [
        "What dose-response evidence exists for caffeine and sustained attention?",
        "How does supervised learning perform in agricultural disease detection?",
        "What evidence compares retrieval augmentation with standalone language models?",
    ]
    if "research_question" not in st.session_state:
        st.session_state.research_question = ""
    for prompt in example_prompts:
        if st.button(prompt, key=f"example_{len(prompt)}", use_container_width=True):
            st.session_state.research_question = prompt
    question = st.text_area(
        "Research question",
        key="research_question",
        height=130,
        placeholder="Ask a specific academic research question...",
    )
    start_disabled = not question.strip()
    if st.button(
        "Run DEMO research" if demo_mode else "Start research",
        type="primary",
        disabled=start_disabled,
        use_container_width=False,
    ):
        st.session_state.active_question = question.strip()
        registry = st.session_state.registry
        orchestrator = Orchestrator(
            registry,
            demo_mode=True,
            config=config,
        )
        if demo_mode:
            st.session_state.active_result = orchestrator.run_demo(question.strip())
        else:
            st.info(
                "Live execution is disabled until the full live pipeline dependencies "
                "are configured and authorized."
            )
            st.stop()

result = st.session_state.active_result
if result is not None:
    state = getattr(result, "run_state", None)
    question = st.session_state.active_question or getattr(
        getattr(result, "brief", None),
        "research_question",
        "",
    )
    col1, col2, col3 = st.columns(3)
    col1.metric("Source count", len(getattr(state, "papers", []) or []) if state else 0)
    col2.metric("Claim count", len(getattr(state, "claims", []) or []) if state else 0)
    col3.metric("Report", "Abstention" if getattr(result.brief, "is_abstention", False) else "Validated")

if section == "Plan Trace":
    render_plan_trace(result, st.session_state.active_question)
elif section == "Sources":
    render_sources(result, st.session_state.registry)
elif section == "Claims & Evidence":
    render_claims(result, st.session_state.registry)
elif section == "Final Report":
    render_report(result, st.session_state.registry)
elif section == "Verification Dashboard":
    render_verification(result)
elif section == "Run Health":
    render_run_health(result)
elif section == "Downloads":
    render_downloads(result, st.session_state.registry)
