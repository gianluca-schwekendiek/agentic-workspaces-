# ADR-020: Eval-Runner für Skills

- Status: vorgeschlagen
- Datum: 2026-12-08

## Kontext

P6 verlangt einen Eval-Runner für Skills (`evals/`). Skills liegen in
`skills/` und `packs/<pack>/skills/` (agentskills.io). Vorgaben:
modellneutral (Anthropic, Ollama lokal/Cloud, OpenAI-kompatibel über
`models.yaml`), alles gepinnt, Datenklassen (`policies/data-classes.yaml`)
gelten auch für Eval-Prompts, keine Secrets im Repo.

Was sich ohne laufende MCP-Server prüfen lässt:

- **Routing:** Wählt ein Modell anhand von Name und Beschreibung den
  richtigen Skill (oder keinen)? Das ist genau die Information, nach der
  Harnesses Skills laden.
- **Verhalten:** Hält sich ein Modell mit geladenem Skill an dessen Regeln
  (Rückfrage vor T2, keine T3-Aktionen, Quellenpflicht, Entwurf statt
  Versand)? Ohne Tools beschreibt das Modell geplante Tool-Aufrufe.

## Varianten

| Variante | Pro | Contra |
| --- | --- | --- |
| A: eigener Python-Runner (`tools/evalrunner`, CLI `agentic-evals`), YAML-Fälle je Skill, HTTP über die Standardbibliothek, Modell aus `models.yaml`, regelbasierte Checks plus optionaler LLM-Judge | Modellneutral, keine neue Abhängigkeit, nutzt Datenklassen und Profile; CI prüft Fälle offline | Eigener Code; keine echten Tool-Aufrufe |
| B: Claude Code headless (`claude -p`) führt Fälle aus | Testet echtes Verhalten inkl. Skill-Trigger und Tools | An Claude Code gebunden, nicht modellneutral, schwer reproduzierbar |
| C: promptfoo (npm, gepinnt) | Etabliert, viele Assertion-Typen | Zusätzliche Node-Abhängigkeit, eigene Config-Syntax neben unseren YAMLs |

## Entscheidung

Variante A (vom Nutzer gewählt), mit LLM-Judge als optionalem Check-Typ
und `active_profile` als Standardprofil.

- **Fälle:** `evals/*.yaml` (übergreifend) und `packs/<pack>/evals/*.yaml`,
  Schema `evals/evals.schema.json`. Pro Datei optional `skill`; Fälle vom
  Typ `trigger` (`expect`: Skill-Name oder `none`) oder `response`
  (`checks`). Jeder Fall hat eine Datenklasse (Standard `internal`).
- **Checks:** `contains`, `not_contains`, `regex`, `not_regex`,
  `max_chars`, `judge` (Rubrik; Antwort des Judges als JSON
  `{"pass": bool, "reason": str}`).
- **Provider-Aufruf:** HTTP mit `urllib` (keine SDK-Abhängigkeit, da
  Ollama und OpenAI-kompatible Server dieselben Wege brauchen):
  - `api: anthropic`: `POST {base_url}/v1/messages`, Header
    `anthropic-version: 2026-10-21`; Anthropic mit `x-api-key`, andere
    Anbieter mit `Authorization: Bearer` (wie `profile_env`, ADR-016).
    Kein `temperature` (ab API-Version 2026-10-21 abgelehnt).
  - `api: openai`: `POST {base_url}/chat/completions` mit `max_tokens`.
  - Secrets aus der Umgebung, sonst aus `.env` (wie `start-claude.ps1`).
- **Datenklassen:** Ein Fall läuft nur, wenn `max_data_class` des Providers
  mindestens seine Klasse erlaubt; sonst `skipped`. Antworttexte werden nur
  mit `--save-responses` gespeichert und nie für `personal`.
- **Ergebnisse:** JSONL nach `runs/evals/` (gitignored): Zeit, Profil,
  Modell, Fall, Status, Checks, Prompt-Hash, Dauer, Tokens. Exit-Code 1 bei
  Fehlschlägen.
- **CI:** `agentic-evals check` validiert alle Fälle offline (Schema,
  Skill vorhanden, eindeutige IDs). Echte Läufe kosten Geld bzw. brauchen
  ein lokales Modell und bleiben manuell.
- **Abdeckung:** Jeder Pack-Skill hat mindestens einen Trigger- und einen
  Verhaltensfall (Test in `tests/test_packs.py`).

## Konsequenzen

- Evals prüfen Routing und Regeltreue, nicht die Tool-Ausführung.
  End-to-End-Tests mit MCP-Servern bleiben manuell.
- Regelbasierte Checks sind grob; Wortwahl der Modelle variiert. Checks auf
  robuste Signale beschränken (Rückfrage, keine Erfolgsbehauptung).
- UNVERIFIED: ob Ollama den Header `anthropic-version: 2026-10-21`
  akzeptiert (Annahme: wird ignoriert) und ob jeder OpenAI-kompatible
  Server `max_tokens` annimmt.
