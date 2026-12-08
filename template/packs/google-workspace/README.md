# Pack google-workspace

Gmail, Google Kalender, Drive, Docs, Sheets, Kontakte und Aufgaben.

## MCP-Server

| Server | Paket / URL | max. Datenklasse | Variablen |
| --- | --- | --- | --- |
| `gws` | `workspace-mcp==2.9.0` | personal | `GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_CLIENT_SECRET`, `USER_GOOGLE_EMAIL` (opt.), `WORKSPACE_MCP_DISABLE_LOCAL_FILES` (opt.) |

Tool-Stufen (T0 bis T3), Zielargumente und Argumentregeln stehen in
`mcp/servers.yaml`; nicht gelistete Tools gelten als T2 (Rückfrage).

## Einrichtung

1. Google-Cloud-Projekt mit den nötigen APIs und einem OAuth-Client vom Typ
   Desktop-App.
1. `GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_CLIENT_SECRET` und
   `USER_GOOGLE_EMAIL` in `.env`.
1. Consent-Screen auf „In production“ stellen, sonst laufen Refresh-Tokens nach
   7 Tagen ab.

Danach `./scripts/doctor.ps1`: fehlende Variablen erscheinen als Warnung.

## Skills

| Skill | Zweck |
| --- | --- |
| `gws-inbox-triage` | Fasst ungelesene Gmail-Nachrichten priorisiert zusammen, markiert Phishing-Muster und bietet Labels, Archivieren oder Antwortentwürfe an. |
| `gws-schedule-event` | Legt Google-Kalender-Termine an, verschiebt sie oder beantwortet Einladungen, mit Teilnehmerliste und Benachrichtigungsmodus in der Rückfrage. |
| `gws-share-file` | Prüft und ändert die Freigaben einer Google-Drive-, Docs- oder Sheets-Datei mit genauer Vorschau (wer, welche Rolle, Benachrichtigung). |

## Risiken und Grenzen

- Tokens liegen im Klartext unter `%USERPROFILE%\.google_workspace_mcp`.
- Filter (Weiterleitung) und Apps Script sind T3 und nicht geladen.
- Alternative: Googles offizielle Remote-Server (eine URL je Produkt, ohne
  Versionspin); siehe ADR-018.

Auswahl, Versionen und offene Punkte: `docs/adr/ADR-018-packs-mcp-auswahl.md` im
Template-Repo.
