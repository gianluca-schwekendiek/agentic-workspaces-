# ADR-016: Aktivierung von Modellprofilen für Claude Code

- Status: vorgeschlagen
- Datum: 2026-12-08

## Kontext

`tools/sync` erzeugt `.claude/profiles/<name>.json` aus `models.yaml`
(ADR-014). Ein Profil muss pro Sitzung aktivierbar sein, Secrets dürfen nicht
in Dateien landen, und `models.local.yaml` (z. B. anderes lokales Modell)
muss wirken.

Laut Claude-Code-Doku: `--settings <datei>` lädt eine zusätzliche
Settings-Ebene über User- und Projekt-Settings; `env` in einer
Settings-Datei überschreibt die Shell-Umgebung.

## Varianten

| Variante | Pro | Contra |
| --- | --- | --- |
| A: Skript `scripts/start-claude.ps1` setzt die Variablen nur für den Claude-Prozess und stellt sie danach wieder her; Secrets aus Prozessumgebung oder `.env` | Keine Dateien mit Secrets; `models.local.yaml` wirkt; Profilwechsel ohne Rückstände | `env` in `~/.claude/settings.json` überschreibt die Werte → `doctor.ps1` warnt bei Überschneidungen |
| B: `claude --settings .claude/profiles/<name>.json` | Dokumentierter Mechanismus, höhere Priorität als User-Settings | Profil-Dateien müssten Secrets enthalten oder ergänzt werden; generierte Dateien ohne `models.local.yaml` |
| C: Profil in `.claude/settings.local.json` schreiben | Wirkt auch ohne Skript | Dauerhafte Datei mit Secrets auf der Platte; Wechsel ändert Dateien |

## Entscheidung (Vorschlag)

Variante A.

- Neuer Befehl `agentic-models` (`tools/sync/models.py`) gibt die
  zusammengeführten Profile (inkl. `models.local.yaml`) als JSON aus, samt
  Claude-Code-`env` und `secret_env`. Die Ableitung steckt in
  `profile_env()` und wird auch für die generierten Profil-Dateien genutzt.
- `start-claude.ps1 [-ModelProfile <name>] [-List] [-- <claude-Argumente>]`:
  - Standard ist `active_profile`.
  - Variablen, die irgendein Profil setzt, werden für dieses Profil
    gesetzt oder entfernt (kein Durchsickern, z. B. `ANTHROPIC_BASE_URL`).
  - Fehlendes Secret → Warnung; Claude Code kann dann die eigene Anmeldung
    nutzen.
- Die generierten `.claude/profiles/*.json` bleiben als versionierte,
  maschinenunabhängige Referenz (ADR-013).

## Konsequenzen

- Profile wirken nur, wenn Claude Code über `start-claude.ps1` gestartet wird.
- `doctor.ps1` prüft Secrets der Profile und Überschneidungen mit `env` in den
  Claude-Code-User-Settings.
