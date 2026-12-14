# docs/HANDOFF.md — VeriLit Project Status

> This document is updated after each completed milestone.
> Do not record secret values. Record variable names and status only.

---

## Current Milestone

**M1 — Hardening and Reproducibility — COMPLETE**

## M1 Milestone Status

| Item | Status |
|---|---|
| Dependency pinning (requirements.txt, requirements-dev.txt) | ✅ Complete |
| `.env.example` with all required variables | ✅ Complete |
| `.gitignore` UTF-8 without BOM, VeriLit patterns added | ✅ Complete |
| `verilit/config.py` — typed config, demo/live mode, validation | ✅ Complete |
| `verilit/security/redact.py` — URL key, Bearer, text redaction | ✅ Complete |
| Legacy `agent.py` — OpenAlex key moved to Authorization header | ✅ Complete |
| Legacy `agent.py` — exception text redacted before logging | ✅ Complete |
| Legacy `app.py` — generic UI error with trace ID | ✅ Complete |
| `README.md` rewritten for VeriLit | ✅ Complete |
| Unit tests: 14/14 passed | ✅ Complete |
| Smoke test: `streamlit run app.py` started successfully | ✅ Complete |
| `git diff --check` clean | ✅ Complete |

## M0 Milestone Status

| Item | Status |
|---|---|
| Repository inspection | ✅ Complete |
| Legacy files verified (agent.py, app.py, README.md, .gitignore) | ✅ Complete |
| `v0-citetrail` tag created at b8816d6 | ✅ Complete |
| `release/verilit-a` branch created | ✅ Complete |
| Complete folder architecture | ✅ Complete |
| Python package `__init__.py` files | ✅ Complete |
| `.gitkeep` files for empty directories | ✅ Complete |
| `AGENTS.md` engineering rules | ✅ Complete |

## Existing Legacy Files

| File | Status |
|---|---|
| `agent.py` | ✅ Security-patched (M1) — research behaviour unchanged |
| `app.py` | ✅ Security-patched (M1) — UI behaviour unchanged |
| `README.md` | ✅ Rewritten for VeriLit (M1) |
| `.gitignore` | ✅ BOM removed, VeriLit patterns appended |

## Current Branch and Commits

- **Branch:** `release/verilit-a`
- **Commit 1 (M0 scaffold + M1 foundation):** `84fd75a`
  — `chore(m1): harden configuration and reproducibility`
- **Commit 2 (legacy security patch):** `24e2387`
  — `fix(security): protect legacy OpenAlex credentials and errors`
- **Tag:** `v0-citetrail` → `b8816d6` (legacy baseline snapshot, unchanged)

## Files Changed in M1

**New files:**
- `verilit/config.py` — configuration module
- `verilit/security/redact.py` — redaction utilities
- `tests/unit/test_config.py` — 4 config tests
- `tests/unit/test_redact.py` — 7 redaction tests
- `tests/unit/test_legacy_security.py` — 2 legacy security regression tests
- `tests/unit/__init__.py`, `tests/__init__.py` — test package inits

**Modified files:**
- `agent.py` — OpenAlex credential moved to header; exception redaction; trace ID
- `app.py` — generic UI error with trace ID
- `README.md` — rewritten for VeriLit
- `.gitignore` — BOM removed, VeriLit patterns added
- `.env.example` — all required variables, documented defaults
- `requirements.txt` — pinned versions
- `requirements-dev.txt` — pinned versions

## Test Results

```
pytest tests/unit/ -v
14 passed in 1.93s (Python 3.14.2, pytest-9.1.1)
```

| Test file | Tests | Result |
|---|---|---|
| test_config.py | 4 | ✅ All passed |
| test_redact.py | 7 | ✅ All passed |
| test_legacy_security.py | 2 | ✅ All passed (mocked, no live quota) |
| **Total** | **14** | **14/14 passed** |

Smoke test: `streamlit run app.py --server.headless true` — process ran successfully for 8 seconds, terminated cleanly.

## Known Issues

None. The CiteTrail application remains operational.

## Not Started

- M2: Pydantic research data contracts and OpenAlex client v2
- Deterministic evidence verifier implementation
- Multi-agent orchestrator
- Planner, Reader, Judge, Synthesizer agents
- VeriLit report renderer

## Next Three Tasks (M2)

1. Define Pydantic data contracts in `verilit/models.py` (Paper, Claim, EvidenceSpan, RunState).
2. Implement `verilit/tools/openalex.py` — OpenAlex v2 retrieval client with bounded retries.
3. Add integration test fixture in `tests/fixtures/openalex/` and test the retrieval client.

## Run Commands

```bash
# Run the application
streamlit run app.py

# Run all unit tests
pytest tests/unit/ -v

# Run with coverage
pytest tests/unit/ --cov=verilit --cov-report=term-missing
```

## Environment Variables

| Variable | Status |
|---|---|
| `WATSONX_API_KEY` | Not configured for VeriLit (used by legacy CiteTrail) |
| `WATSONX_PROJECT_ID` | Not configured for VeriLit (used by legacy CiteTrail) |
| `WATSONX_URL` | Defined in `.env.example` — not configured |
| `WATSONX_MODEL_ID` | Defined in `.env.example` — default: `ibm/granite-4-h-small` |
| `WATSONX_API_VERSION` | Defined in `.env.example` — default: `2024-03-19` |
| `OPENALEX_API_KEY` | Not configured for VeriLit (used by legacy CiteTrail) |
| `CROSSREF_MAILTO` | Defined in `.env.example` — not configured |
| `DEMO_MODE` | Defined in `.env.example` — default: `false` |
| `MAX_RUNS_PER_SESSION` | Defined in `.env.example` — default: `3` |
| `DAILY_RUN_CAP` | Defined in `.env.example` — default: `20` (provisional) |
| `RUN_TOKEN_BUDGET` | Defined in `.env.example` — default: `8000` (provisional) |

> Secret values are never recorded here.

---

_Last updated: M1 — Hardening and Reproducibility, 14 December 2026_
