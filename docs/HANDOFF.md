# docs/HANDOFF.md — VeriLit Project Status

> This document is updated after each completed milestone.
> Do not record secret values. Record variable names and status only.

---

## Current Milestone

**M2 — Core Research Contracts and OpenAlex Discovery — COMPLETE**

## M2 Milestone Status

| Item | Status |
|---|---|
| `verilit/models.py` — Pydantic v2 research data contracts | ✅ Complete |
| `verilit/state.py` — Run lifecycle state machine | ✅ Complete |
| `verilit/verify/identity.py` — Deterministic source identity registry | ✅ Complete |
| `verilit/tools/openalex.py` — Bounded OpenAlex discovery client | ✅ Complete |
| M2 unit tests: 56 new, 74 total — all passed | ✅ Complete |
| Streamlit smoke test | ✅ PASS |
| `git diff --check` | ✅ CLEAN |

## M1 Corrections Applied

| Issue | Fix | Status |
|---|---|---|
| M0 file count stated as 51 — actual count was 59 added files in commit `84fd75a` | Corrected in this document | ✅ |
| `app.py` logged raw exception text (`logging.error(..., exc)`) without redaction — API keys could leak | Replaced with `redact_text(str(exc))`; exception type preserved | ✅ |
| Regression tests for logging boundary | 4 tests in `test_app_log_security.py` | ✅ |

## Rebranding Status

| Item | Status |
|---|---|
| `app.py` UI: page title, sidebar, header, download filename | ✅ Updated to VeriLit |
| `README.md`: project folder path, run instructions | ✅ Updated to VeriLit |
| Historical context (v0-citetrail, legacy agent references) | ✅ Preserved intentionally |
| GitHub repository rename (CiteTrail → VeriLit) | ⚠️ **Manual action required** — see below |
| Local folder rename (CiteTrail → VeriLit) | ⚠️ **Manual action required** — see below |

### GitHub repository rename — manual action required

GitHub CLI (`gh`) is not installed in this environment. The remote remains:

```
https://github.com/faishalh494-prog/CiteTrail
```

To rename the GitHub repository:
1. Go to https://github.com/faishalh494-prog/CiteTrail/settings
2. Under "Repository name", change to `VeriLit` and confirm.
3. Then update the local remote:
   ```
   git remote set-url origin https://github.com/faishalh494-prog/VeriLit
   git remote -v
   ```

### Local folder rename — manual action required

The local project root is `d:\proj\CiteTrail`. All commits and code changes have been made.
Rename the folder **after closing any IDE or tools with the folder open**:

```powershell
Rename-Item -Path "d:\proj\CiteTrail" -NewName "VeriLit"
```

Then reopen the workspace from `d:\proj\VeriLit`. Git history and remote configuration are preserved.

## M1 Milestone Status

| Item | Status |
|---|---|
| Dependency pinning (requirements.txt, requirements-dev.txt) | ✅ Complete |
| `.env.example` with all required variables | ✅ Complete |
| `.gitignore` UTF-8 without BOM | ✅ Complete |
| `verilit/config.py` | ✅ Complete |
| `verilit/security/redact.py` | ✅ Complete |
| Legacy `agent.py` — OpenAlex key in Authorization header | ✅ Complete |
| Legacy `app.py` — generic UI error with trace ID | ✅ Complete |
| `README.md` rewritten for VeriLit | ✅ Complete |

## M0 Milestone Status (corrected)

| Item | Status |
|---|---|
| Repository inspection | ✅ Complete |
| `v0-citetrail` tag created at b8816d6 | ✅ Complete |
| `release/verilit-a` branch created | ✅ Complete |
| Complete folder architecture | ✅ Complete |
| **Files added in M0+M1 foundation commit:** 59 (not 51 as previously stated) | ✅ Corrected |

## Current Branch and Commits

- **Branch:** `release/verilit-a`
- **b8816d6** — Initial commit: CiteTrail Evidence-Locked Research Agent (baseline)
- **84fd75a** — `chore(m1): harden configuration and reproducibility` (M0+M1 foundation, 61 files)
- **24e2387** — `fix(security): protect legacy OpenAlex credentials and errors`
- **4a26666** — `docs(m1): update handoff and Bob log for M1 completion`
- **2c4b072** — `fix(security): redact legacy exception logs` ← M1 correction
- **ce5ec38** — `refactor(branding): rename CiteTrail project to VeriLit`
- **3acfd79** — `feat(m2): add research contracts and OpenAlex discovery`
- **Tag:** `v0-citetrail` → `b8816d6` (legacy baseline snapshot, unchanged)

## Existing Legacy Files

| File | Status |
|---|---|
| `agent.py` | Security-patched (M1) — research behaviour unchanged |
| `app.py` | Security-patched + rebranded (M1/M1-corr/branding) |
| `README.md` | Rewritten for VeriLit |
| `.gitignore` | BOM removed, VeriLit patterns appended |

## M2 Files Changed

**Implemented:**
- `verilit/models.py` — ResearchRequest, PaperRecord, EvidenceSpan, Claim, ClaimStatus
- `verilit/state.py` — RunState, RunStatus, UsageMetadata, state transitions
- `verilit/verify/identity.py` — normalize_doi, normalize_openalex_id, stable_id, SourceRegistry
- `verilit/tools/openalex.py` — discover_papers, reconstruct_abstract

**New tests:**
- `tests/unit/test_models.py` (15 tests)
- `tests/unit/test_state.py` (12 tests)
- `tests/unit/test_identity.py` (13 tests)
- `tests/unit/test_openalex.py` (16 tests)
- `tests/unit/test_app_log_security.py` (4 tests — M1 correction)

## Test Results

```
pytest tests/unit/ -v
74 passed in 1.86s (Python 3.14.2, pytest-9.1.1)
```

| Test file | Tests | Result |
|---|---|---|
| test_app_log_security.py | 4 | ✅ All passed |
| test_config.py | 4 | ✅ All passed |
| test_identity.py | 13 | ✅ All passed |
| test_legacy_security.py | 2 | ✅ All passed |
| test_models.py | 15 | ✅ All passed |
| test_openalex.py | 16 | ✅ All passed |
| test_redact.py | 8 | ✅ All passed |
| test_state.py | 12 | ✅ All passed |
| **Total** | **74** | **74/74 passed** |

Smoke test: `streamlit run app.py --server.headless true` — PASS (8 seconds, clean exit).

## Live API Verification

No live IBM watsonx.ai or OpenAlex API calls were made during M2. All OpenAlex tests use mocked HTTP responses. Live API verification is planned for integration tests in a later milestone.

## Known Issues / Blockers

1. **GitHub repository not yet renamed.** Manual action required (see above).
2. **Local folder not yet renamed.** Manual action required (see above).
3. `verilit/tools/openalex.py` `_USER_AGENT` still references the old GitHub URL path (`CiteTrail`). Will update automatically after GitHub rename.

## Not Started

- M3: Planner agent, Reader agent, evidence extraction
- Deterministic evidence span verifier (`verilit/verify/evidence.py`)
- Semantic judge agent
- Synthesizer and report renderer
- VeriLit Streamlit dashboard (new)

## Next Three Tasks (M3)

1. Implement `verilit/llm/watsonx.py` — IBM watsonx.ai Granite client with bounded retries and usage tracking.
2. Implement `verilit/agents/planner.py` — convert a research question into a SearchPlan using the LLM client.
3. Implement `verilit/agents/reader.py` — extract claims and EvidenceSpans from paper abstracts.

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
| `WATSONX_API_KEY` | Not configured for VeriLit (used by legacy agent) |
| `WATSONX_PROJECT_ID` | Not configured for VeriLit (used by legacy agent) |
| `WATSONX_URL` | Defined in `.env.example` — not configured |
| `WATSONX_MODEL_ID` | Defined — default: `ibm/granite-4-h-small` |
| `WATSONX_API_VERSION` | Defined — default: `2024-03-19` |
| `OPENALEX_API_KEY` | Not configured for VeriLit (used by legacy agent) |
| `CROSSREF_MAILTO` | Defined in `.env.example` — not configured |
| `DEMO_MODE` | Defined — default: `false` |
| `MAX_RUNS_PER_SESSION` | Defined — default: `3` |
| `DAILY_RUN_CAP` | Defined — default: `20` (provisional) |
| `RUN_TOKEN_BUDGET` | Defined — default: `8000` (provisional) |

> Secret values are never recorded here.

---

_Last updated: M2 — Core Research Contracts and OpenAlex Discovery, 14 December 2026_
