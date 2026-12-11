"""
Normalized Canonical Legal Record Builder, Validator, and NYAI Payload Mapper.

Implements Day 2 Block 1 of the Ansh Legal Knowledge Workstream:
- Maps LegalDocument & LegalPassage into all Section 5 semantic fields without
  silently mutating clo.schemas.models.
- Preserves distinct temporal fields (publication_date, effective_date, superseded_date).
- Keeps jurisdiction explicit (UNSPECIFIED if absent; never inferred).
- Generates deterministic MDU dataset IDs and UUIDv5 NYAI asset identifiers.
- Validates ID uniqueness, required fields, date consistency, DAG acyclicity,
  unresolved link disclosures, and SHA-256 integrity.
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import uuid
from typing import Any, Dict, List, Literal, Optional, Set, Tuple

from pydantic import BaseModel, Field

from ..schemas.models import DocumentStatus, LegalDocument, RelationType
from .registry import CanonicalLegalRegistry

# Fixed deterministic UUIDv5 namespace for CLO -> NYAI KnowledgeAsset IDs.
BHIV_LEGAL_ASSET_NAMESPACE = uuid.uuid5(
    uuid.NAMESPACE_URL,
    "https://bhiv.blackholeinfiverse.com/legal/knowledge",
)

# Explicit taxonomy metadata per verified canonical instrument (aligned with docs/clo/04-organisation.md).
_INSTRUMENT_TAXONOMY: Dict[str, Dict[str, Any]] = {
    "doc-in-dpdp-act-2023": {
        "document_type": "Primary Central Statute",
        "authority_level": "primary_central_statute",
        "subject_area": "data_protection",
        "instrument_slug": "dpdp_act_2023",
        "applicability_scope": "Digital personal data processing within India and specified extraterritorial profiling/offering",
        "relevant_entity_types": ["Data Principal", "Data Fiduciary", "Significant Data Fiduciary", "Consent Manager", "Data Protection Board of India"],
    },
    "doc-in-it-act-2000": {
        "document_type": "Primary Central Statute",
        "authority_level": "primary_central_statute",
        "subject_area": "cyber_and_it",
        "instrument_slug": "it_act_2000",
        "applicability_scope": "Electronic governance, digital signatures, cyber contraventions, and electronic commerce across India",
        "relevant_entity_types": ["Originator", "Addressee", "Intermediary", "Body Corporate", "Certifying Authority"],
    },
    "doc-in-it-amendment-act-2008": {
        "document_type": "Primary Amending Central Statute",
        "authority_level": "primary_amending_statute",
        "subject_area": "cyber_and_it",
        "instrument_slug": "it_amendment_act_2008",
        "applicability_scope": "Substantive amendments to Information Technology Act, 2000 including sensitive personal data compensation and intermediary liability",
        "relevant_entity_types": ["Body Corporate", "Intermediary", "Service Provider"],
    },
    "doc-in-it-rules-2021": {
        "document_type": "Subordinate Delegated Legislation",
        "authority_level": "subordinate_delegated_rules",
        "subject_area": "intermediary_liability",
        "instrument_slug": "it_rules_2021",
        "applicability_scope": "Due diligence obligations of intermediaries and Significant Social Media Intermediaries under IT Act Sec 79/87",
        "relevant_entity_types": ["Intermediary", "Social Media Intermediary", "Significant Social Media Intermediary", "Grievance Officer"],
    },
    "doc-in-it-intermediary-rules-2011": {
        "document_type": "Subordinate Delegated Legislation",
        "authority_level": "subordinate_delegated_rules",
        "subject_area": "intermediary_liability",
        "instrument_slug": "it_intermediary_rules_2011",
        "applicability_scope": "Historical intermediary due diligence rules superseded w.e.f. 2021-02-25",
        "relevant_entity_types": ["Intermediary"],
    },
    "doc-in-spdi-rules-2011": {
        "document_type": "Subordinate Delegated Legislation",
        "authority_level": "subordinate_delegated_rules",
        "subject_area": "data_security_standards",
        "instrument_slug": "spdi_rules_2011",
        "applicability_scope": "Sensitive personal data or information collection, privacy policy, and IS/ISO/IEC 27001 reasonable security practices",
        "relevant_entity_types": ["Body Corporate", "Provider of Information"],
    },
    "doc-in-companies-act-2013": {
        "document_type": "Primary Central Statute",
        "authority_level": "primary_central_statute",
        "subject_area": "corporate_governance",
        "instrument_slug": "companies_act_2013",
        "applicability_scope": "Incorporation, fiduciary director duties, financial statements, and audit committees of companies in India",
        "relevant_entity_types": ["Company", "Board of Directors", "Director", "Audit Committee"],
    },
    "doc-in-contract-act-1872": {
        "document_type": "Primary Central Statute",
        "authority_level": "primary_central_statute",
        "subject_area": "commercial_contracts",
        "instrument_slug": "contract_act_1872",
        "applicability_scope": "Contract formation, lawful consideration, unlawful object, and breach damages in India",
        "relevant_entity_types": ["Promisor", "Promisee", "Contracting Party"],
    },
}

_STATUS_TO_NORMALIZED: Dict[DocumentStatus, str] = {
    DocumentStatus.CURRENT: "current",
    DocumentStatus.AMENDED: "amended",
    DocumentStatus.SUPERSEDED: "superseded",
    DocumentStatus.REPEALED: "repealed",
    DocumentStatus.TRANSITIONAL: "transitional",
    DocumentStatus.PENDING_COMMENCEMENT: "pending_commencement",
    DocumentStatus.UNKNOWN: "unknown",
}

_JURISDICTION_ISO = {
    "india": "IN",
    "unspecified": "UNSPECIFIED",
}


def compute_sha256_text(text: str) -> str:
    """Compute canonical UTF-8 SHA-256 hex digest over exact raw text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def derive_nyai_asset_id(record_id: str) -> str:
    """Derive a deterministic UUIDv5 KnowledgeAsset identifier from MDU dataset ID."""
    return str(uuid.uuid5(BHIV_LEGAL_ASSET_NAMESPACE, f"urn:bhiv:mdu:{record_id}"))


def _parse_iso_date(value: Optional[str]) -> Optional[datetime.date]:
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None


class NormalizedProvision(BaseModel):
    """Normalized passage reference carrying verbatim statutory text and exact SHA-256 digest."""

    section_id: str
    section_number: str
    heading: str
    text: str
    text_sha256: str
    enactment_date: Optional[str] = None
    effective_date: str
    amendment_history: Optional[str] = None
    keywords: List[str] = Field(default_factory=list)
    source_url: str


class NormalizedRelation(BaseModel):
    """Normalized legal version/amendment/supersession link."""

    relation_type: str
    target_document_id: str
    target_section: Optional[str] = None
    effective_date: str
    description: str
    resolved_in_corpus: bool


class NormalizedLegalRecord(BaseModel):
    """
    Normalized Legal Record mapping all Section 5 semantic items to approved CLO/MDU/NYAI slots.
    Non-binding reference metadata only; never implies legal determination.
    """

    # Identity
    record_id: str
    nyai_asset_id: str
    source_id: str
    title: str
    short_name: str
    document_type: str
    authority_level: str
    issuing_body: str
    subject_area: str
    taxonomy_path: str

    # Jurisdiction
    jurisdiction: str
    applicability_scope: str
    relevant_entity_types: List[str] = Field(default_factory=list)

    # Temporal (strictly separate dates)
    publication_date: str
    effective_date: str
    effective_period: str
    superseded_date: Optional[str] = None
    amendment_history: List[str] = Field(default_factory=list)

    # Versioning & Links
    version: str
    version_status: str
    supersedes: List[str] = Field(default_factory=list)
    superseded_by: List[str] = Field(default_factory=list)
    amendment_of: List[str] = Field(default_factory=list)
    amended_by: List[str] = Field(default_factory=list)
    relations: List[NormalizedRelation] = Field(default_factory=list)

    # Provenance
    source_url: str
    acquisition_date: str
    ingestion_run_id: str
    verification_status: str
    document_sha256: str
    produced_by: str

    # Content link (pointers + verbatim passages)
    provisions: List[NormalizedProvision] = Field(default_factory=list)

    # Quality & Gaps
    known_gaps: List[str] = Field(default_factory=list)
    verification_notes: str
    conflict_flags: List[str] = Field(default_factory=list)

    # Governance
    schema_version: str = "clo-normalized-v1"
    nyai_target_schema: str = "knowledge_v1"
    mdu_target_schema: str = "mdu-legal-proposal-v1"
    approval_status: str = "CLO_NORMALIZED_PENDING_NYAI_AND_MDU_PROMOTION"
    write_authority_note: str = (
        "Advisory knowledge record only (no binding legal determination); "
        "live MDU writes blocked pending Nupur supervisory approval."
    )


class RecordValidationIssue(BaseModel):
    """Single deterministic check finding emitted by validate_normalized_records."""

    severity: Literal["error", "warning"]
    code: str
    record_id: str
    message: str


class RecordValidationReport(BaseModel):
    """Validation summary across a normalized legal record batch."""

    valid: bool
    checked_at: str
    total_records: int
    total_provisions: int
    error_count: int
    warning_count: int
    issues: List[RecordValidationIssue] = Field(default_factory=list)


def _extract_superseded_date(
    doc: LegalDocument,
    corpus: Dict[str, LegalDocument],
) -> Tuple[Optional[str], List[str]]:
    """
    Derive instrument-level superseded_date only from explicit SUPERSEDED_BY/REPEALED_BY
    or incoming REPLACES links. Never merges publication or effective dates.
    """
    candidates: List[Tuple[str, str]] = []
    for rel in doc.relations:
        if rel.relation_type in (RelationType.SUPERSEDED_BY, RelationType.REPEALED_BY):
            candidates.append((rel.effective_date, rel.target_document_id))

    for other_id, other_doc in corpus.items():
        for rel in other_doc.relations:
            if rel.target_document_id == doc.document_id and rel.relation_type == RelationType.REPLACES:
                candidates.append((rel.effective_date, other_id))

    superseded_by = sorted({target for _, target in candidates})
    if not candidates:
        return None, []
    candidates.sort(key=lambda item: item[0])
    return candidates[0][0], superseded_by


def normalize_document(
    doc: LegalDocument,
    corpus: Dict[str, LegalDocument],
    ingestion_run_id: str,
    produced_by: str = "CLO_KNOWLEDGE_NORMALIZER_ANSH",
) -> NormalizedLegalRecord:
    """Normalize one CanonicalLegalRegistry LegalDocument into NormalizedLegalRecord."""
    meta = _INSTRUMENT_TAXONOMY.get(doc.document_id)
    gaps: List[str] = []

    raw_jurisdiction = (doc.jurisdiction or "").strip()
    if not raw_jurisdiction:
        jurisdiction = "UNSPECIFIED"
        gaps.append("UNSPECIFIED_JURISDICTION: Source document omitted jurisdiction; left UNSPECIFIED without inference.")
    else:
        jurisdiction = raw_jurisdiction

    if meta is None:
        document_type = "Statutory Instrument"
        authority_level = "unspecified_authority"
        subject_area = "general_law"
        instrument_slug = doc.document_id.replace("-", "_")
        applicability_scope = "Scope pending explicit taxonomy classification"
        relevant_entity_types: List[str] = []
        gaps.append(f"TAXONOMY_GAP: No explicit taxonomy entry registered for '{doc.document_id}'.")
    else:
        document_type = meta["document_type"]
        authority_level = meta["authority_level"]
        subject_area = meta["subject_area"]
        instrument_slug = meta["instrument_slug"]
        applicability_scope = meta["applicability_scope"]
        relevant_entity_types = list(meta["relevant_entity_types"])

    jur_code = _JURISDICTION_ISO.get(jurisdiction.lower(), jurisdiction.upper())
    taxonomy_path = f"{jur_code}/{authority_level}/{subject_area}/{instrument_slug}/{doc.version}"

    superseded_date, superseded_by = _extract_superseded_date(doc, corpus)
    effective_period = f"{doc.effective_date}/{superseded_date or 'open'}"

    supersedes: List[str] = []
    amendment_of: List[str] = []
    amended_by_set: Set[str] = set()
    conflict_flags: List[str] = []
    normalized_relations: List[NormalizedRelation] = []
    amendment_history: List[str] = []

    for rel in doc.relations:
        resolved = rel.target_document_id in corpus
        normalized_relations.append(
            NormalizedRelation(
                relation_type=rel.relation_type.value,
                target_document_id=rel.target_document_id,
                target_section=rel.target_section,
                effective_date=rel.effective_date,
                description=rel.description,
                resolved_in_corpus=resolved,
            )
        )
        if not resolved:
            gaps.append(
                f"UNRESOLVED_RELATION_TARGET: {rel.relation_type.value} points to '{rel.target_document_id}' which is absent from local canonical corpus."
            )
        if rel.relation_type == RelationType.REPLACES:
            supersedes.append(rel.target_document_id)
        elif rel.relation_type == RelationType.AMENDS:
            amendment_of.append(rel.target_document_id)
            conflict_flags.append(
                f"STATUTORY_AMENDMENT_LINK ({rel.effective_date}): amends {rel.target_document_id} ({rel.target_section or 'instrument-wide'})"
            )
        elif rel.relation_type == RelationType.AMENDED_BY:
            amended_by_set.add(rel.target_document_id)
            conflict_flags.append(
                f"AMENDED_OR_OMITTED_PROVISION ({rel.effective_date}): affected by {rel.target_document_id} ({rel.target_section or 'instrument-wide'})"
            )
        elif rel.relation_type == RelationType.TRANSITIONAL_TO:
            conflict_flags.append(
                f"TRANSITIONAL_REGIME ({rel.effective_date}): transitions with {rel.target_document_id}"
            )
        amendment_history.append(f"[{rel.relation_type.value} -> {rel.target_document_id} @ {rel.effective_date}] {rel.description}")

    # Back-propagate incoming AMENDS / REPLACES links for complete bi-directional traversal.
    for other_id, other_doc in corpus.items():
        for rel in other_doc.relations:
            if rel.target_document_id == doc.document_id and rel.relation_type == RelationType.AMENDS:
                amended_by_set.add(other_id)

    provisions: List[NormalizedProvision] = []
    for passage in doc.sections:
        provisions.append(
            NormalizedProvision(
                section_id=passage.section_id,
                section_number=passage.section_number,
                heading=passage.heading,
                text=passage.text,
                text_sha256=compute_sha256_text(passage.text),
                enactment_date=passage.enactment_date,
                effective_date=passage.effective_date,
                amendment_history=passage.amendment_history,
                keywords=list(passage.keywords),
                source_url=doc.source_url,
            )
        )
        if passage.amendment_history and passage.amendment_history not in amendment_history:
            amendment_history.append(f"[{passage.section_number}] {passage.amendment_history}")
        if passage.effective_date > doc.retrieval_date:
            gaps.append(
                f"STAGED_FUTURE_COMMENCEMENT: {passage.section_number} effective_date {passage.effective_date} is post-retrieval; status stays PENDING_COMMENCEMENT until reached."
            )

    # Known ecosystem/source gaps explicitly surfaced (Rule 2, Rule 5, Rule 12)
    gaps.append("SANGYAN_MANIFEST_UNLINKED: External Sangyan source acquisition manifest not present in repository; verified against official Gazette/IndiaCode/MCA/MeitY URLs in CLO corpus.")
    gaps.append(
        f"PARTIAL_STATUTORY_EXTRACTION: Contains {len(provisions)} priority verbatim passage(s) rather than full act text."
    )
    gaps.append(
        "MDU_LIVE_WRITE_BLOCKED: Live Parakosha MDU registration requires Nupur supervisory session and short-lived pilot API key."
    )

    return NormalizedLegalRecord(
        record_id=doc.mdu_dataset_id,
        nyai_asset_id=derive_nyai_asset_id(doc.mdu_dataset_id),
        source_id=doc.document_id,
        title=doc.title,
        short_name=doc.short_name,
        document_type=document_type,
        authority_level=authority_level,
        issuing_body=doc.issuing_authority,
        subject_area=subject_area,
        taxonomy_path=taxonomy_path,
        jurisdiction=jurisdiction,
        applicability_scope=applicability_scope,
        relevant_entity_types=relevant_entity_types,
        publication_date=doc.publication_date,
        effective_date=doc.effective_date,
        effective_period=effective_period,
        superseded_date=superseded_date,
        amendment_history=amendment_history,
        version=doc.version,
        version_status=_STATUS_TO_NORMALIZED.get(doc.status, "unknown"),
        supersedes=sorted(set(supersedes)),
        superseded_by=superseded_by,
        amendment_of=sorted(set(amendment_of)),
        amended_by=sorted(amended_by_set),
        relations=normalized_relations,
        source_url=doc.source_url,
        acquisition_date=doc.retrieval_date,
        ingestion_run_id=ingestion_run_id,
        verification_status="CLO_VERIFIED_OFFICIAL_SOURCE",
        document_sha256=doc.sha256_hash,
        produced_by=produced_by,
        provisions=provisions,
        known_gaps=gaps,
        verification_notes=(
            f"Normalized deterministically from CLO CanonicalLegalRegistry ({doc.document_id}) "
            f"with SHA-256 verified over concatenated verbatim passages and distinct temporal fields."
        ),
        conflict_flags=sorted(set(conflict_flags)),
    )


def normalize_canonical_records(
    registry: Optional[CanonicalLegalRegistry] = None,
    ingestion_run_id: Optional[str] = None,
    produced_by: str = "CLO_KNOWLEDGE_NORMALIZER_ANSH",
) -> List[NormalizedLegalRecord]:
    """Normalize all canonical statutory instruments in deterministic order."""
    reg = registry or CanonicalLegalRegistry()
    docs = sorted(reg.list_documents(), key=lambda d: d.document_id)
    corpus_map = {d.document_id: d for d in docs}
    run_id = ingestion_run_id or f"run-clo-norm-{datetime.now(timezone.utc).strftime('%Y%m%d')}"
    return [
        normalize_document(doc, corpus_map, ingestion_run_id=run_id, produced_by=produced_by)
        for doc in docs
    ]


def _detect_graph_cycles(edges: Dict[str, List[str]]) -> List[List[str]]:
    """Detect directed cycles in supersession or amendment graphs via DFS."""
    state: Dict[str, int] = {}  # 0=unvisited, 1=visiting, 2=done
    path: List[str] = []
    cycles: List[List[str]] = []

    def dfs(node: str) -> None:
        state[node] = 1
        path.append(node)
        for nxt in edges.get(node, []):
            if state.get(nxt, 0) == 1:
                idx = path.index(nxt)
                cycles.append(path[idx:] + [nxt])
            elif state.get(nxt, 0) == 0 and nxt in edges:
                dfs(nxt)
        path.pop()
        state[node] = 2

    for start in sorted(edges.keys()):
        if state.get(start, 0) == 0:
            dfs(start)
    return cycles


def validate_normalized_records(
    records: List[NormalizedLegalRecord],
    corpus_manifest_ids: Optional[Set[str]] = None,
) -> RecordValidationReport:
    """
    Validate normalized legal records against all Day 2 Block 1 integrity constraints:
    - Required fields non-empty
    - Uniqueness of record_id, nyai_asset_id, source_id, and global provision section_id
    - Valid ISO YYYY-MM-DD dates and consistent date ordering (effective >= publication, superseded >= effective)
    - Acyclic supersession & amendment graphs + dangling targets explicitly flagged in known_gaps
    - Explicit jurisdiction set (UNSPECIFIED allowed only when disclosed in known_gaps)
    - Recomputed SHA-256 digests match both passage and document hashes
    - Optional source_id resolvability against Sangyan's manifest when provided
    """
    issues: List[RecordValidationIssue] = []
    seen_record_ids: Set[str] = set()
    seen_asset_ids: Set[str] = set()
    seen_source_ids: Set[str] = set()
    seen_section_ids: Set[str] = set()
    known_source_ids = {rec.source_id for rec in records}

    supersession_edges: Dict[str, List[str]] = {}
    amendment_edges: Dict[str, List[str]] = {}
    total_provisions = 0

    for rec in records:
        # 1. Required fields & ID uniqueness
        required_pairs = [
            ("record_id", rec.record_id),
            ("nyai_asset_id", rec.nyai_asset_id),
            ("source_id", rec.source_id),
            ("title", rec.title),
            ("issuing_body", rec.issuing_body),
            ("jurisdiction", rec.jurisdiction),
            ("publication_date", rec.publication_date),
            ("effective_date", rec.effective_date),
            ("version", rec.version),
            ("source_url", rec.source_url),
            ("document_sha256", rec.document_sha256),
        ]
        for field_name, val in required_pairs:
            if not val or not str(val).strip():
                issues.append(
                    RecordValidationIssue(
                        severity="error",
                        code="MISSING_REQUIRED_FIELD",
                        record_id=rec.record_id or rec.source_id or "UNKNOWN",
                        message=f"Required field '{field_name}' is empty.",
                    )
                )

        if not rec.provisions:
            issues.append(
                RecordValidationIssue(
                    severity="error",
                    code="MISSING_PROVISIONS",
                    record_id=rec.record_id,
                    message="Normalized record contains zero statutory provisions.",
                )
            )

        if rec.record_id in seen_record_ids:
            issues.append(
                RecordValidationIssue(
                    severity="error",
                    code="DUPLICATE_RECORD_ID",
                    record_id=rec.record_id,
                    message=f"Duplicate record_id '{rec.record_id}'.",
                )
            )
        seen_record_ids.add(rec.record_id)

        if rec.nyai_asset_id in seen_asset_ids:
            issues.append(
                RecordValidationIssue(
                    severity="error",
                    code="DUPLICATE_NYAI_ASSET_ID",
                    record_id=rec.record_id,
                    message=f"Duplicate nyai_asset_id '{rec.nyai_asset_id}'.",
                )
            )
        seen_asset_ids.add(rec.nyai_asset_id)

        if rec.source_id in seen_source_ids:
            issues.append(
                RecordValidationIssue(
                    severity="error",
                    code="DUPLICATE_SOURCE_ID",
                    record_id=rec.record_id,
                    message=f"Duplicate source_id '{rec.source_id}'.",
                )
            )
        seen_source_ids.add(rec.source_id)

        # 2. Jurisdiction explicitness
        if rec.jurisdiction.strip().upper() == "UNSPECIFIED":
            disclosed = any("UNSPECIFIED" in g.upper() for g in rec.known_gaps)
            issues.append(
                RecordValidationIssue(
                    severity="warning" if disclosed else "error",
                    code="UNSPECIFIED_JURISDICTION" if disclosed else "UNDISCLOSED_UNSPECIFIED_JURISDICTION",
                    record_id=rec.record_id,
                    message=(
                        "Jurisdiction is UNSPECIFIED and disclosed in known_gaps."
                        if disclosed
                        else "Jurisdiction is UNSPECIFIED but missing disclosure in known_gaps."
                    ),
                )
            )

        # 3. Date parsing & ordering
        pub_dt = _parse_iso_date(rec.publication_date)
        eff_dt = _parse_iso_date(rec.effective_date)
        sup_dt = _parse_iso_date(rec.superseded_date) if rec.superseded_date else None

        if pub_dt is None:
            issues.append(
                RecordValidationIssue(
                    severity="error",
                    code="INVALID_DATE_FORMAT",
                    record_id=rec.record_id,
                    message=f"Invalid publication_date '{rec.publication_date}'.",
                )
            )
        if eff_dt is None:
            issues.append(
                RecordValidationIssue(
                    severity="error",
                    code="INVALID_DATE_FORMAT",
                    record_id=rec.record_id,
                    message=f"Invalid effective_date '{rec.effective_date}'.",
                )
            )
        if rec.superseded_date and sup_dt is None:
            issues.append(
                RecordValidationIssue(
                    severity="error",
                    code="INVALID_DATE_FORMAT",
                    record_id=rec.record_id,
                    message=f"Invalid superseded_date '{rec.superseded_date}'.",
                )
            )

        if pub_dt and eff_dt and eff_dt < pub_dt:
            issues.append(
                RecordValidationIssue(
                    severity="error",
                    code="DATE_ORDER_VIOLATION",
                    record_id=rec.record_id,
                    message=f"effective_date ({rec.effective_date}) precedes publication_date ({rec.publication_date}).",
                )
            )

        if eff_dt and sup_dt and sup_dt < eff_dt:
            issues.append(
                RecordValidationIssue(
                    severity="error",
                    code="DATE_ORDER_VIOLATION",
                    record_id=rec.record_id,
                    message=f"superseded_date ({rec.superseded_date}) precedes effective_date ({rec.effective_date}).",
                )
            )

        # 4. Provisions integrity & hashes
        concatenated_text_parts: List[str] = []
        for prov in rec.provisions:
            total_provisions += 1
            if prov.section_id in seen_section_ids:
                issues.append(
                    RecordValidationIssue(
                        severity="error",
                        code="DUPLICATE_PROVISION_ID",
                        record_id=rec.record_id,
                        message=f"Duplicate provision section_id '{prov.section_id}'.",
                    )
                )
            seen_section_ids.add(prov.section_id)

            expected_text_hash = compute_sha256_text(prov.text)
            if prov.text_sha256 != expected_text_hash:
                issues.append(
                    RecordValidationIssue(
                        severity="error",
                        code="PROVISION_HASH_MISMATCH",
                        record_id=rec.record_id,
                        message=f"SHA-256 mismatch on provision '{prov.section_id}'.",
                    )
                )
            concatenated_text_parts.append(prov.text)

            p_eff = _parse_iso_date(prov.effective_date)
            p_enact = _parse_iso_date(prov.enactment_date) if prov.enactment_date else pub_dt
            if p_eff is None:
                issues.append(
                    RecordValidationIssue(
                        severity="error",
                        code="INVALID_PROVISION_DATE",
                        record_id=rec.record_id,
                        message=f"Invalid effective_date '{prov.effective_date}' on provision '{prov.section_id}'.",
                    )
                )
            elif p_enact and p_eff < p_enact:
                issues.append(
                    RecordValidationIssue(
                        severity="error",
                        code="PROVISION_DATE_ORDER_VIOLATION",
                        record_id=rec.record_id,
                        message=f"Provision '{prov.section_id}' effective_date ({prov.effective_date}) precedes enactment_date ({prov.enactment_date or rec.publication_date}).",
                    )
                )

        expected_doc_hash = compute_sha256_text("".join(concatenated_text_parts))
        if rec.provisions and rec.document_sha256 != expected_doc_hash:
            issues.append(
                RecordValidationIssue(
                    severity="error",
                    code="DOCUMENT_HASH_MISMATCH",
                    record_id=rec.record_id,
                    message="Document-level SHA-256 does not match concatenated verbatim provisions.",
                )
            )

        # 5. Links & cycle graph construction
        sup_targets: List[str] = []
        amd_targets: List[str] = []
        for rel in rec.relations:
            if _parse_iso_date(rel.effective_date) is None:
                issues.append(
                    RecordValidationIssue(
                        severity="error",
                        code="INVALID_RELATION_DATE",
                        record_id=rec.record_id,
                        message=f"Invalid relation effective_date '{rel.effective_date}' for {rel.target_document_id}.",
                    )
                )
            if rel.target_document_id not in known_source_ids:
                disclosed = any(rel.target_document_id in g for g in rec.known_gaps)
                issues.append(
                    RecordValidationIssue(
                        severity="warning" if disclosed else "error",
                        code="DANGLING_RELATION_TARGET" if disclosed else "UNDISCLOSED_DANGLING_RELATION_TARGET",
                        record_id=rec.record_id,
                        message=(
                            f"Relation '{rel.relation_type}' references external/unloaded target '{rel.target_document_id}' (disclosed in known_gaps)."
                            if disclosed
                            else f"Relation '{rel.relation_type}' references missing target '{rel.target_document_id}' without known_gaps disclosure."
                        ),
                    )
                )
            if rel.relation_type == RelationType.REPLACES.value:
                sup_targets.append(rel.target_document_id)
            elif rel.relation_type == RelationType.AMENDS.value:
                amd_targets.append(rel.target_document_id)

        supersession_edges[rec.source_id] = sup_targets
        amendment_edges[rec.source_id] = amd_targets

        # 6. Optional Sangyan source manifest check
        if corpus_manifest_ids is not None and rec.source_id not in corpus_manifest_ids:
            issues.append(
                RecordValidationIssue(
                    severity="error",
                    code="UNRESOLVED_SANGYAN_MANIFEST_ID",
                    record_id=rec.record_id,
                    message=f"source_id '{rec.source_id}' not resolvable in Sangyan manifest.",
                )
            )

    if corpus_manifest_ids is None:
        issues.append(
            RecordValidationIssue(
                severity="warning",
                code="SANGYAN_MANIFEST_NOT_PROVIDED",
                record_id="CORPUS",
                message="External Sangyan source manifest not present in repository; manifest resolvability marked UNKNOWN.",
            )
        )

    for cycle in _detect_graph_cycles(supersession_edges):
        issues.append(
            RecordValidationIssue(
                severity="error",
                code="SUPERSESSION_CYCLE",
                record_id=cycle[0],
                message=f"Cycle detected in supersession/replacement graph: {' -> '.join(cycle)}.",
            )
        )

    for cycle in _detect_graph_cycles(amendment_edges):
        issues.append(
            RecordValidationIssue(
                severity="error",
                code="AMENDMENT_CYCLE",
                record_id=cycle[0],
                message=f"Cycle detected in amendment graph: {' -> '.join(cycle)}.",
            )
        )

    error_count = sum(1 for item in issues if item.severity == "error")
    warning_count = sum(1 for item in issues if item.severity == "warning")

    return RecordValidationReport(
        valid=(error_count == 0),
        checked_at=datetime.now(timezone.utc).isoformat(),
        total_records=len(records),
        total_provisions=total_provisions,
        error_count=error_count,
        warning_count=warning_count,
        issues=issues,
    )


def to_nyai_asset_payload(record: NormalizedLegalRecord) -> Dict[str, Any]:
    """
    Map a NormalizedLegalRecord to NYAI POST /knowledge/assets (`RegisterAssetRequest`).
    All unindexed Section 5 fields travel safely inside approved `content` JSON (no schema mutation).
    """
    tags = sorted(
        {
            record.source_id,
            record.record_id,
            record.authority_level,
            record.subject_area,
            f"status:{record.version_status}",
            f"version:{record.version}",
        }
    )
    return {
        "asset_id": record.nyai_asset_id,
        "title": record.title,
        "jurisdiction": record.jurisdiction,
        "domain": "legal",
        "source_attribution": record.source_url,
        "author": record.issuing_body,
        "description": (
            f"{record.short_name} ({record.record_id}) | Status: {record.version_status} | "
            f"Pub: {record.publication_date} | Eff: {record.effective_date}"
            + (f" | Superseded: {record.superseded_date}" if record.superseded_date else "")
        ),
        "tags": tags,
        "content": record.model_dump(),
    }


def to_nyai_ingest_payload(
    record: NormalizedLegalRecord,
    actor: str = "clo-normalizer",
) -> Dict[str, Any]:
    """
    Map a NormalizedLegalRecord to NYAI POST /knowledge/ingest (`IngestRequest`).
    Matches backend/ingestion/pipeline.py `ingest_clo_document(...)` expectations.
    """
    return {
        "document": {
            "id": record.record_id,
            "asset_id": record.nyai_asset_id,
            "title": record.title,
            "text": "\n\n".join(f"{p.section_number} ({p.heading}): {p.text}" for p in record.provisions),
            "normalized_record": record.model_dump(),
        },
        "actor": actor,
        "jurisdiction": record.jurisdiction,
        "domain": "legal",
        "source_attribution": record.source_url,
        "existing_asset_id": record.nyai_asset_id,
    }


def to_nyai_graph_payloads(
    records: List[NormalizedLegalRecord],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Map NormalizedLegalRecords to NYAI /graph/entities & /graph/relationships payloads.
    Uses source_id as stable graph node reference alongside linked nyai_asset_id.
    """
    entities: List[Dict[str, Any]] = []
    relationships: List[Dict[str, Any]] = []
    by_source = {rec.source_id: rec for rec in records}

    for rec in records:
        entities.append(
            {
                "entity_type": "Statute",
                "label": rec.short_name,
                "asset_id": rec.nyai_asset_id,
                "attributes": {
                    "record_id": rec.record_id,
                    "source_id": rec.source_id,
                    "title": rec.title,
                    "jurisdiction": rec.jurisdiction,
                    "authority_level": rec.authority_level,
                    "publication_date": rec.publication_date,
                    "effective_date": rec.effective_date,
                    "superseded_date": rec.superseded_date,
                    "version": rec.version,
                    "version_status": rec.version_status,
                },
            }
        )

        for rel in rec.relations:
            if rel.target_document_id in by_source:
                relationships.append(
                    {
                        "source_id": rec.source_id,
                        "target_source_id": rel.target_document_id,
                        "relationship_type": rel.relation_type,
                        "weight": 1.0,
                        "attributes": {
                            "effective_date": rel.effective_date,
                            "target_section": rel.target_section,
                            "description": rel.description,
                            "source_record_id": rec.record_id,
                            "target_record_id": by_source[rel.target_document_id].record_id,
                        },
                    }
                )

    return entities, relationships
