# Canonical Legal Corpus Manifest & Gap Register (Day 1 Block 2)

**Author:** Ansh (CLO Legal Knowledge Workstream)  
**Audit Date:** 2026-12-11  
**Companion Machine-Readable File:** `docs/clo/01-corpus-manifest.csv`  
**Operating Rule Compliance:** Strictly grounded in `clo/registry/corpus.py` and `bhiv-NYAI/backend/{db,data}`; zero fabricated statutory content or dates.

---

## 1. Corpus Manifest

| `source_id` | `title` | `jurisdiction` | `authority/type` | `publication_date` | `effective_date` | `superseded_date` | `version` | `ingestion_status` | `file/path or URL` | `missing_evidence` |
| :--- | :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :--- | :--- |
| `doc-in-dpdp-act-2023` | The Digital Personal Data Protection Act, 2023 (Act No. 22 of 2023) | `India` | Primary Central Statute (Ministry of Law & Justice) | `2023-08-11` | `2023-08-11` *(enactment; Sec 6(9) & 27(1)(d) w.e.f. `2026-11-13`; Sec 4, 6, 8, 44 w.e.f. `2027-05-13` per G.S.R. 843(E))* | `NULL` *(UNSUPERSEDED)* | `1.0.0` | `BUILT AND VERIFIED` (CLO) / `PARTIAL` (NYAI overrides only) | `https://egazette.gov.in/WriteReadData/2023/248045.pdf` (`clo/registry/corpus.py`) | Full bare act sections; NYAI `db/` lacks DPDP JSON; live MDU/NYAI `knowledge_store` not seeded; Sangyan source manifest missing |
| `doc-in-it-act-2000` | The Information Technology Act, 2000 (Act No. 21 of 2000) | `India` | Primary Central Statute (Parliament / MeitY) | `2000-06-09` | `2000-10-17` | `NULL` *(AMENDED; Sec 43A omission scheduled `2027-05-13`)* | `1.0.0` | `BUILT AND VERIFIED` (CLO) / `PARTIAL` (NYAI `it_act_2000.json`) | `https://www.indiacode.nic.in/handle/123456789/1999` (`clo/registry/corpus.py`) | Remaining IT Act chapters; NYAI `it_act_2000.json` omits pub/effective dates; `BHIV-DS-LEGAL-IT-ACT-2000-001` unregistered in live MDU |
| `doc-in-it-amendment-act-2008` | The Information Technology (Amendment) Act, 2008 (Act No. 10 of 2009) | `India` | Primary Amending Statute (Ministry of Law & Justice) | `2009-02-05` | `2009-10-27` | `NULL` *(Sec 43A scheduled omission `2027-05-13`)* | `1.0.0` | `BUILT AND VERIFIED` (CLO) / `BLOCKED` in NYAI `db/` | `https://egazette.gov.in/WriteReadData/2009/E_10_2009_002.pdf` | Remaining amending sections; absent as standalone instrument in `bhiv-NYAI/backend/db/` |
| `doc-in-it-rules-2021` | The Information Technology (Intermediary Guidelines and Digital Media Ethics Code) Rules, 2021 | `India` | Subordinate Delegated Legislation (`G.S.R. 139(E)`, MeitY) | `2021-02-25` | `2021-02-25` | `NULL` | `1.0.0` | `BUILT AND VERIFIED` (CLO) / `BLOCKED` in NYAI `db/` | `https://www.meity.gov.in/writereaddata/files/Intermediary_Guidelines_and_Digital_Media_Ethics_Code_Rules-2021.pdf` | Later 2022/2023 amendments to IT Rules 2021 not ingested; absent in `bhiv-NYAI/backend/db/` |
| `doc-in-it-intermediary-rules-2011` | The Information Technology (Intermediaries guidelines) Rules, 2011 | `India` | Subordinate Delegated Legislation (`G.S.R. 314(E)`, Dept. of IT) | `2011-04-11` | `2011-04-11` | `2021-02-25` | `1.0.0` | `BUILT AND VERIFIED` (CLO) / `BLOCKED` in NYAI `db/` | `https://www.meity.gov.in/writereaddata/files/Information%20Technology%20%28Intermediaries%20guidelines%29%20Rules%2C%202011.pdf` | Full text beyond Rules 3(1), 3(4), 3(11); absent in `bhiv-NYAI/backend/db/` |
| `doc-in-spdi-rules-2011` | The IT (Reasonable Security Practices & SPDI) Rules, 2011 | `India` | Subordinate Delegated Legislation (`G.S.R. 313(E)`, Dept. of IT) | `2011-04-11` | `2011-04-11` | `NULL` *(Transitional until `2027-05-13`)* | `1.0.0` | `BUILT AND VERIFIED` (CLO) / `BLOCKED` in NYAI `db/` | `https://www.meity.gov.in/writereaddata/files/GSR313E_10511%281%29_0.pdf` | Remaining rules beyond 3, 4, 8; absent in `bhiv-NYAI/backend/db/` |
| `doc-in-companies-act-2013` | The Companies Act, 2013 (Act No. 18 of 2013) | `India` | Primary Central Statute (Ministry of Corporate Affairs) | `2013-08-29` | `2013-09-12` | `NULL` | `1.0.0` | `BUILT AND VERIFIED` (CLO) / `PARTIAL` (NYAI `companies_act_2013.json`) | `https://www.mca.gov.in/content/dam/mca/pdf/CompaniesAct2013.pdf` | Full Companies Act beyond Sec 134(5), 166, 177; replaced `doc-in-companies-act-1956` is unresolved external target |
| `doc-in-contract-act-1872` | The Indian Contract Act, 1872 (Act No. 9 of 1872) | `India` | Primary Central Statute (Legislative Dept.) | `1872-04-25` | `1872-09-01` | `NULL` | `1.0.0` | `BUILT AND VERIFIED` (CLO) / `PARTIAL` (NYAI `indian_contract_act_1872.json`) | `https://www.indiacode.nic.in/handle/123456789/2187` | Full Contract Act beyond Sec 10, 23, 73; NYAI JSON lacks dates and SHA-256 provenance |

---

## 2. Documented Known Gaps Register

| Gap ID | Category | Observation & Impact | Owner / Escalation | Status |
| :--- | :--- | :--- | :--- | :---: |
| **GAP-CORPUS-01** | Missing Sangyan Source Manifest | No standalone Sangyan ingestion/crawler manifest file is present in `CLO`, `BHIV-BIQOS`, or `bhiv-NYAI`. CLO currently relies strictly on the 8 Gazette-verified statutes in `clo/registry/corpus.py`. | Sangyan / Ansh | `UNKNOWN` |
| **GAP-CORPUS-02** | NYAI `backend/db/` Statutory Coverage & Temporal Gaps | `bhiv-NYAI/backend/db/` contains `it_act_2000.json`, `companies_act_2013.json`, `indian_contract_act_1872.json`, etc., without `publication_date`/`effective_date`/`superseded_date` or hashes, and lacks files for DPDP Act 2023, IT Amendment 2008, IT Rules 2021/2011, and SPDI Rules 2011 (`dpdp` appears only in `clean_legal_advisor.py` query overrides). | Riddhi (NYAI) / Ansh | `PARTIAL` |
| **GAP-CORPUS-03** | Partial Provision Extraction Scope | Only 24 core statutory passages across 8 priority Indian acts are normalized locally; full bare acts, DPDP subordinate rules, and non-India jurisdictions (`UK`, `UAE` present in `bhiv-NYAI/db/`) are not yet normalized in CLO. | Sangyan / Ansh | `PARTIAL` |
| **GAP-CORPUS-04** | Unresolved External Statutory References | `doc-in-companies-act-1956` (referenced by `REPLACES` in Companies Act 2013) and unregistered MDU target `BHIV-DS-LEGAL-IT-ACT-2000-001` are flagged explicitly as unresolved external targets rather than fabricated. | Nupur (MDU) / Ansh | `BLOCKED` |
| **GAP-CORPUS-05** | Missing Case-Law Binding for Data Protection / Governance | `bhiv-NYAI` has `23` loaded judicial cases in `backend/data/caselaw/`, whereas CLO's corpus carries statutes only (Supreme Court/High Court interpretations flagged in `limitations[]`). | Sangyan / Riddhi | `UNKNOWN` |
| **GAP-CORPUS-06** | Upstream MDU Live Registry Write | MDU registry (`https://parakosha.blackholeinfiverse.com`) remains unseeded for `LEGAL` until Nupur supervises the `BHIV-DS-LEGAL-TEST-PILOT-001` pilot execution. | Nupur (MDU) | `BLOCKED` |
