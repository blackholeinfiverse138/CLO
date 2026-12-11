# Document Organisation, Taxonomy & Identifier Convention (Section 6)

**Author:** Ansh (CLO Legal Knowledge Workstream)  
**Date:** 2026-12-11  
**Governance Note:** **PROPOSED taxonomy** aligned strictly to MDU's approved `BHIV-DS-{DOMAIN}-{NAME}-{NUMBER}` dataset convention and CLO's canonical `doc-{jurisdiction}-{slug}` internal handles. No existing identifiers or ontologies are overridden.

---

## 1. Proposed Hierarchical Taxonomy

Path structure: **`jurisdiction` -> `authority_type` -> `subject_area` -> `instrument` -> `version`**

Example mappings for the 8 confirmed priority statutory instruments:
- `IN / primary_central_statute / data_protection / dpdp_act_2023 / 1.0.0` -> `BHIV-DS-LEGAL-DPDP-ACT-2023-001` (`doc-in-dpdp-act-2023`)
- `IN / primary_central_statute / cyber_and_it / it_act_2000 / 1.0.0` -> `BHIV-DS-LEGAL-IT-ACT-2000-001` (`doc-in-it-act-2000`)
- `IN / primary_amending_statute / cyber_and_it / it_amendment_act_2008 / 1.0.0` -> `BHIV-DS-LEGAL-IT-AMENDMENT-ACT-2008-001` (`doc-in-it-amendment-act-2008`)
- `IN / subordinate_delegated_rules / intermediary_liability / it_rules_2021 / 1.0.0` -> `BHIV-DS-LEGAL-IT-RULES-2021-001` (`doc-in-it-rules-2021`)
- `IN / subordinate_delegated_rules / intermediary_liability / it_intermediary_rules_2011 / 1.0.0` -> `BHIV-DS-LEGAL-IT-INTERMEDIARY-RULES-2011-001` (`doc-in-it-intermediary-rules-2011`)
- `IN / subordinate_delegated_rules / data_security_standards / spdi_rules_2011 / 1.0.0` -> `BHIV-DS-LEGAL-SPDI-RULES-2011-001` (`doc-in-spdi-rules-2011`)
- `IN / primary_central_statute / corporate_governance / companies_act_2013 / 1.0.0` -> `BHIV-DS-LEGAL-COMPANIES-ACT-2013-001` (`doc-in-companies-act-2013`)
- `IN / primary_central_statute / commercial_contracts / contract_act_1872 / 1.0.0` -> `BHIV-DS-LEGAL-CONTRACT-ACT-1872-001` (`doc-in-contract-act-1872`)

---

## 2. Identifier Conventions (Strict Alignment, Zero Shadow IDs)

| Layer | Identifier Format | Example | Owner |
| :--- | :--- | :--- | :--- |
| **MDU Canonical Dataset ID** | `BHIV-DS-LEGAL-{INSTRUMENT_UPPER}-{NNN}` | `BHIV-DS-LEGAL-DPDP-ACT-2023-001` | MDU (Nupur) |
| **CLO Source Instrument Handle** | `doc-{iso2_lower}-{slug}-{year}` | `doc-in-dpdp-act-2023` | CLO (Ansh) |
| **CLO Provision / Section ID** | `sec-{short}-{section_slug}` | `sec-dpdp-6-9` | CLO (Ansh) |
| **NYAI Knowledge Asset ID** | Deterministic UUIDv5 derived from `BHIV-DS-LEGAL-*` or NYAI-assigned `asset_id` + `version_id` | UUIDv5 namespace + `BHIV-DS-LEGAL-DPDP-ACT-2023-001` | NYAI (Riddhi) |

---

## 3. Raw vs. Normalized Separation & Immutability

1. **Raw Authoritative Sources (Immutable):** External official Gazette PDFs / IndiaCode / MCA / MeitY canonical URLs remain read-only reference origins linked via `source_url` and cryptographic `sha256_hash`.
2. **Derived / Normalized Records (Versioned):** Produced deterministically by `clo/registry/normalizer.py` (`scripts/validate_legal_records.py` -> `docs/clo/normalized_priority_records.json`), carrying back-references `source_id`, `source_url`, and passage-level + document-level SHA-256 digests without mutating raw canonical text.
3. **Distinct Temporal Fields Rule:** `publication_date`, `effective_date`, and `superseded_date` are always stored as separate ISO `YYYY-MM-DD` fields (never collapsed into a single `year` integer or `date` string).
4. **Explicit Jurisdiction Rule:** Jurisdiction is always explicitly supplied (`India`, or `UNSPECIFIED` if missing and flagged in `known_gaps[]`); never inferred or defaulted silently during normalization.
