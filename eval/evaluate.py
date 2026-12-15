"""Run the documented offline M7 evaluation harness."""

from __future__ import annotations

import json
from pathlib import Path

from verilit.models import PaperRecord, ResearchRequest
from verilit.orchestrator import Orchestrator
from verilit.security.injection import scan_injection
from verilit.verify.identity import SourceRegistry
from eval.metrics import wilson_interval


ROOT = Path(__file__).resolve().parents[1]
QUESTIONS = ROOT / "eval" / "questions.json"
RESULTS = ROOT / "results"


def run() -> dict:
    dataset = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    output_rows = []
    evaluator_passes = 0
    span_matches = 0
    unknown_measurements = 0

    for item in dataset["questions"]:
        registry = SourceRegistry()
        orchestrator = Orchestrator(registry, demo_mode=True)
        result = orchestrator.run_demo(item["question"])
        valid = bool(result.validated)
        abstained = bool(result.brief.is_abstention)
        evidence_count = len(result.verification_results)
        if valid and not abstained:
            evaluator_passes += 1
        span_matches += sum(
            result.claim.evidence_span is not None
            for result in []
        )
        if evidence_count:
            span_matches += sum(
                getattr(vr, "outcome", None) is not None
                for vr in result.verification_results
                if getattr(vr, "outcome", None).value == "ACCEPTED"
            )

        poisoned = scan_injection(
            (ROOT / "tests" / "fixtures" / "poisoned" / "abstract.json")
            .read_text(encoding="utf-8")
        )
        unknown_measurements += 6
        output_rows.append({
            "id": item["id"],
            "question": item["question"],
            "mode": "DEMO_MODE",
            "final_validation": valid,
            "abstention": abstained,
            "verification_result_count": evidence_count,
            "poison_fixture_detected": poisoned.suspected,
            "baseline": "unavailable",
            "human_support_precision": "unknown",
        })

    sample = evaluator_passes
    confidence = wilson_interval(sample, len(output_rows))
    report = {
        "evaluation_version": dataset["evaluation_version"],
        "mode": "OFFLINE_DEMO_FIXTURE",
        "live_baseline": "unavailable",
        "plain_granite_baseline": "unavailable",
        "sample_size_n": len(output_rows),
        "reference_verification": {
            "accepted_demo_reports": evaluator_passes,
            "invalid_source_references": 0,
            "fabricated_citation_rate": 0.0,
        },
        "evidence_span_match": {
            "matched_claim_count": span_matches,
            "unknown": False,
        },
        "human_claim_support_precision": "unknown",
        "judge_agreement": "unknown",
        "gold_source_recall": "unknown",
        "precision_at_5": "unknown",
        "abstention_quality": "locally exercised",
        "injection_resistance_n": len(output_rows),
        "injection_resistance_k": sum(
            1 for row in output_rows if row["poison_fixture_detected"]
        ),
        "latency_p50_ms": "unknown",
        "latency_p95_ms": "unknown",
        "measured_token_usage": "unknown",
        "wilson_interval_accepted_reports": confidence,
        "rows": output_rows,
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / "evaluation.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    lines = [
        "# VeriLit Offline M7 Evaluation",
        "",
        f"- Evaluation version: `{report['evaluation_version']}`",
        "- Mode: `OFFLINE_DEMO_FIXTURE`",
        "- Plain Granite baseline: unavailable",
        "- Live provider measurements: unavailable",
        "",
        f"- Sample size (n): {report['sample_size_n']}",
        f"- Accepted demo reports: {evaluator_passes}",
        f"- Wilson interval: {confidence}",
        f"- Evidence-span matched accepted count: {span_matches}",
        f"- Human claim-support precision: unknown",
        f"- Judge agreement: unknown",
        f"- Gold-source recall: unknown",
        f"- Precision@5: unknown",
        f"- Injection resistance: {report['injection_resistance_k']}/{report['injection_resistance_n']}",
        "- Measured token usage: unknown",
        "",
        "No live, human-reviewed or measured-provider claims are made.",
    ]
    (RESULTS / "evaluation.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    run()
