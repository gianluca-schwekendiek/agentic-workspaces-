# Pack computer-use

Windows-Desktop beobachten und mit Rückfrage pro Eingabe bedienen.

## MCP-Server

| Server | Paket / URL | max. Datenklasse | Variablen |
| --- | --- | --- | --- |
| `win-observe` | `windows-mcp==0.9.1` | personal | `ANONYMIZED_TELEMETRY` (opt.) |
| `win-act` | `windows-mcp==0.9.1` | personal | `ANONYMIZED_TELEMETRY` (opt.) |

Tool-Stufen (T0 bis T3), Zielargumente und Argumentregeln stehen in
`mcp/servers.yaml`; nicht gelistete Tools gelten als T2 (Rückfrage).

## Einrichtung

1. Nur Windows 10/11. `uvx` lädt Python 3.14 bei Bedarf selbst.
1. Der erste Start lädt Abhängigkeiten und kann in ein Timeout laufen: erneut
   versuchen oder `MCP_TIMEOUT` erhöhen.

Danach `./scripts/doctor.ps1`: fehlende Variablen erscheinen als Warnung.

## Skills

| Skill | Zweck |
| --- | --- |
| `desktop-app-smoke-test` | Smoke-Test einer lokal gebauten Windows-Desktop-App: starten, Hauptfenster und Bedienelemente prüfen, ungefährliche Interaktionen, Fehler mit Screenshots belegen. |
| `desktop-guided-task` | Bedient eine lokale Windows-Anwendung Schritt für Schritt nach Plan und mit Rückfrage pro Eingabe (Einstellung ändern, Datei exportieren, lokales Formular). |
| `desktop-observe-report` | Beschreibt oder dokumentiert, was auf dem Windows-Bildschirm zu sehen ist, ohne etwas zu verändern (Screenshot, UI-Baum). |

## Risiken und Grenzen

- Bildschirminhalte können alles enthalten: sensible Fenster vorher schließen.
- Der Zustimmungsdialog des Servers gilt nach Ablauf des Countdowns als erteilt;
  die eigentliche Freigabe ist die T2-Rückfrage der Policy.
- PowerShell, Registry, FileSystem, Scrape, Process und Notification sind
  ausgeschaltet und zusätzlich T3.

Auswahl, Versionen und offene Punkte: `docs/adr/ADR-018-packs-mcp-auswahl.md` im
Template-Repo.
