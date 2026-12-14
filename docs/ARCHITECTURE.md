# docs/ARCHITECTURE.md — VeriLit System Architecture

> **Blueprint:** VeriLit Blueprint v2, 14 December 2026.
> This document describes the approved system architecture.
> Do not modify the architecture without explicit approval.

---

## Overview

VeriLit is an evidence-governed academic literature research assistant.

It accepts a research question, creates a research plan, searches academic literature using OpenAlex, extracts claims and their original supporting evidence spans, validates source identity and evidence through deterministic Python verification, assesses semantic support where available, and generates a traceable research report.

## Architecture Pattern

**Custom Python state-machine orchestrator with specialised LLM roles and an independent deterministic verifier.**

This is not a framework-based agent loop. The orchestrator is hand-written Python that owns the full execution graph.

## Components

```
User Input
    │
    ▼
Orchestrator (state_machine)
    │
    ├─► Planner Agent       — research plan from question
    │
    ├─► OpenAlex Tool       — paper retrieval
    │
    ├─► Reader Agent        — claim + evidence span extraction
    │
    ├─► Deterministic Verifier (identity, evidence, numeric, final, abstain)
    │       └── No LLM. No network. Pure Python.
    │
    ├─► Judge Agent         — semantic support assessment
    │
    └─► Synthesizer Agent   — traceable report generation
            │
            ▼
        Report Renderer
```

## IBM Integration

- **Model:** `ibm/granite-4-h-small`
- **Platform:** IBM watsonx.ai Runtime
- **Auth:** IBM Cloud IAM (API key → Bearer token)
- **Region:** `us-south` (Dallas)

## External Data Source

- **OpenAlex Works API** — peer-reviewed academic literature retrieval

## Cross-Cutting Concerns

| Concern | Module |
|---|---|
| Input guardrails | `verilit/security/guards.py` |
| Prompt injection | `verilit/security/injection.py` |
| PII/credential redaction | `verilit/security/redact.py` |
| Execution tracing | `verilit/observability/trace.py` |
| Incident logging | `verilit/observability/incidents.py` |
| Usage tracking | `verilit/observability/usage.py` |
| Response caching | `verilit/cache/store.py` |

## What Is Not In Scope

- LangGraph, LangChain, or any agent framework
- Vector databases or embeddings
- FastAPI or REST server
- React or any frontend beyond Streamlit
- Kubernetes or container orchestration
- Crossref integration (future optional)
- BibTeX export (future optional)

## Runtime and UI Boundaries

The orchestrator owns planning, discovery, reading, verification, judging, synthesis and final
validation. `app.py` only collects input, selects DEMO_MODE or live availability, invokes the
orchestrator and renders an approved `M5PipelineResult`. It does not discover sources, verify
claims or make provider requests directly.

DEMO_MODE reads committed fixtures and never requires credentials or network access.

## M7 Evaluation

The `eval/` package runs reproducible fixture-backed measurements only. Unknown human support,
baseline, live latency and measured token usage remain unknown. Evaluation outputs do not
represent live provider performance.

---

_Full implementation details to be added during M1 and subsequent milestones._
