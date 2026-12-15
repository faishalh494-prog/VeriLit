"""
VeriLit — verilit/state.py

Typed shared workflow state for a single VeriLit research run.

Each research run has a RunState that tracks:
  - Run identity
  - Research question
  - Search plan
  - Discovered papers
  - Extracted claims
  - Run lifecycle status
  - Errors and warnings
  - Bounded usage metadata

State transitions are enforced: completed and aborted runs cannot re-enter
active processing states.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field

from verilit.models import (
    Claim,
    LiteratureBrief,
    PaperRecord,
    ResearchRequest,
    SearchPlan,
    SemanticAssessment,
    VerificationResult,
)


# ---------------------------------------------------------------------------
# Run status enum
# ---------------------------------------------------------------------------

class RunStatus(str, Enum):
    """Lifecycle status of a single research run."""
    PENDING      = "PENDING"      # Created, not yet started
    PLANNING     = "PLANNING"     # Planner agent working
    DISCOVERING  = "DISCOVERING"  # OpenAlex retrieval in progress
    READING      = "READING"      # Reader agent extracting claims
    VERIFYING    = "VERIFYING"    # Verifier assessing claims
    SYNTHESIZING = "SYNTHESIZING" # Synthesizer generating report
    COMPLETE     = "COMPLETE"     # Run finished successfully
    ABORTED      = "ABORTED"      # Run stopped due to error or policy


# Valid transitions from each status.
# Terminal states (COMPLETE, ABORTED) have no outgoing transitions.
_VALID_TRANSITIONS: dict[RunStatus, frozenset[RunStatus]] = {
    RunStatus.PENDING:      frozenset({RunStatus.PLANNING, RunStatus.ABORTED}),
    RunStatus.PLANNING:     frozenset({RunStatus.DISCOVERING, RunStatus.ABORTED}),
    RunStatus.DISCOVERING:  frozenset({RunStatus.READING, RunStatus.ABORTED}),
    RunStatus.READING:      frozenset({RunStatus.VERIFYING, RunStatus.ABORTED}),
    RunStatus.VERIFYING:    frozenset({RunStatus.SYNTHESIZING, RunStatus.ABORTED}),
    RunStatus.SYNTHESIZING: frozenset({RunStatus.COMPLETE, RunStatus.ABORTED}),
    RunStatus.COMPLETE:     frozenset(),
    RunStatus.ABORTED:      frozenset(),
}


# ---------------------------------------------------------------------------
# Usage metadata
# ---------------------------------------------------------------------------

class UsageMetadata(BaseModel):
    """Bounded usage counters for a research run."""

    llm_call_count: int = Field(default=0, ge=0)
    tool_call_count: int = Field(default=0, ge=0)
    total_tokens_used: int | None = Field(default=None, ge=0)
    papers_retrieved: int = Field(default=0, ge=0)
    claims_extracted: int = Field(default=0, ge=0)
    claims_verified: int = Field(default=0, ge=0)
    prompt_tokens: int | None = Field(default=None, ge=0)
    completion_tokens: int | None = Field(default=None, ge=0)
    per_role: dict[str, dict[str, int | None]] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Run state
# ---------------------------------------------------------------------------

class RunState(BaseModel):
    """
    Complete mutable state for one VeriLit research run.

    Callers use transition() to advance the run status.
    Transition validation prevents illegal jumps (e.g. COMPLETE → PLANNING).
    """

    run_id: str = Field(
        default_factory=lambda: uuid.uuid4().hex,
        description="Unique identifier for this research run.",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
    )

    request: ResearchRequest
    status: RunStatus = Field(default=RunStatus.PENDING)

    search_plan: Optional[SearchPlan] = None
    papers: list[PaperRecord] = Field(default_factory=list)
    claims: list[Claim] = Field(default_factory=list)
    verification_results: list[VerificationResult] = Field(default_factory=list)
    semantic_assessments: list[SemanticAssessment] = Field(default_factory=list)
    literature_brief: Optional[LiteratureBrief] = None

    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    usage: UsageMetadata = Field(default_factory=UsageMetadata)

    model_config = {"arbitrary_types_allowed": True}

    # ------------------------------------------------------------------
    # State transition
    # ------------------------------------------------------------------

    def transition(self, new_status: RunStatus) -> None:
        """
        Advance run status to new_status.

        Raises ValueError if the transition is not permitted.
        COMPLETE and ABORTED are terminal: no further transitions are allowed.
        """
        allowed = _VALID_TRANSITIONS.get(self.status, frozenset())
        if new_status not in allowed:
            raise ValueError(
                f"Invalid run transition: {self.status} → {new_status}. "
                f"Allowed: {sorted(s.value for s in allowed) or 'none (terminal state)'}."
            )
        self.status = new_status

    # ------------------------------------------------------------------
    # Convenience helpers
    # ------------------------------------------------------------------

    @property
    def is_terminal(self) -> bool:
        return self.status in (RunStatus.COMPLETE, RunStatus.ABORTED)

    @property
    def is_active(self) -> bool:
        return not self.is_terminal and self.status != RunStatus.PENDING

    def add_error(self, message: str) -> None:
        self.errors.append(message)

    def add_warning(self, message: str) -> None:
        self.warnings.append(message)

    def require_verification_before_synthesis(self) -> None:
        if self.status != RunStatus.VERIFYING:
            raise ValueError(
                "Synthesizer requires RunState to be in VERIFYING before synthesis."
            )
