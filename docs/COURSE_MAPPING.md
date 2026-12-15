# Internship Course-to-Project Mapping

This file maps the user's recorded AICTE × Edunet Foundation × IBM SkillsBuild internship learning to concrete VeriLit design and engineering work. Impact labels are qualitative design/process assessments, not measured performance improvements. See [`INTERNSHIP_LEARNING_IMPACT.md`](INTERNSHIP_LEARNING_IMPACT.md) for detail and evidence limits.

| Internship learning | Where used in VeriLit | Why it matters | Impact
|---|---|---|---|
| Getting Started with Artificial Intelligence (Credly badge) | Planner/Reader/Judge/Synthesizer separation; structured model responses; deterministic verifier boundary | Makes each AI role explicit and prevents a model's own confidence from substituting for evidence validation. | High design impact |
| Troubleshoot Your Code Using IBM Bob (lab, 22 Nov 2026, 30 min) | Reproduce-isolate-fix-regression workflow applied to final validator, orchestration fallback and runtime limits | Encourages defects to be fixed with a repeatable regression test rather than a one-off code change. | Medium process impact |
| Level Up Cybersecurity with Generative AI (lab, 30 Nov 2026, 1h30) | Untrusted-abstract scanning, prompt-injection handling, constrained agent/tool boundaries and final output validation | Reduces exposure to malicious instructions inside retrieved research data. | High security-design impact |
| Getting Started with Cybersecurity (Credly badge, issued 30 Nov 2026) | `.env.example`, secret exclusion, redacted logs, authorization headers, host allowlist and sanitized exports | Improves credential hygiene and reduces accidental data exposure. | High security-design impact |

## Attribution boundary

The mapping describes how the learning informed the design; it does not assert that IBM or Edunet officially certified the VeriLit implementation. `docs/BOB_LOG.md` records partial Bob-related engineering work, but the supplied project archive contains no genuine VeriLit IBM Bob workspace screenshots proving that the entire runtime workflow was designed or orchestrated inside IBM Bob.


## Additional applied learning outcome

The cybersecurity learning is also reflected in the CSV Evidence Ledger and sanitized JSON Run Audit Manifest: provenance is exportable through stable IDs, abstract hashes and exact offsets while raw abstracts and credential material are excluded. This improves reviewability and reduces unnecessary sensitive-data exposure; it is a design-level impact, not a measured security guarantee.
