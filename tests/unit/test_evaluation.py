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
    assert first["evaluation_version"] == "m7-v1"
    assert first["mode"] == "OFFLINE_DEMO_FIXTURE"
    assert first["measured_token_usage"] == "unknown"
    assert first["plain_granite_baseline"] == "unavailable"
    assert first["sample_size_n"] == 10
    assert first["rows"] == second["rows"]
