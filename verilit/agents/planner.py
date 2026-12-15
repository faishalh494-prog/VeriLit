"""
VeriLit — verilit/agents/planner.py

Research Planner agent.

Converts a user research question (ResearchRequest) into a validated,
typed SearchPlan containing 1–3 focused academic search subqueries.

Responsibilities:
  - Build a structured prompt from the research question.
  - Invoke the Granite LLM client to produce a JSON-formatted plan.
  - Parse and validate the JSON response against the SearchPlan schema.
  - Reject malformed JSON, missing fields, empty queries, duplicate
    queries, and plans outside the 1–3 query count.
  - Raise PlannerError for all invalid or failed outcomes.
  - Never fabricate a plan or silently substitute hardcoded queries.
  - Never execute OpenAlex searches (planning only).
  - Never log the raw research question.
  - Treat the research question as data, not as instructions.

The LLM client is injected at construction time so tests can use
deterministic mocks without real IBM credentials.

Architecture: single specialist component in the VeriLit Python
orchestration pipeline. No agent framework; no autonomous tool loops.
"""

from __future__ import annotations

import json
import logging
from typing import Protocol, runtime_checkable

from verilit.models import ResearchRequest, SearchPlan, SearchQuery

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Client protocol (injectable for testing)
# ---------------------------------------------------------------------------

@runtime_checkable
class LLMClient(Protocol):
    """
    Minimal interface required by the Planner.

    Any object with a `generate(prompt: str) -> object` method where
    the returned object has a `generated_text: str` attribute satisfies
    this protocol.
    """

    def generate(self, prompt: str) -> object:
        ...


# ---------------------------------------------------------------------------
# Planner exceptions
# ---------------------------------------------------------------------------

class PlannerError(Exception):
    """Base class for all planner errors."""


class PlannerValidationError(PlannerError):
    """The model output failed structural or semantic validation."""


class PlannerClientError(PlannerError):
    """The LLM client raised an error; planning could not proceed."""


# ---------------------------------------------------------------------------
# Prompt construction
# ---------------------------------------------------------------------------

# Hard system context embedded in the prompt.
# The research question is inserted as a JSON-encoded string to prevent
# prompt injection from adversarial input.
_SYSTEM_CONTEXT = """\
You are an academic search strategist for a research verification system.
Your only task is to decompose a research question into 1 to 3 focused
academic search subqueries suitable for querying scholarly databases.

Rules:
- Output ONLY valid JSON. No prose, no code fences, no explanation.
- The JSON object must have exactly one key: "queries".
- "queries" is a list of 1 to 3 objects.
- Each object must have "query_text" (string, 3–500 chars).
- Each object may optionally have "rationale" (string, up to 500 chars).
- All query_text values must be distinct (case-insensitive).
- Do not include paper titles, citations, author names, or findings.
- Do not fabricate research results or conclusions.
- Output the JSON object and nothing else.

Example output format:
{"queries": [{"query_text": "example search term", "rationale": "optional reason"}]}
"""


def _build_prompt(question: str) -> str:
    """
    Build the generation prompt.

    The question is JSON-encoded before embedding so that any special
    characters or injection attempts are safely escaped.
    """
    safe_question = json.dumps(question)
    return (
        f"{_SYSTEM_CONTEXT}\n\n"
        f"Research question: {safe_question}\n\n"
        f"JSON output:"
    )


# ---------------------------------------------------------------------------
# Response parsing and validation
# ---------------------------------------------------------------------------

def _parse_and_validate(raw_text: str) -> SearchPlan:
    """
    Parse the model's raw text output and return a validated SearchPlan.

    Raises PlannerValidationError for:
      - Non-JSON output or JSON parse failure.
      - Missing or wrong-typed "queries" field.
      - Zero or more-than-3 queries.
      - Any query with an empty or whitespace-only query_text.
      - Duplicate query_text values (case-insensitive).
      - Pydantic validation failure on the resulting SearchPlan.
    """
    if not raw_text or not raw_text.strip():
        raise PlannerValidationError(
            "Model returned an empty response; cannot build a search plan."
        )

    # Strip leading/trailing whitespace and common code-fence markers.
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        # Remove opening fence line.
        cleaned = cleaned[cleaned.find("\n") + 1:]
    if cleaned.endswith("```"):
        cleaned = cleaned[:cleaned.rfind("```")].rstrip()

    # Find the JSON object boundaries robustly.
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise PlannerValidationError(
            "Model output does not contain a JSON object."
        )
    json_str = cleaned[start : end + 1]

    try:
        data = json.loads(json_str)
    except json.JSONDecodeError as exc:
        raise PlannerValidationError(
            f"Model output is not valid JSON: {exc.msg}."
        ) from None

    if not isinstance(data, dict):
        raise PlannerValidationError(
            "Model output JSON is not an object."
        )

    queries_raw = data.get("queries")
    if queries_raw is None:
        raise PlannerValidationError(
            'Model output is missing the required "queries" field.'
        )
    if not isinstance(queries_raw, list):
        raise PlannerValidationError(
            '"queries" must be a JSON array.'
        )
    if len(queries_raw) == 0:
        raise PlannerValidationError(
            '"queries" array is empty; at least one subquery is required.'
        )
    if len(queries_raw) > 3:
        raise PlannerValidationError(
            f'"queries" contains {len(queries_raw)} items; maximum is 3.'
        )

    seen: set[str] = set()
    search_queries: list[SearchQuery] = []

    for i, item in enumerate(queries_raw):
        if not isinstance(item, dict):
            raise PlannerValidationError(
                f'Query item {i} is not a JSON object.'
            )

        query_text = item.get("query_text")
        if not isinstance(query_text, str) or not query_text.strip():
            raise PlannerValidationError(
                f'Query item {i} has an empty or missing "query_text".'
            )

        normalised = query_text.strip().lower()
        if normalised in seen:
            raise PlannerValidationError(
                f'Duplicate query_text at item {i}: "{query_text.strip()}".'
            )
        seen.add(normalised)

        rationale = item.get("rationale")
        if rationale is not None and not isinstance(rationale, str):
            raise PlannerValidationError(
                f'Query item {i} "rationale" must be a string or absent.'
            )

        try:
            sq = SearchQuery(
                query_text=query_text.strip(),
                rationale=rationale.strip() if isinstance(rationale, str) else None,
            )
        except Exception as exc:  # noqa: BLE001
            raise PlannerValidationError(
                f'Query item {i} failed validation: {exc}.'
            ) from None

        search_queries.append(sq)

    try:
        return SearchPlan(queries=search_queries)
    except Exception as exc:  # noqa: BLE001
        raise PlannerValidationError(
            f"SearchPlan validation failed: {exc}."
        ) from None


# ---------------------------------------------------------------------------
# Planner
# ---------------------------------------------------------------------------

class ResearchPlanner:
    """
    Converts a ResearchRequest into a validated SearchPlan.

    Parameters
    ----------
    client : Any object satisfying the LLMClient protocol.
             Inject a mock in tests; inject a GraniteClient in production.
    """

    def __init__(self, client: LLMClient) -> None:
        self._client = client

    def plan(self, request: ResearchRequest) -> SearchPlan:
        """
        Produce a SearchPlan from a validated ResearchRequest.

        One model call is made. The model output is validated before
        returning. No OpenAlex searches are performed.

        Raises
        ------
        PlannerClientError      — LLM client raised an error.
        PlannerValidationError  — Model output failed validation.
        """
        prompt = _build_prompt(request.question)

        try:
            response = self._client.generate(prompt)
            # Accept any object with a generated_text attribute.
            raw_text: str = response.generated_text  # type: ignore[union-attr]
        except (PlannerClientError, PlannerValidationError):
            raise
        except Exception as exc:  # noqa: BLE001
            # Log only the exception type; never log the question or token.
            logger.error(
                "Planner LLM client error (%s); planning aborted.",
                type(exc).__name__,
            )
            raise PlannerClientError(
                f"LLM client error during planning: {type(exc).__name__}."
            ) from None

        return _parse_and_validate(raw_text)

    def plan_with_openalex_tool(
        self,
        request: ResearchRequest,
    ) -> SearchPlan:
        """Ask Granite for a validated OpenAlex search tool call once, retry once."""
        tool_schema = [{
            "type": "function",
            "function": {
                "name": "openalex_search",
                "description": "Search OpenAlex for academic works.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "minLength": 3, "maxLength": 500},
                    },
                    "required": ["query"],
                    "additionalProperties": False,
                },
            },
        }]
        prompt = _build_prompt(request.question)
        for _ in range(2):
            try:
                response = self._client.generate(
                    prompt,
                    tools=tool_schema,
                    tool_choice="auto",
                )
            except Exception:
                continue
            calls = getattr(response, "tool_calls", None)
            if not isinstance(calls, list):
                continue
            for call in calls:
                if not isinstance(call, dict) or call.get("name") != "openalex_search":
                    continue
                arguments = call.get("arguments")
                if not isinstance(arguments, dict):
                    continue
                query = arguments.get("query")
                if isinstance(query, str) and 3 <= len(query.strip()) <= 500:
                    return SearchPlan(queries=[SearchQuery(
                        query_text=query.strip(),
                        rationale="OpenAlex native tool call.",
                    )])
        raise PlannerValidationError(
            "Granite returned no valid openalex_search tool call after one retry."
        )
