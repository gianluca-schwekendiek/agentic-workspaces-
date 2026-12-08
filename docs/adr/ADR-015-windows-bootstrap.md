# ADR-015: Windows-Bootstrap (`setup.ps1`, `doctor.ps1`)

- Status: vorgeschlagen
- Datum: 2026-12-08

## Kontext

Eine Instanz braucht unter Windows 11 Git, uv, PowerShell 7, je nach
Antworten Claude Code und Ollama sowie optional Node.js (MCP-Server per
`npx`) und Obsidian. Versionen müssen gepinnt sein (ADR-005); Änderungen am
System sollen nachvollziehbar und bestätigt sein.

## Varianten

| Variante | Pro | Contra |
| --- | --- | --- |
| A: `setup.ps1` installiert per winget mit exakter Version, jede Systemänderung mit Rückfrage (`ShouldProcess`, `-Yes`, `-WhatIf`); `doctor.ps1` prüft nur | Ein Befehl für neue Rechner; Pins zentral in `scripts/bootstrap.psd1`; Trockenlauf möglich | winget-Pins brechen, wenn alte Manifeste aus winget-pkgs entfernt werden; Node.js LTS nur maschinenweit (UAC) |
| B: Nur prüfen und Installationsbefehle ausgeben | Keine Systemänderung durch Skripte | Manuelle Schritte auf jedem Rechner; Fehlerquelle bei Versionen |
| C: Scoop oder Chocolatey statt winget | Teilweise einfachere Versionierung (Scoop-Buckets) | Zusätzlicher Paketmanager; winget ist in Windows 11 enthalten |

## Entscheidung (Vorschlag)

Variante A.

- `scripts/bootstrap.psd1` wird von Copier aus den Antworten gerendert: Claude
  Code nur mit `adapter_claude_code`, Ollama nur mit `local_runtime: ollama`.
- Pflicht (fehlt → Fehler): PowerShell 7, Git, uv, ggf. Claude Code und
  Ollama. Optional (fehlt → Warnung): Node.js LTS, Obsidian.
- Pins (winget-pkgs, Stand 2026-12-08): `Microsoft.PowerShell` 7.6.10.0
  (LTS; 7.7 nur als MSIX), `Git.Git` 2.56.1.2, `astral-sh.uv` 0.13.13,
  `Anthropic.ClaudeCode` 2.1.334, `Ollama.Ollama` 0.40.21,
  `OpenJS.NodeJS.LTS` 26.14.0, `Obsidian.Obsidian` 1.15.1; Copier 9.19.1 als
  uv-Tool.
- Mindestversionen: PowerShell 7.6.0, Claude Code 2.1.295 (`onFailure`,
  ADR-014), Ollama 0.14.0 (Anthropic-API, ADR-007).
- Vorhandene Werkzeuge ab Mindestversion bleiben unangetastet, auch wenn sie
  vom Pin abweichen; `doctor.ps1` meldet die Abweichung als Warnung.
- Kein `--scope` an winget: Ollama bietet nur User-, Node.js LTS nur
  Maschinen-Installer.
- `setup.ps1 -PullModels` lädt die Modelle lokaler Ollama-Profile; ohne
  Schalter keine Downloads.
- Skripte sind ASCII-only, Ausgaben englisch, PSScriptAnalyzer-sauber.

## Konsequenzen

- `setup.ps1` setzt PowerShell 7 voraus (`#Requires -Version 7.4`); die
  README nennt den einmaligen Erstbefehl für PowerShell 7.
- Claude Code per winget aktualisiert sich nicht automatisch (laut
  Claude-Code-Doku); Updates über einen neuen Pin.
- `doctor.ps1` misst die Dauer eines Policy-Aufrufs (Hook-Latenz, ADR-012);
  Warnschwelle 2 s (Annahme).
- P4: PSScriptAnalyzer und Render-Tests laufen in CI auf `windows-latest`.
