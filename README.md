# VeriLit — Evidence-Governed Academic Literature Research Assistant

VeriLit accepts a research question, creates a structured research plan, searches academic literature via the OpenAlex API, extracts claims and their supporting evidence spans, runs deterministic verification, and generates a traceable research report.

Built on IBM watsonx.ai (`ibm/granite-4-h-small`), IBM Cloud IAM, the OpenAlex Works API, and Streamlit.

---

## What is implemented

| Component | Status |
|---|---|
| CiteTrail legacy agent (IBM Granite + OpenAlex tool call) | ✅ Operational |
| CiteTrail Streamlit UI with evidence trail | ✅ Operational |
| VeriLit project scaffold and module structure | ✅ M0 complete |
| Configuration module (`verilit/config.py`) | ✅ M1 complete |
| Credential redaction utilities (`verilit/security/redact.py`) | ✅ M1 complete |
| Dependency pinning and `.env.example` | ✅ M1 complete |
| OpenAlex credential moved to Authorization header | ✅ M1 complete |
| VeriLit multi-agent orchestrator | ✅ M5 runtime implemented |
| Deterministic evidence verifier | ✅ Implemented |
| Planner / Reader / Judge / Synthesizer agents | ✅ Implemented; live availability unverified |
| VeriLit report renderer | ✅ Structured LiteratureBrief |
| DEMO_MODE fixture replay | ✅ Offline |

---

## Setup

**Requirements:** Python 3.12+ · pip

### 1. Clone and create a virtual environment

```
git clone <repo-url>
cd VeriLit
python -m venv .venv
.\.venv\Scripts\Activate.ps1   # Windows PowerShell
```

### 2. Install dependencies

```
pip install -r requirements-dev.txt
```

### 3. Configure environment

```
copy .env.example .env
```

Edit `.env` and fill in your credentials:

```
WATSONX_API_KEY=your-ibm-cloud-api-key
WATSONX_PROJECT_ID=your-watsonx-project-id
OPENALEX_API_KEY=your-openalex-api-key   # optional for public access
```

To run without IBM or OpenAlex credentials (demo/offline mode):

```
DEMO_MODE=true
```

### 4. Run the VeriLit application

```
streamlit run app.py
```

### 5. Run the test suite

```
pytest tests/
```

---

## Environment variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `WATSONX_API_KEY` | Live mode | — | IBM Cloud API key |
| `WATSONX_PROJECT_ID` | Live mode | — | watsonx.ai project ID |
| `WATSONX_URL` | No | `https://us-south.ml.cloud.ibm.com` | watsonx.ai endpoint |
| `WATSONX_MODEL_ID` | No | `ibm/granite-4-h-small` | Granite model ID |
| `WATSONX_API_VERSION` | No | `2025-10-25` | API version string |
| `OPENALEX_API_KEY` | No | — | OpenAlex API key (polite pool) |
| `CROSSREF_MAILTO` | No | — | Email for OpenAlex polite pool |
| `DEMO_MODE` | No | `false` | Skip live credential checks |
| `MAX_RUNS_PER_SESSION` | No | `3` | Max VeriLit runs per session |
| `DAILY_RUN_CAP` | No | `20` | Max runs in a 24-hour window |
| `RUN_TOKEN_BUDGET` | No | `8000` | Max tokens per VeriLit run |

Never commit your `.env` file. It is excluded by `.gitignore`.

---

## Project structure

```
VeriLit/
├── agent.py          Legacy agent (IBM Granite + OpenAlex) — preserved from CiteTrail
├── app.py            Streamlit frontend
├── verilit/          VeriLit multi-agent system (M2+ implementation)
│   ├── config.py     Centralised configuration
│   ├── security/     Redaction, guardrails, injection detection
│   ├── agents/       Planner, Reader, Judge, Synthesizer (planned)
│   ├── verify/       Deterministic evidence verifier (planned)
│   ├── llm/          IBM watsonx.ai client (planned)
│   └── ...
├── tests/            Unit and integration tests
├── docs/             Architecture, security, handoff documentation
└── AGENTS.md         Project engineering rules
```

---

## Limitations and scope

- VeriLit searches OpenAlex abstracts only. Full paper text is not retrieved.
- Verification quality depends on abstract completeness in OpenAlex.
- The system does not guarantee zero hallucinations. The verifier flags unsupported claims; it does not eliminate all model errors.
- OpenAlex covers a broad range of academic works. Coverage of any specific field may vary.
- The live IBM/OpenAlex and live model tool-calling behavior is not verified in this repository. DEMO_MODE replay is not a live result.

---

## Licence

MIT — see [LICENSE](LICENSE).
