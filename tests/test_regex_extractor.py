"""Tests for the Austrian Regex Baseline extractor."""

from pathlib import Path

from tariflens.extraction import FieldStatus, RegexTariffExtractor, TaxBasis, parse_german_number
from tariflens.ingestion import PageContent, ParsedDocument, parse_pdf


def test_parse_german_number_variants() -> None:
    assert parse_german_number("14,90") == 14.9
    assert parse_german_number("1.200,50") == 1200.5
    assert parse_german_number("32.40") == 32.4
    assert parse_german_number("3.500") == 3500.0
    assert parse_german_number("0,00") == 0.0
    assert parse_german_number(None) is None


def test_regex_extracts_classic_table_pair() -> None:
    extractor = RegexTariffExtractor()
    doc = parse_pdf(Path("datasets/synthetic/at_pair_01_v1.pdf"))
    result = extractor.extract(doc)

    assert result.arbeitspreis.value == 18.0
    assert result.arbeitspreis.tax_basis == TaxBasis.BRUTTO
    assert result.arbeitspreis.status == FieldStatus.VERIFIED
    assert result.grundpreis.value == 4.8
    assert result.grundpreis.unit == "€/Monat"
    assert result.preisgarantie_monate.value == 12
    assert result.mindestvertragsdauer_monate.value == 12
    assert result.kuendigungsfrist_wochen.value == 2
    assert result.neukundenbonus.status == FieldStatus.NOT_PRESENT
    assert result.gratismonate.status == FieldStatus.NOT_PRESENT


def test_regex_handles_synonyms_and_zero_binding() -> None:
    doc = ParsedDocument(
        doc_hash="test",
        parser_version="test",
        source_path="mem.pdf",
        num_pages=1,
        pages=[
            PageContent(
                page_number=1,
                text=(
                    "Der Energiepreis beträgt 15,00 ct/kWh netto (zzgl. 20 % USt.).\n"
                    "Die Grundpauschale beläuft sich auf 59,88 EUR/Jahr brutto.\n"
                    "Bindungsfrist: ohne Bindung\n"
                    "Wechselbonus: einmalig 120,00 € brutto\n"
                    "2 Gratismonate auf den Energiepreis\n"
                ),
            )
        ],
        full_text="",
    )
    res = RegexTariffExtractor().extract(doc)
    assert res.arbeitspreis.value == 15.0
    assert res.arbeitspreis.tax_basis == TaxBasis.NETTO
    assert res.grundpreis.value == 59.88
    assert res.grundpreis.unit == "€/Jahr"
    assert res.mindestvertragsdauer_monate.value == 0
    assert res.neukundenbonus.value == 120.0
    assert res.gratismonate.value == 2


def test_regex_detects_ambiguous_conflict() -> None:
    doc = parse_pdf(Path("datasets/synthetic/at_pair_15_v2.pdf"))
    res = RegexTariffExtractor().extract(doc)
    assert res.preisgarantie_monate.status == FieldStatus.AMBIGUOUS
