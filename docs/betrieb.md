# Betrieb

Der Stack läuft mit Docker Compose neben einem geteilten Caddy und einem geteilten PostgreSQL 16 mit pgvector im externen Netzwerk `edge`.

## Einmalig

1. Rolle und Datenbank anlegen (als Superuser), die Erweiterung `vector` in der neuen Datenbank erstellen:
   ```sql
   CREATE ROLE vertragspilot LOGIN PASSWORD '…';
   CREATE DATABASE vertragspilot OWNER vertragspilot;
   \c vertragspilot
   CREATE EXTENSION IF NOT EXISTS vector;
   ```
2. `deploy/.env.example` nach `deploy/.env` kopieren und ausfüllen (`JWT_SECRET` mit `openssl rand -hex 32`).
3. Migrieren und Demo-Daten laden:
   ```bash
   docker compose -f deploy/compose.yml build
   docker compose -f deploy/compose.yml run --rm api vpctl migrate
   docker compose -f deploy/compose.yml run --rm api vpctl seed
   docker compose -f deploy/compose.yml up -d
   ```
4. `deploy/vertragspilot.caddy` mit dem echten Hostnamen in die Caddy-Sites legen und Caddy neu laden.

## Laufend

- **Update:** `git pull`, dann `docker compose -f deploy/compose.yml up -d --build` und `… run --rm api vpctl migrate`.
- **Demo-Reset:** der Worker setzt bei `DEMO_MODE=true` täglich um 05:10 Uhr (Europe/Berlin) alle Daten zurück. Manuell: `… run --rm api vpctl reset`.
- **Fristenlauf:** täglich 06:30 Uhr (Erinnerungen, Eskalationen, verpasste Fristen, Folgefristen). Manuell: `vpctl run-daily`.
- **Gesundheit:** `GET /api/health` prüft die Datenbank.
- **Logs:** JSON-Zeilen mit Request-ID: `docker logs vertragspilot-api`.
- **Speicher:** API 512 MB, Worker 384 MB, Web 320 MB (Grenzen in `compose.yml`).
