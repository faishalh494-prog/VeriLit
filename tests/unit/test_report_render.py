import csv
import io
import json

from verilit.orchestrator import Orchestrator
from verilit.report.render import render_audit_manifest, render_evidence_ledger_csv
from verilit.verify.identity import SourceRegistry


def demo_result():
    registry = SourceRegistry()
    result = Orchestrator(registry, demo_mode=True).run_demo(
        "Does the demo treatment improve outcomes?"
    )
    return result, registry


def test_evidence_ledger_contains_claim_span_and_outcome_without_abstract():
    result, registry = demo_result()
    rows = list(csv.DictReader(io.StringIO(render_evidence_ledger_csv(result, registry))))
    assert len(rows) == 1
    row = rows[0]
    assert row["claim_id"] == "C0001"
    assert row["deterministic_outcome"] == "ACCEPTED"
    assert row["char_start"] == "0"
    assert row["char_end_exclusive"] == "48"
    assert "abstract" not in row


def test_audit_manifest_is_sanitized_and_marks_demo_mode():
    result, registry = demo_result()
    manifest = json.loads(render_audit_manifest(result, registry))
    assert manifest["mode"] == "DEMO_MODE"
    assert manifest["source_count"] == 1
    assert manifest["accepted_claim_count"] == 1
    assert manifest["raw_abstracts_included"] is False
    assert manifest["credential_material_included"] is False
    assert len(manifest["sources"][0]["abstract_sha256"]) == 64
