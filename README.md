# CiteTrail — Evidence-Locked Research Agent

CiteTrail is an evidence-locked academic research assistant built with IBM watsonx.ai (`ibm/granite-4-h-small`), the OpenAlex Works API, Python, and Streamlit. Every synthesized literature answer is strictly grounded in live peer-reviewed abstracts retrieved via native LLM tool calling, eliminating fabricated citations and unverified claims.

## Architecture Overview

1. **Query & Tool Invocation (`ibm/granite-4-h-small` on IBM Cloud `us-south`):** Converts a research question into a structured `search_openalex_papers` function call.
2. **Evidence Retrieval & Abstract Reconstruction (`agent.py`):** Queries OpenAlex for peer-reviewed works, decodes `abstract_inverted_index` payloads into plain text, and assigns deterministic reference tags (`[P1]..[Pn]`).
3. **Evidence-Locked Synthesis (`agent.py`):** Feeds the verified JSON evidence back to Granite (`role: "tool"`) under strict grounding rules requiring inline `[Pn]` citations and explicit disclosure when evidence is insufficient.
4. **Interactive Audit UI (`app.py`):** Displays the synthesized answer alongside expandable OpenAlex source cards (authors, citation counts, clickable DOIs, OpenAlex IDs, and reconstructed abstracts) and exports a downloadable `.json` audit trail.

## Project Structure

- `agent.py` — IBM IAM auth, Granite tool-calling loop, OpenAlex search & abstract reconstruction
- `app.py` — Streamlit frontend with evidence trail cards and JSON audit export
- `.env` — Local API credentials (excluded from Git via `.gitignore`)
- `.gitignore` — Protects `.env`, `.venv`, and cache files
- `README.md` — Project documentation

## Setup & Execution (Windows)

1. Create and activate virtual environment:
   `python -m venv .venv` and `.\.venv\Scripts\Activate.ps1`
2. Install dependencies:
   `pip install requests python-dotenv streamlit`
3. Configure `.env` with `WATSONX_API_KEY`, `WATSONX_PROJECT_ID`, and `OPENALEX_API_KEY`.
4. Launch the application:
   `streamlit run app.py`
