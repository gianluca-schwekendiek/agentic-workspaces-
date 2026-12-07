# ADR-007: Ollama als lokale Standard-Runtime

- Status: akzeptiert
- Datum: 2026-12-07

## Kontext

Der Workspace soll auch mit lokalen Modellen laufen – sowohl über Claude Code
als auch über einen eigenen Harness. Claude Code spricht die Anthropic Messages
API; eine lokale Runtime mit kompatibler API vermeidet einen zusätzlichen Proxy.

## Varianten

| Variante | Pro | Contra |
| --- | --- | --- |
| A: Ollama | Anthropic-kompatible API (`/v1/messages`) ab v0.14.0; zusätzlich OpenAI-kompatibel; winget-Paket; dieselbe API für Ollama Cloud | Teilmenge der Messages-API; Qualität lokaler Modelle für agentische Aufgaben begrenzt |
| B: LM Studio | GUI, komfortable Modellverwaltung | Anthropic-Kompatibilität nicht geprüft (Annahme: Proxy nötig); weniger skriptbar |
| C: llama.cpp-Server | Leichtgewichtig, volle Kontrolle | Mehr Handarbeit (Modelle, Updates) unter Windows |

## Entscheidung

Variante A: Ollama ≥ 0.14.0 als Default (`local_runtime: ollama`);
`lmstudio` und `none` bleiben wählbar.

Anbindung von Claude Code an lokales Ollama (laut Ollama-Doku):

```text
ANTHROPIC_BASE_URL=http://localhost:11434
ANTHROPIC_AUTH_TOKEN=ollama
ANTHROPIC_API_KEY=
```

## Konsequenzen

- `models.yaml` (P1) erhält die Provider `anthropic`, `ollama-local`,
  `ollama-cloud`, `openai-compatible`.
- `scripts/doctor.ps1` (P3) prüft die Ollama-Mindestversion.
- Unterstützte API-Features werden bei Nutzung gegen die Ollama-Doku geprüft.

## Quellen

- Ollama-Doku „Anthropic compatibility“ und „Claude Code“-Integration
  (github.com/ollama/ollama, `docs/`), geprüft 2026-12-07
- Ollama-Blog „Claude Code with Anthropic API compatibility“ (v0.14.0+),
  <https://ollama.com/blog/claude>
