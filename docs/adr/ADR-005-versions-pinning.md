# ADR-005: Versions-Pinning

- Status: vorgeschlagen
- Datum: 2026-12-07

## Kontext

Agentic Tooling (MCP-Server, CLIs, Modelle) ändert sich schnell. Ungepinnte
Abhängigkeiten (`@latest`) machen Builds nicht reproduzierbar und öffnen
Supply-Chain-Risiken – besonders bei MCP-Servern, die Tools mit Wirkung nach
außen bereitstellen.

## Varianten

| Variante | Pro | Contra |
| --- | --- | --- |
| A: Exakte Pins überall + Lockfiles + automatisierte Update-PRs (Dependabot) | Reproduzierbar; Updates sichtbar und reviewbar | Regelmäßiger Review-Aufwand |
| B: Exakte Pins ohne Automatisierung | Keine Bot-PRs | Versionen veralten unbemerkt, Sicherheitsfixes fehlen |
| C: Versionsbereiche (`^`, `~=`) + Lockfile | Weniger Pflege | Lockfile ist nicht überall möglich (z. B. `npx`-gestartete MCP-Server); Drift zwischen Rechnern |

## Entscheidung (Vorschlag)

Variante A:

| Bereich | Regel |
| --- | --- |
| Python | `uv` mit exakten Versionen und `uv.lock` |
| CLIs via uv | `uv tool install <pkg>==<version>` (z. B. `copier==9.19.1`) |
| MCP-Server | exakte Version im Startbefehl (`<pkg>@<x.y.z>`), nie `@latest` |
| GitHub Actions | auf Commit-SHA gepinnt, Version als Kommentar |
| winget | `--version` wo verfügbar; sonst Mindestversion in `doctor.ps1` prüfen |
| Copier | `_min_copier_version: "9.19.0"` (Security-Fixes 9.18.x/9.19.0); getestet mit 9.19.1 |
| Modelle | Tags explizit (`<modell>:<tag>`), nie implizit `latest` |

## Konsequenzen

- CI (P4) prüft auf `@latest` und ungepinnte Actions.
- Dependabot-Konfiguration folgt in P4 (Annahme: Dependabot genügt; Renovate
  als Alternative, falls MCP-Pins in YAML nicht erkannt werden).
- Versionsangaben werden bei Einführung gegen offizielle Quellen geprüft.
