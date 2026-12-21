"""Tests for the synthetic Austrian PDF generator, PDF parser, and Document Cache."""

from pathlib import Path

from datasets.generator.generate import generate_dataset
from tariflens.ingestion import DocumentCache, parse_pdf


def test_generate_dataset_creates_all_files(tmp_path: Path) -> None:
    syn_dir = tmp_path / "synthetic"
    gt_dir = tmp_path / "ground_truth"
    manifest = generate_dataset(synthetic_dir=syn_dir, ground_truth_dir=gt_dir)

    assert manifest["market"] == "AT"
    assert manifest["vat_rate"] == 0.20
    assert manifest["pair_count"] == 24
    assert manifest["pdf_count"] == 48
    assert len(list(syn_dir.glob("*.pdf"))) == 48
    assert len(list(gt_dir.glob("at_pair_*.json"))) == 24
    assert (gt_dir / "manifest.json").is_file()


def test_pdf_parser_extracts_utf8_and_euro_across_all_four_templates() -> None:
    syn_dir = Path("datasets/synthetic")
    # Classic table, prose list, two-column footnotes, compact 2-page card
    samples = [
        ("at_pair_01_v1.pdf", 1, "€"),
        ("at_pair_02_v2.pdf", 1, "Energiepreis"),
        ("at_pair_06_v1.pdf", 2, "Fußnote"),
        ("at_pair_07_v1.pdf", 2, "Gratismonate"),
    ]
    for filename, expected_pages, marker in samples:
        doc = parse_pdf(syn_dir / filename)
        assert doc.num_pages == expected_pages
        assert marker in doc.full_text
        assert "20 % USt" in doc.full_text or "USt." in doc.full_text
        assert "[Seite 1]" in doc.full_text


def test_document_cache_hit_and_version_invalidation(tmp_path: Path) -> None:
    pdf_path = Path("datasets/synthetic/at_pair_01_v1.pdf")
    cache = DocumentCache(tmp_path / "doc_cache")

    first = parse_pdf(pdf_path, cache=cache, enable_cache=True, parser_version="v1.0")
    assert first.cache_hit is False

    second = parse_pdf(pdf_path, cache=cache, enable_cache=True, parser_version="v1.0")
    assert second.cache_hit is True
    assert second.full_text == first.full_text
    assert second.doc_hash == first.doc_hash

    bumped = parse_pdf(pdf_path, cache=cache, enable_cache=True, parser_version="v2.0")
    assert bumped.cache_hit is False
    assert cache.clear() == 2
