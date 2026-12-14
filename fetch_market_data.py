#!/usr/bin/env python3
"""
fetch_market_data.py - Layer 1 data fetcher v3.0
Output: $FDR_WORK_DIR/market_data.json (default /home/claude)
"""
import json, os, re, time, xml.etree.ElementTree as ET
from datetime import datetime
from urllib.request import urlopen, Request
from urllib.error import URLError

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "it-IT,it;q=0.9,en-US;q=0.8",
}

DATE_REPORT   = "DATA_REPORT_PLACEHOLDER"
DATE_CHIUSURA = "DATA_CHIUSURA_PLACEHOLDER"
DATE_STR      = "DATE_STR_PLACEHOLDER"
WORK_DIR      = os.environ.get("FDR_WORK_DIR", "/home/claude")
OUTPUT_PATH   = os.path.join(WORK_DIR, "market_data.json")

data = {
    "meta": {
        "DATE_REPORT": DATE_REPORT,
        "DATE_CHIUSURA": DATE_CHIUSURA,
        "DATE_STR": DATE_STR,
        "generated_at": datetime.now().isoformat(),
        "pipeline_version": "3.0",
    },
    "forex": {}, "indices": {}, "bonds": {}, "commodities": {},
    "volatility": {}, "macro": {}, "us_equity": {}, "mag7": {},
    "crypto": {}, "headlines": [], "errors": [], "quality": {},
    # Altri eventi (CPI, PIL, ZEW...) si aggiungono qui con lo stesso formato di CB_CALENDAR.
    "agenda": [],
}

# Calendario banche centrali (giorno della decisione). Il report mostra solo le date future.
# BCE: ecb.europa.eu/press/calendars/mgcgc (T1), letto il 14/12/2026.
# FOMC 2027: comunicato Fed del 12/11/2026 (T1, riportato da Bloomberg Government/Central Banking;
#   federalreserve.gov non raggiungibile dalla sandbox). Date provvisorie fino alla riunione precedente.
# shortcut: calendario fisso fino a fine 2027; aggiornarlo quando escono i calendari 2028.
def _ev(data, giorni, evento, area, nota, fonte, decisione=True):
    return {"data": data, "giorni": giorni, "evento": evento, "area": area, "nota": nota,
            "fonte": fonte, "tier": "T1", "decisione": decisione}
CB_CALENDAR = [
    _ev("2026-12-17", "16-17 dic 2026", "BCE", "EU", "Decisione + conferenza stampa", "ECB"),
    _ev("2027-01-27", "26-27 gen 2027", "FOMC", "USA", "", "Fed.gov"),
    _ev("2027-02-04", "3-4 feb 2027", "BCE", "EU", "Decisione + conferenza stampa", "ECB"),
    _ev("2027-03-17", "16-17 mar 2027", "FOMC", "USA", "SEP + dot plot", "Fed.gov"),
    _ev("2027-03-18", "17-18 mar 2027", "BCE", "EU", "Decisione + conferenza stampa", "ECB"),
    _ev("2027-04-28", "27-28 apr 2027", "FOMC", "USA", "", "Fed.gov"),
    _ev("2027-04-29", "28-29 apr 2027", "BCE", "EU", "Decisione + conferenza stampa", "ECB"),
    _ev("2027-06-09", "8-9 giu 2027", "FOMC", "USA", "SEP + dot plot", "Fed.gov"),
    _ev("2027-06-10", "9-10 giu 2027", "BCE", "EU", "Decisione + conferenza stampa", "ECB"),
    _ev("2027-07-22", "21-22 lug 2027", "BCE", "EU", "Decisione + conferenza stampa", "ECB"),
    _ev("2027-07-28", "27-28 lug 2027", "FOMC", "USA", "", "Fed.gov"),
    _ev("2027-09-09", "8-9 set 2027", "BCE", "EU", "Decisione + conferenza stampa", "ECB"),
    _ev("2027-09-15", "14-15 set 2027", "FOMC", "USA", "SEP + dot plot", "Fed.gov"),
    _ev("2027-10-27", "26-27 ott 2027", "FOMC", "USA", "Solo strategia, nessuna decisione", "Fed.gov", False),
    _ev("2027-10-28", "27-28 ott 2027", "BCE", "EU", "Decisione + conferenza stampa", "ECB"),
    _ev("2027-11-17", "16-17 nov 2027", "FOMC", "USA", "SEP + dot plot", "Fed.gov"),
    _ev("2027-12-16", "15-16 dic 2027", "BCE", "EU", "Decisione + conferenza stampa", "ECB"),
]

def fetch_url(url, timeout=15):
    try:
        req = Request(url, headers=HEADERS)
        with urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", errors="ignore")
    except Exception as e:
        return None

def fetch_ecb_forex():
    url = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml"
    content = fetch_url(url)
    if not content:
        data["errors"].append("ECB XML: fetch fallito")
        data["quality"]["forex"] = "N/D"
        return
    try:
        root = ET.fromstring(content.encode("utf-8"))
        ns = {"gesmes": "http://www.gesmes.org/xml/2002-08-01",
              "ecb": "http://www.ecb.int/vocabulary/2002-08-01/eurofxref"}
        cube_time = root.find(".//ecb:Cube/ecb:Cube", ns)
        ecb_date = cube_time.get("time") if cube_time is not None else "N/D"
        fx = {c.get("currency"): float(c.get("rate")) for c in cube_time}
        data["forex"]["ECB_DATE"] = ecb_date
        data["forex"]["EUR_USD"]  = fx.get("USD")
        data["forex"]["EUR_JPY"]  = fx.get("JPY")
        data["forex"]["EUR_GBP"]  = fx.get("GBP")
        data["forex"]["EUR_CHF"]  = fx.get("CHF")
        if fx.get("JPY") and fx.get("USD"):
            data["forex"]["USD_JPY"] = round(fx["JPY"] / fx["USD"], 4)
        data["forex"]["_source"] = "ECB eurofxref XML"
        data["forex"]["_tier"]   = "T1"
        data["forex"]["_src"]    = {"USD_JPY": ["ECB (calcolato)", "T1"]}
        data["quality"]["forex"] = "Alta"
        print(f"OK ECB XML - data: {ecb_date} | EUR/USD={data['forex']['EUR_USD']}")
    except Exception as e:
        data["errors"].append(f"ECB XML parse error: {e}")
        data["quality"]["forex"] = "N/D"

def fetch_ansa():
    url = "https://www.ansa.it/sito/notizie/economia/economia.shtml"
    content = fetch_url(url)
    if not content:
        data["errors"].append("ANSA: fetch fallito")
        return
    try:
        titles = re.findall(r'<h3[^>]*>\s*<a[^>]*>([^<]+)</a>', content)
        data["headlines"] = [t.strip() for t in titles[:8] if t.strip()]
        print(f"OK ANSA - {len(data['headlines'])} headlines")
    except Exception as e:
        data["errors"].append(f"ANSA parse error: {e}")

def set_placeholders():
    for cat, keys in {
        "bonds": ["BUND_10Y","BTP_10Y","UST_2Y","UST_5Y","UST_10Y","UST_30Y","OAT_10Y","CDS_ITALIA_5Y","SPREAD_BTP_BUND"],
        "indices": ["FTSE_MIB","FTSE_MIB_DELTA","DAX","DAX_DELTA","CAC40","CAC40_DELTA","EUROSTOXX50","EUROSTOXX50_DELTA","SP500","SP500_DELTA","NASDAQ","NASDAQ_DELTA","DJI","DJI_DELTA"],
        "commodities": ["BRENT","BRENT_DELTA","WTI","WTI_DELTA","GOLD","GOLD_DELTA","SILVER","SILVER_DELTA","NAT_GAS","NAT_GAS_DELTA"],
        "volatility": ["VIX"],
        "macro": ["CPI_USA","CPI_CORE","PPI_USA","HICP_EZ","CPI_ITA","PIL_USA_Q1","PIL_EZ_Q1","FED_RATE","BCE_RATE"],
        "crypto": ["BTC_USD","BTC_DELTA","ETH_USD","ETH_DELTA"],
    }.items():
        if cat not in data: data[cat] = {}
        for key in keys:
            if key not in data[cat]: data[cat][key] = "N/D"

if __name__ == "__main__":
    print(f"\n{'='*50}\nFETCH MARKET DATA - {DATE_REPORT}\n{'='*50}\n")
    fetch_ecb_forex()
    time.sleep(1)
    fetch_ansa()
    set_placeholders()
    data["agenda"] = CB_CALENDAR + data["agenda"]
    os.makedirs(WORK_DIR, exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"\nOK market_data.json salvato: {OUTPUT_PATH}")
    print(f"Errori: {len(data['errors'])}")
    for e in data["errors"]: print(f"  WARNING: {e}")
