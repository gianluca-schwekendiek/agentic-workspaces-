# ADR-006: Lizenz Apache-2.0

- Status: akzeptiert
- Datum: 2026-12-07

## Kontext

Das Template ist öffentlich und soll von anderen genutzt und angepasst werden
können, auch für private, nicht veröffentlichte Instanzen.

## Varianten

| Variante | Pro | Contra |
| --- | --- | --- |
| A: Apache-2.0 | Permissiv; ausdrückliche Patentlizenz; klare Regeln für Beiträge | Etwas längerer Lizenztext; Änderungshinweise bei Weitergabe |
| B: MIT | Kürzest möglich, maximal permissiv | Keine ausdrückliche Patentklausel |
| C: MPL-2.0 / GPL-3.0 | Änderungen bleiben offen (Copyleft) | Unklar bzw. hinderlich für private Instanzen mit eigenen Ergänzungen |

## Entscheidung

Variante A: Apache-2.0, unveränderter Lizenztext in `LICENSE`
(Quelle: <https://www.apache.org/licenses/LICENSE-2.0.txt>).

## Konsequenzen

- Erzeugte Instanzen enthalten keine `LICENSE`-Datei; die Lizenzwahl einer
  Instanz liegt beim Owner.
- Eine `NOTICE`-Datei ist nicht erforderlich, solange keine Fremdwerke mit
  NOTICE-Pflicht enthalten sind.
