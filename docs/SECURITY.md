# docs/SECURITY.md — VeriLit Security Model

> Implementation details to be completed during M1.

---

## Threat Model (Summary)

| Threat | Mitigation |
|---|---|
| Prompt injection via user input | `verilit/security/injection.py` |
| Out-of-scope queries | `verilit/security/guards.py` |
| Credential exposure in logs/reports | `verilit/security/redact.py` |
| Fabricated citations | Deterministic verifier (`verilit/verify/`) |
| Unchecked model output | Structured output schemas + verifier gate |

## Credential Handling

- All credentials in environment variables only.
- `.env` excluded from source control via `.gitignore`.
- IAM tokens are short-lived and cached in memory only.
- Never log API keys, tokens, or project IDs.

## Verifier Independence

The `verilit/verify/` package is the last line of defence against ungrounded claims.
It must remain free of LLM calls and network calls at all times.

---

_Full security specification to be completed during M1._
