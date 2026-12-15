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
import hashlib
from dataclasses import dataclass, field
from typing import Optional

from verilit.models import PaperRecord


# ---------------------------------------------------------------------------
# Identifier normalization
# ---------------------------------------------------------------------------

_DOI_PREFIX = re.compile(r'^https?://(dx\.)?doi\.org/', re.IGNORECASE)
_DOI_RE = re.compile(r'^10\.\d{4,9}/[-._;()/:A-Z0-Z]+$', re.IGNORECASE)
_OA_RE = re.compile(r'^W[A-Za-z0-9]+$', re.IGNORECASE)
_OA_URL = re.compile(r'^https?://openalex\.org/', re.IGNORECASE)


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
    doi = doi.rstrip(".,;:")
    return doi.lower()


def validate_doi(doi: Optional[str]) -> bool:
    normalized = normalize_doi(doi)
    return bool(normalized and _DOI_RE.fullmatch(normalized))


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
    oa = _OA_URL.sub("", oa)
    return oa.upper() if oa else None


def validate_openalex_id(openalex_id: Optional[str]) -> bool:
    normalized = normalize_openalex_id(openalex_id)
    return bool(normalized and _OA_RE.fullmatch(normalized))


def normalize_title(title: Optional[str]) -> Optional[str]:
    if not title or not title.strip():
        return None
    return re.sub(r"\s+", " ", title.strip().casefold())


def abstract_sha256(abstract: Optional[str]) -> Optional[str]:
    if abstract is None:
        return None
    return hashlib.sha256(abstract.encode("utf-8")).hexdigest()


def stable_id(paper: PaperRecord) -> str:
    """
    Return the preferred stable identifier for a paper.

    Prefers normalized DOI; falls back to normalized OpenAlex ID.
    Raises ValueError if neither can be determined.
    """
    doi = normalize_doi(paper.doi)
    if doi and validate_doi(doi):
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
        self._session_ids: dict[str, str] = {}
        self._session_counter = 0

    def register(self, paper: PaperRecord) -> str:
        """
        Register a paper and return its stable ID.

        If a paper with the same stable ID already exists, detect and record
        any conflicting title/year metadata. The first registered record is
        kept as canonical.

        Returns the stable ID string.
        """
        if paper.doi is not None and not validate_doi(paper.doi):
            raise ValueError("Invalid DOI syntax.")
        if not validate_openalex_id(paper.openalex_id):
            raise ValueError("Invalid OpenAlex Work ID format.")

        if paper.abstract is not None:
            paper = paper.model_copy(update={
                "abstract_sha256": abstract_sha256(paper.abstract),
            })
        snapshot = paper.model_copy(deep=True)

        sid = self._find_existing_sid(snapshot)
        if sid is None:
            sid = stable_id(snapshot)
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
            norm_existing_oa = normalize_openalex_id(existing.openalex_id)
            norm_paper_oa = normalize_openalex_id(paper.openalex_id)
            if norm_existing_oa and norm_paper_oa and norm_existing_oa != norm_paper_oa:
                conflicts.append(
                    f"OpenAlex ID mismatch: {norm_existing_oa} vs {norm_paper_oa}"
                )
            self._entries[sid].conflicts.extend(conflicts)
        else:
            self._entries[sid] = _RegistryEntry(stable_id=sid, paper=snapshot)
            self._session_counter += 1
            session_id = f"S{self._session_counter:03d}"
            snapshot = snapshot.model_copy(update={"session_citation_id": session_id})
            self._entries[sid] = _RegistryEntry(stable_id=sid, paper=snapshot)
            self._session_ids[session_id] = sid
        return sid

    def _find_existing_sid(self, paper: PaperRecord) -> Optional[str]:
        doi = normalize_doi(paper.doi)
        if doi:
            sid = f"doi:{doi}"
            if sid in self._entries:
                return sid
        oa = normalize_openalex_id(paper.openalex_id)
        if oa:
            sid = f"oa:{oa}"
            if sid in self._entries:
                return sid
        title = normalize_title(paper.title)
        if title and paper.year:
            for sid, entry in self._entries.items():
                existing = entry.paper
                if (
                    normalize_title(existing.title) == title
                    and existing.year == paper.year
                    and normalize_doi(existing.doi) is None
                    and normalize_doi(paper.doi) is None
                ):
                    return sid
        return None

    def get(self, sid: str) -> Optional[PaperRecord]:
        """Return the canonical PaperRecord for a stable ID, or None."""
        normalized_session = sid.upper()
        if normalized_session in self._session_ids:
            sid = self._session_ids[normalized_session]
        entry = self._entries.get(sid)
        if entry:
            return entry.paper
        norm_oa = normalize_openalex_id(sid)
        if sid.lower().startswith("oa:"):
            norm_oa = normalize_openalex_id(sid[3:])
        if norm_oa:
            for candidate in self._entries.values():
                if normalize_openalex_id(candidate.paper.openalex_id) == norm_oa:
                    return candidate.paper
        norm_doi = normalize_doi(sid)
        if norm_doi:
            for candidate in self._entries.values():
                if normalize_doi(candidate.paper.doi) == norm_doi:
                    return candidate.paper
        return None

    def resolve(self, marker: str) -> Optional[PaperRecord]:
        marker = marker.strip()
        norm_oa = normalize_openalex_id(marker)
        if norm_oa:
            paper = self.get(f"oa:{norm_oa}")
            if paper is not None:
                return paper
        norm_doi = normalize_doi(marker)
        if norm_doi:
            paper = self.get(f"doi:{norm_doi}")
            if paper is not None:
                return paper
        return self.get(marker)

    def verify_abstract_hash(self, sid: str) -> bool:
        paper = self.get(sid)
        if paper is None or paper.abstract is None:
            return False
        return paper.abstract_sha256 == abstract_sha256(paper.abstract)

    def retracted_sources(self) -> list[PaperRecord]:
        return [
            entry.paper
            for entry in self._entries.values()
            if entry.paper.is_retracted
        ]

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
