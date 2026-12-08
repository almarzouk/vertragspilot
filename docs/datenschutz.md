# Datenschutz (DSGVO)

- **Nur synthetische Daten** in Demo und Tests. Personen, Firmen und Verträge sind erfunden (`.example`-Domains).
- **Datensparsamkeit:** gespeichert werden Name, E-Mail, Rolle und Abteilung der Nutzer. IP-Adressen im Audit-Protokoll werden gekürzt (IPv4 /24, IPv6 /48).
- **Auskunft (Art. 15):** Admins exportieren alle Daten einer Person als JSON (Navigation → Datenschutz).
- **Löschung (Art. 17):** Konten werden anonymisiert, damit Freigabe- und Audit-Nachweise erhalten bleiben (berechtigtes Interesse, Nachweispflichten).
- **Aufbewahrung:** je Vertragsart eine Aufbewahrungsfrist (Standard 6 bzw. 10 Jahre nach § 257 HGB, § 147 AO). Der Bericht „Aufbewahrung“ schlägt beendete Verträge zur Löschung vor; gelöscht wird erst nach Bestätigung.
- **KI:** Standard ist der regelbasierte Anbieter auf dem eigenen Server, es verlassen keine Daten das System. Wird ein externer Anbieter aktiviert, ist ein AV-Vertrag nötig; Kosten sind gedeckelt und jeder Aufruf wird protokolliert.
- **Freigabelinks:** zufälliges Token, nur als Hash gespeichert, mit Ablaufdatum, jederzeit widerrufbar; abgelaufene Links antworten mit 404.
- **Cookies:** nur technisch notwendige Sitzungscookies (HttpOnly, Secure, SameSite=Lax), kein Tracking, keine externen Schriften oder Skripte.
- **Rechtstexte:** Impressum, Datenschutzerklärung und Erklärung zur Barrierefreiheit sind in der Anwendung verlinkt.
