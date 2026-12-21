"""Markdown section-aware chunker for the Austrian regulatory knowledge base."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from tariflens.retrieval.models import ChunkMetadata, TextChunk

_SECTION_RE = re.compile(r"^##\s+(.+)$", re.MULTILINE)


def _extract_section_ref(header: str) -> str:
    """Keep concise citation reference (e.g. '§ 80 ElWOG 2010' or 'CRM-POL-01')."""
    if "—" in header:
        return header.split("—", 1)[0].strip()
    if " - " in header:
        return header.split(" - ", 1)[0].strip()
    return header.strip()


def _split_into_sections(text: str, default_ref: str) -> list[tuple[str, str]]:
    matches = list(_SECTION_RE.finditer(text))
    if not matches:
        cleaned = text.strip()
        return [(default_ref, cleaned)] if cleaned else []

    sections: list[tuple[str, str]] = []
    for idx, match in enumerate(matches):
        header = match.group(1).strip()
        start = match.start()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        body = text[start:end].strip()
        if body:
            sections.append((_extract_section_ref(header), body))
    return sections


def _window_words(text: str, max_words: int, overlap_words: int) -> list[str]:
    words = text.split()
    if len(words) <= max_words:
        return [text.strip()]
    step = max(1, max_words - overlap_words)
    parts: list[str] = []
    for start in range(0, len(words), step):
        slice_words = words[start : start + max_words]
        if not slice_words:
            break
        parts.append(" ".join(slice_words))
        if start + max_words >= len(words):
            break
    return parts


def load_corpus_chunks(
    kb_dir: str | Path,
    max_words: int = 320,
    overlap_words: int = 50,
) -> tuple[list[TextChunk], str]:
    """Load corpus_manifest.json and slice all documents into metadata-tagged chunks.

    Returns (chunks, corpus_hash) where corpus_hash changes whenever any document,
    metadata entry, or chunking parameter changes.
    """
    base = Path(kb_dir)
    manifest_path = base / "corpus_manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Corpus manifest not found: {manifest_path}")

    manifest_raw = manifest_path.read_text(encoding="utf-8")
    manifest = json.loads(manifest_raw)

    hasher = hashlib.sha256()
    hasher.update(manifest_raw.encode("utf-8"))
    hasher.update(f"|{max_words}|{overlap_words}".encode())

    chunks: list[TextChunk] = []
    for doc_meta in manifest["documents"]:
        doc_path = base / doc_meta["path"]
        doc_text = doc_path.read_text(encoding="utf-8")
        hasher.update(doc_meta["doc_id"].encode("utf-8"))
        hasher.update(doc_text.encode("utf-8"))

        doc_id = doc_meta["doc_id"]
        sections = _split_into_sections(doc_text, default_ref=doc_meta.get("title", doc_id))

        local_idx = 0
        for section_ref, body in sections:
            for part in _window_words(body, max_words=max_words, overlap_words=overlap_words):
                local_idx += 1
                chunk_id = f"{doc_id}::c{local_idx:03d}"
                metadata = ChunkMetadata(
                    doc_id=doc_id,
                    chunk_id=chunk_id,
                    section_ref=section_ref,
                    supplier=doc_meta["supplier"],
                    contract_type=doc_meta["contract_type"],
                    document_type=doc_meta["document_type"],
                    valid_from=doc_meta["valid_from"],
                    valid_until=doc_meta.get("valid_until"),
                    jurisdiction=doc_meta.get("jurisdiction", "AT"),
                    source_priority=int(doc_meta.get("source_priority", 3)),
                )
                chunks.append(TextChunk(chunk_id=chunk_id, text=part, metadata=metadata))

    return chunks, hasher.hexdigest()[:16]
