"""Custom M5 verification-and-synthesis pipeline coordinator."""

from dataclasses import dataclass
from typing import Optional

from verilit.agents.judge import SemanticJudge
from verilit.agents.synthesizer import GroundedSynthesizer
from verilit.models import Claim, LiteratureBrief
from verilit.verify.claim_verifier import DeterministicVerifier
from verilit.verify.final import FinalReportValidator
from verilit.verify.identity import SourceRegistry
from verilit.state import RunState, RunStatus
from verilit.models import ResearchRequest
from verilit.security.guards import guard_question
from verilit.security.injection import scan_injection
from verilit.observability.trace import ResearchTrace
from verilit.observability.usage import RuntimeBudgetExceeded


@dataclass
class M5PipelineResult:
    brief: LiteratureBrief
    verification_results: list
    semantic_assessments: list
    validated: bool
    run_state: Optional[RunState] = None
    trace: Optional[ResearchTrace] = None
    incidents: list = None
    usage: Optional[object] = None


class Orchestrator:
    def __init__(
        self,
        registry: SourceRegistry,
        *,
        verifier: Optional[DeterministicVerifier] = None,
        judge: Optional[SemanticJudge] = None,
        synthesizer: Optional[GroundedSynthesizer] = None,
        final_validator: Optional[FinalReportValidator] = None,
        planner=None,
        reader=None,
        discover_fn=None,
        demo_mode: bool = False,
        config=None,
        session_id: str = "default",
        run_limit_tracker=None,
    ) -> None:
        self.registry = registry
        self.verifier = verifier or DeterministicVerifier(registry)
        self.judge = judge
        self.synthesizer = synthesizer or GroundedSynthesizer()
        self.final_validator = final_validator or FinalReportValidator()
        self.planner = planner
        self.reader = reader
        self.discover_fn = discover_fn
        self.demo_mode = demo_mode
        self.config = config
        self.session_id = session_id
        self.run_limit_tracker = run_limit_tracker
        self.runtime_budget = None

    def _attach_runtime_budget(self, budget) -> None:
        """Attach one per-run budget to every injected provider client."""
        self.runtime_budget = budget
        seen: set[int] = set()
        for agent in (self.planner, self.reader, self.judge, self.synthesizer):
            client = getattr(agent, "_client", None) if agent is not None else None
            if client is None or id(client) in seen:
                continue
            seen.add(id(client))
            try:
                client.runtime_budget = budget
            except Exception:
                # Non-IBM test doubles may be immutable. They remain offline
                # fixtures and do not constitute a live provider acceptance.
                continue

    def _record_usage(self, state: RunState) -> None:
        budget = self.runtime_budget
        if budget is not None:
            state.usage.llm_call_count = budget.calls
            state.usage.tool_call_count = budget.tool_calls
            # None means the provider did not return measured usage. Never
            # turn missing telemetry into a misleading measured zero.
            state.usage.total_tokens_used = budget.measured_tokens if budget.measured_tokens > 0 else None
        client = None
        for agent in (self.planner, self.reader, self.judge, self.synthesizer):
            candidate = getattr(agent, "_client", None) if agent is not None else None
            if candidate is not None and hasattr(candidate, "usage_records"):
                client = candidate
                break
        if client is not None:
            responses = list(client.usage_records)
            prompt_values = [r.input_token_count for r in responses]
            completion_values = [r.generated_token_count for r in responses]
            if responses and all(value is not None for value in prompt_values):
                state.usage.prompt_tokens = sum(prompt_values)
            if responses and all(value is not None for value in completion_values):
                state.usage.completion_tokens = sum(completion_values)

    def run_research(self, request: ResearchRequest) -> M5PipelineResult:
        state = RunState(request=request)
        trace = ResearchTrace()
        guard = guard_question(request.question)
        if self.config is not None and self.run_limit_tracker is None:
            from verilit.observability.usage import RunLimitTracker
            self.run_limit_tracker = RunLimitTracker(
                getattr(self.config, "max_runs_per_session", 3),
                getattr(self.config, "daily_run_cap", 20),
                db_path=getattr(self.config, "run_limit_db_path", ".verilit/run_limits.sqlite3"),
            )
        if not self.demo_mode and self.config is not None:
            from verilit.observability.usage import RuntimeBudget
            budget = RuntimeBudget(
                token_budget=getattr(self.config, "run_token_budget", 8000),
                model_call_cap=getattr(self.config, "model_call_cap", 12),
                stage_step_cap=getattr(self.config, "stage_step_cap", 20),
                elapsed_seconds=getattr(self.config, "elapsed_seconds", 300.0),
                tool_call_cap=getattr(self.config, "tool_call_cap", 6),
            )
            self._attach_runtime_budget(budget)
        if self.run_limit_tracker is not None and not self.run_limit_tracker.can_start():
            state.transition(RunStatus.ABORTED)
            from verilit.models import LiteratureBrief
            brief = LiteratureBrief(
                research_question=request.question,
                thematic_summary="No live research run was started.",
                overview="No live research run was started.",
                is_abstention=True,
                abstention_reason="QUOTA_LOW: session or daily run limit reached.",
                demo_mode=self.demo_mode,
            )
            return M5PipelineResult(
                brief, [], [], True,
                run_state=state,
                trace=trace,
                incidents=[],
            )
        if self.run_limit_tracker is not None:
            self.run_limit_tracker.record_run()
        reformulation_count = 0
        if not guard.allowed:
            state.transition(RunStatus.ABORTED)
            from verilit.models import LiteratureBrief
            brief = LiteratureBrief(
                research_question=request.question,
                thematic_summary="No verified evidence was available.",
                overview="No verified evidence was available.",
                is_abstention=True,
                abstention_reason=f"Input blocked: {guard.reason_code}.",
                demo_mode=self.demo_mode,
            )
            trace.record("input_guard", guard.reason_code or "blocked")
            return M5PipelineResult(brief, [], [], True)

        state.transition(RunStatus.PLANNING)
        plan = None
        if self.planner is not None:
            # The production Planner uses native Granite tool calling. If the
            # provider omits or malforms a tool call after its bounded retry,
            # fall back to the user's original question deterministically.
            # Test doubles/alternate planners without native tool calling may
            # continue to provide a validated SearchPlan through plan().
            native_tool_planner = getattr(self.planner, "plan_with_openalex_tool", None)
            if callable(native_tool_planner):
                try:
                    plan = native_tool_planner(request)
                    trace.record("planning", "native_tool_call")
                except Exception:
                    from verilit.models import SearchPlan, SearchQuery
                    plan = SearchPlan(queries=[SearchQuery(
                        query_text=request.question,
                        rationale="Deterministic fallback after no valid OpenAlex tool call.",
                    )])
                    trace.record("planning", "deterministic_tool_fallback")
            else:
                try:
                    plan = self.planner.plan(request)
                    trace.record("planning", "validated_plan")
                except Exception:
                    from verilit.models import SearchPlan, SearchQuery
                    plan = SearchPlan(queries=[SearchQuery(
                        query_text=request.question,
                        rationale="Deterministic fallback after planner validation failure.",
                    )])
                    trace.record("planning", "deterministic_plan_fallback")
        else:
            from verilit.models import SearchPlan, SearchQuery
            plan = SearchPlan(queries=[SearchQuery(
                query_text=request.question,
                rationale="Deterministic fallback because no Planner is configured.",
            )])
            trace.record("planning", "deterministic_no_planner_fallback")
        state.search_plan = plan

        state.transition(RunStatus.DISCOVERING)
        papers = []
        if self.discover_fn is not None:
            queries = [q.query_text for q in plan.queries] if plan is not None else [request.question]
            for query in queries[:3]:
                try:
                    if self.runtime_budget is not None:
                        self.runtime_budget.reserve_tool_call()
                    found = self.discover_fn(query, registry=self.registry)
                    papers.extend(found)
                except RuntimeBudgetExceeded:
                    state.add_warning("DISCOVERY_PARTIAL: external tool-call budget exhausted.")
                    trace.record("discovery", "tool_budget_exhausted")
                    break
                except Exception as exc:
                    state.add_warning(f"DISCOVERY_QUERY_FAILED:{type(exc).__name__}")
                    trace.record("discovery_query", "partial" if papers else "failed")
                    continue
            if len(papers) < 2 and reformulation_count == 0:
                reformulation_count = 1
                reformulated_query = f"{request.question} evidence study"
                try:
                    if self.runtime_budget is not None:
                        self.runtime_budget.reserve_tool_call()
                    found = self.discover_fn(reformulated_query, registry=self.registry)
                    papers.extend(found)
                except RuntimeBudgetExceeded:
                    state.add_warning("DISCOVERY_PARTIAL: reformulation skipped by tool-call budget.")
                    trace.record("coverage_reformulation", "tool_budget_exhausted")
                except Exception as exc:
                    state.add_warning(f"DISCOVERY_REFORMULATION_FAILED:{type(exc).__name__}")
                    trace.record("coverage_reformulation", "failed")
                trace.record("coverage_reformulation", "attempted")
        elif self.demo_mode:
            from verilit.tools.openalex import reconstruct_abstract
            papers = [
                paper for paper in getattr(self, "_demo_papers", [])
            ]
        trace.record("discovery", "completed")

        safe_papers = []
        for paper in papers:
            scan = scan_injection(paper.abstract)
            if scan.suspected:
                continue
            safe_papers.append(paper)
        state.papers = safe_papers
        state.usage.papers_retrieved = len(safe_papers)

        state.transition(RunStatus.READING)
        claims = []
        if self.reader is not None:
            try:
                if hasattr(self.reader, "read_papers"):
                    for paper_result in self.reader.read_papers(safe_papers[:6]):
                        claims.extend(paper_result.claims)
                elif hasattr(self.reader, "read_paper"):
                    for paper in safe_papers[:6]:
                        claims.extend(self.reader.read_paper(paper).claims)
            except Exception as exc:  # noqa: BLE001
                # A provider/budget failure yields a safe partial run and
                # subsequent abstention, never fabricated fixture claims.
                state.add_warning(f"Evidence Reader unavailable: {type(exc).__name__}.")
                trace.record("reading", f"aborted:{type(exc).__name__}")
                claims = []
        elif self.demo_mode:
            import json
            from pathlib import Path
            from verilit.models import Claim, EvidenceSpan
            demo = json.loads(
                (Path("tests") / "fixtures" / "granite" / "reader.json").read_text(encoding="utf-8")
            )
            for item in demo["claims"]:
                paper = safe_papers[0] if safe_papers else None
                if paper is None or paper.abstract is None:
                    continue
                quote = item["evidence_quote"]
                start = paper.abstract.find(quote)
                if start < 0:
                    continue
                claims.append(Claim(
                    claim_text=item["claim_text"],
                    source_paper_id=paper.openalex_id,
                    evidence_span=EvidenceSpan(
                        paper_openalex_id=paper.openalex_id,
                        span_text=quote,
                        char_start=start,
                        char_end=start + len(quote),
                    ),
                ))
        state.claims = claims
        state.usage.claims_extracted = len(claims)
        trace.record("reading", "completed")

        state.transition(RunStatus.VERIFYING)
        trace.record("verification", "started")
        seen_ids = set()
        for index, claim in enumerate(claims):
            if claim.claim_id is None:
                claim.claim_id = f"C{index + 1:04d}"
            if claim.claim_id in seen_ids:
                raise ValueError("Duplicate stable claim ID.")
            seen_ids.add(claim.claim_id)
        verification_results = self.verifier.verify_claims(claims)
        state.verification_results = verification_results
        state.usage.claims_verified = len(verification_results)
        for claim, result in zip(claims, verification_results):
            result.claim_id = claim.claim_id

        if self.judge is not None:
            semantic_assessments = self.judge.assess(claims, verification_results)
        else:
            from verilit.models import SemanticAssessment, SemanticSupport
            semantic_assessments = [
                SemanticAssessment(
                    claim_text=claim.claim_text,
                    claim_id=claim.claim_id,
                    support=SemanticSupport.NOT_ASSESSED,
                )
                for claim in claims
            ]
        state.semantic_assessments = semantic_assessments

        state.require_verification_before_synthesis()
        state.transition(RunStatus.SYNTHESIZING)
        approved = [
            claim for claim, result in zip(claims, verification_results)
            if result.outcome == "ACCEPTED"
        ]
        approved_results = [
            result for result in verification_results
            if result.outcome == "ACCEPTED"
        ]
        approved_assessments = [
            assessment for claim, result, assessment in zip(
                claims, verification_results, semantic_assessments
            )
            if result.outcome == "ACCEPTED"
        ]
        brief = self.synthesizer.synthesize(
            request.question,
            approved,
            approved_results,
            approved_assessments,
            self.registry,
        )
        final = self.final_validator.validate(
            brief,
            self.registry,
            {claim.claim_id for claim in approved},
            approved,
            rejected_claim_ids={
                claim.claim_id for claim, result in zip(claims, verification_results)
                if result.outcome != "ACCEPTED"
            },
            verification_results=verification_results,
        )
        if not final.valid:
            if hasattr(self.synthesizer, "synthesize"):
                revision = self.synthesizer.synthesize(
                    request.question,
                    approved,
                    approved_results,
                    approved_assessments,
                    self.registry,
                    revision_errors=final.errors,
                )
                revised_final = self.final_validator.validate(
                    revision,
                    self.registry,
                    {claim.claim_id for claim in approved},
                    approved,
                    rejected_claim_ids={
                        claim.claim_id for claim, result in zip(claims, verification_results)
                        if result.outcome != "ACCEPTED"
                    },
                    verification_results=verification_results,
                )
                if revised_final.valid:
                    final = revised_final
                    brief = revision
            if not final.valid:
                from verilit.verify.final import safe_abstention
                brief = safe_abstention(request.question, "Final report validation failed.")
        brief.demo_mode = self.demo_mode
        state.literature_brief = brief
        trace.record("final_validation", "valid" if final.valid else "abstained")
        state.transition(RunStatus.COMPLETE)
        self._record_usage(state)
        return M5PipelineResult(
            brief=brief,
            verification_results=verification_results,
            semantic_assessments=semantic_assessments,
            validated=final.valid,
            run_state=state,
            trace=trace,
            incidents=[],
        )

    execute = run_research

    def run_demo(self, question: str = "What does the deterministic demo show?") -> M5PipelineResult:
        import json
        from pathlib import Path
        from verilit.models import ResearchRequest
        from verilit.tools.openalex import _parse_work
        from verilit.models import SemanticAssessment, SemanticSupport

        class FixtureJudge:
            def assess(self, claims, verification_results):
                fixture = json.loads(
                    (Path("tests") / "fixtures" / "granite" / "judge.json").read_text(encoding="utf-8")
                )
                assessments = []
                for index, claim in enumerate(claims):
                    item = next(
                        (item for item in fixture.get("assessments", []) if item.get("id") == index),
                        None,
                    )
                    support = (
                        SemanticSupport(item["support"])
                        if item and item.get("support") in {s.value for s in SemanticSupport}
                        else SemanticSupport.NOT_ASSESSED
                    )
                    fragment = item.get("support_fragment") if item else None
                    assessments.append(SemanticAssessment(
                        claim_text=claim.claim_text,
                        claim_id=claim.claim_id,
                        support=support,
                        support_fragment=fragment,
                        reason=item.get("reason") if item else None,
                    ))
                return assessments

        fixture_dir = Path("tests") / "fixtures"
        openalex = json.loads(
            (fixture_dir / "openalex" / "demo_results.json").read_text(encoding="utf-8")
        )
        papers = [
            paper for work in openalex["results"]
            if (paper := _parse_work(work)) is not None
        ]
        self._demo_papers = papers
        for paper in papers:
            self.registry.register(paper)
        self.demo_mode = True
        self.judge = FixtureJudge()
        result = self.run_research(ResearchRequest(question=question))
        result.brief.demo_mode = True
        return result

    def run_m5(
        self,
        research_question: str,
        claims: list[Claim],
    ) -> M5PipelineResult:
        seen_claim_ids: set[str | int] = set()
        for index, claim in enumerate(claims):
            if claim.claim_id is None:
                claim.claim_id = f"C{index + 1:04d}"
            if claim.claim_id in seen_claim_ids:
                raise ValueError("Duplicate stable claim ID.")
            seen_claim_ids.add(claim.claim_id)

        verification_results = self.verifier.verify_claims(claims)
        for claim, result in zip(claims, verification_results):
            result.claim_id = claim.claim_id
        if self.judge is not None:
            semantic_assessments = self.judge.assess(claims, verification_results)
        else:
            from verilit.models import SemanticAssessment, SemanticSupport

            semantic_assessments = [
                SemanticAssessment(
                    claim_text=claim.claim_text,
                    support=SemanticSupport.NOT_ASSESSED,
                    judge_note="Semantic Judge is unavailable.",
                )
                for claim in claims
            ]

        approved_claims = [
            claim
            for claim, result in zip(claims, verification_results)
            if result.outcome == "ACCEPTED"
        ]
        # Verification results supplied to synthesis must align with the
        # approved_claims list used to define claim IDs.
        approved_results = [
            result
            for result in verification_results
            if result.outcome == "ACCEPTED"
        ]
        approved_assessments = [
            assessment
            for claim, result, assessment in zip(claims, verification_results, semantic_assessments)
            if result.outcome == "ACCEPTED"
        ]
        brief = self.synthesizer.synthesize(
            research_question,
            approved_claims,
            approved_results,
            approved_assessments,
            self.registry,
        )
        approved_ids = {
            claim.claim_id if claim.claim_id is not None else index
            for index, claim in enumerate(approved_claims)
        }
        rejected_ids = {
            claim.claim_id if claim.claim_id is not None else index
            for index, (claim, result) in enumerate(zip(claims, verification_results))
            if result.outcome != "ACCEPTED"
        }
        final = self.final_validator.validate(
            brief,
            self.registry,
            approved_ids,
            approved_claims,
            rejected_claim_ids=rejected_ids,
            verification_results=verification_results,
        )
        if not final.valid:
            from verilit.models import LiteratureBrief

            brief = LiteratureBrief(
                research_question=research_question,
                thematic_summary="No verified evidence was available.",
                is_abstention=True,
                abstention_reason="Final report validation failed.",
                approved_claim_count=0,
                total_candidate_count=len(claims),
            )
        return M5PipelineResult(
            brief=brief,
            verification_results=verification_results,
            semantic_assessments=semantic_assessments,
            validated=final.valid,
        )


VeriLitOrchestrator = Orchestrator
