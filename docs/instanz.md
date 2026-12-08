# Private Instanz erzeugen und aktualisieren

Eine Instanz ist ein eigenes, in der Regel **privates** Repo, das aus diesem
Template erzeugt wird (ADR-004). Persönliche Daten (Vault, `.env`, Profile)
liegen nur dort, nie im Template.

## Voraussetzungen

- Git, [uv](https://docs.astral.sh/uv/) und Copier 9.19.1
  (`uv tool install copier==9.19.1`)
- GitHub-Konto; [GitHub CLI](https://cli.github.com/) optional
- Für den Betrieb: Windows 11 mit PowerShell 7 (`scripts/setup.ps1`)

## 1. Privates Repo anlegen

Leeres privates Repo ohne README, Lizenz und `.gitignore` anlegen, z. B. mit
der GitHub CLI:

```bash
gh repo create <owner>/<instanz> --private
```

## 2. Instanz rendern

Immer von einem Release-Tag erzeugen (`--vcs-ref`), damit `copier update`
später gezielt Versionen vergleichen kann:

```bash
copier copy --trust --vcs-ref v0.1.0 \
  gh:gianluca-schwekendiek/agentic-workspaces- <instanz>
```

Copier fragt alle Optionen ab (siehe Root-README, „Fragen beim Erzeugen“).
Die Antworten landen in `.copier-answers.yml` und werden versioniert; sie
dürfen keine Secrets enthalten. `--trust` erlaubt den Task
`uv run --frozen agentic-sync`, der die Adapter erzeugt.

## 3. Prüfen, committen, pushen

```bash
cd <instanz>
uv run --frozen agentic-sync --check
uv run --frozen agentic-evals check
uv run --frozen pytest -q
git init -b main
git config core.hooksPath .githooks
git add -A
git commit -m "chore: create workspace from agentic-workspaces- v0.1.0"
git remote add origin git@github.com:<owner>/<instanz>.git
git push -u origin main
```

Die Instanz-CI (`.github/workflows/ci.yml`) prüft Adapter, Eval-Fälle,
Tests, Commit-Messages und Secrets.

## 4. Einrichten unter Windows

```powershell
pwsh -File scripts/setup.ps1          # Werkzeuge, gepinnte Downloads (fragt nach)
Copy-Item .env.example .env           # Werte eintragen, nie committen
pwsh -File scripts/doctor.ps1         # Gesundheitscheck inkl. Pflicht-Variablen
pwsh -File scripts/start-claude.ps1   # Claude Code mit Profil und .env-Werten
```

- Pack-spezifische Anmeldungen (Microsoft, Google, Power Platform) stehen im
  `README.md` des jeweiligen Packs.
- Obsidian: den Ordner `knowledge/` als Vault öffnen. Die Basis-Einstellungen
  beschreibt `knowledge/README.md`; `workspace*.json` bleibt gitignored.

## 5. Evals ausführen

```powershell
uv run --frozen agentic-evals run --dry-run
uv run --frozen agentic-evals run --profile local --no-judge
```

Fälle mit echten persönlichen Daten als `data_class: personal` markieren;
sie laufen nur auf Providern mit `max_data_class: personal` (lokal).
Details: `evals/README.md` in der Instanz.

## Aktualisieren (`copier update`)

Voraussetzung: sauberer Git-Stand.

```bash
git switch -c chore/template-update
copier update --trust                  # neuestes Tag; gezielt: --vcs-ref v0.2.0
uv run --frozen agentic-sync --check
uv run --frozen agentic-evals check
uv run --frozen pytest -q
git add -A
git commit -m "chore: update workspace template to v0.2.0"
```

- Copier führt eigene Änderungen und Template-Änderungen per
  Drei-Wege-Merge zusammen. Konflikte stehen als Marker (`<<<<<<<`) in den
  Dateien; vor dem Commit auflösen.
- Generierte Adapter nie von Hand ändern; nach dem Update erzeugt der Task
  `agentic-sync` sie neu.
- `.env` und `models.local.yaml` überschreibt Copier nie (`_skip_if_exists`).
- Antworten ändern (z. B. weiteres Pack aktivieren):
  `copier update --trust --data pack_marketing=true`.

## Template-Releases

- Versionen sind Git-Tags `vMAJOR.MINOR.PATCH` auf dem Template-Repo.
- Die Template-CI rendert bei jedem Push eine Instanz vom vorherigen Tag
  (ohne Tag: vom Vorgänger-Commit) und aktualisiert sie per
  `copier update` auf den aktuellen Stand; Konfliktmarker, `.rej`-Dateien,
  veraltete Adapter oder rote Tests lassen den Lauf scheitern.
- Breaking Changes (neue Pflichtfragen, umbenannte Dateien) erhöhen MAJOR
  und brauchen einen Hinweis in den Release-Notes.

## Datenschutz

- Die Instanz bleibt privat. Vault-Inhalte, `.env`, Antwortdatei und
  Eval-Ergebnisse gehören nie in das öffentliche Template.
- Verbesserungen aus der Instanz fließen nur als generische Änderung ohne
  persönliche Daten ins Template zurück.
