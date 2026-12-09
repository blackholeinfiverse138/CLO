"""
External HTTP Client for the Standalone CLO Agent API.

Demonstrates and enforces the pure HTTP boundary between external callers
(such as BIQOS, Executive Control Center, or TANTRA consumers) and the CLO
service. Contains zero imports from internal CLO reasoning, registry, or
adapter implementations — communicating exclusively via typed request/response
contracts and trace propagation headers.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
import httpx

from .schemas.models import (
    LegalDocument,
    LegalQueryRequest,
    LegalReasoningResponse,
    MduProvenanceEvent,
    TantraWorkloadRequest,
    TantraWorkloadResponse,
)


class CLOExternalClient:
    """HTTP-only client for external systems integrating with the CLO API."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8085",
        timeout: float = 10.0,
        http_client: Optional[httpx.Client] = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._owns_client = http_client is None
        self._client = http_client or httpx.Client(base_url=self.base_url, timeout=timeout)

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> "CLOExternalClient":
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    @staticmethod
    def _build_headers(
        trace_id: Optional[str] = None,
        authorization: Optional[str] = None,
    ) -> Dict[str, str]:
        headers: Dict[str, str] = {"Accept": "application/json"}
        if trace_id:
            headers["X-Trace-ID"] = trace_id
        if authorization:
            headers["Authorization"] = authorization
        return headers

    def _post_reasoning(
        self,
        endpoint: str,
        request: LegalQueryRequest,
        authorization: Optional[str] = None,
    ) -> LegalReasoningResponse:
        headers = self._build_headers(trace_id=request.trace_id, authorization=authorization)
        res = self._client.post(endpoint, json=request.model_dump(exclude_none=True), headers=headers)
        res.raise_for_status()
        return LegalReasoningResponse.model_validate(res.json())

    def check_health(self) -> Dict[str, Any]:
        """Queries GET /health on the standalone CLO service."""
        res = self._client.get("/health", headers=self._build_headers())
        res.raise_for_status()
        return res.json()

    def list_documents(self) -> List[LegalDocument]:
        """Queries GET /api/v1/clo/documents."""
        res = self._client.get("/api/v1/clo/documents", headers=self._build_headers())
        res.raise_for_status()
        return [LegalDocument.model_validate(item) for item in res.json()]

    def get_document(self, document_id: str) -> LegalDocument:
        """Queries GET /api/v1/clo/documents/{document_id}."""
        res = self._client.get(f"/api/v1/clo/documents/{document_id}", headers=self._build_headers())
        res.raise_for_status()
        return LegalDocument.model_validate(res.json())

    def research(
        self,
        request: LegalQueryRequest,
        authorization: Optional[str] = None,
    ) -> LegalReasoningResponse:
        """Calls POST /api/v1/clo/research with full request, response, and trace preservation."""
        return self._post_reasoning("/api/v1/clo/research", request, authorization=authorization)

    def analyse(
        self,
        request: LegalQueryRequest,
        authorization: Optional[str] = None,
    ) -> LegalReasoningResponse:
        """Calls POST /api/v1/clo/analyse with full request, response, and trace preservation."""
        return self._post_reasoning("/api/v1/clo/analyse", request, authorization=authorization)

    def get_mdu_lineage(self, dataset_id: Optional[str] = None) -> List[MduProvenanceEvent]:
        """Calls GET /api/v1/clo/mdu-lineage with optional dataset filter."""
        params = {"dataset_id": dataset_id} if dataset_id else None
        res = self._client.get("/api/v1/clo/mdu-lineage", params=params, headers=self._build_headers())
        res.raise_for_status()
        return [MduProvenanceEvent.model_validate(item) for item in res.json()]

    def execute_tantra_workload(self, request: TantraWorkloadRequest) -> TantraWorkloadResponse:
        """Calls POST /api/v1/clo/tantra/workload preserving trace and execution IDs."""
        headers = self._build_headers(trace_id=request.trace_id)
        res = self._client.post("/api/v1/clo/tantra/workload", json=request.model_dump(), headers=headers)
        res.raise_for_status()
        return TantraWorkloadResponse.model_validate(res.json())
