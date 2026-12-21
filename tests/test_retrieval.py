"""Unit tests for chunking, metadata filtering, Retrieval Cache, FAISS search, and abstention."""

from pathlib import Path

from tariflens.retrieval import (
    ChunkMetadata,
    HashingEmbedder,
    MetadataFilter,
    MetadataFilteredFAISSIndex,
    RetrievalCache,
    build_grounded_decision_summary,
    load_corpus_chunks,
    matches_metadata_filter,
)


def _meta(**overrides) -> ChunkMetadata:
    base = {
        "doc_id": "agb_wien_energie_2026",
        "chunk_id": "c1",
        "section_ref": "WE26-§3",
        "supplier": "Wien Energie",
        "contract_type": "Fixpreis",
        "document_type": "agb",
        "valid_from": "2026-01-01",
        "valid_until": None,
        "jurisdiction": "AT",
        "source_priority": 3,
    }
    base.update(overrides)
    return ChunkMetadata(**base)


def test_metadata_filter_isolates_supplier_contract_and_expired_dates() -> None:
    flt = MetadataFilter(supplier="Wien Energie", contract_type="Fixpreis", as_of_date="2026-06-01")
    assert matches_metadata_filter(_meta(), flt) is True
    # Global statutory docs (ALL) remain allowed
    assert matches_metadata_filter(
        _meta(supplier="ALL", contract_type="ALL", document_type="regulation"), flt
    ) is True
    # Other suppliers are excluded
    assert matches_metadata_filter(_meta(supplier="Verbund"), flt) is False
    # Other contract types are excluded
    assert matches_metadata_filter(_meta(contract_type="Float/ÖSPI"), flt) is False
    # Expired AGB is excluded
    assert matches_metadata_filter(_meta(valid_from="2023-01-01", valid_until="2025-12-31"), flt) is False
    # Jurisdiction mismatch is excluded
    assert matches_metadata_filter(_meta(jurisdiction="DE"), flt) is False


def test_corpus_loads_chunks_with_expected_scale() -> None:
    chunks, corpus_hash = load_corpus_chunks(Path("datasets/knowledge_base"))
    assert len(chunks) > 40
    assert len(corpus_hash) == 16
    doc_ids = {c.metadata.doc_id for c in chunks}
    assert "elwog_2010_statutes" in doc_ids
    assert "agb_wien_energie_2023_expired" in doc_ids
    assert "crm_policies_at" in doc_ids


def test_faiss_index_filters_leaks_and_caches_per_filter(tmp_path: Path) -> None:
    chunks, corpus_hash = load_corpus_chunks(Path("datasets/knowledge_base"))
    cache = RetrievalCache(cache_dir=tmp_path / "ret_cache")
    index = MetadataFilteredFAISSIndex(
        embedder=HashingEmbedder(dimension=384),
        chunks=chunks,
        corpus_hash=corpus_hash,
        cache=cache,
    )

    flt_wien = MetadataFilter(
        supplier="Wien Energie", contract_type="Fixpreis", as_of_date="2026-06-01"
    )
    res1 = index.search(
        "Kündigungsfrist und Bindungsfrist Wien Energie Fixpreis",
        filters=flt_wien,
        top_k=5,
        min_score=0.05,
    )
    assert res1.cache_hit is False
    assert res1.abstained is False
    for hit in res1.hits:
        assert hit.chunk.metadata.doc_id != "agb_wien_energie_2023_expired"
        assert hit.chunk.metadata.supplier in {"Wien Energie", "ALL"}

    # Second identical call hits cache
    res2 = index.search(
        "Kündigungsfrist und Bindungsfrist Wien Energie Fixpreis",
        filters=flt_wien,
        top_k=5,
        min_score=0.05,
    )
    assert res2.cache_hit is True

    # Different filter does NOT hit Wien cache
    flt_steiermark = MetadataFilter(
        supplier="Energie Steiermark", contract_type="Float/ÖSPI", as_of_date="2026-06-01"
    )
    res3 = index.search(
        "Kündigungsfrist und Bindungsfrist Wien Energie Fixpreis",
        filters=flt_steiermark,
        top_k=5,
        min_score=0.05,
    )
    assert res3.cache_hit is False
    for hit in res3.hits:
        assert hit.chunk.metadata.supplier in {"Energie Steiermark", "ALL"}

    # Index version change invalidates cache
    other_index = MetadataFilteredFAISSIndex(
        embedder=HashingEmbedder(dimension=384),
        chunks=chunks,
        corpus_hash="differenthash123",
        cache=cache,
    )
    res4 = other_index.search(
        "Kündigungsfrist und Bindungsfrist Wien Energie Fixpreis",
        filters=flt_wien,
        top_k=5,
        min_score=0.05,
    )
    assert res4.cache_hit is False


def test_abstention_on_empty_filter_and_high_threshold() -> None:
    chunks, corpus_hash = load_corpus_chunks(Path("datasets/knowledge_base"))
    index = MetadataFilteredFAISSIndex(
        embedder=HashingEmbedder(dimension=384),
        chunks=chunks,
        corpus_hash=corpus_hash,
    )

    res_empty = index.search(
        "VorarlbergMegaPower Bonus",
        filters=MetadataFilter(supplier="VorarlbergMegaPower", include_global_all=False),
        min_score=0.05,
    )
    assert res_empty.abstained is True
    assert res_empty.abstention_reason == "no_chunks_match_metadata_filter"
    summary_empty = build_grounded_decision_summary(res_empty)
    assert summary_empty.abstained is True
    assert summary_empty.cited_sections == []

    res_low = index.search("Reisepass Botschaft Madrid", min_score=0.95)
    assert res_low.abstained is True
    assert res_low.abstention_reason == "below_similarity_threshold"
