"""Deterministic normalized evidence-span helpers."""

from __future__ import annotations

import hashlib
import re
import unicodedata

from verilit.models import EvidenceSpan, PaperRecord

_DASHES = str.maketrans({
    "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-",
    "\u2014": "-", "\u2015": "-", "\u2212": "-",
})
_QUOTES = str.maketrans({
    "\u2018": "'", "\u2019": "'", "\u201a": "'", "\u201b": "'",
    "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u201f": '"',
})
_LIGATURES = str.maketrans({
    "\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl",
    "\ufb03": "ffi", "\ufb04": "ffl",
})


def normalize_text(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text)
    normalized = normalized.translate(_DASHES).translate(_QUOTES).translate(_LIGATURES)
    return re.sub(r"\s+", " ", normalized).strip().casefold()


def normalize_evidence_text(text: str) -> str:
    return normalize_text(text)


def normalized_word_count(text: str) -> int:
    return len([word for word in re.findall(r"\b[\w'-]+\b", normalize_text(text), re.UNICODE) if word])


def normalized_match(original: str, proposed_span: str) -> tuple[int, int] | None:
    normalized_original = normalize_text(original)
    normalized_span = normalize_text(proposed_span)
    if not normalized_span:
        return None
    match_start = normalized_original.find(normalized_span)
    if match_start < 0:
        return None
    match_end = match_start + len(normalized_span)

    # Build a character mapping through a normalized prefix. Whitespace
    # collapsing and Unicode expansions are applied in a stable left-to-right pass.
    def build_mapping(value: str) -> tuple[str, list[int]]:
        pieces: list[str] = []
        mapping: list[int] = []
        pending_space = False
        for original_index, char in enumerate(value):
            expanded = unicodedata.normalize("NFKC", char)
            expanded = expanded.translate(_DASHES).translate(_QUOTES).translate(_LIGATURES)
            if expanded.isspace():
                if pieces and not pending_space:
                    pieces.append(" ")
                    mapping.append(original_index)
                    pending_space = True
                continue
            pending_space = False
            lowered = expanded.casefold()
            for _ in lowered:
                pieces.append(lowered)
                mapping.append(original_index)
        text = "".join(pieces)
        return text.strip(), mapping

    _, mapping = build_mapping(original)
    if match_start >= len(mapping) or match_end - 1 >= len(mapping):
        return None
    return (mapping[match_start], mapping[match_end - 1] + 1)


def verify_exact_span(paper: PaperRecord, span: EvidenceSpan) -> tuple[bool, str | None]:
    if paper.abstract is None:
        return False, "ABSTRACT_UNAVAILABLE"
    if paper.abstract_sha256:
        if hashlib.sha256(paper.abstract.encode("utf-8")).hexdigest() != paper.abstract_sha256:
            return False, "ABSTRACT_MUTATION"
    if span.char_start is None or span.char_end is None:
        return False, "SPAN_OFFSET_INVALID"
    if span.char_start < 0 or span.char_end <= span.char_start:
        return False, "SPAN_OFFSET_INVALID"
    if span.char_end > len(paper.abstract):
        return False, "SPAN_OFFSET_INVALID"
    actual = paper.abstract[span.char_start:span.char_end]
    mapped = normalized_match(paper.abstract, span.span_text)
    if mapped is None:
        return False, "SPAN_TEXT_MISMATCH"
    if normalized_word_count(span.span_text) < 8:
        return False, "SPAN_TOO_SHORT"
    original_mapped_start, original_mapped_end = mapped
    if span.char_start != original_mapped_start or span.char_end != original_mapped_end:
        # Accept exact normalized text even when offsets are not supplied from
        # the normalized mapping, provided original slice normalization matches.
        if normalize_text(actual) != normalize_text(span.span_text):
            return False, "SPAN_TEXT_MISMATCH"
    elif normalize_text(actual) != normalize_text(span.span_text):
        return False, "SPAN_TEXT_MISMATCH"
    return True, None
