# ADR-017: CI und lokale Git-Hooks

- Status: vorgeschlagen
- Datum: 2026-12-08

## Kontext

Die Regeln aus `AGENTS.md` (Conventional Commits, keine KI-Attribution, keine
Secrets, generierte Adapter aktuell, gepinnte Versionen) sollen automatisch
geprüft werden: im Template-Repo, in jeder Instanz und schon lokal vor dem
Commit.

## Varianten

### Lokale Prüfung

| Variante | Pro | Contra |
| --- | --- | --- |
| A: Native Git-Hooks unter `.githooks/`, aktiviert per `core.hooksPath` | Keine zusätzliche Abhängigkeit; versioniert; `setup.ps1` aktiviert sie | Aktivierung pro Klon nötig; umgehbar mit `--no-verify` |
| B: pre-commit-Framework | Verbreitet, viele fertige Hooks | Zusätzliches Tool; Hook-Repos von GitHub mit eigenen Pins |
| C: Nur CI | Am einfachsten | Fehler erst nach dem Push |

### CI-Umfang

| Variante | Pro | Contra |
| --- | --- | --- |
| A: Template-Repo voll (Render-Matrix Ubuntu/Windows, Tests, markdownlint, PSScriptAnalyzer, gitleaks, Commit-Check), Instanzen schlank (Sync-Check, Tests, Commit-Check, gitleaks) | Instanzen prüfen ihre eigenen Änderungen; Windows-spezifisches nur einmal zentral | Zwei Workflows pflegen |
| B: Nur Template-Repo | Ein Workflow | Instanzen (inkl. Vault) ohne Secret-Scan und Commit-Check |

### Pinning von Actions

| Variante | Pro | Contra |
| --- | --- | --- |
| A: Commit-SHA mit Versionskommentar | Unveränderlich, Schutz gegen verschobene Tags | Weniger lesbar; Updates manuell |
| B: Exakter Versions-Tag | Lesbar | Tags können verschoben werden |

## Entscheidung (Vorschlag)

Jeweils Variante A (per Auswahl bestätigt).

- Commit-Check als Python-Modul `tools/repocheck`, Befehl `repo-check`:
  - `commit-msg <datei>`: Conventional-Commits-Betreff (max. 100 Zeichen),
    keine KI-Attribution (KI-`Co-authored-by`, „Generated with/by …“,
    Claude-Session-Links, Roboter-Emoji).
  - `commits <range>`: zusätzlich Autor/Committer, die eine KI-Identität
    sind (z. B. `noreply@anthropic.com`).
  - Von Git erzeugte Betreffs (`Merge …`, `Revert "…"`) sind erlaubt.
- Hooks sind `sh`-Skripte (Git für Windows führt Hooks mit `sh` aus) und
  rufen `uv run --frozen` auf:
  - `pre-commit`: `agentic-sync --check`, gitleaks (falls installiert).
  - `commit-msg`: `repo-check commit-msg`.
- Pins: `actions/checkout` v7.0.1, `astral-sh/setup-uv` v10.4.2,
  `DavidAnson/markdownlint-cli2-action` v25.1.0 (markdownlint-cli2 0.24.2),
  gitleaks 8.30.1 (Binary mit SHA-256), PSScriptAnalyzer 1.25.0, uv 0.13.13,
  Copier 9.19.1.
- markdownlint: Standardregeln, Zeilenlänge 80 außer Tabellen und
  Codeblöcken (`.markdownlint-cli2.jsonc`).
- PSScriptAnalyzer: alle Standardregeln, Warnungen und Fehler brechen CI
  (`PSScriptAnalyzerSettings.psd1`).
- Workflows laufen mit `permissions: contents: read` und
  `persist-credentials: false`; Werte aus dem Event-Kontext gelangen nur über
  Umgebungsvariablen in Skripte.

## Konsequenzen

- `pre-commit` vergleicht den Arbeitsbaum, nicht nur den Index; ungestagte
  Änderungen an Quellen können den Hook auslösen.
- Instanz-CI scannt auch den Vault (`knowledge/`) auf Secrets.
- gitleaks ist im Bootstrap optional (`Gitleaks.Gitleaks` 8.30.1).
- Updates von Actions und Tools erfolgen bewusst per neuem Pin.
