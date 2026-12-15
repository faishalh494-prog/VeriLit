# IBM University Engagement Submission Compliance Matrix

## Source boundary

This matrix is based on the uploaded *AICTE IBM BOB Project Submission Template for Edunet Foundation / IBM University Engagement*. The template names the submission theme **“Exploring the Power of Agentic AI with IBM Granite and IBM Bob”** and shows the slide sections and repository artifacts below. No separate official scoring rubric, detailed technical policy, or disqualification rules were included in the supplied files. Those items remain **UNKNOWN** until the programme's official instructions are supplied.

## Template requirement mapping

| Requirement visible in supplied template | VeriLit evidence | Status | Remaining action / limitation |
|---|---|---|---|
| Project title and problem statement | `docs/PROBLEM_STATEMENT.md`; slide deck | Prepared | Student should review the wording. |
| Student name, passport photo, email and mobile/WhatsApp | Name can be populated as Faishal Hussain | Partial | Photo, email and mobile are intentionally left as editable placeholders; do not invent personal details. |
| Project domain and title | Research Intelligence / AI; VeriLit title | Prepared | Confirm whether the programme expects a narrower domain label. |
| Proposed solution | Custom multi-agent research workflow with deterministic evidence validation | Implemented in code | Live IBM acceptance remains unverified. |
| Technology used: IBM Granite | Configurable watsonx.ai chat client and agent adapters in `verilit/llm/` and `verilit/agents/` | Implemented / live unverified | Model availability, tool schema acceptance and a live end-to-end run were not performed in this environment. |
| Technology used: IBM Bob platform | Historical `docs/BOB_LOG.md` records partial engineering work; internship labs are documented | Partial / evidence missing | No genuine VeriLit IBM Bob workspace screenshot or verified visual orchestration evidence is in the project ZIP. Do not claim full Bob-built orchestration. |
| Required project files | `app.py`, `requirements.txt`, `verilit/`, `tests/`, `eval/`, `docs/`, `.env.example` | Prepared | The template's `Style.css`, `.env`, and `Index.html` examples do not match this Streamlit/Python architecture. Styling lives in `verilit/ui/theme.py`; a real `.env` must never be included; no `Index.html` is required by the current app. |
| IBM Bob screenshots | No genuine VeriLit Bob workspace images in supplied archive | Missing | Insert actual Bob workspace screenshots if the programme requires them. The sample images in the template are from a different project and are removed. |
| Architecture blueprint | Editable native PowerPoint architecture diagram and `docs/ARCHITECTURE.md` | Prepared | Diagram represents the source code, not proof of a Bob visual workflow. |
| Role of Agentic AI | Planner, Reader, advisory Judge, Synthesizer, Python orchestrator and deterministic verifier | Implemented / diagrammed | Judge remains advisory; deterministic checks are authoritative. |
| Project output screenshots / 2–3 prompts | One actual deterministic DEMO_MODE fixture run represented in editable evidence panels | Prepared with fixture label | Not live Granite/OpenAlex output and not three separately evaluated prompts. Replace with genuine live screenshots if required. |
| Novelty and uniqueness | Exact provenance spans, immutable registry, LLM-independent checks, rejected-claim leakage controls, abstention | Implemented in code | No claim of zero hallucinations or complete review coverage. |
| Public GitHub URL | `https://github.com/faishalh494-prog/VeriLit` | URL supplied from project context; current access not re-verified here | Open the URL and verify public access before submission. Ensure the final PPTX and problem-statement PDF are uploaded. |
| Problem-statement PDF in GitHub | `VeriLit_Problem_Statement.pdf` | Prepared for package | Upload to the public repository after final review. |
| Future scope | Full-text retrieval where licensed, richer source providers, human review, larger evaluation | Prepared | Clearly future work, not current capability. |
| Credly certificate | User's two recorded AI/Cybersecurity badges | Placeholder only | Insert actual Credly badge images/URLs. The template's sample certificate belongs to another person and is excluded. |
| IBM Bob certificate | User completed IBM Bob-related SkillsBuild lab; image not present in ZIP | Placeholder only | Insert the user's actual certificate if one was issued. Do not reuse the template's redacted sample certificate. |
| Presentation PPTX | Editable deck based on the supplied 20-slide template | Prepared | Review placeholders and replace personal/certificate/Bob screenshots before final submission. |

## IBM technology and service claims

- IBM watsonx.ai / Granite integration code exists and is wired into the live-mode path; this package's tests are mocked/offline. No live IBM request was made during this run.
- The model identifier in configuration is `ibm/granite-4-h-small`; actual current availability and tool-calling acceptance are **not live verified**.
- OpenAlex retrieval is implemented; live Bearer authentication was not tested in this environment.
- IBM Bob learning is documented, but full application orchestration inside the Bob visual platform is **not evidenced** by the supplied ZIP.

## Status legend

- **Implemented**: present in source code or editable deliverable.
- **Prepared**: content/artifact is created but user-specific evidence must be inserted or reviewed.
- **Partial**: only part of the visible requirement is evidenced.
- **Missing**: required evidence is absent.
- **Unknown**: the supplied sources do not establish the rule or status.

This matrix must be updated if the programme coordinator supplies a separate rubric or mandatory implementation rule.
