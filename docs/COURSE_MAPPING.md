# docs/COURSE_MAPPING.md — Technical Learning Objective Mapping

This mapping describes implemented technical themes. It does not claim Edunet, IBM or
AICTE endorsement or the existence of specific programme requirements not provided by the
project's official evidence.

| Learning theme | VeriLit implementation | Evidence |
|---|---|---|
| Generative AI application design | Planner, Judge and Synthesizer roles | `verilit/agents/` |
| Responsible AI and abstention | Deterministic verification, evidence grounding and safe fallback | `verilit/verify/` |
| Prompt safety | Question guard, injection scanner and untrusted-text delimiters | `verilit/security/` |
| API integration | IBM chat client and OpenAlex retrieval | `verilit/llm/`, `verilit/tools/` |
| Software state management | Custom RunState and orchestrator transitions | `verilit/state.py`, `verilit/orchestrator.py` |
| Testing and reproducibility | Unit/integration/UI/evaluation suites and pinned dependencies | `tests/`, `eval/`, `requirements*.txt` |
| Responsible deployment | DEMO_MODE, secret handling and Streamlit configuration | `app.py`, `.streamlit/config.toml` |
| Technical communication | Architecture, handoff, security and evaluation documentation | `docs/` |
