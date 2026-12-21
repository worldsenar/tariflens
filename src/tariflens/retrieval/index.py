"""FAISS index with strict pre-search metadata filtering and Retrieval Cache."""

from __future__ import annotations

import json
from pathlib import Path

import faiss
import numpy as np

from tariflens.retrieval.cache import RetrievalCache
from tariflens.retrieval.embedder import EmbedderProtocol
from tariflens.retrieval.models import (
    ChunkMetadata,
    MetadataFilter,
    RetrievalResult,
    RetrievedChunk,
    TextChunk,
)


def matches_metadata_filter(meta: ChunkMetadata, flt: MetadataFilter) -> bool:
    """Return True iff chunk metadata satisfies all constraints in flt."""
    if flt.jurisdiction and meta.jurisdiction.upper() != flt.jurisdiction.upper():
        return False

    if flt.document_type and meta.document_type.lower() != flt.document_type.lower():
        return False

    if flt.supplier is not None:
        is_global = flt.include_global_all and meta.supplier.upper() == "ALL"
        is_match = meta.supplier.lower() == flt.supplier.lower()
        if not (is_match or is_global):
            return False

    if flt.contract_type is not None:
        is_global_ct = flt.include_global_all and meta.contract_type.upper() == "ALL"
        is_match_ct = meta.contract_type.lower() == flt.contract_type.lower()
        if not (is_match_ct or is_global_ct):
            return False

    if flt.as_of_date is not None:
        if meta.valid_from > flt.as_of_date:
            return False
        if meta.valid_until is not None and flt.as_of_date > meta.valid_until:
            return False

    return True


class MetadataFilteredFAISSIndex:
    """L2-normalized FAISS IndexFlatIP with metadata filtering and abstention support."""

    def __init__(
        self,
        embedder: EmbedderProtocol,
        chunks: list[TextChunk],
        corpus_hash: str,
        cache: RetrievalCache | None = None,
        index: faiss.IndexFlatIP | None = None,
    ) -> None:
        self.embedder = embedder
        self.chunks = list(chunks)
        self.corpus_hash = corpus_hash
        self.index_version = f"{corpus_hash}:{embedder.model_name}"
        self.cache = cache

        if index is not None:
            self.index = index
        else:
            self.index = faiss.IndexFlatIP(embedder.dimension)
            if self.chunks:
                vectors = embedder.embed_passages([c.text for c in self.chunks])
                self.index.add(np.ascontiguousarray(vectors, dtype=np.float32))

    def _allowed_indices(self, filters: MetadataFilter) -> np.ndarray:
        ids = [
            idx
            for idx, chunk in enumerate(self.chunks)
            if matches_metadata_filter(chunk.metadata, filters)
        ]
        return np.asarray(ids, dtype=np.int64)

    def search(
        self,
        query: str,
        filters: MetadataFilter | None = None,
        top_k: int = 5,
        min_score: float = 0.85,
        use_cache: bool = True,
    ) -> RetrievalResult:
        """Search chunks satisfying filters, returning abstained=True if evidence is weak."""
        flt = filters or MetadataFilter()

        if use_cache and self.cache is not None:
            cached = self.cache.get(self.index_version, query, flt, top_k, min_score)
            if cached is not None:
                return cached

        allowed = self._allowed_indices(flt)
        if allowed.size == 0:
            res = RetrievalResult(
                query=query,
                filters=flt,
                hits=[],
                cache_hit=False,
                index_version=self.index_version,
                abstained=True,
                abstention_reason="no_chunks_match_metadata_filter",
                best_raw_score=None,
            )
            if use_cache and self.cache is not None:
                self.cache.set(self.index_version, query, flt, top_k, min_score, res)
            return res

        q_vec = np.ascontiguousarray(self.embedder.embed_query(query).reshape(1, -1), np.float32)
        k = min(top_k, int(allowed.size))

        # Native FAISS IDSelectorArray pre-filtering (no leakage of forbidden docs).
        selector = faiss.IDSelectorArray(allowed)
        params = faiss.SearchParameters(sel=selector)
        scores, indices = self.index.search(q_vec, k, params=params)

        raw_pairs: list[tuple[int, float]] = [
            (int(idx), float(score))
            for idx, score in zip(indices[0], scores[0], strict=False)
            if int(idx) >= 0
        ]
        best_raw = raw_pairs[0][1] if raw_pairs else None

        hits: list[RetrievedChunk] = []
        for idx, score in raw_pairs:
            if score >= min_score:
                hits.append(
                    RetrievedChunk(
                        chunk=self.chunks[idx],
                        score=round(score, 4),
                        rank=len(hits) + 1,
                    )
                )

        abstained = len(hits) == 0
        reason = "below_similarity_threshold" if abstained else None
        res = RetrievalResult(
            query=query,
            filters=flt,
            hits=hits,
            cache_hit=False,
            index_version=self.index_version,
            abstained=abstained,
            abstention_reason=reason,
            best_raw_score=round(best_raw, 4) if best_raw is not None else None,
        )

        if use_cache and self.cache is not None:
            self.cache.set(self.index_version, query, flt, top_k, min_score, res)
        return res

    def save(self, directory: str | Path) -> Path:
        """Persist FAISS index, chunks, and metadata manifest to disk."""
        target = Path(directory)
        target.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self.index, str(target / "index.faiss"))
        meta_payload = {
            "corpus_hash": self.corpus_hash,
            "model_name": self.embedder.model_name,
            "index_version": self.index_version,
            "chunks": [c.model_dump(mode="json") for c in self.chunks],
        }
        (target / "chunks.json").write_text(
            json.dumps(meta_payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return target

    @classmethod
    def load(
        cls,
        directory: str | Path,
        embedder: EmbedderProtocol,
        cache: RetrievalCache | None = None,
    ) -> MetadataFilteredFAISSIndex:
        """Load a previously saved index from disk."""
        target = Path(directory)
        index = faiss.read_index(str(target / "index.faiss"))
        payload = json.loads((target / "chunks.json").read_text(encoding="utf-8"))
        chunks = [TextChunk.model_validate(c) for c in payload["chunks"]]
        return cls(
            embedder=embedder,
            chunks=chunks,
            corpus_hash=payload["corpus_hash"],
            cache=cache,
            index=index,
        )
