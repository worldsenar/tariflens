"""Pydantic request and response models for the TarifLens FastAPI service."""

from __future__ import annotations

from pydantic import BaseModel, Field

from tariflens.pipeline.cost_impact import AnnualCostImpact
from tariflens.pipeline.diff import FieldDiff
from tariflens.pipeline.rules import RiskFlag
from tariflens.retrieval.models import RetrievedChunk


class HealthResponse(BaseModel):
    status: str = "ok"
    version: str
    market: str = "AT"
    vat_rate: float
    llm_model: str
    rag_loaded: bool = False
    rag_chunk_count: int = 0


class AnalyzeDiffResponse(BaseModel):
    has_changes: bool
    pruefung_erforderlich: bool
    v1_cache_hit: bool
    v2_cache_hit: bool
    extractor: str
    diffs: list[FieldDiff]
    risk_flags: list[RiskFlag]
    cost_impact: AnnualCostImpact
    summary_text: str


class ImpactRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=1000)
    supplier: str | None = None
    contract_type: str | None = None
    document_type: str | None = None
    jurisdiction: str | None = "AT"
    as_of_date: str | None = None
    include_global_all: bool = True
    top_k: int = Field(default=5, ge=1, le=20)
    min_score: float = Field(default=0.85, ge=0.0, le=1.0)


class ImpactResponse(BaseModel):
    query: str
    abstained: bool
    abstention_reason: str | None = None
    cited_sections: list[str]
    summary: str
    cache_hit: bool
    index_version: str
    latency_ms: float
    hits: list[RetrievedChunk]
