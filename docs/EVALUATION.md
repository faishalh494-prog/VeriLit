# docs/EVALUATION.md — VeriLit Evaluation Design

> Implementation details to be completed during evaluation milestone.

---

## Evaluation Objectives

- Measure verifier accuracy (true positive / false positive / abstain rates).
- Measure claim-to-evidence alignment quality.
- Measure end-to-end pipeline correctness on known test cases.
- Detect regressions across model updates or prompt changes.

## Evaluation Assets

- `eval/` — evaluation scripts and harness (to be implemented).
- `results/` — evaluation run outputs (tracked but not committed).
- `tests/fixtures/poisoned/` — adversarial and edge-case inputs for verifier stress testing.

---

## Implemented Offline Evaluation

Run:

```powershell
python -m eval.evaluate
```

The runner uses only committed fixtures and deterministic local processing. It does not call
IBM watsonx.ai or OpenAlex. Unknown human-support and live-baseline metrics remain unknown.

Outputs:

- `eval/questions.json` — versioned evaluation questions
- `eval/human_review_template.csv` — accepted-claim review template awaiting human review
- `results/evaluation.json` — machine-readable offline metrics
- `results/evaluation.md` — reproducible evaluation summary
