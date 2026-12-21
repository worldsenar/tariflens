"""Deterministic regex baseline extractor for Austrian electricity tariffs."""

from __future__ import annotations

import re
from dataclasses import dataclass

from tariflens.extraction.schemas import (
    ExtractedField,
    FieldStatus,
    TariffExtraction,
    TaxBasis,
    parse_german_number,
)
from tariflens.ingestion.models import ParsedDocument

_NUM_PAT = r"(\d{1,4}(?:\.\d{3})*(?:,\d+)?|\d+(?:\.\d+)?)"


@dataclass(frozen=True)
class _MatchCandidate:
    value: float | int
    unit: str
    tax_basis: TaxBasis
    page: int
    quote: str


def _detect_tax_basis(text: str) -> TaxBasis:
    lower = text.lower()
    has_brutto = any(tok in lower for tok in ("brutto", "inkl. 20", "inkl. ust", "inkl. mwst"))
    has_netto = any(
        tok in lower for tok in ("netto", "zzgl. 20", "zzgl. ust", "exkl. ust", "zzgl. mwst")
    )
    if has_brutto and not has_netto:
        return TaxBasis.BRUTTO
    if has_netto and not has_brutto:
        return TaxBasis.NETTO
    return TaxBasis.UNKNOWN


def _line_context(page_text: str, start: int, end: int) -> str:
    """Return the matched line cleanly trimmed for citation."""
    line_start = page_text.rfind("\n", 0, start) + 1
    line_end = page_text.find("\n", end)
    if line_end == -1:
        line_end = len(page_text)
    return page_text[line_start:line_end].strip()


def _dedupe_candidates(candidates: list[_MatchCandidate]) -> list[_MatchCandidate]:
    """Keep unique (value, unit) candidates preserving order."""
    seen: set[tuple[float, str]] = set()
    unique: list[_MatchCandidate] = []
    for c in candidates:
        key = (round(float(c.value), 4), c.unit)
        if key not in seen:
            seen.add(key)
            unique.append(c)
    return unique


def _finalize(candidates: list[_MatchCandidate]) -> ExtractedField:
    unique = _dedupe_candidates(candidates)
    if not unique:
        return ExtractedField(status=FieldStatus.NOT_PRESENT)
    first = unique[0]
    if len(unique) > 1:
        return ExtractedField(
            value=first.value,
            unit=first.unit,
            tax_basis=first.tax_basis,
            source_page=first.page,
            source_text=first.quote,
            status=FieldStatus.AMBIGUOUS,
            verification_note=f"Regex detected {len(unique)} conflicting values.",
        )
    return ExtractedField(
        value=first.value,
        unit=first.unit,
        tax_basis=first.tax_basis,
        source_page=first.page,
        source_text=first.quote,
        status=FieldStatus.VERIFIED,
    )


class RegexTariffExtractor:
    """Simple regex-based baseline for honest Regex vs. LLM benchmarking."""

    name = "regex-at-v1.0"

    _AP_RE = re.compile(
        rf"(?:Arbeitspreis|Energiepreis|Verbrauchspreis)\s*(?:beträgt|:)?\s*"
        rf"{_NUM_PAT}\s*(?:ct/kWh|Cent\s*(?:je|pro|/)\s*kWh)",
        re.IGNORECASE,
    )
    _GP_RE = re.compile(
        rf"(?:Grundpreis|Grundpauschale|Grundgebühr)\s*(?:beläuft sich auf|beträgt|:)?\s*"
        rf"{_NUM_PAT}\s*(€/Monat|EUR/Monat|€/Jahr|EUR/Jahr)",
        re.IGNORECASE,
    )
    _PG_RE = re.compile(
        rf"(?:Preisgarantie|Preisbindung)\s*(?:von\s+lediglich|von|:)?\s*"
        rf"{_NUM_PAT}\s*Monat(?:e|en)?",
        re.IGNORECASE,
    )
    _MV_NUM_RE = re.compile(
        rf"(?:Mindestvertragsdauer|Bindungsfrist|Vertragslaufzeit)\s*(?:von|:)?\s*"
        rf"{_NUM_PAT}\s*Monat(?:e|en)?",
        re.IGNORECASE,
    )
    _MV_ZERO_RE = re.compile(
        r"(?:Mindestvertragsdauer|Bindungsfrist)?\s*:?\s*(?:ohne\s+Bindung|keine\s+Bindung)",
        re.IGNORECASE,
    )
    _NB_RE = re.compile(
        rf"(?:Neukundenbonus|Wechselbonus|Online-Bonus|Neukundenrabatt)\s*:?\s*"
        rf"(?:einmalig\s+)?{_NUM_PAT}\s*(?:€|EUR)",
        re.IGNORECASE,
    )
    _GM_AFTER_RE = re.compile(
        rf"Gratismonate\s*:?\s*{_NUM_PAT}\s*(?:Gratismonat(?:e)?|Monat(?:e)?)?",
        re.IGNORECASE,
    )
    _GM_BEFORE_RE = re.compile(
        rf"{_NUM_PAT}\s*Gratismonat(?:e)?",
        re.IGNORECASE,
    )
    _KF_RE = re.compile(
        rf"Kündigungsfrist\s*:?\s*{_NUM_PAT}\s*(Woche|Wochen|Monat|Monate)",
        re.IGNORECASE,
    )
    _VALID_RE = re.compile(
        r"(?:Gültig\s+ab|gültig\s+ab|Inkrafttreten)\s*:?\s*(\d{2}\.\d{2}\.\d{4})",
        re.IGNORECASE,
    )
    _MODEL_RE = re.compile(r"Preismodell\s*:?\s*(Fixpreis|Float/ÖSPI|Float|ÖSPI)", re.IGNORECASE)

    def _find_matches(
        self,
        doc: ParsedDocument,
        pattern: re.Pattern[str],
        default_unit: str,
        use_tax: bool = False,
        int_value: bool = False,
        unit_group: int | None = None,
    ) -> list[_MatchCandidate]:
        found: list[_MatchCandidate] = []
        for page in doc.pages:
            for m in pattern.finditer(page.text):
                raw_num = m.group(1)
                num = parse_german_number(raw_num)
                if num is None:
                    continue
                val: float | int = round(num) if int_value else num
                unit = default_unit
                if unit_group is not None:
                    u_raw = m.group(unit_group).replace("EUR", "€")
                    unit = u_raw
                quote = _line_context(page.text, m.start(), m.end())
                tax = _detect_tax_basis(quote) if use_tax else TaxBasis.UNKNOWN
                if use_tax and tax == TaxBasis.UNKNOWN:
                    tax = _detect_tax_basis(m.group(0))
                found.append(_MatchCandidate(val, unit, tax, page.page_number, quote))
        return found

    def extract(self, doc: ParsedDocument) -> TariffExtraction:
        """Extract Austrian tariff fields from a ParsedDocument using regex patterns."""
        ap = _finalize(self._find_matches(doc, self._AP_RE, "ct/kWh", use_tax=True))
        gp = _finalize(
            self._find_matches(doc, self._GP_RE, "€/Monat", use_tax=True, unit_group=2)
        )
        pg = _finalize(self._find_matches(doc, self._PG_RE, "Monate", int_value=True))

        mv_candidates = self._find_matches(doc, self._MV_NUM_RE, "Monate", int_value=True)
        for page in doc.pages:
            for m in self._MV_ZERO_RE.finditer(page.text):
                quote = _line_context(page.text, m.start(), m.end())
                mv_candidates.append(
                    _MatchCandidate(0, "Monate", TaxBasis.UNKNOWN, page.page_number, quote)
                )
        mv = _finalize(mv_candidates)

        nb = _finalize(self._find_matches(doc, self._NB_RE, "€", use_tax=True))

        gm_candidates = self._find_matches(doc, self._GM_AFTER_RE, "Monate", int_value=True)
        if not gm_candidates:
            gm_candidates = self._find_matches(doc, self._GM_BEFORE_RE, "Monate", int_value=True)
        gm = _finalize(gm_candidates)

        kf_raw = self._find_matches(doc, self._KF_RE, "Wochen", int_value=True, unit_group=2)
        kf_norm = [
            _MatchCandidate(
                c.value,
                "Wochen" if c.unit.lower().startswith("woch") else "Monate",
                c.tax_basis,
                c.page,
                c.quote,
            )
            for c in kf_raw
        ]
        kf = _finalize(kf_norm)

        valid_match = self._VALID_RE.search(doc.full_text)
        model_match = self._MODEL_RE.search(doc.full_text)

        return TariffExtraction(
            valid_from=valid_match.group(1) if valid_match else None,
            pricing_model=model_match.group(1) if model_match else None,
            arbeitspreis=ap,
            grundpreis=gp,
            preisgarantie_monate=pg,
            mindestvertragsdauer_monate=mv,
            neukundenbonus=nb,
            gratismonate=gm,
            kuendigungsfrist_wochen=kf,
        )
