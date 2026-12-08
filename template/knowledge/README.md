---
data_class: internal
---

# Vault

Obsidian-Vault dieses Workspaces. Das Template liefert nur das leere Gerüst;
Inhalte entstehen ausschließlich in der (privaten) Instanz.

## Ordner

| Ordner | Inhalt |
| --- | --- |
| `00-inbox/` | Unsortierte neue Notizen |
| `10-projects/` | Vorhaben mit Ziel und Ende |
| `20-areas/` | Dauerhafte Verantwortungsbereiche |
| `30-resources/` | Referenzwissen, Quellen, Recherchen |
| `40-archive/` | Abgeschlossenes und Inaktives |
| `90-templates/` | Notiz-Vorlagen (Obsidian-Core-Plugin „Templates“) |
| `attachments/` | Anhänge (Bilder, PDFs) |

## Konventionen

- Jede Notiz hat Frontmatter mit `data_class: public | internal | personal`
  (siehe `policies/data-classes.yaml`); ohne Angabe gilt `internal`.
- Dateinamen: sprechend, Kleinbuchstaben, Bindestriche.
- Quellen immer mit URL und Abrufdatum.

## Obsidian einrichten (einmalig, manuell)

Beim ersten Öffnen legt Obsidian die Konfiguration unter `.obsidian/` an.
Empfohlene Einstellungen:

- Settings → Core plugins → Templates → Template folder location: `90-templates`
- Settings → Core plugins → Daily notes → New file location: `00-inbox`,
  Template file location: `90-templates/daily`
- Settings → Files and links → Default location for new notes: `00-inbox`
- Settings → Files and links → Default location for new attachments:
  `attachments`

`workspace.json` und `workspaces.json` sind gerätespezifisch und gitignored.
