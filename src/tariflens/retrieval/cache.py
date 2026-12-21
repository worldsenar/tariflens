"""Retrieval Cache keyed by index_version, query, filter, top_k, and min_score."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from tariflens.retrieval.models import MetadataFilter, RetrievalResult

_WS_RE = re.compile(r"\s+")


def make_retrieval_cache_key(
    index_version: str,
    query: str,
    filters: MetadataFilter,
    top_k: int,
    min_score: float,
) -> str:
    """Build deterministic SHA-256 cache key accounting for index version and metadata filters."""
    norm_query = _WS_RE.sub(" ", query.strip().lower())
    raw = "|".join(
        [
            index_version,
            str(top_k),
            f"{min_score:.4f}",
            norm_query,
            filters.canonical_json(),
        ]
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class RetrievalCache:
    """In-memory + optional file-backed cache for RetrievalResult objects."""

    def __init__(self, cache_dir: str | Path | None = None) -> None:
        self.cache_dir = Path(cache_dir) if cache_dir is not None else None
        self._memory: dict[str, RetrievalResult] = {}

    def get(
        self,
        index_version: str,
        query: str,
        filters: MetadataFilter,
        top_k: int,
        min_score: float,
    ) -> RetrievalResult | None:
        """Return cached RetrievalResult with cache_hit=True, or None on miss."""
        key = make_retrieval_cache_key(index_version, query, filters, top_k, min_score)
        if key in self._memory:
            return self._memory[key].model_copy(update={"cache_hit": True})

        if self.cache_dir is not None:
            path = self.cache_dir / f"{key}.json"
            if path.is_file():
                try:
                    payload = json.loads(path.read_text(encoding="utf-8"))
                    res = RetrievalResult.model_validate(payload)
                    if res.index_version == index_version:
                        self._memory[key] = res
                        return res.model_copy(update={"cache_hit": True})
                except (OSError, ValueError):
                    return None
        return None

    def set(
        self,
        index_version: str,
        query: str,
        filters: MetadataFilter,
        top_k: int,
        min_score: float,
        result: RetrievalResult,
    ) -> str:
        """Store RetrievalResult under its deterministic cache key."""
        key = make_retrieval_cache_key(index_version, query, filters, top_k, min_score)
        stored = result.model_copy(update={"cache_hit": False})
        self._memory[key] = stored
        if self.cache_dir is not None:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            path = self.cache_dir / f"{key}.json"
            path.write_text(stored.model_dump_json(indent=2), encoding="utf-8")
        return key

    def clear(self) -> int:
        """Clear in-memory and optional on-disk cache entries."""
        count = len(self._memory)
        self._memory.clear()
        if self.cache_dir is not None and self.cache_dir.exists():
            for item in self.cache_dir.glob("*.json"):
                if item.is_file():
                    item.unlink()
                    count += 1
        return count
