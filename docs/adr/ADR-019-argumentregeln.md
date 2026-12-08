# ADR-019: Argumentregeln und verschachtelte Ziele in der Policy

- Status: vorgeschlagen
- Datum: 2026-12-08

## Kontext

Die Policy-Engine stuft MCP-Aufrufe je Tool ein (`tool_tiers`, ADR-009).
Einige Tools sind nur mit bestimmten Argumenten riskant:

- `jobspy.search_jobs` schreibt mit `save_to` an beliebige Pfade und nimmt mit
  `proxies` Zugangsdaten entgegen.
- Mailchimp-Tools haben ein Argument `operation`: `list`/`get` lesen,
  `send`/`delete` wirken nach außen.
- FlowAgent-Tools umgehen mit `forceManaged` den Schutz verwalteter Lösungen.

Außerdem liegen Empfänger bei Microsoft Graph verschachtelt
(`body.message.toRecipients`); `tool_targets` kannte nur Argumente der
obersten Ebene.

## Varianten

| Variante | Pro | Contra |
| --- | --- | --- |
| A: optionales Registry-Feld `arg_tiers` (`arg` oder `arg=wert` → Stufe), hebt nur an; Punkt-Pfade für `arg_tiers` und `tool_targets` | Feine Stufen ohne Dauer-Rückfragen bei Lesezugriffen; abwärtskompatibel | Änderung an Schema und Engine; Liste der Schreib-Operationen muss zur gepinnten Version passen |
| B: pauschal höhere Tool-Stufe (z. B. `search_jobs` = T2) | Keine Engine-Änderung | Häufige Rückfragen auch bei reinen Lesezugriffen |

## Entscheidung

Variante A (vom Nutzer gewählt).

- `arg_tiers: {tool: {"arg": T2, "arg=wert": T3}}`:
  - `arg` greift, wenn das Argument gesetzt ist (nicht leer, nicht `false`,
    nicht `null`).
  - `arg=wert` greift bei exakter Gleichheit des Werts als Text.
  - Die höchste Stufe aus Tool-Stufe und Treffern gilt; eine Regel kann nie
    absenken. Regelname im Audit: `arg-tier`, die Begründung nennt die Regel.
- Punkt-Pfade (`body.message.toRecipients`) lösen verschachtelte Objekte auf;
  ein Argument mit genau diesem Namen hat Vorrang.
- `tool_targets` zählt nur gesetzte Ziele. Leere Listen lösen keine
  Ziel-Rückfrage mehr aus; die T2-Rückfrage bleibt (vorher: jedes vorhandene
  Argument, auch leer).
- Claude Code: Die generierten nativen Regeln bleiben je Tool; die
  Verschärfung durch `arg_tiers` setzt der Hook um (ADR-014: der Hook kann nur
  verschärfen).

## Konsequenzen

- Bei Server-Updates die `arg=wert`-Listen mit der neuen Version abgleichen;
  neue Schreib-Operationen wären sonst auf der Tool-Stufe (bei Mailchimp T0).
- Ohne Hook (z. B. eigener Harness ohne Policy-Aufruf) greifen nur die
  Tool-Stufen.
