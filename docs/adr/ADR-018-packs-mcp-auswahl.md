# ADR-018: Packs – Format und Auswahl der MCP-Server

- Status: vorgeschlagen
- Datum: 2026-12-08

## Kontext

P5 liefert acht optionale Packs (`research`, `jobs`, `qa-frontend`,
`computer-use`, `power-automate`, `marketing`, `m365`, `google-workspace`).
Jedes Pack bringt MCP-Server und Skills mit. Vorgaben: „bestes Feature-Set“
(Community-Server erlaubt), alles exakt gepinnt, keine Secrets im Repo,
Windows 11 als Zielplattform, Policy-Stufen je Tool (ADR-003, ADR-009).

Offene Punkte vor P5:

- `npx` ist unter Windows ein `.cmd`-Shim. Claude Code startet stdio-Server
  ohne Shell; ob `npx` dann startet, ist offiziell nicht dokumentiert
  (Community-Berichte: nein, Abhilfe `cmd /c`).
- Microsofts offizieller Power-Automate-Server (FlowAgent) liegt auf keiner
  Registry, nur als Bundle in einem Git-Repo.
- Manche Server brauchen nicht geheime Einstellungen (Tenant, Zeitzone,
  Telemetrie-Opt-out); das Schema erlaubte nur `${VAR}`.
- Remote-Dienste (Work IQ, Microsoft Learn, Postiz) haben keine pinnbare
  Version.

## Varianten

### `npx` unter Windows

| Variante | Pro | Contra |
| --- | --- | --- |
| A: `agentic-sync` wrappt `npx`/`dnx` immer in `cmd /c` | Registry bleibt neutral; Windows-Instanzen laufen ohne Nacharbeit | Generierte `.mcp.json` ist Windows-only (npx-Server starten unter Linux/WSL nicht) |
| B: Copier-Frage `target_os` steuert den Wrapper | Plattform wählbar | Weitere Antwort, doppelte Testmatrix |
| C: kein Wrapper | Plattformneutral | Server starten unter nativem Windows evtl. nicht |

### FlowAgent-Bundle

| Variante | Pro | Contra |
| --- | --- | --- |
| A: `setup.ps1` lädt die Datei am gepinnten Commit, prüft SHA-256, Ablage in `.agentic/vendor/` (gitignored) | Kein Fremdcode im Repo; Pin über Commit und Hash | Netz beim Setup nötig |
| B: Bundle (2,9 MB, minifiziert) ins Template committen | Offline nutzbar | Fremdcode im öffentlichen Repo, große Diffs |
| C: weglassen, nur Claude-Code-Plugin | Kein Aufwand | Plugin aktualisiert sich selbst, nicht gepinnt |

### Aktivierung

| Variante | Pro | Contra |
| --- | --- | --- |
| A: alle Pack-Server aktiv | Volles Feature-Set sofort | Server ohne Secrets oder Lizenz starten mit Warnung bzw. scheitern |
| B: Server mit Kosten oder Admin-Pflicht aus | Weniger Fehlermeldungen | Manuelles Einschalten |
| C: nur Server ohne Secrets aktiv | Sofort lauffähig | Großteil der Packs aus |

## Entscheidung

Jeweils Variante A (vom Nutzer gewählt).

- **Pack-Format:** `packs/<pack>/README.md`,
  `packs/<pack>/mcp/servers.yaml` (Feld `pack`),
  `packs/<pack>/skills/<skill>/SKILL.md` (agentskills.io; `metadata.pack`).
  Copier schließt nicht gewählte Packs aus (`_exclude`). Das Pack `m365`
  rendert seine Registry per Jinja nach `ms_account_type`.
- **Policy-Standard je Server:** `default_tier: T2`; alle bekannten Tools
  stehen einzeln in `tool_tiers`. Neue oder umbenannte Tools fragen also nach,
  statt still erlaubt zu sein.
- **Datenklassen:** „vertraulich“ aus der Recherche wird auf `personal`
  abgebildet (höchste Klasse); Server, die nur Suchanfragen erhalten, auf
  `internal`.
- **Schema-Erweiterungen** (`mcp/servers.schema.json`):
  - `env`: `${VAR}` oder `${VAR:-default}` mit nicht geheimem Standardwert
    (laut Claude-Code-Doku in `command`, `args`, `env`, `url`, `headers`
    unterstützt; leerer Standard `${VAR:-}` ist nicht ausdrücklich
    dokumentiert, nur aus der Semantik abgeleitet).
  - `version` ist nur für `stdio` Pflicht; `http`-Dienste ohne pinnbare
    Version lassen es weg und stehen auf `default_tier: T2`.
  - `oauth` (`client_id`, `callback_port`) für vorregistrierte öffentliche
    OAuth-Clients; erzeugt `oauth.clientId`/`callbackPort` in `.mcp.json`.
  - `arg_tiers` und verschachtelte `tool_targets` (ADR-019).
- **Leere Variablen:** `${VAR:-}` nur, wo der Server einen leeren Wert als
  „nicht gesetzt“ behandelt (im Paketcode geprüft, z. B. `||`-Fallback);
  sonst wird die Variable weggelassen.
- **Laufzeit:** `start-claude.ps1` reicht Werte aus `.env` für in
  `.mcp.json` referenzierte Variablen an Claude Code weiter und startet es im
  Workspace-Root (relative Pfade in `.mcp.json`). `doctor.ps1` meldet fehlende
  Pflicht-Variablen und prüft gepinnte Downloads.
- **Node.js** ist Pflicht, sobald ein Pack mit `npx`-Servern aktiv ist;
  Mindestversion 24 (OpenAlex, Mailchimp).

### Auswahl (geprüft am 2026-12-08 gegen npm, PyPI bzw. Herstellerdoku)

| Pack | Server | Paket@Version / Quelle |
| --- | --- | --- |
| research | `web-fetch` | `mcp-server-fetch==2026.12.5` (MCP-Referenz) |
| research | `brave-search` | `@brave/brave-search-mcp-server@2.2.0` (Hersteller) |
| research | `openalex`, `wikipedia`, `crossref` | `@cyanheads/*` 0.11.3 / 0.5.0 / 0.6.0 |
| research | `arxiv` | `arxiv-mcp-server==0.8.2` (ohne `[pdf]`, AGPL) |
| jobs | `ba-jobsuche`, `ba-entgeltatlas` | `@maschinenlesbar.org/*-mcp@0.10.0` (AGPL) |
| jobs | `jobspy` | `mcp-jobspy==1.5.0` |
| qa-frontend | `qa-playwright` | `@playwright/mcp@0.0.86` |
| qa-frontend | `qa-devtools` | `chrome-devtools-mcp@1.15.0` |
| qa-frontend | `qa-axe` | `a11y-mcp@1.1.1` (Community) |
| computer-use | `win-observe`, `win-act` | `windows-mcp==0.9.1` (zwei Instanzen) |
| power-automate | `pa-flowagent` | FlowAgent 3.2.15, `microsoft/power-platform-skills@b5438416`, SHA-256 `1567eef1…3985` |
| power-automate | `dataverse` | `@microsoft/dataverse@1.0.100` |
| power-automate | `pac-cli` | `Microsoft.PowerApps.CLI.Tool@2.16.1` (dnx, .NET 10) |
| power-automate | `mslearn` | `https://learn.microsoft.com/api/mcp` (remote) |
| marketing | `ga4` | `analytics-mcp==1.1.1` (Google) |
| marketing | `gsc` | `mcp-search-console==0.4.2` (Community) |
| marketing | `mailchimp` | `@cyanheads/mailchimp-mcp-server@0.7.0` |
| marketing | `dataforseo` | `dataforseo-mcp-server@3.1.4` (Hersteller) |
| marketing | `postiz` | `https://mcp.postiz.com/mcp` (remote) |
| m365 | `m365-personal`, `m365-work` | `@softeria/ms-365-mcp-server@0.201.0` |
| m365 | `workiq` | `https://workiq.svc.cloud.microsoft/mcp` (remote, OAuth) |
| google-workspace | `gws` | `workspace-mcp==2.9.0` |

Verworfen: Tavily (weniger aktiv), `@cyanheads/arxiv-mcp-server` (native
SQLite-Abhängigkeit), ältere Power-Automate-Community-Server (veraltet, nicht
quelloffen oder nicht abstufbar), Microsoft-Admin-MCP (nur Tenant-Admin),
Googles offizielle Remote-Server (je Produkt eine URL, keine Version, Kontakte
nur lesend; als Alternative im Pack-README genannt), Canva/Figma (Toollisten
nicht prüfbar).

## Konsequenzen

- Pack-Server sind ab dem Rendern aktiv; fehlende Variablen erzeugen in
  Claude Code eine Warnung pro Server und in `doctor.ps1` eine Warnung.
- `.mcp.json` ist Windows-first. Unter Linux/WSL müssen npx-Server von Hand
  angepasst werden (oder Variante B später nachrüsten).
- `.env.example` wird zu `.env.example.jinja` mit Abschnitten je Pack.
- Updates eines Servers: Version, Toolliste und Stufen gemeinsam prüfen;
  `@softeria/ms-365-mcp-server` erscheint fast täglich.
- UNVERIFIED und beim ersten Lauf auf Windows zu prüfen: `cmd /c` weiterhin
  nötig; `${VAR:-}` in Claude Code; Namen der optionalen Playwright-Cap-Tools;
  Pin-Syntax `Paket@Version` für `dnx`; Arbeitsverzeichnis von stdio-Servern
  (relative Pfade); Work-IQ-Lizenzmodell.
