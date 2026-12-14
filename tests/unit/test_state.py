"""
Unit tests for verilit.state — M2
"""
import pytest
from verilit.models import ResearchRequest
from verilit.state import RunState, RunStatus


def _make_state(**kwargs) -> RunState:
    req = ResearchRequest(question="What are advances in deep learning for NLP?")
    return RunState(request=req, **kwargs)


# ---------------------------------------------------------------------------
# Initial state creation
# ---------------------------------------------------------------------------

def test_initial_state_is_pending():
    state = _make_state()
    assert state.status == RunStatus.PENDING


def test_initial_state_has_run_id():
    state = _make_state()
    assert state.run_id
    assert len(state.run_id) == 32  # uuid4 hex


def test_initial_state_empty_papers_and_claims():
    state = _make_state()
    assert state.papers == []
    assert state.claims == []
    assert state.errors == []


def test_initial_state_created_at_is_set():
    state = _make_state()
    assert state.created_at is not None


# ---------------------------------------------------------------------------
# Valid transitions
# ---------------------------------------------------------------------------

def test_pending_to_planning():
    state = _make_state()
    state.transition(RunStatus.PLANNING)
    assert state.status == RunStatus.PLANNING


def test_full_happy_path():
    state = _make_state()
    for step in [
        RunStatus.PLANNING,
        RunStatus.DISCOVERING,
        RunStatus.READING,
        RunStatus.VERIFYING,
        RunStatus.SYNTHESIZING,
        RunStatus.COMPLETE,
    ]:
        state.transition(step)
    assert state.status == RunStatus.COMPLETE


def test_any_state_can_transition_to_aborted():
    for start in [RunStatus.PLANNING, RunStatus.DISCOVERING, RunStatus.READING]:
        state = _make_state()
        # Advance to start state
        path = [RunStatus.PLANNING, RunStatus.DISCOVERING, RunStatus.READING]
        for s in path:
            if s == start:
                state.transition(s)
                break
            state.transition(s)
        state.transition(RunStatus.ABORTED)
        assert state.status == RunStatus.ABORTED


# ---------------------------------------------------------------------------
# Invalid transitions rejected
# ---------------------------------------------------------------------------

def test_pending_cannot_jump_to_complete():
    state = _make_state()
    with pytest.raises(ValueError, match="Invalid run transition"):
        state.transition(RunStatus.COMPLETE)


def test_complete_is_terminal():
    state = _make_state()
    state.transition(RunStatus.PLANNING)
    state.transition(RunStatus.DISCOVERING)
    state.transition(RunStatus.READING)
    state.transition(RunStatus.VERIFYING)
    state.transition(RunStatus.SYNTHESIZING)
    state.transition(RunStatus.COMPLETE)
    assert state.is_terminal
    with pytest.raises(ValueError, match="terminal state"):
        state.transition(RunStatus.PLANNING)


def test_aborted_is_terminal():
    state = _make_state()
    state.transition(RunStatus.ABORTED)
    assert state.is_terminal
    with pytest.raises(ValueError, match="terminal state"):
        state.transition(RunStatus.PLANNING)


def test_cannot_skip_discovering():
    state = _make_state()
    state.transition(RunStatus.PLANNING)
    with pytest.raises(ValueError, match="Invalid run transition"):
        state.transition(RunStatus.READING)  # must go through DISCOVERING


# ---------------------------------------------------------------------------
# Helper methods
# ---------------------------------------------------------------------------

def test_add_error_and_warning():
    state = _make_state()
    state.add_error("retrieval failed")
    state.add_warning("abstract truncated")
    assert "retrieval failed" in state.errors
    assert "abstract truncated" in state.warnings


def test_synthesis_requires_verifying_state():
    state = _make_state()
    state.transition(RunStatus.PLANNING)
    with pytest.raises(ValueError, match="before synthesis"):
        state.require_verification_before_synthesis()
