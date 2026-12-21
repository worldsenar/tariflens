"""Four distinct Austrian Preisblatt/Tarifblatt PDF layout templates using ReportLab."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from datasets.generator.fonts import FontPair, ensure_fonts

TemplateName = Literal[
    "classic_table",
    "two_column_footnotes",
    "prose_list",
    "compact_two_page_card",
]


@dataclass(frozen=True)
class FieldRenderSpec:
    """How a single field should be rendered into a synthetic PDF."""

    value: float | int | None = None
    unit: str | None = None
    tax_basis: Literal["brutto", "netto", "unknown"] = "unknown"
    status: Literal["verified", "not_present", "ambiguous"] = "verified"
    label_override: str | None = None
    conflict_text: str | None = None
    in_footnote: bool = False
    footnote_note: str | None = None


@dataclass(frozen=True)
class TariffDocSpec:
    """Complete visual + ground-truth specification for one synthetic Austrian PDF version."""

    doc_id: str
    template: TemplateName
    supplier: str
    address: str
    tariff_name: str
    valid_from: str
    pricing_model: str
    customer_group: str = "Haushaltskunden (Lastprofil H0)"
    vat_text: str = "20 % USt."
    arbeitspreis: FieldRenderSpec = field(default_factory=FieldRenderSpec)
    grundpreis: FieldRenderSpec = field(default_factory=FieldRenderSpec)
    preisgarantie_monate: FieldRenderSpec = field(default_factory=FieldRenderSpec)
    mindestvertragsdauer_monate: FieldRenderSpec = field(default_factory=FieldRenderSpec)
    neukundenbonus: FieldRenderSpec = field(default_factory=FieldRenderSpec)
    gratismonate: FieldRenderSpec = field(default_factory=FieldRenderSpec)
    kuendigungsfrist_wochen: FieldRenderSpec = field(default_factory=FieldRenderSpec)
    extra_notes: tuple[str, ...] = ()


def fmt_at_num(value: float, decimals: int = 2) -> str:
    """Format a number in Austrian/German style (e.g. 1234.5 -> '1.234,50')."""
    if decimals == 0:
        return f"{round(value):,}".replace(",", ".")
    raw = f"{float(value):,.{decimals}f}"
    return raw.replace(",", "_").replace(".", ",").replace("_", ".")


def _tax_phrase(tax_basis: str) -> str:
    if tax_basis == "brutto":
        return "brutto (inkl. 20 % USt.)"
    if tax_basis == "netto":
        return "netto (zzgl. 20 % USt.)"
    return ""


def _build_display_items(
    spec: TariffDocSpec,
) -> tuple[list[tuple[str, str, str]], list[str], list[str]]:
    """Build (main_rows, footnotes, contract_notes) from a TariffDocSpec.

    Each main row is (label, value_text, marker).
    """
    main_rows: list[tuple[str, str, str]] = []
    footnotes: list[str] = []
    contract_notes: list[str] = []
    fn_idx = 0

    def next_marker() -> str:
        nonlocal fn_idx
        fn_idx += 1
        return "*" if fn_idx == 1 else f"{fn_idx})"

    def add_field(label: str, field_spec: FieldRenderSpec, value_text: str) -> None:
        if field_spec.status == "not_present" or field_spec.value is None:
            return
        if field_spec.in_footnote:
            marker = next_marker()
            main_rows.append((label, f"siehe Fußnote {marker}", marker))
            line = f"{marker} {label}: {value_text}"
            if field_spec.footnote_note:
                line = f"{line} ({field_spec.footnote_note})"
            footnotes.append(line)
        else:
            marker = ""
            if field_spec.footnote_note:
                marker = next_marker()
                footnotes.append(f"{marker} {field_spec.footnote_note}")
            main_rows.append((label, f"{value_text}{marker}", marker))
            if field_spec.conflict_text:
                conflict_marker = next_marker()
                footnotes.append(f"{conflict_marker} {field_spec.conflict_text}")

    # 1. Arbeitspreis
    ap = spec.arbeitspreis
    if ap.status != "not_present" and ap.value is not None:
        ap_label = ap.label_override or "Arbeitspreis"
        ap_tax = _tax_phrase(ap.tax_basis)
        ap_val = f"{fmt_at_num(ap.value, 2)} {ap.unit or 'ct/kWh'}"
        if ap_tax:
            ap_val = f"{ap_val} {ap_tax}"
        add_field(ap_label, ap, ap_val)

    # 2. Grundpreis
    gp = spec.grundpreis
    if gp.status != "not_present" and gp.value is not None:
        gp_label = gp.label_override or "Grundpreis"
        gp_tax = _tax_phrase(gp.tax_basis)
        gp_val = f"{fmt_at_num(gp.value, 2)} {gp.unit or '€/Monat'}"
        if gp_tax:
            gp_val = f"{gp_val} {gp_tax}"
        add_field(gp_label, gp, gp_val)

    # 3. Preisgarantie
    pg = spec.preisgarantie_monate
    if pg.status != "not_present" and pg.value is not None:
        pg_label = pg.label_override or "Preisgarantie"
        pg_val = f"{fmt_at_num(pg.value, 0)} Monate"
        add_field(pg_label, pg, pg_val)

    # 4. Mindestvertragsdauer / Bindungsfrist
    mv = spec.mindestvertragsdauer_monate
    if mv.status != "not_present" and mv.value is not None:
        mv_label = mv.label_override or "Bindungsfrist"
        if float(mv.value) == 0:
            mv_val = "ohne Bindung (0 Monate)"
        else:
            mv_val = f"{fmt_at_num(mv.value, 0)} Monate"
        add_field(mv_label, mv, mv_val)

    # 5. Neukundenbonus / Wechselbonus
    nb = spec.neukundenbonus
    if nb.status != "not_present" and nb.value is not None:
        nb_label = nb.label_override or "Neukundenbonus"
        nb_val = f"einmalig {fmt_at_num(nb.value, 2)} {nb.unit or '€'}"
        if nb.tax_basis in ("brutto", "netto"):
            nb_val = f"{nb_val} {nb.tax_basis}"
        add_field(nb_label, nb, nb_val)

    # 6. Gratismonate
    gm = spec.gratismonate
    if gm.status != "not_present" and gm.value is not None:
        gm_label = gm.label_override or "Gratismonate"
        gm_val = f"{fmt_at_num(gm.value, 0)} Gratismonate auf den Energiepreis"
        if float(gm.value) == 1:
            gm_val = "1 Gratismonat auf den Energiepreis"
        add_field(gm_label, gm, gm_val)

    # 7. Kündigungsfrist
    kf = spec.kuendigungsfrist_wochen
    if kf.status != "not_present" and kf.value is not None:
        kf_label = kf.label_override or "Kündigungsfrist"
        kf_val = f"{fmt_at_num(kf.value, 0)} {kf.unit or 'Wochen'}"
        add_field(kf_label, kf, kf_val)

    contract_notes.extend(spec.extra_notes)
    contract_notes.append(
        "Hinweis gemäß ElWOG 2010: Alle Energiepreise exkl. Netzentgelte, Steuern und Abgaben."
    )
    return main_rows, footnotes, contract_notes


def _styles(fonts: FontPair) -> dict[str, ParagraphStyle]:
    return {
        "title": ParagraphStyle(
            "Title",
            fontName=fonts.bold,
            fontSize=15,
            leading=19,
            textColor=colors.HexColor("#102A43"),
            spaceAfter=4,
        ),
        "subtitle": ParagraphStyle(
            "Subtitle",
            fontName=fonts.regular,
            fontSize=9.5,
            leading=13,
            textColor=colors.HexColor("#486581"),
            spaceAfter=8,
        ),
        "section": ParagraphStyle(
            "Section",
            fontName=fonts.bold,
            fontSize=11,
            leading=15,
            textColor=colors.HexColor("#1F4E79"),
            spaceBefore=10,
            spaceAfter=4,
        ),
        "body": ParagraphStyle(
            "Body",
            fontName=fonts.regular,
            fontSize=9.5,
            leading=13.5,
            textColor=colors.HexColor("#1F2933"),
            spaceAfter=3,
        ),
        "small": ParagraphStyle(
            "Small",
            fontName=fonts.regular,
            fontSize=8.0,
            leading=11,
            textColor=colors.HexColor("#52606D"),
            spaceAfter=2,
        ),
        "bold_cell": ParagraphStyle(
            "BoldCell",
            fontName=fonts.bold,
            fontSize=9.5,
            leading=12.5,
            textColor=colors.HexColor("#102A43"),
        ),
    }


def _render_classic_table(spec: TariffDocSpec, styles: dict[str, ParagraphStyle], fonts: FontPair):
    main_rows, footnotes, contract_notes = _build_display_items(spec)
    story = [
        Paragraph(f"{spec.supplier} — Preisblatt {spec.tariff_name}", styles["title"]),
        Paragraph(
            f"{spec.address} | Gültig ab: {spec.valid_from} | "
            f"Preismodell: {spec.pricing_model} | {spec.customer_group}",
            styles["subtitle"],
        ),
        Paragraph("Tarifübersicht & Vertragskonditionen", styles["section"]),
    ]

    table_data = [[
        Paragraph("Position", styles["bold_cell"]),
        Paragraph("Kondition / Preis", styles["bold_cell"]),
    ]]
    for label, val, _ in main_rows:
        table_data.append([Paragraph(label, styles["body"]), Paragraph(val, styles["body"])])

    table = Table(table_data, colWidths=[68 * mm, 102 * mm], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#D9E2EC")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#BCCCDC")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ]
        )
    )
    story.append(table)
    story.append(Spacer(1, 8))

    if footnotes:
        story.append(Paragraph("Fußnoten & Sonderbestimmungen", styles["section"]))
        for fn in footnotes:
            story.append(Paragraph(fn, styles["small"]))

    story.append(Spacer(1, 6))
    for note in contract_notes:
        story.append(Paragraph(note, styles["small"]))
    return story


def _render_two_column_footnotes(
    spec: TariffDocSpec, styles: dict[str, ParagraphStyle], fonts: FontPair
):
    main_rows, footnotes, contract_notes = _build_display_items(spec)
    story = [
        Paragraph(f"Tarifblatt: {spec.tariff_name}", styles["title"]),
        Paragraph(
            f"Lieferant: {spec.supplier} ({spec.address}) | Inkrafttreten: {spec.valid_from}",
            styles["subtitle"],
        ),
    ]

    mid = (len(main_rows) + 1) // 2
    left_lines = [f"<b>{label}:</b> {val}" for label, val, _ in main_rows[:mid]]
    right_lines = [f"<b>{label}:</b> {val}" for label, val, _ in main_rows[mid:]]
    left_cell = [
        Paragraph("Preise & Grunddaten", styles["section"]),
        Paragraph(f"Preismodell: {spec.pricing_model}", styles["body"]),
        *[Paragraph(line, styles["body"]) for line in left_lines],
    ]
    right_cell = [
        Paragraph("Vertragsdetails & Boni", styles["section"]),
        Paragraph(f"Kundengruppe: {spec.customer_group}", styles["body"]),
        *[Paragraph(line, styles["body"]) for line in right_lines],
    ]

    cols = Table([[left_cell, right_cell]], colWidths=[85 * mm, 85 * mm])
    cols.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBEFORE", (1, 0), (1, 0), 0.75, colors.HexColor("#CBD2D9")),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(cols)
    story.append(PageBreak())
    story.append(Paragraph("Erläuterungen, Fußnoten & rechtliche Hinweise", styles["section"]))
    for fn in footnotes:
        story.append(Paragraph(fn, styles["body"]))
    if not footnotes:
        story.append(Paragraph("Keine abweichenden Fußnoten.", styles["body"]))
    story.append(Spacer(1, 6))
    for note in contract_notes:
        story.append(Paragraph(note, styles["small"]))
    return story


def _render_prose_list(spec: TariffDocSpec, styles: dict[str, ParagraphStyle], fonts: FontPair):
    main_rows, footnotes, contract_notes = _build_display_items(spec)
    story = [
        Paragraph(f"Vertragsinformation Strom — {spec.tariff_name}", styles["title"]),
        Paragraph(
            f"{spec.supplier}, {spec.address} — gültig ab {spec.valid_from}",
            styles["subtitle"],
        ),
        Paragraph(
            f"Das Angebot gilt für {spec.customer_group} in Österreich. "
            f"Es handelt sich um das Preismodell {spec.pricing_model}.",
            styles["body"],
        ),
        Paragraph("Vereinbarte Preis- und Vertragsbestandteile:", styles["section"]),
    ]

    for label, val, _ in main_rows:
        lower = label.lower()
        if "arbeitspreis" in lower or "energiepreis" in lower:
            sentence = f"• Der {label} beträgt {val}."
        elif "grundpreis" in lower or "grundpauschale" in lower:
            sentence = f"• Die {label} beläuft sich auf {val}."
        else:
            sentence = f"• {label}: {val}."
        story.append(Paragraph(sentence, styles["body"]))

    if footnotes:
        story.append(Paragraph("Anmerkungen im Detail:", styles["section"]))
        for fn in footnotes:
            story.append(Paragraph(fn, styles["body"]))

    story.append(Spacer(1, 6))
    for note in contract_notes:
        story.append(Paragraph(note, styles["small"]))
    return story


def _render_compact_two_page_card(
    spec: TariffDocSpec, styles: dict[str, ParagraphStyle], fonts: FontPair
):
    main_rows, footnotes, contract_notes = _build_display_items(spec)
    price_rows = [
        r for r in main_rows if any(k in r[0].lower() for k in ("arbeit", "energie", "grund"))
    ]
    term_rows = [r for r in main_rows if r not in price_rows]

    story = [
        Paragraph(f"{spec.tariff_name}", styles["title"]),
        Paragraph(f"{spec.supplier} | {spec.address}", styles["subtitle"]),
        Paragraph(f"Gültig ab {spec.valid_from} — Preismodell: {spec.pricing_model}", styles["body"]),
        Paragraph("Seite 1: Energiepreise", styles["section"]),
    ]
    if price_rows:
        t1 = Table(
            [[Paragraph(label, styles["bold_cell"]), Paragraph(val, styles["body"])]
             for label, val, _ in price_rows],
            colWidths=[65 * mm, 105 * mm],
        )
        t1.setStyle(
            TableStyle(
                [
                    ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#1F4E79")),
                    ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD2D9")),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(t1)
    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            "Hinweis gemäß ElWOG 2010: Alle Energiepreise exkl. Netzentgelte, Steuern und Abgaben.",
            styles["small"],
        )
    )

    story.append(PageBreak())
    story.append(Paragraph("Seite 2: Vertragskonditionen & Hinweise", styles["section"]))
    for label, val, _ in term_rows:
        story.append(Paragraph(f"<b>{label}:</b> {val}", styles["body"]))
    if footnotes:
        story.append(Paragraph("Wichtige Fußnoten", styles["section"]))
        for fn in footnotes:
            story.append(Paragraph(fn, styles["body"]))
    story.append(Spacer(1, 6))
    for note in contract_notes:
        story.append(Paragraph(note, styles["small"]))
    return story


def render_preisblatt_pdf(spec: TariffDocSpec, output_path: str | Path) -> Path:
    """Render a TariffDocSpec to a PDF file using the configured layout template."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    fonts = ensure_fonts()
    styles = _styles(fonts)

    if spec.template == "classic_table":
        story = _render_classic_table(spec, styles, fonts)
    elif spec.template == "two_column_footnotes":
        story = _render_two_column_footnotes(spec, styles, fonts)
    elif spec.template == "prose_list":
        story = _render_prose_list(spec, styles, fonts)
    elif spec.template == "compact_two_page_card":
        story = _render_compact_two_page_card(spec, styles, fonts)
    else:
        raise ValueError(f"Unknown template: {spec.template}")

    doc = SimpleDocTemplate(
        str(out),
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=f"{spec.supplier} - {spec.tariff_name}",
        author="TarifLens Synthetic Generator (AT)",
    )
    doc.build(story)
    return out


def spec_to_ground_truth(spec: TariffDocSpec) -> dict:
    """Convert a TariffDocSpec into a canonical ground-truth dictionary."""
    def field_dict(fs: FieldRenderSpec) -> dict:
        if fs.status == "not_present" or fs.value is None:
            return {
                "value": None,
                "unit": None,
                "tax_basis": "unknown",
                "status": "not_present",
            }
        return {
            "value": fs.value,
            "unit": fs.unit,
            "tax_basis": fs.tax_basis,
            "status": fs.status,
        }

    return {
        "doc_id": spec.doc_id,
        "template": spec.template,
        "supplier": spec.supplier,
        "tariff_name": spec.tariff_name,
        "valid_from": spec.valid_from,
        "pricing_model": spec.pricing_model,
        "fields": {
            "arbeitspreis": field_dict(spec.arbeitspreis),
            "grundpreis": field_dict(spec.grundpreis),
            "preisgarantie_monate": field_dict(spec.preisgarantie_monate),
            "mindestvertragsdauer_monate": field_dict(spec.mindestvertragsdauer_monate),
            "neukundenbonus": field_dict(spec.neukundenbonus),
            "gratismonate": field_dict(spec.gratismonate),
            "kuendigungsfrist_wochen": field_dict(spec.kuendigungsfrist_wochen),
        },
    }
