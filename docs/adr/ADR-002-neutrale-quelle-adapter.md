# ADR-002: Neutrale Quelle mit generierten Adaptern

- Status: akzeptiert
- Datum: 2026-12-07

## Kontext

Der Workspace soll mit Claude Code, einem eigenen Harness und lokalen wie
Cloud-Modellen funktionieren. Jedes Werkzeug erwartet eigene Dateien
(`CLAUDE.md`, `.claude/skills/`, `.mcp.json`, `settings.json` …). Doppelt
gepflegte Konfiguration driftet auseinander.

## Varianten

| Variante | Pro | Contra |
| --- | --- | --- |
| A: Neutrale Quelle + generierte Adapter (`tools/sync`) | Eine Wahrheit; neue Harnesses = neuer Adapter; `--check` erkennt Drift in CI | Generator muss gepflegt werden; generierte Dateien dürfen nicht editiert werden |
| B: Claude-Code-Format als Quelle, andere Harnesses lesen es mit | Kein Generator nötig | Bindung an ein Produktformat; Format-Änderungen brechen andere Harnesses |
| C: Pro Harness getrennt pflegen | Maximale Freiheit je Harness | Drift, doppelter Aufwand, Policies inkonsistent |

## Entscheidung

Variante A. Quellen und Ziele:

| Neutrale Quelle (Hand) | Adapter (generiert) |
| --- | --- |
| `AGENTS.md` | `CLAUDE.md` (importiert `@AGENTS.md`) |
| `skills/` (agentskills.io-Spec) | `.claude/skills/` |
| `agents/` | `.claude/agents/` |
| `mcp/servers.yaml` | `.mcp.json`; nativ: YAML direkt |
| `policies/*.yaml` | `.claude/settings.json` (permissions) + Hook-Wrapper |
| `models.yaml` (+ `models.local.yaml`) | Claude-Code-Env-Profile; nativ: YAML direkt |

## Konsequenzen

- Generierte Dateien tragen einen Hinweis „generiert – nicht editieren“.
- `tools/sync` ist idempotent und hat einen `--check`-Modus (P2, CI in P4).
- Ob generierte Adapter in Instanzen versioniert werden, wird in P2 entschieden.
- Offener Punkt für P2: `copier.yml` nennt `tools/sync.py`, die Architektur
  `tools/sync` – Aufrufform wird dort festgelegt.

## Quellen

- Claude Code Doku: Memory/Imports (`@pfad`), Settings, Skills, Subagents
  (wird in P1/P2 gegen die dann aktuelle Doku geprüft)
- agentskills.io-Spezifikation (Prüfung in P1)
