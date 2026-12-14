# docs/BOB_LOG.md — IBM Bob Engineering Log

> Record AI-assisted engineering sessions here.

---

## M1 Corrections + Rebranding + M2 | 2026-12-14

### Objective
1. Fix M0 file count discrepancy and M1 exception logging security gap.
2. Rebrand active project files from CiteTrail to VeriLit.
3. Implement M2: typed research contracts, run state machine, source identity registry, OpenAlex discovery client.

### Work Performed

**State check:** branch `release/verilit-a`, tag `v0-citetrail` → `b8816d6` confirmed.

**M0 file count correction:**
- Previous reports stated 51 new files in M0.
- `git diff --name-only --diff-filter=A b8816d6 84fd75a` = **59 files added**.
- Corrected in HANDOFF.md.

**M1 security correction (app.py logging gap):**
- `logging.error("Pipeline error [trace=%s]: %s", trace_id, exc)` could log raw exception text.
- Fixed to `logging.error("... (%s): %s", trace_id, type(exc).__name__, redact_text(str(exc)))`.
- Added `from verilit.security.redact import redact_text` to app.py.
- 4 regression tests in `tests/unit/test_app_log_security.py`.

**Rebranding (active files only):**
- `app.py`: page title, sidebar title/caption, main header, download filename.
- `README.md`: `cd CiteTrail` → `cd VeriLit`, folder path in structure, run section heading.
- Historical context preserved (v0-citetrail, legacy agent references in test docstrings).
- GitHub CLI not installed → GitHub rename is a manual action (see HANDOFF.md).
- Local folder rename is a manual action (see HANDOFF.md).

**M2 — `verilit/models.py`:**
- `ClaimStatus` enum: UNVERIFIED, SPAN_VERIFIED, SEMANTICALLY_SUPPORTED, SPAN_NOT_FOUND, CONTRADICTED, ABSTAIN.
- `ResearchRequest`: validated question (10–2000 chars), max_papers (1–10).
- `SearchQuery`, `SearchPlan`: planner output contracts.
- `PaperRecord`: openalex_id required, all other fields Optional; no verification implied.
- `EvidenceSpan`: verbatim source text, separate from claim_text.
- `Claim`: starts UNVERIFIED; evidence_span is Optional.

**M2 — `verilit/state.py`:**
- `RunStatus`: 8 states (PENDING → PLANNING → DISCOVERING → READING → VERIFYING → SYNTHESIZING → COMPLETE; any → ABORTED).
- `RunState` Pydantic model: run_id (UUID hex), created_at, request, status, papers, claims, errors, warnings, usage.
- `transition()`: enforces `_VALID_TRANSITIONS` table; terminal states reject all further transitions.
- `UsageMetadata`: bounded counters (llm_call_count, total_tokens_used, papers_retrieved, claims_extracted, claims_verified).

**M2 — `verilit/verify/identity.py`:**
- `normalize_doi()`: strips resolver prefix, lowercases.
- `normalize_openalex_id()`: strips URL prefix, uppercases W prefix.
- `stable_id()`: DOI-first, OpenAlex ID fallback.
- `SourceRegistry`: dict-backed; `register()` deduplicates; records title/year conflicts; similar titles alone do NOT merge records; registered ≠ verified.

**M2 — `verilit/tools/openalex.py`:**
- `discover_papers()`: bounded search (max 6 papers/query), Authorization header only, explicit timeout.
- `reconstruct_abstract()`: tolerates None, empty, malformed inverted indexes.
- Error handling: `HTTPError` and `RequestException` caught, trace ID generated, `redact_text()` applied before logging, re-raised as `RuntimeError` with no credentials.
- `_parse_work()`: returns None if openalex_id missing.
- Results sliced to `max_results` after deduplication.

### Tests

```
pytest tests/unit/ -v
74 passed in 1.86s
```

| New tests | File | Count |
|---|---|---|
| Logging security regression | test_app_log_security.py | 4 |
| Research contracts | test_models.py | 15 |
| Run state machine | test_state.py | 12 |
| Source identity | test_identity.py | 13 |
| OpenAlex client | test_openalex.py | 16 |
| **New total** | | **60 new** |
| **Running total** | | **74/74 passed** |

Smoke test: `streamlit run app.py --server.headless true --server.port 8502` — PASS (8s).
No live IBM or OpenAlex quota consumed.

### Commits

| Hash | Message |
|---|---|
| `2c4b072` | `fix(security): redact legacy exception logs` |
| `ce5ec38` | `refactor(branding): rename CiteTrail project to VeriLit` |
| `3acfd79` | `feat(m2): add research contracts and OpenAlex discovery` |

### Screenshots

No screenshots taken (server-side session, no browser UI captured).

### Known Issues

- GitHub repository rename requires manual action (gh CLI not installed).
- Local folder rename requires closing IDE first; steps in HANDOFF.md.

---

## M1 — Hardening and Reproducibility | 2026-12-14

### Commits

| Hash | Message |
|---|---|
| `84fd75a` | `chore(m1): harden configuration and reproducibility` (61 files, M0+M1) |
| `24e2387` | `fix(security): protect legacy OpenAlex credentials and errors` (2 files) |
| `4a26666` | `docs(m1): update handoff and Bob log for M1 completion` |

### Test Results: 14/14 passed

### Screenshots: None captured.

---

## M0 — Repository Scaffolding | 2026-12-14

- Branch `release/verilit-a` created from `main` HEAD.
- Tag `v0-citetrail` → `b8816d6` created (legacy baseline).
- 59 files added in M0+M1 foundation commit `84fd75a` (count corrected from 51).
- No application logic implemented in M0. No secrets committed.
- M0 scaffold committed as part of M1 Commit 1.

---
