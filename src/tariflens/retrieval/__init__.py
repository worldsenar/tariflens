"""Metadata-filtered FAISS retrieval, Retrieval Cache, and decision support."""

from tariflens.retrieval.cache import RetrievalCache, make_retrieval_cache_key
from tariflens.retrieval.chunker import load_corpus_chunks
from tariflens.retrieval.decision_support import (
    DecisionSupportResponse,
    build_grounded_decision_summary,
)
from tariflens.retrieval.embedder import (
    EmbedderProtocol,
    HashingEmbedder,
    MultilingualE5Embedder,
)
from tariflens.retrieval.index import MetadataFilteredFAISSIndex, matches_metadata_filter
from tariflens.retrieval.models import (
    ChunkMetadata,
    MetadataFilter,
    RetrievalResult,
    RetrievedChunk,
    TextChunk,
)

__all__ = [
    "ChunkMetadata",
    "DecisionSupportResponse",
    "EmbedderProtocol",
    "HashingEmbedder",
    "MetadataFilter",
    "MetadataFilteredFAISSIndex",
    "MultilingualE5Embedder",
    "RetrievalCache",
    "RetrievalResult",
    "RetrievedChunk",
    "TextChunk",
    "build_grounded_decision_summary",
    "load_corpus_chunks",
    "make_retrieval_cache_key",
    "matches_metadata_filter",
]
