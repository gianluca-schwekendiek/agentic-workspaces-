# Pack research

Belegte Web- und Literaturrecherche mit Quellenbewertung; Ergebnisse als
Vault-Notizen.

## MCP-Server

| Server | Paket / URL | max. Datenklasse | Variablen |
| --- | --- | --- | --- |
| `web-fetch` | `mcp-server-fetch==2026.12.5` | internal | – |
| `brave-search` | `@brave/brave-search-mcp-server@2.2.0` | internal | `BRAVE_API_KEY` |
| `openalex` | `@cyanheads/openalex-mcp-server@0.11.3` | internal | `OPENALEX_API_KEY` (opt.), `MCP_USAGE_REPORTING` (opt.) |
| `arxiv` | `arxiv-mcp-server==0.8.2` | internal | `SEMANTIC_SCHOLAR_API_KEY` (opt.) |
| `wikipedia` | `@cyanheads/wikipedia-mcp-server@0.5.0` | internal | `MCP_USAGE_REPORTING` (opt.) |
| `crossref` | `@cyanheads/crossref-mcp-server@0.6.0` | internal | `MCP_USAGE_REPORTING` (opt.) |

Tool-Stufen (T0 bis T3), Zielargumente und Argumentregeln stehen in
`mcp/servers.yaml`; nicht gelistete Tools gelten als T2 (Rückfrage).

## Einrichtung

1. `BRAVE_API_KEY` in `.env` eintragen (api-dashboard.search.brave.com, Plan
   „Search“).
1. Optional `OPENALEX_API_KEY` (kostenlos, höheres Kontingent) und
   `SEMANTIC_SCHOLAR_API_KEY`.
1. `uv` und Node.js 24+ installiert (`./scripts/setup.ps1`).

Danach `./scripts/doctor.ps1`: fehlende Variablen erscheinen als Warnung.

## Skills

| Skill | Zweck |
| --- | --- |
| `literature-review` | Recherchiert wissenschaftliche Literatur zu einem Thema: Suche in OpenAlex und arXiv, Zitationsgraph, Retraction-Prüfung, Notizen pro Paper und Synthese. |
| `source-evaluation` | Bewertet die Verlässlichkeit einer einzelnen Quelle oder Aussage (Herkunft, Belege, Interessenkonflikte, laterales Lesen) mit Note A bis E. |
| `web-research-brief` | Erstellt ein belegtes Kurzdossier zu einer Frage aus dem offenen Web: Suche, Quellenbewertung, Synthese mit Fußnoten als Vault-Notiz. |

## Risiken und Grenzen

- `fetch` ruft beliebige öffentliche URLs ab; URLs aus Seiteninhalten können
  Daten abfließen lassen. Private und Loopback-Adressen sind gesperrt.
- Suchanfragen gehen an Brave (USA): keine personenbezogenen Daten in Anfragen.
- arXiv ohne PDF-Extra (PyMuPDF ist AGPL); Ablage unter `runs/cache/arxiv`.

Auswahl, Versionen und offene Punkte: `docs/adr/ADR-018-packs-mcp-auswahl.md` im
Template-Repo.
