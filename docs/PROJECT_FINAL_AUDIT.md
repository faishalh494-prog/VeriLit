# VeriLit — Current Independent Packaging Audit

**Audit date:** 15 December 2026
**Scope:** Uploaded `VeriLit.zip`, the supplied ultimate execution prompt, and the supplied AICTE / Edunet / IBM project-submission template.

## Corrective engineering changes in this packaging copy

### Final-report validation

- Reworked deterministic final validation to inspect sentence-level report content across thematic summary, overview, evidence statements, comparisons, agreements, differences and sub-question summaries.
- Cross-checks approved/rejected claim IDs, source registry identity, exact abstract-span text and end-exclusive offsets.
- Checks numerical and named-entity support against evidence spans, detects source/citation mismatches and rejects unsupported or rejected-claim leakage.
- Uses a safe abstention path when validation fails.
- Added adversarial regression tests for unsupported narrative, invalid source references/spans, rejected claims, malformed report data and supported positive cases.

### Live workflow wiring and controls

- Added an eight-section Streamlit workspace including Overview and an explicit DEMO/LIVE mode indicator.
- Added a LIVE_MODE assembly path that wires the configured Granite client into Planner, Evidence Reader, Judge and Synthesizer, and connects OpenAlex discovery. Live provider behavior remains unverified.
- The production orchestrator uses a bounded native `openalex_search` tool-call path and falls back deterministically to the original question after an absent/invalid tool response.
- Enforces model-call, token-reservation, elapsed-time, step and external-tool-call budgets before requests.
- Preserves unknown provider token totals as unknown rather than reporting invented zero usage.
- Uses session run caps and an atomic SQLite daily counter shared across sessions on the same filesystem. This is not a distributed multi-instance quota service.
- Discovery errors are surfaced as sanitized warnings while previously retrieved sources remain available for partial-result handling.

### Evidence exports / portfolio-level auditability

- Added a per-claim CSV Evidence Ledger with source identity, abstract hash, exact quote, character offsets, verification outcome and reason code; raw abstracts are not included.
- Added a sanitized JSON Run Audit Manifest with run mode, hashed research question, source metadata/hashes, claim decisions, warnings, and measured usage only when available. It excludes raw abstracts and credentials.

### Evaluation integrity

- Removed misleading ten-question fixture replay and hard-coded performance claims.
- The current M7 runner performs one deterministic fixture smoke run only.
- The ten-question catalogue is prepared but not scored.
- Live Granite baseline, human review, gold recall, Precision@5, fabricated citation rate, end-to-end injection resistance, live latency and measured tokens remain unknown/not evaluated.

### Internship learning mapping

- Added `docs/INTERNSHIP_LEARNING_IMPACT.md` and updated `docs/COURSE_MAPPING.md`.
- Maps AI fundamentals to agent boundaries and structured output; IBM Bob troubleshooting to reproduce/isolate/fix/regression practice; Generative AI cybersecurity to untrusted abstract and prompt-injection controls; and cybersecurity learning to credential/log hygiene and sanitized audit exports.
- Impact levels are qualitative design/process contributions, not measured performance gains or official IBM endorsements.

## Local verification in this packaging environment

| Check | Result |
|---|---:|
| Unit tests, excluding the Streamlit UI test module | **300 passed** |
| Integration tests | **11 passed** |
| `python -m eval.evaluate` | Completed; one deterministic fixture smoke run |
| Evidence ledger / audit manifest exports | Added; tests included in unit suite |
| Persisted UTC daily run counter | SQLite-backed, atomic increment; cross-session tests pass |
| `python -m compileall -q app.py verilit eval` | Passed |
| `git -c core.whitespace=cr-at-eol diff --check` | Passed |
| Streamlit UI/AppTest module | **Not run** — Streamlit was not installed; external package installation was unavailable |
| Live IBM watsonx.ai / Granite request | Not run |
| Live OpenAlex Bearer request | Not run |
| Human claim review | Not performed |
| Public deployment | Not performed |

## Evaluation truthfulness

`results/evaluation.json` is labelled `OFFLINE_DEMO_FIXTURE_SMOKE`. It contains one fixture replay. The ten-question catalogue is `prepared_not_evaluated`. The file marks baseline, live comparison, human precision, Judge agreement, gold recall, Precision@5, end-to-end injection resistance, latency and actual token usage as unknown or not evaluated. No fixture result is represented as a live model result.

## Remaining external evidence and manual submission items

1. Verify IBM model availability and a minimal live tool-calling chat using an authorized account and sufficient quota.
2. Verify OpenAlex Bearer authentication with an authorized key.
3. Run the live pipeline and a matched Granite baseline; retain actual usage/latency only when the provider reports them.
4. Complete human claim review using `eval/human_review_template.csv`.
5. Run Streamlit AppTest/browser checks in an environment with the project's UI dependencies installed.
6. Deploy to Streamlit Community Cloud after signing in and configuring authorized secrets.
7. Add genuine VeriLit IBM Bob workspace screenshots if required by the programme. The uploaded archive did not include them.
8. Insert the user's actual passport photograph/contact details and genuine Credly / IBM Bob certificate images into the editable presentation placeholders.
9. Verify GitHub public access and upload the final corrected source, problem-statement PDF and editable PPTX.
10. Obtain the programme's separate official rubric/technical rules if they exist; only the provided presentation template was available for this package.

## Release interpretation

This package is a corrected, locally tested source copy with an editable project deck and problem-statement PDF. It is **not** a live-provider-verified, human-reviewed or publicly deployed release. The supplied template's Bob screenshot and certificate sections are preserved with clear editable placeholders rather than filled using unrelated sample evidence.
