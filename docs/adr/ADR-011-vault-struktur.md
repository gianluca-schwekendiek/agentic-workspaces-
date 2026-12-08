# ADR-011: Vault-Struktur und Obsidian-Basiskonfiguration

- Status: vorgeschlagen
- Datum: 2026-12-08

## Kontext

Das Template liefert ein leeres Obsidian-Vault-Gerüst unter `knowledge/`.
Agenten legen dort Notizen ab; Menschen arbeiten in Obsidian darin.
Die JSON-Formate der Dateien in `.obsidian/` (außer `workspace.json`) sind
in der offiziellen Obsidian-Hilfe nicht dokumentiert.

## Varianten – Ordnerstruktur

| Variante | Pro | Contra |
| --- | --- | --- |
| A: Nummeriertes PARA (`00-inbox`, `10-projects`, `20-areas`, `30-resources`, `40-archive`, `90-templates`) | Bekanntes Schema; stabile Sortierung; klare Ablageregeln für Agenten | Abgrenzung Projekt/Bereich erfordert Disziplin |
| B: Flach + Tags/Links (Zettelkasten-Stil) | Wenig Struktur, flexibel | Agenten finden schwerer einen Ablageort; Wildwuchs |
| C: Nach Packs (`research/`, `jobs/` …) | Direkt zu Packs passend | Wissen über Packs hinweg zersplittert |

## Varianten – `.obsidian`-Basiskonfiguration

| Variante | Pro | Contra |
| --- | --- | --- |
| A: Keine JSON-Dateien ausliefern; Einstellungen in `knowledge/README.md` dokumentiert; in P6 aus einer echten Instanz übernommen | Nichts Unverifiziertes im Template | Einmalige manuelle Einrichtung |
| B: JSON-Dateien (`app.json`, `templates.json`, …) mit vermuteten Schlüsseln | Sofort konfiguriert | Format nicht offiziell dokumentiert; Risiko falscher/ignorierter Werte |

## Entscheidung (Vorschlag)

Struktur A, Konfiguration A. Jede Notiz trägt `data_class` im Frontmatter.

## Konsequenzen

- `.obsidian/` enthält nur `.gitkeep`; `workspace*.json` bleibt gitignored.
- Vorlagen in `90-templates/` nutzen Obsidian-Variablen (`{{title}}`,
  `{{date}}`, `{{time}}`); sie liegen bewusst ohne `.jinja`-Suffix, damit
  Copier sie nicht rendert.
- Bei `knowledge_location: external` wird kein Gerüst erzeugt; Anlage im
  externen Pfad folgt mit `scripts/setup.ps1` (P3).

## Quellen

- obsidianmd/obsidian-help (Quelle von obsidian.md/help): „Configuration
  folder“, „How Obsidian stores data“, „Templates“, „Daily notes“,
  geprüft 2026-12-08
