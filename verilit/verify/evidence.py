"""Deterministic evidence-span helpers. No LLM or network calls."""

from verilit.models import EvidenceSpan, PaperRecord


def verify_exact_span(paper: PaperRecord, span: EvidenceSpan) -> tuple[bool, str | None]:
    if span.char_start is None or span.char_end is None:
        return False, "Evidence span offsets are missing."
    if span.char_start < 0 or span.char_end <= span.char_start:
        return False, "Evidence span offsets are invalid."
    if not paper.abstract:
        return False, "Original abstract is unavailable."
    if span.char_end > len(paper.abstract):
        return False, "Evidence span exceeds the original abstract."
    actual = paper.abstract[span.char_start:span.char_end]
    if actual != span.span_text:
        return False, "Evidence span does not exactly match the original abstract."
    return True, None
