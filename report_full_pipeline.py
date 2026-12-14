#!/usr/bin/env python3
"""
report_full_pipeline.py - PDF Report Finanziario v3.0
Input:  $FDR_WORK_DIR/market_data.json            (default /home/claude)
Output: $FDR_WORK_DIR/financial_daily_report_{DATE_STR}.pdf
        copia in $FDR_OUT_DIR (default /mnt/user-data/outputs)
"""
import json, os, re, shutil
from datetime import date
from xml.sax.saxutils import escape
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (HRFlowable, KeepTogether, Paragraph,
                                 SimpleDocTemplate, Spacer, Table, TableStyle)

WHITE     = HexColor("#FFFFFF"); NAVY   = HexColor("#0B2545")
GOLD      = HexColor("#C9A84C"); AMBER  = HexColor("#E07B00")
AMBER_BG  = HexColor("#FFF8E1"); GREEN  = HexColor("#1A8A4A")
RED       = HexColor("#C0392B"); LGREY  = HexColor("#F5F7FA")
GREY      = HexColor("#2C3E50"); BLIGHT = HexColor("#E8F4FD")

# Cartelle: default = sandbox Claude.ai; altrove impostare FDR_WORK_DIR / FDR_OUT_DIR.
WORK_DIR = os.environ.get("FDR_WORK_DIR", "/home/claude")
OUT_DIR  = os.environ.get("FDR_OUT_DIR",  "/mnt/user-data/outputs")

def copy_out(src):
    """Copia in OUT_DIR; se non è creabile avvisa e salta (il file resta in WORK_DIR)."""
    try:
        os.makedirs(OUT_DIR, exist_ok=True)
        print(f"OK: {shutil.copy2(src, OUT_DIR)}")
    except OSError as e:
        print(f"WARNING: copia in {OUT_DIR} non riuscita ({e}); file in {src}")

with open(os.path.join(WORK_DIR, "market_data.json"), "r", encoding="utf-8") as f:
    mkt = json.load(f)

meta  = mkt.get("meta", {}); forex = mkt.get("forex", {})
idx   = mkt.get("indices", {}); bonds = mkt.get("bonds", {})
comm  = mkt.get("commodities", {}); vol = mkt.get("volatility", {})
macro = mkt.get("macro", {}); errors = mkt.get("errors", [])
headlines = mkt.get("headlines", [])

DATE_REPORT   = meta.get("DATE_REPORT",   "N/D")
DATE_CHIUSURA = meta.get("DATE_CHIUSURA", "N/D")
DATE_STR      = meta.get("DATE_STR",      "2026-01-01")

def ps(name, **kw): return ParagraphStyle(name, **kw)
SB = ps("b", fontName="Helvetica",      fontSize=8.5, textColor=GREY,  leading=12)
SW = ps("w", fontName="Helvetica-Bold", fontSize=8.5, textColor=WHITE, leading=12)
SS = ps("s", fontName="Helvetica",      fontSize=7.5, textColor=GREY,  leading=10)
ST = ps("t", fontName="Helvetica-Bold", fontSize=11,  textColor=NAVY,  leading=14)
SG = ps("g", fontName="Helvetica-Bold", fontSize=8.5, textColor=GREEN, leading=12)
SR = ps("r", fontName="Helvetica-Bold", fontSize=8.5, textColor=RED,   leading=12)
SA = ps("a", fontName="Helvetica-Bold", fontSize=8.5, textColor=AMBER, leading=12)
SBR = ps("br", parent=SB, alignment=TA_RIGHT)
SWR = ps("wr", parent=SW, alignment=TA_RIGHT)

# ---------------------------------------------------------------------------
# Formato numeri: stile italiano (migliaia "." / decimali ",") per tutto il PDF.
# kind: idx (indici), px (prezzi commodity), fx, yield, pct, delta, bp.
# Un input ambiguo (es. "$4.050": 4,05 o 4.050?) NON viene indovinato:
# resta invariato e finisce nelle NOTE QUALITA' DATI.
# ---------------------------------------------------------------------------
QUALITY = []
_TOK = re.compile(r"\d[\d.,]*\d|\d")
_DOT_DECIMAL = {"fx", "yield", "pct", "delta", "bp"}
_DEFAULT_DEC = {"idx": 2, "px": 2, "fx": 4, "yield": 2, "pct": 1, "delta": 2, "bp": 0}

def _it(n, dec):
    """Formatta un float in stile italiano: 6950.32 -> '6.950,32'."""
    out = f"{abs(n):,.{dec}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return ("-" if round(n, dec) < 0 else "") + out

def _parse_tok(tok, kind):
    """Token numerico -> (valore, decimali), oppure None se ambiguo."""
    if "." in tok and "," in tok:
        dsep = "." if tok.rfind(".") > tok.rfind(",") else ","
        tsep = "," if dsep == "." else "."
        if tok.count(dsep) != 1: return None
        ip, fr = tok.split(dsep)
        return float(ip.replace(tsep, "") + "." + fr), len(fr)
    sep = "." if "." in tok else ("," if "," in tok else None)
    if sep is None: return float(tok), 0
    thousands = re.fullmatch(r"\d{1,3}(?:\%s\d{3})+" % sep, tok) is not None
    if tok.count(sep) > 1:                       # 1.234.567: migliaia certe
        return (float(tok.replace(sep, "")), 0) if thousands else None
    ip, fr = tok.split(sep)
    if thousands and kind not in _DOT_DECIMAL:
        if kind == "idx": return float(ip + fr), 0  # indici: 3 cifre = migliaia
        return None                              # px: "4.050" ambiguo
    return float(ip + "." + fr), len(fr)

def fmt(raw, kind, unit=""):
    """Valore grezzo (str o numero) -> stringa formattata, 'N/D' se mancante."""
    if raw is None or raw == "N/D" or raw == "": return "N/D"
    if isinstance(raw, (int, float)):
        r = repr(raw)   # conserva la precisione della fonte (es. ECB 0.83559)
        if isinstance(raw, int): dec = _DEFAULT_DEC[kind] if kind in ("yield", "fx") else 0
        else: dec = len(r.split(".")[1]) if "." in r and "e" not in r else _DEFAULT_DEC[kind]
        out = _it(float(raw), dec)
        if kind == "delta" and raw > 0: out = "+" + out
        return out + unit
    s = str(raw).strip()
    toks = list(_TOK.finditer(s))
    if not toks: return s
    parsed = [_parse_tok(m.group(), kind) for m in toks]
    if any(p is None for p in parsed):
        QUALITY.append(f"Formato numerico ambiguo '{s}' ({kind}): lasciato invariato, verificare.")
        return s
    for m, (val, dec) in reversed(list(zip(toks, parsed))):
        s = s[:m.start()] + _it(val, dec) + s[m.end():]
    if kind == "delta" and s[0].isdigit() and parsed[0][0] != 0: s = "+" + s
    if unit and not s.endswith(unit.strip()): s += unit
    return s

def num_val(raw, kind):
    """Valore numerico (float) da un campo grezzo, None se mancante/ambiguo."""
    if isinstance(raw, (int, float)): return float(raw)
    m = _TOK.search(str(raw or ""))
    p = _parse_tok(m.group(), kind) if m else None
    return p[0] if p else None

def v(d, k, kind=None, unit=""):
    val = d.get(k)
    if val is None or val == "N/D": return "N/D"
    return fmt(val, kind, unit) if kind else str(val)

def hdr_footer(canvas, doc):
    w, h = A4
    canvas.saveState()
    canvas.setFillColor(NAVY); canvas.rect(0, h-1.5*cm, w, 1.5*cm, fill=1, stroke=0)
    canvas.setFillColor(WHITE); canvas.setFont("Helvetica-Bold", 10)
    canvas.drawString(1.5*cm, h-1.0*cm, "FINANCIAL DAILY REPORT  di Ettore Turchet")
    canvas.setFont("Helvetica", 8)
    canvas.drawRightString(w-1.5*cm, h-1.0*cm, f"Chiusura: {DATE_CHIUSURA}  |  Report: {DATE_REPORT}")
    canvas.setStrokeColor(GOLD); canvas.setLineWidth(1.5)
    canvas.line(1.5*cm, h-1.55*cm, w-1.5*cm, h-1.55*cm)
    canvas.setFont("Helvetica", 7); canvas.setFillColor(GREY)
    canvas.drawString(1.5*cm, 0.7*cm, "Report finanziario a uso interno - dati da fonti pubbliche T1/T2")
    canvas.drawRightString(w-1.5*cm, 0.7*cm, f"Pag. {doc.page}")
    canvas.restoreState()

def sec(title, num):
    hr = HRFlowable(width="100%", thickness=1.5, color=GOLD, spaceAfter=4)
    hr._sec_start = True   # marcatore: inizio sezione, usato da keep_sections()
    return [hr,
            Paragraph(f"<b>{num} - {title}</b>", ST), Spacer(1, 4)]

def tbl(rows, widths, hdr=None, num_cols=()):
    """num_cols: indici delle colonne numeriche, allineate a destra."""
    tbl_rows = []
    if hdr: tbl_rows.append([Paragraph(escape(str(c)), SWR if j in num_cols else SW)
                             for j, c in enumerate(hdr)])
    for row in rows:
        tbl_rows.append([Paragraph(escape(c), SBR if j in num_cols else SB)
                         if isinstance(c, str) else c for j, c in enumerate(row)])
    sty = [("BACKGROUND",(0,0),(-1,0),NAVY) if hdr else ("BACKGROUND",(0,0),(-1,-1),WHITE),
           ("ROWBACKGROUNDS",(0,1 if hdr else 0),(-1,-1),[WHITE,LGREY]),
           ("GRID",(0,0),(-1,-1),0.3,HexColor("#CCCCCC")),
           ("TOPPADDING",(0,0),(-1,-1),4), ("BOTTOMPADDING",(0,0),(-1,-1),4),
           ("LEFTPADDING",(0,0),(-1,-1),6), ("RIGHTPADDING",(0,0),(-1,-1),6),
           ("WORDWRAP",(0,0),(-1,-1),"LTR")]
    return Table(tbl_rows, colWidths=widths, style=TableStyle(sty), repeatRows=1 if hdr else 0)

def keep_sections(flows):
    """Raggruppa ogni sezione (titolo + tabella + note) in un KeepTogether:
    niente titoli orfani a fondo pagina."""
    out, cur = [], []
    for fl in flows:
        if getattr(fl, "_sec_start", False) and cur:
            out.append(KeepTogether(cur)); cur = []
        cur.append(fl)
    if cur: out.append(KeepTogether(cur))
    return out

# Spread BTP-Bund in bp, calcolato dai due rendimenti se non fornito.
if bonds.get("SPREAD_BTP_BUND") in (None, "", "N/D"):
    _btp, _bund = num_val(bonds.get("BTP_10Y"), "yield"), num_val(bonds.get("BUND_10Y"), "yield")
    if _btp is not None and _bund is not None:
        bonds["SPREAD_BTP_BUND"] = round((_btp - _bund) * 100)
        bonds.setdefault("_src", {})["SPREAD_BTP_BUND"] = ["calcolato BTP-Bund", "—"]

# ---------------------------------------------------------------------------
# Fonte e tier dal JSON: categoria["_src"][chiave] = [fonte, tier], altrimenti
# categoria["_source"]/["_tier"]. Nessuna fonte dichiarata -> "N/D" (mai inventata).
# ---------------------------------------------------------------------------
NO_SRC = []

def src(d, k):
    s = (d.get("_src") or {}).get(k)
    if isinstance(s, dict): s = [s.get("fonte"), s.get("tier")]
    if s and s[0]: return str(s[0]), str(s[1] if len(s) > 1 and s[1] else "N/D")
    if d.get("_source"): return str(d["_source"]), str(d.get("_tier") or "N/D")
    return "N/D", "N/D"

def row(label, d, k, kind, unit="", delta=None):
    """[etichetta, valore, delta, fonte, tier]; annota i valori senza fonte."""
    val = v(d, k, kind, unit)
    fonte, tier = src(d, k)
    if val != "N/D" and fonte == "N/D": NO_SRC.append(k)
    return [label, val, v(d, delta, "delta") if delta else "N/D", fonte, tier]

# Agenda: solo eventi dalla data del report in poi (calendario BCE/FOMC da fetch_market_data.py).
try: REPORT_DAY = date.fromisoformat(DATE_STR)
except ValueError: REPORT_DAY = date.today()

def _day(e):
    try: return date.fromisoformat(str(e.get("data")))
    except ValueError: return None

agenda = sorted((e for e in mkt.get("agenda", []) if _day(e) and _day(e) >= REPORT_DAY), key=_day)
if not agenda:
    QUALITY.append("Agenda senza eventi futuri: aggiornare CB_CALENDAR in fetch_market_data.py.")

def next_meetings(evento, n=3):
    """Prossime riunioni con decisione; '*' = SEP/dot plot."""
    ms = [e for e in agenda if e.get("evento") == evento and e.get("decisione", True)][:n]
    if not ms: QUALITY.append(f"Nessuna riunione {evento} futura nel calendario.")
    return ", ".join(e["giorni"] + ("*" if "SEP" in e.get("nota", "") else "") for e in ms) or "N/D"

story = []

story += sec("PIAZZA AFFARI", "01")
story.append(tbl([
    row("FTSE MIB", idx, "FTSE_MIB", "idx", delta="FTSE_MIB_DELTA"),
    row("DAX", idx, "DAX", "idx", delta="DAX_DELTA"),
    row("CAC 40", idx, "CAC40", "idx", delta="CAC40_DELTA"),
    row("EuroStoxx50", idx, "EUROSTOXX50", "idx", delta="EUROSTOXX50_DELTA"),
    row("S&P 500", idx, "SP500", "idx", delta="SP500_DELTA"),
    row("Nasdaq", idx, "NASDAQ", "idx", delta="NASDAQ_DELTA"),
    row("Dow Jones", idx, "DJI", "idx", delta="DJI_DELTA"),
], [5*cm,3*cm,3*cm,4.5*cm,1.5*cm], hdr=["Indice","Chiusura","Delta%","Fonte","Tier"], num_cols=(1,2)))
story.append(Spacer(1,8))

story += sec("OBBLIGAZIONARIO & SPREAD", "02")
story.append(tbl([
    row("BTP 10Y", bonds, "BTP_10Y", "yield", "%"),
    row("Bund 10Y", bonds, "BUND_10Y", "yield", "%"),
    row("Spread BTP-Bund", bonds, "SPREAD_BTP_BUND", "bp", " bp"),
    row("OAT 10Y", bonds, "OAT_10Y", "yield", "%"),
    row("UST 2Y", bonds, "UST_2Y", "yield", "%"),
    row("UST 10Y", bonds, "UST_10Y", "yield", "%"),
    row("UST 30Y", bonds, "UST_30Y", "yield", "%"),
    row("CDS Italia 5Y", bonds, "CDS_ITALIA_5Y", "bp", " bp"),
], [4.5*cm,3*cm,2.5*cm,4*cm,2.5*cm], hdr=["Strumento","Rendimento","Delta","Fonte","Tier"], num_cols=(1,2)))
story.append(Spacer(1,8))

story += sec("FOREX", "03")
story.append(tbl([
    row("EUR/USD", forex, "EUR_USD", "fx"),
    row("EUR/JPY", forex, "EUR_JPY", "fx"),
    row("EUR/GBP", forex, "EUR_GBP", "fx"),
    row("EUR/CHF", forex, "EUR_CHF", "fx"),
    row("USD/JPY", forex, "USD_JPY", "fx"),
], [3.5*cm,3*cm,2.5*cm,5.5*cm,2*cm], hdr=["Cross","Tasso","Delta%","Fonte","Tier"], num_cols=(1,2)))
story.append(Paragraph(f"Riferimento ECB: {v(forex,'ECB_DATE')}", SS))
story.append(Spacer(1,8))

story += sec("ENERGIA - DRIVER DOMINANTE", "04")
story.append(tbl([
    row("Brent", comm, "BRENT", "px", delta="BRENT_DELTA"),
    row("WTI", comm, "WTI", "px", delta="WTI_DELTA"),
    row("Natural Gas", comm, "NAT_GAS", "px", delta="NAT_GAS_DELTA"),
    row("Gold", comm, "GOLD", "px", delta="GOLD_DELTA"),
    row("Silver", comm, "SILVER", "px", delta="SILVER_DELTA"),
], [4*cm,3*cm,3*cm,4*cm,2*cm], hdr=["Commodity","Prezzo","Delta%","Fonte","Tier"], num_cols=(1,2)))
story.append(Spacer(1,8))

story += sec("MACRO & INFLAZIONE", "05")
_pil = lambda area, k: f"PIL {area} {macro.get(k) or '(periodo N/D)'}"
story.append(tbl([[r[0], r[1], r[3], r[4]] for r in (
    row("CPI USA (YoY)", macro, "CPI_USA", "pct"),
    row("Core CPI USA", macro, "CPI_CORE", "pct"),
    row("PPI USA (YoY)", macro, "PPI_USA", "pct"),
    row("HICP Eurozona", macro, "HICP_EZ", "pct"),
    row("CPI Italia", macro, "CPI_ITA", "pct"),
    row(_pil("USA", "PIL_USA_PERIODO"), macro, "PIL_USA_Q1", "pct"),
    row(_pil("EZ", "PIL_EZ_PERIODO"), macro, "PIL_EZ_Q1", "pct"),
)], [5*cm,4*cm,5*cm,2.5*cm], hdr=["Indicatore","Valore","Fonte","Tier"], num_cols=(1,)))
story.append(Spacer(1,8))

story += sec("BANCHE CENTRALI", "06")
_fed, _bce = row("Fed", macro, "FED_RATE", "pct"), row("BCE", macro, "BCE_RATE", "pct")
story.append(tbl([
    [_fed[0], _fed[1], v(macro,"FED_BIAS"), next_meetings("FOMC"), _fed[3], _fed[4]],
    [_bce[0], _bce[1], v(macro,"BCE_BIAS"), next_meetings("BCE"), _bce[3], _bce[4]],
], [2*cm,2.5*cm,2*cm,6*cm,2.5*cm,1.5*cm], hdr=["Banca","Tasso","Bias","Prossime riunioni","Fonte","Tier"], num_cols=(1,)))
story.append(Paragraph("* = riunione con SEP e dot plot. Date: calendari ufficiali Fed.gov / ECB (T1).", SS))
story.append(Spacer(1,8))

story += sec("CREDITO & VOLATILITA'", "07")
story.append(tbl([
    row("VIX", vol, "VIX", "pct"),
    ["iTraxx Europe","N/D","N/D","IHS Markit","T1 - abbonamento"],
    row("CDS Italia 5Y", bonds, "CDS_ITALIA_5Y", "bp", " bp"),
], [4*cm,3*cm,3*cm,3.5*cm,4*cm], hdr=["Indicatore","Livello","Delta","Fonte","Tier"], num_cols=(1,2)))
story.append(Paragraph("iTraxx: N/D - abbonamento IHS Markit richiesto.", SS))
story.append(Spacer(1,8))

story += sec("GEOPOLITICA", "08")
story.append(Paragraph("Driver: crisi Hormuz (Iran). ANSA headlines:", SB))
story.append(Spacer(1,4))
for hl in (headlines[:5] if headlines else ["N/D - fetch ANSA fallito"]):
    story.append(Paragraph(f"- {hl}", SS))
story.append(Spacer(1,8))

story += sec("STRESS-TEST - SCENARI A/B/C", "09")
bf = num_val(comm.get("BRENT"), "px")
ta = f"<${_it(bf*0.87, 1)}" if bf else "N/D"; tc = ">$140"
story.append(tbl([
    ["A - De-escalation Hormuz","40%",ta,"Brent -13% max in 30gg"],
    ["B - Stallo / status quo","50%","Laterale","Brent range +-5%"],
    ["C - Escalation (new shock)","10%",tc,"Trigger: attacco Saudi/UAE"],
    ["Black Swan","N/A","N/D","Escluso dalla somma per costruzione"],
], [5*cm,2*cm,3*cm,6.5*cm], hdr=["Scenario","Prob.","Target Brent","Condizione"], num_cols=(1,)))
story.append(Paragraph("Stima qualitativa esperta. Non modello quantitativo formale. Somma=100% per costruzione.", SS))
story.append(Spacer(1,8))

story += sec("AGENDA MACRO", "10")
story.append(tbl([[e.get("giorni") or e["data"], e.get("evento", "N/D"), e.get("area", "N/D"),
                   e.get("nota") or "—", f"{e.get('fonte', 'N/D')} {e.get('tier', '')}".strip()]
                  for e in agenda[:8]] or [["N/D", "Agenda non disponibile", "—", "—", "N/D"]],
    [3.2*cm,2.5*cm,1.5*cm,6.3*cm,3*cm], hdr=["Data","Evento","Area","Nota","Fonte"]))

if NO_SRC:
    QUALITY.append("Fonte non dichiarata nel JSON per: " + ", ".join(dict.fromkeys(NO_SRC))
                   + ". Fonte/Tier = N/D.")

errors = list(errors) + QUALITY
if errors:
    story.append(Spacer(1,12))
    story.append(HRFlowable(width="100%",thickness=0.5,color=AMBER))
    story.append(Paragraph("<b>NOTE QUALITA' DATI</b>", ps("nb",fontName="Helvetica-Bold",fontSize=8.5,textColor=NAVY,leading=12)))
    for err in errors:
        story.append(Paragraph(f"WARNING: {err}", SS))

_pdf = os.path.join(WORK_DIR, f"financial_daily_report_{DATE_STR}.pdf")
doc = SimpleDocTemplate(_pdf, pagesize=A4,
    leftMargin=1.5*cm, rightMargin=1.5*cm, topMargin=2.0*cm, bottomMargin=1.8*cm)
doc.build(keep_sections(story), onFirstPage=hdr_footer, onLaterPages=hdr_footer)
print(f"OK PDF: {_pdf}")
copy_out(_pdf)
