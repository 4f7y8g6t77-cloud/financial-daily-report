# financial-daily-report

Pipeline del report finanziario giornaliero di Ettore: `fetch_market_data.py` → `market_data.json` →
`report_full_pipeline.py` (PDF, default), `dashboard_wm.py` (PNG), `wm_appendix.py` (PDF WM + XLSX).

## Vincoli

- **Non modificare `dashboard_wm.py`**: dashboard già in uso. Un hook in `.claude/settings.json`
  (`.claude/hooks/protect_dashboard.py`) blocca le modifiche; non aggirarlo. Leggerlo ed eseguirlo è consentito.
- **Non applicare le skill ponytail** (`ponytail`, `ponytail-review`, `ponytail-audit`, ecc.) a dashboard
  già esistenti, né nel repo né pubblicate come artifact.
- Modifiche che cambiano i valori mostrati nel PDF ma non nella dashboard: segnalare la divergenza a Ettore.
