# NYAI Runtime Request Trace & API Inventory (Day 1 Block 3)

**Author:** Ansh (CLO Legal Knowledge Workstream)  
**Target Repository Inspected:** `https://github.com/BHIV-SYSTEM/bhiv-NYAI` (`main` @ `a99c97d`)  
**Verification Method:** Static source inspection (`backend/api/*.py`, `knowledge/*`, `ingestion/*`, `ecosystem/*`) + in-process `FastAPI` `TestClient` execution against isolated temporary storage (`HYBRID_RETRIEVER_ENABLED=false`, `RERANKER_ENABLED=false`, `GROQ_ENABLED=false`).  
**Status:** `BUILT AND VERIFIED` (local `TestClient`) / `BLOCKED` (live Render HTTP calls — `NYAI_API_KEY` not available).

---

## 1. Existing NYAI API Surface Relevant to Legal Knowledge Retrieval

`bhiv-NYAI/backend/api/main.py` exposes two distinct retrieval/knowledge surfaces protected by `APIKeyAuthMiddleware` (`X-API-Key: <NYAI_API_KEY>`, with `ECOSYSTEM_READ_API_KEY` also valid for `GET /knowledge/*` and `GET /graph/*`), plus `/ecosystem/*`:

| Surface | Endpoint(s) | Auth | Schema Contract | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| **System Health** | `GET /health`, `GET /health/live`, `GET /health/ready` | Open | JSON health envelope | Liveness & 11-dependency readiness probe (checks `knowledge_repository`, `retriever`, `clo`, etc.) |
| **Legal Advisor Query (Core Pipeline)** | `POST /nyaya/query`, `POST /nyaya/multi_jurisdiction`, `GET /nyaya/trace/{trace_id}` | `X-API-Key` | `QueryRequest` -> `NyayaResponse` (`tantra_v3`) | BM25 + optional FAISS retrieval (`HybridLegalRetriever`) + `EnhancedLegalAdvisor` + `DeterminismProof` |
| **Governed Knowledge Repository (Phase V)** | `POST /knowledge/assets`, `POST /knowledge/ingest`, `GET /knowledge/assets`, `GET /knowledge/assets/{id}`, `GET /knowledge/assets/{id}/versions`, `GET /knowledge/assets/{id}/integrity`, `POST /knowledge/assets/{id}/promote` | `X-API-Key` (reads also allow `ECOSYSTEM_READ_API_KEY`) | `KnowledgeAsset` (`knowledge_v1`) | Versioned, SHA-256 content-hashed JSONL repository with `evidence_bridge` linkage (`PENDING -> REVIEW -> APPROVED`) |
| **Knowledge Graph (Phase V)** | `POST /graph/entities`, `POST /graph/relationships`, `GET /graph/entities/{id}/dependencies`, `GET /graph/entities/{id}/citations`, `GET /graph/entities/{id}/impact` | `X-API-Key` (reads allow `ECOSYSTEM_READ_API_KEY`) | `Entity` / `Relationship` | Generic graph traversal supporting `SUPERSEDES`, `AMENDS`, `CITES`, `DEPENDS_ON` |
| **CLO Consumer Sync (Phase VI)** | `GET /ecosystem/clo/health` (`ecosystem/clo_consumer.py` + `ingest_clo_document` in `ingestion/pipeline.py`) | Open health / internal | `CLOConsumerClient` (`CLO_ENDPOINT`) | **MISMATCH DETECTED:** Calls `/clo/status`, `/clo/legal/{name}`, `/clo/domain/{name}`, `/clo/legal/query`, which do NOT exist on CLO (`/health`, `/api/v1/clo/documents*`, `/api/v1/clo/research`) |

---

## 2. Observed Real Trace Through Local NYAI (`TestClient`, 2026-12-11)

### Startup Observed
- Loaded procedures (`india`, `ksa`, `uae`, `uk` across `civil`, `consumer_commercial`, `criminal`, `family`).
- Built BM25 index over `89,579` sections across `119` acts; loaded `23` cases.

### Request 1: `POST /nyaya/query` (IT Act 43A query)
- **Request:** `{"query": "What are data protection obligations under IT Act Section 43A?", "jurisdiction_hint": "India", "user_context": {"role": "lawyer", "confidence_required": true}}`
- **Headers:** `X-API-Key: <local-test>`, `X-Trace-Id: trace-clo-day1-probe`
- **Observed Result:** `HTTP 200` (`duration_ms: 8185.0`, `statute_source: clean_legal_advisor`)
  - `statutes`: `[{"act": "Digital Personal Data Protection Act 2023", "year": 0, "section": "Section 4 / Section 8", "title": "Unlawful Data Sharing & Personal Data Breach"}]`
  - **Failure / Metadata Gap:** `year` returned `0` (not `2023`); missed IT Act Sec 43A; NO `effective_date`, `publication_date`, `superseded_date`, `source_id`, `version`, `source_url`, or staged commencement distinction (`2027-05-13`).

### Request 2: `POST /nyaya/query` (DPDP Section 8 query)
- **Request:** `{"query": "What are Data Fiduciary obligations under DPDP Act 2023 Section 8?", "jurisdiction_hint": "India", "user_context": {"role": "lawyer", "confidence_required": true}}`
- **Observed Result:** `HTTP 200` (`duration_ms: 6745.6`)
  - Returned 3 DPDP Act 2023 entries + IT Act 2000 Section 43A (all with `year: 0`).
  - **Failure / Metadata Gap:** Both DPDP Sec 8 (`PENDING_COMMENCEMENT` until `2027-05-13`) and IT Act Sec 43A (`CURRENT` until `2027-05-13`) were returned flatly with identical `year: 0`, zero temporal commencement status, zero Gazette URL, and zero G.S.R. 843(E) link!

### Request 3: `GET /knowledge/assets`
- **Observed Result:** `HTTP 200` -> `{'assets': [], 'total': 0, 'limit': 50, 'offset': 0}` (store unseeded at baseline).

---

## 3. How Documents Are Indexed & Metadata Survivability Comparison

| Metadata Field Needed (Section 5) | `POST /nyaya/query` (`StatuteSchema`) | `POST /knowledge/assets` + `/graph/*` (`knowledge_v1`) |
| :--- | :---: | :---: |
| `source_id` / `record_id` (`BHIV-DS-LEGAL-*`) | Dropped (`act` string only) | Preserved (`asset_id` + `content.record_id`) |
| `jurisdiction` (explicit) | Normalized to country code (`IN`) | Preserved (`metadata.jurisdiction` + `content.jurisdiction`) |
| `publication_date` / `effective_date` / `superseded_date` | Dropped (`year=0` on overrides) | Preserved intact inside `content` payload |
| `version` & `version_status` | Dropped | Preserved (`identity.version_number`, `version_id`, `content.version_status`) |
| `amendment` / `supersession` links | Dropped from `statutes[]` | Preserved in `content.relations` + `/graph/relationships` |
| Integrity hash (`sha256`) | Trace `input_hash`/`output_hash` only | Computed & verifiable via `GET /knowledge/assets/{id}/integrity` |

**Integration Architectural Decision:** Reuse `bhiv-NYAI`'s existing `/knowledge/*` + `/graph/*` endpoints as the canonical governed knowledge store/retrieval transport for normalized priority legal records, while allowing `/nyaya/query` retrieval with explicit `known_gaps` flagging when `StatuteSchema` omits temporal/provenance fields (`scripts/verify_nyai_integration.py` proves full round-trip locally).
