#!/usr/bin/env python3
"""Build the World News Dashboard PDF (A4) from a JSON file.

Usage: python3 build_pdf.py <input.json> <output.pdf>

Schema: see ../SKILL.md ("JSON schema"). The script validates the input and
exits non-zero with a readable message instead of producing a broken PDF.
"""
import json
import sys
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Frame, FrameBreak,
                                KeepTogether, PageTemplate, Paragraph, Spacer,
                                Table, TableStyle)

NAVY = HexColor("#0B2545"); GOLD = HexColor("#C9A84C"); GREY = HexColor("#2C3E50")
MID = HexColor("#6B7A8C"); LGREY = HexColor("#F5F7FA"); LINE = HexColor("#D5DBE3")
STATUS_COLORS = {"FATTO": HexColor("#1A8A4A"), "CLAIM": HexColor("#E07B00"),
                 "NARRATIVA": HexColor("#8E44AD")}
STATUSES = set(STATUS_COLORS)

# Helvetica (built-in) drops Latin Extended glyphs such as ć, č, ł, ş: register a TTF.
FONT, FONT_B, FONT_I = "Helvetica", "Helvetica-Bold", "Helvetica-Oblique"
try:
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    _dir = "/usr/share/fonts/truetype/liberation/"
    for name, f in (("LS", "Regular"), ("LS-B", "Bold"), ("LS-I", "Italic")):
        pdfmetrics.registerFont(TTFont(name, f"{_dir}LiberationSans-{f}.ttf"))
    from reportlab.lib.fonts import addMapping
    addMapping("LS", 0, 0, "LS"); addMapping("LS", 1, 0, "LS-B"); addMapping("LS", 0, 1, "LS-I")
    FONT, FONT_B, FONT_I = "LS", "LS-B", "LS-I"
except Exception as e:  # noqa: BLE001
    print(f"build_pdf: Liberation Sans non trovato ({e}); uso Helvetica, alcuni caratteri "
          "est-europei potrebbero mancare", file=sys.stderr)

W, H = A4
MARGIN = 12 * mm
HEADER_H = 22 * mm
GUTTER = 6 * mm


def ps(name, **kw):
    base = dict(fontName=FONT, fontSize=8, leading=10.5, textColor=GREY)
    base.update(kw)
    return ParagraphStyle(name, **base)


S_BLUF = ps("bluf", fontSize=8.6, leading=11.5)
S_SEC = ps("sec", fontName=FONT_B, fontSize=10, leading=13, textColor=NAVY,
           spaceBefore=4, spaceAfter=2)
S_TITLE = ps("title", fontName=FONT_B, fontSize=8.4, leading=10.5, textColor=NAVY)
S_TOPT = ps("topt", fontName=FONT_B, fontSize=9.4, leading=11.8, textColor=NAVY)
S_BODY = ps("body")
S_META = ps("meta", fontSize=6.6, leading=8.4, textColor=MID)
S_IMP = ps("imp", fontName=FONT_I, fontSize=7.6, leading=9.8)


def t(s):
    """Escape user text for reportlab mini-HTML."""
    return escape(str(s or "").strip())


def fail(msg):
    sys.exit(f"build_pdf: input non valido: {msg}")


def validate(d):
    for key in ("date", "window", "bluf", "top", "sections"):
        if key not in d:
            fail(f"manca il campo '{key}'")
    if not 1 <= len(d["bluf"]) <= 4:
        fail("'bluf' deve avere 1-4 righe")
    if not 1 <= len(d["top"]) <= 3:
        fail("'top' deve avere 1-3 notizie")
    stories = list(d["top"]) + [s for sec in d["sections"] for s in sec.get("stories", [])]
    for i, s in enumerate(stories):
        for key in ("title", "summary", "status", "sources", "event_date"):
            if not s.get(key):
                fail(f"notizia {i} ('{s.get('title', '?')}'): manca '{key}'")
        if s["status"] not in STATUSES:
            fail(f"notizia '{s['title']}': status '{s['status']}' non in {sorted(STATUSES)}")
        if s["status"] == "FATTO" and len(s["sources"]) < 2:
            fail(f"notizia '{s['title']}': FATTO richiede >=2 fonti indipendenti")


def meta_line(s):
    col = STATUS_COLORS[s["status"]].hexval()[2:]
    parts = [f'<font color="#{col}"><b>{s["status"]}</b></font>', t(s["event_date"])]
    if s.get("region"):
        parts.append(t(s["region"]))
    parts.append(" · ".join(t(x) for x in s["sources"]))
    return " | ".join(parts)


def story_block(s, top=False):
    items = [Paragraph(t(s["title"]), S_TOPT if top else S_TITLE),
             Paragraph(meta_line(s), S_META),
             Paragraph(t(s["summary"]), S_BODY)]
    if s.get("impact"):
        items.append(Paragraph("→ " + t(s["impact"]), S_IMP))
    items.append(Spacer(1, 4))
    return items if top else KeepTogether(items)


def header(canvas, doc, d):
    canvas.saveState()
    canvas.setFillColor(NAVY)
    canvas.rect(0, H - HEADER_H, W, HEADER_H, stroke=0, fill=1)
    canvas.setFillColor(GOLD)
    canvas.rect(0, H - HEADER_H - 1.2, W, 1.2, stroke=0, fill=1)
    canvas.setFillColor(HexColor("#FFFFFF"))
    canvas.setFont(FONT_B, 15)
    canvas.drawString(MARGIN, H - 11 * mm, "WORLD NEWS DASHBOARD")
    canvas.setFont(FONT, 8)
    canvas.drawString(MARGIN, H - 17 * mm, f"Finestra: {d['window']}")
    canvas.setFont(FONT_B, 11)
    canvas.drawRightString(W - MARGIN, H - 11 * mm, d.get("date_label", d["date"]))
    canvas.setFont(FONT, 7)
    if d.get("generated_at"):
        canvas.drawRightString(W - MARGIN, H - 17 * mm, f"Generato {d['generated_at']}")
    canvas.setFillColor(MID)
    canvas.setFont(FONT, 6.5)
    canvas.drawString(MARGIN, 7 * mm, "FATTO = >=2 fonti indipendenti · CLAIM = dichiarazione/fonte singola · "
                      "NARRATIVA = interpretazione")
    canvas.drawRightString(W - MARGIN, 7 * mm, f"p. {doc.page}")
    canvas.restoreState()


def build(d, out):
    doc = BaseDocTemplate(out, pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN,
                          topMargin=MARGIN, bottomMargin=12 * mm,
                          title=f"World News Dashboard {d['date']}")
    col_w = (W - 2 * MARGIN - GUTTER) / 2
    full_w = W - 2 * MARGIN
    story = []
    bluf = "<br/>".join(f"<b>{i + 1}.</b> {t(x)}" for i, x in enumerate(d["bluf"]))
    box = Table([[Paragraph("<b>BLUF</b>", ps("bl", fontName=FONT_B, textColor=GOLD,
                                               fontSize=9)), Paragraph(bluf, S_BLUF)]],
                colWidths=[14 * mm, full_w - 14 * mm])
    box.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), LGREY),
                             ("VALIGN", (0, 0), (-1, -1), "TOP"),
                             ("LINEBEFORE", (0, 0), (0, -1), 2.5, NAVY),
                             ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    story += [box, Spacer(1, 4), Paragraph("TOP DEL GIORNO", S_SEC)]
    tops = [story_block(s, top=True) for s in d["top"]]
    tcw = full_w / len(tops)
    top_tbl = Table([tops], colWidths=[tcw] * len(tops))
    top_tbl.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                 ("LINEAFTER", (0, 0), (-2, -1), 0.4, LINE),
                                 ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]))
    story += [top_tbl]
    top_h = sum(f.wrap(full_w, H)[1] for f in story) + 6 * mm
    body_top = H - HEADER_H - 4 * mm
    bottom = 12 * mm
    top_frame = Frame(MARGIN, body_top - top_h, full_w, top_h, id="top",
                      leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    cols_h1 = body_top - top_h - 3 * mm - bottom
    cols_h = body_top - bottom

    def cols(h, prefix):
        return [Frame(MARGIN, bottom, col_w, h, id=f"{prefix}L", leftPadding=0, rightPadding=0,
                      topPadding=0, bottomPadding=0),
                Frame(MARGIN + col_w + GUTTER, bottom, col_w, h, id=f"{prefix}R",
                      leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)]

    on_page = lambda c, dc: header(c, dc, d)  # noqa: E731
    doc.addPageTemplates([
        PageTemplate(id="first", frames=[top_frame] + cols(cols_h1, "p1"), onPage=on_page,
                     autoNextPageTemplate="rest"),
        PageTemplate(id="rest", frames=cols(cols_h, "pn"), onPage=on_page),
    ])

    story.append(FrameBreak())

    for sec in d["sections"]:
        if not sec.get("stories"):
            continue
        story += [CondPageBreak(30 * mm), Paragraph(t(sec["name"]).upper(), S_SEC)]
        story += [story_block(s) for s in sec["stories"]]

    if d.get("watch"):
        story += [CondPageBreak(30 * mm), Paragraph("DA SEGUIRE", S_SEC)]
        rows = [[Paragraph(f"<b>{t(w['when'])}</b>", S_BODY), Paragraph(t(w["what"]), S_BODY)]
                for w in d["watch"]]
        wt = Table(rows, colWidths=[22 * mm, col_w - 22 * mm])
        wt.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                                ("LINEBELOW", (0, 0), (-1, -1), 0.3, LINE),
                                ("LEFTPADDING", (0, 0), (-1, -1), 1)]))
        story.append(wt)

    if d.get("notes"):
        story += [Spacer(1, 4), Paragraph("NOTE QUALITÀ DATI", S_SEC)]
        story += [Paragraph("• " + t(n), S_META) for n in d["notes"]]

    doc.build(story)


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    with open(sys.argv[1], encoding="utf-8") as f:
        d = json.load(f)
    validate(d)
    build(d, sys.argv[2])
    print(f"OK {sys.argv[2]}")


if __name__ == "__main__":
    main()
