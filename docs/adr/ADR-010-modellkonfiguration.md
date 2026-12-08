# ADR-010: Modellkonfiguration und Datenklassen-Routing (`models.yaml`)

- Status: vorgeschlagen
- Datum: 2026-12-08

## Kontext

Der Workspace nutzt Anthropic direkt, Ollama lokal und Cloud sowie einen
generischen OpenAI-kompatiblen Provider. Rollen sollen nicht an konkrete
Modell-IDs gebunden sein. Personenbezogene Daten dürfen nur an geeignete
Provider gehen.

## Varianten

| Variante | Pro | Contra |
| --- | --- | --- |
| A: Provider + Profile; Profile bilden Größenklassen (`large`/`medium`/`small`) auf Modell-IDs ab; Provider tragen `max_data_class` | Rollen bleiben neutral; Profilwechsel ändert alle Rollen; Datenschutz prüfbar | Größenklassen sind eine Vereinfachung |
| B: Modell-ID direkt pro Rolle | Maximal explizit | Jede Provider-Änderung berührt alle Rollen |
| C: Externer Router (z. B. LiteLLM-Proxy) | Ein Endpunkt für alle Provider | Zusätzlicher Dienst unter Windows; weitere Abhängigkeit |

## Entscheidung (Vorschlag)

Variante A.

- Provider: `anthropic`, `ollama-local`, `ollama-cloud`, `openai-compatible`
  (+ `lmstudio` bei `local_runtime: lmstudio`).
- Profile: `default` (Anthropic: Opus/Sonnet/Haiku 5.5), `cheap`
  (Sonnet/Haiku 5.5), `local` (Ollama lokal).
- `max_data_class`: Cloud-Provider `internal`, lokale Provider `personal`.
  Ob personenbezogene Daten an Cloud-Provider gehen dürfen (AVV/DPA), ist eine
  bewusste Entscheidung pro Instanz in `models.local.yaml`.
- Secrets nur als Variablenname (`api_key_env`).
- `models.local.yaml` (gitignored, `_skip_if_exists`) überschreibt per Deep-Merge.

## Konsequenzen

- Claude-Code-Adapter (P2) erzeugt Env-Profile: `ANTHROPIC_BASE_URL`,
  `ANTHROPIC_AUTH_TOKEN` bzw. Key-Variable, `ANTHROPIC_MODEL` (primary),
  `ANTHROPIC_DEFAULT_OPUS_MODEL`/`_SONNET_MODEL`/`_HAIKU_MODEL` (large/medium/small).
- Ollama Cloud über die Anthropic-kompatible API: Basis-URL
  `https://ollama.com`, Key in `OLLAMA_API_KEY`.
- Das lokale Default-Modell ist eine Annahme und wird in P3 (`doctor.ps1`)
  geprüft bzw. in `models.local.yaml` an die Hardware angepasst.

## Quellen

- Claude Code Doku „Model configuration“ (Env-Variablen), geprüft 2026-12-08
- Ollama Doku „Anthropic compatibility“, „Cloud“, „Cloud API“, geprüft 2026-12-08
- Anthropic Modellübersicht (IDs `claude-opus-5-5`, `claude-sonnet-5-5`,
  `claude-haiku-5-5`), Stand 2026-11
