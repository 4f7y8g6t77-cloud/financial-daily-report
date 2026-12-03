#!/usr/bin/env python3
"""
report_full_pipeline.py - PDF Report Finanziario v3.3
Input:  {FDR_WORKDIR}/market_data.json        (default /home/claude)
Output: {FDR_WORKDIR}/financial_daily_report_{DATE_STR}.pdf
        {FDR_OUTDIR}/financial_daily_report_{DATE_STR}.pdf (default /mnt/user-data/outputs)

v3.3: §00 sintesi esecutiva, box COMMENTO per §01-§08, barre AMBER, colonne
delta colorate. Le sezioni vengono da market_data.json["report"] (Layer 2);
senza quel blocco il PDF usa le tabelle base costruite dai campi grezzi.
"""
import json, os, re
from xml.sax.saxutils import escape
from reportlab.lib.colors import HexColor
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (HRFlowable, KeepTogether, Paragraph,
                                 SimpleDocTemplate, Spacer, Table, TableStyle)

WORKDIR = os.environ.get("FDR_WORKDIR", "/home/claude")
OUTDIR  = os.environ.get("FDR_OUTDIR",  "/mnt/user-data/outputs")

WHITE     = HexColor("#FFFFFF"); NAVY   = HexColor("#0B2545")
GOLD      = HexColor("#C9A84C"); AMBER  = HexColor("#E07B00")
AMBER_BG  = HexColor("#FFF8E1"); GREEN  = HexColor("#1A8A4A")
RED       = HexColor("#C0392B"); LGREY  = HexColor("#F5F7FA")
GREY      = HexColor("#2C3E50"); BLIGHT = HexColor("#E8F4FD")
BLUE      = HexColor("#1565C0")

with open(os.path.join(WORKDIR, "market_data.json"), "r", encoding="utf-8") as f:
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

def keep_sections(flows, head=4):
    """Tiene unito l'inizio di ogni sezione (filetto, titolo e primo blocco):
    niente titoli orfani a fondo pagina, ma le sezioni lunghe possono
    continuare sulla pagina dopo invece di lasciare mezza pagina vuota."""
    out, i = [], 0
    while i < len(flows):
        if getattr(flows[i], "_sec_start", False):
            out.append(KeepTogether(flows[i:i+head])); i += head
        else:
            out.append(flows[i]); i += 1
    return out

# ---------------------------------------------------------------------------
# v3.3 - blocchi di testo: sintesi, commento di sezione, barra AMBER
# ---------------------------------------------------------------------------
SC = ps("c", fontName="Helvetica-Oblique", fontSize=7.5, textColor=GREY, leading=10)
SX = ps("x", fontName="Helvetica",         fontSize=9,   textColor=GREY, leading=13)

def _box(text, bg, border, style, prefix=""):
    p = Paragraph(f"<b>{prefix}</b>{escape(text)}" if prefix else escape(text), style)
    t = Table([[p]], colWidths=[18*cm])
    t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),bg),
                           ("BOX",(0,0),(-1,-1),0.8,border),
                           ("TOPPADDING",(0,0),(-1,-1),5), ("BOTTOMPADDING",(0,0),(-1,-1),5),
                           ("LEFTPADDING",(0,0),(-1,-1),7), ("RIGHTPADDING",(0,0),(-1,-1),7)]))
    return t

def comment_box(text): return _box(text, BLIGHT, BLUE, SC, "[COMMENTO] ")
def amber_bar(text):   return _box(text, AMBER_BG, AMBER, SC, "[AMBER] ")
def audit_box(text, ver="v1"): return _box(text, AMBER_BG, AMBER, SC, f"[AUDIT {ver}] ")

def cell(c):
    """Cella del JSON: stringa (gia' pronta) o {"v": valore, "k": kind, "u": unita'}."""
    if isinstance(c, dict):
        k = c.get("k")
        txt = fmt(c.get("v"), "bp" if k == "dbp" else k, c.get("u", "")) if k else str(c.get("v", "N/D"))
        n = num_val(c.get("v"), k or "pct") if c.get("v") not in (None, "N/D") else None
        if k == "dbp" and n == 0: return "0 bp"
        if k in ("delta", "dbp") and n is not None and n != 0:
            if k == "dbp": txt = ("+" if n > 0 else "") + _it(n, 0) + " bp"
            return Paragraph(escape(txt), SG if n > 0 else SR)
        return txt
    return "N/D" if c is None else str(c)

def section(sd):
    out = sec(sd["title"], sd["num"])
    for a in sd.get("amber", []): out += [amber_bar(a), Spacer(1, 4)]
    if sd.get("text"): out += [Paragraph(escape(sd["text"]), SB), Spacer(1, 4)]
    for b in sd.get("bullets", []): out.append(Paragraph("- " + escape(b), SS))
    if sd.get("rows"):
        nc = tuple(sd.get("num_cols", ()))
        rows = [[cell(c) for c in r] for r in sd["rows"]]
        out.append(tbl(rows, [w*cm for w in sd["widths"]], hdr=sd.get("hdr"), num_cols=nc))
    for n in sd.get("notes", []): out.append(Paragraph(escape(n), SS))
    if sd.get("comment"): out += [Spacer(1, 4), comment_box(sd["comment"])]
    out.append(Spacer(1, 8))
    return out

def legacy_sections():
    """Tabelle base dai campi grezzi (se manca il blocco report del Layer 2)."""
    D = lambda d, k, kind, u="": {"v": d.get(k), "k": kind, "u": u}
    return [
     {"num":"01","title":"PIAZZA AFFARI","hdr":["Indice","Chiusura","Delta%"],"widths":[6,4,4],"num_cols":[1,2],
      "rows":[[n, D(idx,k,"idx"), D(idx,k+"_DELTA","delta","%")] for n,k in
              [("FTSE MIB","FTSE_MIB"),("DAX","DAX"),("CAC 40","CAC40"),("EuroStoxx50","EUROSTOXX50"),
               ("S&P 500","SP500"),("Nasdaq","NASDAQ"),("Dow Jones","DJI")]]},
     {"num":"02","title":"OBBLIGAZIONARIO & SPREAD","hdr":["Strumento","Livello"],"widths":[6,4],"num_cols":[1],
      "rows":[[n, D(bonds,k,"yield","%")] for n,k in [("BTP 10Y","BTP_10Y"),("Bund 10Y","BUND_10Y"),
              ("UST 2Y","UST_2Y"),("UST 10Y","UST_10Y"),("UST 30Y","UST_30Y")]]},
     {"num":"03","title":"FOREX","hdr":["Cross","Tasso BCE"],"widths":[6,4],"num_cols":[1],
      "rows":[[n, D(forex,k,"fx")] for n,k in [("EUR/USD","EUR_USD"),("EUR/JPY","EUR_JPY"),
              ("EUR/GBP","EUR_GBP"),("EUR/CHF","EUR_CHF"),("USD/JPY","USD_JPY")]],
      "notes":[f"Riferimento BCE: {forex.get('ECB_DATE','N/D')}"]},
     {"num":"08","title":"GEOPOLITICA","bullets": headlines[:5] or ["N/D - fetch ANSA fallito"]},
    ]

rep = mkt.get("report") or {}
story = []
if rep.get("sintesi"):
    hr = HRFlowable(width="100%", thickness=1.5, color=GOLD, spaceAfter=4); hr._sec_start = True
    story += [hr, Paragraph("<b>00 - SINTESI ESECUTIVA</b>", ST), Spacer(1, 4),
              Paragraph(escape(rep["sintesi"]), SX), Spacer(1, 10)]
for sd in (rep.get("sections") or legacy_sections()):
    story += section(sd)
if rep.get("audit"):
    story += sec("AUDIT", "AU")
    for a in rep["audit"]: story.append(audit_box(a, rep.get("version", "v1")))

errors = list(errors) + list(rep.get("quality", [])) + QUALITY
if errors:
    story.append(Spacer(1,12))
    story.append(HRFlowable(width="100%",thickness=0.5,color=AMBER))
    story.append(Paragraph("<b>NOTE QUALITA' DATI</b>", ps("nb",fontName="Helvetica-Bold",fontSize=8.5,textColor=NAVY,leading=12)))
    for err in errors:
        story.append(Paragraph(f"WARNING: {escape(str(err))}", SS))

import shutil
os.makedirs(WORKDIR, exist_ok=True)
_pdf = os.path.join(WORKDIR, f"financial_daily_report_{DATE_STR}.pdf")
doc = SimpleDocTemplate(_pdf, pagesize=A4, title=f"Financial Daily Report {DATE_STR}",
    leftMargin=1.5*cm, rightMargin=1.5*cm, topMargin=2.0*cm, bottomMargin=1.8*cm)
doc.build(keep_sections(story), onFirstPage=hdr_footer, onLaterPages=hdr_footer)
print(f"OK PDF: {_pdf}")
if OUTDIR and os.path.abspath(OUTDIR) != os.path.abspath(WORKDIR):
    os.makedirs(OUTDIR, exist_ok=True)
    _out = os.path.join(OUTDIR, os.path.basename(_pdf))
    shutil.copy2(_pdf, _out)
    print(f"OK PDF: {_out}")
