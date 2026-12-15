# Internship Learning Applied to VeriLit

This document maps the user's recorded AICTE × Edunet Foundation × IBM SkillsBuild learning to concrete VeriLit engineering decisions. The impact levels below describe the design and implementation contribution; they are **not measured performance improvements**.

Programme context: *IBM SkillsBuild University Engagements Internship on AI and IBM Bob*, delivered virtually from 13 November to 11 December 2026.

| Completed learning / credential | Recorded completion evidence | Where the learning is applied in VeriLit | Engineering impact | Impact level and limits |
|---|---|---|---|---|
| Getting Started with Artificial Intelligence (Credly badge) | Badge recorded as earned; exact issue date not present in the supplied project archive | Role separation between Planner, Reader, Judge and Synthesizer; schema-constrained outputs; human/advisory model role kept separate from deterministic verification | Reduces ambiguity about which component proposes, assesses, verifies and writes. Model output cannot become accepted evidence solely because the model says it is supported. | **High design impact** on trust boundaries and AI workflow structure. No numerical accuracy gain is claimed. |
| Troubleshoot Your Code Using IBM Bob (IBM SkillsBuild lab) | Completed 22 November 2026; 30 minutes | Debugging workflow used in the remediation approach: reproduce a failure, isolate the responsible module, patch the smallest relevant surface, and add a regression test. Applied to final-report validation, orchestration fallback and budget enforcement. | Makes defects easier to reproduce and prevents a fix from being accepted without a regression check. | **Medium implementation-process impact**. This records use of troubleshooting learning; it does not claim that the complete application was built or visually orchestrated inside IBM Bob. |
| Level Up Cybersecurity with Generative AI (IBM SkillsBuild lab) | Completed 30 November 2026; 1 hour 30 minutes | Untrusted research abstracts are scanned as data, not instructions; agent permissions are restricted; model-generated claims pass deterministic checks; unsafe or unsupported outputs lead to rejection or abstention. | Improves the application's threat model for prompt injection in retrieved research content and strengthens separation between source text and system instructions. | **High security-design impact**. The scanner is a heuristic control, not a guarantee against every attack. |
| Getting Started with Cybersecurity (Credly badge) | Credly-verified badge issued 30 November 2026 | `.env.example` rather than committed credentials; `.env` excluded; redacted errors/logs; API keys sent in authorization headers; OpenAlex host allowlist; and sanitized CSV/JSON audit exports that retain source hashes and offsets without exporting raw abstracts or credential material. | Reduces the chance that provider credentials or sensitive request content leak through source control, logs, URLs or reports, while making report provenance inspectable without disclosing source payloads. | **High security-design impact**. No claim of a formal penetration test or third-party security certification. |

## How the learning changes the project

The internship learning is reflected at the engineering level rather than being added as a decorative feature. AI fundamentals inform role boundaries and structured outputs; IBM Bob troubleshooting informs the reproduce-isolate-regression workflow; Generative AI cybersecurity informs prompt-injection and untrusted-input controls; foundational cybersecurity informs credential and logging safeguards.

## Evidence and attribution limits

- The project archive contains source code and the historical `docs/BOB_LOG.md`, but it does not contain a genuine screenshot of a VeriLit workflow inside the IBM Bob workspace.
- The archive does not contain the user's actual Credly badge image files or IBM Bob certificate image. The presentation therefore uses clearly labelled editable placeholders for those images.
- The supplied submission template contains example images/certificates from other identities/projects. Those examples are not used as the user's evidence.
- Learning-to-code mappings are an engineering interpretation of the named lab/badge topics. They should not be presented as official IBM endorsements of VeriLit.
