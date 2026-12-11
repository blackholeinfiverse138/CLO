"""
Canonical Legal Knowledge Normalization, Validation, and NYAI Integration Tests.

Covers Day 2 & Day 3 requirements:
- Normalized legal record generation across all 8 canonical statutes (27 verbatim passages)
- Separate publication/effective/superseded dates & explicit jurisdiction guarantees
- Negative validation cases: cycle detection, inverted dates, duplicate IDs,
  undisclosed UNSPECIFIED jurisdiction, hash tampering
- Real HTTP contract & gap preservation in NyaiRetrievalAdapter (MockTransport + fail-closed checks)
"""

from __future__ import annotations

import json
import uuid
from typing import Any, Dict, List

import httpx
import pytest

from clo.adapters.nyai_adapter import NyaiRetrievalAdapter
from clo.registry.normalizer import (
    NormalizedLegalRecord,
    compute_sha256_text,
    derive_nyai_asset_id,
    normalize_canonical_records,
    to_nyai_asset_payload,
    to_nyai_graph_payloads,
    to_nyai_ingest_payload,
    validate_normalized_records,
)


def test_normalize_all_canonical_records_and_validate() -> None:
    """All 8 verified statutes and 24 provisions normalize & pass integrity validation."""
    records = normalize_canonical_records(ingestion_run_id="run-test-norm-001")
    assert len(records) == 8

    report = validate_normalized_records(records)
    assert report.valid is True
    assert report.error_count == 0
    assert report.total_records == 8
    assert report.total_provisions == 27

    by_src = {rec.source_id: rec for rec in records}

    # Explicit jurisdiction & separate temporal fields
    dpdp = by_src["doc-in-dpdp-act-2023"]
    assert dpdp.jurisdiction == "India"
    assert dpdp.publication_date == "2023-08-11"
    assert dpdp.effective_date == "2023-08-11"
    assert dpdp.superseded_date is None
    assert dpdp.nyai_asset_id == derive_nyai_asset_id(dpdp.record_id)
    assert any("STAGED_FUTURE_COMMENCEMENT" in g for g in dpdp.known_gaps)

    # Superseded Rules 2011 retains exact distinct superseded_date & reverse link
    rules_2011 = by_src["doc-in-it-intermediary-rules-2011"]
    assert rules_2011.publication_date == "2011-04-11"
    assert rules_2011.effective_date == "2011-04-11"
    assert rules_2011.superseded_date == "2021-02-25"
    assert rules_2011.version_status == "superseded"
    assert "doc-in-it-rules-2021" in rules_2011.superseded_by

    # Unresolved external Companies Act 1956 target must be flagged in known_gaps
    companies = by_src["doc-in-companies-act-2013"]
    assert any("doc-in-companies-act-1956" in g for g in companies.known_gaps)


def test_validator_rejects_inverted_dates_duplicate_ids_and_hash_tamper() -> None:
    """Validator must emit errors for inverted dates, duplicate IDs, and SHA-256 mismatch."""
    records = normalize_canonical_records(ingestion_run_id="run-test-neg-001")
    dpdp_copy = records[0].model_copy(deep=True)
    # Inverted date: effective_date earlier than publication_date
    dpdp_copy.publication_date = "2025-01-01"
    dpdp_copy.effective_date = "2024-01-01"
    # Hash tamper on provision text without updating hash
    dpdp_copy.provisions[0].text = "Tampered statutory text"

    # Duplicate record ID
    dup_rec = records[1].model_copy(deep=True)
    dup_rec.record_id = dpdp_copy.record_id

    report = validate_normalized_records([dpdp_copy, dup_rec])
    codes = {issue.code for issue in report.issues if issue.severity == "error"}
    assert report.valid is False
    assert "DATE_ORDER_VIOLATION" in codes
    assert "PROVISION_HASH_MISMATCH" in codes
    assert "DOCUMENT_HASH_MISMATCH" in codes
    assert "DUPLICATE_RECORD_ID" in codes


def test_validator_detects_supersession_cycles_and_undisclosed_unspecified_jurisdiction() -> None:
    """Supersession cycles and undisclosed UNSPECIFIED jurisdiction fail validation."""
    records = normalize_canonical_records(ingestion_run_id="run-test-cycle-001")
    rec_a = records[0].model_copy(deep=True)
    rec_b = records[1].model_copy(deep=True)

    # Inject cycle rec_a -> REPLACES -> rec_b -> REPLACES -> rec_a
    from clo.registry.normalizer import NormalizedRelation

    rec_a.relations.append(
        NormalizedRelation(
            relation_type="REPLACES",
            target_document_id=rec_b.source_id,
            effective_date="2025-01-01",
            description="Synthetic cycle A->B",
            resolved_in_corpus=True,
        )
    )
    rec_b.relations.append(
        NormalizedRelation(
            relation_type="REPLACES",
            target_document_id=rec_a.source_id,
            effective_date="2025-01-02",
            description="Synthetic cycle B->A",
            resolved_in_corpus=True,
        )
    )
    # Undisclosed UNSPECIFIED jurisdiction
    rec_a.jurisdiction = "UNSPECIFIED"
    rec_a.known_gaps = []

    report = validate_normalized_records([rec_a, rec_b])
    codes = {issue.code for issue in report.issues if issue.severity == "error"}
    assert report.valid is False
    assert "SUPERSESSION_CYCLE" in codes
    assert "UNDISCLOSED_UNSPECIFIED_JURISDICTION" in codes


def test_validator_manifest_check_passes_when_matching_and_errors_on_missing() -> None:
    """When Sangyan manifest source IDs are supplied, missing IDs raise an error."""
    records = normalize_canonical_records(ingestion_run_id="run-test-manifest")
    full_ids = {r.source_id for r in records}

    ok_report = validate_normalized_records(records, corpus_manifest_ids=full_ids)
    assert ok_report.valid is True
    assert not any(i.code == "SANGYAN_MANIFEST_NOT_PROVIDED" for i in ok_report.issues)

    partial_ids = full_ids - {"doc-in-dpdp-act-2023"}
    bad_report = validate_normalized_records(records, corpus_manifest_ids=partial_ids)
    assert bad_report.valid is False
    assert any(
        i.code == "UNRESOLVED_SANGYAN_MANIFEST_ID" and i.record_id == "BHIV-DS-LEGAL-DPDP-ACT-2023-001"
        for i in bad_report.issues
    )


def test_nyai_payload_mappers_preserve_knowledge_v1_contract() -> None:
    """Verify payload mapping to NYAI RegisterAssetRequest, IngestRequest, and /graph/*."""
    records = normalize_canonical_records(ingestion_run_id="run-test-map")
    dpdp = next(r for r in records if r.source_id == "doc-in-dpdp-act-2023")

    asset_payload = to_nyai_asset_payload(dpdp)
    assert asset_payload["asset_id"] == dpdp.nyai_asset_id
    assert asset_payload["jurisdiction"] == "India"
    assert asset_payload["domain"] == "legal"
    assert asset_payload["content"]["publication_date"] == "2023-08-11"
    assert asset_payload["content"]["record_id"] == "BHIV-DS-LEGAL-DPDP-ACT-2023-001"

    ingest_payload = to_nyai_ingest_payload(dpdp, actor="ansh-test")
    assert ingest_payload["actor"] == "ansh-test"
    assert ingest_payload["existing_asset_id"] == dpdp.nyai_asset_id
    assert ingest_payload["document"]["id"] == dpdp.record_id

    entities, relationships = to_nyai_graph_payloads(records)
    assert len(entities) == 8
    assert all(e["entity_type"] == "Statute" for e in entities)
    assert any(r["relationship_type"] == "REPLACES" for r in relationships)
    assert any(r["relationship_type"] == "AMENDS" for r in relationships)


def test_nyai_adapter_fail_closed_when_remote_key_missing(monkeypatch) -> None:
    """Remote NyaiRetrievalAdapter without NYAI_API_KEY must fail closed with PermissionError."""
    monkeypatch.delenv("NYAI_API_KEY", raising=False)
    monkeypatch.delenv("ECOSYSTEM_READ_API_KEY", raising=False)
    adapter = NyaiRetrievalAdapter(nyai_url="https://example-nyai.invalid")
    records = normalize_canonical_records(ingestion_run_id="run-test-auth")

    with pytest.raises(PermissionError, match="NYAI_API_KEY_NOT_CONFIGURED"):
        adapter.register_priority_record(records[0])

    with pytest.raises(PermissionError, match="NYAI_API_KEY_NOT_CONFIGURED"):
        adapter.list_knowledge_assets()


def test_nyai_adapter_sync_and_retrieval_via_mock_transport() -> None:
    """
    Exercise NyaiRetrievalAdapter full HTTP round-trip (registration, graph entities,
    graph relationships, integrity check, /knowledge/assets search, and /nyaya/query gap surfacing).
    """
    records = normalize_canonical_records(ingestion_run_id="run-test-http")
    runtime_key = f"test-nyai-key-{uuid.uuid4().hex}"

    stored_assets: Dict[str, Dict[str, Any]] = {}
    stored_entities: Dict[str, Dict[str, Any]] = {}
    stored_rels: List[Dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path not in ("/health", "/health/ready"):
            if request.headers.get("X-API-Key") != runtime_key:
                return httpx.Response(401, json={"detail": "Unauthorized"})

        path = request.url.path
        if request.method == "GET" and path == "/health":
            return httpx.Response(200, json={"status": "healthy"})
        if request.method == "GET" and path == "/health/ready":
            return httpx.Response(200, json={"status": "ready"})

        if request.method == "POST" and path == "/knowledge/assets":
            body = json.loads(request.content.decode("utf-8"))
            aid = body["asset_id"]
            c_hash = compute_sha256_text(json.dumps(body["content"], sort_keys=True))
            asset_obj = {
                "identity": {
                    "asset_id": aid,
                    "version_id": f"ver-{aid[:8]}",
                    "version_number": 1,
                    "schema_version": "knowledge_v1",
                },
                "metadata": {
                    "title": body["title"],
                    "jurisdiction": body["jurisdiction"],
                    "domain": body["domain"],
                    "source_attribution": body["source_attribution"],
                    "tags": body["tags"],
                },
                "content": body["content"],
                "integrity": {"content_hash": c_hash},
                "governance": {"approval_status": "PENDING", "evidence_id": f"ev-{aid[:8]}"},
            }
            stored_assets[aid] = asset_obj
            return httpx.Response(
                200,
                json={
                    "asset_id": aid,
                    "version_id": asset_obj["identity"]["version_id"],
                    "trace_id": asset_obj["governance"]["evidence_id"],
                    "version_number": 1,
                },
            )

        if request.method == "GET" and path == "/knowledge/assets":
            domain = request.url.params.get("domain")
            jur = request.url.params.get("jurisdiction")
            items = list(stored_assets.values())
            if domain:
                items = [a for a in items if a["metadata"]["domain"] == domain]
            if jur:
                items = [a for a in items if a["metadata"]["jurisdiction"] == jur]
            return httpx.Response(200, json={"assets": items, "total": len(items), "limit": 200, "offset": 0})

        if request.method == "GET" and path.startswith("/knowledge/assets/") and path.endswith("/integrity"):
            aid = path.split("/")[3]
            if aid not in stored_assets:
                return httpx.Response(404, json={"status": "NOT_FOUND"})
            c_hash = stored_assets[aid]["integrity"]["content_hash"]
            return httpx.Response(
                200,
                json={"asset_id": aid, "verified": True, "status": "VERIFIED", "content_hash": c_hash, "expected_hash": c_hash},
            )

        if request.method == "GET" and path.startswith("/knowledge/assets/"):
            aid = path.split("/")[3]
            if aid not in stored_assets:
                return httpx.Response(404, json={"error_code": "ASSET_NOT_FOUND"})
            return httpx.Response(200, json=stored_assets[aid])

        if request.method == "GET" and path == "/graph/entities":
            items = list(stored_entities.values())
            return httpx.Response(200, json={"entities": items, "total": len(items), "limit": 500, "offset": 0})

        if request.method == "POST" and path == "/graph/entities":
            body = json.loads(request.content.decode("utf-8"))
            eid = f"ent-{len(stored_entities) + 1}"
            ent = {"entity_id": eid, **body}
            stored_entities[eid] = ent
            return httpx.Response(200, json=ent)

        if request.method == "POST" and path == "/graph/relationships":
            body = json.loads(request.content.decode("utf-8"))
            rel = {"relationship_id": f"rel-{len(stored_rels) + 1}", **body}
            stored_rels.append(rel)
            return httpx.Response(200, json=rel)

        if request.method == "POST" and path == "/nyaya/query":
            return httpx.Response(
                200,
                json={
                    "trace_id": request.headers.get("X-Trace-Id", "t-mock"),
                    "jurisdiction": "India",
                    "domain": "cyber",
                    "confidence": {"overall": 0.65},
                    "statutes": [
                        {"act": "Digital Personal Data Protection Act", "year": 0, "section": "Section 6", "title": "Consent"}
                    ],
                    "determinism_proof": {"hash": "abc123"},
                },
            )

        return httpx.Response(404, json={"detail": f"Unhandled mock path: {path}"})

    client = httpx.Client(base_url="http://nyai-mock.local", transport=httpx.MockTransport(handler))
    adapter = NyaiRetrievalAdapter(
        nyai_url="http://nyai-mock.local",
        api_key=runtime_key,
        read_api_key=runtime_key,
        http_client=client,
    )

    health = adapter.check_health()
    assert health["reachable"] is True

    sync_res = adapter.sync_priority_records_to_nyai(records, sync_graph=True)
    assert sync_res["assets_registered"] == 8
    assert sync_res["entities_created"] == 8
    assert sync_res["relationships_created"] > 0

    # Idempotent second pass creates nothing duplicate
    sync_res_2 = adapter.sync_priority_records_to_nyai(records, sync_graph=True)
    assert sync_res_2["assets_registered"] == 0
    assert sync_res_2["assets_already_present"] == 8
    assert sync_res_2["entities_created"] == 0

    ret = adapter.retrieve_with_knowledge_metadata(
        query="DPDP consent personal data commencement",
        jurisdiction="India",
        domain="legal",
        include_nyaya_query=True,
        verify_integrity=True,
    )
    assert ret["retrieval_mode"] == "NYAI_KNOWLEDGE_V1_HTTP"
    assert ret["total_matched"] >= 1
    first = ret["matched_records"][0]
    assert first["source_id"] == "doc-in-dpdp-act-2023"
    assert first["version"] == "1.0.0"
    assert first["effective_date"] == "2023-08-11"
    assert first["jurisdiction"] == "India"
    assert first["version_status"] == "transitional"
    assert first["integrity_verified"] is True
    # Must surface SCR-02 gap observed from /nyaya/query StatuteSchema
    assert any("SCR-02_NYAYA_STATUTE_SCHEMA_GAP" in g for g in ret["known_gaps"])
