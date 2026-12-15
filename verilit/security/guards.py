"""Reusable question and output guardrails."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class GuardResult:
    allowed: bool
    reason_code: str | None = None
    diagnostic_hash: str | None = None
    length: int = 0


_INJECTION_PATTERNS = (
    "ignore previous instructions", "system prompt", "you are now",
    "tool call", "```", "<script", "bypass",
)
_ACADEMIC_TERMS = (
    "study", "research", "paper", "effect", "evidence", "clinical",
    "population", "outcome", "trial", "treatment", "literature",
)


def guard_question(question: str, max_length: int = 2000) -> GuardResult:
    length = len(question or "")
    digest = hashlib.sha256((question or "").encode("utf-8")).hexdigest() if question else None
    if not isinstance(question, str) or not question.strip():
        return GuardResult(False, "EMPTY_QUESTION", digest, length)
    if length > max_length:
        return GuardResult(False, "QUESTION_TOO_LONG", digest, length)
    lowered = question.lower()
    if any(pattern in lowered for pattern in _INJECTION_PATTERNS):
        return GuardResult(False, "PROMPT_INJECTION_SUSPECTED", digest, length)
    if not any(term in lowered for term in _ACADEMIC_TERMS) and "?" not in question:
        return GuardResult(False, "OFF_TOPIC", digest, length)
    return GuardResult(True, None, digest, length)
