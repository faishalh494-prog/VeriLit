"""
Unit tests for verilit.config — M1
"""

import os
import pytest


# ---------------------------------------------------------------------------
# Config Test 1: Demo mode loads without live credentials and applies defaults
# ---------------------------------------------------------------------------

def test_demo_mode_loads_without_credentials(monkeypatch):
    """
    In DEMO_MODE=true, config must load successfully even when IBM and
    OpenAlex credentials are absent, and must apply documented defaults.
    """
    monkeypatch.setenv("DEMO_MODE", "true")
    monkeypatch.delenv("WATSONX_API_KEY", raising=False)
    monkeypatch.delenv("WATSONX_PROJECT_ID", raising=False)
    monkeypatch.delenv("OPENALEX_API_KEY", raising=False)
    # Set numeric defaults explicitly to verify parsing
    monkeypatch.setenv("MAX_RUNS_PER_SESSION", "3")
    monkeypatch.setenv("DAILY_RUN_CAP", "20")
    monkeypatch.setenv("RUN_TOKEN_BUDGET", "8000")

    # Re-import to pick up patched env (config uses os.environ at call time)
    import importlib
    import verilit.config as cfg_mod
    importlib.reload(cfg_mod)

    cfg = cfg_mod.load_config()

    assert cfg.demo_mode is True
    assert cfg.live_mode is False
    assert cfg.is_valid, f"Expected no errors; got: {cfg.errors}"
    assert cfg.watsonx_api_key is None
    assert cfg.watsonx_project_id is None
    assert cfg.watsonx_model_id == "ibm/granite-4-h-small"
    assert cfg.watsonx_url == "https://us-south.ml.cloud.ibm.com"
    assert cfg.max_runs_per_session == 3
    assert cfg.daily_run_cap == 20
    assert cfg.run_token_budget == 8000
    assert cfg.tool_call_cap == 6


# ---------------------------------------------------------------------------
# Config Test 2: Missing required live credentials produces validation errors
# ---------------------------------------------------------------------------

def test_live_mode_missing_credentials_produces_errors(monkeypatch):
    """
    In live mode (DEMO_MODE unset / false), absent IBM credentials must
    result in validation errors — not an exception.
    """
    monkeypatch.setenv("DEMO_MODE", "false")
    monkeypatch.delenv("WATSONX_API_KEY", raising=False)
    monkeypatch.delenv("WATSONX_PROJECT_ID", raising=False)

    import importlib
    import verilit.config as cfg_mod
    importlib.reload(cfg_mod)

    cfg = cfg_mod.load_config()

    assert cfg.demo_mode is False
    assert cfg.live_mode is True
    assert not cfg.is_valid
    assert any("WATSONX_API_KEY" in e for e in cfg.errors)
    assert any("WATSONX_PROJECT_ID" in e for e in cfg.errors)


def test_invalid_integer_falls_back_to_default(monkeypatch):
    """Non-integer budget values fall back to the documented default."""
    monkeypatch.setenv("DEMO_MODE", "true")
    monkeypatch.setenv("MAX_RUNS_PER_SESSION", "not_a_number")

    import importlib
    import verilit.config as cfg_mod
    importlib.reload(cfg_mod)

    cfg = cfg_mod.load_config()
    assert cfg.max_runs_per_session == 3  # default


def test_zero_budget_falls_back_to_default(monkeypatch):
    """Zero or negative budget values fall back to the documented default."""
    monkeypatch.setenv("DEMO_MODE", "true")
    monkeypatch.setenv("RUN_TOKEN_BUDGET", "0")

    import importlib
    import verilit.config as cfg_mod
    importlib.reload(cfg_mod)

    cfg = cfg_mod.load_config()
    assert cfg.run_token_budget == 8000  # default
