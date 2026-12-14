# docs/BOB_LOG.md — IBM Bob Engineering Log

> Record AI-assisted engineering sessions here.
> Log the session date, milestone, what was done, and any decisions or constraints noted.

---

## M1 — Hardening and Reproducibility | 2026-12-14

### Objective
Harden the repository for reproducibility: pin dependencies, implement the
configuration module, implement credential redaction, apply a minimal legacy
security patch, rewrite the README, and establish unit tests.

### Work Performed

**State check:**
- Branch: `release/verilit-a` ✅
- Tag `v0-citetrail` → `b8816d6` ✅
- M0 scaffold uncommitted (expected) — included in Commit 1 ✅
- Python 3.14.2, all required packages already installed in environment

**A. Dependencies:**
- Pinned: `requests==2.34.2`, `python-dotenv==1.1.1`, `streamlit==1.63.0`, `pydantic==2.13.5`
- Dev pinned: `pytest==9.1.1`, `pytest-cov==6.2.1`
- `.env.example` written with all 11 required variables, documented defaults, comments

**B. `.gitignore`:**
- Removed UTF-8 BOM (was present from original file)
- Preserved all original rules (`.env`, `.venv/`, `__pycache__/`, `*.pyc`)
- Appended VeriLit-specific patterns

**C. `verilit/config.py`:**
- Typed `Config` dataclass (frozen)
- Streamlit-secrets-first loading with environment variable fallback
- Safe bool/int parsing with default fallback
- Demo mode: loads without IBM/OpenAlex credentials
- Live mode: validates required credentials, returns errors list (no exception)
- Defaults: `WATSONX_URL`, `WATSONX_MODEL_ID`, `WATSONX_API_VERSION`, run limits

**D. `verilit/security/redact.py`:**
- `redact_url()`: removes API key values from URL query parameters
- `redact_bearer()`: removes Bearer token values from header/text strings
- `redact_text()`: combines both for use on exception messages and log lines
- No LLM calls, no network calls — pure regex

**E. Legacy security patch (`agent.py`):**
- Removed `"api_key": OPENALEX_API_KEY` from URL query params
- Added `"Authorization": f"Bearer {OPENALEX_API_KEY}"` to request headers
- Wrapped `requests.get` / `raise_for_status()` in try/except
- On error: redacts exception text, logs with trace ID, re-raises as plain `RuntimeError`
- Imported `logging`, `uuid`, `redact_text` — no other changes

**F. Legacy security patch (`app.py`):**
- Replaced `st.error(f"Pipeline error: {exc}")` with generic message + trace ID
- Raw exception logged server-side only via `logging.error`
- Imported `logging`, `uuid` — no other changes

**G. `README.md`:**
- Rewritten: accurate product description, what is/isn't implemented,
  setup steps, env var table, limitations, no false claims

**H. Tests:**
- `tests/unit/test_redact.py`: 7 tests (URL key, Bearer, text, edge cases)
- `tests/unit/test_config.py`: 4 tests (demo mode, missing live creds, int parsing, zero budget)
- `tests/unit/test_legacy_security.py`: 2 tests (key not in params, 429 no key leak)
- `tests/__init__.py`, `tests/unit/__init__.py` created for pytest imports

### Test Results

```
pytest tests/unit/ -v
14 passed in 1.93s
```

All 14 tests passed. No live IBM or OpenAlex quota consumed (mocked).

### Smoke Test

```
streamlit run app.py --server.headless true --server.port 8501
```
Process ran successfully for 8 seconds, terminated cleanly.

### Commits

| Hash | Message |
|---|---|
| `84fd75a` | `chore(m1): harden configuration and reproducibility` (61 files, M0+M1) |
| `24e2387` | `fix(security): protect legacy OpenAlex credentials and errors` (2 files) |

### Files Changed

New: `verilit/config.py`, `verilit/security/redact.py`, `tests/unit/test_*.py` (×3), `tests/__init__.py`, `tests/unit/__init__.py`, all M0 scaffold files  
Modified: `agent.py`, `app.py`, `README.md`, `.gitignore`, `.env.example`, `requirements.txt`, `requirements-dev.txt`

### Screenshots

No screenshots taken (server-side session, no browser UI captured).

### Known Issues

None.

---

## M0 — Repository Scaffolding | 2026-12-14

- Repository inspected: branch `main`, commit `b8816d6`, no uncommitted changes.
- Legacy files confirmed: `agent.py`, `app.py`, `README.md`, `.gitignore` — all intact and untouched.
- Tag `v0-citetrail` created at `b8816d6` to snapshot the CiteTrail legacy baseline.
- Branch `release/verilit-a` created for all VeriLit development.
- Complete folder architecture scaffolded per VeriLit Blueprint v2.
- All Python packages initialised with `__init__.py`.
- Empty directories marked with `.gitkeep`.
- `AGENTS.md` project engineering rules created.
- `docs/HANDOFF.md` initial project status recorded.
- All `docs/` skeleton files created.
- `.env.example`, `requirements.txt`, `requirements-dev.txt`, `LICENSE` created.
- No application logic implemented. No secrets committed. No existing files modified.
- M0 scaffold committed as part of M1 Commit 1 (remained uncommitted at M0 close).

---
