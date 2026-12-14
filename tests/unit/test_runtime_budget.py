from verilit.observability.usage import RunLimitTracker, RuntimeBudget, UsageTracker


def test_runtime_budget_respects_model_call_boundary():
    clock = iter([0.0, 1.0, 1.0])
    budget = RuntimeBudget(
        token_budget=100,
        model_call_cap=1,
        stage_step_cap=10,
        elapsed_seconds=300,
        clock=lambda: next(clock),
    )
    assert budget.can_start_live_run()
    budget.record(calls=1)
    assert not budget.can_start_live_run()


def test_runtime_budget_respects_token_boundary():
    budget = RuntimeBudget(token_budget=100, clock=lambda: 0.0)
    budget.record(tokens=100)
    assert not budget.can_start_live_run()


def test_runtime_budget_respects_elapsed_boundary():
    now = [0.0]
    budget = RuntimeBudget(token_budget=100, elapsed_seconds=10, clock=lambda: now[0])
    now[0] = 11.0
    assert not budget.can_start_live_run()


def test_usage_tracker_unknown_totals_are_unknown():
    tracker = UsageTracker()
    tracker.record("planner", prompt_tokens=None, completion_tokens=None, total_tokens=None)
    aggregate = tracker.aggregate()
    assert aggregate.prompt_tokens is None
    assert aggregate.completion_tokens is None
    assert aggregate.total_tokens is None


def test_session_and_daily_run_limits_cannot_be_bypassed():
    tracker = RunLimitTracker(max_runs_per_session=1, daily_run_cap=1)
    assert tracker.can_start()
    tracker.record_run()
    assert not tracker.can_start()
