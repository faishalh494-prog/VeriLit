# VeriLit — Final Packaging Review

**Date:** 15 December 2026

## What was improved

- Strengthened final report validation across narrative sections, evidence statements, source IDs, abstract spans, offsets, numeric/entity support and rejected-claim leakage.
- Connected the real LIVE_MODE assembly path to the Planner, Evidence Reader, advisory Judge, Synthesizer, IBM Granite client and OpenAlex discovery. Live provider acceptance remains unverified.
- Enforced per-run model, token-reservation, step, elapsed-time and external-tool budgets.
- Added an atomic SQLite-backed UTC daily run cap shared by app sessions on the same filesystem; it is not a distributed multi-instance quota service.
- Added deterministic fallback for absent/invalid native tool calls and partial-result warnings when OpenAlex discovery fails after earlier sources have been retrieved.
- Added an exportable CSV Evidence Ledger and a sanitized JSON Run Audit Manifest. These retain source IDs, hashes, exact evidence quotes/offsets, verification results and sanitized run details without exporting raw abstracts or credential material.
- Reworked the evaluation runner to state the truth: one deterministic fixture smoke run, not a ten-question model evaluation. Unknown live and human metrics are not filled with fake values.
- Documented how the internship's AI, IBM Bob troubleshooting, Generative AI cybersecurity and cybersecurity learning informed concrete design and engineering practices, including qualitative impact levels.

## Local verification

- 300 non-UI unit tests passed.
- 11 integration tests passed.
- Python compileall passed.
- CRLF-aware Git whitespace check passed.
- M7 offline smoke runner completed one deterministic fixture case.
- The PowerPoint was reopened and exported through LibreOffice to a 22-page PDF preview.
- The deck contains 22 slides and 368 editable text shapes; it is not flattened into slide images.
- The one-page problem statement PDF was rendered and visually checked.

## Not verified in this environment

- Streamlit UI/AppTest/browser tests, because Streamlit was unavailable and package installation could not reach the package index.
- Live IBM Granite model discovery, native tool-call behavior or end-to-end research run.
- Live OpenAlex Bearer authentication.
- Human claim-support review or matched Granite baseline evaluation.
- Streamlit Cloud deployment and public URL.
- Current public access to the GitHub URL.
- Separate official programme rubric / full technical eligibility rules; only the uploaded submission template was available.

## Student evidence still required in the presentation

- Passport photograph, email and mobile/WhatsApp details.
- Genuine VeriLit IBM Bob workspace screenshots, if required by the programme.
- Actual Credly badge images/URLs.
- Actual IBM Bob / SkillsBuild certificate image, if issued.

The unrelated sample Bob screenshots and certificate belonging to another identity/project from the original template were removed. Editable placeholders remain. Do not submit this deck without filling the personal details and any mandatory evidence that applies.
