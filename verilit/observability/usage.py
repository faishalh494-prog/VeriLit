"""Measured and estimated model usage."""

import time

from dataclasses import dataclass


@dataclass(frozen=True)
class RoleUsage:
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None


@dataclass
class UsageTracker:
    by_role: dict[str, RoleUsage]

    def __init__(self) -> None:
        self.by_role = {}
        self.model_call_count = 0

    def record(
        self,
        role: str,
        *,
        prompt_tokens: int | None,
        completion_tokens: int | None,
        total_tokens: int | None,
    ) -> None:
        self.model_call_count += 1
        self.by_role[role] = RoleUsage(prompt_tokens, completion_tokens, total_tokens)

    def aggregate(self) -> RoleUsage:
        prompt = sum(v.prompt_tokens or 0 for v in self.by_role.values())
        completion = sum(v.completion_tokens or 0 for v in self.by_role.values())
        known = all(v.total_tokens is not None for v in self.by_role.values())
        total = prompt + completion if known else None
        return RoleUsage(prompt or None, completion or None, total)


class RuntimeBudget:
    def __init__(self, token_budget: int, model_call_cap: int = 12,
                 stage_step_cap: int = 20, elapsed_seconds: float = 300.0,
                 clock=time.monotonic):
        import time
        self.token_budget = token_budget
        self.model_call_cap = model_call_cap
        self.stage_step_cap = stage_step_cap
        self.elapsed_seconds = elapsed_seconds
        self._clock = clock
        self.started = self._clock()
        self.calls = 0
        self.steps = 0
        self.tokens = 0

    def can_start_live_run(self) -> bool:
        import time
        elapsed = self._clock() - self.started
        return (
            elapsed < self.elapsed_seconds
            and self.calls < self.model_call_cap
            and self.steps < self.stage_step_cap
            and self.tokens < self.token_budget
        )

    def record(self, *, calls: int = 1, steps: int = 1, tokens: int = 0) -> None:
        self.calls += calls
        self.steps += steps
        self.tokens += tokens


class RunLimitTracker:
    def __init__(self, max_runs_per_session: int, daily_run_cap: int) -> None:
        self.max_runs_per_session = max_runs_per_session
        self.daily_run_cap = daily_run_cap
        self.session_runs = 0
        self.daily_runs = 0

    def can_start(self) -> bool:
        return (
            self.session_runs < self.max_runs_per_session
            and self.daily_runs < self.daily_run_cap
        )

    def record_run(self) -> None:
        self.session_runs += 1
        self.daily_runs += 1
