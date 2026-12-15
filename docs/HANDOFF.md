# docs/HANDOFF.md — VeriLit Project Status

> This document is updated after each completed milestone.
> Do not record secret values. Record variable names and status only.

---

## Current Milestone

**M9 — Submission packaging — locally prepared; external acceptance and student evidence pending**

## Final verified milestone status (uploaded archive baseline, packaging fixes listed below)

| Milestone | Implementation | Tested locally | Live verified | Status |
|---|---|---|---|---|
| M0 | Preflight close-out | Branch/tag/config checks | No | PARTIAL |
| M1 | Hardening/configuration | Unit suite | No | IMPLEMENTED |
| M2 | Contracts/immutable registry | Unit suite | No | IMPLEMENTED |
| M3 | OpenAlex reliability | Mocked tests | No | IMPLEMENTED / LIVE_PENDING |
| M4 | Deterministic verification | Unit suite | No | IMPLEMENTED |
| M5 | Agents and orchestrator | Unit/integration suites | No | IMPLEMENTED / LIVE_PENDING |
| M6 | Eight-section Streamlit UI | Source reviewed; runtime UI test blocked here | No | IMPLEMENTED / UI_RUNTIME_NOT_VERIFIED |
| M7 | Offline evaluation harness | Evaluation runner/tests | No | IMPLEMENTED / HUMAN_REVIEW_PENDING |
| M8 | Deployment readiness | Installation/startup verification | No | BLOCKED / DEPLOYMENT_AUTH_REQUIRED |
| M9 | Release docs/diagrams | Documentation checks | No | IMPLEMENTED |

## Local release commits

- `b02fa3d` — M5 tool-call and budget acceptance fix
- `22b2289` — M7 reproducible offline evaluation
- `a83c17c` — M8 deployment readiness
- `38e24b8` — M9 release documentation and screenshot assets
- `39de2cb` — Reformulation, synthesis revision and runtime-budget acceptance fix
- `6eb7944` — M7 human-review worksheet
- `1e462f3433c409ab2821d42b64337143b5df6870` — Release CI workflow
- `2e5fc18` — Final M0 preflight and handoff snapshot

## M6 — Premium Interface

Status: implementation complete; screenshot review performed with the integrated browser at desktop and narrow widths.

- Replaced the legacy direct pipeline entry with the VeriLit eight-section workspace shell, including Overview.
- DEMO_MODE runs fixture-backed `Orchestrator.run_demo()` only and clearly labels output.
- Live execution remains disabled when IBM credentials are unavailable.
- Added Plan Trace, Sources, Claims & Evidence, Final Report, Verification Dashboard, Run Health and Downloads.
- Added Markdown/JSON report exports, per-claim CSV Evidence Ledger, and sanitized JSON Run Audit Manifest.
- Added Streamlit UI tests and actual browser screenshots for desktop and narrow layouts.

## M7–M9 Final Status

| Milestone | Implementation | Tests | Live verification | Remaining blocker |
|---|---|---|---|---|
| M7 Evaluation | Offline dataset and runner implemented | Unit/evaluation tests | Not live | Human review and live/baseline measurements |
| M8 Deployment | Streamlit configuration and instructions prepared | Local startup test | Not deployed | Deployment account and authorization |
| M9 Release documentation | Release docs and diagrams finalized | Documentation checks | Not applicable | No external release gate until M8 |

## Final test evidence

- Unit suite: `300 passed` (non-UI; Streamlit UI test module excluded in this packaging environment)
- Integration suite: `11 passed`
- Offline M7 evaluation: `m7-v2`, one deterministic fixture smoke run; 10-question catalogue prepared but not evaluated
- Human claim-support precision: unknown
- Measured live token usage: unknown
- Production secret scan: clean at the latest pre-commit review
- Fresh isolated dependency install: passed
- DEMO_MODE startup in isolated environment: passed
- Screenshot review: plan, sources, claims/evidence, final report, verification, run health, downloads and 390px narrow layout

## M0 Preflight Close-Out

**Status:** PARTIAL — external preflight evidence pending

- Working branch: `release/verilit-a`
- HEAD: `7802ad42cbd51bc0ff4a1a542fecb1eb0fc4df5a`
- Baseline tag: `v0-citetrail` at `b8816d636a4a2629cf90ad5fe8861a2d244b3dbb`
- Live IBM model/tool discovery: BLOCKED
- Live IBM tool-schema chat: BLOCKED
- OpenAlex Bearer smoke: NOT RUN
- IBM Lite quota: BLOCKED
- Bob sign-in: BLOCKED
- No live provider calls or quota consumption occurred.

## Part 2 — Runtime and Reliability

Part 2 implementation status is partially complete where live external acceptance remains pending.

- OpenAlex client includes required filters, field selection, bounded retries, Retry-After support, host allowlisting and circuit-breaker state.
- Question guard and abstract/claim injection scanning operate in the runtime pipeline.
- Semantic Judge validates allowed labels and evidence-fragment substrings.
- End-to-end `ResearchRequest` orchestration uses existing RunState transitions.
- Trace, incident, usage, cache and runtime budget foundations are implemented.
- DEMO_MODE fixture replay runs without live credentials or network calls.
- Eight offline integration scenarios are covered.

**Current verification:** `python -m pytest tests/unit/ -q` → `271 passed`; `python -m pytest tests/integration/ -q` → `9 passed`; `git diff --check` → clean.

`LIVE_ACCEPTANCE_PENDING`: no live IBM/OpenAlex/ IAM smoke test or measured live token usage was performed.

## Part 1 Remediation — Core Evidence Integrity

`864a288` was remediated for Blueprint v2 evidence-integrity findings.

- Stable claim IDs are assigned before verification and preserved through filtering and synthesis.
- Source registry snapshots are frozen, DOI/OpenAlex identities are validated, session IDs are assigned, and abstract SHA-256 hashes are retained.
- Evidence spans use Unicode NFKC normalization, unified punctuation/whitespace, an eight-word minimum, original-abstract offsets, and cross-source detection.
- Numeric, entity, and content-overlap checks are deterministic and LLM-free.
- Final report validation examines each factual sentence independently and rejects unsupported appended sentences, rejected-claim shingles, unknown markers, and untrusted URL/DOI/email text.
- Retracted sources are excluded from synthesis.
- Abstention templates report searches, counts, rejection groups, and insufficient-evidence reasons.

**Final verification:** `python -m pytest tests/unit/ -q` → `271 passed in 2.72s`; `git diff --check` → clean. No live IBM/OpenAlex calls were made.

## M5 Milestone Status

| Item | Status |
|---|---|
| `verilit/verify/claim_verifier.py` — deterministic claim verifier | ✅ Complete |
| `verilit/agents/judge.py` — advisory semantic judge | ✅ Complete |
| `verilit/agents/synthesizer.py` — grounded synthesizer | ✅ Complete |
| `verilit/verify/final.py` — independent final report validator | ✅ Complete |
| `verilit/orchestrator.py` — M5 pipeline coordination | ✅ Complete |
| M5 unit tests | ✅ 252/252 unit tests pass |
| `git diff --check` | ✅ CLEAN |
| Live IBM/OpenAlex requests | ❌ Not made |

Bob's partial M5 implementations in `judge.py`, `models.py`, and `claim_verifier.py` were preserved and completed rather than replaced. The verifier is deterministic and LLM-free; it validates source identity, end-exclusive exact spans, numeric and unit consistency, and citation registry resolution. The Judge is advisory only and can never approve a deterministically rejected claim. Synthesized statements only reference approved claim IDs and trusted source IDs, with NOT_ASSESSED semantic limitations disclosed. The final validator performs an independent deterministic report check and may return a safe abstention.

The M5 pipeline is verifier → optional Judge → synthesizer → final validator. No synthesis may be reached from an unverified state, and no rejected claim enters the synthesis input.

**Test result:** `python -m pytest tests/unit/ -q` → `252 passed in 2.60s`

**M5 commit:** pending creation; the exact local commit hash will be recorded by the final handoff response.

## M4 Milestone Status

| Item | Status |
|---|---|
| `verilit/agents/evidence_reader.py` — Evidence Reader agent | ✅ Complete |
| `tests/unit/test_evidence_reader.py` — 51 tests | ✅ Complete |
| 202/202 unit tests pass (all milestones) | ✅ Complete |
| `git diff --check` | ✅ CLEAN |
| Live IBM API tested | ❌ Not tested (by design) |

## M4 Architecture

### Evidence Reader (`verilit/agents/evidence_reader.py`)

**Purpose:** Read discovered `PaperRecord` abstracts and extract source-grounded `Claim` objects with exact-substring `EvidenceSpan` anchoring.

**Client injection:** `EvidenceReader(client)` accepts any `LLMClient` protocol-compatible object. Tests inject a deterministic mock; production injects a `GraniteClient`.

**Input constraints:**
- Accepts `PaperRecord` objects from the M2 OpenAlex discovery layer.
- Abstracts are the only evidence source; full papers are never accessed.
- Missing/too-short abstracts (`< 20 chars`) → skipped, no LLM call, `PaperReadResult(skipped=True)`.
- Maximum 6 papers per batch (consistent with M2 discovery limit).
- Batches exceeding 6 raise `ReaderBatchError`.

**Prompt injection resistance:** Each abstract is JSON-encoded before embedding in the prompt, preventing injection from adversarial abstract content.

**Claim extraction:**
- One LLM call per paper with a usable abstract.
- Model returns `{"claims": [...]}` JSON: each claim has `claim_text` and `evidence_quote`.
- Maximum 5 claims per paper.
- Validation rejects: empty/missing fields, duplicate `claim_text`, count > 5, non-JSON output.

**Exact-substring anchoring (mandatory):**
- `_anchor_quote(abstract, evidence_quote)` locates the quote using Python `str.find` — no fuzzy matching, no normalisation.
- Returns `(char_start, char_end)` as end-exclusive offsets, or `None`.
- Candidates where the quote is not an exact substring are silently dropped (logged at WARNING level by opaque paper ID only).
- `EvidenceSpan.char_start` and `char_end` are set from the original abstract's byte positions.

**Source identity:** Always attached from `PaperRecord.openalex_id` by Python. Model output cannot override source identity.

**ClaimStatus:** All extracted claims receive `ClaimStatus.UNVERIFIED`. M5 is responsible for SPAN_VERIFIED / SEMANTICALLY_SUPPORTED / CONTRADICTED.

**Error classes:**

| Exception | Meaning |
|---|---|
| `ReaderValidationError` | Model output failed validation — do not retry |
| `ReaderClientError` | LLM client raised an exception — no fabricated output |
| `ReaderBatchError` | Batch input validation failure |

**Security:**
- Raw abstracts never logged (only opaque `openalex_id` on failure).
- LLM client errors logged by exception type only.
- Abstract text treated as untrusted research data.

**Result type:** `PaperReadResult(paper_id, claims, skipped, error)`.

---

## M3.1 Correction Status

| Item | Status |
|---|---|
| `verilit/llm/watsonx.py` — migrated to `/ml/v1/text/chat` | ✅ Complete |
| `tests/unit/test_watsonx.py` — updated for chat API | ✅ Complete |
| Commit `f061cd3` | ✅ Complete |

**Changes in M3.1:**
- Endpoint: `/ml/v1/text/generation` → `/ml/v1/text/chat`
- Request format: `{"input": str, "parameters": {...}}` → `{"messages": [...], "max_tokens": int, "temperature": int}`
- Response parsing: `results[0].generated_text` → `choices[0].message.content`; `input_token_count` → `usage.prompt_tokens`; `generated_token_count` → `usage.completion_tokens`
- API version: `2024-03-19` → `2024-10-08` (confirmed in IBM docs)
- Temperature: `0.2` → `0` (deterministic)
- `generate()` gains optional `system_prompt` parameter (backward-compatible; Planner unaffected)
- IAM authentication: unchanged (form-encoded `grant_type` + `apikey` confirmed in IBM docs)

---

**M3 — Granite Client + Research Planner — COMPLETE**

## M3 Milestone Status

| Item | Status |
|---|---|
| `verilit/llm/watsonx.py` — IBM watsonx.ai Granite REST client | ✅ Complete |
| `verilit/agents/planner.py` — Research Planner agent | ✅ Complete |
| M3 unit tests: 66 new, 140 total — all passed | ✅ Complete |
| `git diff --check` | ✅ CLEAN |
| Live IBM API tested | ❌ Not tested (by design — M3 uses mocked transport only) |

## M3 Architecture

### A. watsonx.ai Client (`verilit/llm/watsonx.py`)

**SDK approach:** Direct REST API via `requests` (already in `requirements.txt`).
No `ibm-watsonx-ai` SDK is installed or required. The IBM watsonx.ai REST API
is called directly per the official IBM documentation (see reference in module docstring).

**Authentication:** IBM Cloud IAM token exchange.
- POST `https://iam.cloud.ibm.com/identity/token` with `grant_type` and `apikey` as form data.
- Bearer token from `access_token` field used for inference requests.
- API key transmitted as form data only. Never in URLs, exception messages, or logs.
- Bearer tokens never logged or included in exception text.

**Text generation endpoint:**
- `POST {WATSONX_URL}/ml/v1/text/generation?version={WATSONX_API_VERSION}`
- Body: `model_id`, `project_id`, `input`, `parameters` (max_new_tokens, temperature, decoding_method).

**Verified model identifier:** `ibm/granite-4-h-small` (default in Config; overridable via `WATSONX_MODEL_ID`).

**Retry policy:**
- Maximum **one retry** for eligible transient failures: HTTP 429, 500, 502, 503, 504, network errors.
- No retry for: HTTP 400 (`WatsonxRequestError`), HTTP 401/403 (`WatsonxAuthError`), malformed response (`WatsonxResponseError`).
- 1-second sleep between attempts.

**Timeouts:** IAM 15 s, inference 30 s.

**Lazy initialization:** Importing the module makes no network calls. `GraniteClient` construction makes no network calls.

**Typed exceptions:**
| Exception | Meaning |
|---|---|
| `WatsonxAuthError` | IAM or inference auth failure — do not retry |
| `WatsonxRequestError` | Client-side bad request — do not retry |
| `WatsonxTransientError` | Transient provider/network error — retry once |
| `WatsonxResponseError` | Unexpected or malformed provider response |

**Factory:** `client_from_config(cfg)` builds a `GraniteClient` from the application `Config`.

### B. Research Planner (`verilit/agents/planner.py`)

**Purpose:** Convert a `ResearchRequest` into a validated `SearchPlan` with 1–3 academic subqueries.

**Client injection:** `ResearchPlanner(client)` accepts any object satisfying the `LLMClient` protocol. Tests inject a deterministic mock; production injects a `GraniteClient`.

**Prompt construction:** Research question is JSON-encoded before embedding in the prompt. This prevents special characters or adversarial input from altering the prompt structure.

**Validation:** `_parse_and_validate()` enforces:
- Valid JSON output (strips code fences if present).
- `queries` field is a non-empty list of 1–3 items.
- Each item has a non-empty `query_text` string.
- No duplicate `query_text` values (case-insensitive).
- Pydantic `SearchPlan` / `SearchQuery` schema validation.

**Failure modes:**
| Error | Meaning |
|---|---|
| `PlannerClientError` | LLM client raised an exception — no plan fabricated |
| `PlannerValidationError` | Model output failed structural or semantic validation |

**Security:**
- Raw research question never logged.
- LLM client errors logged by exception type only.
- Planner never executes OpenAlex searches (planning only).
- Model output is not treated as trusted instructions.

## Configuration Variables Required for M3

| Variable | Purpose |
|---|---|
| `WATSONX_API_KEY` | IBM Cloud API key for IAM token exchange |
| `WATSONX_PROJECT_ID` | watsonx.ai project UUID |
| `WATSONX_URL` | watsonx.ai service endpoint (default: `https://us-south.ml.cloud.ibm.com`) |
| `WATSONX_MODEL_ID` | Granite model identifier (default: `ibm/granite-4-h-small`) |
| `WATSONX_API_VERSION` | API version date (default: `2024-03-19`) |

> Secret values are never recorded here.

## M3 Files Changed

**Implemented (previously stub-only files):**
- `verilit/llm/watsonx.py` — Full Granite REST client (was 7-line stub)
- `verilit/agents/planner.py` — Full Research Planner agent (was 6-line stub)

**New tests:**
- `tests/unit/test_watsonx.py` (38 tests)
- `tests/unit/test_planner.py` (28 tests)

**No new production dependencies added.** `requests` (already pinned) is the only runtime dependency used.

## Test Results

```
pytest tests/unit/ -v
140 passed in 2.04s (Python 3.14.2, pytest-9.1.1)
```

| Test file | Tests | Result |
|---|---|---|
| test_app_log_security.py | 4 | ✅ All passed |
| test_config.py | 4 | ✅ All passed |
| test_identity.py | 13 | ✅ All passed |
| test_legacy_security.py | 2 | ✅ All passed |
| test_models.py | 15 | ✅ All passed |
| test_openalex.py | 16 | ✅ All passed |
| test_planner.py | 28 | ✅ All passed |
| test_redact.py | 8 | ✅ All passed |
| test_state.py | 12 | ✅ All passed |
| test_watsonx.py | 38 | ✅ All passed |
| **Total** | **140** | **140/140 passed** |

## Live API Verification

No live IBM watsonx.ai calls were made during M3. All watsonx client tests use
mocked HTTP (`unittest.mock.patch`). No IBM Lite quota was consumed.
Live API verification is deferred to integration tests in a later milestone.

## Known Issues / Blockers

1. **GitHub repository rename:** Manual action required (see M2 notes — may already be completed).
2. **Live model availability:** `ibm/granite-4-h-small` identifier is configured per blueprint; not verified against a live endpoint in this milestone. If the model identifier is incorrect when live testing begins, it will surface as a `WatsonxRequestError` (HTTP 400) and must be corrected without code restructure.
3. **IAM token caching:** Each `generate()` call acquires a fresh IAM token. For high-frequency use, caching with expiry tracking should be added in a later milestone.

## Not Started

- M4: Evidence Reader (`verilit/agents/reader.py`) — extracts claims and EvidenceSpans from paper abstracts.
- Deterministic evidence span verifier (`verilit/verify/evidence.py`)
- Semantic judge agent (`verilit/agents/judge.py`)
- Synthesizer (`verilit/agents/synthesizer.py`) and report renderer
- VeriLit Streamlit dashboard (new)

## Next Three Tasks (M4)

1. Implement `verilit/agents/reader.py` — extract claims and EvidenceSpans from paper abstracts using the Granite client.
2. Implement `verilit/verify/evidence.py` — deterministic span verification (no LLM, no network).
3. Integrate Planner + Reader + Verifier into the Orchestrator pipeline.

---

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
| `verilit/tools/openalex.py` `_USER_AGENT` | ✅ Uses `https://github.com/faishalh494-prog/VeriLit` |
| Historical context (v0-citetrail, legacy agent references) | ✅ Preserved intentionally |
| GitHub repository rename (CiteTrail → VeriLit) | ⚠️ **Manual action required** — see below |
| Local folder rename (CiteTrail → VeriLit) | ✅ Completed (D:\proj\VeriLit) |

### GitHub repository rename — manual action required

GitHub CLI (`gh`) is not installed in this environment. The remote was:

```
https://github.com/faishalh494-prog/CiteTrail
```

To rename if not yet done:
1. Go to https://github.com/faishalh494-prog/CiteTrail/settings
2. Under "Repository name", change to `VeriLit` and confirm.
3. Then update the local remote:
   ```
   git remote set-url origin https://github.com/faishalh494-prog/VeriLit
   git remote -v
   ```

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
- **ad5377b** — `docs: record M2 implementation and project rename`
- **5005815** — `feat(m3): add Granite-backed research planner`
- **f061cd3** — `fix(m3): migrate Granite inference to text chat API`
- **0c60d66** — `feat(m4): add evidence reader with exact abstract spans`
- **Tag:** `v0-citetrail` → `b8816d6` (legacy baseline snapshot, unchanged)

## Existing Legacy Files

| File | Status |
|---|---|
| `agent.py` | Security-patched (M1) — research behaviour unchanged |
| `app.py` | Security-patched + rebranded (M1/M1-corr/branding) |
| `README.md` | Rewritten for VeriLit |
| `.gitignore` | BOM removed, VeriLit patterns appended |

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
| `WATSONX_API_KEY` | Required in live mode — not configured for M3 (mocked tests only) |
| `WATSONX_PROJECT_ID` | Required in live mode — not configured for M3 (mocked tests only) |
| `WATSONX_URL` | Defined in `.env.example` — default: `https://us-south.ml.cloud.ibm.com` |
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

_Last updated: M3 — Granite Client + Research Planner, 14 December 2026_


## Current packaging pass — 2026-12-15

The uploaded project archive was re-tested and the final-report validator, usage accounting, runtime budget, native planner fallback, evidence ledger and audit manifest were reviewed. The production orchestrator now attempts the bounded Granite `openalex_search` tool-call path, then falls back deterministically to the original research question if the tool call is absent/invalid. OpenAlex discovery requests are charged against a separate tool-call cap. Partial discovery failures are surfaced as sanitized run warnings while previously retrieved sources remain available. Provider token usage stays unknown when the provider does not report it.

Latest offline checks in this packaging pass: 300 non-UI unit tests passed; 11 integration tests passed; compileall passed; the single-fixture M7 smoke runner completed. Evidence-ledger and audit-manifest exports have dedicated tests. UI tests are not included in the non-UI count because Streamlit was unavailable for installation in this environment. No live IBM/OpenAlex calls were performed.

The M7 runner is intentionally labelled as one deterministic fixture smoke test. The ten-question catalogue is prepared but not evaluated. Live Granite baseline, live model usage/latency, and human review metrics remain unknown.

Internship learning mapping is documented in `docs/INTERNSHIP_LEARNING_IMPACT.md`. IBM submission template mapping and missing Bob/certificate evidence are documented in `docs/IBM_COMPLIANCE.md`.


## Final packaging pass — 2026-12-15 (post-export verification)

- Non-UI unit tests: `300 passed`.
- Integration tests: `11 passed`.
- `python -m eval.evaluate`: completed; `m7-v2` is one offline fixture smoke only, not a ten-question or live model evaluation.
- `python -m compileall -q app.py verilit eval`: passed.
- `git -c core.whitespace=cr-at-eol diff --check`: passed.
- Added CSV Evidence Ledger and sanitized JSON Run Audit Manifest exports with regression tests.
- The project UI has eight sections. Streamlit UI/AppTest and browser interaction checks were not independently rerun in this packaging environment because Streamlit could not be installed.
- Session run limits are session-scoped; daily run counts are stored in local SQLite and shared across sessions that use the same filesystem. This is not a distributed multi-instance quota service.
- No live IBM, OpenAlex, human review, or public deployment verification was performed.
- This packaging copy is not committed or pushed; the included Git metadata points to the uploaded archive's original HEAD.


## Final local verification after persistent run-limit and export changes — 2026-12-15

- Non-UI unit suite: `300 passed`.
- Integration suite: `11 passed`.
- M7 runner: one deterministic fixture smoke, not a live evaluation.
- Python compileall: passed.
- CRLF-aware Git whitespace check: passed.
- UI runtime/AppTest not run in this packaging environment because Streamlit was unavailable.
- Live IBM, OpenAlex, human review, GitHub-public access and Streamlit Cloud deployment remain unverified.
- This final packaging copy has not been committed or pushed; its source history reflects the uploaded ZIP baseline.
