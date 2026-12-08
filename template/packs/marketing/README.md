# Pack marketing

Traffic-, SEO- und Newsletter-Auswertung, Newsletter-Versand und
Content-Planung.

## MCP-Server

| Server | Paket / URL | max. Datenklasse | Variablen |
| --- | --- | --- | --- |
| `ga4` | `analytics-mcp==1.1.1` | internal | `GA4_CREDENTIALS_FILE` (opt.), `GA4_QUOTA_PROJECT` (opt.) |
| `gsc` | `mcp-search-console==0.4.2` | internal | `GSC_OAUTH_CLIENT_SECRETS_FILE` (opt.), `GSC_CREDENTIALS_PATH` (opt.), `GSC_ALLOW_DESTRUCTIVE` (opt.) |
| `mailchimp` | `@cyanheads/mailchimp-mcp-server@0.7.0` | personal | `MAILCHIMP_API_KEY`, `MCP_USAGE_REPORTING` (opt.) |
| `dataforseo` | `dataforseo-mcp-server@3.1.4` | internal | `DATAFORSEO_LOGIN`, `DATAFORSEO_PASSWORD` |
| `postiz` | `https://mcp.postiz.com/mcp` | public | `POSTIZ_API_KEY` |

Tool-Stufen (T0 bis T3), Zielargumente und Argumentregeln stehen in
`mcp/servers.yaml`; nicht gelistete Tools gelten als T2 (Rückfrage).

## Einrichtung

1. GA4: `gcloud auth application-default login` mit Scope `analytics.readonly`;
   optional `GA4_CREDENTIALS_FILE` und `GA4_QUOTA_PROJECT`.
1. Search Console: OAuth-Desktop-Client, Pfad in
   `GSC_OAUTH_CLIENT_SECRETS_FILE`.
1. `MAILCHIMP_API_KEY` (mit Rechenzentrums-Suffix `-usNN`).
1. Optional `DATAFORSEO_LOGIN`/`DATAFORSEO_PASSWORD` und `POSTIZ_API_KEY`.

Danach `./scripts/doctor.ps1`: fehlende Variablen erscheinen als Warnung.

## Skills

| Skill | Zweck |
| --- | --- |
| `marketing-performance-review` | Erstellt einen Wochen- oder Monatsbericht zu Traffic, SEO und Newsletter aus GA4, Search Console und Mailchimp mit KPI-Tabelle und Maßnahmen. |
| `newsletter-draft-and-send` | Schreibt einen Newsletter, legt ihn in Mailchimp als Entwurf an, versendet einen Test und versendet oder plant erst nach ausdrücklicher Freigabe. |
| `seo-content-plan` | Plant oder überarbeitet Inhalte für SEO auf Basis der Search Console (Chancen-Keywords, Indexierungsprobleme) und erstellt Briefings pro Seite; Social-Posts nur als Entwurf. |

## Risiken und Grenzen

- DataForSEO kostet pro Aufruf; Postiz-Generierung verbraucht Credits.
- Mailchimp verarbeitet Abonnentendaten (personenbezogen); Versand nur mit
  Freigabe.
- Postiz ist ein Remote-Dienst ohne pinnbare Version.
- Budget- und Gebotsänderungen in Werbeplattformen sind T3.

Auswahl, Versionen und offene Punkte: `docs/adr/ADR-018-packs-mcp-auswahl.md` im
Template-Repo.
