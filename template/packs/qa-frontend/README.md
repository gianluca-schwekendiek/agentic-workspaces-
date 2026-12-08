# Pack qa-frontend

Exploratives E2E-Testen, Barrierefreiheit und Performance von Webapps auf
localhost oder Staging in isolierten Browsern.

## MCP-Server

| Server | Paket / URL | max. Datenklasse | Variablen |
| --- | --- | --- | --- |
| `qa-playwright` | `@playwright/mcp@0.0.86` | internal | `QA_ALLOWED_ORIGINS` (opt.) |
| `qa-devtools` | `chrome-devtools-mcp@1.15.0` | internal | `CHROME_DEVTOOLS_MCP_NO_USAGE_STATISTICS` (opt.), `CHROME_DEVTOOLS_MCP_NO_UPDATE_CHECKS` (opt.) |
| `qa-axe` | `a11y-mcp@1.1.1` | internal | – |

Tool-Stufen (T0 bis T3), Zielargumente und Argumentregeln stehen in
`mcp/servers.yaml`; nicht gelistete Tools gelten als T2 (Rückfrage).

## Einrichtung

1. Microsoft Edge (Windows 11) für qa-playwright, Google Chrome für qa-devtools.
1. `QA_ALLOWED_ORIGINS` in `.env` auf die eigenen Origins setzen
   (Semikolon-getrennt).
1. Für Staging-Hosts die `--allowedUrlPattern`-Argumente von qa-devtools in
   `mcp/servers.yaml` des Packs ergänzen und `agentic-sync` ausführen.

Danach `./scripts/doctor.ps1`: fehlende Variablen erscheinen als Warnung.

## Skills

| Skill | Zweck |
| --- | --- |
| `qa-a11y-audit` | Prüft eine Seite oder einen Ablauf gegen WCAG 2.x AA: Lighthouse und axe, Accessibility-Baum, Tastaturbedienung, Kontraste und Darstellungsmodi. |
| `qa-explore-webapp` | Exploratives E2E-Testen einer Webapp auf localhost oder Staging im isolierten Browser: Abläufe bedienen, Konsole und Netzwerk prüfen, Fehler reproduzierbar dokumentieren. |
| `qa-perf-console-network` | Analysiert Performance, Konsolenfehler und Netzwerkprobleme einer Seite mit Chrome DevTools (Trace, Insights, Requests, optional Heap). |

## Risiken und Grenzen

- `--allowed-origins` ist laut Playwright keine Sicherheitsgrenze; Navigation,
  Klicks und Eingaben sind deshalb T2 (Rückfrage).
- `browser_run_code_unsafe` ist T3 (verboten).
- Heap-Snapshots und Netzwerk-Bodies können Tokens enthalten: in `runs/`
  belassen.

Auswahl, Versionen und offene Punkte: `docs/adr/ADR-018-packs-mcp-auswahl.md` im
Template-Repo.
