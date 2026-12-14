# docs/HANDOFF.md — VeriLit Project Status

> This document is updated after each completed milestone.
> Do not record secret values. Record variable names and status only.

---

## Current Milestone

**M0 — Repository Scaffolding**

## Milestone Status

| Item | Status |
|---|---|
| Repository inspection | ✅ Complete |
| Legacy files verified (agent.py, app.py, README.md, .gitignore) | ✅ Complete |
| `v0-citetrail` tag created | ✅ Complete |
| `release/verilit-a` branch created | ✅ Complete |
| Complete folder architecture created | ✅ Complete |
| Python package `__init__.py` files created | ✅ Complete |
| `.gitkeep` files for empty directories | ✅ Complete |
| `AGENTS.md` engineering rules created | ✅ Complete |
| All `docs/` skeleton files created | ✅ Complete |
| `.env.example` template created | ✅ Complete |
| `requirements.txt` and `requirements-dev.txt` created | ✅ Complete |
| `LICENSE` created | ✅ Complete |

## Not Started

- M1 — Hardening and reproducibility
- Core VeriLit agent implementation
- IBM watsonx.ai integration (VeriLit)
- OpenAlex retrieval tool (VeriLit)
- Deterministic verifier implementation
- Security and guardrails implementation
- Observability and tracing implementation
- Report renderer implementation
- Unit and integration tests
- Evaluation harness

## Existing Legacy Files — Preserved

| File | Status |
|---|---|
| `agent.py` | ✅ Untouched — CiteTrail legacy agent |
| `app.py` | ✅ Untouched — CiteTrail Streamlit frontend |
| `README.md` | ✅ Untouched — CiteTrail documentation |
| `.gitignore` | ✅ Untouched |

The CiteTrail legacy application remains fully operational. No CiteTrail functionality has been removed or modified.

## Current Branch and Commit

- **Branch:** `release/verilit-a`
- **Base commit:** `b8816d636a4a2629cf90ad5fe8861a2d244b3dbb` — _Initial commit: CiteTrail Evidence-Locked Research Agent_
- **Tag:** `v0-citetrail` → `b8816d6` (legacy baseline snapshot)

## Next Milestone

**M1 — Hardening and Reproducibility**

Planned scope (requires explicit approval before starting):
- Pin all dependency versions in `requirements.txt` and `requirements-dev.txt`.
- Implement `verilit/config.py` with environment variable loading and validation.
- Implement `verilit/models.py` Pydantic data contracts.
- Establish CI configuration.

## Environment Variables

| Variable | Status |
|---|---|
| `WATSONX_API_KEY` | Not configured for VeriLit (used by legacy CiteTrail) |
| `WATSONX_PROJECT_ID` | Not configured for VeriLit (used by legacy CiteTrail) |
| `WATSONX_URL` | Defined in `.env.example` — not configured |
| `OPENALEX_API_KEY` | Not configured for VeriLit (used by legacy CiteTrail) |
| `OPENALEX_EMAIL` | Defined in `.env.example` — not configured |
| `VERILIT_MAX_PAPERS` | Defined in `.env.example` — not configured |
| `VERILIT_MAX_RETRIES` | Defined in `.env.example` — not configured |
| `VERILIT_LOG_LEVEL` | Defined in `.env.example` — not configured |

> Secret values are never recorded here. Only variable names and configuration status.

---

_Last updated: M0 — Repository Scaffolding, 14 December 2026_
