## Summary

<!-- Concise summary of what this PR changes and why. -->

## Verification Tier

- [ ] **Verified in Source** (static inspection / config review)
- [ ] **Verified by Test (In-Process HTTP / Pytest)** — `python3 -m pytest -v`
- [ ] **Verified Live** (explicitly authorized target run with timestamped evidence)

## Local Checks Executed

- [ ] `python3 -m pytest -v`
- [ ] `python3 scripts/verify_integration_flow.py`
- [ ] `python3 scripts/security_scan.py`

## Standalone CLO Checklist

- [ ] Zero imports from BIQOS or external repository internals inside `clo/`
- [ ] Preserves HTTP API contract (`trace_id`, `X-Trace-ID`, `evidence_passages`, Rule 5 refusal)
- [ ] Preserves config (`clo/config.py`) and version consistency (`clo/__init__.py`)
- [ ] Zero secrets, `.env` files, or private keys staged
