# VeriLit Offline Fixture Smoke Evaluation

- Evaluation version: `m7-v2`
- Mode: `OFFLINE_DEMO_FIXTURE_SMOKE`
- Prepared question catalogue: 10 (not scored)
- Fixture executions: 1 deterministic demo case
- Final validator fixture result: PASS
- Accepted claims: 1
- Rejected/flagged claims: 0
- Injection scanner fixture detection: True
- Local fixture elapsed time: 231.22 ms (not model latency)

## Unknown / Not Evaluated

- Plain Granite baseline: not run
- Live Granite-vs-VeriLit comparison: not run
- Human claim-support precision: unknown
- Judge agreement: unknown
- Gold evidence recall and Precision@5: unknown
- Fabricated citation and invalid reference rates: not gold-scored
- End-to-end injection resistance: not evaluated
- Live model latency and measured tokens: unknown

## Limitations

- One deterministic fixture case was replayed; this is not a ten-question model evaluation.
- The ten-question catalogue is prepared but no live Granite baseline or VeriLit run was executed.
- Citation accuracy, gold recall, Precision@5, latency percentiles, and token usage remain unknown.
- The injection result measures the scanner against one fixture, not end-to-end agent resistance.
- No human claim-support review has been completed.
