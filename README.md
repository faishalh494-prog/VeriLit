# VeriLit — Evidence-Governed Academic Research Intelligence

VeriLit plans and executes evidence-bounded literature research. It combines a custom Python
state machine, deterministic source and claim verification, advisory LLM assessment and a
validated literature-report contract.

It is designed to preserve uncertainty and abstain when evidence is insufficient. It does not
claim comprehensive coverage or perfect factual accuracy.

---

## What is implemented

| Component | Status |
|---|---|
| M0 preflight close-out | Implemented; live external checks pending |
| Configuration and redaction | Implemented |
| OpenAlex retrieval and reliability controls | Implemented; live smoke pending |
| Deterministic evidence verifier | Implemented |
| Planner, Reader, Judge and Synthesizer | Implemented; live provider behavior unverified |
| Seven-section Streamlit workspace | Implemented |
| DEMO_MODE fixture replay | Implemented and offline-tested |
| Reproducible M7 evaluation harness | Implemented with unknown/live measurements preserved |
| Streamlit deployment preparation | Implemented; public deployment pending |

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

To run without IBM or OpenAlex credentials:

```
DEMO_MODE=true
```

### 4. Run the VeriLit application

```
streamlit run app.py
```

### 5. Run tests and offline evaluation

```
pytest tests/unit/ -q
pytest tests/integration/ -q
python -m eval.evaluate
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
├── verilit/          VeriLit evidence-governed system
│   ├── config.py     Centralised configuration
│   ├── security/     Redaction, guardrails, injection detection
│   ├── agents/       Planner, Reader, Judge, Synthesizer
│   ├── verify/       Deterministic evidence verifier
│   ├── llm/          IBM watsonx.ai client
│   ├── ui/           M6 presentation components
│   └── ...
├── tests/            Unit and integration tests
├── eval/             Reproducible M7 offline evaluation assets
├── results/          Machine-readable offline evaluation outputs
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
