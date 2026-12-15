import json

from eval.evaluate import run
from eval.metrics import wilson_interval


def test_wilson_interval_unknown_for_empty_sample():
    assert wilson_interval(0, 0) is None


def test_wilson_interval_bounds():
    low, high = wilson_interval(1, 10)
    assert 0 <= low <= high <= 1


def test_offline_evaluation_runner_is_reproducible():
    first = run()
    second = run()
    assert first["evaluation_version"] == "m7-v2"
    assert first["mode"] == "OFFLINE_DEMO_FIXTURE_SMOKE"
    assert first["measured_token_usage"] == "unknown_no_live_calls"
    assert first["plain_granite_baseline"].startswith("not_run")
    assert first["question_catalogue_count"] == 10
    assert first["question_catalogue_status"] == "prepared_not_evaluated"
    assert first["fixture_replays"] == 1
    assert first["unique_fixture_cases"] == 1
    assert first["rows"] == second["rows"]
