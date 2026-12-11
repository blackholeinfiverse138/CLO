# System Inventory — CLO Canonical Legal Knowledge Foundation (Day 1 Block 1)

**Author:** Ansh (CLO Legal Knowledge Workstream)  
**Date:** 2026-12-11  
**Status Vocabulary:** `BUILT AND VERIFIED` | `PARTIAL` | `SIMULATED` | `BLOCKED` | `UNKNOWN`

---

## 1. Repository & Branch Inventory

| System / Role | Repository & Branch | Verified Head Commit | Ownership Status | Component Status |
| :--- | :--- | :---: | :--- | :---: |
| **CLO Standalone Runtime & Corpus** | `https://github.com/blackholeinfiverse138/CLO` (`main` -> working branch `feat/clo-nyai-knowledge-convergence`) | `d9fc9cc` | Ansh (CLO Build Owner) | `BUILT AND VERIFIED` |
| **BHIV-BIQOS Monorepo (Hardened Security + UI)** | `https://github.com/praj33/BHIV-BIQOS` (`main` @ `870251a` -> working branch `feat/clo-nyai-knowledge-convergence`) | `870251a` | Raj (`@praj33`, BIQOS) / Ansh (CLO module) | `BUILT AND VERIFIED` |
| **BHIV-BIQOS-P0-EXECUTION** | `https://github.com/praj33/BHIV-BIQOS-P0-EXECUTION` (`feat/clo-agent-increment`) | `4c56d16` | Raj / Ansh (Nupur-accessible MDU review mirror) | `BUILT AND VERIFIED` |
| **NYAI Runtime (`bhiv-NYAI`)** | `https://github.com/BHIV-SYSTEM/bhiv-NYAI` (`main`) | `a99c97d` | Riddhi (NYAI Owner per Daily Closure Sheet; `F-04` confirmation open) | `BUILT AND VERIFIED` (local `TestClient`) / `BLOCKED` (live Render auth key missing) |
| **CMO Agent Reference (`bhiv-cmo-agent`)** | `https://github.com/BHIV-Engineering-Exchange/bhiv-cmo-agent` (`main`) | `ba11463` | Prateek (CMO Owner) | `BUILT AND VERIFIED` (reference only) |
| **MDU (Parakosha VM)** | `https://parakosha.blackholeinfiverse.com` | N/A (external) | Nupur Gavane (MDU Authority) | `BLOCKED` (pilot key & supervisory session pending; `MDU_PILOT_TEST_WRITE_PLAN.md`) |
| **Sangyan Legal Source Manifest** | Not present in inspected repositories | `UNKNOWN` | Sangyan (CLO source acquisition) | `UNKNOWN` |

---

## 2. Services, Entrypoints & Runtime Topology

### 2.1 Existing CLO Runtime (`CLO/` & `BHIV-BIQOS/`)
- **Entrypoint:** `clo/runtime/api.py` (FastAPI on port `8085`: `/health`, `/health/ready` in `BHIV-BIQOS`, `/api/v1/clo/documents*`, `/api/v1/clo/research`, `/api/v1/clo/analyse`, `/api/v1/clo/mdu-lineage`, `/api/v1/clo/tantra/workload`).
- **Legal Corpus & Registry:** `clo/registry/corpus.py` & `clo/registry/registry.py` (8 official Indian public statutory instruments, keyword search, provision-level temporal status `get_passage_status_as_of`).
- **Temporal Reasoning & Rule 5:** `clo/reasoning/engine.py`.
- **External HTTP Client (`CLO/` standalone):** `clo/client.py` (`CLOExternalClient`).
- **Security Hardening (`BHIV-BIQOS/main`):** `clo/security/` (`SarathiJwtVerifier`, `JtiReplayStore`, `legal:read`/`legal:research` scope guards, `PyJWT==2.15.1`, `cryptography==50.0.2`).

### 2.2 Existing NYAI Runtime (`bhiv-NYAI/backend/`)
- **Entrypoint:** `backend/api/main.py` (FastAPI on port `8000`; documented production URL `https://nyai-backend-n9h8.onrender.com`).
- **Core APIs:**
  - `POST /nyaya/query` (`api/router.py`, `api/schemas.py`): BM25 + FAISS (`HybridLegalRetriever`, `89,579` sections across `119` acts loaded from `backend/data/statutes.json` / `backend/db/`), `EnhancedLegalAdvisor` (`clean_legal_advisor.py`), `StatuteResolver` (`core/ontology/statute_resolver.py`), returns `NyayaResponse` (`tantra_v3`).
  - `GET/POST/PATCH /knowledge/*` (`api/knowledge_router.py`, `knowledge/repository.py`, `ingestion/pipeline.py`): Governed append-only `KnowledgeAsset` (`knowledge_v1`) store (`FileSystemKnowledgeBackend` -> `knowledge_store/<asset_id>.jsonl`) with SHA-256 `content_hash`, version history, and promotion/approval gates (`PENDING | REVIEW | APPROVED | ARCHIVED`).
  - `GET/POST /graph/*` (`api/graph_router.py`, `knowledge/graph/`): Generic `Entity` and `Relationship` runtime (`CITES`, `DEPENDS_ON`, `SUPERSEDES`, etc.).
  - `ecosystem/clo_consumer.py`: Existing `CLOConsumerClient` (`CLO_ENABLED`, `CLO_SYNC_ENABLED`, `CLO_ENDPOINT`), calling `/clo/status`, `/clo/legal/{canonical_name}`, `/clo/domain/{domain_name}`, `/clo/legal/query` (**Status: `PARTIAL` — routes mismatch CLO's actual `/health` & `/api/v1/clo/*` paths**).

---

## 3. Verified Commands & Local Observations

| Target | Command Executed | Observed Result | Status |
| :--- | :--- | :--- | :---: |
| **`CLO/`** | `python3 -m pytest -v` | `36 passed` (`31` CLO + `5` security scan) | `BUILT AND VERIFIED` |
| **`BHIV-BIQOS/`** (`main` @ `870251a`) | `python3 -m pytest tests/clo tests/test_security_scan.py -v` | `45 passed, 2 failed` globally due to host `starlette 0.45.3` / `PyJWT 2.14.0` vs `requirements-clo.lock` (`starlette 1.7.0`, `PyJWT 2.15.1`) | `PARTIAL` (host global site-packages vs lockfile) |
| **`bhiv-NYAI/backend/`** | `PYTHONDONTWRITEBYTECODE=1 HYBRID_RETRIEVER_ENABLED=false RERANKER_ENABLED=false GROQ_ENABLED=false python3 -m pytest tests/test_knowledge_repository.py tests/test_clo_consumer.py -v` | `14 passed` | `BUILT AND VERIFIED` |
| **`bhiv-NYAI` Live Probe (local `TestClient`)** | `POST /nyaya/query` + `GET /knowledge/assets` (`tempdir` isolated store) | Loaded `89,579` sections (`119` acts); `POST /nyaya/query` returned `HTTP 200`; `GET /knowledge/assets` returned `{'assets': [], 'total': 0}` | `BUILT AND VERIFIED` (local `TestClient`) |

---

## 4. Explicit `UNKNOWN` / `BLOCKED` Inventory
1. **`UNKNOWN`:** No Sangyan external source acquisition manifest file exists in `CLO`, `BHIV-BIQOS`, `bhiv-NYAI`, or `bhiv-cmo-agent`.
2. **`UNKNOWN`:** Live Render NYAI `NYAI_API_KEY` / `ECOSYSTEM_READ_API_KEY` credentials and live uptime state (fail-closed `401`/`503` without key).
3. **`UNKNOWN`:** Confirmation on `F-04` (Daily Closure tracker: Riddhi vs Ansh ownership boundaries between CLO and NYAI runtime) and Srushti's standalone benchmark/eval dataset path.
4. **`BLOCKED`:** Live MDU writes on `https://parakosha.blackholeinfiverse.com` pending Nupur's supervisory session and short-lived key (`MDU_PILOT_TEST_WRITE_PLAN.md`).
5. **`BLOCKED`:** Live Sarathi JWKS / Redis production secrets for `BHIV-BIQOS` PR #3 runtime (`GET /health/ready` returns `503` when unconfigured).
