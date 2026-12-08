# ADR-003: Harness-unabhängige Policy-Engine

- Status: akzeptiert
- Datum: 2026-12-07

## Kontext

Agenten können extern wirksame Aktionen auslösen (senden, posten, buchen,
bezahlen). Die Regeln dafür müssen unabhängig davon gelten, welcher Harness
das Modell ausführt, und nachvollziehbar protokolliert werden.

## Varianten

| Variante | Pro | Contra |
| --- | --- | --- |
| A: Eigene Engine `tools/policy` (Python-Bibliothek + CLI); Claude Code nutzt einen dünnen PreToolUse-Hook-Wrapper, der eigene Harness importiert die Bibliothek | Eine Regelbasis für alle Harnesses; testbar mit pytest; einheitliches Audit | Eigenentwicklung; Hook-Latenz pro Tool-Aufruf |
| B: Nur native Claude-Code-Permissions | Kein eigener Code | Gilt nur für Claude Code; keine Stufenlogik/Audit für andere Harnesses |
| C: Externe Policy-Sprache (z. B. OPA/Rego) | Etabliert, mächtig | Zusätzliche Runtime unter Windows; hohe Einstiegshürde für kleinen Regelsatz |

## Entscheidung

Variante A. Aktionsstufen:

| Stufe | Bedeutung | Entscheidung |
| --- | --- | --- |
| T0 | Lesen | allow |
| T1 | Lokal schreiben im Workspace/Vault | allow |
| T2 | Extern wirksam (senden, posten, einreichen, buchen, Formular absenden) | ask |
| T3 | Verboten (Zahlungen, Credentials eingeben, Trades, CAPTCHA) | deny |

Unbekannte Tools → ask. T2-Aktionen mit Empfängern/Zielen aus Tool-Inhalten
(Prompt-Injection-Risiko) → immer ask.

## Konsequenzen

- `mcp/servers.yaml` annotiert `default_tier` pro Server und `tool_tiers` pro
  Tool (P1).
- CLI: `policy check --server X --tool Y --args <json>` → `allow|ask|deny` +
  Begründung (P2).
- Audit: jede Entscheidung als JSONL unter `runs/audit/` (Zeit, Harness, Server,
  Tool, Argument-Hash, Entscheidung); `runs/` ist nicht versioniert.
- Native Claude-Code-`deny`-Regeln werden zusätzlich generiert (Defense in Depth).
