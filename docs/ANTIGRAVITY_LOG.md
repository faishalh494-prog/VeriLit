# docs/ANTIGRAVITY_LOG.md — Decisions and Constraints Log

> Record key decisions, rejected approaches, and binding constraints here.
> This log helps future contributors understand *why* choices were made.

---

## Agent Contribution Record

No Antigravity implementation contribution is recorded in the current repository or local session
history reviewed for this release. The absence of a contribution entry must not be interpreted as
implementation by Antigravity.

## M0 — Repository Scaffolding | 2026-12-14

### Decision: Custom state-machine orchestrator
- Rejected: LangGraph, LangChain, and all agent frameworks.
- Reason: Blueprint v2 mandates a custom Python orchestrator for predictability, testability, and minimal dependencies.

### Decision: Deterministic verifier is LLM-free and network-free
- Reason: The verifier must be independently auditable and reproducible. LLM calls introduce non-determinism.

### Decision: Legacy CiteTrail files are preserved unchanged
- Reason: The M6 frontend migration has not been approved. The existing application must remain operational.

### Decision: No Crossref or BibTeX at scaffold stage
- Reason: These are optional future features. Including them before approval would violate the engineering rules.

### Constraint: No secrets in source control
- `.env` is excluded by `.gitignore`. `.env.example` contains only variable names.

---
