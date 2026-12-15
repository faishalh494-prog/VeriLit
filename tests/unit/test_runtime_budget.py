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


def test_runtime_budget_reserves_before_call_and_charges_measured_usage():
    budget = RuntimeBudget(token_budget=1000, model_call_cap=2, clock=lambda: 0.0)
    reservation = budget.reserve_model_call(prompt_chars=400, max_completion_tokens=100)
    assert reservation == 200
    assert budget.calls == 1
    assert budget.reserved_tokens == 200
    budget.finish_model_call(reservation, actual_tokens=150)
    assert budget.reserved_tokens == 0
    assert budget.tokens == 150
    assert budget.measured_tokens == 150


def test_runtime_budget_rejects_before_oversized_provider_call():
    from verilit.observability.usage import RuntimeBudgetExceeded
    budget = RuntimeBudget(token_budget=100, model_call_cap=3, clock=lambda: 0.0)
    try:
        budget.reserve_model_call(prompt_chars=204, max_completion_tokens=50)
    except RuntimeBudgetExceeded as exc:
        assert str(exc) == "RUN_TOKEN_BUDGET_EXHAUSTED"
    else:
        raise AssertionError("budget should reject the request before provider execution")


def test_runtime_budget_reserves_retry_as_separate_model_call():
    budget = RuntimeBudget(token_budget=1000, model_call_cap=2, clock=lambda: 0.0)
    first = budget.reserve_model_call(prompt_chars=100, max_completion_tokens=100)
    budget.finish_model_call(first, actual_tokens=None)
    second = budget.reserve_model_call(prompt_chars=100, max_completion_tokens=100)
    assert budget.calls == 2
    assert budget.tokens >= first
    budget.finish_model_call(second, actual_tokens=120)
    assert budget.measured_tokens == 120


def test_runtime_budget_enforces_external_tool_call_cap():
    from verilit.observability.usage import RuntimeBudgetExceeded
    budget = RuntimeBudget(token_budget=1000, tool_call_cap=1, clock=lambda: 0.0)
    budget.reserve_tool_call()
    assert budget.tool_calls == 1
    try:
        budget.reserve_tool_call()
    except RuntimeBudgetExceeded as exc:
        assert str(exc) == "TOOL_CALL_BUDGET_EXHAUSTED"
    else:
        raise AssertionError("tool budget should reject the second call")


def test_persisted_daily_run_cap_is_shared_across_tracker_instances(tmp_path):
    from verilit.observability.usage import RuntimeBudgetExceeded

    database = tmp_path / "limits.sqlite3"
    first_session = RunLimitTracker(3, 1, db_path=database)
    assert first_session.can_start()
    first_session.record_run()

    second_session = RunLimitTracker(3, 1, db_path=database)
    assert not second_session.can_start()
    try:
        second_session.record_run()
    except RuntimeBudgetExceeded as exc:
        assert str(exc) == "DAILY_RUN_CAP_EXHAUSTED"
    else:
        raise AssertionError("daily cap must be shared across app sessions")


def test_persisted_run_tracker_keeps_per_session_limit_separate(tmp_path):
    from verilit.observability.usage import RuntimeBudgetExceeded

    database = tmp_path / "limits.sqlite3"
    tracker = RunLimitTracker(1, 5, db_path=database)
    tracker.record_run()
    assert not tracker.can_start()
    try:
        tracker.record_run()
    except RuntimeBudgetExceeded as exc:
        assert str(exc) == "SESSION_RUN_CAP_EXHAUSTED"
    else:
        raise AssertionError("per-session cap must be enforced")
