# ADR-009: Schema der MCP-Registry (`mcp/servers.yaml`)

- Status: vorgeschlagen
- Datum: 2026-12-08

## Kontext

MCP-Server werden für Claude Code (`.mcp.json`) und den eigenen Harness
konfiguriert. Die Policy-Engine braucht pro Server und Tool eine
Aktionsstufe; Packs bringen eigene Server mit.

## Varianten

| Variante | Pro | Contra |
| --- | --- | --- |
| A: Eine YAML-Registry je Ebene (Kern: `mcp/servers.yaml`, Pack: `packs/<pack>/mcp/servers.yaml`), von `tools/sync` gemergt; JSON Schema prüft Struktur und Pins | Packs bleiben in sich geschlossen (Copier-Ausschluss reicht); eine Validierung für alle | Merge-Regeln nötig (Namenskollision = Fehler) |
| B: Eine zentrale Datei, Pack-Einträge per Jinja-Bedingung | Eine Datei, kein Merge | Jinja in YAML erschwert Lesen/Validieren; `copier update` erzeugt eher Konflikte |
| C: Tiers getrennt in `policies/` statt in der Registry | Policies an einem Ort | Server- und Tier-Daten driften auseinander |

## Entscheidung (Vorschlag)

Variante A. Schema in `mcp/servers.schema.json` (JSON Schema 2020-12):

- Pflicht pro Server: `description`, `transport` (`stdio`|`http`), `version`
  (exakt, SemVer), `default_tier`, `max_data_class`; `command` bei `stdio`,
  `url` bei `http`.
- `tool_tiers`: Stufe je Tool, überschreibt `default_tier`.
- `tool_targets`: Argumentnamen mit Empfängern/Zielen (Injection-Regel).
- `env`/`headers`: nur `${VAR}`-Referenzen, keine Literale.
- Argumente mit `@latest` sind ungültig.

## Konsequenzen

- `tools/sync --check` validiert alle Registry-Dateien gegen das Schema (P2).
- Server-Namen sind global eindeutig; Kollision zwischen Kern und Pack ist
  ein Fehler.
- Kern-Registry ist in P1 leer; Server kommen mit den Packs (P5).
- Ergänzt in P5: `${VAR:-default}`, `version` nur für `stdio` Pflicht,
  `oauth` (ADR-018); `arg_tiers` und Punkt-Pfade in `tool_targets` (ADR-019).
