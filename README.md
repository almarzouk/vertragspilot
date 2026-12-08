# VertragsPilot

Vertragsmanagement für den Mittelstand: Verträge hochladen, Klauseln, Fristen und Risiken mit Belegstelle vorschlagen lassen, prüfen und bestätigen, über einen Freigabe-Workflow abschließen und Kündigungsfristen nie wieder verpassen.

**Live-Demo:** https://vertragspilot.152-239-127-121.sslip.io (Demo-Umgebung, nur synthetische Daten, nächtlicher Reset um 05:10 Uhr)

| Rolle | E-Mail | Passwort |
| --- | --- | --- |
| Vertragsverantwortliche:r (Einkauf) | `demo-verantwortlich@albrecht.example` | `Demo-VertragsPilot-2026` |
| Rechtsabteilung | `demo-recht@albrecht.example` | `Demo-VertragsPilot-2026` |
| Freigabe (Finanzen) | `demo-freigabe@albrecht.example` | `Demo-VertragsPilot-2026` |
| Geschäftsführung | `demo-gf@albrecht.example` | `Demo-VertragsPilot-2026` |
| Admin | `demo-admin@albrecht.example` | `Demo-VertragsPilot-2026` |
| Admin zweites Unternehmen | `demo-admin@kessler.example` | `Demo-VertragsPilot-2026` |

Demo-Zugänge können alles ansehen und Fragen an die Verträge stellen, aber nichts ändern; das erzwingt die API.

## Funktionen

- **Upload und Vorschläge mit Beleg:** PDF oder DOCX hochladen. Vertragspartner, Laufzeit, Kündigungsfrist, automatische Verlängerung, Wert, Gerichtsstand, Haftung und weitere Felder werden vorgeschlagen, jeweils mit markierter Textstelle. Nichts wird übernommen, bevor ein Mensch bestätigt oder korrigiert.
- **Fristen nach BGB:** Kündigungstermin rückwärts nach § 188 BGB (Monatsende bleibt Monatsende), „Absenden bis“ auf den vorherigen Werktag mit Feiertagen je Bundesland. Erinnerungen 90/30/14/7 Tage vorher (je Unternehmen anpassbar), Eskalation an die Vertretung, Kalenderansicht und iCal-Export, Entscheidung „kündigen“ oder „verlängern“ mit Kündigungsschreiben als PDF.
- **Risiken:** konfigurierbare Regeln (z. B. Verlängerung über 12 Monate, unbegrenzte Haftung, Gerichtsstand außerhalb Deutschlands, fehlender AV-Vertrag) mit Schweregrad, Beleg und Bearbeitungsstatus.
- **Freigaben:** Workflows nach Vertragsart und Wert (z. B. Software ab 25.000 € mit Rechtsabteilung, ab 100.000 € zusätzlich Geschäftsführung), Vertretungsregeln, Ablehnung nur mit Begründung.
- **Pflichten:** wiederkehrende Pflichten aus dem Vertrag (Berichte, Audits, Preisanpassungen) als Aufgaben.
- **Fragen an die Verträge:** hybride Suche (deutsche Volltextsuche + pgvector) und Antworten nur mit Belegstellen. Ohne Beleg gibt es keine Antwort.
- **Wissen:** Klauselbibliothek, Vorlagen mit Platzhaltern, Vertragspartner mit allen Verträgen, Versionen jedes Vertrags.
- **Berichte:** Wert nach Abteilung und Partner, Verlängerungen, Trefferquote der Vorschläge (gemessen an Bestätigungen), KI-Kosten mit Tages- und Monatsbudget, Aufbewahrungsfristen (§ 257 HGB, § 147 AO).
- **Zugriff:** Rollen (Admin, Recht, Verantwortliche, Freigabe, Geschäftsführung, Lesen), Sichtbarkeit nach Abteilung und vertraulichen Verträgen, mandantenfähig, Audit-Protokoll.
- **Datenschutz:** Auskunft (Art. 15) als JSON, Löschung (Art. 17) durch Anonymisierung, Aufbewahrungsvorschläge, Freigabelinks mit Ablauf.

## Technik

| Bereich | Stack |
| --- | --- |
| API | FastAPI (Python 3.12), SQLAlchemy 2, Alembic, PostgreSQL 16 mit pgvector, argon2, JWT in HttpOnly-Cookies |
| KI | Anbieter hinter einer Schnittstelle: regelbasierter Extraktor (Standard, ohne Schlüssel) oder OpenAI mit festem Budget; Dokumenttext wird immer als Daten behandelt, nie als Anweisung |
| Jobs | Warteschlange in PostgreSQL (`SKIP LOCKED`), eigener Worker für Extraktion, tägliche Fristen und den Demo-Reset |
| Frontend | Next.js (App Router), TypeScript, Tailwind CSS, TanStack Query, next-intl (Deutsch und Englisch), Typen aus dem OpenAPI-Schema |
| Tests | pytest gegen echte Datenbank, Evaluationsset für die Extraktion, Playwright (Hauptablauf, Zugriffsschutz) mit axe (WCAG 2.1 AA) |
| Betrieb | Docker Compose hinter Caddy (HTTPS), GitHub Actions |

Mehr dazu: [Architektur](docs/architektur.md), [Datenschutz](docs/datenschutz.md), [Betrieb](docs/betrieb.md).

## Lokal starten

Voraussetzungen: Python 3.12 mit [uv](https://docs.astral.sh/uv/), Node.js 24, PostgreSQL 16 mit der Erweiterung `vector`.

```bash
cd api
cp .env.example .env        # Werte eintragen
uv sync
uv run vpctl migrate
uv run vpctl seed           # synthetische Daten: 2 Unternehmen, über 100 Personen, 130 Verträge
uv run uvicorn app.main:app --port 8870
uv run vpctl worker         # zweites Terminal: Extraktion, Fristen, Demo-Reset
```

```bash
cd frontend
npm ci
npm run dev                 # http://localhost:3870
```

Tests:

```bash
cd api && uv run pytest
cd frontend && npm run build && E2E_PRIVATE_PASSWORD=… npm run test:e2e
```

## Hinweis

Alle Daten sind erfunden. VertragsPilot gibt keine Rechtsberatung (RDG); Vorschläge und Risiken sind Hinweise, die eine fachkundige Person prüft.

## Lizenz

MIT
