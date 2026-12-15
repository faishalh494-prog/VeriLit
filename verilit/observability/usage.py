"""Measured usage and conservative per-run resource budgets."""

from __future__ import annotations

import math
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from dataclasses import dataclass


class RuntimeBudgetExceeded(RuntimeError):
    """Raised before a provider request would exceed an enforced run budget."""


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
        previous = self.by_role.get(role)
        if previous is not None:
            prompt_tokens = (previous.prompt_tokens or 0) + (prompt_tokens or 0)
            completion_tokens = (previous.completion_tokens or 0) + (completion_tokens or 0)
            if previous.total_tokens is None or total_tokens is None:
                total_tokens = None
            else:
                total_tokens = previous.total_tokens + total_tokens
        self.model_call_count += 1
        self.by_role[role] = RoleUsage(prompt_tokens, completion_tokens, total_tokens)

    def aggregate(self) -> RoleUsage:
        if not self.by_role:
            return RoleUsage()
        prompt_known = all(v.prompt_tokens is not None for v in self.by_role.values())
        completion_known = all(v.completion_tokens is not None for v in self.by_role.values())
        total_known = all(v.total_tokens is not None for v in self.by_role.values())
        prompt = sum(v.prompt_tokens or 0 for v in self.by_role.values()) if prompt_known else None
        completion = sum(v.completion_tokens or 0 for v in self.by_role.values()) if completion_known else None
        total = sum(v.total_tokens or 0 for v in self.by_role.values()) if total_known else None
        return RoleUsage(prompt, completion, total)


class RuntimeBudget:
    """Enforce model-call, step, token-estimate, and elapsed-time limits.

    The preflight token reservation estimates prompt tokens at four characters
    per token plus the requested completion cap. If the provider reports actual
    usage, the reservation is replaced by that measured total; otherwise the
    conservative reservation remains charged. The reservation is a guard, not
    a fabricated usage metric.
    """

    def __init__(
        self,
        token_budget: int,
        model_call_cap: int = 12,
        stage_step_cap: int = 20,
        elapsed_seconds: float = 300.0,
        tool_call_cap: int = 6,
        clock=time.monotonic,
    ) -> None:
        if (token_budget < 1 or model_call_cap < 1 or stage_step_cap < 1
                or tool_call_cap < 1 or elapsed_seconds <= 0):
            raise ValueError("Runtime budget limits must all be positive.")
        self.token_budget = int(token_budget)
        self.model_call_cap = int(model_call_cap)
        self.stage_step_cap = int(stage_step_cap)
        self.elapsed_seconds = float(elapsed_seconds)
        self.tool_call_cap = int(tool_call_cap)
        self._clock = clock
        self.started = self._clock()
        self.calls = 0
        self.tool_calls = 0
        self.steps = 0
        self.tokens = 0
        self.measured_tokens = 0
        self.reserved_tokens = 0

    def _check_time(self) -> None:
        if self._clock() - self.started >= self.elapsed_seconds:
            raise RuntimeBudgetExceeded("RUN_TIME_BUDGET_EXHAUSTED")

    def can_start_live_run(self) -> bool:
        try:
            self._check_time()
        except RuntimeBudgetExceeded:
            return False
        return (
            self.calls < self.model_call_cap
            and self.tool_calls < self.tool_call_cap
            and self.steps < self.stage_step_cap
            and self.tokens + self.reserved_tokens < self.token_budget
        )

    def reserve_model_call(self, *, prompt_chars: int, max_completion_tokens: int) -> int:
        self._check_time()
        if self.calls >= self.model_call_cap:
            raise RuntimeBudgetExceeded("MODEL_CALL_BUDGET_EXHAUSTED")
        if self.steps >= self.stage_step_cap:
            raise RuntimeBudgetExceeded("RUN_STEP_BUDGET_EXHAUSTED")
        estimate = max(1, math.ceil(max(0, prompt_chars) / 4)) + max(1, max_completion_tokens)
        if self.tokens + self.reserved_tokens + estimate > self.token_budget:
            raise RuntimeBudgetExceeded("RUN_TOKEN_BUDGET_EXHAUSTED")
        self.calls += 1
        self.steps += 1
        self.reserved_tokens += estimate
        return estimate

    def reserve_tool_call(self) -> None:
        """Reserve one external tool/network action before it is attempted."""
        self._check_time()
        if self.tool_calls >= self.tool_call_cap:
            raise RuntimeBudgetExceeded("TOOL_CALL_BUDGET_EXHAUSTED")
        if self.steps >= self.stage_step_cap:
            raise RuntimeBudgetExceeded("RUN_STEP_BUDGET_EXHAUSTED")
        self.tool_calls += 1
        self.steps += 1

    def finish_model_call(self, reservation: int, actual_tokens: int | None) -> None:
        self.reserved_tokens = max(0, self.reserved_tokens - reservation)
        charged = reservation if actual_tokens is None else max(0, int(actual_tokens))
        self.tokens += charged
        if actual_tokens is not None:
            self.measured_tokens += max(0, int(actual_tokens))

    def record(self, *, calls: int = 1, steps: int = 1, tokens: int = 0) -> None:
        """Compatibility method for explicit accounting in tests/callers."""
        self.calls += calls
        self.steps += steps
        self.tokens += tokens
        self.measured_tokens += tokens


class RunLimitTracker:
    """Enforce per-session and persisted UTC-day run limits.

    The SQLite counter is shared by app sessions on the same filesystem and
    uses an immediate transaction to make the daily-cap check atomic. It is
    not a distributed quota service; multi-instance deployments need a shared
    database or external rate limiter.
    """

    def __init__(
        self,
        max_runs_per_session: int,
        daily_run_cap: int,
        db_path: str | Path | None = None,
    ) -> None:
        if max_runs_per_session < 1 or daily_run_cap < 1:
            raise ValueError("Run limits must be positive.")
        self.max_runs_per_session = int(max_runs_per_session)
        self.daily_run_cap = int(daily_run_cap)
        self.session_runs = 0
        self.db_path = Path(db_path) if db_path is not None else None
        self.daily_runs = 0
        if self.db_path is not None:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            with self._connect() as connection:
                connection.execute(
                    "CREATE TABLE IF NOT EXISTS daily_run_counts ("
                    "utc_date TEXT PRIMARY KEY, run_count INTEGER NOT NULL CHECK(run_count >= 0))"
                )
                connection.commit()

    @staticmethod
    def _today_utc() -> str:
        return datetime.now(timezone.utc).date().isoformat()

    def _connect(self):
        assert self.db_path is not None
        return sqlite3.connect(self.db_path, timeout=5.0)

    def _daily_count(self) -> int:
        if self.db_path is None:
            return self.daily_runs
        with self._connect() as connection:
            row = connection.execute(
                "SELECT run_count FROM daily_run_counts WHERE utc_date = ?",
                (self._today_utc(),),
            ).fetchone()
        return int(row[0]) if row else 0

    def can_start(self) -> bool:
        return (
            self.session_runs < self.max_runs_per_session
            and self._daily_count() < self.daily_run_cap
        )

    def record_run(self) -> None:
        if self.session_runs >= self.max_runs_per_session:
            raise RuntimeBudgetExceeded("SESSION_RUN_CAP_EXHAUSTED")
        if self.db_path is None:
            if self.daily_runs >= self.daily_run_cap:
                raise RuntimeBudgetExceeded("DAILY_RUN_CAP_EXHAUSTED")
            self.daily_runs += 1
        else:
            day = self._today_utc()
            with self._connect() as connection:
                connection.execute("BEGIN IMMEDIATE")
                row = connection.execute(
                    "SELECT run_count FROM daily_run_counts WHERE utc_date = ?",
                    (day,),
                ).fetchone()
                count = int(row[0]) if row else 0
                if count >= self.daily_run_cap:
                    connection.rollback()
                    raise RuntimeBudgetExceeded("DAILY_RUN_CAP_EXHAUSTED")
                connection.execute(
                    "INSERT INTO daily_run_counts(utc_date, run_count) VALUES(?, 1) "
                    "ON CONFLICT(utc_date) DO UPDATE SET run_count = run_count + 1",
                    (day,),
                )
                connection.commit()
        self.session_runs += 1
