"""
VeriLit — verilit/verify/identity.py

Deterministic source identity registry.

Provides stable, deduplicated identifiers for discovered papers using:
  1. Normalized DOI (primary, when available)
  2. Normalized OpenAlex Work ID (fallback)

Rules:
  - Two records are the same source only if their normalized identifiers match.
  - Similar titles alone are NOT sufficient to merge records.
  - A registered source does NOT automatically receive verified status.
  - Conflicting metadata on the same ID is flagged but not silently merged.

No LLM calls. No network calls.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from verilit.models import PaperRecord


# ---------------------------------------------------------------------------
# Identifier normalization
# ---------------------------------------------------------------------------

_DOI_PREFIX = re.compile(r'^https?://(dx\.)?doi\.org/', re.IGNORECASE)


def normalize_doi(doi: Optional[str]) -> Optional[str]:
    """
    Return a normalized DOI string (lowercase, without resolver prefix).

    Returns None if doi is absent or empty.

    >>> normalize_doi("https://doi.org/10.1038/nature12345")
    '10.1038/nature12345'
    >>> normalize_doi("10.1038/NATURE12345")
    '10.1038/nature12345'
    """
    if not doi or not doi.strip():
        return None
    doi = _DOI_PREFIX.sub("", doi.strip())
    return doi.lower()


def normalize_openalex_id(openalex_id: Optional[str]) -> Optional[str]:
    """
    Return a normalized OpenAlex Work ID string (uppercase W-prefix, stripped).

    >>> normalize_openalex_id("https://openalex.org/W2741809807")
    'W2741809807'
    >>> normalize_openalex_id("w2741809807")
    'W2741809807'
    """
    if not openalex_id or not openalex_id.strip():
        return None
    oa = openalex_id.strip()
    # Strip URL prefix if present
    oa = re.sub(r'^https?://openalex\.org/', '', oa, flags=re.IGNORECASE)
    return oa.upper()


def stable_id(paper: PaperRecord) -> str:
    """
    Return the preferred stable identifier for a paper.

    Prefers normalized DOI; falls back to normalized OpenAlex ID.
    Raises ValueError if neither can be determined.
    """
    doi = normalize_doi(paper.doi)
    if doi:
        return f"doi:{doi}"
    oa = normalize_openalex_id(paper.openalex_id)
    if oa:
        return f"oa:{oa}"
    raise ValueError(
        f"Cannot determine stable ID for paper with openalex_id={paper.openalex_id!r}, "
        f"doi={paper.doi!r}."
    )


# ---------------------------------------------------------------------------
# Source registry
# ---------------------------------------------------------------------------

@dataclass
class _RegistryEntry:
    stable_id: str
    paper: PaperRecord
    conflicts: list[str] = field(default_factory=list)


class SourceRegistry:
    """
    In-memory registry of discovered (not necessarily verified) sources.

    Deduplicates by stable_id. Records metadata conflicts on the same ID.
    """

    def __init__(self) -> None:
        self._entries: dict[str, _RegistryEntry] = {}

    def register(self, paper: PaperRecord) -> str:
        """
        Register a paper and return its stable ID.

        If a paper with the same stable ID already exists, detect and record
        any conflicting title/year metadata. The first registered record is
        kept as canonical.

        Returns the stable ID string.
        """
        sid = stable_id(paper)
        if sid in self._entries:
            existing = self._entries[sid].paper
            conflicts = []
            if paper.title and existing.title and paper.title != existing.title:
                conflicts.append(
                    f"Title mismatch: '{paper.title}' vs '{existing.title}'"
                )
            if paper.year and existing.year and paper.year != existing.year:
                conflicts.append(
                    f"Year mismatch: {paper.year} vs {existing.year}"
                )
            self._entries[sid].conflicts.extend(conflicts)
        else:
            self._entries[sid] = _RegistryEntry(stable_id=sid, paper=paper)
        return sid

    def get(self, sid: str) -> Optional[PaperRecord]:
        """Return the canonical PaperRecord for a stable ID, or None."""
        entry = self._entries.get(sid)
        return entry.paper if entry else None

    def conflicts(self, sid: str) -> list[str]:
        """Return recorded metadata conflicts for a stable ID."""
        entry = self._entries.get(sid)
        return list(entry.conflicts) if entry else []

    def all_ids(self) -> list[str]:
        """Return all registered stable IDs."""
        return list(self._entries.keys())

    def __len__(self) -> int:
        return len(self._entries)

    def is_registered(self, sid: str) -> bool:
        return sid in self._entries
