"""Data models for metadata-filtered RAG retrieval and decision support."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ChunkMetadata(BaseModel):
    """Structured metadata attached to every indexed knowledge-base chunk."""

    doc_id: str
    chunk_id: str
    section_ref: str
    supplier: str
    contract_type: str
    document_type: str
    valid_from: str
    valid_until: str | None = None
    jurisdiction: str = "AT"
    source_priority: int = 3


class TextChunk(BaseModel):
    """Single text chunk ready for embedding and indexing."""

    chunk_id: str
    text: str
    metadata: ChunkMetadata


class MetadataFilter(BaseModel):
    """Filter applied before/during vector similarity search."""

    supplier: str | None = None
    contract_type: str | None = None
    document_type: str | None = None
    jurisdiction: str | None = "AT"
    as_of_date: str | None = None
    include_global_all: bool = True

    def canonical_json(self) -> str:
        """Deterministic JSON representation for cache keys."""
        return self.model_dump_json(exclude_none=False)


class RetrievedChunk(BaseModel):
    """Single ranked retrieval hit with similarity score."""

    chunk: TextChunk
    score: float
    rank: int


class RetrievalResult(BaseModel):
    """Complete result returned by MetadataFilteredFAISSIndex.search()."""

    query: str
    filters: MetadataFilter
    hits: list[RetrievedChunk] = Field(default_factory=list)
    cache_hit: bool = False
    index_version: str
    abstained: bool = False
    abstention_reason: str | None = None
    best_raw_score: float | None = None
