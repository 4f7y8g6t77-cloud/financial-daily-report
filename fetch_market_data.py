#!/usr/bin/env python3
"""
fetch_market_data.py - Layer 1 data fetcher v3.3
Output: {FDR_WORKDIR}/market_data.json (default /home/claude)

v3.3: cambi BCE con variazione sul giorno prima (XML 90 giorni), curva UST,
VIX e indici USA da FRED (CSV), con data di osservazione per ogni serie.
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
OUTPUT_PATH   = os.path.join(os.environ.get("FDR_WORKDIR", "/home/claude"), "market_data.json")

data = {
    "meta": {
        "DATE_REPORT": DATE_REPORT,
        "DATE_CHIUSURA": DATE_CHIUSURA,
        "DATE_STR": DATE_STR,
        "generated_at": datetime.now().isoformat(),
        "pipeline_version": "3.3",
    },
    "forex": {}, "indices": {}, "bonds": {}, "commodities": {},
    "volatility": {}, "macro": {}, "us_equity": {}, "mag7": {},
    "crypto": {}, "headlines": [], "errors": [], "quality": {},
}

def fetch_url(url, timeout=15):
    try:
        req = Request(url, headers=HEADERS)
        with urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", errors="ignore")
    except Exception as e:
        return None

def fetch_ecb_forex():
    """Cambi di riferimento BCE (T1): ultimo fixing e variazione sul fixing precedente."""
    url = "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist-90d.xml"
    content = fetch_url(url)
    if not content:
        data["errors"].append("ECB XML: fetch fallito")
        data["quality"]["forex"] = "N/D"
        return
    try:
        root = ET.fromstring(content.encode("utf-8"))
        ns = {"ecb": "http://www.ecb.int/vocabulary/2002-08-01/eurofxref"}
        days = root.findall(".//ecb:Cube/ecb:Cube", ns)
        # FDR_CLOSE_DATE (YYYY-MM-DD): fixing della data di chiusura del report,
        # cosi' un fixing pubblicato nel giorno del report non sostituisce quello di chiusura.
        want = os.environ.get("FDR_CLOSE_DATE")
        start = next((i for i, d in enumerate(days) if d.get("time") == want), 0) if want else 0
        if want and days[start].get("time") != want:
            data["errors"].append(f"ECB: fixing del {want} non trovato, uso il piu' recente")
        rates = [(d.get("time"), {c.get("currency"): float(c.get("rate")) for c in d}) for d in days[start:start+2]]
        (ecb_date, fx), (prev_date, fx0) = rates[0], rates[1]
        data["forex"]["ECB_DATE"] = ecb_date
        data["forex"]["ECB_PREV_DATE"] = prev_date
        for ccy in ("USD", "JPY", "GBP", "CHF"):
            k = f"EUR_{ccy}"
            data["forex"][k] = fx.get(ccy)
            if fx.get(ccy) and fx0.get(ccy):
                data["forex"][k + "_DELTA"] = round((fx[ccy] / fx0[ccy] - 1) * 100, 2)
        if fx.get("JPY") and fx.get("USD"):
            data["forex"]["USD_JPY"] = round(fx["JPY"] / fx["USD"], 4)
            data["forex"]["USD_JPY_DELTA"] = round(((fx["JPY"] / fx["USD"]) / (fx0["JPY"] / fx0["USD"]) - 1) * 100, 2)
        data["forex"]["_source"] = "ECB eurofxref XML"
        data["forex"]["_tier"]   = "T1"
        data["quality"]["forex"] = "Alta"
        print(f"OK ECB XML - data: {ecb_date} | EUR/USD={data['forex']['EUR_USD']}")
    except Exception as e:
        data["errors"].append(f"ECB XML parse error: {e}")
        data["quality"]["forex"] = "N/D"

FRED_SERIES = {
    "bonds":      {"DGS3MO": "UST_3M", "DGS2": "UST_2Y", "DGS5": "UST_5Y", "DGS10": "UST_10Y",
                   "DGS30": "UST_30Y", "T10Y2Y": "UST_10Y2Y", "T10YIE": "UST_BE10Y", "DFII10": "UST_REAL10Y"},
    "volatility": {"VIXCLS": "VIX"},
    "indices":    {"SP500": "SP500", "DJIA": "DJI", "NASDAQCOM": "NASDAQ"},
}

def fetch_csv(url, timeout=20):
    """CSV pubblico (FRED): richiesta con un User-Agent generico del client."""
    try:
        req = Request(url, headers={"User-Agent": "financial-daily-report/3.3"})
        with urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", errors="ignore")
    except Exception:
        return None

def fetch_fred():
    """Serie FRED (T1) dal CSV: ultimo valore, valore precedente e data di osservazione.
    H.15 ha lag T+1: la data di ogni serie va dichiarata nel report."""
    for cat, series in FRED_SERIES.items():
        for sid, key in series.items():
            csv = fetch_csv(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}")
            if not csv:
                data["errors"].append(f"FRED {sid}: fetch fallito"); continue
            obs = [l.split(",") for l in csv.strip().splitlines()[1:]]
            obs = [(d, float(x)) for d, x in obs if x not in ("", ".")]
            if len(obs) < 2:
                data["errors"].append(f"FRED {sid}: dati insufficienti"); continue
            (d1, x1), (_, x0) = obs[-1], obs[-2]
            data[cat][key] = x1
            data[cat][key + "_DATE"] = d1
            if cat == "indices":      data[cat][key + "_DELTA"] = round((x1 / x0 - 1) * 100, 2)
            elif cat == "volatility": data[cat][key + "_DELTA"] = round(x1 - x0, 2)   # punti indice
            else:                     data[cat][key + "_DELTA_BP"] = round((x1 - x0) * 100)
            time.sleep(0.3)
    print("OK FRED - " + ", ".join(f"{k}={v}" for k, v in data["bonds"].items() if k.endswith("10Y")))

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
    fetch_fred()
    fetch_ansa()
    set_placeholders()
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"\nOK market_data.json salvato: {OUTPUT_PATH}")
    print(f"Errori: {len(data['errors'])}")
    for e in data["errors"]: print(f"  WARNING: {e}")
