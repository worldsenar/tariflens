"""File-based Document Cache keyed by (sha256(pdf), parser_version)."""

from __future__ import annotations

import json
import re
from pathlib import Path

from tariflens.ingestion.models import ParsedDocument

_SAFE_KEY_RE = re.compile(r"[^a-zA-Z0-9._-]+")


class DocumentCache:
    """Stores parsed PDF JSON payloads keyed by document SHA-256 and parser version."""

    def __init__(self, cache_dir: str | Path) -> None:
        self.cache_dir = Path(cache_dir)

    def _entry_path(self, doc_hash: str, parser_version: str) -> Path:
        safe_hash = _SAFE_KEY_RE.sub("_", doc_hash)
        safe_ver = _SAFE_KEY_RE.sub("_", parser_version)
        return self.cache_dir / f"{safe_hash}__{safe_ver}.json"

    def get(self, doc_hash: str, parser_version: str) -> ParsedDocument | None:
        """Load cached ParsedDocument if present and valid; otherwise return None."""
        path = self._entry_path(doc_hash, parser_version)
        if not path.is_file():
            return None
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            doc = ParsedDocument.model_validate(payload)
            return doc.model_copy(update={"cache_hit": True})
        except (OSError, ValueError):
            return None

    def set(self, document: ParsedDocument) -> Path:
        """Persist a ParsedDocument under its (doc_hash, parser_version) key."""
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        path = self._entry_path(document.doc_hash, document.parser_version)
        payload = document.model_copy(update={"cache_hit": False}).model_dump(mode="json")
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return path

    def clear(self) -> int:
        """Delete cached JSON files in cache_dir and return the number removed."""
        if not self.cache_dir.exists():
            return 0
        removed = 0
        for item in self.cache_dir.glob("*.json"):
            if item.is_file():
                item.unlink()
                removed += 1
        return removed
