"""Tests for the independent Python Evidence Tracking verifier."""

from tariflens.extraction import (
    ExtractedField,
    FieldStatus,
    TariffExtraction,
    TaxBasis,
    verify_extraction,
)
from tariflens.ingestion import PageContent, ParsedDocument


def _make_doc() -> ParsedDocument:
    p1 = (
        "Arbeitspreis: 18,00 ct/kWh brutto (inkl. 20 % USt.)\n"
        "Grundpreis: 4,00 €/Monat netto (zzgl. 20 % USt.)\n"
        "Bindungsfrist: ohne Bindung"
    )
    p2 = "Preisgarantie: 12 Monate ab Lieferbeginn*"
    return ParsedDocument(
        doc_hash="h",
        parser_version="p",
        source_path="doc.pdf",
        num_pages=2,
        pages=[PageContent(page_number=1, text=p1), PageContent(page_number=2, text=p2)],
        full_text=f"[Seite 1]\n{p1}\n\n[Seite 2]\n{p2}",
    )


def test_verifier_passes_valid_quotes_and_ohne_bindung() -> None:
    doc = _make_doc()
    ext = TariffExtraction(
        arbeitspreis=ExtractedField(
            value=18.0,
            unit="ct/kWh",
            tax_basis=TaxBasis.BRUTTO,
            source_page=1,
            source_text="Arbeitspreis: 18,00 ct/kWh brutto (inkl. 20 % USt.)",
            status=FieldStatus.VERIFIED,
        ),
        mindestvertragsdauer_monate=ExtractedField(
            value=0,
            unit="Monate",
            source_page=1,
            source_text="Bindungsfrist: ohne Bindung",
            status=FieldStatus.VERIFIED,
        ),
        preisgarantie_monate=ExtractedField(
            value=12,
            unit="Monate",
            source_page=2,
            source_text="Preisgarantie: 12 Monate ab Lieferbeginn*",
            status=FieldStatus.VERIFIED,
        ),
    )
    verified = verify_extraction(ext, doc)
    assert verified.arbeitspreis.status == FieldStatus.VERIFIED
    assert verified.mindestvertragsdauer_monate.status == FieldStatus.VERIFIED
    assert verified.preisgarantie_monate.status == FieldStatus.VERIFIED


def test_verifier_catches_hallucinated_quote_wrong_page_and_value_mismatch() -> None:
    doc = _make_doc()
    ext = TariffExtraction(
        arbeitspreis=ExtractedField(
            value=18.0,
            unit="ct/kWh",
            tax_basis=TaxBasis.BRUTTO,
            source_page=1,
            source_text="Arbeitspreis: 99,00 ct/kWh brutto",
            status=FieldStatus.VERIFIED,
        ),
        preisgarantie_monate=ExtractedField(
            value=12,
            unit="Monate",
            source_page=1,  # actually on page 2
            source_text="Preisgarantie: 12 Monate ab Lieferbeginn*",
            status=FieldStatus.VERIFIED,
        ),
        grundpreis=ExtractedField(
            value=9.99,  # mismatch with 4,00 in quote
            unit="€/Monat",
            tax_basis=TaxBasis.NETTO,
            source_page=1,
            source_text="Grundpreis: 4,00 €/Monat netto (zzgl. 20 % USt.)",
            status=FieldStatus.VERIFIED,
        ),
    )
    verified = verify_extraction(ext, doc)
    assert verified.arbeitspreis.status == FieldStatus.NEEDS_REVIEW
    assert "not found" in (verified.arbeitspreis.verification_note or "")
    assert verified.preisgarantie_monate.status == FieldStatus.NEEDS_REVIEW
    assert "page 2" in (verified.preisgarantie_monate.verification_note or "")
    assert verified.grundpreis.status == FieldStatus.NEEDS_REVIEW
    assert "does not match" in (verified.grundpreis.verification_note or "")


def test_verifier_catches_tax_basis_contradiction_and_preserves_ambiguous() -> None:
    doc = _make_doc()
    ext = TariffExtraction(
        grundpreis=ExtractedField(
            value=4.0,
            unit="€/Monat",
            tax_basis=TaxBasis.BRUTTO,  # quote explicitly says netto!
            source_page=1,
            source_text="Grundpreis: 4,00 €/Monat netto (zzgl. 20 % USt.)",
            status=FieldStatus.VERIFIED,
        ),
        preisgarantie_monate=ExtractedField(
            value=12,
            unit="Monate",
            source_page=2,
            source_text="Preisgarantie: 12 Monate ab Lieferbeginn*",
            status=FieldStatus.AMBIGUOUS,
        ),
        neukundenbonus=ExtractedField(
            value=50.0,
            status=FieldStatus.NOT_PRESENT,  # inconsistent non-null value
        ),
    )
    verified = verify_extraction(ext, doc)
    assert verified.grundpreis.status == FieldStatus.NEEDS_REVIEW
    assert "netto" in (verified.grundpreis.verification_note or "")
    assert verified.preisgarantie_monate.status == FieldStatus.AMBIGUOUS
    assert verified.neukundenbonus.status == FieldStatus.NEEDS_REVIEW
