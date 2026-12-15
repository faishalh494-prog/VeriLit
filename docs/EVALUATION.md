# VeriLit Evaluation Design and Current Evidence

## Evaluation intent

The evaluation programme is designed to measure evidence grounding, source-reference integrity, abstention, prompt-injection resistance, latency and model usage. These measurements require distinct live model outputs, gold annotations or human review. They must not be inferred from a fixture replay.

## Versioned assets

- `eval/questions.json` — ten-question catalogue (`m7-v2`), prepared but not scored.
- `eval/evaluate.py` — one deterministic DEMO_MODE fixture smoke execution.
- `eval/metrics.py` — metric functions such as Wilson intervals, to be applied when the required labels and observations exist.
- `eval/human_review_template.csv` — blank claim-support adjudication worksheet.
- `results/evaluation.json` — machine-readable current result.
- `results/evaluation.md` — human-readable current result.

## Reproduce the current offline smoke check

```powershell
python -m eval.evaluate
```

The current runner executes **one** deterministic fixture case. It does not replay one fixture against ten different questions and does not score the ten-question catalogue. The reported elapsed time is local fixture execution time, not model latency.

## Current evidence status

| Evaluation item | Current status |
|---|---|
| Deterministic final-validator fixture run | One smoke case passed |
| Ten-question catalogue | Prepared; not evaluated |
| Plain Granite baseline | Not run |
| Live Granite vs VeriLit comparison | Not run |
| Fabricated citation rate | Unknown; no gold-scored corpus |
| Invalid source-reference rate | Unknown; no gold-scored corpus |
| Human claim-support precision / Wilson interval | Unknown; human review pending |
| Judge agreement | Unknown; no human labels |
| Gold evidence recall / Precision@5 | Unknown; no gold labels |
| End-to-end injection resistance | Not evaluated; one scanner fixture is detected |
| Live latency p50/p95 and measured tokens | Unknown; no live calls |

## Evaluation integrity rules

- Keep fixture, live-model and human-reviewed outputs in separate datasets.
- Never report missing metrics as zero.
- Never label a scanner unit test as end-to-end adversarial resistance.
- Never claim an evaluation improvement without comparable inputs and sufficient evidence.
- Preserve model ID, prompt/config version, timestamp, raw output, usage and errors for each authorized live evaluation.
- Do not fabricate reference sources or human annotations.

The current outputs are a reproducible offline smoke check, not evidence of statistical performance or live model quality.
