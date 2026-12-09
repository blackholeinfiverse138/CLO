# Contributing to `CLO`

`CLO` (`blackholeinfiverse138/CLO`) is the standalone Chief Legal Officer Agent service and Python package (`bhiv-clo`).

---

## 1. Architectural Invariants

1. **Zero BIQOS Internal Coupling:** Do not import from `BHIV-BIQOS`, `app/`, `01-source-data/`, or any sibling repository internals. External systems consume CLO solely over its documented HTTP API.
2. **Evidence-First Reasoning (Rule 5):** Never allow unevidenced queries to return synthetic conclusions (`conclusion` must remain `None`, `evidence_status="INSUFFICIENT_EVIDENCE"`, `human_review_required=True`).
3. **No Silent Canon Creation:** Statutory schemas and MDU provenance structures must align with written supervisory proposals (`docs/clo/PROPOSAL_TO_MDU_LEGAL_SCHEMA.md` & `docs/clo/MDU_PILOT_TEST_WRITE_PLAN.md`).
4. **Trace Continuity:** Preserve `trace_id`, `X-Trace-ID`, `tantra_execution_id`, and `mdu_provenance_event_ids` across every API hop.

---

## 2. Branching & Pull Requests

- Keep `main` clean and protected; work on feature/fix/docs branches and open Pull Requests against `main`.
- Use Conventional Commits (`feat(clo): ...`, `fix(api): ...`, `docs(mdu): ...`, `test(clo): ...`).

---

## 3. Local Verification Before Opening a PR

```bash
pip install --no-deps -r requirements-clo.lock
python3 -m pytest -v
python3 -c "import clo.runtime.api, clo.client; print('OK')"
python3 scripts/security_scan.py
```
