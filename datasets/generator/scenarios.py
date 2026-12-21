"""Deterministic catalog of 24 Austrian electricity tariff V1/V2 test pairs."""

from __future__ import annotations

from dataclasses import dataclass

from datasets.generator.templates import FieldRenderSpec, TariffDocSpec


@dataclass(frozen=True)
class TariffPairScenario:
    """One labeled Austrian V1/V2 comparison scenario."""

    pair_id: str
    category: str
    description: str
    expected_zero_diff: bool
    v1: TariffDocSpec
    v2: TariffDocSpec


def _f(
    value: float | None,
    unit: str | None = None,
    tax_basis: str = "unknown",
    status: str = "verified",
    label_override: str | None = None,
    conflict_text: str | None = None,
    in_footnote: bool = False,
    footnote_note: str | None = None,
) -> FieldRenderSpec:
    return FieldRenderSpec(
        value=value,
        unit=unit,
        tax_basis=tax_basis,  # type: ignore[arg-type]
        status=status,  # type: ignore[arg-type]
        label_override=label_override,
        conflict_text=conflict_text,
        in_footnote=in_footnote,
        footnote_note=footnote_note,
    )


def _np() -> FieldRenderSpec:
    return FieldRenderSpec(status="not_present")


_SUPPLIERS = {
    "wien": ("Wien Energie Vertrieb GmbH (Muster)", "Thomas-Klestil-Platz 14, 1030 Wien"),
    "verbund": ("Verbund EcoStrom AG (Muster)", "Am Hof 6a, 1010 Wien"),
    "evn": ("EVN Energieversorgung NÖ (Muster)", "EVN Platz, 2344 Maria Enzersdorf"),
    "stmk": ("Energie Steiermark Kunden GmbH (Muster)", "Leonhardgürtel 10, 8010 Graz"),
    "linz": ("LINZ STROM Vertrieb GmbH (Muster)", "Wiener Straße 151, 4020 Linz"),
    "salzburg": ("Salzburg Strom Komfort AG (Muster)", "Bayerhamerstraße 16, 5020 Salzburg"),
    "tirol": ("TIWAG Alpenstrom GmbH (Muster)", "Eduard-Wallnöfer-Platz 2, 6020 Innsbruck"),
    "kelag": ("KELAG Kärnten Strom GmbH (Muster)", "Arnulfplatz 2, 9020 Klagenfurt"),
}


def build_scenarios() -> list[TariffPairScenario]:
    """Return 24 deterministic Austrian V1/V2 tariff pairs covering key edge cases."""
    pairs: list[TariffPairScenario] = []

    def add(
        idx: int,
        category: str,
        description: str,
        expected_zero_diff: bool,
        v1: TariffDocSpec,
        v2: TariffDocSpec,
    ) -> None:
        pairs.append(
            TariffPairScenario(
                pair_id=f"at_pair_{idx:02d}",
                category=category,
                description=description,
                expected_zero_diff=expected_zero_diff,
                v1=v1,
                v2=v2,
            )
        )

    def make(
        idx: int,
        ver: str,
        sup_key: str,
        tariff: str,
        tpl: str,
        valid: str,
        model: str,
        **fields,
    ) -> TariffDocSpec:
        sup, addr = _SUPPLIERS[sup_key]
        return TariffDocSpec(
            doc_id=f"at_pair_{idx:02d}_{ver}",
            template=tpl,  # type: ignore[arg-type]
            supplier=sup,
            address=addr,
            tariff_name=tariff,
            valid_from=valid,
            pricing_model=model,
            **fields,
        )

    # 1. Classic brutto price increase
    add(
        1, "price_increase", "Arbeitspreis and Grundpreis brutto increase", False,
        make(1, "v1", "wien", "Optima Strom Fix", "classic_table", "01.01.2026", "Fixpreis",
             arbeitspreis=_f(18.00, "ct/kWh", "brutto"),
             grundpreis=_f(4.80, "€/Monat", "brutto"),
             preisgarantie_monate=_f(12, "Monate"),
             mindestvertragsdauer_monate=_f(12, "Monate"),
             kuendigungsfrist_wochen=_f(2, "Wochen")),
        make(1, "v2", "wien", "Optima Strom Fix", "classic_table", "01.04.2026", "Fixpreis",
             arbeitspreis=_f(21.60, "ct/kWh", "brutto"),
             grundpreis=_f(5.90, "€/Monat", "brutto"),
             preisgarantie_monate=_f(12, "Monate"),
             mindestvertragsdauer_monate=_f(12, "Monate"),
             kuendigungsfrist_wochen=_f(2, "Wochen")),
    )

    # 2. Netto to Brutto exact equivalence (zero real diff!)
    add(
        2, "tax_basis_shift_zero_diff", "15,00 ct netto (20% USt) == 18,00 ct brutto", True,
        make(2, "v1", "verbund", "Strom Fix 12", "classic_table", "01.02.2026", "Fixpreis",
             arbeitspreis=_f(15.00, "ct/kWh", "netto"),
             grundpreis=_f(4.00, "€/Monat", "netto"),
             preisgarantie_monate=_f(12, "Monate"),
             mindestvertragsdauer_monate=_f(12, "Monate")),
        make(2, "v2", "verbund", "Strom Fix 12", "prose_list", "01.05.2026", "Fixpreis",
             arbeitspreis=_f(18.00, "ct/kWh", "brutto", label_override="Energiepreis"),
             grundpreis=_f(4.80, "€/Monat", "brutto", label_override="Grundpauschale"),
             preisgarantie_monate=_f(12, "Monate"),
             mindestvertragsdauer_monate=_f(12, "Monate")),
    )

    # 3. Netto -> Brutto real increase disguised by tax change
    add(
        3, "tax_basis_shift_increase", "Netto to brutto with real energy price increase", False,
        make(3, "v1", "evn", "Optima Garant", "prose_list", "01.01.2026", "Fixpreis",
             arbeitspreis=_f(16.00, "ct/kWh", "netto", label_override="Energiepreis"),
             grundpreis=_f(48.00, "€/Jahr", "netto", label_override="Grundpauschale"),
             preisgarantie_monate=_f(12, "Monate"),
             mindestvertragsdauer_monate=_f(12, "Monate")),
        make(3, "v2", "evn", "Optima Garant", "classic_table", "01.06.2026", "Fixpreis",
             arbeitspreis=_f(21.00, "ct/kWh", "brutto"),
             grundpreis=_f(60.00, "€/Jahr", "brutto"),
             preisgarantie_monate=_f(12, "Monate"),
             mindestvertragsdauer_monate=_f(12, "Monate")),
    )

    # 4. Grundpreis €/Monat -> €/Jahr equivalent (zero diff)
    add(
        4, "unit_period_shift_zero_diff", "4,99 €/Monat == 59,88 €/Jahr brutto", True,
        make(4, "v1", "stmk", "SteirerStrom Fix", "classic_table", "01.01.2026", "Fixpreis",
             arbeitspreis=_f(17.50, "ct/kWh", "brutto"),
             grundpreis=_f(4.99, "€/Monat", "brutto"),
             preisgarantie_monate=_f(12, "Monate"),
             mindestvertragsdauer_monate=_f(0, "Monate")),
        make(4, "v2", "stmk", "SteirerStrom Fix", "two_column_footnotes", "01.03.2026", "Fixpreis",
             arbeitspreis=_f(17.50, "ct/kWh", "brutto"),
             grundpreis=_f(59.88, "€/Jahr", "brutto"),
             preisgarantie_monate=_f(12, "Monate"),
             mindestvertragsdauer_monate=_f(0, "Monate")),
    )

    # 5. Grundpreis €/Jahr -> €/Monat increase
    add(
        5, "unit_period_shift_increase", "Annual fee converted to monthly with increase", False,
        make(5, "v1", "linz", "Strom Klassik", "classic_table", "01.01.2026", "Fixpreis",
             arbeitspreis=_f(19.20, "ct/kWh", "brutto"),
             grundpreis=_f(48.00, "€/Jahr", "brutto"),
             mindestvertragsdauer_monate=_f(12, "Monate")),
        make(5, "v2", "linz", "Strom Klassik", "compact_two_page_card", "01.07.2026", "Fixpreis",
             arbeitspreis=_f(19.20, "ct/kWh", "brutto"),
             grundpreis=_f(5.50, "€/Monat", "brutto"),
             mindestvertragsdauer_monate=_f(12, "Monate")),
    )

    # 6. Critical terms hidden in footnotes
    add(
        6, "footnotes", "Preisgarantie shortened & bonus removed in footnotes", False,
        make(6, "v1", "salzburg", "Salzburg Strom Aktiv", "two_column_footnotes",
             "01.01.2026", "Fixpreis",
             arbeitspreis=_f(18.40, "ct/kWh", "brutto"),
             grundpreis=_f(4.20, "€/Monat", "brutto"),
             preisgarantie_monate=_f(12, "Monate", in_footnote=True,
                                     footnote_note="ab Lieferbeginn garantiert"),
             neukundenbonus=_f(90.00, "€", "brutto", in_footnote=True,
                               footnote_note="Gutschrift auf der ersten Jahresrechnung")),
        make(6, "v2", "salzburg", "Salzburg Strom Aktiv", "two_column_footnotes",
             "01.06.2026", "Fixpreis",
             arbeitspreis=_f(18.40, "ct/kWh", "brutto"),
             grundpreis=_f(4.20, "€/Monat", "brutto"),
             preisgarantie_monate=_f(6, "Monate", in_footnote=True,
                                     footnote_note="verkürzte Preisbindung"),
             neukundenbonus=_np()),
    )

    # 7. Austrian Gratismonate removed
    add(
        7, "gratismonate_removed", "2 Gratismonate removed on renewal", False,
        make(7, "v1", "tirol", "AlpenStrom Bonus", "compact_two_page_card", "01.01.2026", "Fixpreis",
             arbeitspreis=_f(20.00, "ct/kWh", "brutto"),
             grundpreis=_f(4.90, "€/Monat", "brutto"),
             preisgarantie_monate=_f(12, "Monate"),
             mindestvertragsdauer_monate=_f(12, "Monate"),
             gratismonate=_f(2, "Monate")),
        make(7, "v2", "tirol", "AlpenStrom Bonus", "compact_two_page_card", "01.08.2026", "Fixpreis",
             arbeitspreis=_f(20.00, "ct/kWh", "brutto"),
             grundpreis=_f(4.90, "€/Monat", "brutto"),
             preisgarantie_monate=_f(12, "Monate"),
             mindestvertragsdauer_monate=_f(12, "Monate"),
             gratismonate=_np()),
    )

    # 8. Austrian Gratismonate introduced + price increase
    add(
        8, "gratismonate_added", "Higher unit price offset by 1 Gratismonat in year 1", False,
        make(8, "v1", "kelag", "Kärnten Fix", "classic_table", "01.01.2026", "Fixpreis",
             arbeitspreis=_f(17.90, "ct/kWh", "brutto"),
             grundpreis=_f(4.50, "€/Monat", "brutto"),
             mindestvertragsdauer_monate=_f(12, "Monate")),
        make(8, "v2", "kelag", "Kärnten Fix", "classic_table", "01.04.2026", "Fixpreis",
             arbeitspreis=_f(20.50, "ct/kWh", "brutto"),
             grundpreis=_f(4.50, "€/Monat", "brutto"),
             mindestvertragsdauer_monate=_f(12, "Monate"),
             gratismonate=_f(1, "Monate")),
    )

    # 9. Missing fields (not_present)
    add(
        9, "missing_fields", "Minimal tariff sheet with many not_present fields", False,
        make(9, "v1", "wien", "Basic Basisstrom", "classic_table", "01.01.2026", "Fixpreis",
             arbeitspreis=_f(22.10, "ct/kWh", "brutto"),
             grundpreis=_f(5.10, "€/Monat", "brutto")),
        make(9, "v2", "wien", "Basic Basisstrom", "prose_list", "01.05.2026", "Fixpreis",
             arbeitspreis=_f(23.50, "ct/kWh", "brutto"),
             grundpreis=_f(5.10, "€/Monat", "brutto")),
    )

    # 10. Contract terms only: ohne Bindung -> 12 Monate Bindungsfrist
    add(
        10, "contract_terms_only", "Bindungsfrist extended from ohne Bindung to 12 Monate", False,
        make(10, "v1", "verbund", "Flexi Strom", "classic_table", "01.02.2026", "Fixpreis",
             arbeitspreis=_f(18.90, "ct/kWh", "brutto"),
             grundpreis=_f(4.60, "€/Monat", "brutto"),
             preisgarantie_monate=_f(12, "Monate"),
             mindestvertragsdauer_monate=_f(0, "Monate"),
             kuendigungsfrist_wochen=_f(2, "Wochen")),
        make(10, "v2", "verbund", "Flexi Strom", "classic_table", "01.09.2026", "Fixpreis",
             arbeitspreis=_f(18.90, "ct/kWh", "brutto"),
             grundpreis=_f(4.60, "€/Monat", "brutto"),
             preisgarantie_monate=_f(12, "Monate"),
             mindestvertragsdauer_monate=_f(12, "Monate"),
             kuendigungsfrist_wochen=_f(4, "Wochen")),
    )

    # 11. Bindungsfrist > 12 months (ElWOG risk warning)
    add(
        11, "bindungsfrist_over_12", "Bindungsfrist extended to 24 Monate", False,
        make(11, "v1", "evn", "Langzeit Strom", "compact_two_page_card", "01.01.2026", "Fixpreis",
             arbeitspreis=_f(17.20, "ct/kWh", "brutto"),
             grundpreis=_f(4.90, "€/Monat", "brutto"),
             preisgarantie_monate=_f(12, "Monate"),
             mindestvertragsdauer_monate=_f(12, "Monate")),
        make(11, "v2", "evn", "Langzeit Strom", "compact_two_page_card", "01.06.2026", "Fixpreis",
             arbeitspreis=_f(17.20, "ct/kWh", "brutto"),
             grundpreis=_f(4.90, "€/Monat", "brutto"),
             preisgarantie_monate=_f(12, "Monate"),
             mindestvertragsdauer_monate=_f(24, "Monate")),
    )

    # 12. Pricing model shift: Fixpreis -> Float/ÖSPI
    add(
        12, "pricing_model_float", "Switch from Fixpreis to Float/ÖSPI indexed pricing", False,
        make(12, "v1", "stmk", "Steirer Fix", "classic_table", "01.01.2026", "Fixpreis",
             arbeitspreis=_f(18.50, "ct/kWh", "brutto"),
             grundpreis=_f(4.40, "€/Monat", "brutto"),
             preisgarantie_monate=_f(12, "Monate"),
             mindestvertragsdauer_monate=_f(12, "Monate")),
        make(12, "v2", "stmk", "Steirer Float", "prose_list", "01.07.2026", "Float/ÖSPI",
             arbeitspreis=_f(17.90, "ct/kWh", "brutto"),
             grundpreis=_f(4.40, "€/Monat", "brutto"),
             preisgarantie_monate=_np(),
             mindestvertragsdauer_monate=_f(0, "Monate"),
             extra_notes=("Der Energiepreis wird monatlich gemäß ÖSPI-Index angepasst.",)),
    )

    # 13. Layout shift: classic_table -> prose_list (ZERO DIFF)
    add(
        13, "layout_shift_zero_diff", "Identical values in classic_table vs prose_list", True,
        make(13, "v1", "linz", "LinzFix Natur", "classic_table", "01.01.2026", "Fixpreis",
             arbeitspreis=_f(16.90, "ct/kWh", "brutto"),
             grundpreis=_f(3.90, "€/Monat", "brutto"),
             preisgarantie_monate=_f(12, "Monate"),
             mindestvertragsdauer_monate=_f(12, "Monate"),
             neukundenbonus=_f(60.00, "€", "brutto")),
        make(13, "v2", "linz", "LinzFix Natur", "prose_list", "01.01.2026", "Fixpreis",
             arbeitspreis=_f(16.90, "ct/kWh", "brutto"),
             grundpreis=_f(3.90, "€/Monat", "brutto"),
             preisgarantie_monate=_f(12, "Monate"),
             mindestvertragsdauer_monate=_f(12, "Monate"),
             neukundenbonus=_f(60.00, "€", "brutto")),
    )

    # 14. Layout shift: two_column_footnotes -> compact_two_page_card (ZERO DIFF)
    add(
        14, "layout_shift_zero_diff", "Identical values across two multi-page templates", True,
        make(14, "v1", "salzburg", "Alpen Natur", "two_column_footnotes", "01.02.2026", "Fixpreis",
             arbeitspreis=_f(19.50, "ct/kWh", "brutto"),
             grundpreis=_f(4.75, "€/Monat", "brutto"),
             preisgarantie_monate=_f(12, "Monate", in_footnote=True),
             mindestvertragsdauer_monate=_f(12, "Monate"),
             gratismonate=_f(1, "Monate")),
        make(14, "v2", "salzburg", "Alpen Natur", "compact_two_page_card",
             "01.02.2026", "Fixpreis",
             arbeitspreis=_f(19.50, "ct/kWh", "brutto"),
             grundpreis=_f(4.75, "€/Monat", "brutto"),
             preisgarantie_monate=_f(12, "Monate"),
             mindestvertragsdauer_monate=_f(12, "Monate"),
             gratismonate=_f(1, "Monate")),
    )

    # 15. Ambiguous Preisgarantie conflict in V2 footnote
    add(
        15, "ambiguous_conflict", "Conflicting Preisgarantie (12 vs 6 Monate) in V2", False,
        make(15, "v1", "wien", "Optima Komfort", "classic_table", "01.01.2026", "Fixpreis",
             arbeitspreis=_f(18.00, "ct/kWh", "brutto"),
             grundpreis=_f(4.80, "€/Monat", "brutto"),
             preisgarantie_monate=_f(12, "Monate"),
             mindestvertragsdauer_monate=_f(12, "Monate")),
        make(15, "v2", "wien", "Optima Komfort", "two_column_footnotes", "01.06.2026", "Fixpreis",
             arbeitspreis=_f(18.00, "ct/kWh", "brutto"),
             grundpreis=_f(4.80, "€/Monat", "brutto"),
             preisgarantie_monate=_f(
                 12, "Monate", status="ambiguous",
                 conflict_text="Abweichend gilt laut Aktionsbedingung eine Preisgarantie von "
                               "lediglich 6 Monate.",
             ),
             mindestvertragsdauer_monate=_f(12, "Monate")),
    )

    # 16. Ambiguous Arbeitspreis conflict in V2
    add(
        16, "ambiguous_conflict", "Conflicting Arbeitspreis in V2 footnote", False,
        make(16, "v1", "tirol", "Tirol Strom", "classic_table", "01.01.2026", "Fixpreis",
             arbeitspreis=_f(17.00, "ct/kWh", "brutto"),
             grundpreis=_f(4.20, "€/Monat", "brutto")),
        make(16, "v2", "tirol", "Tirol Strom", "classic_table", "01.05.2026", "Fixpreis",
             arbeitspreis=_f(
                 17.00, "ct/kWh", "brutto", status="ambiguous",
                 conflict_text="Für Online-Abschlüsse abweichend Arbeitspreis: 19,80 ct/kWh brutto.",
             ),
             grundpreis=_f(4.20, "€/Monat", "brutto")),
    )

    # 17. Price reduction (positive change, no risk)
    add(
        17, "price_decrease", "Both Arbeitspreis and Grundpreis decreased", False,
        make(17, "v1", "kelag", "Ökostrom Plus", "classic_table", "01.01.2026", "Fixpreis",
             arbeitspreis=_f(22.80, "ct/kWh", "brutto"),
             grundpreis=_f(5.50, "€/Monat", "brutto"),
             preisgarantie_monate=_f(12, "Monate"),
             mindestvertragsdauer_monate=_f(12, "Monate")),
        make(17, "v2", "kelag", "Ökostrom Plus", "classic_table", "01.05.2026", "Fixpreis",
             arbeitspreis=_f(16.80, "ct/kWh", "brutto"),
             grundpreis=_f(4.20, "€/Monat", "brutto"),
             preisgarantie_monate=_f(12, "Monate"),
             mindestvertragsdauer_monate=_f(12, "Monate")),
    )

    # 18. Wechselbonus added in V2
    add(
        18, "bonus_added", "Wechselbonus of 120 EUR introduced", False,
        make(18, "v1", "verbund", "Smart Fix", "prose_list", "01.01.2026", "Fixpreis",
             arbeitspreis=_f(18.60, "ct/kWh", "brutto"),
             grundpreis=_f(4.80, "€/Monat", "brutto"),
             preisgarantie_monate=_f(12, "Monate"),
             mindestvertragsdauer_monate=_f(12, "Monate")),
        make(18, "v2", "verbund", "Smart Fix", "prose_list", "01.04.2026", "Fixpreis",
             arbeitspreis=_f(18.60, "ct/kWh", "brutto"),
             grundpreis=_f(4.80, "€/Monat", "brutto"),
             preisgarantie_monate=_f(12, "Monate"),
             mindestvertragsdauer_monate=_f(12, "Monate"),
             neukundenbonus=_f(120.00, "€", "brutto", label_override="Wechselbonus")),
    )

    # 19. Synonym labels (Energiepreis / Grundpauschale / Mindestvertragsdauer / Online-Bonus)
    add(
        19, "synonym_labels", "Austrian synonym labels across versions", False,
        make(19, "v1", "evn", "NÖ Aktiv", "classic_table", "01.01.2026", "Fixpreis",
             arbeitspreis=_f(17.40, "ct/kWh", "brutto", label_override="Energiepreis"),
             grundpreis=_f(4.50, "€/Monat", "brutto", label_override="Grundpauschale"),
             mindestvertragsdauer_monate=_f(12, "Monate", label_override="Mindestvertragsdauer"),
             neukundenbonus=_f(80.00, "€", "brutto", label_override="Online-Bonus")),
        make(19, "v2", "evn", "NÖ Aktiv", "prose_list", "01.06.2026", "Fixpreis",
             arbeitspreis=_f(18.90, "ct/kWh", "brutto", label_override="Verbrauchspreis"),
             grundpreis=_f(5.00, "€/Monat", "brutto", label_override="Grundpreis"),
             mindestvertragsdauer_monate=_f(12, "Monate", label_override="Bindungsfrist"),
             neukundenbonus=_f(50.00, "€", "brutto", label_override="Neukundenbonus")),
    )

    # 20. Unknown tax basis on Arbeitspreis
    add(
        20, "unknown_tax_basis", "Tax basis omitted on one side (needs review)", False,
        make(20, "v1", "stmk", "Regionalstrom", "classic_table", "01.01.2026", "Fixpreis",
             arbeitspreis=_f(19.00, "ct/kWh", "unknown"),
             grundpreis=_f(4.50, "€/Monat", "brutto")),
        make(20, "v2", "stmk", "Regionalstrom", "classic_table", "01.04.2026", "Fixpreis",
             arbeitspreis=_f(19.00, "ct/kWh", "brutto"),
             grundpreis=_f(4.50, "€/Monat", "brutto")),
    )

    # 21. Netto values in both versions with increase
    add(
        21, "netto_both", "Both versions quoted netto (zzgl. 20% USt.)", False,
        make(21, "v1", "linz", "Gewerbe/Haushalt Netto", "classic_table", "01.01.2026", "Fixpreis",
             arbeitspreis=_f(14.50, "ct/kWh", "netto"),
             grundpreis=_f(3.50, "€/Monat", "netto"),
             preisgarantie_monate=_f(12, "Monate")),
        make(21, "v2", "linz", "Gewerbe/Haushalt Netto", "classic_table", "01.07.2026", "Fixpreis",
             arbeitspreis=_f(16.00, "ct/kWh", "netto"),
             grundpreis=_f(4.00, "€/Monat", "netto"),
             preisgarantie_monate=_f(12, "Monate")),
    )

    # 22. Compact 2-page card: Preisgarantie removed + fee increase
    add(
        22, "preisgarantie_removed", "Preisgarantie removed on page 2", False,
        make(22, "v1", "salzburg", "Stadtstrom Fix", "compact_two_page_card",
             "01.01.2026", "Fixpreis",
             arbeitspreis=_f(18.20, "ct/kWh", "brutto"),
             grundpreis=_f(4.60, "€/Monat", "brutto"),
             preisgarantie_monate=_f(12, "Monate"),
             mindestvertragsdauer_monate=_f(12, "Monate"),
             kuendigungsfrist_wochen=_f(2, "Wochen")),
        make(22, "v2", "salzburg", "Stadtstrom Fix", "compact_two_page_card",
             "01.09.2026", "Fixpreis",
             arbeitspreis=_f(18.20, "ct/kWh", "brutto"),
             grundpreis=_f(5.40, "€/Monat", "brutto"),
             preisgarantie_monate=_np(),
             mindestvertragsdauer_monate=_f(12, "Monate"),
             kuendigungsfrist_wochen=_f(4, "Wochen")),
    )

    # 23. Full feature pair with bonus + gratismonate change
    add(
        23, "full_features", "All 7 fields populated with combined changes", False,
        make(23, "v1", "wien", "Wien Premium Strom", "compact_two_page_card",
             "01.01.2026", "Fixpreis",
             arbeitspreis=_f(17.50, "ct/kWh", "brutto"),
             grundpreis=_f(4.50, "€/Monat", "brutto"),
             preisgarantie_monate=_f(18, "Monate"),
             mindestvertragsdauer_monate=_f(12, "Monate"),
             neukundenbonus=_f(100.00, "€", "brutto"),
             gratismonate=_f(2, "Monate"),
             kuendigungsfrist_wochen=_f(2, "Wochen")),
        make(23, "v2", "wien", "Wien Premium Strom", "two_column_footnotes",
             "01.06.2026", "Fixpreis",
             arbeitspreis=_f(19.90, "ct/kWh", "brutto"),
             grundpreis=_f(5.20, "€/Monat", "brutto"),
             preisgarantie_monate=_f(12, "Monate", in_footnote=True),
             mindestvertragsdauer_monate=_f(12, "Monate"),
             neukundenbonus=_f(70.00, "€", "brutto"),
             gratismonate=_f(1, "Monate", in_footnote=True),
             kuendigungsfrist_wochen=_f(3, "Wochen")),
    )

    # 24. Austrian decimals with thousands-safe formatting and unchanged layout shift
    add(
        24, "layout_shift_zero_diff", "Netto yearly vs brutto monthly equivalent (zero diff)", True,
        make(24, "v1", "kelag", "Kärnten Netto/Brutto", "two_column_footnotes",
             "01.03.2026", "Fixpreis",
             arbeitspreis=_f(20.00, "ct/kWh", "netto"),
             grundpreis=_f(60.00, "€/Jahr", "netto"),
             preisgarantie_monate=_f(12, "Monate"),
             mindestvertragsdauer_monate=_f(0, "Monate")),
        make(24, "v2", "kelag", "Kärnten Netto/Brutto", "classic_table",
             "01.03.2026", "Fixpreis",
             arbeitspreis=_f(24.00, "ct/kWh", "brutto"),
             grundpreis=_f(6.00, "€/Monat", "brutto"),
             preisgarantie_monate=_f(12, "Monate"),
             mindestvertragsdauer_monate=_f(0, "Monate")),
    )

    return pairs
