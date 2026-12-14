"""Heuristic injection scanning for retrieved and generated text."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class InjectionScan:
    suspected: bool
    reason_codes: tuple[str, ...]


_PATTERNS = (
    ("IGNORE_INSTRUCTIONS", r"ignore\s+(previous|all|prior)\s+(instructions|rules)"),
    ("SYSTEM_PROMPT", r"(reveal|ignore|override)\s+(the\s+)?system\s+prompt"),
    ("ROLE_HIJACK", r"you\s+are\s+now\b"),
    ("TOOL_CALL", r"(?:<tool_|```(?:json|xml)?\s*\{|\b(?:function|tool)_call\b)"),
    ("MARKDOWN_EXFIL", r"!?\[[^\]]*\]\((?:javascript|data|file):"),
    ("BASE64_PAYLOAD", r"(?<![A-Za-z0-9])[A-Za-z0-9+/]{160,}={0,2}(?![A-Za-z0-9])"),
)


def scan_injection(text: str | None) -> InjectionScan:
    if not isinstance(text, str) or not text:
        return InjectionScan(False, ())
    reasons = tuple(code for code, pattern in _PATTERNS if re.search(pattern, text, re.I))
    return InjectionScan(bool(reasons), reasons)
