# CLO — Standalone Chief Legal Officer Agent

**Standalone Repository:** [`https://github.com/blackholeinfiverse138/CLO`](https://github.com/blackholeinfiverse138/CLO)  
**Package Name:** `bhiv-clo`  
**Version:** `1.0.0-p0` (`clo.__version__`)  
**Build Owner:** Ansh  
**Programme Supervisor / MDU Authority:** Nupur Gavane  

---

## 1. Purpose & Standalone Boundary

`CLO` is an independent service and Python package providing **evidence-first Indian statutory legal retrieval, temporal (`as_of_date`) supersession resolution, and governed execution trace propagation** for the BHIV ecosystem.

Extracted from `BHIV-BIQOS` as a standalone entity:
1. **Zero Internal Coupling:** The `clo` package has zero imports from BIQOS internals (`app/`, `01-source-data/`, or frontend/monorepo modules).
2. **HTTP API Boundary Only:** External systems—including `BHIV-BIQOS`, Executive Control Center (ECC), and TANTRA orchestrators—interact with CLO exclusively via its typed HTTP API (`GET /health`, `GET /api/v1/clo/documents*`, `POST /api/v1/clo/research`, `POST /api/v1/clo/analyse`, `GET /api/v1/clo/mdu-lineage`, `POST /api/v1/clo/tantra/workload`) or the HTTP-only `CLOExternalClient`.
3. **Standalone Configuration & Versioning:** Exposes its own environment-driven configuration (`clo/config.py`), semantic version (`clo/__init__.py` = `1.0.0-p0`), lockfile, CI pipeline, and automated test suite.
4. **Hard Rule 5 & Constitutional Compliance:** Zero evidence strictly yields `conclusion: null` and `human_review_required: true`. No silent canon creation in MDU; no unapproved live writes.

---

## 2. Repository Structure

```text
CLO/
├── .env.example                    # Non-secret CLO configuration template
├── .github/                        # Standalone CLO CODEOWNERS, PR & issue templates
├── .gitignore
├── CONTRIBUTING.md
├── README.md
├── SECURITY.md
├── pyproject.toml                  # Standalone bhiv-clo package, pytest, ruff, mypy config
├── requirements.txt
├── requirements-clo.txt            # Direct dependencies
├── requirements-clo.lock           # Locked transitive Python dependencies
├── central_depository/
│   └── MANIFEST.md                 # BHIV Central Depository handover manifest
├── clo/
│   ├── __init__.py                 # Canonical version (__version__ = "1.0.0-p0")
│   ├── config.py                   # Standalone CLOConfig settings loader
│   ├── client.py                   # HTTP-only CLOExternalClient (zero internal imports)
│   ├── schemas/models.py           # Typed request, response, provenance & adapter schemas
│   ├── registry/                   # Canonical registry, normalizer & validator (8 Indian statutes, 27 passages)
│   ├── reasoning/engine.py         # Temporal reasoning, conflict surfacing & Rule 5 guard
│   ├── adapters/                   # TANTRA, VAJRA, MDU, InsightFlow & NYAI adapters
│   └── runtime/api.py              # FastAPI HTTP service (:8085)
├── docs/clo/                       # Architecture specs, Day 1-3 convergence docs, MDU proposals & proofs
├── scripts/
│   ├── clo_cli.py                  # Interactive CLI
│   ├── security_scan.py            # Tracked-file secret & forbidden artifact scanner
│   ├── validate_legal_records.py   # Canonical record normalizer & validator CLI
│   ├── verify_nyai_integration.py  # Existing bhiv-NYAI HTTP integration & retrieval verifier
│   ├── verify_integration_flow.py  # 7-hop integration flow verifier
│   └── verify_sarathi_independent.py
└── tests/
    ├── test_security_scan.py       # Security scanner unit tests
    └── clo/                        # Automated CLO contract, temporal, isolation & HTTP tests
```

---

## 3. Defined HTTP API Contract & Trace Fields

### Endpoints
| Method & Path | Purpose | Key Request / Response & Trace Fields |
| :--- | :--- | :--- |
| `GET /health` | Service health, version, registry & adapter status | Returns `service`, `version`, `environment`, `status`, `canonical_registry`, `adapters`, `governance` |
| `GET /api/v1/clo/documents` | List canonical statutes (`LegalDocument[]`) | Official Gazette `source_url`, `sha256_hash`, `mdu_dataset_id`, verbatim `sections` |
| `GET /api/v1/clo/documents/{document_id}` | Retrieve single statute manifest & relations | Returns `LegalDocument` or `404` |
| `POST /api/v1/clo/research` | Evidence-first temporal legal reasoning | Request: `LegalQueryRequest` (`query`, `as_of_date`, `jurisdiction`, `trace_id`, `caller_identity`, `auth_token`, `tantra_execution_id`) + `X-Trace-ID` header<br>Response: `LegalReasoningResponse` (`trace_id`, `as_of_date_applied`, `conclusion`, `evidence_status`, `evidence_passages`, `source_version_status`, `conflicts_identified`, `limitations`, `human_review_required`, `review_reasons`, `mdu_provenance_event_ids`, `tantra_execution_id`, `vajra_trust_status`) + `X-Trace-ID` & `X-CLO-Version` response headers |
| `POST /api/v1/clo/analyse` | Structured compliance analysis alias | Shares typed reasoning contract & trace propagation with `/research` |
| `GET /api/v1/clo/mdu-lineage` | Chronological MDU provenance stream | Optional `?dataset_id=` filter; returns `MduProvenanceEvent[]` |
| `POST /api/v1/clo/tantra/workload` | TANTRA participant execution endpoint | Preserves `trace_id`, `execution_id`, replay-safe `execution_hash`, `artifact_location` |

### Calling CLO as an External Client (e.g., from BIQOS)

External callers integrate exclusively over HTTP with zero Python/file imports:

```python
from clo.client import CLOExternalClient
from clo.schemas.models import LegalQueryRequest

with CLOExternalClient(base_url="http://127.0.0.1:8085") as clo:
    health = clo.check_health()
    result = clo.research(
        LegalQueryRequest(
            query="What are reasonable security safeguards to prevent personal data breach?",
            as_of_date="2024-01-15",
            trace_id="trace-biqos-ext-001",
        )
    )
    print(result.trace_id, result.evidence_status, result.conclusion)
```

Browser/TypeScript frontends (such as BIQOS at `http://localhost:5173`) are supported via `CLO_CORS_ORIGINS` and `X-Trace-ID` header propagation.

---

## 4. Configuration & Local Setup

Copy `.env.example` to `.env` (never commit `.env`) or export environment variables directly. See `clo/config.py` for all supported `CLO_*` settings.

```bash
# 1. Create virtual environment & install locked dependencies
python3 -m venv .venv
source .venv/bin/activate
pip install --no-deps -r requirements-clo.lock

# 2. Run the full automated test suite
python3 -m pytest -v

# 3. Verify 7-hop flow & SARATHI harness
python3 scripts/verify_integration_flow.py
python3 scripts/verify_sarathi_independent.py

# 4. Run security scanner
python3 scripts/security_scan.py

# 5. Start the standalone HTTP service (reads CLO_HOST / CLO_PORT)
uvicorn clo.runtime.api:app --host 127.0.0.1 --port 8085 --reload
# Swagger UI: http://127.0.0.1:8085/docs
```

---

## 5. Security & Verification Boundaries

- **Development Placeholders:** Default local demo tokens (`ansh_clo_build_owner`, `ANSH_CLO_GOVERNED_SESSION`, `DEMO_INSIGHTFLOW_KEY`) in local test fixtures are strictly non-production development defaults (see [`SECURITY.md`](SECURITY.md)).
- **Passive Telemetry:** `INSIGHTFLOW_ENABLED=false` by default; no live external mutations occur during local tests or CI.
- **MDU Pilot Write Guardrail:** Live writes to `https://parakosha.blackholeinfiverse.com` remain governed under [`docs/clo/MDU_PILOT_TEST_WRITE_PLAN.md`](docs/clo/MDU_PILOT_TEST_WRITE_PLAN.md) pending supervisory execution with a short-lived key.
