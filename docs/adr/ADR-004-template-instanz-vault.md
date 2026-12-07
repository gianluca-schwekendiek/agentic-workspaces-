# ADR-004: Trennung öffentliches Template / private Instanz / Vault

- Status: akzeptiert
- Datum: 2026-12-07

## Kontext

Das Template ist öffentlich (Apache-2.0). Die persönliche Instanz enthält
personenbezogene Daten (Lebenslauf, Bewerbungen, Notizen), die DSGVO-relevant
sind und nie ins öffentliche Repo gelangen dürfen.

## Varianten

| Variante | Pro | Contra |
| --- | --- | --- |
| A: Öffentliches Template; private Instanz-Repos; Vault unter `knowledge/` in der Instanz (Default `in_repo`), optional externer Pfad | Einfaches Setup; Vault mitversioniert und gesichert; Updates nur Template → Instanz | Vault-Inhalte liegen in GitHub (privat); große Anhänge belasten das Repo |
| B: Vault grundsätzlich extern (lokaler Pfad, eigenes Backup) | Persönliche Daten nie in GitHub | Keine Versionierung über das Repo; Pfade gerätespezifisch |
| C: Vault als eigenes privates Repo (Submodule) | Saubere Trennung der Historien | Submodule-Komplexität; Copier-Updates und Submodule interagieren schlecht |

## Entscheidung

Variante A mit B als Option (`knowledge_location: in_repo | external`).
Das Template liefert nur ein leeres Vault-Gerüst.

## Konsequenzen

- Datenfluss nur in eine Richtung: Template → Instanz (`copier update`).
  Änderungen aus Instanzen werden nie zurückkopiert, sondern im Template neu
  umgesetzt.
- Template enthält keine personenbezogenen Daten; Absicherung per gitleaks und
  CI (P4).
- Bei `external` wird `knowledge/` beim Rendern ausgeschlossen.
- Die Instanz-`.gitignore` schließt `.env`, `models.local.yaml`, `runs/` und
  Obsidian-`workspace*.json` aus.
