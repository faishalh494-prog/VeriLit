"""Deterministic numeric consistency helpers. No LLM or network calls."""

import re
import unicodedata
from dataclasses import dataclass
from verilit.verify.evidence import normalize_text

_NUMBER_RE = re.compile(r"-?\d+(?:\.\d+)?(?:\s*%)?")
_UNIT_RE = re.compile(
    r"-?\d+(?:\.\d+)?\s*(%|mg|kg|g|ml|l|mmol|mol|mM|ms|mm|cm|m|s|hours?|days?|weeks?|months?|years?)"
    r"\b",
    re.IGNORECASE,
)

_CONTENT_STOP = {
    "a","an","the","and","or","of","to","in","for","with","from","by","on",
    "at","as","is","was","were","been","be","that","this","these","those",
}


@dataclass(frozen=True)
class NumericEntityResult:
    accepted: bool
    reason: str | None = None
    entity_missing: str | None = None
    overlap: float = 1.0


def extract_numbers(text: str) -> list[str]:
    normalized = normalize_text(text)
    return [match.group(0).strip() for match in _NUMBER_RE.finditer(normalized)]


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


def content_words(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9][a-z0-9'-]*", normalize_text(text))
    return {word for word in words if word not in _CONTENT_STOP}


def entity_tokens(text: str) -> list[str]:
    result: list[str] = []
    pattern = r"\b(?:[A-Z][A-Za-z0-9]*(?:-[A-Z][A-Za-z0-9]*)+|[A-Z]{2,}[A-Za-z0-9]*|[A-Z][a-z][A-Za-z0-9]*)\b"
    common_starts = {
        "The","A","An","This","These","Those","Treatment","Dose","Outcomes",
        "Study","Effect","Results","Participants","Evidence","Company",
    }
    for match in re.finditer(pattern, text):
        if match.group(0) in common_starts:
            continue
        token = match.group(0)
        if token not in result:
            result.append(token)
    return result


def content_word_recall(claim_text: str, evidence_quote: str) -> float:
    claim_words = content_words(claim_text)
    evidence_words = content_words(evidence_quote)
    if not claim_words:
        return 1.0
    return len(claim_words & evidence_words) / len(claim_words)


def analyze_claim(claim_text: str, evidence_quote: str) -> NumericEntityResult:
    grounded, missing = numbers_match(claim_text, evidence_quote)
    if not grounded:
        return NumericEntityResult(False, "NUMBER_NOT_IN_SPAN", overlap=content_word_recall(claim_text, evidence_quote))
    overlap = content_word_recall(claim_text, evidence_quote)
    if overlap < 0.5:
        return NumericEntityResult(False, "LOW_OVERLAP", overlap=overlap)
    evidence_normalized = normalize_text(evidence_quote)
    for entity in entity_tokens(claim_text):
        if normalize_text(entity) not in evidence_normalized:
            return NumericEntityResult(False, "ENTITY_NOT_IN_SPAN", entity_missing=entity)
    return NumericEntityResult(True, overlap=overlap)
