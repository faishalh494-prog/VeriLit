import json
import logging
import uuid

import streamlit as st
from agent import run_citetrail_query, MODEL_ID
from verilit.security.redact import redact_text

_logger = logging.getLogger(__name__)

st.set_page_config(
    page_title="VeriLit — Multi-Agent Research Intelligence",
    page_icon="🔬",
    layout="wide",
)

# --- Sidebar: System Architecture & Guardrails ---
with st.sidebar:
    st.title("🔬 VeriLit")
    st.caption("Multi-Agent Research Intelligence")
    st.divider()
    st.markdown("**Verified Backend Stack**")
    st.markdown(f"- **LLM:** `{MODEL_ID}` (Dallas `us-south`)")
    st.markdown("- **Evidence Source:** OpenAlex Works API")
    st.markdown("- **Mode:** Strict Tool-Grounded Synthesis")
    st.divider()
    st.markdown("**How Evidence Locking Works**")
    st.markdown(
        "1. Granite converts your question into an OpenAlex search tool call.\n"
        "2. Python fetches real peer-reviewed works and reconstructs abstracts.\n"
        "3. Granite synthesizes an answer locked strictly to `[P1..Pn]` abstracts.\n"
        "4. All DOIs and OpenAlex IDs below are rendered directly from API metadata."
    )

# --- Main Header ---
st.header("VeriLit — Evidence-Governed Research Assistant")
st.write(
    "Ask a scientific or technical literature question. Every claim is grounded in "
    "academic records retrieved from OpenAlex via IBM watsonx.ai Granite tool calling."
)

if "query_input" not in st.session_state:
    st.session_state["query_input"] = ""

sample_queries = [
    "What deep learning architectures are used for crop disease detection in recent papers?",
    "How are Vision Transformers applied to medical image segmentation?",
    "What methods are used to mitigate hallucinations in retrieval-augmented generation (RAG)?",
]

triggered_query = None

with st.expander("Try a sample research question", expanded=False):
    cols = st.columns(len(sample_queries))
    for idx, q in enumerate(sample_queries):
        if cols[idx].button(q, key=f"sample_{idx}", use_container_width=True):
            st.session_state["query_input"] = q
            triggered_query = q

user_query = st.text_input(
    "Enter your research question:",
    key="query_input",
    placeholder="e.g., What machine learning models are used for early wildfire detection?",
)

if st.button("Search & Synthesize Evidence", type="primary"):
    if user_query.strip():
        triggered_query = user_query.strip()
    else:
        st.warning("Please enter a research question or click one of the sample buttons above.")

if triggered_query:
    with st.spinner("Calling IBM Granite -> Querying OpenAlex -> Locking Citations..."):
        try:
            result = run_citetrail_query(triggered_query)
            st.session_state["last_result"] = result
            st.session_state["last_query"] = triggered_query
        except Exception as exc:
            trace_id = uuid.uuid4().hex[:8]
            _logger.error(
                "Pipeline error [trace=%s] (%s): %s",
                trace_id,
                type(exc).__name__,
                redact_text(str(exc)),
            )
            st.error(
                f"The research pipeline encountered an error. "
                f"If this persists, contact support with trace ID: **{trace_id}**"
            )

if "last_result" in st.session_state:
    res = st.session_state["last_result"]
    evidence = res.get("evidence", [])

    m1, m2, m3 = st.columns(3)
    m1.metric("Tool Call Executed", "Yes (OpenAlex)" if res.get("tool_called") else "No")
    m2.metric("Verified Papers Retrieved", len(evidence))
    m3.metric("Evidence Lock Status", "LOCKED" if evidence else "NO EVIDENCE")

    st.divider()

    col_ans, col_ev = st.columns([1.6, 1], gap="large")

    with col_ans:
        st.subheader("Synthesized Literature Answer")
        st.markdown(res.get("answer", ""))

        audit_payload = {
            "query": st.session_state.get("last_query"),
            "model": MODEL_ID,
            "tool_called": res.get("tool_called"),
            "answer": res.get("answer"),
            "verified_evidence": evidence,
        }
        st.download_button(
            label="Download Evidence Audit Trail (.json)",
            data=json.dumps(audit_payload, indent=2),
            file_name="verilit_audit.json",
            mime="application/json",
        )

    with col_ev:
        st.subheader("Verified OpenAlex Evidence Trail")
        if not evidence:
            st.warning("No papers were retrieved for this query.")
        else:
            for paper in evidence:
                ref = paper.get("ref_id", "P?")
                title = paper.get("title") or "Untitled Work"
                year = paper.get("year") or "N/A"
                cites = paper.get("cited_by_count", 0)
                with st.expander(f"[{ref}] {title} ({year}) — Citations: {cites}", expanded=False):
                    authors = ", ".join(paper.get("authors") or []) or "Authors not listed"
                    st.caption(f"**Authors:** {authors}")
                    doi = paper.get("doi")
                    oa_id = paper.get("openalex_id")
                    link_parts = []
                    if doi:
                        link_parts.append(f"[DOI Link]({doi})")
                    if oa_id:
                        link_parts.append(f"[OpenAlex Record]({oa_id})")
                    if link_parts:
                        st.markdown(" | ".join(link_parts))
                    st.markdown(f"**Reconstructed Abstract:** {paper.get('abstract')}")
