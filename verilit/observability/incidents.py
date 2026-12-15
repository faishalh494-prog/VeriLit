"""Structured safe incident records."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

ALLOWED_CODES = {
    "INJECTION_SUSPECTED","SPAN_REJECTED","NUMBER_MISMATCH","LLM_INVALID_JSON",
    "API_RATE_LIMITED","API_ERROR","QUOTA_LOW","OFF_TOPIC_BLOCKED",
    "METADATA_MISMATCH","RETRACTED_SOURCE",
}

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Incident:
    code: str
    severity: str
    trace_id: str
    timestamp: str
    metadata: dict[str, str] = field(default_factory=dict)


def incident(code: str, trace_id: str, *, severity: str = "warning",
             **metadata: object) -> Incident:
    if code not in ALLOWED_CODES:
        raise ValueError("Unknown incident code.")
    safe_metadata = {str(k): str(v)[:200] for k, v in metadata.items()}
    event = Incident(
        code=code,
        severity=severity,
        trace_id=trace_id,
        timestamp=datetime.now(timezone.utc).isoformat(),
        metadata=safe_metadata,
    )
    logger.warning("VeriLit incident code=%s trace=%s severity=%s", code, trace_id, severity)
    return event
