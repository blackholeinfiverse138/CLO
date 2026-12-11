#!/usr/bin/env python3
"""
CLO -> Existing NYAI Runtime Convergence Verifier (Day 2 Block 2 & Day 3 Proof).

Supports two execution modes cleanly:
1. Local FastAPI TestClient mode (`--nyai-backend-path ../bhiv-NYAI/backend`):
   Mounts the REAL bhiv-NYAI FastAPI application into an isolated temporary
   KNOWLEDGE_STORE_DIRECTORY / INGESTION_LOG_DIRECTORY / output bucket directory,
   configures an ephemeral test API key at runtime, registers all 8 normalized
   canonical statutes + graph relations via HTTP, and retrieves through both
   `/knowledge/assets` and `/nyaya/query` preserving full provenance & gaps.
2. Live/Staging Remote HTTP mode (`--base-url https://...`):
   Uses `NYAI_API_KEY` / `ECOSYSTEM_READ_API_KEY` from process env (never hardcoded).
   Read-only verification by default unless `--sync` is explicitly passed.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterator, Optional

repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if repo_root not in sys.path:
    sys.path.insert(0, repo_root)

from clo.adapters.nyai_adapter import NyaiRetrievalAdapter
from clo.registry.normalizer import normalize_canonical_records, validate_normalized_records


@contextmanager
def _local_nyai_client(backend_path: Path) -> Iterator[tuple[Any, str]]:
    """Spin up the real bhiv-NYAI FastAPI app inside isolated temp directories."""
    if not backend_path.is_dir():
        raise FileNotFoundError(f"NYAI backend path not found: {backend_path}")

    ephemeral_key = f"ephemeral-nyai-{uuid.uuid4().hex}"
    resolved_backend = str(backend_path.resolve())

    with tempfile.TemporaryDirectory(prefix="clo_nyai_convergence_") as tmp_dir:
        tmp_path = Path(tmp_dir)
        knowledge_dir = tmp_path / "knowledge_store"
        ingestion_dir = tmp_path / "ingestion_logs"
        bucket_dir = tmp_path / "output_logs"
        knowledge_dir.mkdir(parents=True, exist_ok=True)
        ingestion_dir.mkdir(parents=True, exist_ok=True)
        bucket_dir.mkdir(parents=True, exist_ok=True)

        env_overrides = {
            "KNOWLEDGE_STORE_DIRECTORY": str(knowledge_dir),
            "INGESTION_LOG_DIRECTORY": str(ingestion_dir),
            "PROVENANCE_LEDGER_PATH": str(tmp_path / "provenance_ledger.json"),
            "NYAI_API_KEY": ephemeral_key,
            "ECOSYSTEM_READ_API_KEY": ephemeral_key,
            "RATE_LIMIT_PER_MINUTE": "1000",
            "RATE_LIMIT_BURST": "1000",
            "HYBRID_RETRIEVER_ENABLED": "false",
            "RERANKER_ENABLED": "false",
            "GROQ_ENABLED": "false",
        }
        old_env = {k: os.environ.get(k) for k in env_overrides}
        old_cwd = os.getcwd()
        os.environ.update(env_overrides)
        os.chdir(tmp_path)
        if resolved_backend not in sys.path:
            sys.path.insert(0, resolved_backend)

        try:
            from fastapi.testclient import TestClient
            from tantra.output_bucket import output_bucket
            from api.main import app

            output_bucket.bucket_dir = str(bucket_dir)
            output_bucket._log_file = str(bucket_dir / "nyai_output_log.jsonl")
            output_bucket._index.clear()
            output_bucket._line_count = 0

            with TestClient(app) as client:
                yield client, ephemeral_key
        finally:
            os.chdir(old_cwd)
            for k, v in old_env.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


def _run_convergence_suite(
    adapter: NyaiRetrievalAdapter,
    *,
    mode: str,
    do_sync: bool,
) -> Dict[str, Any]:
    records = normalize_canonical_records(ingestion_run_id="run-clo-nyai-verify-v1")
    validation = validate_normalized_records(records)
    if not validation.valid:
        raise RuntimeError(f"Canonical record validation failed: {validation.issues}")

    health = adapter.check_health(trace_id="trace-clo-nyai-health")
    sync_summary: Optional[Dict[str, Any]] = None
    idempotent_second_sync: Optional[Dict[str, Any]] = None
    if do_sync:
        sync_summary = adapter.sync_priority_records_to_nyai(
            records, sync_graph=True, trace_id="trace-clo-nyai-sync-1"
        )
        idempotent_second_sync = adapter.sync_priority_records_to_nyai(
            records, sync_graph=False, trace_id="trace-clo-nyai-sync-2"
        )

    probe_queries = [
        {
            "test_id": "NYAI-RET-01",
            "query": "DPDP Act consent personal data commencement",
            "expected_source_ids": ["doc-in-dpdp-act-2023"],
            "domain_hint": "civil",
        },
        {
            "test_id": "NYAI-RET-02",
            "query": "intermediary due diligence rules superseded 2021 2011",
            "expected_source_ids": ["doc-in-it-rules-2021", "doc-in-it-intermediary-rules-2011"],
            "domain_hint": "commercial",
        },
        {
            "test_id": "NYAI-RET-03",
            "query": "Section 43A reasonable security practices compensation",
            "expected_source_ids": ["doc-in-it-amendment-act-2008", "doc-in-spdi-rules-2011"],
            "domain_hint": "civil",
        },
    ]

    query_results = []
    all_passed = True
    for spec in probe_queries:
        res = adapter.retrieve_with_knowledge_metadata(
            query=spec["query"],
            jurisdiction="India",
            domain="legal",
            include_nyaya_query=True,
            verify_integrity=True,
            domain_hint=spec["domain_hint"],
            trace_id=f"trace-{spec['test_id'].lower()}",
        )
        returned_sources = [hit["source_id"] for hit in res["matched_records"]]
        missing_expected = [s for s in spec["expected_source_ids"] if s not in returned_sources]
        metadata_complete = all(
            hit.get("source_id")
            and hit.get("version")
            and hit.get("effective_date")
            and hit.get("jurisdiction")
            and hit.get("version_status")
            and hit.get("integrity_verified") is True
            for hit in res["matched_records"]
        )
        passed = bool(res["matched_records"]) and not missing_expected and metadata_complete
        if not passed:
            all_passed = False

        slim_hits = [
            {
                "source_id": h["source_id"],
                "record_id": h["record_id"],
                "asset_id": h["asset_id"],
                "version": h["version"],
                "publication_date": h["publication_date"],
                "effective_date": h["effective_date"],
                "superseded_date": h["superseded_date"],
                "jurisdiction": h["jurisdiction"],
                "version_status": h["version_status"],
                "supersedes": h["supersedes"],
                "superseded_by": h["superseded_by"],
                "integrity_verified": h["integrity_verified"],
                "integrity_status": h["integrity_status"],
            }
            for h in res["matched_records"]
        ]
        query_results.append(
            {
                "test_id": spec["test_id"],
                "query": spec["query"],
                "passed": passed,
                "missing_expected_source_ids": missing_expected,
                "matched_count": res["total_matched"],
                "matched_records_metadata": slim_hits,
                "nyaya_query_statutes": (res.get("nyaya_query_response") or {}).get("statutes", []),
                "known_gaps_surfaced": res["known_gaps"],
            }
        )

    return {
        "execution_mode": mode,
        "overall_status": "BUILT AND VERIFIED" if all_passed else "PARTIAL",
        "health": health,
        "validation_summary": {
            "valid": validation.valid,
            "total_records": validation.total_records,
            "total_provisions": validation.total_provisions,
            "error_count": validation.error_count,
            "warning_count": validation.warning_count,
        },
        "sync_summary": sync_summary,
        "idempotent_second_sync": idempotent_second_sync,
        "retrieval_probes": query_results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify CLO <-> existing NYAI knowledge integration.")
    parser.add_argument(
        "--nyai-backend-path",
        default=None,
        help="Path to local bhiv-NYAI/backend directory to exercise real NYAI FastAPI TestClient.",
    )
    parser.add_argument(
        "--base-url",
        default=None,
        help="Remote/staging NYAI base URL (uses NYAI_API_KEY from environment).",
    )
    parser.add_argument(
        "--sync",
        action="store_true",
        help="When using --base-url, write normalized records to remote NYAI (explicit opt-in).",
    )
    parser.add_argument(
        "--output",
        default=os.path.join(repo_root, "docs", "clo", "nyai_retrieval_proof.json"),
        help="Path to save structured integration proof JSON.",
    )
    args = parser.parse_args()

    if args.nyai_backend_path:
        with _local_nyai_client(Path(args.nyai_backend_path)) as (client, key):
            adapter = NyaiRetrievalAdapter(
                nyai_url="http://testserver",
                api_key=key,
                read_api_key=key,
                http_client=client,
            )
            proof = _run_convergence_suite(
                adapter,
                mode="LOCAL_FASTAPI_TESTCLIENT_REAL_NYAI_RUNTIME",
                do_sync=True,
            )
    else:
        adapter = NyaiRetrievalAdapter(nyai_url=args.base_url)
        proof = _run_convergence_suite(
            adapter,
            mode="REMOTE_NYAI_HTTP",
            do_sync=bool(args.sync),
        )

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(proof, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print("=" * 72)
    print(f"  NYAI CONVERGENCE PROOF ({proof['execution_mode']})")
    print("=" * 72)
    print(f"  Status          : {proof['overall_status']}")
    print(f"  NYAI Reachable  : {proof['health'].get('reachable')}")
    if proof.get("sync_summary"):
        s = proof["sync_summary"]
        print(
            f"  Synced to NYAI  : {s['assets_registered']} assets, "
            f"{s['entities_created']} graph entities, {s['relationships_created']} relationships"
        )
    if proof.get("idempotent_second_sync"):
        s2 = proof["idempotent_second_sync"]
        print(f"  Idempotency     : {s2['assets_registered']} newly created, {s2['assets_already_present']} already present")
    for probe in proof["retrieval_probes"]:
        status_label = "PASS" if probe["passed"] else "FAIL"
        sources = [r["source_id"] for r in probe["matched_records_metadata"]]
        print(f"  [{status_label}] {probe['test_id']}: matched={probe['matched_count']} sources={sources}")
    print(f"  Proof artifact  : {out_path}")

    return 0 if proof["overall_status"] == "BUILT AND VERIFIED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
