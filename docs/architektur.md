# Architektur

```
Browser ── Caddy (HTTPS, Sicherheits-Header)
            ├── /api/*  → api     (FastAPI, uvicorn)
            └── /*      → web     (Next.js standalone)
                          worker  (vpctl worker: Extraktion, Fristen, Demo-Reset)
            PostgreSQL 16 + pgvector (geteilter Dienst, eigene Rolle und Datenbank)
```

## Backend (`api/`)

- `app/core`: Konfiguration (fail fast), Datenbank, Authentifizierung (argon2, JWT im HttpOnly-Cookie, rotierender Refresh-Token mit Erkennung von Wiederverwendung), Fehler im Format RFC 9457 mit `code`, Audit-Protokoll, Rate-Limits, Dateiablage unter zufälligen Schlüsseln, PDF-Erzeugung.
- `app/domain`: reine Fachlogik ohne Datenbank, gut testbar.
  - `deadlines.py`: Kündigungstermin rückwärts nach § 188 BGB, Monatsende bleibt Monatsende; § 193 BGB verlängert Kündigungsfristen nicht, daher wird „Absenden bis“ auf den vorherigen Werktag gelegt.
  - `holidays.py`: gesetzliche Feiertage je Bundesland (Osterformel).
  - `permissions.py`: Rollen und Rechte.
  - `risk.py`: Risikoregeln (Muster, Schwellwerte, fremdes Recht, fehlender AV-Vertrag).
- `app/modules/*`: je Fachbereich ein Router mit Schemas und Service. Rechte werden im Backend geprüft, nie nur in der Oberfläche.
- Sichtbarkeit: `visible_filter()` wird in SQL angewendet (Mandant, Abteilung, vertraulich, Freigaberolle). Fremde Abteilung: 403, fremder Mandant: 404, damit Mandanten nicht erraten werden können.
- `app/ai`: Anbieter hinter einer Schnittstelle (`StubProvider` regelbasiert, `OpenAIProvider` optional). Tages- und Monatsbudget, jeder Aufruf wird mit Kosten protokolliert. Dokumenttext wird als Daten übergeben und nie als Anweisung ausgeführt (siehe Evaluationsset mit eingeschleusten Anweisungen).
- Suche: Text wird in Abschnitte zerlegt; deutsche Volltextsuche (`to_tsvector('german')`) und Vektorsuche (pgvector) werden mit Reciprocal Rank Fusion zusammengeführt. Antworten nennen immer ihre Belegstellen; ohne Beleg keine Antwort.
- Jobs: Tabelle `extraction_jobs`, abgeholt mit `FOR UPDATE SKIP LOCKED`. Tägliche Jobs (Fristen 06:30, Demo-Reset 05:10, Europe/Berlin) laufen genau einmal pro Tag über `job_runs` mit `INSERT … ON CONFLICT DO NOTHING`.

## Frontend (`frontend/`)

- Next.js App Router, alle Seiten als Client-Komponenten mit TanStack Query; `/api` wird per Rewrite an die API weitergeleitet (in Produktion übernimmt Caddy).
- Deutsch zuerst, Englisch umschaltbar (next-intl); Datums-, Zahlen- und Währungsformate de-DE.
- Typen werden aus dem OpenAPI-Schema der API erzeugt (`npm run types:api`).
- Barrierefreiheit: Skip-Link, sichtbarer Fokus, Beschriftungen für alle Felder, Farbe nie als einziges Merkmal; geprüft mit axe in Playwright.

## Tests

- `api/tests`: Fristenberechnung, Risikoregeln, API-Abläufe gegen eine echte PostgreSQL-Datenbank (Hauptablauf, Abteilungs- und Mandantentrennung, Demo nur lesen, CSRF, Refresh-Rotation).
- `vpctl eval`: Evaluationsset mit 40 synthetischen Verträgen, Genauigkeit je Feld und Prüfung auf eingeschleuste Anweisungen. Hinweis: Das Set stammt aus demselben Generator wie die Demo-Daten; die Zahl misst Regressionen, nicht die Qualität bei echten Verträgen.
- `frontend/e2e`: Hauptablauf (Upload, Prüfung mit Korrektur, Risiko, zweistufige Freigabe, Frist im Kalender), Zugriffsschutz, axe.
