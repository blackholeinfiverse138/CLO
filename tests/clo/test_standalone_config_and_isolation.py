"""
Standalone Packaging, Configuration, Version, Isolation & External HTTP Boundary Tests.

Verifies that CLO operates as an independent entity with:
1. Its own configuration loader and environment overrides (`clo/config.py`).
2. Single-source-of-truth semantic version across package, config, and API (`/health`).
3. Zero imports from BHIV-BIQOS or sibling repository internals (`clo/` AST audit).
4. Pure HTTP external-client integration (`CLOExternalClient`) with `trace_id` /
   `X-Trace-ID` continuity and CORS support for external callers.
"""

from __future__ import annotations

import ast
import pathlib

from fastapi.testclient import TestClient

import clo
from clo.client import CLOExternalClient
from clo.config import CLOConfig, get_settings, load_settings, reset_settings_cache
from clo.runtime.api import app
from clo.schemas.models import LegalQueryRequest, TantraWorkloadRequest


FORBIDDEN_INTERNAL_MODULES = {
    "app",
    "biqos",
    "bhiv_biqos",
    "masterdb",
    "slice1",
}


def test_standalone_config_defaults_and_env_overrides(monkeypatch) -> None:
    """CLOConfig provides safe defaults and honors CLO_* environment variables."""
    reset_settings_cache()
    try:
        defaults = load_settings()
        assert defaults.service_name == "bhiv-clo-agent-runtime"
        assert defaults.version == clo.__version__
        assert defaults.host == "127.0.0.1"
        assert defaults.port == 8085
        assert defaults.default_jurisdiction == "India"
        assert "http://localhost:5173" in defaults.cors_allowed_origins
        assert defaults.insightflow_enabled is False

        monkeypatch.setenv("CLO_SERVICE_NAME", "clo-standalone-test")
        monkeypatch.setenv("CLO_ENV", "staging")
        monkeypatch.setenv("CLO_HOST", "0.0.0.0")
        monkeypatch.setenv("CLO_PORT", "9090")
        monkeypatch.setenv("CLO_CORS_ORIGINS", "https://biqos.example.com, https://ecc.example.com")
        monkeypatch.setenv("CLO_MDU_URL", "https://parakosha.example.com")
        monkeypatch.setenv("CLO_TANTRA_URL", "http://tantra.internal:3003")
        monkeypatch.setenv("CLO_VAJRA_URL", "http://vajra.internal:8080")
        monkeypatch.setenv("INSIGHTFLOW_ENABLED", "true")

        reset_settings_cache()
        configured = get_settings()
        assert isinstance(configured, CLOConfig)
        assert configured.service_name == "clo-standalone-test"
        assert configured.environment == "staging"
        assert configured.host == "0.0.0.0"
        assert configured.port == 9090
        assert configured.cors_allowed_origins == [
            "https://biqos.example.com",
            "https://ecc.example.com",
        ]
        assert configured.mdu_base_url == "https://parakosha.example.com"
        assert configured.tantra_execution_url == "http://tantra.internal:3003"
        assert configured.vajra_url == "http://vajra.internal:8080"
        assert configured.insightflow_enabled is True
    finally:
        reset_settings_cache()


def test_version_consistency_across_package_config_and_api(client: TestClient) -> None:
    """Package __version__, config version, OpenAPI metadata, and /health stay in sync."""
    expected_version = "1.0.0-p0"
    assert clo.__version__ == expected_version
    assert get_settings().version == expected_version
    assert app.version == expected_version

    res = client.get("/health")
    assert res.status_code == 200
    payload = res.json()
    assert payload["service"] == "bhiv-clo-agent-runtime"
    assert payload["version"] == expected_version
    assert "environment" in payload


def test_zero_biqos_internal_imports_in_clo_package() -> None:
    """Static AST audit ensures clo/ never imports BIQOS internals."""
    clo_root = pathlib.Path(__file__).resolve().parents[2] / "clo"
    py_files = sorted(clo_root.rglob("*.py"))
    assert len(py_files) >= 10

    violations = []
    for py_file in py_files:
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top_pkg = alias.name.split(".")[0].lower()
                    if top_pkg in FORBIDDEN_INTERNAL_MODULES:
                        violations.append(f"{py_file.name}: import {alias.name}")
            elif isinstance(node, ast.ImportFrom) and node.module:
                top_pkg = node.module.split(".")[0].lower()
                if top_pkg in FORBIDDEN_INTERNAL_MODULES:
                    violations.append(f"{py_file.name}: from {node.module} import ...")

    assert violations == [], f"Forbidden BIQOS internal imports found: {violations}"


def test_external_http_client_full_api_and_trace_propagation(client: TestClient) -> None:
    """External callers interact with CLO solely over HTTP with preserved trace fields."""
    ext = CLOExternalClient(http_client=client)

    health = ext.check_health()
    assert health["status"] == "healthy"
    assert health["version"] == clo.__version__

    docs = ext.list_documents()
    assert len(docs) == 8

    doc = ext.get_document("doc-in-dpdp-act-2023")
    assert doc.document_id == "doc-in-dpdp-act-2023"

    req = LegalQueryRequest(
        query="What are reasonable security safeguards to prevent personal data breach?",
        as_of_date="2024-01-15",
        trace_id="trace-ext-biqos-client-001",
        tantra_execution_id="exec-ext-biqos-001",
        caller_identity="ansh_clo_build_owner",
        auth_token="ANSH_CLO_GOVERNED_SESSION",
    )
    research_res = ext.research(req)
    assert research_res.trace_id == "trace-ext-biqos-client-001"
    assert research_res.tantra_execution_id == "exec-ext-biqos-001"
    assert len(research_res.evidence_passages) >= 1
    assert len(research_res.mdu_provenance_event_ids) >= 1

    analyse_res = ext.analyse(req)
    assert analyse_res.trace_id == "trace-ext-biqos-client-001"
    assert analyse_res.evidence_status == research_res.evidence_status

    lineage = ext.get_mdu_lineage()
    assert any(ev.details.get("trace_id") == "trace-ext-biqos-client-001" for ev in lineage)

    tantra_res = ext.execute_tantra_workload(
        TantraWorkloadRequest(
            workload='{"query": "What are duties of directors under Companies Act?", "as_of_date": "2024-01-15"}',
            trace_id="trace-ext-biqos-client-001",
            execution_id="exec-ext-biqos-002",
            bridge_signature="Bearer VERIFIED_TANTRA_BRIDGE_TOKEN",
        )
    )
    assert tantra_res.trace_id == "trace-ext-biqos-client-001"
    assert tantra_res.execution_id == "exec-ext-biqos-002"
    assert tantra_res.status == "completed"


def test_x_trace_id_header_and_cors_support_for_external_clients(client: TestClient) -> None:
    """CLO propagates X-Trace-ID headers and grants CORS access to external web callers."""
    res = client.post(
        "/api/v1/clo/research",
        json={
            "query": "What are reasonable security safeguards?",
            "as_of_date": "2024-01-15",
            "caller_identity": "ansh_clo_build_owner",
        },
        headers={"X-Trace-ID": "trace-header-only-999"},
    )
    assert res.status_code == 200
    assert res.json()["trace_id"] == "trace-header-only-999"
    assert res.headers.get("X-Trace-ID") == "trace-header-only-999"
    assert res.headers.get("X-CLO-Version") == clo.__version__

    preflight = client.options(
        "/api/v1/clo/research",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type, X-Trace-ID",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers.get("access-control-allow-origin") == "http://localhost:5173"
