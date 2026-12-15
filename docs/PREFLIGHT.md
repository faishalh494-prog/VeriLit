# VeriLit M0 Preflight Evidence

**Blueprint reference:** VeriLit — Final Engineering Blueprint v2, 14 December 2026

**Record timestamp:** 2026-12-15

## Baseline and repository evidence

| Item | Observed value |
|---|---|
| Working branch | `release/verilit-a` |
| HEAD before release commits | `552d308e4c597c686fd1c9046218bb58c3ed89ed` |
| HEAD after acceptance commits | `1e462f3433c409ab2821d42b64337143b5df6870` (before this M0 documentation commit) |
| Baseline tag | `v0-citetrail` |
| Baseline tag commit | `b8816d636a4a2629cf90ad5fe8861a2d244b3dbb` |
| Region | `us-south` |
| IBM API version in `.env.example` | `2025-10-25` |
| Working configuration file | `.env` is absent |
| Configured credential variables observed | None |

The tag is unchanged and points to the historical CiteTrail baseline. No tag or branch was created or moved during this close-out.

## M0 smoke checks

| Original check | Locally verifiable evidence | External evidence required | Status | Required procedure/action |
|---|---|---|---|---|
| 1. Function-calling model discovery | [watsonx.py](/d:/proj/VeriLit/verilit/llm/watsonx.py) contains the configured `us-south` chat client and model ID `ibm/granite-4-h-small`; no live model-specs result is recorded. | Authorized IBM model-specs request in `us-south` | BLOCKED | Query the documented IBM model-specs endpoint using the verified model-specs filter. Record exact filter, timestamp, returned identifiers and whether Granite is available. Live request is not authorized. |
| 2. Actual tool-schema chat call | Mocked Watsonx chat tests exist and pass; the repository payload includes `messages`, `model_id`, `project_id`, `max_completion_tokens` and `temperature`. Native live tool calling is not proven. | Authorized live chat request carrying a tool schema | BLOCKED | Issue one chat call with a minimal tool schema. Record accepted tool-choice format, valid tool-call result or exact provider fallback/error. No live request is authorized. |
| 3. OpenAlex Bearer authentication | [openalex.py](/d:/proj/VeriLit/verilit/tools/openalex.py) sends optional credentials in `Authorization: Bearer <key>` and explicitly excludes them from URLs/params. Offline header tests pass. | Authorized one-result OpenAlex search | NOT RUN | Send one OpenAlex works request with the configured key in the Bearer header. Record HTTP status, response shape and redaction evidence. Live request is not authorized. |
| 4. Remaining IBM Lite quota | No quota screenshot or programmatic quota observation exists in the repository. | Authorized IBM quota source, without additional inference calls | BLOCKED | Read the existing authorized quota source. Record available quota, timestamp and source. Do not estimate or consume quota. |
| 5. Bob sign-in | Repository history records historical Bob trial sign-in as unavailable; no current sign-in session was provided. | Current Bob sign-in access check | BLOCKED | Check the signed-in state only if authorized; record result and timestamp. Never infer current access from prior history. |

## Status definitions

- `PASS`: Directly verified with sufficient local or live evidence.
- `FAIL`: Attempted and objectively failed.
- `BLOCKED`: Current authorization or access prevents the check.
- `NOT RUN`: Not attempted because live execution is outside authorization.
- `STALE`: Supporting evidence exists but is too old to establish current status.

No live IBM, IAM, watsonx, or OpenAlex request was made for this close-out. No API key, bearer token or quota was consumed.

## Locally executed verification

```text
git status --short --branch
git rev-parse HEAD
git tag --list v0-citetrail --format='%(refname:short) %(objectname)'
python -m pytest tests/unit/ -q
python -m pytest tests/integration/ -q
git diff --check
```

Local configuration evidence:

- `.env` does not exist.
- No VeriLit credential variables were present in the process environment.
- Values were not read, printed or recorded.
- `DEMO_MODE=false` is absent; demo execution must be explicitly selected or fixture-backed UI code must force demo behavior without provider startup calls.

## Outstanding blockers

1. Authorized IBM model-specs discovery is unavailable.
2. Authorized live IBM chat/tool-schema compatibility is unavailable.
3. Authorized OpenAlex bearer-header smoke test is unavailable.
4. Authorized current IBM Lite quota observation is unavailable.
5. Current Bob sign-in cannot be established.

## M0 acceptance

**PARTIAL — external preflight evidence pending.**

M0 must not be marked fully complete while mandatory live evidence for model discovery, tool-schema chat calling, OpenAlex Bearer authentication, Lite quota and Bob sign-in remains blocked or unavailable.


## Attachment packaging audit — 2026-12-15

The uploaded source archive was independently inspected in an isolated working copy. No `.env` file or provider credential was supplied in the archive. No live IBM, IAM or OpenAlex requests were made. The configured model ID and API schema were not live-verified.

Local source verification after the packaging fixes: 300 non-UI unit tests passed; 11 integration tests passed; Python compileall passed; the single-fixture M7 smoke runner completed. Streamlit UI runtime tests were not executed because Streamlit was unavailable in the packaging environment and package installation could not reach the package index.

The native Granite `openalex_search` tool-call path is now used by the production orchestrator, with a deterministic original-question fallback after the Planner's bounded retry. The provider/tool behavior remains mocked/offline verified only.


Final packaging regression run on 2026-12-15: 300 non-UI unit tests and 11 integration tests passed after the evidence-ledger/audit-manifest export was added. The fixture smoke run completed; no live provider requests were made.
