# Legal Record Schema Mapping — Section 5 to Approved Schemas (Day 1 Block 4)

**Author:** Ansh (CLO Legal Knowledge Workstream)  
**Compliance:** Rule 3 — Zero silent schema changes; all unmapped/extension items are recorded separately in `docs/clo/schema-change-requests.md`.

---

## 1. Mapping Table (`Section 5 Semantic Content -> Existing Approved Fields`)

| Section 5 Category & Semantic Item | CLO Schema (`clo/schemas/models.py`) | MDU Approved Proposal (`PROPOSAL_TO_MDU_LEGAL_SCHEMA.md`) | NYAI `knowledge_v1` (`POST /knowledge/assets` / `KnowledgeAsset`) | NYAI `/graph/*` & `/nyaya/query` (`tantra_v3`) | Status |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **Identity: stable record ID** | `LegalDocument.mdu_dataset_id` (`BHIV-DS-LEGAL-*`) | `dataset_id` (`BHIV-DS-LEGAL-{NAME}-{NUMBER}`) | `identity.asset_id` + `content.record_id` | Graph `entity.asset_id` (`StatuteSchema`: **UNMAPPED**) | `BUILT AND VERIFIED` |
| **Identity: `source_id`** | `LegalDocument.document_id` (`doc-in-*`) | `transformation_reference.document_id` | `content.source_id` + `metadata.tags` | Graph `entity.attributes.source_id` | `BUILT AND VERIFIED` |
| **Identity: document title / type** | `LegalDocument.title`, `short_name` | `name`, `transformation_reference.title` | `metadata.title`, `content.document_type` | `StatuteSchema.act` + `StatuteSchema.title` | `BUILT AND VERIFIED` |
| **Identity: authority level / issuing body** | `LegalDocument.issuing_authority` | `transformation_reference.issuing_authority` | `content.authority_level`, `metadata.author` / `content.issuing_body` | **UNMAPPED** in `StatuteSchema` -> `SCR-02` | `PARTIAL` |
| **Jurisdiction: jurisdiction / scope / entities** | `LegalDocument.jurisdiction` | `transformation_reference.jurisdiction` | `metadata.jurisdiction` (`UNSPECIFIED` if blank), `content.applicability_scope`, `content.relevant_entity_types` | `NyayaResponse.jurisdiction` | `BUILT AND VERIFIED` |
| **Temporal: `publication_date`** | `LegalDocument.publication_date` | `transformation_reference.publication_date` | `content.publication_date` (top-level **UNMAPPED** -> `SCR-01`) | **UNMAPPED** -> `SCR-02` | `PARTIAL` |
| **Temporal: `effective_date` & period** | `LegalDocument.effective_date`, `LegalPassage.effective_date`, `enactment_date` | `transformation_reference.effective_date`, `sample_passages[].effective_date` | `content.effective_date`, `content.effective_period` (top-level **UNMAPPED** -> `SCR-01`) | **UNMAPPED** -> `SCR-02` | `PARTIAL` |
| **Temporal: `superseded/repealed date` & `amendment_history`** | `LegalRelation.effective_date` (for `SUPERSEDED_BY`/`REPLACES`/`REPEALED_BY`), `LegalPassage.amendment_history` | `transformation_reference.relations[].effective_date` | `content.superseded_date`, `content.amendment_history` (**UNMAPPED** top-level -> `SCR-01`) | **UNMAPPED** -> `SCR-02` | `PARTIAL` |
| **Versioning: label, status, `supersedes`/`superseded_by`/`amendment_of`** | `LegalDocument.version`, `status`, `relations[]` (`RelationType`) | `transformation_reference.version`, `relations[]` (kept inside payload) | `identity.version_number`, `identity.version_id`, `content.version`, `content.version_status`, `content.supersedes`, `content.superseded_by`, `content.amendment_of` | Graph `Relationship(relationship_type="REPLACES"\|"SUPERSEDED_BY"\|"AMENDS")` | `BUILT AND VERIFIED` |
| **Provenance: source URL, retrieval date, run ID, verify status, hash, producer** | `source_url`, `retrieval_date`, `sha256_hash`, `MduProvenanceEvent` (`actor`, `event_id`) | `source_reference`, `recorded_by`, `transformation_reference.evidence_hash` | `metadata.source_attribution`, `content.retrieval_date`, `content.ingestion_run_id`, `content.verification_status`, `integrity.content_hash`, `governance.evidence_id`, `metadata.author` | `DeterminismProof`, `provenance_chain[]` | `BUILT AND VERIFIED` |
| **Content link: passage pointer** | `LegalPassage` (`section_id`, `section_number`, `heading`, `text`) | `sample_passages[]` (`section_number`, `text`, `evidence_hash`) | `content.provisions[]` (exact pointers + SHA-256 over verbatim `text`) | `StatuteSchema.section` | `BUILT AND VERIFIED` |
| **Quality: `known_gaps[]`, verification notes, `conflict_flags`** | `LegalReasoningResponse.limitations`, `conflicts_identified` | `transformation_reference.relations[].unresolved_notes` | `content.known_gaps[]`, `content.verification_notes`, `content.conflict_flags[]` | **UNMAPPED** -> `SCR-02` | `PARTIAL` |
| **Governance: schema version, approval, write authority** | `LegalReasoningResponse.human_review_required` | `classification: "RESTRICTED_TEST"`, `recorded_by` | `identity.schema_version` (`knowledge_v1`), `governance.approval_status`, `content.write_authority_note` | `answer_disclaimer` | `BUILT AND VERIFIED` |
