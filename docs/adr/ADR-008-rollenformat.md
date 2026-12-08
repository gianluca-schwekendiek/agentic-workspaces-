# ADR-008: Format neutraler Rollen (`agents/`)

- Status: vorgeschlagen
- Datum: 2026-12-08

## Kontext

Rollen (coordinator, researcher, reviewer) sollen in Claude Code als Subagents
und im eigenen Harness nutzbar sein, ohne an Werkzeugnamen oder Modell-IDs
eines Produkts gebunden zu sein.

## Varianten

| Variante | Pro | Contra |
| --- | --- | --- |
| A: Markdown mit YAML-Frontmatter; neutrale Felder (`model`: Größenklasse, `capabilities`, `max_tier`) | Nah am Claude-Code-Subagent-Format (Body = System-Prompt); gut lesbar; Adapter mappt nur Felder | Eigene Feldsemantik muss dokumentiert und gemappt werden |
| B: Reines YAML (Prompt als Blockstring) | Streng validierbar per JSON Schema | Lange Prompts schlecht lesbar und reviewbar |
| C: Claude-Code-Format 1:1 als Quelle | Kein Mapping nötig | Bindet die Quelle an Produkt-Werkzeugnamen und -Modellaliase (widerspricht ADR-002) |

## Entscheidung (Vorschlag)

Variante A. Felder:

| Feld | Pflicht | Bedeutung |
| --- | --- | --- |
| `name` | ja | `a-z0-9-`, eindeutig |
| `description` | ja | Wann die Rolle eingesetzt wird |
| `model` | ja | Größenklasse aus `models.yaml`: `large`, `medium`, `small` |
| `capabilities` | ja | Neutrale Fähigkeiten: `read`, `search`, `web`, `write_local`, `shell`, `delegate`, `external` |
| `max_tier` | ja | Höchste Aktionsstufe, die die Rolle anstoßen darf |
| `skills` | nein | Skill-Namen aus `skills/` |

## Konsequenzen

- Claude-Code-Adapter (P2): `capabilities` → `tools`-Liste (z. B. `read` →
  `Read, Glob, Grep`; `web` → `WebSearch, WebFetch`; `write_local` → `Edit,
  Write`; `shell` → `Bash`; `delegate` → `Agent`), `model` → Modellalias bzw.
  -ID des aktiven Profils; Body unverändert.
- `max_tier` wird von der Policy-Engine zusätzlich zur Tool-Stufe geprüft.
- Das Mapping wird in P2 gegen die dann aktuelle Claude-Code-Doku geprüft.

## Quellen

- Claude Code Doku „Subagents“, Frontmatter-Referenz, geprüft 2026-12-08
