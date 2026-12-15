"""
VeriLit — verilit/config.py

Centralised, typed application configuration.

Loading order:
  1. Streamlit secrets (st.secrets), if available.
  2. Environment variables / .env file (via python-dotenv).
  3. Hard-coded defaults.

Safe to import in unit tests where Streamlit is not running.
Never prints or logs secret values.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

# Load .env into the environment (no-op if .env is absent or already loaded).
load_dotenv()


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _st_secret(key: str) -> str | None:
    """Return a value from Streamlit secrets without crashing outside Streamlit."""
    try:
        import streamlit as st  # noqa: PLC0415
        val = st.secrets.get(key)
        return str(val) if val is not None else None
    except Exception:  # noqa: BLE001
        return None


def _get(key: str, default: str | None = None) -> str | None:
    """Read from Streamlit secrets first, then environment."""
    val = _st_secret(key)
    if val is not None:
        return val
    return os.environ.get(key, default)


def _get_int(key: str, default: int) -> int:
    """Read an integer setting with a safe fallback."""
    raw = _get(key)
    if raw is None:
        return default
    try:
        value = int(raw)
    except (ValueError, TypeError):
        return default
    return value if value > 0 else default


def _get_bool(key: str, default: bool = False) -> bool:
    """Parse a boolean environment variable (true/1/yes → True)."""
    raw = _get(key)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes"}


# ---------------------------------------------------------------------------
# Configuration dataclass
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Config:
    """Immutable application configuration for one process lifetime."""

    # IBM watsonx.ai
    watsonx_api_key: str | None
    watsonx_project_id: str | None
    watsonx_url: str
    watsonx_model_id: str
    watsonx_api_version: str

    # OpenAlex
    openalex_api_key: str | None
    crossref_mailto: str | None

    # Runtime mode
    demo_mode: bool

    # Bounded execution limits
    max_runs_per_session: int
    daily_run_cap: int
    run_token_budget: int
    model_call_cap: int = 12
    stage_step_cap: int = 20
    elapsed_seconds: float = 300.0
    tool_call_cap: int = 6
    run_limit_db_path: str = ".verilit/run_limits.sqlite3"

    # Derived
    errors: list[str] = field(default_factory=list)

    @property
    def live_mode(self) -> bool:
        return not self.demo_mode

    @property
    def is_valid(self) -> bool:
        return len(self.errors) == 0


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------

def load_config() -> Config:
    """
    Build and validate the application configuration.

    In demo mode, IBM and OpenAlex credentials are not required.
    In live mode, WATSONX_API_KEY and WATSONX_PROJECT_ID are required.
    Returns a Config with an `errors` list; callers decide how to surface errors.
    """
    demo_mode = _get_bool("DEMO_MODE", default=False)

    cfg = Config(
        watsonx_api_key=_get("WATSONX_API_KEY") or None,
        watsonx_project_id=_get("WATSONX_PROJECT_ID") or None,
        watsonx_url=_get("WATSONX_URL", "https://us-south.ml.cloud.ibm.com"),
        watsonx_model_id=_get("WATSONX_MODEL_ID", "ibm/granite-4-h-small"),
        watsonx_api_version=_get("WATSONX_API_VERSION", "2025-10-25"),
        openalex_api_key=_get("OPENALEX_API_KEY") or None,
        crossref_mailto=_get("CROSSREF_MAILTO") or None,
        demo_mode=demo_mode,
        max_runs_per_session=_get_int("MAX_RUNS_PER_SESSION", 3),
        daily_run_cap=_get_int("DAILY_RUN_CAP", 20),
        run_token_budget=_get_int("RUN_TOKEN_BUDGET", 8000),
        tool_call_cap=_get_int("TOOL_CALL_CAP", 6),
        run_limit_db_path=_get("RUN_LIMIT_DB_PATH", ".verilit/run_limits.sqlite3"),
        errors=_validate(demo_mode),
    )
    return cfg


def _validate(demo_mode: bool) -> list[str]:
    """Return a list of validation error messages (empty = valid)."""
    errors: list[str] = []

    if not demo_mode:
        if not (_get("WATSONX_API_KEY") or "").strip():
            errors.append("WATSONX_API_KEY is required in live mode.")
        if not (_get("WATSONX_PROJECT_ID") or "").strip():
            errors.append("WATSONX_PROJECT_ID is required in live mode.")

    max_runs = _get_int("MAX_RUNS_PER_SESSION", 3)
    daily_cap = _get_int("DAILY_RUN_CAP", 20)
    token_budget = _get_int("RUN_TOKEN_BUDGET", 8000)

    if max_runs < 1:
        errors.append("MAX_RUNS_PER_SESSION must be at least 1.")
    if daily_cap < 1:
        errors.append("DAILY_RUN_CAP must be at least 1.")
    if token_budget < 100:
        errors.append("RUN_TOKEN_BUDGET must be at least 100.")

    return errors
