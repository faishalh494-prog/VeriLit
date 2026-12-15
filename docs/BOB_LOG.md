# docs/BOB_LOG.md — IBM Bob Engineering Log

> Record AI-assisted engineering sessions here.

---

## Blueprint v2 Part 1 Remediation | 2026-12-14

Preserved the existing M5 implementation and corrected the audit-reproduced defects:

- Fixed claim-ID collisions by assigning and preserving stable claim identities before verification.
- Strengthened final validation against fabricated appended sentences and rejected-claim shingles.
- Added frozen source snapshots, abstract hashes, DOI/OpenAlex/session identity support, retraction flags, and source conflict diagnostics.
- Added normalized exact-span verification, eight-word minimum enforcement, cross-source attribution rejection, numeric/entity/overlap checks, and verifier import-purity coverage.
- Implemented structured main-question and sub-question abstention policies.
- Added 19 Blueprint-specific regression tests.

**Tests:** `python -m pytest tests/unit/ -q` → `271 passed in 2.72s`

**Verification:** `git diff --check` passed. No live IBM/OpenAlex calls or credential/quota usage occurred.

## M5 — Independent Verification and Grounded Synthesis | 2026-12-14

### Bob's Preserved Partial Work

- Preserved and completed the Bob implementation in `verilit/agents/judge.py`.
- Preserved and completed the M5 model additions in `verilit/models.py`.
- Preserved and completed Bob's untracked `verilit/verify/claim_verifier.py` implementation.

### Cline Continuation

- Completed exact span and source-registry verification, numeric/unit consistency, and deterministic repeatability.
- Preserved the Judge's bounded batch-call behavior and repaired claim-text/authority handling.
- Implemented grounded synthesis with approved-claim-only inputs, trusted source attachment, semantic limitation disclosure, and empty-evidence abstention.
- Implemented independent final report validation and safe abstention on validation failure.
- Added M5 state fields and `Orchestrator.run_m5()` stage coordination.
- Added focused verifier, Judge, synthesizer, final-validator, and integration tests.

### Tests

```text
python -m pytest tests/unit/ -q
252 passed in 2.60s
git diff --check
CLEAN
```

No live IBM watsonx.ai or OpenAlex calls were made. No credentials or quota were consumed.

### Remaining Limitations

- Semantic Judge availability and output quality remain provider-dependent.
- Synthesis operates on abstracts only; no full-text or comprehensive/systematic-review claims are made.
- Live provider behavior remains unverified until a separate integration stage.

---

## M3.1 + M4 — API Correction + Evidence Reader | 2026-12-14

### Objective

1. Migrate `verilit/llm/watsonx.py` from legacy `/ml/v1/text/generation` to `/ml/v1/text/chat`.
2. Implement `verilit/agents/evidence_reader.py` — Evidence Reader with exact-substring anchoring.

### Work Performed

**State check:** branch `release/verilit-a`, clean working tree, latest commit `0ac3dc6`.

**M3.1 — API Migration:**
- Replaced `_call_generation()` with `_call_chat()`: endpoint `/ml/v1/text/chat`, body `{model_id, project_id, messages, max_tokens, temperature}`.
- Messages format: `[{"role": "system", "content": str}, {"role": "user", "content": str}]`.
- Replaced `_parse_response()` with `_parse_chat_response()`: extracts `choices[0].message.content` and `usage.prompt_tokens`/`usage.completion_tokens`.
- API version updated to `2024-10-08` (documented in IBM watsonx.ai "Adding generative chat function" article).
- Temperature changed to `0` (deterministic structured output).
- Request field renamed to `max_tokens` (chat API schema).
- `generate()` gains optional `system_prompt` parameter; backward-compatible; Planner unaffected.
- IAM authentication (form-encoded `grant_type=urn:ibm:params:oauth:grant-type:apikey`) confirmed in IBM docs — unchanged.
- Updated `test_watsonx.py`: 49 tests, all chat API, all pass.
- Committed as `f061cd3`.

**M4 — Evidence Reader:**
- `EvidenceReader(client)`: injectable LLM client, processes `PaperRecord` objects.
- `read_paper(paper)`: one LLM call per usable abstract. Abstracts < 20 chars → skipped (no LLM call).
- `read_papers(papers)`: batch of up to 6 papers; raises `ReaderBatchError` if exceeded.
- Prompt: abstract JSON-encoded before embedding (injection resistance).
- System prompt embedded as first message via `system_prompt=` parameter of `generate()`.
- `_parse_and_validate_claims(raw_text)`: strips code fences, parses JSON, validates 0–5 claims, non-empty fields, no duplicate `claim_text`.
- `_anchor_quote(abstract, evidence_quote)`: `str.find` — exact substring only. Returns `(start, end)` end-exclusive or `None`.
- `_build_claim(...)`: builds `EvidenceSpan` with verified char offsets; attaches `openalex_id` from `PaperRecord`, never from model output.
- All claims receive `ClaimStatus.UNVERIFIED`; M5 is responsible for further verification.
- Raw abstracts never logged; only `openalex_id` referenced in warning logs.
- 51 new tests in `test_evidence_reader.py`, all pass.

### IBM API References Used

- `/ml/v1/text/chat`: IBM watsonx.ai documentation — "Adding generative chat function to your applications with the chat API" (version `2024-10-08`).
- IAM token: `POST https://iam.cloud.ibm.com/identity/token` with form data — confirmed in IBM docs.

### Tests

```
pytest tests/unit/ -v
202 passed in 2.18s
```

| New tests | File | Count |
|---|---|---|
| Granite chat API | test_watsonx.py | 49 (+11 vs M3) |
| Evidence Reader | test_evidence_reader.py | 51 |
| **New total** | | **62 new** |
| **Running total** | | **202/202 passed** |

No live IBM network calls. No IBM Lite quota consumed.

### Commits

| Hash | Message |
|---|---|
| `f061cd3` | `fix(m3): migrate Granite inference to text chat API` |
| `0c60d66` | `feat(m4): add evidence reader with exact abstract spans` |

### Known Issues / Blockers

- Model identifier `ibm/granite-4-h-small` not live-verified (by design in this milestone).
- IAM token not cached between calls (deferred to later milestone).

---

## M3 — Granite Client + Research Planner | 2026-12-14

### Objective

Implement the two M3 core components:
1. `verilit/llm/watsonx.py` — IBM watsonx.ai REST client for Granite model invocation.
2. `verilit/agents/planner.py` — Research Planner agent converting a research question to a `SearchPlan`.

### Work Performed

**State check:** branch `release/verilit-a`, clean working tree, latest commit `ad5377b`.

**Rebranding cleanup check:** `verilit/tools/openalex.py` `_USER_AGENT` already references the correct URL (`https://github.com/faishalh494-prog/VeriLit`). No change required.

**SDK decision:** `ibm-watsonx-ai` SDK is not installed in this environment. Implemented the watsonx.ai client using `requests` (already pinned in `requirements.txt`) calling the IBM watsonx.ai REST API directly per official IBM documentation. No new production dependencies introduced.

**`verilit/llm/watsonx.py`:**
- `GraniteClient`: lazy, no network calls on construction. Accepts `api_key`, `project_id`, `base_url`, `model_id`, `api_version`.
- `_fetch_iam_token()`: POST to `https://iam.cloud.ibm.com/identity/token` (form data, `grant_type=urn:ibm:params:oauth:grant-type:apikey`). Returns `access_token`. Raises `WatsonxAuthError` on 400/401/403; `WatsonxTransientError` on network/server errors.
- `_call_generation()`: POST to `{base_url}/ml/v1/text/generation?version={api_version}`. Bearer token in `Authorization` header only. Raises typed exceptions per status code.
- `_parse_response()`: Extracts `generated_text`, `stop_reason`, token counts from `results[0]`. Raises `WatsonxResponseError` on structure failures.
- `generate()`: Orchestrates IAM + inference with one-retry loop for `WatsonxTransientError`. Non-retryable errors propagate immediately.
- `client_from_config(cfg)`: Factory for production use.
- API key and Bearer tokens never logged, never in URLs, never in exception messages.

**`verilit/agents/planner.py`:**
- `ResearchPlanner(client)`: Accepts any `LLMClient` protocol-compatible object (injectable mock or real `GraniteClient`).
- `_build_prompt(question)`: JSON-encodes the research question before embedding — prevents prompt injection.
- `_parse_and_validate(raw_text)`: Strips code fences; extracts JSON object; validates `queries` array: 1–3 items, non-empty `query_text`, case-insensitive duplicate rejection; Pydantic `SearchPlan`/`SearchQuery` validation.
- `plan(request)`: One LLM call per request. Raises `PlannerClientError` on client failure; `PlannerValidationError` on bad output. Never fabricates a plan. Never calls OpenAlex.
- Research question logged by type only; raw text never logged.

### IBM watsonx.ai API Reference

- **IAM token:** `POST https://iam.cloud.ibm.com/identity/token` with `Content-Type: application/x-www-form-urlencoded`, `grant_type=urn:ibm:params:oauth:grant-type:apikey`.
- **Text generation:** `POST {url}/ml/v1/text/generation?version={version}` with `Authorization: Bearer {token}`, body `{model_id, project_id, input, parameters}`.
- Ref: IBM watsonx.ai documentation — "Generating text" REST API.
- **Model identifier used:** `ibm/granite-4-h-small` (configured in `config.py` default; not live-verified in M3).

### Tests

```
pytest tests/unit/ -v
140 passed in 2.04s
```

| New tests | File | Count |
|---|---|---|
| Granite REST client | test_watsonx.py | 38 |
| Research Planner | test_planner.py | 28 |
| **New total** | | **66 new** |
| **Running total** | | **140/140 passed** |

No live IBM network calls. No IBM Lite quota consumed.

### Commits

| Hash | Message |
|---|---|
| `5005815` | `feat(m3): add Granite-backed research planner` |

### Known Issues

- `ibm/granite-4-h-small` model identifier not live-verified in M3 (by design).
- IAM token not cached between calls; will improve in a later milestone if needed.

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
