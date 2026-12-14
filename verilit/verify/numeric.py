"""Deterministic numeric consistency helpers. No LLM or network calls."""

import re

_NUMBER_RE = re.compile(r"-?\d+(?:\.\d+)?(?:\s*%)?")
_UNIT_RE = re.compile(
    r"-?\d+(?:\.\d+)?\s*(%|mg|kg|g|ml|l|mmol|mol|mM|ms|mm|cm|m|s|hours?|days?|weeks?|months?|years?)"
    r"\b",
    re.IGNORECASE,
)


def extract_numbers(text: str) -> list[str]:
    return [match.group(0).strip() for match in _NUMBER_RE.finditer(text)]


def numbers_match(claim_text: str, evidence_quote: str) -> tuple[bool, str | None]:
    claim_numbers = extract_numbers(claim_text)
    for number in claim_numbers:
        if number not in evidence_quote:
            return False, number

    claim_units = [match.group(0).strip().lower() for match in _UNIT_RE.finditer(claim_text)]
    quote_units = [match.group(0).strip().lower() for match in _UNIT_RE.finditer(evidence_quote)]
    for unit in claim_units:
        if unit not in quote_units:
            return False, unit
    return True, None
