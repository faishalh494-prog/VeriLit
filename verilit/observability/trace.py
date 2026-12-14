"""Safe execution trace."""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field


@dataclass(frozen=True)
class TraceEvent:
    trace_id: str
    stage: str
    outcome: str
    elapsed_ms: int


@dataclass
class ResearchTrace:
    trace_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    started_monotonic: float = field(default_factory=time.monotonic)
    events: list[TraceEvent] = field(default_factory=list)

    def record(self, stage: str, outcome: str) -> TraceEvent:
        elapsed_ms = int((time.monotonic() - self.started_monotonic) * 1000)
        event = TraceEvent(self.trace_id, stage, outcome, elapsed_ms)
        self.events.append(event)
        return event
