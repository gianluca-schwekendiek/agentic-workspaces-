# ADR-012: Packaging und Aufruf des Toolings (`tools/policy`, `tools/sync`)

- Status: vorgeschlagen
- Datum: 2026-12-08

## Kontext

`tools/policy` (Engine, CLI, Hook) und `tools/sync` (Adapter-Generator)
laufen in jeder Instanz: interaktiv, als Copier-Task, als Claude-Code-Hook
und in CI. Abhängigkeiten müssen exakt gepinnt sein (ADR-005), die
Ausführung unter Windows 11 mit `uv` funktionieren.

## Varianten

| Variante | Pro | Contra |
| --- | --- | --- |
| A: uv-Projekt im Workspace-Root (`pyproject.toml` + `uv.lock`), Pakete `policy` und `sync` unter `tools/`, Entry Points `policy` und `agentic-sync`, Aufruf `uv run --frozen …` | Ein Lockfile für alles; Imports zwischen den Paketen; pytest ohne Pfad-Tricks; `--frozen` verhindert stille Lock-Änderungen | `.venv` pro Instanz; erster Aufruf baut die Umgebung (Latenz beim ersten Hook) |
| B: Einzelskripte mit PEP-723-Inline-Metadaten (`uv run tools/sync.py`) | Kein `pyproject.toml` im Workspace | Je Skript eigene Abhängigkeiten/Locks; gemeinsamer Code (Config-Loader) nur über Pfad-Manipulation; Tests umständlich |
| C: Separates Python-Paket, installiert per `uv tool install` | Versioniert, Workspace bleibt schlank | Paket muss veröffentlicht und gepflegt werden; Version koppelt sich vom Template-Stand ab; Hook hängt an global installiertem Tool |

## Entscheidung (Vorschlag)

Variante A.

- `pyproject.toml`: Build-Backend `uv_build` (gepinnt), `module-root = "tools"`,
  Module `policy` und `sync`; Laufzeit-Abhängigkeiten `pyyaml`, `jsonschema`,
  Dev-Gruppe `pytest` – alle exakt gepinnt.
- `uv.lock` wird mit dem Template ausgeliefert und versioniert.
- Aufrufe (der Hook ergänzt `--project <root>`, `--quiet` und
  `--root <root>`):

  ```bash
  uv run --frozen agentic-sync [--check]
  uv run --frozen policy check --server X --tool Y --args '<json>'
  uv run --frozen policy hook --harness claude-code
  ```

- `requires-python = ">=3.12"`, `.python-version` = `3.13`.

## Konsequenzen

- Exit-Codes `agentic-sync`: `0` aktuell/geschrieben, `1` Drift (`--check`),
  `2` Konfigurationsfehler.
- `policy check` gibt JSON aus (`decision`, `reason`, `tier`, `rule`) und
  schreibt einen Audit-Eintrag (abschaltbar mit `--no-audit`).
- Annahme (ungeprüft unter Windows): Hook-Latenz von `uv run --frozen` bei
  vorhandener `.venv` ist für jeden Tool-Aufruf akzeptabel; Messung in P3
  (`doctor.ps1`).
- Pins werden in P4 per CI (Lock aktuell, `uv lock --check`) abgesichert.
