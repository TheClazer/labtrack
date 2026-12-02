"""Shared document model for the LabTrack reports.

Every report is written once as a list of blocks (heading, paragraph, table,
code, figure, ...) and rendered twice: to PDF with ReportLab and to an
editable .docx with python-docx. Two visual styles exist:
  "rl"   - the Arial / green style of the six ReportLab templates
  "word" - the Times New Roman, page-bordered style of the Final Report
Inline markup in text: **bold**, ~~italic~~, __underline__, `monospace`.
"""
from __future__ import annotations

import io
import json
import re
from pathlib import Path

import pymupdf
from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4, landscape, letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Flowable, Frame, KeepTogether, NextPageTemplate,
                                PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents

SRC = Path(__file__).resolve().parent
OUT = SRC.parent
DATA = json.loads((SRC / "data" / "db_snapshot.json").read_text(encoding="utf-8"))

TITLE = "LabTrack: Laboratory Equipment Failure and Repair Information System"
TEAM = [("1RV24IS044", "Harsha Nyamagouda"), ("1RV24IS050", "Ishan Aditya")]
COLLEGE = "RV College of Engineering\u00ae, Bengaluru \u2013 59"
DEPT = "Department of Information Science and Engineering"
COURSE = "DATABASE MANAGEMENT SYSTEMS (CD252IA)"

# ------------------------------------------------------------------ fonts
FONTS = r"C:\Windows\Fonts"
for name, f in [("Arial", "arial.ttf"), ("Arial-Bold", "arialbd.ttf"), ("Arial-Italic", "ariali.ttf"),
                ("Arial-BoldItalic", "arialbi.ttf"), ("Consolas", "consola.ttf"), ("Consolas-Bold", "consolab.ttf"),
                ("Times", "times.ttf"), ("Times-B", "timesbd.ttf"), ("Times-I", "timesi.ttf"), ("Times-BI", "timesbi.ttf")]:
    pdfmetrics.registerFont(TTFont(name, f"{FONTS}\\{f}"))
pdfmetrics.registerFontFamily("Arial", normal="Arial", bold="Arial-Bold", italic="Arial-Italic", boldItalic="Arial-BoldItalic")
pdfmetrics.registerFontFamily("Times", normal="Times", bold="Times-B", italic="Times-I", boldItalic="Times-BI")
pdfmetrics.registerFontFamily("Consolas", normal="Consolas", bold="Consolas-Bold", italic="Consolas", boldItalic="Consolas-Bold")

# ------------------------------------------------------------------ colours
GREEN = colors.HexColor("#1f4e3d")
GRID = colors.HexColor("#8fa89c")
HEAD = colors.HexColor("#e3eee8")
ALT = colors.HexColor("#f6faf8")
FOOT = colors.HexColor("#555555")
INK = colors.HexColor("#333333")
WGREY = colors.HexColor("#d9d9d9")   # Word table header
WCODE = colors.HexColor("#f2f2f2")   # Word code shading


def hexof(c) -> str:
    return c.hexval()[2:].upper()


# ------------------------------------------------------------------ inline markup
TOK = re.compile(r"(\*\*~~.+?~~\*\*|\*\*.+?\*\*|~~.+?~~|__(?!_).+?(?<!_)__|`.+?`)")


def esc(s) -> str:
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def runs(text: str):
    """-> list of (text, bold, italic, underline, mono)"""
    out = []
    for part in TOK.split(str(text)):
        if not part:
            continue
        if part.startswith("**~~") and part.endswith("~~**") and len(part) > 8:
            out.append((part[4:-4], True, True, False, False))
        elif part.startswith("**") and part.endswith("**") and len(part) > 4:
            out.append((part[2:-2], True, False, False, False))
        elif part.startswith("~~") and part.endswith("~~") and len(part) > 4:
            out.append((part[2:-2], False, True, False, False))
        elif part.startswith("__") and part.endswith("__") and len(part) > 4:
            out.append((part[2:-2], False, False, True, False))
        elif part.startswith("`") and part.endswith("`") and len(part) > 2:
            out.append((part[1:-1], False, False, False, True))
        else:
            out.append((part, False, False, False, False))
    return out


def rl_markup(text: str, mono_font="Consolas", mono_size=None) -> str:
    s = []
    for t, b, i, u, m in runs(text):
        t = esc(t)
        if b:
            t = f"<b>{t}</b>"
        if i:
            t = f"<i>{t}</i>"
        if u:
            t = f"<u>{t}</u>"
        if m:
            t = f'<font name="{mono_font}"{f" size={mono_size}" if mono_size else ""}>{t}</font>'
        s.append(t)
    return "".join(s)


def val(v) -> str:
    if v is None:
        return "NULL"
    if isinstance(v, float):
        return f"{v:g}" if abs(v) < 1e6 else f"{v:.2f}"
    return str(v)


# ------------------------------------------------------------------ canvas wrapper for diagrams
class Cv:
    """Top-left coordinate wrapper around a ReportLab canvas, for diagrams."""

    def __init__(self, c, h):
        self.c, self.h = c, h

    def Y(self, y):
        return self.h - y

    def font(self, name, size, color=INK):
        self.c.setFont(name, size)
        self.c.setFillColor(color)

    def text(self, x, y, s, name="Arial", size=7.2, color=INK, align="l"):
        self.font(name, size, color)
        f = {"l": self.c.drawString, "c": self.c.drawCentredString, "r": self.c.drawRightString}[align]
        f(x, self.Y(y), s)

    def lines(self, x, y, items, name="Arial", size=7.2, color=INK, align="c", lead=None):
        lead = lead or size * 1.25
        y0 = y - (len(items) - 1) * lead / 2 + size * 0.35
        for i, s in enumerate(items):
            self.text(x, y0 + i * lead, s, name, size, color, align)

    def rect(self, x, y, w, h, stroke=INK, fill=None, width=1.0, dash=None):
        c = self.c
        c.saveState()
        if stroke is not None:
            c.setStrokeColor(stroke)
        c.setLineWidth(width)
        if dash:
            c.setDash(*dash)
        if fill is not None:
            c.setFillColor(fill)
        c.rect(x, self.Y(y + h), w, h, stroke=1 if stroke is not None else 0, fill=1 if fill is not None else 0)
        c.restoreState()

    def circle(self, x, y, r, stroke=INK, fill=None, width=1.0):
        c = self.c
        c.saveState()
        c.setStrokeColor(stroke)
        c.setLineWidth(width)
        if fill is not None:
            c.setFillColor(fill)
        c.circle(x, self.Y(y), r, stroke=1, fill=1 if fill is not None else 0)
        c.restoreState()

    def ellipse(self, x, y, rx, ry, stroke=INK, fill=None, width=0.8, dash=None):
        c = self.c
        c.saveState()
        c.setStrokeColor(stroke)
        c.setLineWidth(width)
        if dash:
            c.setDash(*dash)
        if fill is not None:
            c.setFillColor(fill)
        c.ellipse(x - rx, self.Y(y - ry), x + rx, self.Y(y + ry), stroke=1, fill=1 if fill is not None else 0)
        c.restoreState()

    def line(self, x1, y1, x2, y2, color=INK, width=1.0, dash=None):
        c = self.c
        c.saveState()
        c.setStrokeColor(color)
        c.setLineWidth(width)
        if dash:
            c.setDash(*dash)
        c.line(x1, self.Y(y1), x2, self.Y(y2))
        c.restoreState()

    def poly(self, pts, color=INK, width=1.0, fill=None, close=False, dash=None):
        c = self.c
        c.saveState()
        c.setStrokeColor(color)
        c.setLineWidth(width)
        if dash:
            c.setDash(*dash)
        p = c.beginPath()
        p.moveTo(pts[0][0], self.Y(pts[0][1]))
        for x, y in pts[1:]:
            p.lineTo(x, self.Y(y))
        if close:
            p.close()
        if fill is not None:
            c.setFillColor(fill)
        c.drawPath(p, stroke=1, fill=1 if fill is not None else 0)
        c.restoreState()

    def head(self, x1, y1, x2, y2, color=INK, size=5.0):
        import math
        a = math.atan2(y2 - y1, x2 - x1)
        p1 = (x2 - size * math.cos(a) + size * 0.45 * math.sin(a), y2 - size * math.sin(a) - size * 0.45 * math.cos(a))
        p2 = (x2 - size * math.cos(a) - size * 0.45 * math.sin(a), y2 - size * math.sin(a) + size * 0.45 * math.cos(a))
        self.poly([(x2, y2), p1, p2], color=color, width=0.3, fill=color, close=True)

    def arrow(self, pts, color=INK, width=1.0, both=False, size=5.0, dash=None):
        self.poly(pts, color=color, width=width, dash=dash)
        self.head(*pts[-2], *pts[-1], color=color, size=size)
        if both:
            self.head(*pts[1], *pts[0], color=color, size=size)


class Diagram(Flowable):
    """A diagram drawn by fn(cv) in a W x H box, scaled to `scale` (or to fit)."""

    def __init__(self, fn, W, H, scale=None, rotate=False):
        super().__init__()
        self.fn, self.W, self.H, self.scale, self.rotate = fn, W, H, scale, rotate

    def wrap(self, aw, ah):
        w, h = (self.H, self.W) if self.rotate else (self.W, self.H)
        s = self.scale or min(1.0, aw / w, ah / h)
        self._s = s
        self.width, self.height = w * s, h * s
        return self.width, self.height

    def draw(self):
        c = self.canv
        c.saveState()
        c.scale(self._s, self._s)
        if self.rotate:
            c.translate(self.H, 0)
            c.rotate(90)
        self.fn(Cv(c, self.H))
        c.restoreState()


def diagram_png(fn, W, H, path: Path, dpi=220, rotate=False):
    buf = io.BytesIO()
    w, h = (H, W) if rotate else (W, H)
    c = rl_canvas.Canvas(buf, pagesize=(w, h))
    if rotate:
        c.translate(H, 0)
        c.rotate(90)
    fn(Cv(c, H))
    c.showPage()
    c.save()
    d = pymupdf.open(stream=buf.getvalue(), filetype="pdf")
    d[0].get_pixmap(dpi=dpi).save(str(path))
    return path


# ------------------------------------------------------------------ block model
class Doc:
    def __init__(self, base: str, footer: str, style="rl", orientation="portrait"):
        self.base, self.footer, self.style = base, footer, style
        self.blocks: list[tuple] = []
        self.first_orientation = orientation
        self.figdir = SRC / "figures"
        self.figdir.mkdir(exist_ok=True)
        self.nfig = 0

    def add(self, *b):
        self.blocks.append(b)

    # content helpers
    def header(self, doc_title):
        self.add("header", doc_title)

    def h(self, text, level=1, toc=True):
        self.add("h", text, level, toc)

    def p(self, text, **kw):
        self.add("p", text, kw)

    def bullets(self, items, **kw):
        self.add("bullets", items, kw)

    def table(self, rows, widths, **kw):
        self.add("table", rows, widths, kw)

    def code(self, text, **kw):
        self.add("code", text, kw)

    def fig(self, fn, W, H, caption=None, scale=None, rotate=False, docx_width=None, **kw):
        self.nfig += 1
        png = diagram_png(fn, W, H, self.figdir / f"{self.base}_fig{self.nfig}.png", rotate=rotate)
        self.add("fig", fn, W, H, caption, scale, rotate, png, docx_width, kw)

    def caption(self, text, **kw):
        self.add("caption", text, kw)

    def placeholder(self, caption, height=150, width=None):
        self.add("placeholder", caption, height, width)

    def shot(self, png, caption, frac=0.92):
        """A real app screenshot (PNG), scaled to a share of the frame width, with a caption."""
        self.add("shot", str(png), caption, frac)

    def pagebreak(self, orientation=None):
        self.add("pagebreak", orientation)

    def space(self, h):
        self.add("space", h)

    def qtitle(self, text):
        self.add("qtitle", text)

    def note(self, text):
        self.add("note", text)

    def raw(self, pdf_fn, docx_fn):
        self.add("raw", pdf_fn, docx_fn)

    def build(self):
        pdf = OUT / f"{self.base}.pdf"
        docx = OUT / f"{self.base}.docx"
        PdfRenderer(self).build(pdf)
        DocxRenderer(self).build(docx)
        return pdf, docx


# ------------------------------------------------------------------ styles
def rl_styles():
    S = {}
    S["body"] = ParagraphStyle("body", fontName="Arial", fontSize=8.6, leading=11.2, spaceAfter=1.5)
    S["h"] = ParagraphStyle("h", fontName="Arial-Bold", fontSize=10.6, leading=13, textColor=GREEN, spaceBefore=4.5, spaceAfter=2)
    S["h2"] = ParagraphStyle("h2", fontName="Arial-Bold", fontSize=9.2, leading=11.5, spaceBefore=3, spaceAfter=1.5)
    S["qtitle"] = ParagraphStyle("qt", fontName="Arial-Bold", fontSize=8.2, leading=10, spaceBefore=3, spaceAfter=1.5)
    S["cell"] = ParagraphStyle("cell", fontName="Arial", fontSize=7.4, leading=9.0)
    S["cellb"] = ParagraphStyle("cellb", parent=S["cell"], fontName="Arial-Bold")
    S["cellm"] = ParagraphStyle("cellm", fontName="Consolas", fontSize=7.0, leading=9.0)
    S["code"] = ParagraphStyle("code", fontName="Consolas", fontSize=6.3, leading=7.5, leftIndent=2)
    S["caption"] = ParagraphStyle("cap", fontName="Arial-Italic", fontSize=8.4, leading=10.2, alignment=TA_CENTER, spaceBefore=3, spaceAfter=4)
    S["capb"] = ParagraphStyle("capb", fontName="Arial-Bold", fontSize=8.4, leading=10.2, spaceBefore=3, spaceAfter=3)
    S["note"] = ParagraphStyle("note", fontName="Arial-Italic", fontSize=7.4, leading=9, spaceAfter=2)
    S["bullet"] = ParagraphStyle("bul", parent=S["body"], leftIndent=9, bulletIndent=1, spaceAfter=0.5)
    return S


def word_styles():
    S = {}
    S["body"] = ParagraphStyle("wbody", fontName="Times", fontSize=12, leading=15.9, alignment=TA_JUSTIFY, spaceAfter=6)
    S["h"] = ParagraphStyle("wh", fontName="Times-B", fontSize=14, leading=17, spaceBefore=8, spaceAfter=4)
    S["h2"] = ParagraphStyle("wh2", fontName="Times-B", fontSize=13, leading=16, spaceBefore=6, spaceAfter=3)
    S["h3"] = ParagraphStyle("wh3", fontName="Times-B", fontSize=12, leading=15, spaceBefore=6, spaceAfter=3)
    S["chapter"] = ParagraphStyle("wch", fontName="Times-B", fontSize=14, leading=18, alignment=TA_CENTER)
    S["qtitle"] = ParagraphStyle("wqt", fontName="Times-B", fontSize=12, leading=15, spaceBefore=6, spaceAfter=3)
    S["cell"] = ParagraphStyle("wcell", fontName="Times", fontSize=11, leading=13.2)
    S["cellb"] = ParagraphStyle("wcellb", parent=S["cell"], fontName="Times-B")
    S["cellm"] = ParagraphStyle("wcellm", parent=S["cell"])
    S["code"] = ParagraphStyle("wcode", fontName="Times", fontSize=10.5, leading=13.2)
    S["caption"] = ParagraphStyle("wcap", fontName="Times-I", fontSize=12, leading=15, alignment=TA_CENTER, spaceBefore=4, spaceAfter=8)
    S["capb"] = S["caption"]
    S["note"] = ParagraphStyle("wnote", fontName="Times-I", fontSize=12, leading=15, spaceBefore=2, spaceAfter=6)
    S["bullet"] = ParagraphStyle("wbul", parent=S["body"], leftIndent=36, bulletIndent=18, spaceAfter=3)
    return S


# ------------------------------------------------------------------ PDF renderer
class TocDoc(BaseDocTemplate):
    def __init__(self, *a, front_pages=0, **kw):
        super().__init__(*a, **kw)
        self.front_pages = front_pages
        self.toc_pages = {}
        self.toc_list = []

    def beforeDocument(self):
        self.toc_pages = {}
        self.toc_list = []

    def afterFlowable(self, f):
        e = getattr(f, "_toc", None)
        if e:
            level, text = e
            n = self.page - self.front_pages
            self.notify("TOCEntry", (level, text, n))
            self.toc_pages[text] = n
            self.toc_list.append((level, text, n))


class PdfRenderer:
    def __init__(self, doc: Doc):
        self.d = doc
        self.word = doc.style == "word"
        self.S = word_styles() if self.word else rl_styles()

    # page furniture
    def _footer(self, c, d):
        c.saveState()
        if self.word:
            w, h = c._pagesize
            # composite page border like the Word template (thick outer, thin inner)
            c.setStrokeColor(colors.black)
            c.setLineWidth(3.0)
            c.rect(26, 26, w - 52, h - 52)
            c.setStrokeColor(colors.HexColor("#262626"))
            c.setLineWidth(0.7)
            c.rect(30, 30, w - 60, h - 60)
            n = c.getPageNumber() - getattr(d, "front_pages", 0)
            if n >= 1:
                c.setFont("Times", 12)
                c.setFillColor(colors.black)
                c.drawCentredString(w / 2, 45, str(n))
        else:
            w, h = c._pagesize
            lm = 45.4 if w < h else 34.0
            c.setFont("Arial", 7)
            c.setFillColor(FOOT)
            c.drawString(lm, 21.5, self.d.footer)
            c.drawRightString(w - lm, 21.5, f"Page {c.getPageNumber()}")
        c.restoreState()

    def templates(self):
        if self.word:
            ps = letter
            fr = Frame(72, 72, ps[0] - 144, ps[1] - 72 - 64, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="f")
            return [PageTemplate("portrait", [fr], onPage=self._footer, pagesize=ps)]
        P = A4
        L = landscape(A4)
        fp = Frame(45.4, 34, P[0] - 90.8, P[1] - 34 - 30, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="p")
        fl = Frame(34, 34, L[0] - 68, L[1] - 34 - 26, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="l")
        return [PageTemplate("portrait", [fp], onPage=self._footer, pagesize=P),
                PageTemplate("landscape", [fl], onPage=self._footer, pagesize=L)]

    def frame_width(self, orient):
        if self.word:
            return letter[0] - 144
        return (A4[0] - 90.8) if orient == "portrait" else (landscape(A4)[0] - 68)

    # flowables
    def header_flow(self, title, orient):
        S = self.S
        fw = self.frame_width(orient)
        c1 = ParagraphStyle("c1", fontName="Arial-Bold", fontSize=11, leading=13, alignment=TA_CENTER)
        c2 = ParagraphStyle("c2", fontName="Arial-Bold", fontSize=9.5, leading=12, alignment=TA_CENTER)
        c3 = ParagraphStyle("c3", fontName="Arial-Bold", fontSize=13, leading=16, alignment=TA_CENTER, textColor=GREEN, spaceBefore=1)
        tst = ParagraphStyle("t", fontName="Arial", fontSize=9.2, leading=11.5)
        team = "<br/>".join(f"{u}&nbsp;&nbsp;&nbsp;{n}" for u, n in TEAM)
        t = Table([[Paragraph(f"<b>TITLE:</b> {esc(TITLE)}", tst), ""],
                   [Paragraph("<b>TEAM</b>", tst), Paragraph(team, tst)]],
                  colWidths=[56.7, fw - 5.6 - 56.7])
        t.setStyle(TableStyle([("SPAN", (0, 0), (1, 0)), ("BOX", (0, 0), (-1, -1), 0.6, GREEN),
                               ("LINEBELOW", (0, 0), (-1, 0), 0.4, GRID), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                               ("LEFTPADDING", (0, 0), (-1, -1), 6), ("TOPPADDING", (0, 0), (-1, -1), 3),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
        return [Spacer(1, 2), Paragraph(esc(COLLEGE), c1), Paragraph(esc(DEPT), c2), Paragraph(esc(COURSE), c2),
                Paragraph(esc(title), c3), Spacer(1, 2), t, Spacer(1, 6)]

    def table_flow(self, rows, widths, kw, orient):
        S = self.S
        fw = kw.get("width") or self.frame_width(orient)
        tot = sum(widths)
        cw = [fw * w / tot for w in widths]
        mono = set(kw.get("mono", []))
        first_bold = kw.get("first_bold", True)
        header = kw.get("header", True)
        fs = kw.get("size")
        data = []
        for ri, r in enumerate(rows):
            line = []
            for ci, cell in enumerate(r):
                if isinstance(cell, Flowable):
                    line.append(cell)
                    continue
                txt = val(cell) if not isinstance(cell, str) else cell
                if header and ri == 0:
                    st = S["cellb"]
                elif ci in mono:
                    st = S["cellm"]
                elif first_bold and ci == 0:
                    st = S["cellb"]
                else:
                    st = S["cell"]
                if fs:
                    st = ParagraphStyle("x", parent=st, fontSize=fs, leading=fs * 1.22)
                line.append(Paragraph(rl_markup(txt, mono_size=None), st))
            data.append(line)
        t = Table(data, colWidths=cw, repeatRows=1 if header else 0, hAlign=kw.get("align", "LEFT"))
        if self.word:
            st = [("GRID", (0, 0), (-1, -1), 0.5, colors.black), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                  ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                  ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
            if header:
                st.append(("BACKGROUND", (0, 0), (-1, 0), WGREY))
        else:
            st = [("GRID", (0, 0), (-1, -1), 0.4, GRID), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                  ("LEFTPADDING", (0, 0), (-1, -1), 2.6), ("RIGHTPADDING", (0, 0), (-1, -1), 2.6),
                  ("TOPPADDING", (0, 0), (-1, -1), 1.2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.4)]
            if header:
                st.append(("BACKGROUND", (0, 0), (-1, 0), HEAD))
            start = 1 if header else 0
            for i in range(start, len(rows)):
                if (i - start) % 2 == 1:
                    st.append(("BACKGROUND", (0, i), (-1, i), ALT))
        st += kw.get("extra_style", [])
        t.setStyle(TableStyle(st))
        return t

    def code_flow(self, text, kw):
        st = self.S["code"]
        lines = text.rstrip("\n").split("\n")
        paras = [Paragraph(esc(ln).replace(" ", "&nbsp;") or "&nbsp;", st) for ln in lines]
        if self.word:
            t = Table([[p] for p in paras], colWidths=[letter[0] - 144])
            t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), WCODE), ("LEFTPADDING", (0, 0), (-1, -1), 4),
                                   ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
            return [Spacer(1, 2), t, Spacer(1, 4)]
        return paras + [Spacer(1, 2)]

    def placeholder_flow(self, caption, height, width, orient):
        fw = width or self.frame_width(orient) * 0.86

        class Box(Flowable):
            def wrap(s, aw, ah):
                s.width, s.height = fw, height
                return fw, height

            def draw(s):
                c = s.canv
                c.setStrokeColor(colors.HexColor("#555555"))
                c.setDash(4, 3)
                c.setLineWidth(0.9)
                c.rect(0, 0, fw, height)
                c.setDash()
                c.setFont("Times-I" if self.word else "Arial-Italic", 11 if self.word else 8.5)
                c.setFillColor(colors.HexColor("#666666"))
                c.drawCentredString(fw / 2, height / 2 + 4, "Screenshot placeholder")
                c.drawCentredString(fw / 2, height / 2 - 10, "(to be replaced with the finished application screen)")

        b = Box()
        b.hAlign = "CENTER"
        return [Spacer(1, 4), b, Paragraph(esc(caption), self.S["caption"])]

    def build(self, path):
        d = self.d
        orient = d.first_orientation
        story = []
        S = self.S
        for b in d.blocks:
            k = b[0]
            if k == "header":
                story += self.header_flow(b[1], orient)
            elif k == "h":
                st = S["h"] if b[2] == 1 else S.get(f"h{b[2]}", S["h2"])
                para = Paragraph(rl_markup(b[1]), st)
                if self.word and b[3]:
                    para._toc = (b[2] + 1, b[1])
                story.append(CondPageBreak(40))
                story.append(para)
            elif k == "p":
                kw = b[2]
                st = S[kw.get("style", "body")]
                if kw.get("align") == "center":
                    st = ParagraphStyle("pc", parent=st, alignment=TA_CENTER)
                if kw.get("size"):
                    st = ParagraphStyle("ps", parent=st, fontSize=kw["size"], leading=kw["size"] * 1.25)
                story.append(Paragraph(rl_markup(b[1]), st))
            elif k == "bullets":
                for it in b[1]:
                    story.append(Paragraph(rl_markup(it), S["bullet"], bulletText="\u2022"))
            elif k == "table":
                t = self.table_flow(b[1], b[2], b[3], orient)
                story.append(t)
                story.append(Spacer(1, b[3].get("after", 3 if not self.word else 6)))
            elif k == "code":
                story += self.code_flow(b[1], b[2])
            elif k == "qtitle":
                story.append(CondPageBreak(60))
                story.append(Paragraph(rl_markup(b[1]), S["qtitle"]))
            elif k == "note":
                story.append(Paragraph(rl_markup(b[1]), S["note"]))
            elif k == "fig":
                _, fn, W, H, cap, scale, rotate, png, dw, kw = b
                fl = Diagram(fn, W, H, scale=scale, rotate=rotate)
                fl.hAlign = "CENTER"
                items = [fl]
                if cap:
                    items.append(Paragraph(rl_markup(cap), S["capb"] if kw.get("bold_caption") else S["caption"]))
                story.append(KeepTogether(items) if kw.get("keep", True) else items[0])
                if not kw.get("keep", True) and cap:
                    story.append(items[1])
            elif k == "caption":
                st = S["capb"] if b[2].get("bold") else S["caption"]
                if b[2].get("left"):
                    st = ParagraphStyle("cl", parent=st, alignment=TA_LEFT)
                story.append(Paragraph(rl_markup(b[1]), st))
            elif k == "placeholder":
                story.append(KeepTogether(self.placeholder_flow(b[1], b[2], b[3], orient)))
            elif k == "shot":
                from reportlab.platypus import Image as RLImage
                from reportlab.lib.utils import ImageReader
                iw, ih = ImageReader(b[1]).getSize()
                w = self.frame_width(orient) * b[3]
                h = w * ih / iw
                hmax = 560 if orient != "landscape" else 380
                if h > hmax:
                    w, h = w * hmax / h, hmax
                img = RLImage(b[1], width=w, height=h)
                img.hAlign = "CENTER"
                story.append(KeepTogether([img, Paragraph(rl_markup(b[2]), S["caption"])]))
            elif k == "pagebreak" and b[1] == "section":
                story.append(PageBreak())
            elif k == "pagebreak":
                if b[1] and b[1] != orient:
                    orient = b[1]
                    story.append(NextPageTemplate(orient))
                story.append(PageBreak())
            elif k == "space":
                story.append(Spacer(1, b[1]))
            elif k == "raw":
                if b[1]:
                    story += b[1](self)
        doc = TocDoc(str(path), pagesize=A4 if not self.word else letter, title=f"LabTrack - {d.footer.split(chr(8211))[-1].strip()}",
                     author="Harsha Nyamagouda, Ishan Aditya", front_pages=getattr(d, "front_pages", 0),
                     leftMargin=45, rightMargin=45, topMargin=30, bottomMargin=34)
        tpls = self.templates()
        if not self.word and d.first_orientation == "landscape":
            tpls = tpls[::-1]
        doc.addPageTemplates(tpls)
        if self.word:
            doc.multiBuild(story)
        else:
            doc.build(story)
        d.toc_pages = doc.toc_pages
        d.toc_list = doc.toc_list
        return path


# ------------------------------------------------------------------ DOCX renderer
def _shade(cell, hexcolor):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hexcolor)
    tcPr.append(shd)


def _borders(table, color="8FA89C", sz=3, inside_h=True, inside_v=True, outer=True):
    tblPr = table._tbl.tblPr
    b = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{edge}")
        on = (outer if edge in ("top", "left", "bottom", "right") else (inside_h if edge == "insideH" else inside_v))
        e.set(qn("w:val"), "single" if on else "nil")
        e.set(qn("w:sz"), str(sz))
        e.set(qn("w:space"), "0")
        e.set(qn("w:color"), color)
        b.append(e)
    tblPr.append(b)


def _cell_margins(table, left=50, right=50, top=20, bottom=30):
    tblPr = table._tbl.tblPr
    m = OxmlElement("w:tblCellMar")
    for k, v in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        e = OxmlElement(f"w:{k}")
        e.set(qn("w:w"), str(v))
        e.set(qn("w:type"), "dxa")
        m.append(e)
    tblPr.append(m)


def _repeat_header(row):
    trPr = row._tr.get_or_add_trPr()
    e = OxmlElement("w:tblHeader")
    e.set(qn("w:val"), "true")
    trPr.append(e)


def _field(paragraph, instr, size=None, font=None):
    r = paragraph.add_run()
    f1 = OxmlElement("w:fldChar")
    f1.set(qn("w:fldCharType"), "begin")
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = instr
    f2 = OxmlElement("w:fldChar")
    f2.set(qn("w:fldCharType"), "end")
    r._r.append(f1)
    r._r.append(it)
    r._r.append(f2)
    if size:
        r.font.size = Pt(size)
    if font:
        _font(r, font)
    return r


def _font(run, name):
    run.font.name = name
    rPr = run._r.get_or_add_rPr()
    rf = rPr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rPr.append(rf)
    for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rf.set(qn(a), name)


def _pspace(p, before=0, after=0, line=None):
    pf = p.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    if line:
        pf.line_spacing = Pt(line)


class DocxRenderer:
    def __init__(self, doc: Doc):
        self.d = doc
        self.word = doc.style == "word"
        self.base_font = "Times New Roman" if self.word else "Arial"

    def add_runs(self, p, text, size, bold=False, italic=False, color=None, font=None, mono_font="Consolas"):
        for t, b, i, u, m in runs(text):
            r = p.add_run(t)
            _font(r, mono_font if m else (font or self.base_font))
            r.font.size = Pt(size if not m or self.word else size * 0.93)
            r.bold = bold or b
            r.italic = italic or i
            r.underline = u
            if color is not None:
                r.font.color.rgb = RGBColor.from_string(color)
        return p

    def para(self, text, size, bold=False, italic=False, align=None, color=None, before=0, after=0, line=None, font=None):
        p = self.doc.add_paragraph()
        self.add_runs(p, text, size, bold, italic, color, font)
        if align == "center":
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif align == "justify":
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        elif align == "right":
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        _pspace(p, before, after, line)
        return p

    def setup_section(self, sec, orient):
        if self.word:
            sec.page_width, sec.page_height = Pt(612), Pt(792)
            sec.left_margin = sec.right_margin = Pt(72)
            sec.top_margin, sec.bottom_margin = Pt(72), Pt(64)
            sec.footer_distance = Pt(36)
            return
        if orient == "landscape":
            sec.orientation = WD_ORIENT.LANDSCAPE
            sec.page_width, sec.page_height = Pt(841.89), Pt(595.28)
            sec.left_margin = sec.right_margin = Pt(34)
        else:
            sec.orientation = WD_ORIENT.PORTRAIT
            sec.page_width, sec.page_height = Pt(595.28), Pt(841.89)
            sec.left_margin = sec.right_margin = Pt(45.4)
        sec.top_margin, sec.bottom_margin = Pt(30), Pt(34)
        sec.header_distance = Pt(12)
        sec.footer_distance = Pt(14)
        ft = sec.footer
        ft.is_linked_to_previous = False
        p = ft.paragraphs[0]
        p.text = ""
        tw = sec.page_width - sec.left_margin - sec.right_margin
        p.paragraph_format.tab_stops.add_tab_stop(tw, WD_TAB_ALIGNMENT.RIGHT)
        r = p.add_run(self.d.footer + "\tPage ")
        _font(r, "Arial")
        r.font.size = Pt(7)
        r.font.color.rgb = RGBColor(0x55, 0x55, 0x55)
        fr = _field(p, "PAGE", 7, "Arial")
        fr.font.color.rgb = RGBColor(0x55, 0x55, 0x55)

    def width(self, orient):
        if self.word:
            return 468.0
        return (595.28 - 90.8) if orient == "portrait" else (841.89 - 68)

    def header_block(self, title, orient):
        self.para(COLLEGE, 11, True, align="center", after=0)
        self.para(DEPT, 9.5, True, align="center")
        self.para(COURSE, 9.5, True, align="center")
        self.para(title, 13, True, align="center", color="1F4E3D", before=1, after=3)
        fw = self.width(orient) - 5.6
        t = self.doc.add_table(rows=2, cols=2)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        _borders(t, "1F4E3D", 5, inside_h=True, inside_v=False)
        _cell_margins(t, 110, 80, 50, 70)
        a = t.cell(0, 0).merge(t.cell(0, 1))
        p = a.paragraphs[0]
        self.add_runs(p, f"**TITLE:** {TITLE}", 9.2)
        t.cell(1, 0).paragraphs[0].text = ""
        self.add_runs(t.cell(1, 0).paragraphs[0], "**TEAM**", 9.2)
        c = t.cell(1, 1)
        for i, (u, n) in enumerate(TEAM):
            pp = c.paragraphs[0] if i == 0 else c.add_paragraph()
            self.add_runs(pp, f"{u}   {n}", 9.2)
            _pspace(pp)
        for row, w in ((0, [56.7, fw - 56.7]), (1, [56.7, fw - 56.7])):
            for ci in range(2):
                t.cell(row, ci).width = Pt(w[ci])
        self.para("", 4)

    def table(self, rows, widths, kw, orient):
        fw = kw.get("width") or self.width(orient)
        tot = sum(widths)
        cw = [fw * w / tot for w in widths]
        mono = set(kw.get("mono", []))
        header = kw.get("header", True)
        first_bold = kw.get("first_bold", True)
        size = kw.get("size") or (11 if self.word else 7.4)
        ncols = max(len(r) for r in rows)
        t = self.doc.add_table(rows=len(rows), cols=ncols)
        t.autofit = False
        if self.word:
            _borders(t, "000000", 4)
            _cell_margins(t, 100, 80, 30, 50)
        else:
            _borders(t, "8FA89C", 3)
            _cell_margins(t, 52, 52, 20, 40)
        for ri, r in enumerate(rows):
            for ci in range(ncols):
                cell = t.cell(ri, ci)
                cell.width = Pt(cw[ci])
                txt = r[ci] if ci < len(r) else ""
                if isinstance(txt, Flowable):
                    txt = getattr(txt, "_docx_text", "")
                txt = val(txt) if not isinstance(txt, str) else txt
                p = cell.paragraphs[0]
                _pspace(p, 0, 0)
                is_head = header and ri == 0
                bold = is_head or (first_bold and ci == 0 and not (ci in mono))
                if ci in mono and not is_head:
                    for line in txt.split("\n"):
                        self.add_runs(p, f"`{line}`" if line and "`" not in line else line, size, mono_font="Consolas")
                else:
                    parts = txt.split("<br/>")
                    for k, part in enumerate(parts):
                        if k:
                            p = cell.add_paragraph()
                            _pspace(p)
                        self.add_runs(p, part, size, bold=bold)
                if is_head:
                    _shade(cell, "D9D9D9" if self.word else "E3EEE8")
                elif not self.word and header and (ri - 1) % 2 == 1:
                    _shade(cell, "F6FAF8")
            if header and ri == 0:
                _repeat_header(t.rows[0])
        self.para("", 3 if not self.word else 6)

    def code(self, text):
        size = 10.5 if self.word else 6.3
        font = "Times New Roman" if self.word else "Consolas"
        if self.word:
            t = self.doc.add_table(rows=1, cols=1)
            _borders(t, "FFFFFF", 0, False, False, False)
            cell = t.cell(0, 0)
            cell.width = Pt(468)
            _shade(cell, "F2F2F2")
            first = True
            for line in text.rstrip("\n").split("\n"):
                p = cell.paragraphs[0] if first else cell.add_paragraph()
                first = False
                r = p.add_run(line)
                _font(r, font)
                r.font.size = Pt(size)
                _pspace(p, 0, 0, 13.2)
            self.para("", 4)
            return
        for line in text.rstrip("\n").split("\n"):
            p = self.doc.add_paragraph()
            r = p.add_run(line if line else " ")
            _font(r, font)
            r.font.size = Pt(size)
            _pspace(p, 0, 0, 7.5)
            p.paragraph_format.left_indent = Pt(2)

    def figure(self, png, W, H, rotate, scale, dw, orient):
        w, h = (H, W) if rotate else (W, H)
        avail = self.width(orient)
        s = scale or min(1.0, avail / w)
        width = dw or min(avail, w * s)
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _pspace(p, 0, 0)
        p.add_run().add_picture(str(png), width=Pt(width))

    def placeholder(self, caption, height, width, orient):
        fw = width or self.width(orient) * 0.86
        t = self.doc.add_table(rows=1, cols=1)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        tblPr = t._tbl.tblPr
        b = OxmlElement("w:tblBorders")
        for edge in ("top", "left", "bottom", "right"):
            e = OxmlElement(f"w:{edge}")
            e.set(qn("w:val"), "dashed")
            e.set(qn("w:sz"), "8")
            e.set(qn("w:color"), "555555")
            b.append(e)
        tblPr.append(b)
        cell = t.cell(0, 0)
        cell.width = Pt(fw)
        tr = t.rows[0]._tr.get_or_add_trPr()
        hh = OxmlElement("w:trHeight")
        hh.set(qn("w:val"), str(int(height * 20)))
        hh.set(qn("w:hRule"), "exact")
        tr.append(hh)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _pspace(p, height / 2 - 14, 0)
        self.add_runs(p, "~~Screenshot placeholder~~", 11 if self.word else 8.5, color="666666")
        p2 = cell.add_paragraph()
        p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        self.add_runs(p2, "~~(to be replaced with the finished application screen)~~", 11 if self.word else 8.5, color="666666")
        self.para(f"~~{caption}~~", 12 if self.word else 8.4, align="center", before=3, after=6)

    def new_section(self, orient):
        sec = self.doc.add_section(WD_SECTION.NEW_PAGE)
        self.setup_section(sec, orient)
        return sec

    def build(self, path):
        d = self.d
        self.doc = Document()
        st = self.doc.styles["Normal"]
        st.font.name = self.base_font
        st.element.rPr.rFonts.set(qn("w:eastAsia"), self.base_font)
        st.font.size = Pt(12 if self.word else 8.6)
        st.paragraph_format.space_after = Pt(0)
        orient = d.first_orientation
        self.setup_section(self.doc.sections[0], orient)
        if self.word and hasattr(d, "docx_setup"):
            d.docx_setup(self)
        W = self.word
        for b in d.blocks:
            k = b[0]
            if k == "header":
                self.header_block(b[1], orient)
            elif k == "h":
                lvl = b[2]
                if W:
                    size = {1: 14, 2: 13, 3: 12}.get(lvl, 12)
                    p = self.doc.add_paragraph(style=f"Heading {lvl + 1}")
                    self.add_runs(p, b[1], size, bold=True, color="000000")
                    _pspace(p, 8 if lvl == 1 else 6, 4)
                else:
                    p = self.para(b[1], 10.6 if lvl == 1 else 9.2, True, color="1F4E3D" if lvl == 1 else None,
                                  before=4.5, after=2)
                p.paragraph_format.keep_with_next = True
            elif k == "p":
                kw = b[2]
                style = kw.get("style", "body")
                size = kw.get("size") or (12 if W else 8.6)
                italic = style in ("note",)
                p = self.para(b[1], size, italic=italic, align=kw.get("align") or ("justify" if W else None),
                              after=6 if W else 1.5, line=15.9 if W and size == 12 else None)
            elif k == "bullets":
                for it in b[1]:
                    p = self.doc.add_paragraph()
                    p.paragraph_format.left_indent = Pt(36 if W else 9)
                    p.paragraph_format.first_line_indent = Pt(-18 if W else -8)
                    self.add_runs(p, "\u2022\t" if W else "\u2022 ", 12 if W else 8.6)
                    p.paragraph_format.tab_stops.add_tab_stop(Pt(36))
                    self.add_runs(p, it, 12 if W else 8.6)
                    if W:
                        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                    _pspace(p, 0, 3 if W else 0.5)
            elif k == "table":
                self.table(b[1], b[2], b[3], orient)
            elif k == "code":
                self.code(b[1])
            elif k == "qtitle":
                p = self.para(b[1], 12 if W else 8.2, True, before=6 if W else 3, after=3 if W else 1.5)
                p.paragraph_format.keep_with_next = True
            elif k == "note":
                self.para(b[1], 12 if W else 7.4, italic=True, after=4)
            elif k == "fig":
                _, fn, Wd, Hd, cap, scale, rotate, png, dw, kw = b
                self.figure(png, Wd, Hd, rotate, scale, dw, orient)
                if cap:
                    if kw.get("bold_caption"):
                        self.para(cap, 12 if W else 8.4, True, before=3, after=3)
                    else:
                        self.para(f"~~{cap}~~" if "~~" not in cap and "**" not in cap else cap, 12 if W else 8.4,
                                  align="center", before=3, after=6)
            elif k == "caption":
                kw = b[2]
                txt = b[1] if kw.get("bold") else f"~~{b[1]}~~"
                self.para(txt, 12 if W else 8.4, bold=kw.get("bold", False), align=None if kw.get("left") else "center",
                          before=3, after=4)
            elif k == "placeholder":
                self.placeholder(b[1], b[2], b[3], orient)
            elif k == "shot":
                from PIL import Image as PILImage
                with PILImage.open(b[1]) as im:
                    iw, ih = im.size
                w = self.width(orient) * b[3]
                hmax = 560 if orient != "landscape" else 380
                if w * ih / iw > hmax:
                    w = hmax * iw / ih
                p = self.doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                _pspace(p, 0, 0)
                p.add_run().add_picture(b[1], width=Pt(w))
                self.para(f"~~{b[2]}~~", 12 if W else 8.4, align="center", before=3, after=6)
            elif k == "pagebreak":
                if not W and b[1] and b[1] != orient:
                    orient = b[1]
                    self.new_section(orient)
                elif W and b[1] == "section":
                    d.docx_new_section(self)
                else:
                    last = self.doc.paragraphs[-1] if self.doc.paragraphs else None
                    body = self.doc.element.body
                    tail = [e for e in body if e.tag != qn("w:sectPr")]
                    if last is not None and tail and tail[-1] is last._p and not last.text and not last._p.xpath(".//w:drawing"):
                        p = last
                    else:
                        p = self.doc.add_paragraph()
                    p.paragraph_format.page_break_before = True
                    _pspace(p, 0, 0, 1)
                    r = p.add_run("")
                    r.font.size = Pt(1)
            elif k == "space":
                self.para("", 4)
            elif k == "raw":
                if b[2]:
                    b[2](self)
        self.doc.core_properties.author = "Harsha Nyamagouda, Ishan Aditya"
        self.doc.core_properties.title = d.footer
        self.doc.save(str(path))
        return path
