# AGENTS.md — VeriLit Project Engineering Rules

> **Blueprint authority:** VeriLit Blueprint v2, 14 December 2026.
> These rules are binding for all contributors and AI agents working on this repository.

---

## 1. Architecture Compliance

- Follow the VeriLit Blueprint v2 architecture. Do not redesign the product or introduce new frameworks.
- The approved architecture is a **custom Python state-machine orchestrator** with specialised LLM roles and an independent deterministic verifier.
- Do not add LangGraph, LangChain, FastAPI, React, vector databases, embeddings, Kubernetes, microservices, or any infrastructure not in the approved blueprint.

## 2. Legacy Preservation

- **Do not delete, rewrite, or modify `agent.py` or `app.py`** until the planned M6 frontend migration is explicitly approved.
- Do not remove CiteTrail functionality. The legacy application must remain fully operational.
- Do not overwrite user-made changes to any existing file.

## 3. Module Responsibilities

Each module has a single defined responsibility. Do not duplicate logic across modules.

| Module | Responsibility |
|---|---|
| `verilit/orchestrator.py` | State-machine coordination only |
| `verilit/agents/` | Specialised LLM roles (planner, reader, judge, synthesizer) |
| `verilit/tools/` | External API retrieval (OpenAlex) |
| `verilit/verify/` | Deterministic, LLM-free, network-free verification |
| `verilit/llm/` | IBM watsonx.ai client, prompts, output schemas |
| `verilit/security/` | Input guardrails, injection detection, redaction |
| `verilit/observability/` | Tracing, incident logging, usage tracking |
| `verilit/cache/` | Request-scoped caching only |
| `verilit/report/` | Report rendering from verified evidence |

Agents **must not bypass the Orchestrator**. All agent invocations are routed through the orchestrator.

## 4. Code Quality

- Write minimal, readable, and maintainable Python.
- Avoid unnecessary abstractions and over-engineering.
- Keep functions small and single-purpose.
- Use typed, validated data contracts (Pydantic models in `verilit/models.py`).
- No untyped public interfaces in core modules.

## 5. Verifier Independence

- The `verilit/verify/` package must never make LLM calls.
- The `verilit/verify/` package must never make network calls.
- Verification is deterministic: same inputs always produce the same verdict.
- Do not allow verification results to be overridden by agent output.

## 6. Dependencies

- Do not introduce new dependencies without explicit justification and approval.
- Record all production dependencies in `requirements.txt`.
- Record all dev/test dependencies in `requirements-dev.txt`.
- Pin exact versions before any milestone delivery.

## 7. Credentials and Secrets

- **Never commit secrets, API keys, tokens, or credentials to source control.**
- All credentials are sourced from environment variables.
- The `.env` file is excluded by `.gitignore`. Use `.env.example` for templates.
- Record only variable names (not values) in handoff documentation.

## 8. Bounded Execution

- Apply bounded retries on all external calls (OpenAlex, watsonx.ai IAM).
- Track and limit model call count and token usage per research run.
- Apply execution time limits to prevent runaway pipelines.

## 9. Testing

- Write meaningful tests for all core behaviour.
- Unit tests go in `tests/unit/`. Integration tests go in `tests/integration/`.
- Fixtures go in `tests/fixtures/` (openalex, granite, poisoned).
- **Never fake test success or claim unverified functionality.**
- Do not ship a milestone without passing tests for the milestone's deliverables.

## 10. Optional Features

- **Never implement optional features without explicit user approval.**
- Crossref integration, BibTeX export, and any features not in the core blueprint require explicit sign-off before implementation begins.

## 11. Handoff Documentation

- Update `docs/HANDOFF.md` after each completed milestone.
- Record actual branch name, commit hash, completed work, and next steps.
- Do not fabricate progress or claim work is done before it is verified.

## 12. Branch Discipline

- Do not work directly on `main`.
- All VeriLit development happens on `release/verilit-a` or milestone branches cut from it.
- The `v0-citetrail` tag marks the legacy baseline. Do not alter or move it.
