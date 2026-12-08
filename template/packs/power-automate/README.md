# Pack power-automate

Power-Automate-Flows bauen und debuggen, Dataverse abfragen, Power-Platform-ALM.

## MCP-Server

| Server | Paket / URL | max. Datenklasse | Variablen |
| --- | --- | --- | --- |
| `pa-flowagent` | `node .agentic/vendor/power-automate/mcp.mjs` | personal | `FLOWAGENT_TELEMETRY` (opt.), `POWER_PLATFORM_SKILLS_TELEMETRY` (opt.) |
| `dataverse` | `@microsoft/dataverse@1.0.100` | personal | `DATAVERSE_URL` |
| `pac-cli` | `Microsoft.PowerApps.CLI.Tool@2.16.1` | personal | `PAC_CLI_TELEMETRY_OPTOUT` (opt.) |
| `mslearn` | `https://learn.microsoft.com/api/mcp` | public | – |

Tool-Stufen (T0 bis T3), Zielargumente und Argumentregeln stehen in
`mcp/servers.yaml`; nicht gelistete Tools gelten als T2 (Rückfrage).

## Einrichtung

1. `./scripts/setup.ps1` lädt den FlowAgent-Server gepinnt (Commit, SHA256) nach
   `.agentic/vendor/power-automate/`.
1. Azure CLI installieren und `az login --allow-no-subscriptions` mit dem
   Entra-Konto.
1. Dataverse: `DATAVERSE_URL` setzen; Admin-Consent, Dataverse-MCP im Power
   Platform Admin Center und Client „Dataverse CLI“ freigeben.
1. pac-cli: .NET 10 SDK installieren (nicht Teil von setup.ps1).

Danach `./scripts/doctor.ps1`: fehlende Variablen erscheinen als Warnung.

## Skills

| Skill | Zweck |
| --- | --- |
| `dataverse-query` | Beantwortet Fragen aus Dataverse-Tabellen und ändert Datensätze nur nach Bestätigung mit Feld-Diff. |
| `pa-flow-build` | Baut einen neuen Power-Automate-Cloud-Flow aus einer Beschreibung oder Vorlage, validiert ihn und legt ihn gestoppt an. |
| `pa-flow-debug` | Findet die Ursache eines fehlgeschlagenen oder falsch laufenden Power-Automate-Cloud-Flows anhand der Ausführungshistorie und schlägt eine Korrektur mit Vorschau vor. |

## Risiken und Grenzen

- Dataverse-Aufrufe verbrauchen Copilot Credits.
- Laufdaten enthalten oft personenbezogene Daten anderer Konnektoren.
- pac-cli-Tools sind dynamisch und ungeprüft: jeder Aufruf fragt nach (T2).
- `forceManaged` ist T3.

Auswahl, Versionen und offene Punkte: `docs/adr/ADR-018-packs-mcp-auswahl.md` im
Template-Repo.
