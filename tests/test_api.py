"""FastAPI endpoint tests using TestClient (no GPU required)."""

from pathlib import Path

from fastapi.testclient import TestClient

from tariflens.api import create_app
from tariflens.ingestion import DocumentCache
from tariflens.retrieval import (
    HashingEmbedder,
    MetadataFilteredFAISSIndex,
    RetrievalCache,
    load_corpus_chunks,
)


def _make_client(tmp_path: Path) -> TestClient:
    chunks, corpus_hash = load_corpus_chunks(Path("datasets/knowledge_base"))
    rag_index = MetadataFilteredFAISSIndex(
        embedder=HashingEmbedder(dimension=384),
        chunks=chunks,
        corpus_hash=corpus_hash,
        cache=RetrievalCache(),
    )
    app = create_app(
        rag_index=rag_index,
        doc_cache=DocumentCache(tmp_path / "doc_cache"),
    )
    return TestClient(app)


def test_health_endpoint(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["market"] == "AT"
    assert body["vat_rate"] == 0.20
    assert body["rag_loaded"] is True
    assert body["rag_chunk_count"] > 40


def test_analyze_diff_increase_and_zero_diff(tmp_path: Path) -> None:
    client = _make_client(tmp_path)

    with (
        Path("datasets/synthetic/at_pair_01_v1.pdf").open("rb") as f1,
        Path("datasets/synthetic/at_pair_01_v2.pdf").open("rb") as f2,
    ):
        r1 = client.post(
            "/analyze-diff",
            files={
                "v1_pdf": ("v1.pdf", f1, "application/pdf"),
                "v2_pdf": ("v2.pdf", f2, "application/pdf"),
            },
            data={"extractor": "regex", "annual_consumption_kwh": "3500", "vat_rate": "0.20"},
        )
    assert r1.status_code == 200
    b1 = r1.json()
    assert b1["has_changes"] is True
    assert b1["pruefung_erforderlich"] is True
    assert b1["cost_impact"]["delta_recurring_eur"] == 139.2

    with (
        Path("datasets/synthetic/at_pair_02_v1.pdf").open("rb") as f1,
        Path("datasets/synthetic/at_pair_02_v2.pdf").open("rb") as f2,
    ):
        r2 = client.post(
            "/analyze-diff",
            files={
                "v1_pdf": ("v1.pdf", f1, "application/pdf"),
                "v2_pdf": ("v2.pdf", f2, "application/pdf"),
            },
        )
    assert r2.status_code == 200
    b2 = r2.json()
    assert b2["has_changes"] is False
    assert b2["cost_impact"]["delta_recurring_eur"] == 0.0


def test_analyze_diff_rejects_non_pdf(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    resp = client.post(
        "/analyze-diff",
        files={
            "v1_pdf": ("bad.txt", b"not a pdf", "text/plain"),
            "v2_pdf": ("bad2.txt", b"not a pdf", "text/plain"),
        },
    )
    assert resp.status_code == 400


def test_impact_endpoint_filters_and_abstains(tmp_path: Path) -> None:
    client = _make_client(tmp_path)
    r_ok = client.post(
        "/impact",
        json={
            "query": "Kündigungsfrist und Bindungsfrist Wien Energie Fixpreis",
            "supplier": "Wien Energie",
            "contract_type": "Fixpreis",
            "as_of_date": "2026-06-01",
            "min_score": 0.05,
        },
    )
    assert r_ok.status_code == 200
    body_ok = r_ok.json()
    assert body_ok["abstained"] is False
    assert len(body_ok["cited_sections"]) > 0
    for hit in body_ok["hits"]:
        assert hit["chunk"]["metadata"]["doc_id"] != "agb_wien_energie_2023_expired"

    r_abs = client.post(
        "/impact",
        json={
            "query": "Bonus VorarlbergMegaPower",
            "supplier": "VorarlbergMegaPower",
            "include_global_all": False,
            "min_score": 0.05,
        },
    )
    assert r_abs.status_code == 200
    assert r_abs.json()["abstained"] is True
