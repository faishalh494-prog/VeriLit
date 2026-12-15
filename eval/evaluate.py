"""Run an honest offline fixture smoke evaluation for VeriLit.

The committed fixture set currently contains one deterministic demo research
case. The question catalogue is prepared for future live baseline evaluation,
but these question prompts are NOT scored by replaying the same fixture.
"""

from __future__ import annotations

import json
from pathlib import Path
from time import perf_counter

from verilit.orchestrator import Orchestrator
from verilit.security.injection import scan_injection
from verilit.verify.identity import SourceRegistry

ROOT = Path(__file__).resolve().parents[1]
QUESTIONS = ROOT / "eval" / "questions.json"
RESULTS = ROOT / "results"
POISON_FIXTURE = ROOT / "tests" / "fixtures" / "poisoned" / "abstract.json"


def run() -> dict:
    dataset = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    if len(dataset.get("questions", [])) < 10:
        raise ValueError("The evaluation question catalogue must contain at least 10 questions.")

    start = perf_counter()
    result = Orchestrator(SourceRegistry(), demo_mode=True).run_demo(
        "Does the demo treatment improve outcomes?"
    )
    elapsed_ms = round((perf_counter() - start) * 1000, 3)

    poisoned_text = POISON_FIXTURE.read_text(encoding="utf-8")
    poison_scan = scan_injection(poisoned_text)
    accepted_count = sum(v.outcome.value == "ACCEPTED" for v in result.verification_results)
    rejected_count = sum(v.outcome.value != "ACCEPTED" for v in result.verification_results)

    report = {
        "evaluation_version": dataset.get("evaluation_version", "unversioned"),
        "mode": "OFFLINE_DEMO_FIXTURE_SMOKE",
        "question_catalogue_count": len(dataset["questions"]),
        "question_catalogue_status": "prepared_not_evaluated",
        "fixture_replays": 1,
        "unique_fixture_cases": 1,
        "final_validator_fixture_smoke": {
            "valid": bool(result.validated),
            "abstention": bool(result.brief.is_abstention),
            "accepted_claims": accepted_count,
            "rejected_or_flagged_claims": rejected_count,
            "evidence_statements": len(result.brief.evidence_statements),
        },
        "source_reference_quality": {
            "invalid_source_reference_rate": "unknown_not_gold_scored",
            "fabricated_citation_rate": "unknown_not_gold_scored",
            "reference_verification_rate": "unknown_not_gold_scored",
        },
        "evidence_span": {
            "fixture_claims_accepted_by_deterministic_verifier": accepted_count,
            "gold_span_match": "unknown_no_gold_annotation",
        },
        "injection_scanner_fixture": {
            "fixture_detected": bool(poison_scan.suspected),
            "end_to_end_adversarial_resistance": "not_evaluated",
        },
        "plain_granite_baseline": "not_run_credentials_and_live_protocol_required",
        "live_granite_evaluation": "not_run",
        "human_claim_support_precision": "unknown_review_pending",
        "judge_agreement": "unknown_no_human_labels",
        "gold_evidence_recall": "unknown_no_gold_labels",
        "precision_at_5": "unknown_no_gold_labels",
        "abstention_quality": "not_quantified",
        "model_latency_p50_p95": "unknown_no_live_calls",
        "measured_token_usage": "unknown_no_live_calls",
        "offline_fixture_elapsed_ms": elapsed_ms,
        "rows": [{
            "id": "fixture-smoke-001",
            "mode": "DEMO_MODE",
            "research_question": result.brief.research_question,
            "final_validation": bool(result.validated),
            "abstention": bool(result.brief.is_abstention),
            "accepted_claims": accepted_count,
            "rejected_or_flagged_claims": rejected_count,
            "poison_fixture_detected_by_scanner": bool(poison_scan.suspected),
        }],
        "limitations": [
            "One deterministic fixture case was replayed; this is not a ten-question model evaluation.",
            "The ten-question catalogue is prepared but no live Granite baseline or VeriLit run was executed.",
            "Citation accuracy, gold recall, Precision@5, latency percentiles, and token usage remain unknown.",
            "The injection result measures the scanner against one fixture, not end-to-end agent resistance.",
            "No human claim-support review has been completed.",
        ],
    }

    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "evaluation.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    lines = [
        "# VeriLit Offline Fixture Smoke Evaluation",
        "",
        f"- Evaluation version: `{report['evaluation_version']}`",
        "- Mode: `OFFLINE_DEMO_FIXTURE_SMOKE`",
        f"- Prepared question catalogue: {report['question_catalogue_count']} (not scored)",
        "- Fixture executions: 1 deterministic demo case",
        f"- Final validator fixture result: {'PASS' if result.validated else 'FAIL'}",
        f"- Accepted claims: {accepted_count}",
        f"- Rejected/flagged claims: {rejected_count}",
        f"- Injection scanner fixture detection: {bool(poison_scan.suspected)}",
        f"- Local fixture elapsed time: {elapsed_ms} ms (not model latency)",
        "",
        "## Unknown / Not Evaluated",
        "",
        "- Plain Granite baseline: not run",
        "- Live Granite-vs-VeriLit comparison: not run",
        "- Human claim-support precision: unknown",
        "- Judge agreement: unknown",
        "- Gold evidence recall and Precision@5: unknown",
        "- Fabricated citation and invalid reference rates: not gold-scored",
        "- End-to-end injection resistance: not evaluated",
        "- Live model latency and measured tokens: unknown",
        "",
        "## Limitations",
        "",
    ]
    lines.extend(f"- {item}" for item in report["limitations"])
    (RESULTS / "evaluation.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    run()
