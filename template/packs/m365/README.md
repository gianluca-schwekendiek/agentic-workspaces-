# Pack m365

Outlook-Mail, Kalender, OneDrive, To Do und OneNote (privat), dazu Teams und
SharePoint (Arbeitskonto) über Microsoft Graph; optional Work IQ.

Welche Server aktiv sind, hängt von der Copier-Antwort `ms_account_type` ab
(privat: m365-personal; Entra: m365-work und workiq; beides: alle drei).

## MCP-Server

| Server | Paket / URL | max. Datenklasse | Variablen |
| --- | --- | --- | --- |
| `m365-personal` | `@softeria/ms-365-mcp-server@0.201.0` | personal | `M365_PERSONAL_TENANT_ID` (opt.), `M365_PERSONAL_CLIENT_ID` (opt.), `M365_PERSONAL_TOKEN_CACHE_PATH` (opt.), `M365_PERSONAL_SELECTED_ACCOUNT_PATH` (opt.), `M365_TIMEZONE` (opt.), `MS365_MCP_STRICT_PARAMS` (opt.) |
| `m365-work` | `@softeria/ms-365-mcp-server@0.201.0` | personal | `M365_WORK_TENANT_ID` (opt.), `M365_WORK_CLIENT_ID` (opt.), `M365_WORK_TOKEN_CACHE_PATH` (opt.), `M365_WORK_SELECTED_ACCOUNT_PATH` (opt.), `M365_TIMEZONE` (opt.), `MS365_MCP_STRICT_PARAMS` (opt.) |
| `workiq` | `https://workiq.svc.cloud.microsoft/mcp` | personal | – |

Tool-Stufen (T0 bis T3), Zielargumente und Argumentregeln stehen in
`mcp/servers.yaml`; nicht gelistete Tools gelten als T2 (Rückfrage).

## Einrichtung

1. Kein Secret nötig: Anmeldung per Device-Code über das Tool `login` beim
   ersten Aufruf.
1. Empfohlen: eigene Entra-App-Registrierung (öffentlicher Client) und deren ID
   in `M365_PERSONAL_CLIENT_ID` bzw. `M365_WORK_CLIENT_ID`; sonst die eingebaute
   App des Servers.
1. Bei beiden Konten getrennte Token-Caches setzen (`M365_*_TOKEN_CACHE_PATH`).
1. Work IQ: Admin-Consent und Lizenz nötig; Anmeldung über `/mcp` in Claude
   Code.

Danach `./scripts/doctor.ps1`: fehlende Variablen erscheinen als Warnung.

## Skills

| Skill | Zweck |
| --- | --- |
| `m365-draft-reply` | Entwirft Antworten oder neue Outlook-Mails als Entwurf, zeigt Empfänger und Inhalt und sendet erst nach ausdrücklichem Senden-Befehl. |
| `m365-inbox-triage` | Verschafft einen priorisierten Überblick über neue Outlook-Mails (privat oder Arbeit) und bietet nur private Folgeaktionen an (markieren, kategorisieren, verschieben). |
| `m365-schedule-meeting` | Findet Termine, legt Outlook-Kalendereinträge an, verschiebt sie oder beantwortet Einladungen, jeweils mit vollständiger Teilnehmerliste und Bestätigung. |

## Risiken und Grenzen

- Der Server erscheint fast täglich neu: Updates mit Toolliste prüfen (neue
  Tools fallen auf T2).
- Mailregeln, Webhooks, Kalenderfreigaben und Gruppenverwaltung sind
  ausgeblendet (`mcp/m365-tools.txt`) und T3.
- Der private Tenant muss `consumers` sein; `common` beendet Sitzungen nach etwa
  einer Stunde.

Auswahl, Versionen und offene Punkte: `docs/adr/ADR-018-packs-mcp-auswahl.md` im
Template-Repo.
