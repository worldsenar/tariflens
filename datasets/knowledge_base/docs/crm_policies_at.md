# Interne CRM-Richtlinien für Tarifprüfung (AT)

## CRM-POL-01 — Schwellenwerte für Preisänderungen und Eskalation

Jede erkannte Tarifänderung wird anhand der normierten Jahreskosten (Standardverbrauch 3.500 kWh, inkl. 20 % USt.) klassifiziert. Steigt der wiederkehrende Jahrespreis (Recurring) um mehr als 10 % ODER mehr als 100,00 € brutto pro Jahr, muss der Fall automatisch in die Eskalationsstufe 'Team Lead Pricing' geroutet werden.

Steigt der Jahrespreis zwischen 3 % und 10 % (bzw. 30,00 € bis 100,00 €), reicht die Bearbeitung durch einen regulären Tarifanalysten (Standard-Review, SLA 48 Stunden). Preissenkungen oder echte Null-Diff-Fälle (z. B. Wechsel netto/brutto ohne reale Verteuerung) dürfen bei vollständig verifizierten Zitaten automatisch freigegeben werden.

### Prüf- und Dokumentationspflichten
- Delta Recurring > 10 % oder > 100 € -> Eskalation Team Lead Pricing (SLA 24 h).
- Delta Recurring 3 %–10 % -> Standard-Review (SLA 48 h).
- 0,00 € Delta und alle Felder verified -> Auto-Freigabe zulässig.

### Praxisbeispiel für die Tarifprüfung (AT)
Im Fall at_pair_01 steigt die wiederkehrende Jahresbelastung um +139,20 € (+20,2 %). Gemäß CRM-POL-01 erfolgt eine automatische Eskalation an den Team Lead Pricing.

## CRM-POL-02 — Verbot der automatischen Verarbeitung bei unsicheren Nachweisen

Sobald mindestens ein extrahiertes Feld den Status 'needs_review', 'ambiguous' oder 'extraction_failed' trägt oder eine unbekannte Steuerbasis (brutto/netto) vorliegt, ist jede automatische Kundenbenachrichtigung oder CRM-Preisaktualisierung strikt untersagt.

Der Sachbearbeiter muss das PDF-Original an der referenzierten Seitenzahl öffnen, die Fußnoten prüfen und den korrekten Wert manuell bestätigen. Erst nach Freigabe durch einen Menschen darf der Änderungsbericht exportiert werden.

### Prüf- und Dokumentationspflichten
- Human-in-the-loop zwingend aktivieren, wenn has_review_required == True.
- Konflikte zwischen Haupttext und Fußnote ('ambiguous') im Ticket dokumentieren.
- Niemals eine unklare Steuerbasis stillschweigend als brutto annehmen.

### Praxisbeispiel für die Tarifprüfung (AT)
Ein neues Preisblatt nennt 12 Monate Preisgarantie im Haupttext und 6 Monate in Fußnote 2). Der Status 'ambiguous' sperrt den Versand gemäß CRM-POL-02 bis zur Klärung.

## CRM-POL-03 — Umgang mit Bindungsfristen über 12 Monaten

Wird in einem österreichischen Haushaltskunden-Tarifblatt eine Bindungsfrist (Mindestvertragsdauer) von mehr als zwölf Monaten erkannt, greift unmittelbar die Eskalationsregel Legal Compliance gemäß § 80 Abs. 2 ElWOG 2010.

Bis zur schriftlichen Freigabe durch die Rechtsabteilung darf der Tarif nicht als aktiver Haushaltstarif im CRM veröffentlicht werden. Das Ticket erhält die Priorität HIGH und eine SLA-Frist von einem Werktag.

### Prüf- und Dokumentationspflichten
- Risk Flag BINDUNGSFRIST_OVER_12M automatisch an Legal Compliance weiterleiten.
- Kundenkündigungsfristen > 2 Wochen ebenfalls an Legal Compliance melden.

### Praxisbeispiel für die Tarifprüfung (AT)
Ein Tarifblatt weist eine Bindungsfrist von 24 Monaten auf. Das CRM setzt den Status auf 'Legal Hold' und blockiert die Kampagnenfreigabe.

## CRM-POL-04 — Bewertung von Gratismonaten und einmaligen Wechselboni

Bei jeder Tarifänderung mit Gratismonaten oder einmaligen Boni müssen Kunden transparent über beide Effekte informiert werden: die Ersparnis im ersten Jahr sowie den unrabattierten laufenden Preis ab dem dreizehnten Monat.

Marketing-Aussagen, die ausschließlich den rabattierten Preis des ersten Jahres zeigen, ohne den Recurring-Preis zu nennen, sind gemäß interner Compliance-Linie und E-Control-Leitlinie nicht zulässig.

### Prüf- und Dokumentationspflichten
- Beide Beträge in jede Kunden-E-Mail aufnehmen (1. Jahr + ab 2. Jahr).
- Auszahlungszeitpunkt und Verfallsklauseln von Wechselboni im CRM vermerken.

### Praxisbeispiel für die Tarifprüfung (AT)
Ein neuer Tarif bietet 1 Gratismonat, erhöht aber den Arbeitspreis um +2,60 ct/kWh. Der Kunde sieht +31,21 € im 1. Jahr UND +91,00 € ab dem 2. Jahr.

## CRM-POL-05 — Preismodellwechsel (Fixpreis auf Float/ÖSPI)

Ein Wechsel von einem Fixpreistarif auf einen indexbasierten Float-/ÖSPI-Tarif stellt eine wesentliche Risikoerhöhung für den Kunden dar und löst zwingend eine persönliche Beratungsempfehlung aus.

Im CRM-Anschreiben ist der Hinweis aufzunehmen, dass bei einem Float-/ÖSPI-Tarif zukünftige monatliche Preissprünge möglich sind und keine Preisgarantie besteht.

### Prüf- und Dokumentationspflichten
- Risk Flag PRICING_MODEL_CHANGED_TO_FLOAT mit Severity HIGH führen.
- Verzicht auf Preisgarantie und historische ÖSPI-Volatilität im Gespräch erwähnen.

### Praxisbeispiel für die Tarifprüfung (AT)
Ein Energieversorger überführt Bestandskunden von Fixpreis auf ÖSPI-Float. Der Support ruft Kunden mit Jahresverbrauch > 4.500 kWh aktiv an.

## CRM-POL-06 — Datenschutz, technische Logs und Aufbewahrung

Technische Inference-Logs (JSONL und SQLite-Metriktabellen) dürfen keinerlei personenbezogene Kundendaten (Namen, Adressen, Zählpunktnummern, IBAN) und keine vollständigen Kundenverträge enthalten.

Gespeichert werden ausschließlich request_id, Modellname, Prompt-Version, Token-Zähler (inkl. cached_tokens), Latenzwerte (TTFT, Total, Tokens/s), Validierungsstatus und Fehlertyp.

### Prüf- und Dokumentationspflichten
- Regelmäßig prüfen, dass JSONL-Dateien keine source_text-Zitate mit Kundennamen enthalten.
- Benchmark- und Produktiv-Logs strikt nach Umgebung trennen.

### Praxisbeispiel für die Tarifprüfung (AT)
Ein Audit prüft logs/inference_metrics.jsonl und bestätigt, dass ausschließlich technische Performance- und Token-Kennzahlen enthalten sind.

## CRM-POL-07 — Kundenkommunikation und Fristenkontrolle (§ 80 ElWOG)

Vor dem Versand einer Preisänderungsmitteilung im Auftrag oder zur Information von Kunden ist das Datum der persönlichen Zustellung zu protokollieren. Unterschreitet der Abstand zum Gültig-ab-Datum einen vollen Kalendermonat, ist der Versand sofort zu stoppen und Legal Compliance zu informieren.

Jedes Anschreiben enthält klar die vierwöchige Widerspruchsfrist, die Auswirkungen auf eine laufende Bindungsfrist sowie eine Gegenüberstellung der alten und neuen Brutto-Preise inkl. 20 % USt.

### Prüf- und Dokumentationspflichten
- Zustelldatum + 1 Monat <= Gültig-ab-Datum maschinell validieren.
- Widerspruchsfrist (4 Wochen) fett im Anschreiben hervorheben.

### Praxisbeispiel für die Tarifprüfung (AT)
Eine Mitteilung soll am 10. Mai für eine Erhöhung ab 1. Juni versendet werden. CRM-POL-07 blockiert den Versand, da die gesetzliche Monatsfrist verletzt wird.

## CRM-POL-08 — Priorisierung von Quellen (Source Priority Hierarchy)

Bei widersprüchlichen Aussagen zwischen verschiedenen Dokumenttypen gilt für jede regulatorische Bewertung in TarifLens folgende verbindliche Hierarchie: Priorität 1 haben gesetzliche Vorschriften (ElWOG 2010), Priorität 2 haben E-Control-Leitlinien und verbindliche interne CRM-Policies, Priorität 3 haben aktuelle AGB des jeweiligen Lieferanten und Priorität 4 haben abgelaufene oder historische AGB-Versionen (nur für Rückfragen zu Altzeiträumen).

Wenn keine gültige Quelle nach Metadatenfilterung gefunden wird oder der Ähnlichkeitswert unter dem Sicherheits-Schwellenwert liegt, muss das System die Antwort verweigern (Abstention) und den Fall manuell übergeben.

### Prüf- und Dokumentationspflichten
- Immer zuerst nach supplier, contract_type und gültigem Datum (as_of_date) filtern.
- Bei fehlender Evidenz Abstention auslösen — niemals Vermutungen ausgeben.

### Praxisbeispiel für die Tarifprüfung (AT)
Ein Kunde fragt nach Bedingungen eines nicht erfassten Lieferanten ('VorarlbergMegaPower'). Das System verweigert die Antwort statt AGB eines anderen österreichischen Anbieters heranzuziehen.
