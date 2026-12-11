"""
NYAI Knowledge & Retrieval Runtime Adapter (Day 2 Block 2).

Connects CLO's normalized canonical legal records to the EXISTING bhiv-NYAI HTTP runtime
(`/knowledge/*`, `/graph/*`, `/nyaya/query`) without creating any parallel RAG, vector DB,
or shadow legal store.

Rules enforced:
- Uses NYAI's documented APIs and `knowledge_v1` / `/graph/*` / `tantra_v3` contracts.
- Fail-closed credential handling for remote calls when `NYAI_API_KEY` /
  `ECOSYSTEM_READ_API_KEY` is not configured.
- Preserves and surfaces `known_gaps[]` (including `/nyaya/query` `StatuteSchema`
  metadata loss tracked under SCR-02).
- Never issues binding legal determinations.
"""

from __future__ import annotations

import os
import re
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple

import httpx

from ..registry.normalizer import (
    NormalizedLegalRecord,
    to_nyai_asset_payload,
    to_nyai_graph_payloads,
    to_nyai_ingest_payload,
)

_QUERY_STOP_WORDS = {
    "what", "which", "when", "where", "who", "whom", "this", "that", "these", "those",
    "the", "and", "for", "with", "under", "from", "into", "about", "does", "are", "is",
    "in", "on", "of", "to", "by", "or", "as", "an", "law", "act", "section", "rule",
}

_VALID_NYAYA_DOMAINS = {"criminal", "civil", "family", "commercial", "constitutional"}
_VALID_NYAYA_JURISDICTIONS = {"India", "UK", "UAE"}


class NyaiRetrievalAdapter:
    """HTTP client adapter bridging CLO legal knowledge records with the existing NYAI runtime."""

    def __init__(
        self,
        nyai_url: Optional[str] = None,
        api_key: Optional[str] = None,
        read_api_key: Optional[str] = None,
        timeout_seconds: float = 10.0,
        http_client: Optional[httpx.Client] = None,
    ):
        self.nyai_url = (nyai_url or os.getenv("CLO_NYAI_URL") or "http://127.0.0.1:8000").rstrip("/")
        self.api_key = api_key if api_key is not None else (os.getenv("NYAI_API_KEY") or "")
        self.read_api_key = (
            read_api_key
            if read_api_key is not None
            else (os.getenv("ECOSYSTEM_READ_API_KEY") or self.api_key)
        )
        self.timeout_seconds = timeout_seconds
        self._http_client = http_client

    def _build_headers(self, trace_id: Optional[str] = None, read_only: bool = False) -> Dict[str, str]:
        headers: Dict[str, str] = {
            "X-Trace-Id": trace_id or f"clo-nyai-{uuid.uuid4().hex[:12]}",
        }
        key = (self.read_api_key or self.api_key) if read_only else self.api_key
        if key:
            headers["X-API-Key"] = key
        return headers

    def _require_remote_credentials(self, read_only: bool = False) -> None:
        if self._http_client is not None:
            return
        key = (self.read_api_key or self.api_key) if read_only else self.api_key
        if not key:
            raise PermissionError(
                "NYAI_API_KEY_NOT_CONFIGURED: Fail-closed — configure NYAI_API_KEY "
                "(or ECOSYSTEM_READ_API_KEY for read endpoints) before calling remote NYAI."
            )

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        json_body: Optional[Dict[str, Any]] = None,
        trace_id: Optional[str] = None,
        read_only: bool = False,
        requires_auth: bool = True,
        max_retries_429: int = 2,
    ) -> httpx.Response:
        if requires_auth:
            self._require_remote_credentials(read_only=read_only)
        headers = self._build_headers(trace_id=trace_id, read_only=read_only) if requires_auth else {
            "X-Trace-Id": trace_id or f"clo-nyai-{uuid.uuid4().hex[:12]}"
        }

        for attempt in range(max_retries_429 + 1):
            if self._http_client is not None:
                res = self._http_client.request(
                    method,
                    path,
                    params=params,
                    json=json_body,
                    headers=headers,
                )
            else:
                with httpx.Client(base_url=self.nyai_url, timeout=self.timeout_seconds) as client:
                    res = client.request(
                        method,
                        path,
                        params=params,
                        json=json_body,
                        headers=headers,
                    )

            if res.status_code != 429 or attempt >= max_retries_429:
                return res

            retry_after_raw = res.headers.get("Retry-After", "1")
            try:
                delay = min(max(float(retry_after_raw), 0.1), 2.0)
            except ValueError:
                delay = 1.0
            time.sleep(delay)

        return res

    def check_health(self, trace_id: Optional[str] = None) -> Dict[str, Any]:
        """Inspect NYAI /health and /health/ready without requiring authentication."""
        try:
            health_res = self._request("GET", "/health", trace_id=trace_id, requires_auth=False)
            ready_res = self._request("GET", "/health/ready", trace_id=trace_id, requires_auth=False)
            return {
                "nyai_url": self.nyai_url,
                "reachable": health_res.status_code == 200,
                "health_status_code": health_res.status_code,
                "ready_status_code": ready_res.status_code,
                "health": health_res.json() if health_res.headers.get("content-type", "").startswith("application/json") else {},
                "ready": ready_res.json() if ready_res.headers.get("content-type", "").startswith("application/json") else {},
                "credentials_configured": bool(self.api_key or self.read_api_key),
            }
        except Exception as exc:
            return {
                "nyai_url": self.nyai_url,
                "reachable": False,
                "status": "BLOCKED_OR_UNREACHABLE",
                "error": str(exc),
                "credentials_configured": bool(self.api_key or self.read_api_key),
            }

    def register_priority_record(
        self,
        record: NormalizedLegalRecord,
        trace_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Register one normalized record into NYAI via POST /knowledge/assets."""
        payload = to_nyai_asset_payload(record)
        res = self._request(
            "POST",
            "/knowledge/assets",
            json_body=payload,
            trace_id=trace_id,
            read_only=False,
        )
        res.raise_for_status()
        return res.json()

    def ingest_priority_record(
        self,
        record: NormalizedLegalRecord,
        actor: str = "clo-normalizer",
        trace_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Ingest one normalized record into NYAI ingestion pipeline via POST /knowledge/ingest."""
        payload = to_nyai_ingest_payload(record, actor=actor)
        res = self._request(
            "POST",
            "/knowledge/ingest",
            json_body=payload,
            trace_id=trace_id,
            read_only=False,
        )
        res.raise_for_status()
        return res.json()

    def list_knowledge_assets(
        self,
        jurisdiction: Optional[str] = None,
        domain: Optional[str] = "legal",
        limit: int = 100,
        offset: int = 0,
        trace_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """List KnowledgeAssets persisted in existing NYAI store via GET /knowledge/assets."""
        params: Dict[str, Any] = {"limit": limit, "offset": offset}
        if jurisdiction:
            params["jurisdiction"] = jurisdiction
        if domain:
            params["domain"] = domain
        res = self._request(
            "GET",
            "/knowledge/assets",
            params=params,
            trace_id=trace_id,
            read_only=True,
        )
        res.raise_for_status()
        return res.json()

    def get_knowledge_asset(self, asset_id: str, trace_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Retrieve a single KnowledgeAsset by ID; returns None on HTTP 404."""
        res = self._request(
            "GET",
            f"/knowledge/assets/{asset_id}",
            trace_id=trace_id,
            read_only=True,
        )
        if res.status_code == 404:
            return None
        res.raise_for_status()
        return res.json()

    def verify_asset_integrity(self, asset_id: str, trace_id: Optional[str] = None) -> Dict[str, Any]:
        """Call NYAI GET /knowledge/assets/{asset_id}/integrity."""
        res = self._request(
            "GET",
            f"/knowledge/assets/{asset_id}/integrity",
            trace_id=trace_id,
            read_only=True,
        )
        if res.status_code == 404:
            return {"asset_id": asset_id, "verified": False, "status": "NOT_FOUND"}
        res.raise_for_status()
        return res.json()

    def list_graph_entities(
        self,
        entity_type: Optional[str] = "Statute",
        limit: int = 500,
        trace_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """List entities from NYAI /graph/entities."""
        params: Dict[str, Any] = {"limit": limit, "offset": 0}
        if entity_type:
            params["entity_type"] = entity_type
        res = self._request("GET", "/graph/entities", params=params, trace_id=trace_id, read_only=True)
        res.raise_for_status()
        return res.json()

    def sync_priority_records_to_nyai(
        self,
        records: List[NormalizedLegalRecord],
        sync_graph: bool = True,
        trace_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Idempotently register normalized CLO priority records in NYAI's KnowledgeRepository
        and optionally register statute graph entities & amendment/supersession edges.
        """
        t_id = trace_id or f"clo-sync-{uuid.uuid4().hex[:10]}"
        registered: List[Dict[str, Any]] = []
        skipped_existing: List[str] = []

        existing_assets = self.list_knowledge_assets(
            jurisdiction=None, domain=None, limit=500, offset=0, trace_id=t_id
        ).get("assets", [])
        existing_asset_ids = {
            (a.get("identity") or {}).get("asset_id")
            for a in existing_assets
            if (a.get("identity") or {}).get("asset_id")
        }

        for rec in records:
            if rec.nyai_asset_id in existing_asset_ids:
                skipped_existing.append(rec.nyai_asset_id)
                continue
            created = self.register_priority_record(rec, trace_id=t_id)
            registered.append(created)

        entities_created: List[Dict[str, Any]] = []
        relationships_created: List[Dict[str, Any]] = []

        if sync_graph:
            existing_entities = self.list_graph_entities(entity_type="Statute", limit=500, trace_id=t_id).get("entities", [])
            source_to_entity_id: Dict[str, str] = {}
            for ent in existing_entities:
                attrs = ent.get("attributes") or {}
                src_id = attrs.get("source_id")
                ent_id = ent.get("entity_id")
                if src_id and ent_id:
                    source_to_entity_id[src_id] = ent_id

            entities_payload, rels_payload = to_nyai_graph_payloads(records)
            for ent_payload in entities_payload:
                src_id = ent_payload["attributes"]["source_id"]
                if src_id in source_to_entity_id:
                    continue
                res = self._request("POST", "/graph/entities", json_body=ent_payload, trace_id=t_id, read_only=False)
                res.raise_for_status()
                ent_data = res.json()
                entities_created.append(ent_data)
                if ent_data.get("entity_id"):
                    source_to_entity_id[src_id] = ent_data["entity_id"]

            for rel_spec in rels_payload:
                src_ent = source_to_entity_id.get(rel_spec["source_id"])
                tgt_ent = source_to_entity_id.get(rel_spec["target_source_id"])
                if not src_ent or not tgt_ent:
                    continue
                rel_body = {
                    "source_entity_id": src_ent,
                    "target_entity_id": tgt_ent,
                    "relationship_type": rel_spec["relationship_type"],
                    "weight": rel_spec["weight"],
                    "attributes": rel_spec["attributes"],
                }
                res = self._request("POST", "/graph/relationships", json_body=rel_body, trace_id=t_id, read_only=False)
                res.raise_for_status()
                relationships_created.append(res.json())

        return {
            "trace_id": t_id,
            "assets_registered": len(registered),
            "assets_already_present": len(skipped_existing),
            "entities_created": len(entities_created),
            "relationships_created": len(relationships_created),
            "registered_details": registered,
        }

    def query_nyai_runtime(
        self,
        query: str,
        jurisdiction_hint: Optional[str] = "India",
        domain_hint: Optional[str] = None,
        role: str = "lawyer",
        trace_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Invoke existing NYAI POST /nyaya/query (`QueryRequest`) preserving trace_id."""
        safe_role = role if role in {"citizen", "lawyer", "student"} else "lawyer"
        payload: Dict[str, Any] = {
            "query": query,
            "user_context": {"role": safe_role, "confidence_required": True},
        }
        if jurisdiction_hint in _VALID_NYAYA_JURISDICTIONS:
            payload["jurisdiction_hint"] = jurisdiction_hint
        if domain_hint in _VALID_NYAYA_DOMAINS:
            payload["domain_hint"] = domain_hint

        res = self._request("POST", "/nyaya/query", json_body=payload, trace_id=trace_id, read_only=False)
        res.raise_for_status()
        return res.json()

    def retrieve_with_knowledge_metadata(
        self,
        query: str,
        jurisdiction: Optional[str] = "India",
        domain: Optional[str] = "legal",
        include_nyaya_query: bool = True,
        verify_integrity: bool = True,
        domain_hint: Optional[str] = None,
        trace_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Retrieve legal records through the existing NYAI runtime (`/knowledge/assets` +
        optional `/nyaya/query`) ensuring source_id, version, effective_date, jurisdiction,
        and supersession status are returned intact on every hit.
        """
        t_id = trace_id or f"clo-ret-{uuid.uuid4().hex[:10]}"
        tokens = [
            tok
            for tok in re.findall(r"[a-zA-Z0-9]+", query.lower())
            if len(tok) >= 3 and tok not in _QUERY_STOP_WORDS
        ]

        listing = self.list_knowledge_assets(
            jurisdiction=jurisdiction,
            domain=domain,
            limit=200,
            offset=0,
            trace_id=t_id,
        )
        assets = listing.get("assets", [])

        scored_hits: List[Tuple[int, Dict[str, Any]]] = []
        for asset in assets:
            meta = asset.get("metadata") or {}
            content = asset.get("content") or {}
            tags = [str(t).lower() for t in (meta.get("tags") or [])]
            title_lower = str(meta.get("title") or "").lower()
            short_lower = str(content.get("short_name") or "").lower()
            provisions = content.get("provisions") or []

            score = 0
            for tok in tokens:
                if any(tok in t for t in tags):
                    score += 3
                if tok in title_lower or tok in short_lower:
                    score += 2
                for prov in provisions:
                    p_blob = " ".join(
                        [
                            str(prov.get("section_number") or ""),
                            str(prov.get("heading") or ""),
                            str(prov.get("text") or ""),
                            " ".join(prov.get("keywords") or []),
                        ]
                    ).lower()
                    if tok in p_blob:
                        score += 2
            if not tokens or score > 0:
                scored_hits.append((score, asset))

        scored_hits.sort(key=lambda item: item[0], reverse=True)

        matched_records: List[Dict[str, Any]] = []
        aggregated_gaps: List[str] = []

        for score, asset in scored_hits:
            identity = asset.get("identity") or {}
            meta = asset.get("metadata") or {}
            content = asset.get("content") or {}
            integrity = asset.get("integrity") or {}
            governance = asset.get("governance") or {}
            asset_id = identity.get("asset_id")

            integrity_report: Optional[Dict[str, Any]] = None
            if verify_integrity and asset_id:
                integrity_report = self.verify_asset_integrity(asset_id, trace_id=t_id)

            rec_gaps = list(content.get("known_gaps") or [])
            for gap in rec_gaps:
                if gap not in aggregated_gaps:
                    aggregated_gaps.append(gap)

            matched_records.append(
                {
                    "relevance_score": score,
                    "asset_id": asset_id,
                    "version_id": identity.get("version_id"),
                    "version_number": identity.get("version_number"),
                    "record_id": content.get("record_id"),
                    "source_id": content.get("source_id"),
                    "title": meta.get("title"),
                    "short_name": content.get("short_name"),
                    "jurisdiction": meta.get("jurisdiction"),
                    "version": content.get("version"),
                    "publication_date": content.get("publication_date"),
                    "effective_date": content.get("effective_date"),
                    "superseded_date": content.get("superseded_date"),
                    "version_status": content.get("version_status"),
                    "supersedes": content.get("supersedes", []),
                    "superseded_by": content.get("superseded_by", []),
                    "amendment_of": content.get("amendment_of", []),
                    "amended_by": content.get("amended_by", []),
                    "source_url": meta.get("source_attribution") or content.get("source_url"),
                    "content_hash": integrity.get("content_hash"),
                    "approval_status": governance.get("approval_status"),
                    "integrity_verified": integrity_report.get("verified") if integrity_report else None,
                    "integrity_status": integrity_report.get("status") if integrity_report else "UNCHECKED",
                    "provisions": content.get("provisions", []),
                    "known_gaps": rec_gaps,
                    "conflict_flags": content.get("conflict_flags", []),
                }
            )

        nyaya_summary: Optional[Dict[str, Any]] = None
        if include_nyaya_query:
            nyaya_res = self.query_nyai_runtime(
                query=query,
                jurisdiction_hint=jurisdiction,
                domain_hint=domain_hint,
                trace_id=t_id,
            )
            statutes = nyaya_res.get("statutes") or []
            missing_meta_acts = [
                s.get("act") for s in statutes if not s.get("year") or "effective_date" not in s or "source_id" not in s
            ]
            if missing_meta_acts:
                gap_msg = (
                    "SCR-02_NYAYA_STATUTE_SCHEMA_GAP: POST /nyaya/query StatuteSchema returned "
                    f"statutes without effective_date/superseded_date/source_id metadata: {missing_meta_acts}."
                )
                if gap_msg not in aggregated_gaps:
                    aggregated_gaps.append(gap_msg)
            nyaya_summary = {
                "trace_id": nyaya_res.get("trace_id"),
                "jurisdiction": nyaya_res.get("jurisdiction"),
                "domain": nyaya_res.get("domain"),
                "confidence": nyaya_res.get("confidence"),
                "statutes": statutes,
                "determinism_proof": nyaya_res.get("determinism_proof"),
            }

        return {
            "trace_id": t_id,
            "query": query,
            "jurisdiction": jurisdiction,
            "domain": domain,
            "retrieval_mode": "NYAI_KNOWLEDGE_V1_HTTP",
            "advisory_notice": "Non-binding statutory knowledge retrieval only; does not constitute legal advice or determination.",
            "total_matched": len(matched_records),
            "matched_records": matched_records,
            "nyaya_query_response": nyaya_summary,
            "known_gaps": aggregated_gaps,
        }
