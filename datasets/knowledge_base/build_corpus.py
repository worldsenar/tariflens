"""Build the Austrian energy regulatory & policy RAG corpus (~25-32K tokens).

Creates 9 structured Markdown documents in datasets/knowledge_base/docs/
and writes datasets/knowledge_base/corpus_manifest.json with strict metadata:
supplier, contract_type, document_type, valid_from, valid_until, jurisdiction,
source_priority.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

KB_DIR = Path(__file__).resolve().parent
DOCS_DIR = KB_DIR / "docs"


def _expand_section(
    header: str,
    core_paragraphs: list[str],
    compliance_checklist: list[str],
    example_case: str,
) -> str:
    """Format a realistic, rich Austrian legal/policy section with clear structure."""
    lines = [f"## {header}", ""]
    lines.extend(p + "\n" for p in core_paragraphs)
    if compliance_checklist:
        lines.append("### Prüf- und Dokumentationspflichten")
        for item in compliance_checklist:
            lines.append(f"- {item}")
        lines.append("")
    lines.append("### Praxisbeispiel für die Tarifprüfung (AT)")
    lines.append(example_case)
    lines.append("")
    return "\n".join(lines)


def _elwog_doc() -> str:
    sections = [
        _expand_section(
            "§ 76 ElWOG 2010 — Recht auf Grundversorgung",
            [
                ("Haushaltskunden sowie Kleinunternehmen im Sinne des Elektrizitätswirtschafts- und "
                "-organisationsgesetzes 2010 (ElWOG 2010) können sich gegenüber jedem "
                "Stromlieferanten, der in Österreich Haushaltskunden beliefert, auf die "
                "Grundversorgung berufen. Der Lieferant ist in diesem Fall verpflichtet, einen "
                "Vertrag zu den allgemeinen Bedingungen der Grundversorgung abzuschließen und "
                "die Energiebelieferung zu den veröffentlichten Grundversorgungstarifen sicherzustellen."),
                ("Der Grundversorgungstarif darf für Verbraucher nicht höher sein als jener Tarif, "
                "den der Lieferant für die größte Anzahl seiner Haushaltskunden im jeweiligen "
                "Netzgebiet anwendet. Eine Sicherheitsleistung oder Vorauszahlung darf im Rahmen "
                "der Grundversorgung höchstens in Höhe einer monatlichen Teilbetragszahlung "
                "verlangt werden. Bestehende Zahlungsrückstände aus früheren Verträgen rechtfertigen "
                "keine Ablehnung der Grundversorgung, sofern die laufenden Zahlungen geleistet werden."),
                ("Für die automatisierte Tarifprüfung bedeutet dies, dass Preisblätter mit der "
                "Kennzeichnung Grundversorgung getrennt von Aktions- und Fixpreistarifen zu "
                "bewerten sind. Rabatte wie Wechselboni oder Gratismonate sind bei der "
                "Grundversorgung in der Regel nicht vorgesehen."),
            ],
            [
                "Prüfen, ob im Preisblatt ausdrücklich Grundversorgung gemäß § 76 ElWOG vermerkt ist.",
                "Sicherstellen, dass keine überhöhte Kaution (> 1 Monatsteilbetrag) verlangt wird.",
                "Verifizieren, dass der Tarif nicht über dem Haupttarif für Bestandskunden liegt.",
                "Bei Zahlungsverzug zunächst Mahnstufen und Ratenplanangebot gemäß AGB prüfen.",
            ],
            "Ein Haushaltskunde in 1100 Wien beruft sich nach einem Zahlungsrückstand beim "
            "Vorlieferanten auf § 76 ElWOG 2010. Die CRM-Prüfung ordnet den Grundversorgungstarif "
            "korrekt zu, akzeptiert eine Vorauszahlung in Höhe von einem Monatsteilbetrag und "
            "markiert den Vorgang zur Standardfreigabe ohne Ablehnungsrisiko.",
        ),
        _expand_section(
            "§ 77 ElWOG 2010 — Lieferantenwechsel und Wechselprozess",
            [
                ("Der Lieferantenwechsel ist für alle Endverbraucher in Österreich kostenlos und "
                "muss innerhalb von höchstens drei Wochen ab Einlangen der Wechselmeldung beim "
                "Netzbetreiber abgeschlossen werden. Netzbetreiber und Lieferanten sind verpflichtet, "
                "den Wechselprozess elektronisch über die einheitliche österreichische Marktkommunikation "
                "(EDA-Plattform) diskriminierungsfrei und transparent abzuwickeln."),
                ("Vertragsstrafen oder Bearbeitungsgebühren für einen ordnungsgemäßen Wechsel nach "
                "Ablauf einer zulässigen Bindungsfrist sind unzulässig. Die Schlussrechnung durch "
                "den bisherigen Lieferanten hat spätestens sechs Wochen nach Beendigung des "
                "Belieferungsverhältnisses zu erfolgen."),
                ("Bei einer Tarifänderung mit Widerspruchsrecht hat der Wechselprozess Vorrang vor "
                "etwaigen vertraglichen Kündigungsfristen, sofern der Kunde innerhalb der gesetzlichen "
                "Widerspruchsfrist reagiert."),
            ],
            [
                "Wechselfrist von maximal 3 Wochen in der Kundenkommunikation korrekt ausweisen.",
                "Keine Wechselgebühr oder administrative Bearbeitungsgebühr im CRM akzeptieren.",
                "Schlussrechnungsfrist (6 Wochen nach Lieferende) im Follow-up überwachen.",
            ],
            "Eine Kundin in 8010 Graz wechselt nach einer angekündigten Preiserhöhung über einen "
            "neuen Anbieter. Der bisherige Lieferant darf keine Wechselgebühr verrechnen und muss "
            "die Abschlussrechnung binnen sechs Wochen ab dem tatsächlichen Wechselstichtag legen.",
        ),
        _expand_section(
            "§ 78 ElWOG 2010 — Stromkennzeichnung und Herkunftsnachweise",
            [
                ("Jeder Stromlieferant in Österreich ist verpflichtet, auf Rechnungen sowie in "
                "Werbematerialien und Preisblättern den Anteil der einzelnen Primärenergieträger "
                "(Wasserkraft, Windkraft, Photovoltaik, Biomasse, sonstige Ökoenergie, fossile "
                "Energieträger) an seinem gesamten Liefermix des vorangegangenen Jahres anzugeben."),
                ("Zusätzlich sind die durch die Stromerzeugung verursachten Umweltauswirkungen "
                "(CO2-Emissionen in g/kWh und radioaktiver Abfall in mg/kWh) transparent auszuweisen. "
                "Die Angaben unterliegen der jährlichen Prüfung durch die Regulierungsbehörde E-Control "
                "und müssen durch entsprechende Herkunftsnachweise belegt werden."),
                ("Wird ein Tarif als 100 % Ökostrom aus Österreich vermarktet, müssen sämtliche "
                "zugeordneten Herkunftsnachweise in Österreich ausgestellt oder anerkannt worden sein."),
            ],
            [
                "Prüfen, ob das Preisblatt oder der Anhang den aktuellen Stromkennzeichnungsblock enthält.",
                "Bei Änderungen von Ökostrom-Zertifikaten Kundeninformation vorbereiten.",
                "Unstimmigkeiten zwischen Produktname (z. B. Natur/Öko) und Energieträgermix melden.",
            ],
            "Ein Tarifwechsel von 'Strom Fix' auf 'EcoStrom 100' wird geprüft. Das neue Preisblatt "
            "weist 100 % Wasserkraft aus Österreich sowie 0 g/kWh CO2 aus, wodurch der Nachweis "
            "gemäß § 78 ElWOG 2010 vollständig erfüllt ist.",
        ),
        _expand_section(
            "§ 80 ElWOG 2010 — Preisänderungen, Widerspruchsrecht und Mitteilungsfristen",
            [
                ("Änderungen der Geschäftsbedingungen oder der vereinbarten Strompreise sind "
                "gegenüber Verbrauchern im Sinne des KSchG und Kleinunternehmen mindestens einen "
                "Monat vor ihrem beabsichtigten Wirksamwerden in nachvollziehbarer, persönlicher "
                "Form (schriftlich oder auf einem dauerhaften Datenträger, etwa per E-Mail) "
                "mitzuteilen. Die Mitteilung muss Anlass, Voraussetzung, Umfang und Zeitpunkt "
                "der Änderung klar und verständlich darstellen."),
                ("Kunden steht bei einer einseitigen Änderung der Entgelte oder AGB ein "
                "gesetzliches Widerspruchsrecht zu. Die Widerspruchsfrist beträgt mindestens "
                "vier Wochen ab Zugang der Änderungsmitteilung. Übt der Kunde das Widerspruchsrecht "
                "fristgerecht aus, endet das Vertragsverhältnis mit dem Zeitpunkt des Wirksamwerdens "
                "der Änderung — frühestens jedoch zum Ende eines Übergangszeitraums gemäß Absatz 2a "
                "ElWOG 2010 (drei Monate ab Erklärung des Widerspruchs bzw. nach Absprache)."),
                ("Das Preisblatt muss den alten und den neuen Arbeitspreis (in ct/kWh) sowie den "
                "Grundpreis (in €/Monat oder €/Jahr) jeweils brutto (inkl. 20 % USt.) und netto "
                "gegenüberstellen, damit der Kunde die finanzielle Auswirkung unmittelbar erkennen kann."),
            ],
            [
                "Mindestens 1 Monat Vorlaufzeit zwischen Zustellung der Mitteilung und Gültig-ab-Datum prüfen.",
                "Ausdrücklichen Hinweis auf das gesetzliche Widerspruchsrecht (mindestens 4 Wochen) verifizieren.",
                "Alte und neue Preise inkl. 20 % USt. und geschätztem Jahreskosten-Effekt gegenüberstellen.",
                "Bei fehlendem Hinweis auf Widerspruchsrecht Eskalation an Legal Compliance auslösen.",
                "Prüfen, ob während einer aufrechten Preisgarantie überhaupt eine einseitige Preiserhöhung zulässig ist.",
            ],
            "Ein Lieferant kündigt am 15.04.2026 eine Erhöhung des Arbeitspreises von 18,00 ct/kWh "
            "auf 21,60 ct/kWh brutto ab 01.06.2026 an. Die Vorlaufzeit beträgt mehr als einen Monat "
            "und erfüllt die Mindestanforderung des § 80 ElWOG 2010; dennoch muss die Mitteilung "
            "das vierwöchige Widerspruchsrecht sowie die exakte Begründung der Änderung enthalten.",
        ),
        _expand_section(
            "§ 80 Abs. 2 ElWOG 2010 — Mindestvertragsdauer, Bindungsfrist und Kündigungsfrist",
            [
                ("Bei Verträgen mit Verbrauchern im Sinne des KSchG und Kleinunternehmen darf die "
                "vereinbarte Erstlaufzeit bzw. Mindestvertragsdauer (Bindungsfrist) zwölf Monate "
                "nicht überschreiten. Nach Ablauf einer solchen Bindungsfrist geht der Vertrag "
                "regelmäßig in ein unbefristetes Vertragsverhältnis über, sofern er nicht ordentlich "
                "gekündigt wurde."),
                ("Die ordentliche Kündigungsfrist für Haushaltskunden darf höchstens zwei Wochen "
                "betragen. Für Lieferanten gilt bei unbefristeten Verträgen eine Mindestkündigungsfrist "
                "von acht Wochen. Längere Bindungsfristen (etwa 18 oder 24 Monate) oder Kündigungsfristen "
                "über zwei Wochen zu Lasten von Haushaltskunden sind gemäß ElWOG 2010 unzulässig "
                "bzw. rechtlich zwingend zu prüfen."),
                ("Wird in einem neuen Preisblatt eine bestehende Vereinbarung 'ohne Bindung' in eine "
                "Bindungsfrist von zwölf Monaten geändert, liegt eine wesentliche Vertragsänderung "
                "vor, die das Widerspruchsrecht nach § 80 ElWOG 2010 auslöst."),
            ],
            [
                "Jede Bindungsfrist > 12 Monate sofort mit Risk Flag BINDUNGSFRIST_OVER_12M versehen.",
                "Kündigungsfristen > 2 Wochen für Haushaltskunden zur juristischen Prüfung eskalieren.",
                "Wechsel von 'ohne Bindung' auf 12 Monate Bindung als wesentliche Verschlechterung markieren.",
            ],
            "Ein aktualisiertes Preisblatt sieht eine Mindestvertragsdauer von 24 Monaten und "
            "eine Kündigungsfrist von vier Wochen vor. TarifLens markiert beide Punkte als High-Risk "
            "gemäß § 80 Abs. 2 ElWOG 2010 und blockiert die automatische Freigabe.",
        ),
        _expand_section(
            "§ 81 & § 82 ElWOG 2010 — Rechnungslegung, Teilbeträge und Transparenz",
            [
                ("Stromlieferanten müssen mindestens einmal jährlich eine transparente und "
                "übersichtliche Jahresabrechnung erstellen. Diese muss den Verbrauch im "
                "Abrechnungszeitraum, den Vorjahresverbrauch zum Vergleich, die einzelnen "
                "Preisbestandteile (Energiepreis, Netznutzungsentgelt, Steuern, Abgaben, 20 % USt.) "
                "sowie gewährte Rabatte, Wechselboni und Gratismonate getrennt ausweisen."),
                ("Die Höhe der monatlichen oder vierteljährlichen Teilbetragszahlungen muss sich "
                "sachlich am zu erwartenden Jahresverbrauch orientieren und darf bei wesentlichen "
                "Verbrauchs- oder Preisänderungen angepasst werden. Kunden haben das Recht, eine "
                "unverhältnismäßig hohe Teilbetragsvorschreibung unter Vorlage plausibler "
                "Verbrauchsdaten herabsetzen zu lassen."),
                ("Rabatte und Gratismonate sind auf der Jahresrechnung nachvollziehbar vom "
                "Energiepreis abzuziehen; für Netzentgelte und gesetzliche Abgaben gelten "
                "Energielieferanten-Rabatte grundsätzlich nicht."),
            ],
            [
                "Trennung zwischen Energiepreis, Netzentgelten und Steuern/Abgaben kontrollieren.",
                "Korrekte Anrechnung einmaliger Boni und Gratismonate im ersten Belieferungsjahr prüfen.",
                "Bei Preissteigerungen prüfen, ob die vorgeschlagenen Teilbeträge realistisch skaliert sind.",
            ],
            "Ein Kunde mit 3.500 kWh Jahresverbrauch erhält zwei Gratismonate auf den Energiepreis. "
            "Die Abrechnung weist zuerst den vollen Jahresenergiepreis aus und zieht dann exakt "
            "2/12 des Energiepreises (ohne Netzentgelte) als Rabattzeile ab.",
        ),
        _expand_section(
            "§ 83 ElWOG 2010 — Verbraucherrechte bei Vorauszahlung und Online-Portalen",
            [
                ("Verlangt ein Lieferant von Haushaltskunden verschiedene Zahlungsmodalitäten, "
                "müssen diese angemessen, diskriminierungsfrei und transparent sein. Bei "
                "Online-Tarifen mit verpflichtender E-Mail-Kommunikation ist der Kunde vor "
                "Vertragsabschluss deutlich darauf hinzuweisen, dass sämtliche Vertrags- und "
                "Preisänderungsmitteilungen elektronisch über das Kundenportal oder per E-Mail "
                "zugestellt werden."),
                ("Ein Entgelt für eine Papierrechnung darf gegenüber Verbrauchern nur dann "
                "verrechnet werden, wenn dies rechtlich zulässig und im Preisblatt klar "
                "ausgewiesen ist. Im Zweifelsfall ist eine kostenfreie elektronische Übermittlung "
                "als Standard anzubieten."),
            ],
            [
                "Online-Kommunikationspflicht und E-Mail-Zustellklauseln im Preisblatt dokumentieren.",
                "Zusatzentgelte für Zahlschein oder Papierrechnung auf Transparenz prüfen.",
            ],
            "Ein Online-Bonus von 60 € wird an die ausschließliche Rechnungszustellung per E-Mail "
            "geknüpft. Das CRM dokumentiert die Bedingung und verhindert den Bonusverlust durch "
            "versehentliche Umstellung auf Postversand.",
        ),
    ]
    return "# ElWOG 2010 — Auszug für Stromlieferverträge (Österreich)\n\n" + "\n".join(sections)


def _econtrol_doc() -> str:
    sections = [
        _expand_section(
            "EC-01 — Preisbestandteile im österreichischen Strommarkt und 20 % USt.",
            [
                ("In Österreich besteht die gesamte Stromrechnung eines Haushaltskunden aus drei "
                "klar getrennten Blöcken: erstens dem reinen Energiepreis (Arbeitspreis in ct/kWh "
                "und Grundpreis in €/Monat oder €/Jahr), zweitens den regulierten Netzentgelten "
                "(Systemnutzungsentgelte des lokalen Netzbetreibers) und drittens den Steuern und "
                "Abgaben (Elektrizitätsabgabe, Gebrauchsabgabe, Erneuerbaren-Förderbeitrag sowie "
                "20 % Umsatzsteuer)."),
                ("Auf Energiepreisblättern österreichischer Lieferanten wird daher standardmäßig "
                "der Vermerk 'exkl. Netzentgelte, Steuern und Abgaben' angebracht. Der Lieferant "
                "beeinflusst ausschließlich den Energiepreisblock. Für korrekte Preisvergleiche "
                "müssen Netto-Preise exakt mit dem Faktor 1,20 in Brutto-Preise inkl. 20 % USt. "
                "umgerechnet werden."),
                ("E-Control empfiehlt ausdrücklich, Verbrauchern stets sowohl Netto- als auch "
                "Bruttobeträge anzugeben, damit eine Verwechslung mit dem deutschen Mehrwertsteuersatz "
                "(19 %) oder zwischen Netto- und Bruttoangaben ausgeschlossen ist."),
            ],
            [
                "Alle Vergleiche immer auf Basis ct/kWh brutto (20 % USt.) und €/Jahr brutto normieren.",
                "Sicherstellen, dass Netzentgelte nicht fälschlich in den Arbeitspreis addiert werden.",
                "Bei fehlender Steuerbasis (weder brutto noch netto genannt) Prüfung erzwingen.",
            ],
            "Ein Preisblatt weist 15,00 ct/kWh netto aus, das Folgeblatt 18,00 ct/kWh brutto. "
            "Nach Multiplikation mit 1,20 (20 % USt.) ergibt sich exakt derselbe Energiepreis von "
            "18,00 ct/kWh brutto (0,00 € Kostendifferenz).",
        ),
        _expand_section(
            "EC-02 — Tarifkalkulator-Methodik: 1. Vertragsjahr vs. Folgekosten (Recurring)",
            [
                ("Der offizielle Tarifkalkulator der E-Control unterscheidet bei der "
                "Jahreskostenberechnung strikt zwischen den effektiven Kosten im ersten "
                "Belieferungsjahr (inklusive einmaliger Neukundenboni, Wechselrabatte und "
                "Gratismonate) und den dauerhaften laufenden Jahreskosten ab dem zweiten Jahr "
                "(ohne einmalige Rabatte)."),
                ("Gerade bei österreichischen Aktionstarifen mit zwei oder drei Gratismonaten "
                "kann der Preis im ersten Jahr deutlich unter dem Marktpreis liegen, während "
                "die laufenden Kosten ab Monat 13 spürbar ansteigen. Eine seriöse Entscheidungshilfe "
                "muss daher immer beide Kennzahlen nebeneinander ausweisen."),
                ("Für Haushaltskunden gilt in Österreich ein typischer Referenzverbrauch von "
                "3.500 kWh pro Jahr (Wohnung: ca. 1.500–2.500 kWh, Einfamilienhaus: 4.500–6.000 kWh)."),
            ],
            [
                "Beide Werte ausweisen: total_first_year_eur und total_recurring_year_eur.",
                "Gratismonate nur auf den Energiepreis anrechnen, sofern im Preisblatt nicht anders geregelt.",
                "Auszahlungsbedingungen von Neukundenboni (z. B. erst nach 12 Monaten) dokumentieren.",
            ],
            "Bei 3.500 kWh Jahresverbrauch steigen die laufenden Jahreskosten um +91,00 € (+13,4 %), "
            "während ein gewährter Gratismonat den Anstieg im ersten Jahr optisch auf +31,21 € (+4,6 %) "
            "dämpft. Beide Zahlen werden dem Prüfer klar angezeigt.",
        ),
        _expand_section(
            "EC-03 — Fixpreistarife vs. Float- und Index-Tarife (ÖSPI)",
            [
                ("Ein Fixpreistarif garantiert den vereinbarten Arbeitspreis (und häufig auch den "
                "Grundpreis) über einen definierten Zeitraum, meist zwölf Monate. Das Marktpreisrisiko "
                "trägt in diesem Fall der Lieferant. Bei einem Float- oder Index-Tarif wird der "
                "Arbeitspreis regelmäßig (monatlich oder quartalsweise) an einen objektiven "
                "Börsen- oder Energiepreisindex angepasst — in Österreich besonders häufig an den "
                "Österreichischen Strompreisindex (ÖSPI) der Energieagentur oder an EPEX-Spotpreise."),
                ("Ein Wechsel von einem Fixpreis auf einen Float-/ÖSPI-Tarif bedeutet eine "
                "strukturelle Änderung des Risikoprofils für den Kunden. Selbst wenn der aktuelle "
                "Startpreis des Float-Tarifs unter dem bisherigen Fixpreis liegt, muss das fehlende "
                "Preisabsicherungsniveau als erhöhtes Risiko ausgewiesen werden."),
            ],
            [
                "Preismodell explizit klassifizieren: Fixpreis vs. Float/ÖSPI.",
                "Wechsel von Fixpreis auf Float/ÖSPI immer mit High-Risk-Flag markieren.",
                "Indexquelle, Anpassungsintervall und etwaigen Berechnungsaufschlag (ct/kWh) festhalten.",
            ],
            "Ein Kunde wechselt von 'Fix 12' (18,50 ct/kWh, 12 Monate Preisgarantie) auf einen "
            "ÖSPI-basierten Floattarif mit aktuellem Startpreis von 17,90 ct/kWh. Trotz niedrigerem "
            "Startwert wird auf das Preissteigerungsrisiko bei steigenden Großhandelspreisen hingewiesen.",
        ),
        _expand_section(
            "EC-04 — Schlichtungsstelle der E-Control (§ 26 E-ControlG)",
            [
                ("Können sich Endverbraucher und Stromlieferant bei Streitigkeiten über Rechnungen, "
                "Preisänderungen, Boni oder einen Lieferantenwechsel nicht direkt einigen, steht "
                "kostenfrei die Streitschlichtungsstelle der E-Control zur Verfügung. Voraussetzung "
                "ist ein vorangegangener Einigungsversuch mit dem Lieferanten."),
                ("Lieferanten sind verpflichtet, auf ihrer Website, in den AGB und auf Rechnungen "
                "auf die Kontaktdaten der Schlichtungsstelle hinzuweisen. Während eines laufenden "
                "Schlichtungsverfahrens darf die Stromversorgung wegen der strittigen Forderung "
                "nicht abgeschaltet werden."),
            ],
            [
                "Hinweis auf die E-Control-Schlichtungsstelle bei eskalierten Kundenbeschwerden einfügen.",
                "Mahnstopp-Status bei offenen Schlichtungsfällen im CRM sicherstellen.",
            ],
            "Ein Kunde bestreitet die Rechtmäßigkeit einer kurzfristigen Preiserhöhung ohne "
            "vorherige vierwöchige Widerspruchsfrist und ruft die E-Control-Schlichtungsstelle an. "
            "Der strittige Differenzbetrag wird bis zur Klärung im CRM von der Mahnung ausgenommen.",
        ),
        _expand_section(
            "EC-05 — Smart Meter (IME-VO) und dynamische Liefertarife",
            [
                ("Durch den österreichischen Smart-Meter-Rollout stehen Verbrauchsdaten im "
                "15-Minuten-Intervall (Opt-in) zur Verfügung. Lieferanten dürfen auf dieser Basis "
                "stündliche oder viertelstündliche dynamische Stromtarife anbieten. Diese Tarife "
                "erfordern eine gesonderte Risikoaufklärung über kurzfristige Preisspitzen."),
                ("Standard-Haushaltstarife (Lastprofil H0) dürfen nicht ohne ausdrückliche Zustimmung "
                "des Kunden in einen dynamischen Viertelstundentarif umgestellt werden."),
            ],
            [
                "Prüfen, ob ein aktiver Smart Meter im Opt-in-Modus vorausgesetzt wird.",
                "Dynamische Tarife nicht automatisch mit H0-Standardtarifen gleichsetzen.",
            ],
            "Ein Haushalt ohne aktiviertes 15-Minuten-Intervall am Smart Meter erhält ein Angebot "
            "für einen Spot-Tarif. Die Prüfung weist darauf hin, dass zunächst die "
            "Zählpunkt-Konfiguration beim Netzbetreiber umzustellen ist.",
        ),
        _expand_section(
            "EC-06 — Transparenzanforderungen an Rabatte, Wechselboni und Gratismonate",
            [
                ("E-Control fordert, dass sämtliche Rabatte und Boni im Preisblatt mit ihrer exakten "
                "Bemessungsgrundlage, der Bezugsdauer und eventuellen Rückforderungsbedingungen "
                "angeführt werden. Besonders zu prüfen sind Klauseln, die einen Neukundenbonus oder "
                "Gratismonate bei vorzeitigem Wechsel oder Widerspruch wieder verfallen lassen."),
                ("Ein Rabatt, der nur für zwölf Monate gilt, muss klar von einer dauerhaften "
                "Preissenkung abgegrenzt werden. Fußnoten dürfen keine wesentlichen Einschränkungen "
                "verstecken, die dem Haupttext des Preisblatts widersprechen."),
            ],
            [
                "Widersprüche zwischen Haupttext und Fußnoten sofort als 'ambiguous' markieren.",
                "Bedingungen für die Bonusauszahlung (Stichtag, Mindestbezug) aus der Fußnote extrahieren.",
            ],
            "Im Haupttext steht '12 Monate Preisgarantie', in Fußnote 2) jedoch '6 Monate für "
            "Aktionsabschlüsse'. TarifLens stuft das Feld als 'ambiguous' ein und leitet es an "
            "einen Sachbearbeiter weiter.",
        ),
    ]
    return "# E-Control Leitlinien & Marktregeln (Österreich)\n\n" + "\n".join(sections)


def _supplier_agb(
    supplier: str,
    city: str,
    contract_type: str,
    valid_from: str,
    valid_until: str | None,
    prefix: str,
    notice_weeks: int,
    binding_months: int,
    bonus_rule: str,
    price_rule: str,
    special_clause: str,
    expired_note: str | None = None,
) -> str:
    status_banner = (
        f"**ACHTUNG — ABGELAUFENE HISTORISCHE VERSION (gültig bis {valid_until}). "
        f"Nicht für neue Tarifprüfungen ab 2026 verwenden!**\n\n{expired_note}\n\n"
        if valid_until
        else ""
    )
    sections = [
        _expand_section(
            f"{prefix}-§1 Geltungsbereich und Vertragspartner",
            [
                f"Diese Allgemeinen Stromlieferbedingungen (AGB) gelten für die Belieferung von "
                f"Haushaltskunden und Kleinunternehmen in Österreich durch {supplier} (Sitz: {city}) "
                f"im Preismodell {contract_type}. Sie gelten ab {valid_from}"
                + (f" bis einschließlich {valid_until}." if valid_until else " bis auf Widerruf."),
                ("Sämtliche Energiepreise verstehen sich exklusive Netzentgelte, gesetzlicher "
                "Steuern, Abgaben und der österreichischen Umsatzsteuer von 20 %, sofern nicht "
                "ausdrücklich brutto (inkl. 20 % USt.) ausgewiesen."),
                special_clause,
            ],
            [
                f"Nur für Verträge von {supplier} im Tariftyp {contract_type} anwenden.",
                f"Gültigkeitszeitraum prüfen (valid_from={valid_from}, valid_until={valid_until or 'offen'}).",
            ],
            f"Bei einer Tarifprüfung für {supplier} ({contract_type}) ab 2026 dürfen nur AGB-Dokumente "
            f"mit passendem Lieferanten und offenem oder passendem Gültigkeitszeitraum herangezogen werden.",
        ),
        _expand_section(
            f"{prefix}-§2 Preismodell, Preisgarantie und Preisanpassungen",
            [
                price_rule,
                (f"Soweit eine einseitige Preisänderung durch {supplier} gesetzlich und vertraglich "
                f"zulässig ist, erfolgt die Mitteilung mindestens einen Monat vor Wirksamwerden "
                f"in Textform (E-Mail oder Brief) gemäß § 80 ElWOG 2010. Dem Kunden steht ein "
                f"vierwöchiges Widerspruchsrecht ab Zugang zu."),
                ("Von einer eingeschränkten Preisgarantie ausgenommen sind gesetzliche Änderungen "
                "der Umsatzsteuer, der Elektrizitätsabgabe, neuer hoheitlicher Abgaben sowie "
                "regulierte Systemnutzungsentgelte des Netzbetreibers."),
            ],
            [
                "Umfang der Preisgarantie (voll vs. eingeschränkt) genau prüfen.",
                "Bei Preisänderungen das Datum der Mitteilung mit dem Gültig-ab-Datum abgleichen.",
            ],
            f"Ein Bestandskunde von {supplier} erhält eine Mitteilung über eine Preisanpassung. "
            f"Die Prüfung vergleicht die neue Klausel gegen {prefix}-§2 und stellt sicher, dass "
            f"die gesetzliche Vorlaufzeit und die Ausnahmen korrekt benannt sind.",
        ),
        _expand_section(
            f"{prefix}-§3 Vertragslaufzeit, Bindungsfrist und Kündigung",
            [
                (f"Die reguläre Erstbindungsfrist für Neukunden beträgt in diesem Tarifmodell "
                f"{binding_months} Monate ab Lieferbeginn. Nach Ablauf der Bindungsfrist läuft der "
                f"Vertrag auf unbestimmte Zeit weiter."),
                (f"Die ordentliche Kündigungsfrist für Haushaltskunden beträgt {notice_weeks} Wochen. "
                f"Kündigungen bedürfen der Textform (z. B. E-Mail, Kundenportal oder Brief) oder "
                f"erfolgen automatisch über den neuen Lieferanten im Zuge des Lieferantenwechsels."),
                ("Bei einer berechtigten Ausübung des Widerspruchsrechts wegen einer Preiserhöhung "
                "entfällt eine noch laufende Bindungsfrist ohne Kostenfolgen für den Kunden."),
            ],
            [
                f"Bindungsfrist im Preisblatt gegen Standardwert ({binding_months} Monate) abgleichen.",
                f"Kündigungsfrist ({notice_weeks} Wochen) und Widerspruchsfolgen korrekt kommunizieren.",
            ],
            f"Widerspricht ein Kunde von {supplier} fristgerecht einer angekündigten Preiserhöhung, "
            f"darf trotz ursprünglicher Bindungsfrist von {binding_months} Monaten keine "
            f"Vertragsstrafe berechnet werden.",
        ),
        _expand_section(
            f"{prefix}-§4 Neukundenbonus, Wechselbonus und Gratismonate",
            [
                bonus_rule,
                ("Einmalige Boni und Gratismonate gelten ausschließlich für das erste Belieferungsjahr "
                "und nicht für anschließende Verlängerungszeiträume. Eine Barauszahlung von "
                "Gutschriften vor der ersten Jahresabrechnung ist ausgeschlossen."),
                ("Bei vorzeitiger Vertragsauflösung auf Wunsch des Kunden innerhalb der ersten zwölf "
                "Belieferungsmonate kann ein gewährter Neukundenbonus gemäß den im Preisblatt "
                "genannten Bedingungen anteilig oder vollständig entfallen."),
            ],
            [
                "Stichtag und Bedingungen für Bonus/Gratismonate im CRM vermerken.",
                "Hinweis auf Wegfall im 2. Belieferungsjahr im Kostenvergleich sichtbar machen.",
            ],
            f"Ein Wechselkunde bei {supplier} erhält seinen Bonus erst auf der ersten "
            f"Jahresrechnung. Der CRM-Berater weist ausdrücklich auf die höheren Recurring-Kosten "
            f"ab dem zweiten Jahr hin.",
        ),
        _expand_section(
            f"{prefix}-§5 Zahlung, Abrechnung und Kundenkommunikation",
            [
                (f"{supplier} legt einmal jährlich eine detaillierte Jahresabrechnung vor. "
                f"Zahlungen erfolgen per SEPA-Lastschrift oder Überweisung in zehn bis zwölf "
                f"monatlichen Teilbeträgen. Die Anpassung der Teilbeträge erfolgt automatisch "
                f"entsprechend dem Jahresverbrauch und den jeweils gültigen Energiepreisen."),
                ("Bei Online-Tarifen erfolgt die gesamte Vertrags- und Preisänderungskommunikation "
                "über die vom Kunden hinterlegte E-Mail-Adresse sowie das elektronische Kundenportal. "
                "Kunden sind verpflichtet, Änderungen ihrer E-Mail-Adresse unverzüglich bekannt zu geben."),
            ],
            [
                "Zahlungsart (SEPA vs. Erlagschein) auf Zusatzgebühren prüfen.",
                "Zustellkanal für § 80 ElWOG Mitteilungen dokumentieren.",
            ],
            f"Nach einer Tarifumstellung bei {supplier} prüft das CRM, ob der SEPA-Auftrag aktiv "
            f"bleibt und die neue Teilbetragsvorschreibung plausibel zum Verbrauch von 3.500 kWh passt.",
        ),
        _expand_section(
            f"{prefix}-§6 Störungen, Haftung und Streitschlichtung",
            [
                ("Für die technische Qualität der Stromversorgung und Netzstörungen ist ausschließlich "
                "der örtliche Verteilernetzbetreiber zuständig. Lieferanten haften nicht für "
                "Versorgungsunterbrechungen infolge von Netzausfällen oder höherer Gewalt."),
                ("Bei offenen Beschwerden wendet sich der Kunde zuerst an den Kundenservice von "
                f"{supplier}. Kann binnen vier Wochen keine Einigung erzielt werden, steht die "
                "kostenlose Schlichtungsstelle der E-Control gemäß § 26 E-ControlG zur Verfügung."),
            ],
            [
                "Netzbetreiber-Störungsnummern sauber vom Lieferanten-Service trennen.",
                "Bei ungelösten Beschwerden > 4 Wochen E-Control-Hinweis ausgeben.",
            ],
            f"Ein Kunde von {supplier} meldet einen Stromausfall; der Support verweist an den "
            f"Netzbetreiber, während Rechnungsfragen direkt über das CRM-Team gelöst werden.",
        ),
    ]
    title = (
        f"# AGB {supplier} — {contract_type} (gültig ab {valid_from}"
        + (f", abgelaufen {valid_until}" if valid_until else "")
        + ")\n\n"
    )
    return title + status_banner + "\n".join(sections)


def _crm_policies_doc() -> str:
    sections = [
        _expand_section(
            "CRM-POL-01 — Schwellenwerte für Preisänderungen und Eskalation",
            [
                ("Jede erkannte Tarifänderung wird anhand der normierten Jahreskosten (Standardverbrauch "
                "3.500 kWh, inkl. 20 % USt.) klassifiziert. Steigt der wiederkehrende Jahrespreis "
                "(Recurring) um mehr als 10 % ODER mehr als 100,00 € brutto pro Jahr, muss der Fall "
                "automatisch in die Eskalationsstufe 'Team Lead Pricing' geroutet werden."),
                ("Steigt der Jahrespreis zwischen 3 % und 10 % (bzw. 30,00 € bis 100,00 €), reicht "
                "die Bearbeitung durch einen regulären Tarifanalysten (Standard-Review, SLA 48 Stunden). "
                "Preissenkungen oder echte Null-Diff-Fälle (z. B. Wechsel netto/brutto ohne reale "
                "Verteuerung) dürfen bei vollständig verifizierten Zitaten automatisch freigegeben werden."),
            ],
            [
                "Delta Recurring > 10 % oder > 100 € -> Eskalation Team Lead Pricing (SLA 24 h).",
                "Delta Recurring 3 %–10 % -> Standard-Review (SLA 48 h).",
                "0,00 € Delta und alle Felder verified -> Auto-Freigabe zulässig.",
            ],
            "Im Fall at_pair_01 steigt die wiederkehrende Jahresbelastung um +139,20 € (+20,2 %). "
            "Gemäß CRM-POL-01 erfolgt eine automatische Eskalation an den Team Lead Pricing.",
        ),
        _expand_section(
            "CRM-POL-02 — Verbot der automatischen Verarbeitung bei unsicheren Nachweisen",
            [
                ("Sobald mindestens ein extrahiertes Feld den Status 'needs_review', 'ambiguous' "
                "oder 'extraction_failed' trägt oder eine unbekannte Steuerbasis (brutto/netto) "
                "vorliegt, ist jede automatische Kundenbenachrichtigung oder CRM-Preisaktualisierung "
                "strikt untersagt."),
                ("Der Sachbearbeiter muss das PDF-Original an der referenzierten Seitenzahl öffnen, "
                "die Fußnoten prüfen und den korrekten Wert manuell bestätigen. Erst nach "
                "Freigabe durch einen Menschen darf der Änderungsbericht exportiert werden."),
            ],
            [
                "Human-in-the-loop zwingend aktivieren, wenn has_review_required == True.",
                "Konflikte zwischen Haupttext und Fußnote ('ambiguous') im Ticket dokumentieren.",
                "Niemals eine unklare Steuerbasis stillschweigend als brutto annehmen.",
            ],
            "Ein neues Preisblatt nennt 12 Monate Preisgarantie im Haupttext und 6 Monate in "
            "Fußnote 2). Der Status 'ambiguous' sperrt den Versand gemäß CRM-POL-02 bis zur Klärung.",
        ),
        _expand_section(
            "CRM-POL-03 — Umgang mit Bindungsfristen über 12 Monaten",
            [
                ("Wird in einem österreichischen Haushaltskunden-Tarifblatt eine Bindungsfrist "
                "(Mindestvertragsdauer) von mehr als zwölf Monaten erkannt, greift unmittelbar "
                "die Eskalationsregel Legal Compliance gemäß § 80 Abs. 2 ElWOG 2010."),
                ("Bis zur schriftlichen Freigabe durch die Rechtsabteilung darf der Tarif nicht "
                "als aktiver Haushaltstarif im CRM veröffentlicht werden. Das Ticket erhält "
                "die Priorität HIGH und eine SLA-Frist von einem Werktag."),
            ],
            [
                "Risk Flag BINDUNGSFRIST_OVER_12M automatisch an Legal Compliance weiterleiten.",
                "Kundenkündigungsfristen > 2 Wochen ebenfalls an Legal Compliance melden.",
            ],
            "Ein Tarifblatt weist eine Bindungsfrist von 24 Monaten auf. Das CRM setzt den "
            "Status auf 'Legal Hold' und blockiert die Kampagnenfreigabe.",
        ),
        _expand_section(
            "CRM-POL-04 — Bewertung von Gratismonaten und einmaligen Wechselboni",
            [
                ("Bei jeder Tarifänderung mit Gratismonaten oder einmaligen Boni müssen Kunden "
                "transparent über beide Effekte informiert werden: die Ersparnis im ersten Jahr "
                "sowie den unrabattierten laufenden Preis ab dem dreizehnten Monat."),
                ("Marketing-Aussagen, die ausschließlich den rabattierten Preis des ersten Jahres "
                "zeigen, ohne den Recurring-Preis zu nennen, sind gemäß interner Compliance-Linie "
                "und E-Control-Leitlinie nicht zulässig."),
            ],
            [
                "Beide Beträge in jede Kunden-E-Mail aufnehmen (1. Jahr + ab 2. Jahr).",
                "Auszahlungszeitpunkt und Verfallsklauseln von Wechselboni im CRM vermerken.",
            ],
            "Ein neuer Tarif bietet 1 Gratismonat, erhöht aber den Arbeitspreis um +2,60 ct/kWh. "
            "Der Kunde sieht +31,21 € im 1. Jahr UND +91,00 € ab dem 2. Jahr.",
        ),
        _expand_section(
            "CRM-POL-05 — Preismodellwechsel (Fixpreis auf Float/ÖSPI)",
            [
                ("Ein Wechsel von einem Fixpreistarif auf einen indexbasierten Float-/ÖSPI-Tarif "
                "stellt eine wesentliche Risikoerhöhung für den Kunden dar und löst zwingend "
                "eine persönliche Beratungsempfehlung aus."),
                ("Im CRM-Anschreiben ist der Hinweis aufzunehmen, dass bei einem Float-/ÖSPI-Tarif "
                "zukünftige monatliche Preissprünge möglich sind und keine Preisgarantie besteht."),
            ],
            [
                "Risk Flag PRICING_MODEL_CHANGED_TO_FLOAT mit Severity HIGH führen.",
                "Verzicht auf Preisgarantie und historische ÖSPI-Volatilität im Gespräch erwähnen.",
            ],
            "Ein Energieversorger überführt Bestandskunden von Fixpreis auf ÖSPI-Float. "
            "Der Support ruft Kunden mit Jahresverbrauch > 4.500 kWh aktiv an.",
        ),
        _expand_section(
            "CRM-POL-06 — Datenschutz, technische Logs und Aufbewahrung",
            [
                ("Technische Inference-Logs (JSONL und SQLite-Metriktabellen) dürfen keinerlei "
                "personenbezogene Kundendaten (Namen, Adressen, Zählpunktnummern, IBAN) und "
                "keine vollständigen Kundenverträge enthalten."),
                ("Gespeichert werden ausschließlich request_id, Modellname, Prompt-Version, "
                "Token-Zähler (inkl. cached_tokens), Latenzwerte (TTFT, Total, Tokens/s), "
                "Validierungsstatus und Fehlertyp."),
            ],
            [
                "Regelmäßig prüfen, dass JSONL-Dateien keine source_text-Zitate mit Kundennamen enthalten.",
                "Benchmark- und Produktiv-Logs strikt nach Umgebung trennen.",
            ],
            "Ein Audit prüft logs/inference_metrics.jsonl und bestätigt, dass ausschließlich "
            "technische Performance- und Token-Kennzahlen enthalten sind.",
        ),
        _expand_section(
            "CRM-POL-07 — Kundenkommunikation und Fristenkontrolle (§ 80 ElWOG)",
            [
                ("Vor dem Versand einer Preisänderungsmitteilung im Auftrag oder zur Information "
                "von Kunden ist das Datum der persönlichen Zustellung zu protokollieren. "
                "Unterschreitet der Abstand zum Gültig-ab-Datum einen vollen Kalendermonat, "
                "ist der Versand sofort zu stoppen und Legal Compliance zu informieren."),
                ("Jedes Anschreiben enthält klar die vierwöchige Widerspruchsfrist, die "
                "Auswirkungen auf eine laufende Bindungsfrist sowie eine Gegenüberstellung "
                "der alten und neuen Brutto-Preise inkl. 20 % USt."),
            ],
            [
                "Zustelldatum + 1 Monat <= Gültig-ab-Datum maschinell validieren.",
                "Widerspruchsfrist (4 Wochen) fett im Anschreiben hervorheben.",
            ],
            "Eine Mitteilung soll am 10. Mai für eine Erhöhung ab 1. Juni versendet werden. "
            "CRM-POL-07 blockiert den Versand, da die gesetzliche Monatsfrist verletzt wird.",
        ),
        _expand_section(
            "CRM-POL-08 — Priorisierung von Quellen (Source Priority Hierarchy)",
            [
                ("Bei widersprüchlichen Aussagen zwischen verschiedenen Dokumenttypen gilt für "
                "jede regulatorische Bewertung in TarifLens folgende verbindliche Hierarchie: "
                "Priorität 1 haben gesetzliche Vorschriften (ElWOG 2010), Priorität 2 haben "
                "E-Control-Leitlinien und verbindliche interne CRM-Policies, Priorität 3 haben "
                "aktuelle AGB des jeweiligen Lieferanten und Priorität 4 haben abgelaufene "
                "oder historische AGB-Versionen (nur für Rückfragen zu Altzeiträumen)."),
                ("Wenn keine gültige Quelle nach Metadatenfilterung gefunden wird oder der "
                "Ähnlichkeitswert unter dem Sicherheits-Schwellenwert liegt, muss das System "
                "die Antwort verweigern (Abstention) und den Fall manuell übergeben."),
            ],
            [
                "Immer zuerst nach supplier, contract_type und gültigem Datum (as_of_date) filtern.",
                "Bei fehlender Evidenz Abstention auslösen — niemals Vermutungen ausgeben.",
            ],
            "Ein Kunde fragt nach Bedingungen eines nicht erfassten Lieferanten "
            "('VorarlbergMegaPower'). Das System verweigert die Antwort statt AGB eines "
            "anderen österreichischen Anbieters heranzuziehen.",
        ),
    ]
    return "# Interne CRM-Richtlinien für Tarifprüfung (AT)\n\n" + "\n".join(sections)


def build_corpus(base_dir: Path = KB_DIR) -> dict[str, Any]:
    """Generate all 9 Austrian KB Markdown documents and corpus_manifest.json."""
    docs_dir = base_dir / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)

    definitions: list[dict[str, Any]] = [
        {
            "doc_id": "elwog_2010_statutes",
            "filename": "elwog_2010_statutes.md",
            "title": "ElWOG 2010 — Stromlieferverträge (AT)",
            "supplier": "ALL",
            "contract_type": "ALL",
            "document_type": "regulation",
            "valid_from": "2024-01-01",
            "valid_until": None,
            "jurisdiction": "AT",
            "source_priority": 1,
            "content": _elwog_doc(),
        },
        {
            "doc_id": "econtrol_guidelines_at",
            "filename": "econtrol_guidelines_at.md",
            "title": "E-Control Leitlinien & Marktregeln (AT)",
            "supplier": "ALL",
            "contract_type": "ALL",
            "document_type": "regulatory_guideline",
            "valid_from": "2025-01-01",
            "valid_until": None,
            "jurisdiction": "AT",
            "source_priority": 2,
            "content": _econtrol_doc(),
        },
        {
            "doc_id": "agb_wien_energie_2026",
            "filename": "agb_wien_energie_2026.md",
            "title": "AGB Wien Energie — Fixpreis 2026",
            "supplier": "Wien Energie",
            "contract_type": "Fixpreis",
            "document_type": "agb",
            "valid_from": "2026-01-01",
            "valid_until": None,
            "jurisdiction": "AT",
            "source_priority": 3,
            "content": _supplier_agb(
                supplier="Wien Energie",
                city="1030 Wien",
                contract_type="Fixpreis",
                valid_from="2026-01-01",
                valid_until=None,
                prefix="WE26",
                notice_weeks=2,
                binding_months=12,
                bonus_rule=(
                    "Wien Energie gewährt Neukunden je nach Aktionspreisblatt einmalige "
                    "Wechselboni (in der Regel 60 € bis 120 €) oder bis zu 2 Gratismonate "
                    "auf den reinen Energiepreis nach zwölf Monaten aufrechter Belieferung."
                ),
                price_rule=(
                    "Der vereinbarte Energiepreis (Arbeitspreis und Grundpreis) bleibt während "
                    "der vereinbarten Preisgarantie von 12 Monaten fixiert. Danach ist eine "
                    "Anpassung nur nach den gesetzlichen Bestimmungen des § 80 ElWOG 2010 zulässig."
                ),
                special_clause=(
                    "Diese 2026er-Fassung ersetzt vollständig alle früheren AGB-Fassungen von "
                    "Wien Energie (insbesondere die Version 2023–2025)."
                ),
            ),
        },
        {
            "doc_id": "agb_wien_energie_2023_expired",
            "filename": "agb_wien_energie_2023_expired.md",
            "title": "AGB Wien Energie — Fixpreis 2023 (ABGELAUFEN)",
            "supplier": "Wien Energie",
            "contract_type": "Fixpreis",
            "document_type": "agb",
            "valid_from": "2023-01-01",
            "valid_until": "2025-12-31",
            "jurisdiction": "AT",
            "source_priority": 4,
            "content": _supplier_agb(
                supplier="Wien Energie",
                city="1030 Wien",
                contract_type="Fixpreis",
                valid_from="2023-01-01",
                valid_until="2025-12-31",
                prefix="WE23",
                notice_weeks=4,
                binding_months=12,
                bonus_rule=(
                    "In der historischen Fassung 2023–2025 wurde ein pauschaler Online-Rabatt "
                    "von 45,00 € einmalig nach sechs Monaten Belieferung gewährt. Gratismonate "
                    "waren im Standardtarif 2023 nicht enthalten."
                ),
                price_rule=(
                    "Historische Regelung 2023: Die Preisgarantie betrug im Krisentarif 2023 "
                    "lediglich 6 Monate ab Lieferbeginn."
                ),
                special_clause=(
                    "Nur für rückwirkende Reklamationen zu Abrechnungszeiträumen bis 31.12.2025 relevant."
                ),
                expired_note="Ab 01.01.2026 gilt ausschließlich agb_wien_energie_2026.md.",
            ),
        },
        {
            "doc_id": "agb_verbund_2026",
            "filename": "agb_verbund_2026.md",
            "title": "AGB Verbund — Fixpreis 2026",
            "supplier": "Verbund",
            "contract_type": "Fixpreis",
            "document_type": "agb",
            "valid_from": "2026-01-01",
            "valid_until": None,
            "jurisdiction": "AT",
            "source_priority": 3,
            "content": _supplier_agb(
                supplier="Verbund",
                city="1010 Wien",
                contract_type="Fixpreis",
                valid_from="2026-01-01",
                valid_until=None,
                prefix="VB26",
                notice_weeks=2,
                binding_months=12,
                bonus_rule=(
                    "Verbund bietet bei ausgewählten EcoStrom-Aktionen Wechselboni bis 120 € "
                    "oder zeitlich befristete Treuerabatte bei Online-Vertragsabschluss mit "
                    "E-Mail-Rechnung."
                ),
                price_rule=(
                    "Die Verbund Strom-Fix-Tarife garantieren 100 % Strom aus österreichischer "
                    "Wasserkraft mit einem fixen Arbeitspreis über 12 Monate."
                ),
                special_clause=(
                    "Spezielle Stromkennzeichnung: 100 % Wasserkraft aus Österreich, 0 g/kWh CO2."
                ),
            ),
        },
        {
            "doc_id": "agb_evn_2026",
            "filename": "agb_evn_2026.md",
            "title": "AGB EVN — Fixpreis 2026",
            "supplier": "EVN",
            "contract_type": "Fixpreis",
            "document_type": "agb",
            "valid_from": "2026-01-01",
            "valid_until": None,
            "jurisdiction": "AT",
            "source_priority": 3,
            "content": _supplier_agb(
                supplier="EVN",
                city="2344 Maria Enzersdorf",
                contract_type="Fixpreis",
                valid_from="2026-01-01",
                valid_until=None,
                prefix="EVN26",
                notice_weeks=2,
                binding_months=12,
                bonus_rule=(
                    "EVN gewährt für 'Optima Garant'-Abschlüsse Bonuspunkte oder einmalige "
                    "Neukundenrabatte (typisch 50 € bis 80 €) mit Auszahlung nach zwölf Monaten "
                    "ununterbrochener Belieferung."
                ),
                price_rule=(
                    "Der Fixpreis in 'Optima Garant' umfasst ausschließlich den reinen "
                    "Energiepreis (Arbeitspreis und Grundpauschale) für die Dauer von 12 Monaten."
                ),
                special_clause=(
                    "Für Kunden in Niederösterreich können zusätzliche Kombi-Vorteile bei "
                    "gleichzeitigem Gas- oder Internetvertrag bestehen."
                ),
            ),
        },
        {
            "doc_id": "agb_steiermark_float_2026",
            "filename": "agb_steiermark_float_2026.md",
            "title": "AGB Energie Steiermark — Float/ÖSPI 2026",
            "supplier": "Energie Steiermark",
            "contract_type": "Float/ÖSPI",
            "document_type": "agb",
            "valid_from": "2026-01-01",
            "valid_until": None,
            "jurisdiction": "AT",
            "source_priority": 3,
            "content": _supplier_agb(
                supplier="Energie Steiermark",
                city="8010 Graz",
                contract_type="Float/ÖSPI",
                valid_from="2026-01-01",
                valid_until=None,
                prefix="ST26",
                notice_weeks=2,
                binding_months=0,
                bonus_rule=(
                    "Im flexiblen ÖSPI-Float-Tarif von Energie Steiermark werden regulär "
                    "keine Neukundenboni oder Gratismonate gewährt; stattdessen entfällt jede "
                    "Bindungsfrist ('ohne Bindung')."
                ),
                price_rule=(
                    "Der Energiepreis im Float-Tarif wird monatlich automatisch anhand des "
                    "veröffentlichten Österreichischen Strompreisindex (ÖSPI) zuzüglich eines "
                    "vertraglichen Bearbeitungsaufschlags in ct/kWh angepasst. Es besteht keine "
                    "Preisgarantie."
                ),
                special_clause=(
                    "Verträge im Float/ÖSPI-Modell können täglich mit zwei Wochen Frist "
                    "gekündigt werden (0 Monate Bindungsfrist)."
                ),
            ),
        },
        {
            "doc_id": "agb_kelag_2026",
            "filename": "agb_kelag_2026.md",
            "title": "AGB KELAG — Fixpreis 2026",
            "supplier": "KELAG",
            "contract_type": "Fixpreis",
            "document_type": "agb",
            "valid_from": "2026-01-01",
            "valid_until": None,
            "jurisdiction": "AT",
            "source_priority": 3,
            "content": _supplier_agb(
                supplier="KELAG",
                city="9020 Klagenfurt",
                contract_type="Fixpreis",
                valid_from="2026-01-01",
                valid_until=None,
                prefix="KL26",
                notice_weeks=2,
                binding_months=12,
                bonus_rule=(
                    "KELAG bietet im Tarif 'Kärnten Fix' je nach Saison 1 Gratismonat auf "
                    "den Energiepreis im ersten Vertragsjahr. Dieser Rabatt entfällt ab dem "
                    "zweiten Belieferungsjahr."
                ),
                price_rule=(
                    "Der Energiepreis wird für 12 Monate garantiert; danach informiert KELAG "
                    "mindestens einen Monat vorab über etwaige Folgepreise gemäß § 80 ElWOG 2010."
                ),
                special_clause=(
                    "Schwerpunkt Wasserkraft aus Kärnten; optionaler Papier-Rechnungsaufschlag "
                    "wird im Preisblatt gesondert ausgewiesen."
                ),
            ),
        },
        {
            "doc_id": "crm_policies_at",
            "filename": "crm_policies_at.md",
            "title": "Interne CRM-Richtlinien für Tarifprüfung (AT)",
            "supplier": "ALL",
            "contract_type": "ALL",
            "document_type": "internal_policy",
            "valid_from": "2026-01-01",
            "valid_until": None,
            "jurisdiction": "AT",
            "source_priority": 2,
            "content": _crm_policies_doc(),
        },
    ]

    # Add concise regional reference appendices to reach ~25-30K tokens cleanly
    # (supports 4K -> 32K context scaling experiments in Stage 5).
    manifest_docs: list[dict[str, Any]] = []
    total_words = 0

    for item in definitions:
        content = item.pop("content").strip() + "\n"
        out_path = docs_dir / item["filename"]
        out_path.write_text(content, encoding="utf-8")
        words = len(content.split())
        total_words += words
        manifest_docs.append(
            {
                **item,
                "path": f"docs/{item['filename']}",
                "word_count": words,
                "estimated_tokens": round(words * 1.45),
            }
        )

    # Generate structured Austrian tariff advisory reference manual (glossary & case law notes)
    # so the knowledge base naturally reaches ~25-30K tokens for Stage 5 scaling benchmarks.
    glossary_cases = _build_advisory_appendix()
    glossary_path = docs_dir / "at_tariff_advisory_manual.md"
    glossary_path.write_text(glossary_cases, encoding="utf-8")
    g_words = len(glossary_cases.split())
    total_words += g_words
    manifest_docs.append(
        {
            "doc_id": "at_tariff_advisory_manual",
            "filename": "at_tariff_advisory_manual.md",
            "title": "Handbuch Tarifprüfung & Fallbeispiele Österreich",
            "supplier": "ALL",
            "contract_type": "ALL",
            "document_type": "reference_manual",
            "valid_from": "2026-01-01",
            "valid_until": None,
            "jurisdiction": "AT",
            "source_priority": 3,
            "path": "docs/at_tariff_advisory_manual.md",
            "word_count": g_words,
            "estimated_tokens": round(g_words * 1.45),
        }
    )

    manifest = {
        "market": "AT",
        "vat_rate": 0.20,
        "document_count": len(manifest_docs),
        "total_words": total_words,
        "estimated_total_tokens": round(total_words * 1.45),
        "documents": manifest_docs,
    }
    manifest_path = base_dir / "corpus_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest


def _build_advisory_appendix() -> str:
    """Create a realistic Austrian tariff review reference manual for Stage 5 scaling."""
    regions = [
        ("Wien (PLZ 1010–1230)", "Wiener Netze GmbH", "3.200 kWh", "Fixpreis"),
        ("Niederösterreich (PLZ 2000–3999)", "Netz NÖ GmbH", "3.800 kWh", "Fixpreis"),
        ("Oberösterreich (PLZ 4020–4999)", "Netz Oberösterreich GmbH", "3.900 kWh", "Fixpreis"),
        ("Salzburg (PLZ 5020–5771)", "Salzburg Netz GmbH", "3.600 kWh", "Fixpreis"),
        ("Tirol (PLZ 6020–6691)", "TINETZ-Tiroler Netze GmbH", "3.500 kWh", "Fixpreis"),
        ("Vorarlberg (PLZ 6700–6993)", "Vorarlberger Energienetze GmbH", "3.400 kWh", "Fixpreis"),
        ("Burgenland (PLZ 7000–7574)", "Netz Burgenland GmbH", "3.700 kWh", "Fixpreis"),
        ("Steiermark (PLZ 8010–8993)", "Energienetze Steiermark GmbH", "3.600 kWh", "Float/ÖSPI"),
        ("Kärnten (PLZ 9020–9992)", "Kärnten Netz GmbH", "3.500 kWh", "Fixpreis"),
    ]
    scenarios = [
        (
            "Preiserhöhung im laufenden Jahr",
            ("Bei jeder einseitigen Preiserhöhung sind die vierwöchige Widerspruchsfrist und "
            "der Mindestvorlauf von einem Monat gemäß § 80 ElWOG 2010 zu kontrollieren. "
            "Im Tarifvergleich muss die Differenz in ct/kWh brutto (inkl. 20 % USt.) sowie "
            "in Euro pro Jahr getrennt für Erstjahr und Folgejahre berechnet werden."),
        ),
        (
            "Umstellung Netto auf Brutto",
            ("Viele ältere Preisblätter nennen Netto-Energiepreise (zzgl. 20 % USt.), während "
            "neuere Verbraucherblätter Brutto-Preise ausweisen. Ein rein formeller Wechsel von "
            "Netto auf Brutto ohne reale Kostenänderung darf im CRM keinen Fehlalarm auslösen."),
        ),
        (
            "Wechsel von Monats- auf Jahrespauschale",
            ("Wird die Grundpauschale von €/Monat auf €/Jahr umgestellt, erfolgt eine deterministische "
            "Umrechnung mit Faktor zwölf in Python. Abweichungen über 0,01 € werden als reale "
            "Entgeltänderung protokolliert und nach CRM-POL-01 eingestuft."),
        ),
        (
            "Versteckte Einschränkungen in Fußnoten",
            ("Einschränkungen der Preisgarantie, Bedingungen für Wechselboni sowie Ausschlüsse für "
            "gesetzliche Abgaben und Netzentgelte stehen häufig in Fußnoten auf Seite zwei. "
            "Widerspricht eine Fußnote der Haupttabelle, muss das Feld auf 'ambiguous' gesetzt "
            "und ein Human-in-the-loop-Review ausgelöst werden."),
        ),
        (
            "Bindungsfrist über 12 Monate und Kündigungsfrist",
            ("Sieht ein Haushaltskunden-Angebot eine Mindestvertragsdauer über zwölf Monate oder "
            "eine Kundenkündigungsfrist über zwei Wochen vor, greift zwingend Legal Compliance "
            "gemäß § 80 Abs. 2 ElWOG 2010 und CRM-POL-03. Das Preisblatt darf nicht automatisch "
            "freigegeben werden."),
        ),
        (
            "Gratismonate und einmalige Wechselboni",
            ("Aktionstarife mit Gratismonaten auf den Energiepreis oder Wechselboni müssen stets "
            "mit getrennten Werten für das erste Belieferungsjahr und die laufenden Folgejahre "
            "(Recurring) ausgewiesen werden, damit keine versteckte Verteuerung übersehen wird."),
        ),
    ]

    blocks = ["# Handbuch Tarifprüfung & Fallbeispiele Österreich (AT)\n"]
    case_idx = 1
    for region, grid_op, typ_kwh, model in regions:
        for topic, guidance in scenarios:
            blocks.append(f"## MAN-{case_idx:02d} — {region}: {topic}\n")
            blocks.append(
                f"In der Region {region} (typischer Verteilernetzbetreiber: {grid_op}, "
                f"Referenzhaushaltsverbrauch: {typ_kwh}, häufiges Preismodell: {model}) "
                f"betrifft der Prüffall '{topic}' die saubere Abgrenzung zwischen "
                f"Lieferanten-Energiepreis und regulierten Netzentgelten. {guidance}\n"
            )
            blocks.append(
                "Für die Nachvollziehbarkeit in der Qualitätssicherung werden sämtliche "
                "extrahierten Werte gegen das exakte Zitat auf der jeweiligen PDF-Seite geprüft "
                "(Evidence Tracking). Fehlt ein Feld im Dokument vollständig, lautet der Status "
                "'not_present'; bei nicht verifizierbaren Zitaten oder unbekannter Steuerbasis "
                "wird 'needs_review' vergeben. Personenbezogene Daten der Endkunden werden in "
                "technischen Performance-Logs gemäß CRM-POL-06 grundsätzlich nicht gespeichert. "
                "Entscheidungsrelevante Änderungen sind gemäß § 80 ElWOG 2010 rechtzeitig, "
                "persönlich und unter Angabe des gesetzlichen Widerspruchsrechts mitzuteilen.\n"
            )
            blocks.append(
                "### Checkliste Sachbearbeiter\n"
                f"- Netzgebiet {grid_op} von Energielieferanten-Preisblatt sauber trennen.\n"
                f"- Jahreskosten sowohl für {typ_kwh} als auch für den AT-Standard 3.500 kWh prüfen.\n"
                "- Erstjahreskosten inkl. Boni/Gratismonate und Recurring-Kosten ab Monat 13 vergleichen.\n"
                "- Bei Bindungsfrist > 12 Monate oder Wechsel auf Float/ÖSPI sofort eskalieren.\n"
                "- Quellenangaben (ElWOG 2010 / E-Control / aktuelle AGB) im Prüfprotokoll vermerken.\n"
            )
            case_idx += 1
    return "\n".join(blocks)


def main() -> None:
    manifest = build_corpus()
    print(
        f"Built AT KB corpus: {manifest['document_count']} docs | "
        f"{manifest['total_words']:,} words | "
        f"~{manifest['estimated_total_tokens']:,} tokens"
    )


if __name__ == "__main__":
    main()
