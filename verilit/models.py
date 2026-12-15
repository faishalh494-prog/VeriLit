"""
VeriLit — verilit/models.py

Typed, validated Pydantic v2 data contracts for the VeriLit research workflow.

Covers:
  - Research requests
  - Planned search queries
  - Paper/source metadata
  - Evidence spans (verbatim source text)
  - Extracted claims
  - Claim verification status

Design rules:
  - Missing metadata is represented as None, never invented.
  - DOI and OpenAlex Work IDs are preserved verbatim where present.
  - Evidence spans keep the exact source text separate from generated claim text.
  - SPAN_VERIFIED is distinct from SEMANTICALLY_SUPPORTED.
  - A discovered paper is NOT a verified source; verification is a separate step.
"""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------

class ClaimStatus(str, Enum):
    """Verification status of a single extracted claim."""
    UNVERIFIED        = "UNVERIFIED"        # Not yet assessed
    SPAN_VERIFIED     = "SPAN_VERIFIED"     # Evidence span found verbatim/near-verbatim
    SEMANTICALLY_SUPPORTED = "SEMANTICALLY_SUPPORTED"  # LLM-assessed semantic support
    SPAN_NOT_FOUND    = "SPAN_NOT_FOUND"    # Claimed span absent from source text
    CONTRADICTED      = "CONTRADICTED"      # Source text contradicts the claim
    ABSTAIN           = "ABSTAIN"           # Verifier declined to produce a verdict


# ---------------------------------------------------------------------------
# Research request
# ---------------------------------------------------------------------------

class ResearchRequest(BaseModel):
    """A validated research question submitted by the user."""

    question: str = Field(
        ...,
        min_length=10,
        max_length=2000,
        description="The research question or topic.",
    )
    max_papers: int = Field(
        default=6,
        ge=1,
        le=10,
        description="Maximum papers to retrieve per search query.",
    )

    @field_validator("question")
    @classmethod
    def question_not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Research question must not be blank or whitespace only.")
        return v.strip()


# ---------------------------------------------------------------------------
# Search plan
# ---------------------------------------------------------------------------

class SearchQuery(BaseModel):
    """A single planned search query produced by the Planner agent."""

    query_text: str = Field(..., min_length=3, max_length=500)
    rationale: Optional[str] = Field(default=None, max_length=500)


class SearchPlan(BaseModel):
    """The ordered list of search queries for a research run."""

    queries: list[SearchQuery] = Field(..., min_length=1, max_length=5)


# ---------------------------------------------------------------------------
# Paper / source metadata
# ---------------------------------------------------------------------------

class PaperRecord(BaseModel):
    """
    Metadata for a single academic work retrieved from OpenAlex.

    A PaperRecord represents a *discovered* source.
    It does not imply that the source has been verified.
    """

    openalex_id: str = Field(
        ...,
        description="OpenAlex Work ID (e.g. W2741809807). Used as stable identifier.",
        min_length=2,
    )
    doi: Optional[str] = Field(
        default=None,
        description="DOI as returned by OpenAlex (may include https://doi.org/ prefix).",
    )
    title: Optional[str] = Field(default=None, max_length=2000)
    authors: list[str] = Field(default_factory=list)
    year: Optional[int] = Field(default=None, ge=1000, le=2100)
    abstract: Optional[str] = Field(
        default=None,
        description="Reconstructed abstract text. None if not available in OpenAlex.",
    )
    cited_by_count: int = Field(default=0, ge=0)
    source_url: Optional[str] = Field(default=None)
    is_retracted: bool = Field(default=False)
    is_preprint: bool = Field(default=False)
    abstract_sha256: Optional[str] = Field(default=None, min_length=64, max_length=64)
    session_citation_id: Optional[str] = Field(default=None, pattern=r"S\d{3}")

    model_config = ConfigDict(frozen=True, extra="forbid")

    @field_validator("openalex_id")
    @classmethod
    def openalex_id_non_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("openalex_id must not be blank.")
        return v.strip()


# ---------------------------------------------------------------------------
# Evidence spans
# ---------------------------------------------------------------------------

class EvidenceSpan(BaseModel):
    """
    A verbatim or near-verbatim text fragment extracted from a paper's abstract.

    The span text is the exact source text — it is never generated or paraphrased.
    """

    paper_openalex_id: str = Field(..., min_length=2)
    span_text: str = Field(
        ...,
        min_length=5,
        max_length=2000,
        description="Verbatim or near-verbatim text from the source abstract.",
    )
    char_start: Optional[int] = Field(
        default=None,
        ge=0,
        description="Character offset of span start in the abstract (optional).",
    )
    char_end: Optional[int] = Field(
        default=None,
        ge=0,
        description="Character offset of span end in the abstract (optional).",
    )


# ---------------------------------------------------------------------------
# Extracted claims
# ---------------------------------------------------------------------------

class Claim(BaseModel):
    """
    A factual claim extracted from paper abstracts, with its supporting evidence.

    claim_text is generated by the Reader agent and may differ from the evidence span.
    span is the exact source text that (is claimed to) support the claim.
    status starts as UNVERIFIED and is updated by the verifier.
    """

    claim_text: str = Field(
        ...,
        min_length=5,
        max_length=1000,
        description="The factual claim as stated by the Reader agent.",
    )
    source_paper_id: str = Field(..., min_length=2)
    evidence_span: Optional[EvidenceSpan] = Field(
        default=None,
        description="The supporting evidence span from the source paper, if identified.",
    )
    status: ClaimStatus = Field(default=ClaimStatus.UNVERIFIED)
    verifier_note: Optional[str] = Field(
        default=None,
        max_length=500,
        description="Human-readable explanation of the verification decision.",
    )
    claim_id: Optional[str | int] = Field(
        default=None,
        description="Stable candidate identity preserved through verification.",
    )


# ---------------------------------------------------------------------------
# M5 — Verification result
# ---------------------------------------------------------------------------

class VerificationOutcome(str, Enum):
    """Outcome of deterministic verification for a single claim."""
    ACCEPTED       = "ACCEPTED"       # Passed all deterministic checks; eligible for synthesis
    REJECTED       = "REJECTED"       # Failed one or more deterministic checks
    FLAGGED        = "FLAGGED"        # Deterministic checks could not safely resolve; needs review


class RejectionReason(str, Enum):
    """Why a claim was rejected or flagged by the deterministic verifier."""
    SOURCE_IDENTITY_MISSING   = "SOURCE_IDENTITY_MISSING"
    SOURCE_NOT_IN_REGISTRY    = "SOURCE_NOT_IN_REGISTRY"
    SPAN_OFFSET_INVALID       = "SPAN_OFFSET_INVALID"
    SPAN_TEXT_MISMATCH        = "SPAN_TEXT_MISMATCH"
    SPAN_MISSING              = "SPAN_MISSING"
    NUMERIC_UNSUPPORTED       = "NUMERIC_UNSUPPORTED"
    CITATION_UNKNOWN          = "CITATION_UNKNOWN"
    CROSS_PAPER_ATTRIBUTION   = "CROSS_PAPER_ATTRIBUTION"
    SPAN_IN_OTHER_SOURCE      = "SPAN_IN_OTHER_SOURCE"
    SPAN_TOO_SHORT            = "SPAN_TOO_SHORT"
    ABSTRACT_MUTATION         = "ABSTRACT_MUTATION"
    NUMBER_NOT_IN_SPAN        = "NUMBER_NOT_IN_SPAN"
    ENTITY_NOT_IN_SPAN        = "ENTITY_NOT_IN_SPAN"
    LOW_OVERLAP               = "LOW_OVERLAP"
    RETRACTED_SOURCE          = "RETRACTED_SOURCE"
    OTHER                     = "OTHER"


class VerificationResult(BaseModel):
    """
    Deterministic verification outcome for a single candidate claim.

    Produced by the Deterministic Verifier (M5).
    Never produced by an LLM.
    """

    claim_text: str = Field(..., min_length=1)
    source_paper_id: str = Field(..., min_length=0)
    outcome: VerificationOutcome
    rejection_reason: Optional[RejectionReason] = None
    note: Optional[str] = Field(default=None, max_length=500)
    claim_id: Optional[str | int] = None


# ---------------------------------------------------------------------------
# M5 — Semantic assessment
# ---------------------------------------------------------------------------

class SemanticSupport(str, Enum):
    """Advisory semantic assessment from the Semantic Judge."""
    SUPPORTED = "supported"
    FULLY_SUPPORTED = "supported"
    PARTIAL = "partial"
    PARTIALLY_SUPPORTED = "partial"
    CONTRADICTED = "contradicted"
    UNSUPPORTED = "unsupported"
    NOT_SUPPORTED = "unsupported"
    NOT_ASSESSED = "not_assessable"


class SemanticAssessment(BaseModel):
    """
    Advisory semantic assessment for one claim.

    Produced by the Semantic Judge (M5). Never authoritative.
    Cannot override deterministic verification outcomes.
    """

    claim_text: str = Field(..., min_length=1)
    support: SemanticSupport = Field(default=SemanticSupport.NOT_ASSESSED)
    judge_note: Optional[str] = Field(default=None, max_length=500)
    claim_id: Optional[str | int] = None
    support_fragment: Optional[str] = Field(default=None, max_length=500)
    reason: Optional[str] = Field(default=None, max_length=300)


# ---------------------------------------------------------------------------
# M5 — Literature brief (Synthesizer output)
# ---------------------------------------------------------------------------

class EvidenceStatement(BaseModel):
    """
    One evidence-backed statement in the literature brief.

    Every statement must reference at least one approved claim ID (index into
    the approved_claims list supplied to the Synthesizer).
    Citation source IDs are attached by Python from trusted records only.
    """

    text: str = Field(..., min_length=5, max_length=2000)
    claim_ids: list[str | int] = Field(default_factory=list, description="Stable IDs of approved claims.")
    claim_texts: list[str] = Field(default_factory=list)
    source_paper_ids: list[str] = Field(default_factory=list)
    has_semantic_limitation: bool = Field(default=False)


class LiteratureBrief(BaseModel):
    """
    Structured literature brief produced by the Grounded Synthesizer.

    Every factual statement references approved claims and trusted source IDs.
    No invented citations; no rejected claims; no fabricated metadata.
    """

    research_question: str = Field(..., min_length=5, max_length=2000)
    thematic_summary: str = Field(..., min_length=10, max_length=4000)
    evidence_statements: list[EvidenceStatement] = Field(default_factory=list)
    qualifications_and_limitations: Optional[str] = Field(default=None, max_length=2000)
    evidence_coverage_note: str = Field(
        default="Evidence is limited to paper abstracts retrieved from OpenAlex. "
                "No full-text analysis was performed. "
                "This is not a systematic review.",
        max_length=500,
    )
    is_abstention: bool = Field(default=False)
    abstention_reason: Optional[str] = Field(default=None, max_length=500)
    approved_claim_count: int = Field(default=0, ge=0)
    total_candidate_count: int = Field(default=0, ge=0)
    overview: Optional[str] = Field(default=None, max_length=120)
    sub_question_summaries: list[dict] = Field(default_factory=list)
    comparison_table: list[dict] = Field(default_factory=list)
    agreements: list[str] = Field(default_factory=list)
    differences: list[str] = Field(default_factory=list)
    demo_mode: bool = Field(default=False)
