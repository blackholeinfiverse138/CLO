# Pilot Plan: Isolated Namespaced Test Write to MDU (Parakosha) — Revision 2

**Document Reference:** `docs/clo/MDU_PILOT_TEST_WRITE_PLAN.md`  
**To:** Nupur Gavane (MDU Authority & Programme Supervisor)  
**From:** Ansh (CLO Build Owner)  
**Date:** 2026-11-25  
**Status:** REVISED SUBMISSION ADDRESSING MDU SUPERVISORY REVIEW OF 25 NOV 2026  
**Authority Reference:** Sir’s Revised Assignment (Approving `LEGAL` category through MDU governance, maintaining `AMENDS`/`REPLACES` in payload, authorizing isolated namespaced test writes only under MDU supervision)  

---

## 1. Governance Context & Execution Guardrails

In strict alignment with MDU supervisory feedback (25 Nov 2026):
1. **Supervised Execution & Short-Lived Key:** In accordance with CLO v2 governance, this test write will **not** be executed autonomously. The write will be executed by Nupur (MDU Authority) or by Ansh in Nupur's direct presence using a temporary, short-lived API key arranged by Nupur, which will be immediately deactivated upon test completion.
2. **Zero Production Mutation:** No production datasets (such as `BHIV-DS-LEGAL-DPDP-ACT-2023-001` or `BHIV-DS-LEGAL-IT-ACT-2000-001`) will be created, modified, or written to during this pilot.
3. **Isolated Test Identifier:** All actions target the single dedicated test identifier: `BHIV-DS-LEGAL-TEST-PILOT-001`.
4. **Permanent Footprint Acknowledged:** In adherence to MDU's immutable append-only architecture, we explicitly acknowledge that this test write leaves a permanent footprint in MDU (dataset catalog record and append-only event stream). No non-standard filter or purge is assumed.
5. **Relationship Encapsulation:** Domain-specific statutory relationships (`AMENDS`, `REPLACES`) remain strictly encapsulated inside the document payload (`transformation_reference.relations`), leaving MDU top-level relationships untouched. Unregistered targets are explicitly flagged as unresolved references.
6. **MDU Endpoint:** All operations target the official MDU VM instance at `https://parakosha.blackholeinfiverse.com`.

---

## 2. Authoritative MDU Route Specification

Per MDU route architecture:
- **Dataset Registration Route:** `POST https://parakosha.blackholeinfiverse.com/api/v1/datasets/`
- **Provenance Event Route:** `POST https://parakosha.blackholeinfiverse.com/api/v1/datasets/{dataset_id}/provenance`
  *(Dataset ID is passed strictly as a URL path parameter; it is NOT in the provenance request body).*
- **Provenance Read-Back Route:** `GET https://parakosha.blackholeinfiverse.com/api/v1/datasets/{dataset_id}/provenance`
- *(Confirmed: Routes `/api/v1/events` and `/api/v1/provenance` do not exist and are not referenced).*

---

## 3. Step 1: Test Dataset Registration

Before any provenance event can be recorded, the dataset must exist in MDU.

- **Route:** `POST https://parakosha.blackholeinfiverse.com/api/v1/datasets/`
- **Headers:**
  ```http
  Content-Type: application/json
  X-API-Key: <SHORT_LIVED_MDU_KEY_PROVIDED_BY_NUPUR>
  X-Trace-ID: trace-clo-pilot-reg-001
  ```
- **Registration Payload:**
```json
{
  "dataset_id": "BHIV-DS-LEGAL-TEST-PILOT-001",
  "domain_primary": "LEGAL",
  "owner": "CLO_BUILD_OWNER_ANSH",
  "name": "DPDP Act 2023 Pilot Test Extract",
  "description": "Isolated namespaced test dataset for CLO legal domain schema and provenance verification",
  "classification": "RESTRICTED_TEST",
  "lifecycle_status": "TEST_ISOLATED",
  "is_test": true
}
```
- **Registration Authority:** Executed by Nupur or by Ansh under Nupur's direct presence/supervision.

---

## 4. Step 2: Provenance Event (`ORIGIN`) Write

Once dataset registration returns `201 Created` (or `200 OK`), the initial `ORIGIN` provenance event is posted.

- **Route:** `POST https://parakosha.blackholeinfiverse.com/api/v1/datasets/BHIV-DS-LEGAL-TEST-PILOT-001/provenance`
- **Headers:**
  ```http
  Content-Type: application/json
  X-API-Key: <SHORT_LIVED_MDU_KEY_PROVIDED_BY_NUPUR>
  X-Trace-ID: trace-clo-pilot-provenance-001
  ```
- **Request Body:**
```json
{
  "event_type": "ORIGIN",
  "recorded_by": "CLO_BUILD_OWNER_ANSH",
  "source_system": "CLO_LEGAL_REGISTRY",
  "source_reference": "https://egazette.gov.in/WriteReadData/2023/248045.pdf",
  "trust_at_event": "VERIFIED_CANONICAL",
  "notes": "Pilot test origin event for DPDP Act 2023 statutory extract (Sections 6(9) & 8 per G.S.R. 843(E))",
  "transformation_reference": {
    "document_id": "doc-in-dpdp-act-2023-test-pilot",
    "title": "The Digital Personal Data Protection Act, 2023 (Pilot Test Extract)",
    "short_name": "DPDP Act 2023 (Test)",
    "issuing_authority": "Ministry of Law and Justice, Government of India",
    "jurisdiction": "India",
    "publication_date": "2023-08-11",
    "enactment_date": "2023-08-11",
    "version": "1.0.0-pilot",
    "gazette_notification_ref": "G.S.R. 843(E) dated 13 November 2025",
    "staged_commencement_summary": "Section 6(9) commenced 2026-11-13 (12 months); Section 8 scheduled for 2027-05-13 (18 months)",
    "relations": [
      {
        "relation_type": "AMENDS",
        "target_dataset_id": "BHIV-DS-LEGAL-IT-ACT-2000-001",
        "target_section": "Section 43A",
        "effective_date": "2027-05-13",
        "description": "Omits Section 43A of the Information Technology Act, 2000 per DPDP Section 44(2) upon scheduled commencement w.e.f. 2027-05-13.",
        "is_unresolved_external_reference": true,
        "unresolved_notes": "Target dataset BHIV-DS-LEGAL-IT-ACT-2000-001 is not registered in MDU; marked as an unresolved reference in this test fixture."
      }
    ],
    "sample_passages": [
      {
        "section_number": "Section 6(9)",
        "heading": "Registration and regulation of Consent Managers",
        "text": "Every Consent Manager shall be registered with the Board in such manner and subject to such technical, operational, financial and other conditions as may be prescribed.",
        "enactment_date": "2023-08-11",
        "effective_date": "2026-11-13",
        "status_as_of_eval": "CURRENT",
        "evidence_hash": "sha256:3ebf6a49883f3942c5dbaeefe210c423b0627119233769718403eb490cb3b13b",
        "hash_source_bytes": "Raw UTF-8 bytes of verbatim passage text string (168 bytes)"
      },
      {
        "section_number": "Section 8",
        "heading": "General obligations of Data Fiduciary",
        "text": "A Data Fiduciary shall protect personal data in its possession or under its control, including in respect of any processing undertaken by it or on its behalf by a Data Processor, by taking reasonable security safeguards to prevent personal data breach.",
        "enactment_date": "2023-08-11",
        "effective_date": "2027-05-13",
        "status_as_of_eval": "PENDING_COMMENCEMENT",
        "evidence_hash": "sha256:f9b650ddf7c53d5432167cd705565bc4891be7f5dfcd6798e7e7832705858aed",
        "hash_source_bytes": "Raw UTF-8 bytes of verbatim passage text string (252 bytes)"
      }
    ]
  }
}
```

---

## 5. Exact Hash Definition & Reproducibility Recipe

To ensure the integrity check in Section 6 is fully reproducible:
1. **Protected Object:** `evidence_hash` sits directly inside each statutory passage object that it protects.
2. **Exact Hashed Bytes:** The SHA-256 hash is computed strictly over the **raw UTF-8 bytes of the verbatim passage `text` string** (not the JSON envelope, whitespace, or surrounding metadata).
3. **Reproducibility Verification Recipe:**
   - **For Section 6(9):**
     - Text: `"Every Consent Manager shall be registered with the Board in such manner and subject to such technical, operational, financial and other conditions as may be prescribed."`
     - Text Length: 168 characters (168 UTF-8 bytes)
     - Python Command:
       ```python
       import hashlib
       text = "Every Consent Manager shall be registered with the Board in such manner and subject to such technical, operational, financial and other conditions as may be prescribed."
       assert hashlib.sha256(text.encode("utf-8")).hexdigest() == "3ebf6a49883f3942c5dbaeefe210c423b0627119233769718403eb490cb3b13b"
       ```
     - Expected Hash: `sha256:3ebf6a49883f3942c5dbaeefe210c423b0627119233769718403eb490cb3b13b`
   - **For Section 8:**
     - Text: `"A Data Fiduciary shall protect personal data in its possession or under its control, including in respect of any processing undertaken by it or on its behalf by a Data Processor, by taking reasonable security safeguards to prevent personal data breach."`
     - Text Length: 252 characters (252 UTF-8 bytes)
     - Expected Hash: `sha256:f9b650ddf7c53d5432167cd705565bc4891be7f5dfcd6798e7e7832705858aed`

---

## 6. Audit & Validation Procedure (Read-Back Query)

1. **Step 1 Response Verification:**
   - Confirm dataset creation returns `HTTP 201 Created` (or `200 OK`).
2. **Step 2 Response Verification:**
   - Confirm provenance event write returns `HTTP 201 Created` (or `200 OK`).
   - Extract server-assigned `id` (e.g. `mdu-ev-...`) and server-assigned `recorded_at` timestamp.
3. **Read-Back Query:**
   ```http
   GET https://parakosha.blackholeinfiverse.com/api/v1/datasets/BHIV-DS-LEGAL-TEST-PILOT-001/provenance
   X-API-Key: <SHORT_LIVED_MDU_KEY_PROVIDED_BY_NUPUR>
   ```
4. **Validation Invariants:**
   - Returned provenance list contains the `ORIGIN` event.
   - `recorded_by == "CLO_BUILD_OWNER_ANSH"`.
   - `event_type == "ORIGIN"`.
   - Recompute SHA-256 over `sample_passages[0].text` and `sample_passages[1].text` and verify exact match with `evidence_hash`.
   - Verify that `relations[0].target_dataset_id` is present with `is_unresolved_external_reference: true`.

---

## 7. Tombstoning & Permanent Footprint Disclosure

Because MDU is an immutable, append-only system, **no data deletion occurs**. We explicitly document the permanent footprint:

1. **Permanent Footprint in MDU:**
   - **Dataset Registry:** The record `BHIV-DS-LEGAL-TEST-PILOT-001` remains permanently recorded in MDU's dataset catalog.
   - **Provenance Log:** The event stream permanently preserves the `ORIGIN` event and the concluding `VALIDATION` tombstone event.
2. **Tombstone Final Event:**
   Immediately following validation, append a concluding `VALIDATION` event recording test retirement:
   - **Route:** `POST https://parakosha.blackholeinfiverse.com/api/v1/datasets/BHIV-DS-LEGAL-TEST-PILOT-001/provenance`
   - **Body:**
   ```json
   {
     "event_type": "VALIDATION",
     "recorded_by": "CLO_BUILD_OWNER_ANSH",
     "source_system": "CLO_LEGAL_REGISTRY",
     "trust_at_event": "TEST_RETIRED",
     "notes": "Pilot test execution complete. Dataset tombstoned and permanently marked as retired test artifact.",
     "transformation_reference": {
       "action": "TOMBSTONE_TEST_DATASET",
       "lifecycle_status": "TEST_RETIRED",
       "retired_at": "2026-11-25T18:00:00Z",
       "is_test": true,
       "active": false
     }
   }
   ```
3. **Deactivation of Access:** The short-lived test API key is immediately revoked/deactivated by Nupur upon logging the tombstone event.

---

## 8. Verification Checklist Before Execution

- [x] Correct MDU routes specified (`/api/v1/datasets/` and `/api/v1/datasets/{dataset_id}/provenance`).
- [x] Dataset ID passed strictly in URL path for provenance route.
- [x] Initial dataset registration payload defined with `domain_primary: "LEGAL"`.
- [x] Permanent MDU footprint acknowledged (no zero-footprint claim).
- [x] Exact bytes hashed defined (verbatim passage UTF-8 text string) with reproducible recipe.
- [x] Legal data refreshed to current head (incorporating 13 Nov 2026 commencement for Sec 6(9) and Sec 27(1)(d)).
- [x] Unregistered relation target (`BHIV-DS-LEGAL-IT-ACT-2000-001`) flagged as unresolved reference.
- [x] Execution authority defined: run by Nupur or under her direct presence with short-lived key, followed by immediate deactivation.
- [ ] Short-lived test key arranged by Nupur.
- [ ] Approval recorded by Nupur against CLO v2 pilot scope.
