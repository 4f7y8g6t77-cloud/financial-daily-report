# Aggiornamento skill financial-daily-report → v3.4

Da incollare nella skill (sezione "Step 2 — web_search Layer 2"). Senza queste chiavi il report
mostra Fonte/Tier = N/D e lo segnala in NOTE QUALITA' DATI: è voluto, nessuna fonte viene inventata.

## Fonte e tier di ogni valore

Quando si scrive un valore in `market_data.json`, scrivere anche la sua fonte nella stessa categoria:

```json
"bonds": {
  "BTP_10Y": "3,52%",
  "BUND_10Y": 2.71,
  "_src": {
    "BTP_10Y":  ["MilanoFinanza", "T2"],
    "BUND_10Y": ["Investing.com", "T2"]
  }
}
```

- Vale per `indices`, `bonds`, `commodities`, `volatility`, `macro`, `crypto`.
- Si accetta anche `{"fonte": "...", "tier": "..."}` al posto della lista.
- Una fonte unica per tutta la categoria: `"_source": "...", "_tier": "T1"` (il forex lo fa già da solo).
- Lo spread BTP-Bund, se non lo si scrive, viene calcolato dai due rendimenti con fonte "calcolato BTP-Bund".

## Banche centrali e PIL

- `macro.FED_BIAS`, `macro.BCE_BIAS`: per esempio "Hold", "Easing", "Tightening". Senza valore: N/D.
- `macro.PIL_USA_PERIODO`, `macro.PIL_EZ_PERIODO`: per esempio "Q3 2026 (BEA advance 29/10/2026)".
- Le prossime riunioni non vanno scritte: le calcola il report dal calendario in `fetch_market_data.py`.

## Agenda

Il calendario FOMC/BCE (fino a dicembre 2027) è in `fetch_market_data.py` (`CB_CALENDAR`) e il report
mostra solo gli eventi dalla data del report in poi. Altri eventi si aggiungono in `market_data.json`:

```json
"agenda": [
  {"data": "2027-01-13", "giorni": "13 gen 2027", "evento": "CPI USA", "area": "USA",
   "nota": "Dicembre", "fonte": "BLS", "tier": "T1"}
]
```

`data` è il giorno dell'evento in formato AAAA-MM-GG.

## Da correggere nella skill

- Il blocco "Calendario FOMC 2026" è superato: le date ora stanno nello script. Nel 2027 la Fed ha
  spostato la riunione di dicembre al 16-17 novembre e ha reso quella del 26-27 ottobre solo strategica
  (comunicato Fed 12/11/2026).
- Quando escono i calendari 2028, aggiornare `CB_CALENDAR` in `fetch_market_data.py`.
