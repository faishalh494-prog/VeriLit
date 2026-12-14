"""Custom M5 verification-and-synthesis pipeline coordinator."""

from dataclasses import dataclass
from typing import Optional

from verilit.agents.judge import SemanticJudge
from verilit.agents.synthesizer import GroundedSynthesizer
from verilit.models import Claim, LiteratureBrief
from verilit.verify.claim_verifier import DeterministicVerifier
from verilit.verify.final import FinalReportValidator
from verilit.verify.identity import SourceRegistry


@dataclass
class M5PipelineResult:
    brief: LiteratureBrief
    verification_results: list
    semantic_assessments: list
    validated: bool


class Orchestrator:
    def __init__(
        self,
        registry: SourceRegistry,
        *,
        verifier: Optional[DeterministicVerifier] = None,
        judge: Optional[SemanticJudge] = None,
        synthesizer: Optional[GroundedSynthesizer] = None,
        final_validator: Optional[FinalReportValidator] = None,
    ) -> None:
        self.registry = registry
        self.verifier = verifier or DeterministicVerifier(registry)
        self.judge = judge
        self.synthesizer = synthesizer or GroundedSynthesizer()
        self.final_validator = final_validator or FinalReportValidator()

    def run_m5(
        self,
        research_question: str,
        claims: list[Claim],
    ) -> M5PipelineResult:
        verification_results = self.verifier.verify_claims(claims)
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
        approved_ids = set(range(len(approved_claims)))
        rejected_ids = {
            index
            for index, result in enumerate(verification_results)
            if result.outcome != "ACCEPTED"
        }
        final = self.final_validator.validate(
            brief,
            self.registry,
            approved_ids,
            approved_claims,
            rejected_claim_ids=rejected_ids,
            verification_results=approved_results,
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
