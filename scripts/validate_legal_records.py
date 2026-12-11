#!/usr/bin/env python3
"""
CLO Canonical Legal Record Normalization & Validation Runner (Day 2 Block 1).

Exports normalized priority statutory records mapped cleanly to CLO / MDU / NYAI schemas
and executes validate_normalized_records() across all instruments and provisions.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path
from typing import Optional, Set

repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if repo_root not in sys.path:
    sys.path.insert(0, repo_root)

from clo.registry.normalizer import normalize_canonical_records, validate_normalized_records


def _load_manifest_ids(manifest_path: Optional[Path]) -> Optional[Set[str]]:
    if manifest_path is None:
        return None
    if not manifest_path.exists():
        raise FileNotFoundError(f"Manifest file not found: {manifest_path}")
    ids: Set[str] = set()
    if manifest_path.suffix.lower() == ".csv":
        with manifest_path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            for row in reader:
                src_id = (row.get("source_id") or "").strip()
                if src_id:
                    ids.add(src_id)
    else:
        payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        if isinstance(payload, list):
            for item in payload:
                if isinstance(item, dict) and item.get("source_id"):
                    ids.add(str(item["source_id"]).strip())
                elif isinstance(item, str) and item.strip():
                    ids.add(item.strip())
    return ids


def main() -> int:
    parser = argparse.ArgumentParser(description="Normalize and validate CLO canonical legal records.")
    parser.add_argument(
        "--output-records",
        default=os.path.join(repo_root, "docs", "clo", "normalized_priority_records.json"),
        help="Path to write normalized legal records JSON.",
    )
    parser.add_argument(
        "--output-report",
        default=os.path.join(repo_root, "docs", "clo", "normalized_records_validation_report.json"),
        help="Path to write validation report JSON.",
    )
    parser.add_argument(
        "--manifest",
        default=None,
        help="Optional external Sangyan manifest CSV/JSON containing source_id column.",
    )
    parser.add_argument(
        "--run-id",
        default="run-clo-norm-canonical-v1",
        help="Deterministic ingestion run identifier recorded on normalized records.",
    )
    args = parser.parse_args()

    manifest_ids = _load_manifest_ids(Path(args.manifest)) if args.manifest else None
    records = normalize_canonical_records(ingestion_run_id=args.run_id)
    report = validate_normalized_records(records, corpus_manifest_ids=manifest_ids)

    records_path = Path(args.output_records)
    records_path.parent.mkdir(parents=True, exist_ok=True)
    records_path.write_text(
        json.dumps([rec.model_dump() for rec in records], indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    report_path = Path(args.output_report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        json.dumps(report.model_dump(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print("=" * 72)
    print("  CLO CANONICAL LEGAL RECORDS — NORMALIZATION & VALIDATION")
    print("=" * 72)
    print(f"  Records normalized  : {report.total_records}")
    print(f"  Provisions hashed   : {report.total_provisions}")
    print(f"  Validation status   : {'PASS' if report.valid else 'FAIL'}")
    print(f"  Errors / Warnings   : {report.error_count} errors, {report.warning_count} warnings")
    print(f"  Records output      : {records_path}")
    print(f"  Report output       : {report_path}")
    for issue in report.issues:
        print(f"  [{issue.severity.upper()}] {issue.code} ({issue.record_id}): {issue.message}")

    return 0 if report.valid else 1


if __name__ == "__main__":
    raise SystemExit(main())
