# VeriLit Deployment Readiness

## Streamlit Community Cloud

Deployment readiness is prepared, but no public deployment was performed.

### Required repository settings

- Entry point: `app.py`
- Requirements: `requirements.txt`
- Python: compatible with the pinned project dependencies
- Secrets: use Streamlit Secrets for IBM variables only in authorized live mode
- Branch: `release/verilit-a`

### Demo mode

Set `DEMO_MODE=true` in deployment configuration. This path uses committed fixtures and makes no
live IBM or OpenAlex calls.

### Live mode

Live mode requires:

- `WATSONX_API_KEY`
- `WATSONX_PROJECT_ID`
- `WATSONX_URL`
- `WATSONX_MODEL_ID`
- `WATSONX_API_VERSION`
- Optional `OPENALEX_API_KEY`

Do not commit secret values. Live deployment should remain disabled until credentials and quota
authorization are confirmed.

## Verification

Local startup:

```powershell
$env:DEMO_MODE="true"
python -m streamlit run app.py --server.headless true --server.port 8501
```

Remaining user action:

1. Create the Streamlit application in an authorized account.
2. Configure secrets.
3. Deploy this branch.
4. Verify the public URL and DEMO_MODE journey.
