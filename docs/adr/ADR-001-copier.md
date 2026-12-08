# ADR-001: Copier als Template-Mechanik

- Status: akzeptiert
- Datum: 2026-12-07

## Kontext

Aus einem öffentlichen Basis-Template sollen mehrere spezialisierte Workspaces
entstehen. Verbesserungen am Template müssen später in bestehende Instanzen
übernommen werden können, ohne lokale Anpassungen zu verlieren. Optionale
Bestandteile (Packs, Adapter) sollen beim Erzeugen wählbar sein.

## Varianten

| Variante | Pro | Contra |
| --- | --- | --- |
| A: Copier | `copier update` mit 3-Wege-Merge; Fragen mit Validierung und Bedingungen (`when`); bedingte Ausschlüsse; Antworten in `.copier-answers.yml`; Tasks nach dem Rendern | Python-Abhängigkeit; Tasks erfordern `--trust`; Merge-Konflikte bei stark veränderten Dateien |
| B: Cookiecutter (+ cruft) | Verbreitet, einfache Syntax | Updates nur über Zusatztool `cruft`; schwächere Bedingungslogik für Fragen |
| C: GitHub Template Repository | Keine Zusatztools, Ein-Klick-Erzeugung | Keine Parametrisierung, keine Updates; Packs nur manuell entfernbar |

## Entscheidung

Variante A: Copier. Template-Inhalt liegt unter `template/` (`_subdirectory`),
die Konfiguration in `copier.yml` im Repo-Root.

## Konsequenzen

- Template-Releases werden als Git-Tags (PEP-440-kompatibel, z. B. `v0.1.0`)
  veröffentlicht; Copier nutzt standardmäßig das neueste Tag.
- `.copier-answers.yml` in Instanzen darf nicht manuell bearbeitet werden.
- Tasks (ab P2: `tools/sync`) laufen nur mit `--trust`; die README
  dokumentiert das.
- `_min_copier_version` ist `9.19.0` (siehe ADR-005).
- Mit `_subdirectory` ist Copiers Default für `_exclude` leer; Ausschlüsse sind
  vollständig in `copier.yml` definiert.

## Quellen

- Copier-Doku „Configuring a template“ (`_subdirectory`, `_exclude`, `_tasks`,
  `_skip_if_exists`, `_min_copier_version`, Answers-File), geprüft 2026-12-07
- Copier-Changelog bis v9.19.1 (2026-10-13)
