# agentic-workspaces-

Modellneutrales [Copier](https://copier.readthedocs.io/)-Template für Agentic
Workspaces unter Windows 11. Aus diesem öffentlichen Template werden
spezialisierte (in der Regel private) Workspace-Repos erzeugt und per
`copier update` aktuell gehalten.

> **Status:** Phase P6 – neutraler Kern, Tooling (`tools/policy`,
> `tools/sync`), Windows-Bootstrap (`scripts/`), CI, acht Packs mit
> MCP-Servern und Skills (`template/packs/`, ADR-018) und Eval-Runner für
> Skills (`agentic-evals`, ADR-020). Erzeugen und Aktualisieren einer
> privaten Instanz: [`docs/instanz.md`](docs/instanz.md).

## Grundprinzipien

- **Modellneutral:** nutzbar mit Claude Code, eigenem Harness sowie lokalen
  (Standard: Ollama) und Cloud-Modellen.
- **Neutrale Quelle → generierte Adapter:** `AGENTS.md`, `skills/`, `agents/`,
  `mcp/servers.yaml`, `policies/`, `models.yaml` werden von Hand gepflegt;
  Adapter wie `CLAUDE.md` oder `.claude/` erzeugt `tools/sync`.
- **Governance:** harness-unabhängige Policy-Engine mit Aktionsstufen T0–T3 und
  Audit-Log.
- **Keine personenbezogenen Daten im Template.** Persönliche Daten gehören
  ausschließlich in den Vault der privaten Instanz.

Begründungen: [`docs/adr/`](docs/adr/README.md).

## Voraussetzungen

- [uv](https://docs.astral.sh/uv/)
- Copier ≥ 9.19.0 (getestet: 9.19.1), versionsgepinnt installiert:

```bash
uv tool install copier==9.19.1
```

- Git

## Neuen Workspace erzeugen

```bash
copier copy --trust gh:gianluca-schwekendiek/agentic-workspaces- <ziel>
```

`--trust` ist nötig, weil das Template nach dem Rendern
`uv run --frozen agentic-sync` ausführt (erzeugt die Adapter, ADR-013).
Copier verwendet standardmäßig das neueste Git-Tag des Templates; eine
bestimmte Version wählt `--vcs-ref <tag>`.

Nicht-interaktiv (z. B. für Tests):

```bash
copier copy --trust --defaults \
  --data workspace_name=demo \
  --data "workspace_purpose=Demo-Workspace" \
  gh:gianluca-schwekendiek/agentic-workspaces- <ziel>
```

## Workspace aktualisieren

Im erzeugten Workspace (sauberer Git-Stand vorausgesetzt):

```bash
copier update --trust
```

Private Instanz anlegen, CI und Updates: [`docs/instanz.md`](docs/instanz.md).

## Fragen beim Erzeugen

| Frage | Default | Bedeutung |
| --- | --- | --- |
| `workspace_name` | – | Repo-/Workspace-Name (`a-z`, `0-9`, `-`) |
| `workspace_purpose` | – | Spezialisierung in einem Satz |
| `github_owner` | `gianluca-schwekendiek` | GitHub-Owner der Instanz |
| `language` | `de` | Sprache der Instanz-Doku |
| `adapter_claude_code` | `true` | Claude-Code-Adapter erzeugen |
| `adapter_native` | `true` | Neutrale Konfiguration für eigenen Harness |
| `local_runtime` | `ollama` | Lokale Runtime (nur mit `adapter_native`) |
| `knowledge_location` | `in_repo` | Vault im Repo oder unter externem Pfad |
| `knowledge_path` | `D:/Vaults/<name>` | Nur bei `external` |
| `pack_*` | nur `research` aktiv | Optionale Packs (siehe unten) |
| `ms_account_type` | `personal` | Nur mit `pack_m365` |

## Packs

Jedes Pack bringt MCP-Server (gepinnt, mit Aktionsstufen je Tool), Skills und
Eval-Fälle mit; Details im `README.md` des Packs unter `template/packs/`.

| Pack | Inhalt |
| --- | --- |
| `research` | Websuche (Brave), Abruf, OpenAlex, arXiv, Wikipedia, Crossref |
| `jobs` | BA-Jobsuche, Entgeltatlas, JobSpy; Bewerbungsvorbereitung |
| `qa-frontend` | Playwright, Chrome DevTools, axe |
| `computer-use` | Windows-Desktop beobachten und bedienen (windows-mcp) |
| `power-automate` | FlowAgent, Dataverse, Power Platform CLI, Microsoft Learn |
| `marketing` | GA4, Search Console, Mailchimp, DataForSEO, Postiz |
| `m365` | Microsoft Graph privat und/oder Entra, optional Work IQ |
| `google-workspace` | Gmail, Kalender, Drive, Docs, Sheets, Kontakte, Aufgaben |

## Repo-Struktur

| Pfad | Inhalt |
| --- | --- |
| `copier.yml` | Fragen, Ausschlüsse, Tasks |
| `template/` | Template-Inhalt (`_subdirectory`) |
| `docs/adr/` | Architekturentscheidungen des Templates |
| `docs/instanz.md` | Anleitung: private Instanz erzeugen und aktualisieren |
| `.claude/` | Claude-Code-Einstellungen für die Arbeit an diesem Repo |
| `.github/workflows/` | CI: Render-Matrix, `copier update`-Test, Tests, Lint, Secret- und Commit-Check |
| `.githooks/` | Lokale Hooks (Commit-Message-Check, gitleaks) |

Hooks einmalig pro Klon aktivieren:

```bash
git config core.hooksPath .githooks
```

## Lizenz

[Apache-2.0](LICENSE)
