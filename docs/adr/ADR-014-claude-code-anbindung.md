# ADR-014: Anbindung der Policy-Engine an Claude Code

- Status: vorgeschlagen
- Datum: 2026-12-08

## Kontext

ADR-003 legt eine harness-unabhängige Engine mit dünnem Claude-Code-Wrapper
fest. Zu klären ist, wie Hook und native Permission-Regeln zusammenspielen,
wie Fehler behandelt werden und wo Modellprofile (ADR-010) landen.

Geprüft gegen die Claude-Code-Doku (Hooks, Settings, Permissions, Subagents):

- PreToolUse-Hooks erhalten `tool_name`, `tool_input` und bei Subagents
  `agent_type`; Ausgabe `hookSpecificOutput.permissionDecision`
  (`allow`/`ask`/`deny`) mit Begründung; Exit 0 ohne Ausgabe = keine
  Entscheidung.
- Hook-Entscheidungen heben `deny`/`ask`-Regeln aus den Settings nicht auf.
- `onFailure: "block"` blockiert den Tool-Aufruf, wenn der Hook scheitert
  (ab Claude Code v2.1.295).
- `env` in `settings.json` überschreibt die Shell-Umgebung.

## Varianten

| Variante | Pro | Contra |
| --- | --- | --- |
| A: Hook für alle Tools (`matcher: "*"`, fail-closed) **und** generierte native Regeln (T0/T1 allow, T2 ask, T3 und Secret-Pfade deny) | Defense in Depth; native `deny` greift auch bei deaktivierten Hooks; feine Regeln (Injection-Ziele, Rollenlimit, T1-Scope, Audit) im Hook | Regeln an zwei Stellen (beide aus derselben Quelle generiert) |
| B: Nur Hook, keine nativen Regeln | Eine Stelle | Ohne Hook (z. B. `disableAllHooks`) keinerlei Schutz |
| C: Nur native Regeln | Kein Hook, keine Latenz | Kein Rollenlimit, keine Zielprüfung, kein Audit (entspricht ADR-003 Variante B) |

## Entscheidung (Vorschlag)

Variante A.

- **Hook gibt `allow` nicht aus.** Bei `allow` endet er ohne Ausgabe; die
  nativen Regeln und der normale Rückfrage-Mechanismus entscheiden. Der Hook
  kann damit nur verschärfen (`ask`, `deny`), nie lockern.
- **Fail-closed:** ungültige Eingabe, Konfigurationsfehler oder nicht
  schreibbares Audit → `deny` (Regel `policy-error`); Absturz/Timeout →
  `onFailure: "block"`.
- **Zuordnung Claude-Code-Tools → neutrale Tools:** `Read`→`read_file`,
  `Glob`/`Grep`→`search_files`, `Write`→`write_file`,
  `Edit`/`NotebookEdit`→`edit_file`, `Bash`/`PowerShell`→`shell`,
  `WebSearch`/`WebFetch`→`web_*`; sitzungsinterne Tools (`Agent`, `TodoWrite`,
  `Skill`, …) → `internal` (T0). Nicht zugeordnete Tools → `ask`.
- **MCP:** `mcp__<server>__<tool>`; Server-weite `allow`-Regel nur, wenn
  `default_tier` erlaubt; Tool-Regeln aus `tool_tiers`.
- **Subagents:** `agent_type` wird auf die Rolle abgebildet; Aufrufe über
  `max_tier` der Rolle → `deny`.
- **Injection-Regel:** Claude Code liefert keine Herkunft von Argumenten;
  T2-Aufrufe mit Zielen sind ohnehin `ask`, die Begründung nennt die Ziele.
  Die Herkunftsmarkierung (`--content-derived`) nutzt der eigene Harness.
- **Modellprofile** werden als `.claude/profiles/<name>.json` erzeugt
  (`env` + `secret_env` mit Variablennamen), **nicht** in `settings.json`, da
  dortiges `env` die Shell überschreibt und Profilwechsel verhindern würde.
  Aktivierung per Skript, siehe ADR-016. Nur Provider mit
  Anthropic-kompatibler API erhalten ein Claude-Code-Profil.

## Konsequenzen

- Jeder Tool-Aufruf startet einen `uv run`-Prozess (Latenz, siehe ADR-012).
- Pfadmuster `Write(/**)` in Projekt-Settings beziehen sich auf das
  Arbeitsverzeichnis der Sitzung (Claude-Code-Doku „Permissions“, geprüft in
  P3); der Hook prüft den T1-Scope unabhängig davon.
- `.claude/settings.json` setzt `attribution` auf leer (keine KI-Attribution).
- Mindestversion Claude Code v2.1.295 wird in P3 von `doctor.ps1` geprüft.
