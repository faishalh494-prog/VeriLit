# docs/SECURITY.md — VeriLit Security Model

> Implemented controls reflect offline test coverage; live controls remain subject to live acceptance.

---

## Threat Model (Summary)

| Threat | Mitigation |
|---|---|
| Prompt injection via user input | `verilit/security/injection.py` |
| Out-of-scope queries | `verilit/security/guards.py` |
| Credential exposure in logs/reports | `verilit/security/redact.py` |
| Fabricated citations | Deterministic verifier (`verilit/verify/`) |
| Unchecked model output | Structured output schemas + verifier gate |
| Retrieved abstract prompt injection | Reusable heuristic scanner excludes suspected abstracts |
| Malformed question or off-topic input | Question guard with fixed reason codes and safe hash diagnostics |
| Unknown source markers | Trusted SourceRegistry resolution only |
| Report sentence mixing | Sentence-level grounding and rejected-claim shingle checks |
| OpenAlex host/key misuse | Allowed host list, Authorization header, strict response parsing |
| Untrusted demo/source text | Streamlit escaping, text/code display and no executable HTML injection |
| Credential leakage | Environment/Streamlit Secrets, redaction helpers and production secret scanning |

## Credential Handling

- All credentials in environment variables only.
- `.env` excluded from source control via `.gitignore`.
- IAM tokens are short-lived and cached in memory only.
- Never log API keys, tokens, or project IDs.

## Verifier Independence

The `verilit/verify/` package is the last line of defence against ungrounded claims.
It must remain free of LLM calls and network calls at all times.

---

## Verification boundaries and limitations

- The source-text scanner is heuristic; it is one control, not a guarantee against every prompt-injection technique.
- Model output is untrusted until source/claim/schema checks pass.
- The final validator checks factual narrative fields against accepted claims and source provenance; it does not establish the truth of the underlying publication.
- Live IBM/OpenAlex behavior and a third-party penetration test have not been verified in this package.
- Never publish `.env`, IAM tokens, provider payloads containing secrets, or private user research content.
