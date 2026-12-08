# Pack jobs

Stellensuche in Deutschland, Arbeitgeberbeobachtung und Bewerbungsvorbereitung.
Bewirbt sich nie selbst.

## MCP-Server

| Server | Paket / URL | max. Datenklasse | Variablen |
| --- | --- | --- | --- |
| `ba-jobsuche` | `@maschinenlesbar.org/jobsuche-mcp@0.10.0` | internal | `JOBSUCHE_API_KEY` (opt.) |
| `ba-entgeltatlas` | `@maschinenlesbar.org/entgeltatlas-mcp@0.10.0` | internal | `ENTGELTATLAS_API_KEY` (opt.) |
| `jobspy` | `mcp-jobspy==1.5.0` | internal | – |

Tool-Stufen (T0 bis T3), Zielargumente und Argumentregeln stehen in
`mcp/servers.yaml`; nicht gelistete Tools gelten als T2 (Rückfrage).

## Einrichtung

1. Keine Pflicht-Secrets: die öffentlichen BA-Keys lädt der Server selbst
   (GitHub muss erreichbar sein).
1. Profil und Suchkriterien im privaten Vault unter `10-projects/jobsuche/`
   pflegen.
1. Für Firmenrecherche zusätzlich das Pack research aktivieren.

Danach `./scripts/doctor.ps1`: fehlende Variablen erscheinen als Warnung.

## Skills

| Skill | Zweck |
| --- | --- |
| `application-prep` | Bereitet eine Bewerbung auf eine ausgewählte Stelle vor: Anzeige sichern, Firma recherchieren, Gehaltsbenchmark, Passung, Entwürfe für Anschreiben und Lebenslauf, Checkliste. |
| `employer-watch` | Beobachtet ausgewählte Arbeitgeber: vergleicht ihre aktuellen BA-Stellen mit dem letzten Stand und meldet neue und entfallene Anzeigen. |
| `job-search-de` | Sucht aktuelle Stellen in Deutschland passend zum Profil (BA-Jobsuche, optional JobSpy), bewertet sie und schreibt eine Shortlist in den privaten Vault. |

## Risiken und Grenzen

- BA-Daten sind keine offenen Daten: nur zur eigenen Stellensuche, nicht
  weitergeben.
- JobSpy scrapt LinkedIn, Indeed und Glassdoor entgegen deren AGB: nur
  persönliche Nutzung; LinkedIn blockiert ohne Proxy häufig.
- Ergebnisse können Recruiter-Kontaktdaten enthalten: nur im privaten Vault
  ablegen.
- Die BA-Server sind jung (ein Maintainer, AGPL-3.0).

Auswahl, Versionen und offene Punkte: `docs/adr/ADR-018-packs-mcp-auswahl.md` im
Template-Repo.
