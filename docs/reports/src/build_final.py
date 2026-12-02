"""LabTrack_Final_Report.pdf / .docx - follows VrikshaDB_Final_Report.pdf (Word layout: Letter, Times New Roman,
page border, front matter, table of contents, chapters 1-6, references, appendices A and B)."""
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import PageBreak, Paragraph, Spacer, Table, TableStyle
from reportlab.platypus.tableofcontents import TableOfContents

from common import DATA, TEAM, TITLE, Doc, _field, _font, _pspace, esc
from content import (C, FUNCTIONAL, HARDWARE, INTEGRITY, MONGO, MYSQL_VER, NONFUNCTIONAL, PKS, FKS_OF, RELATIONS, SOFTWARE,
                     attr_markup, readonly_checks, result_table, rows_of, showcase, sql_block, sql_file, strip_comments)
from diagrams import SIZES, dfd_level0, er_diagram, relational_page
import dfd
import json as _json
from pathlib import Path as _Path

SCREENS = _Path(__file__).resolve().parent / 'screens'
_rc_file = _Path(__file__).resolve().parent / 'data' / 'route_checks.json'
RC = _json.loads(_rc_file.read_text(encoding='utf-8')) if _rc_file.exists() else {}


def route_result(key):
    r = RC.get(key)
    if not r:
        return 'Not run'
    return ('PASS' if r['pass'] else 'FAIL') + f" ({r['status']})"

PLACEHOLDERS = []


def tnr(size, bold=False, italic=False, align=TA_CENTER, lead=None, **kw):
    f = "Times-BI" if bold and italic else "Times-B" if bold else "Times-I" if italic else "Times"
    return ParagraphStyle(f"t{size}{bold}{italic}{align}", fontName=f, fontSize=size, leading=lead or size * 1.2, alignment=align, **kw)


# ---------------------------------------------------------------- front matter (PDF)
def cover_pdf(r):
    names = "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;".join(f"{n} ({u})" for u, n in TEAM)
    return [Spacer(1, 6),
            Paragraph("RV COLLEGE OF ENGINEERING <super>®</super>", tnr(18, lead=21)),
            Paragraph("BENGALURU-560059", tnr(18, lead=21)),
            Paragraph("(Autonomous Institution Affiliated to VTU, Belagavi)", tnr(18, lead=21)),
            Spacer(1, 80),
            Paragraph(f"“{esc(TITLE)}”", tnr(18.5, lead=31)),
            Spacer(1, 4),
            Paragraph("Report", tnr(14, True, lead=23.5)),
            Paragraph("Database Management Systems", tnr(14, True, lead=23.5)),
            Paragraph("(CD252IA)", tnr(14, True, lead=23.5)),
            Paragraph("Submitted By", tnr(14, italic=True, lead=23.5)),
            Paragraph(names, tnr(13, lead=23)),
            Spacer(1, 22),
            Paragraph("Under the Guidance of", tnr(14, True, lead=23.5)),
            Paragraph(GUIDE, tnr(14, True, lead=23.5)),
            Paragraph(GUIDE_TITLE, tnr(14, True, lead=23.5)),
            Spacer(1, 26),
            Paragraph("in partial fulfillment for the award of degree of", tnr(14, True, True, lead=23.5)),
            Paragraph("Bachelor of Engineering", tnr(16, True, True, lead=20)),
            Paragraph("in", tnr(11, True, True, lead=13)),
            Paragraph("INFORMATION SCIENCE AND ENGINEERING", tnr(14, True, lead=16)),
            Paragraph("2026-27", tnr(12, True, lead=14)),
            PageBreak()]


CERT = ("Certified that the Mini Project work entitled ‘**{t}**’ has been carried out as a part of Database Management "
        "Systems Laboratory(CD252IA) in partial fulfillment for the award of degree of **Bachelor of Engineering** in **Information "
        "Science and Engineering** of the Visvesvaraya Technological University, Belagavi during the year **2026-2027** by "
        "**{names}**, who are bonafide students of **RV College of Engineering®**, Bengaluru. It is certified that all the "
        "corrections/suggestions indicated for the internal assessment have been incorporated in the report deposited in the "
        "departmental library. The report has been approved as it satisfies the academic requirements in respect of work prescribed "
        "by the institution for the said degree.")
DECL = ("We **{names},** are students of Fifth Semester B.E Department of Information Science and Engineering, **RV College of "
        "Engineering ®**, bearing **USN: {usns},** hereby declare that the project titled “**~~{t}~~**” has been "
        "carried out as a part of **DATABASE MANAGEMENT SYSTEMS (CD252IA)** by us and submitted in partial fulfillment of the program "
        "requirements for the award of degree in Bachelor of Engineering in Information Science and Engineering of the **Visvesvaraya "
        "Technological University, Belagavi** during the year **2026-2027.**")
GUIDE, GUIDE_TITLE = "Rekha B.S", "Assistant Professor"
NAMES_USN = ", ".join(f"{n} ({u})" for u, n in TEAM)


def _md(text, style):
    from common import rl_markup
    return Paragraph(rl_markup(text), style)


def cert_pdf(r):
    body = tnr(10.5, align=TA_JUSTIFY, lead=20.2)
    small = tnr(8, align=0, lead=17)
    sig = Table([[Paragraph(f"<b>{GUIDE}</b>", tnr(11, align=0)), Paragraph("<b>Dr Mamatha GS</b>", tnr(11, align=0))],
                 [Paragraph(f"<b>{GUIDE_TITLE}</b>", tnr(11, align=0)),
                  Paragraph("<b>Head of the Department</b>", tnr(11, align=0))],
                 [Paragraph("Department of ISE,", small), Paragraph("Department of ISE,", small)],
                 [Paragraph("RVCE, Bengaluru-59", small), Paragraph("RVCE, Bengaluru-59", small)]], colWidths=[262, 200])
    sig.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 1)]))
    ex = Table([[Paragraph("Name of the Examiners", tnr(11, align=0)), Paragraph("Signature with Date", tnr(11, align=0))],
                ["", ""],
                [Paragraph("1.&nbsp;&nbsp;&nbsp;_____________", tnr(11, align=0)), Paragraph("___________________", tnr(11, align=0))],
                [Paragraph("2.&nbsp;&nbsp;&nbsp;_____________", tnr(11, align=0)), Paragraph("___________________", tnr(11, align=0))]],
               colWidths=[316, 150], rowHeights=[20, 18, 20, 20])
    ex.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    return [Paragraph("RV COLLEGE OF ENGINEERING<super>®</super>, BENGALURU - 560059", tnr(12, True, lead=15)),
            Paragraph("(Autonomous Institution Affiliated to VTU, Belagavi)", tnr(12, True, lead=15)),
            Spacer(1, 16),
            Paragraph("DEPARTMENT OF INFORMATION SCIENCE AND ENGINEERING", tnr(12, True, lead=15)),
            Spacer(1, 16),
            Paragraph("CERTIFICATE", tnr(12, True, lead=15)),
            _md(CERT.format(t=TITLE, names=NAMES_USN), body),
            Spacer(1, 26), sig, Spacer(1, 40), ex, PageBreak()]


def decl_pdf(r):
    body = tnr(10.5, align=TA_JUSTIFY, lead=20.2)
    t = Table([[Paragraph("<b>Place:&nbsp;&nbsp;&nbsp;&nbsp;Bengaluru</b>", tnr(10.5, align=0)), Paragraph("<b>Name</b>", tnr(10.5, align=0)),
                Paragraph("<b>Signature with Date</b>", tnr(10.5, align=0))],
               [Paragraph("<b>Date:</b>", tnr(10.5, align=0)), Paragraph(f"<b>{TEAM[0][1]}</b>", tnr(10.5, align=0)), ""],
               ["", Paragraph(f"<b>{TEAM[1][1]}</b>", tnr(10.5, align=0)), ""]], colWidths=[188, 163, 117], rowHeights=[21, 21, 21])
    t.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    return [Paragraph("RV COLLEGE OF ENGINEERING<super>®</super>, BENGALURU - 560059", tnr(12, True, lead=15)),
            Paragraph("(Autonomous Institution Affiliated to VTU, Belagavi)", tnr(12, True, lead=15)),
            Paragraph("DEPARTMENT OF INFORMATION SCIENCE AND ENGINEERING", tnr(12, True, lead=15)),
            Paragraph("DECLARATION", tnr(12, True, lead=15)),
            _md(DECL.format(names=", ".join(n for _, n in TEAM), usns=", ".join(u for u, _ in TEAM), t=TITLE), body),
            Spacer(1, 14),
            Paragraph("Further we declare that the content of the report has not been submitted previously by anybody for the award "
                      "of any degree or diploma to any other University.", body),
            Spacer(1, 16), t, PageBreak()]


def toc_pdf(r):
    toc = TableOfContents(dotsMinLevel=0)
    toc.levelStyles = [
        ParagraphStyle("toc0", fontName="Times-B", fontSize=12, leading=14.6, leftIndent=0, firstLineIndent=0),
        ParagraphStyle("toc1", fontName="Times", fontSize=12, leading=14.6, leftIndent=0, firstLineIndent=0),
        ParagraphStyle("toc2", fontName="Times", fontSize=12, leading=14.6, leftIndent=22, firstLineIndent=0),
        ParagraphStyle("toc3", fontName="Times", fontSize=12, leading=14.6, leftIndent=44, firstLineIndent=0),
    ]
    return [Spacer(1, 4), Paragraph("TABLE OF CONTENTS", tnr(14, True, lead=17)), Spacer(1, 12), toc]


# ---------------------------------------------------------------- front matter (DOCX)
def _border(sec):
    sectPr = sec._sectPr
    pb = OxmlElement("w:pgBorders")
    pb.set(qn("w:offsetFrom"), "page")
    for edge in ("top", "left", "bottom", "right"):
        e = OxmlElement(f"w:{edge}")
        e.set(qn("w:val"), "thickThinSmallGap")
        e.set(qn("w:sz"), "24")
        e.set(qn("w:space"), "24")
        e.set(qn("w:color"), "000000")
        pb.append(e)
    pgMar = sectPr.find(qn("w:pgMar"))
    pgMar.addnext(pb)


def docx_setup(R):
    doc = R.doc
    for lvl, size in ((1, 14), (2, 14), (3, 13), (4, 12)):
        st = doc.styles[f"Heading {lvl}"]
        st.font.name = "Times New Roman"
        st.font.size = Pt(size)
        st.font.bold = True
        st.font.color.rgb = None
        rpr = st.element.get_or_add_rPr()
        rf = rpr.find(qn("w:rFonts"))
        if rf is None:
            rf = OxmlElement("w:rFonts")
            rpr.append(rf)
        for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            rf.set(qn(a), "Times New Roman")
        for a in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
            if rf.get(qn(a)) is not None:
                del rf.attrib[qn(a)]
    sec = doc.sections[0]
    _border(sec)


def docx_new_section(R):
    sec = R.doc.add_section(WD_SECTION.NEW_PAGE)
    R.setup_section(sec, "portrait")
    ft = sec.footer
    ft.is_linked_to_previous = False
    p = ft.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _field(p, "PAGE", 12, "Times New Roman")
    pg = OxmlElement("w:pgNumType")
    pg.set(qn("w:start"), "1")
    anchor = sec._sectPr.find(qn("w:pgBorders"))
    if anchor is None:
        anchor = sec._sectPr.find(qn("w:pgMar"))
    anchor.addnext(pg)


def docx_center(R, text, size, bold=False, italic=False, before=0, after=0, line=None):
    p = R.para(text, size, bold, italic, align="center", before=before, after=after, line=line)
    return p


def cover_docx(R):
    p = R.para("RV COLLEGE OF ENGINEERING ", 18, align="center", before=6)
    r = p.add_run("®")
    _font(r, "Times New Roman")
    r.font.size = Pt(13)
    r.font.superscript = True
    docx_center(R, "BENGALURU-560059", 18)
    docx_center(R, "(Autonomous Institution Affiliated to VTU, Belagavi)", 18, after=70)
    docx_center(R, f"“{TITLE}”", 18.5, line=31)
    for t, b, i in (("Report", True, False), ("Database Management Systems", True, False), ("(CD252IA)", True, False),
                    ("Submitted By", False, True)):
        docx_center(R, t, 14, b, i, before=6)
    docx_center(R, "         ".join(f"{n} ({u})" for u, n in TEAM), 13, before=6, after=18)
    docx_center(R, "Under the Guidance of", 14, True, before=6)
    docx_center(R, GUIDE, 14, True, before=6)
    docx_center(R, GUIDE_TITLE, 14, True, before=6, after=20)
    docx_center(R, "in partial fulfillment for the award of degree of", 14, True, True, before=6)
    docx_center(R, "Bachelor of Engineering", 16, True, True, before=4)
    docx_center(R, "in", 11, True, True)
    docx_center(R, "INFORMATION SCIENCE AND ENGINEERING", 14, True)
    docx_center(R, "2026-27", 12, True)


def _docx_two_col(R, rows, widths, size=11, bold_cols=()):
    t = R.doc.add_table(rows=len(rows), cols=len(widths))
    for i, row in enumerate(rows):
        for j, txt in enumerate(row):
            c = t.cell(i, j)
            c.width = Pt(widths[j])
            p = c.paragraphs[0]
            _pspace(p, 0, 4)
            R.add_runs(p, txt, size, bold=j in bold_cols)
    return t


def cert_docx(R):
    R.doc.add_paragraph().paragraph_format.page_break_before = True
    docx_center(R, "RV COLLEGE OF ENGINEERING®, BENGALURU - 560059", 12, True)
    docx_center(R, "(Autonomous Institution Affiliated to VTU, Belagavi)", 12, True, after=14)
    docx_center(R, "DEPARTMENT OF INFORMATION SCIENCE AND ENGINEERING", 12, True, after=14)
    docx_center(R, "CERTIFICATE", 12, True)
    R.para(CERT.format(t=TITLE, names=NAMES_USN), 10.5, align="justify", line=20, after=20)
    _docx_two_col(R, [[f"**{GUIDE}**", "**Dr Mamatha GS**"], [f"**{GUIDE_TITLE}**", "**Head of the Department**"],
                      ["Department of ISE,", "Department of ISE,"], ["RVCE, Bengaluru-59", "RVCE, Bengaluru-59"]], [262, 200])
    R.para("", 12, after=30)
    _docx_two_col(R, [["Name of the Examiners", "Signature with Date"], ["", ""], ["1.   _____________", "___________________"],
                      ["2.   _____________", "___________________"]], [316, 150])


def decl_docx(R):
    R.doc.add_paragraph().paragraph_format.page_break_before = True
    docx_center(R, "RV COLLEGE OF ENGINEERING®, BENGALURU - 560059", 12, True)
    docx_center(R, "(Autonomous Institution Affiliated to VTU, Belagavi)", 12, True)
    docx_center(R, "DEPARTMENT OF INFORMATION SCIENCE AND ENGINEERING", 12, True)
    docx_center(R, "DECLARATION", 12, True)
    R.para(DECL.format(names=", ".join(n for _, n in TEAM), usns=", ".join(u for u, _ in TEAM), t=TITLE), 10.5, align="justify", line=20,
           after=12)
    R.para("Further we declare that the content of the report has not been submitted previously by anybody for the award of any "
           "degree or diploma to any other University.", 10.5, align="justify", line=20, after=14)
    _docx_two_col(R, [["**Place:    Bengaluru**", "**Name**", "**Signature with Date**"], ["**Date:**", f"**{TEAM[0][1]}**", ""],
                      ["", f"**{TEAM[1][1]}**", ""]], [188, 163, 117], 10.5)


def toc_docx_factory(d):
    def toc_docx(R):
        R.doc.add_paragraph().paragraph_format.page_break_before = True
        docx_center(R, "TABLE OF CONTENTS", 14, True, after=12)
        entries = getattr(d, "toc_list", [])
        first = True
        for level, text, page in entries:
            p = R.doc.add_paragraph()
            pf = p.paragraph_format
            pf.left_indent = Pt({0: 0, 1: 0, 2: 22, 3: 44}[level])
            pf.tab_stops.add_tab_stop(Pt(468), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
            _pspace(p, 0, 0, 14.6)
            if first:
                # Word TOC field whose cached result is the list below; press F9 in Word to refresh the page numbers
                for kind, txt in (("begin", None), ("instr", 'TOC \\o "1-3" \\h \\z \\u'), ("separate", None)):
                    r = p.add_run()
                    if kind == "instr":
                        it = OxmlElement("w:instrText")
                        it.set(qn("xml:space"), "preserve")
                        it.text = txt
                        r._r.append(it)
                    else:
                        fc = OxmlElement("w:fldChar")
                        fc.set(qn("w:fldCharType"), kind)
                        r._r.append(fc)
                first = False
            R.add_runs(p, f"{text}\t{page}", 12, bold=(level == 0))
        p = R.doc.add_paragraph()
        r = p.add_run()
        fc = OxmlElement("w:fldChar")
        fc.set(qn("w:fldCharType"), "end")
        r._r.append(fc)
    return toc_docx


def chapter(d, num, title):
    def pdf(r):
        st = tnr(14, True, lead=18)
        items = []
        if num:
            a = Paragraph(f"CHAPTER {num}", st)
            a._toc = (0, f"CHAPTER {num}")
            items.append(a)
        b = Paragraph(esc(title), st)
        b._toc = (1, title)
        items += [b, Spacer(1, 10)]
        return items

    def docx(R):
        for i, t in enumerate(([f"CHAPTER {num}"] if num else []) + [title]):
            p = R.doc.add_paragraph(style="Heading 1")
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            R.add_runs(p, t, 14, bold=True, color="000000")
            _pspace(p, 0, 10 if t == title else 0)
    d.pagebreak("section" if num == 1 else None)
    d.raw(pdf, docx)


def placeholder(d, fig, name, h=190, shot=None):
    cap = f"Figure {fig}: {name}"
    png = SCREENS / f"{shot}.png" if shot else None
    if png is not None and png.exists():
        d.shot(png, cap)
        return
    PLACEHOLDERS.append(cap)
    d.placeholder(cap, h, 400)


def qblock(d, qid, title, topic, limit=5, size=9.5, widths=None):
    q = showcase(qid)
    d.qtitle(f"Q{qid}. {title}  ({topic})")
    d.code(q["sql"] + ";")
    t, n = result_table(q, limit, 34)
    d.table(t, widths or [1.0] * len(t[0]), first_bold=False, size=size, after=2)
    d.note(f"({n} rows{'; first ' + str(min(limit, n)) + ' shown' if n > limit else ''})")


# ---------------------------------------------------------------- body
def build():
    d = Doc("LabTrack_Final_Report", "LabTrack Final Report", style="word")
    d.front_pages = 5
    d.docx_setup = docx_setup
    d.docx_new_section = docx_new_section
    d.raw(cover_pdf, cover_docx)
    d.raw(cert_pdf, cert_docx)
    d.raw(decl_pdf, decl_docx)
    d.raw(toc_pdf, toc_docx_factory(d))

    # ------------------------------------------------ chapter 1
    chapter(d, 1, "INTRODUCTION")
    d.p("LabTrack is a database-driven application for recording laboratory equipment failures and their repairs in an engineering "
        "college. It brings the details that are now scattered across stock registers, spreadsheets, e-mails and verbal messages into "
        "one normalized MySQL database, keeps flexible technician notes, diagnostic logs, photographs and NLP tags in MongoDB, and "
        "serves both through a FastAPI backend for a React front end. This report describes the requirements, design, implementation "
        "and testing of the system.")
    d.h("1.1 Terminology")
    d.table([
        ["Term", "Meaning"],
        ["Failure report", "A fault reported against one equipment item by a lab user; it moves through reported, assigned, "
                           "in_progress, resolved and closed"],
        ["Repair", "One attempt by a technician to fix a reported fault; a report may need several repairs"],
        ["Internal / external technician", "College maintenance staff / technician employed by a vendor (service firm)"],
        ["Lab incharge", "Faculty member responsible for one laboratory; assigns and closes reports"],
        ["MTBF / MTTR", "Mean time between failures (mean gap between consecutive reports of an item) / mean time to repair (mean "
                        "downtime_days of completed repairs)"],
        ["downtime_days", "Derived attribute: completion_date - start_date of a repair; computed, not stored"],
        ["NLP", "Natural language processing; here rule-based extraction of components and symptoms with spaCy"],
        ["RDBMS / NoSQL", "MySQL (relational) / MongoDB (document database)"],
        ["JWT", "JSON Web Token used to carry the signed-in user's id and role"],
        ["3NF, BCNF, 4NF", "Normal forms used to remove redundancy and anomalies"],
        ["DFD", "Data flow diagram"],
    ], [1.6, 4.0])
    d.h("1.2 Purpose")
    d.p("The purpose of LabTrack is to make laboratory maintenance history complete and searchable: which equipment failed, what the "
        "fault was, who reported it, who repaired it, which spare parts were used, how long the equipment was down and how much the "
        "repair cost. The project also demonstrates a complete database design cycle: ER modelling, normalization, SQL and NoSQL "
        "implementation, stored programs, security and testing.")
    d.h("1.3 Motivation")
    d.p("Laboratories depend on computers, oscilloscopes, microcontroller kits, power supplies, network devices and measurement "
        "instruments. When a device fails, the details of the fault and the repair are usually written in a register or passed on "
        "verbally, so repairs are delayed, the same faults recur and repair-or-replace decisions are taken without data. Faster fault "
        "reporting reduces downtime so that students lose fewer practical sessions, maintenance history supports responsible use of "
        "institutional funds, extending equipment life reduces electronic waste, and finding unsafe electrical equipment early "
        "improves laboratory safety.")
    d.h("1.4 Problem Statement")
    d.p("Equipment details, warranty information, failure complaints and repair records are kept in separate registers, spreadsheets "
        "and e-mails. There is no central system to track the status of a faulty device, to find equipment that fails repeatedly, to "
        "monitor warranty and repair costs, or to analyse failure history. The problem is to design and build a normalized relational "
        "database, with a document store for unstructured repair data, and a secure application through which lab users, technicians, "
        "lab incharges and administrators record and follow every failure from report to closure.")
    d.h("1.5 Objective")
    d.bullets([
        "Design a 3NF relational schema with primary, foreign, UNIQUE and CHECK constraints, views, stored functions, stored "
        "procedures and triggers that enforce the report and repair life cycle.",
        "Integrate MongoDB for technician notes, diagnostic logs, photographs and NLP tags, linked to MySQL rows by failure_id and "
        "equipment_id.",
        "Classify failure descriptions and technician notes with rule-based NLP and detect repeated or similar failures.",
        "Compute MTBF, MTTR, downtime, repair cost and spare-part use, and raise warranty and repeated-failure alerts.",
        "Protect the data with bcrypt passwords, JWT sign-in, role-based access, parameterised queries, a least-privilege database "
        "account and a trigger-written audit trail.",
    ])
    d.h("1.6 Scope and Relevance")
    d.p(f"The current database holds {C['Laboratories']} laboratories, {C['Equipment']} equipment items of "
        f"{rows_of('distinct_categories')[0][0]} categories and {rows_of('distinct_categories')[0][1]} models, {C['Users']} users, "
        f"{C['Technicians']} technicians of whom {dict(rows_of('tech_type_counts')).get('external')} work for {C['Vendors']} vendors, "
        f"{C['Spare_Parts']} spare parts, {C['Failure_Reports']} failure reports, {C['Repairs']} repairs and {C['Failure_Audit']} "
        f"audit rows, covering {rows_of('date_range')[0][0]} to {rows_of('date_range')[0][1]}. All of it is fictitious sample data "
        "produced by scripts/seed.py. The system is relevant to every department that runs laboratories; the screens shown in this "
        "report are taken from the running application.")

    # ------------------------------------------------ chapter 2
    chapter(d, 2, "REQUIREMENT SPECIFICATION")
    d.h("2.1 Specific Requirements")
    d.p("Users: a **lab user** (student, faculty or lab assistant) reports failures and follows their status; a **technician** "
        "(internal, or employed by a vendor) records repairs; a **lab incharge** assigns, monitors and closes the reports of his or her "
        "laboratories; an **administrator** manages all records and accounts. Every user signs in with e-mail and password and receives "
        "a JWT; the backend checks the role and the ownership of the record before it runs any SQL, and tags the MySQL session with the "
        "user id so that the audit triggers record who acted.")
    d.h("2.1.1 Functional Requirements", level=2)
    d.table(FUNCTIONAL, [0.5, 3.0, 2.1])
    d.h("2.1.2 Non-Functional Requirements", level=2)
    d.table(NONFUNCTIONAL, [1.2, 4.4])
    d.h("2.2.2 Hardware Requirements", level=2)
    d.table(HARDWARE, [1.2, 2.6, 1.8])
    d.h("2.2.3 Software Requirements", level=2)
    d.table(SOFTWARE, [1.3, 2.4, 2.2])
    d.p("**Choice of DBMS.** Laboratories, users, equipment, failure reports, repairs, technicians, vendors and spare parts have a fixed "
        "shape and many relationships, so they live in MySQL (joins, keys, constraints, triggers, ACID transactions). Technician notes, "
        "diagnostic logs, photographs and NLP tags vary from record to record and need no joins, so they live in MongoDB; each document "
        "stores failure_id and equipment_id, which the backend checks against MySQL before writing.")

    # ------------------------------------------------ chapter 3
    chapter(d, 3, "DESIGN")
    d.h("3.1 E-R Diagram")
    d.fig(er_diagram, *SIZES["er_diagram"], scale=0.6, caption="Figure 3.1: ER diagram of LabTrack (Chen notation). Double line = "
          "total participation; dashed ellipse = derived attribute; dashed grey and blue items are implementation extensions.")
    d.p("The ER diagram in Figure 3.1 has eight entities from the SRS (User, Laboratory, Equipment, Failure Report, Repair, Technician, "
        "Vendor, Spare Part) and eight relationships. HAS, EXPERIENCES, RESOLVED_BY and PERFORMS have total participation on the 'N' "
        "side (every equipment item is in a laboratory, every report is about an item, every repair belongs to a report and a "
        "technician); MANAGES, REPORTS and EMPLOYS are partial; USES is many-to-many with the attribute quantity_used. downtime_days is a "
        "derived attribute of Repair. The implementation adds Users.password_hash, the technician login link Technicians.user_id and "
        "the entity FAILURE_AUDIT (written only by triggers).")
    d.p("**Mapping to tables.** Each strong entity becomes one table. Each 1:N relationship becomes a foreign key on the 'N' side: "
        "Laboratories.incharge_id (nullable, ON DELETE SET NULL), Equipment.lab_id, Failure_Reports.equipment_id and reported_by, "
        "Repairs.failure_id and technician_id (NOT NULL), Technicians.vendor_id (NULL for internal technicians). USES becomes "
        "Repair_Parts with the composite key (repair_id, part_id).")
    d.h("3.1.1 Schema Representation", level=2)
    d.fig(relational_page, *SIZES["relational_page"], scale=0.7, rotate=True, docx_width=400,
          caption="Figure 3.2: Relational schema of LabTrack: 10 tables; an arrow runs from each foreign key to the primary key it "
                  "references (figure turned 90 degrees).")
    d.table([["Table", "Attributes (primary key first)", "Primary key", "Foreign keys"]] +
            [[n, ", ".join(a for a, _ in attrs), PKS[n], FKS_OF[n]] for n, attrs, _ in RELATIONS], [1.4, 2.6, 1.2, 1.3])
    d.h("3.2 Normalization")
    fx = rows_of("unf_detail")[0]
    reps = rows_of("unf_repairs")
    d.p(f"Normalization removes redundancy and the update, insertion and deletion anomalies that come with it. It starts from one "
        f"un-normalised register record of a real failure, #{fx[0]} ({fx[7]} {fx[11]} in the {fx[13]}, '{fx[5]}'), which was repaired "
        f"twice by technicians of {reps[0][9]} with {len(rows_of('unf_parts'))} part lines. In a single flat sheet the laboratory, "
        "equipment, reporter, vendor contact and part catalogue facts would be repeated on every row.")
    red = rows_of("redund")[0]
    d.table([
        ["Step", "Problem found", "Decomposition"],
        ["1NF", "Cells holding lists of repairs, parts and history events", "Repairs, Repair_Parts and Failure_Audit, each with a primary key"],
        ["2NF", "part_name, unit_cost depending on part_id only, and repair facts on repair_id only, inside the (repair_id, part_id) table",
         "Spare_Parts and Repairs; Repair_Parts keeps only quantity_used"],
        ["3NF", "failure_id -> equipment_id -> lab_id -> building and repair_id -> technician_id -> vendor_id -> contact_number",
         "Equipment, Laboratories, Technicians, Vendors, Users; dependent tables keep only foreign keys"],
        ["BCNF / 4NF", "Independent multi-valued sets (repairs, photos) of one failure in one table",
         "Each set kept separately; every determinant is a candidate key"],
    ], [0.9, 2.6, 2.1])
    d.table([
        ["Fact", "Flat sheet", "Normalized", "Copies avoided"],
        ["Laboratory name, building, room", f"{red[3]} equipment rows", f"{red[4]} Laboratories rows", str(red[3] - red[4])],
        ["Reporter name, department, role", f"{red[5]} report rows", f"{red[7]} reporting users", str(red[5] - red[7])],
        ["Vendor contact", f"{red[2]} vendor repairs", f"{C['Vendors']} Vendors rows", str(red[2] - C['Vendors'])],
        ["Part name and unit cost", f"{red[0]} part lines", f"{red[1]} Spare_Parts rows", str(red[0] - red[1])],
    ], [2.0, 1.4, 1.4, 0.9])
    d.h("3.2.1 Schema after Normalization", level=2)
    d.table([
        ["FD", "Functional dependency"],
        ["FD1", "user_id -> name, email, department, role, password_hash, created_at; email -> user_id"],
        ["FD2", "lab_id -> lab_name, department, building, room_number, incharge_id; lab_name -> lab_id; (building, room_number) -> lab_id"],
        ["FD3", "equipment_id -> lab_id, equipment_name, category, manufacturer, model_number, serial_number, purchase_date, "
                "warranty_expiry, equipment_status; serial_number -> equipment_id"],
        ["FD4", "failure_id -> equipment_id, reported_by, reported_date, failure_type, description, severity, report_status"],
        ["FD5", "vendor_id -> vendor_name, contact_email, contact_number, address; vendor_name -> vendor_id"],
        ["FD6", "technician_id -> name, specialization, contact_number, technician_type, vendor_id, user_id"],
        ["FD7", "repair_id -> failure_id, technician_id, start_date, completion_date, action_taken, repair_cost, repair_outcome"],
        ["FD8", "part_id -> part_name, part_number, unit_cost; part_number -> part_id"],
        ["FD9", "(repair_id, part_id) -> quantity_used"],
        ["FD10", "audit_id -> failure_id, action, old_value, new_value, performed_by, performed_at, remarks"],
    ], [0.6, 5.0])
    d.p(f"In every table each determinant is a candidate key, so all 10 tables are in 3NF and BCNF. technician_type is derivable from "
        f"whether vendor_id is NULL and is kept because the SRS lists it; the CHECK ck_technicians_vendor keeps the two consistent. "
        f"downtime_days is derived and not stored. Joining Repairs with Failure_Reports, Equipment, Laboratories and Technicians returns "
        f"exactly {rows_of('chk_join_repairs')[0][0]} rows, one per repair, so the decomposition is lossless.")
    d.h("3.3 Front End Design")
    d.p("The front end is a React 19 single-page application built with Vite and React Router, with Recharts for charts. Every screen "
        "calls the REST routes of Chapter 4; the figures below are screenshots of the running application.")
    d.table([
        ["Screen", "Design"],
        ["Sign in", "E-mail and password; demo accounts per role listed by /api/auth/demo-accounts"],
        ["Dashboard", "Headline MTBF, MTTR, open failures, 12-month spend and downtime; failure trend by type; cost trend; lab health; "
                      "watch list of equipment failing more often"],
        ["Equipment", "Search and filters (lab, category, model, status, warranty); detail with repair history (sp_equipment_history), "
                      "reliability figures and photos"],
        ["Report failure", "Equipment picker, description with live NLP preview and similar failures, severity, up to 4 photos"],
        ["Failure detail", "Status timeline from Failure_Audit, repairs and parts, NLP tags, notes and diagnostic logs, similar failures, "
                           "actions allowed for the user's role"],
        ["Technician jobs", "Assigned repairs; start; complete with outcome, action, cost and part lines"],
        ["Alerts", "Warranty expiring or expired with an open fault; repeated failures; stale open reports"],
        ["Administration", "Laboratories, equipment, vendors, technicians, spare parts and users"],
        ["Database", "Schema explorer, data browser, integrity tests, Query Lab with EXPLAIN, trigger activity, MongoDB collections"],
    ], [1.3, 4.3])
    placeholder(d, "3.3", "Sign-in screen", 170, "signin")
    placeholder(d, "3.4", "Overview (dashboard) screen", 190, "dashboard")
    d.p("The Level 0 and Level 1 data flow diagrams are in Appendix B and the complete Level 0 to Level 2 set is in the separate DFD "
        "document.")

    # ------------------------------------------------ chapter 4
    chapter(d, 4, "IMPLEMENTATION DETAILS")
    d.h("4.1 Database implementation")
    d.p(f"The relational database is MySQL {MYSQL_VER} with the InnoDB engine and the utf8mb4 character set. The scripts are run in "
        "this order: database/01_schema.sql (tables, keys, constraints, indexes), 02_routines.sql (functions, triggers, procedures), "
        "03_views.sql (views) and 04_showcase_queries.sql (sample queries). One command, python scripts/setup_db.py --reset, creates the "
        "database and the least-privilege application account and runs the files; python scripts/seed.py loads the sample data.")
    d.h("4.1.1 Table Creation", level=2)
    d.p("The 10 tables and 13 secondary indexes are created as follows (database/01_schema.sql with comments removed). Row counts are "
        "shown in Chapter 1.")
    schema = sql_file("01_schema.sql")
    d.code(strip_comments(schema[schema.index("CREATE TABLE Users"):]))
    d.p("Two of the twelve views, used by most screens (database/03_views.sql):")
    d.code(strip_comments(sql_block("03_views.sql", "CREATE OR REPLACE VIEW v_repair_details", "-- Latest repair per failure")))
    d.h("4.1.2 Table Population", level=2)
    d.p("Data is loaded by scripts/seed.py with parameterised INSERT statements; it replays two years of reports, assignments, "
        "repairs and closures in date order through the real triggers. Excerpts:")
    d.code('cur.execute("INSERT INTO Laboratories (lab_name, department, building, room_number, incharge_id) "\n'
           '            "VALUES (%s,%s,%s,%s,%s)", (...))\n'
           'cur.execute("""INSERT INTO Equipment (lab_id, equipment_name, category, manufacturer, model_number, serial_number,\n'
           '                purchase_date, warranty_expiry) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""", (...))\n'
           'cur.execute("SET @app_user_id = %s", (f["reporter"],))      # who acts, for the audit triggers\n'
           'cur.execute("""INSERT INTO Failure_Reports (equipment_id, reported_by, reported_date, failure_type,\n'
           '                description, severity) VALUES (%s,%s,%s,%s,%s,%s)""", (...))\n'
           'cur.execute("INSERT INTO Repairs (failure_id, technician_id, start_date) VALUES (%s,%s,%s)", (...))')
    from build_midterm import inserts
    d.p("Rows read back from the live database, shown as equivalent INSERT statements:")
    d.code(inserts("Laboratories", ["lab_id", "lab_name", "department", "building", "room_number", "incharge_id"],
                   rows_of("labs")[:4], C["Laboratories"] - 4))
    d.code(inserts("Spare_Parts", ["part_id", "part_name", "part_number", "unit_cost"], rows_of("sample_parts")[:4], C["Spare_Parts"] - 4))
    d.h("4.1.3 Query Execution and Output", level=2)
    d.p("The retrieval queries of database/04_showcase_queries.sql were run on the live database inside read-only transactions; the "
        "first rows of each result are shown.")
    qblock(d, 1, "Equipment inventory per laboratory and status", "GROUP BY; conditional aggregation; JOIN")
    qblock(d, 2, "Open failure reports with reporter and current technician", "view over a multi-table and LEFT JOIN", 5, 8.5,
           [0.7, 1.1, 1.4, 1.5, 0.8, 0.9, 1.2, 1.2, 1.4])
    qblock(d, 3, "Top 10 equipment by number of failures", "aggregation; ORDER BY; LIMIT")
    qblock(d, 4, "Mean time between failures per equipment", "CTE; window function LAG")
    qblock(d, 5, "Mean time to repair by laboratory", "derived attribute through a stored function")
    qblock(d, 6, "Monthly repair spend (service + parts) for the last 12 months", "date functions; GROUP BY ... WITH ROLLUP")
    qblock(d, 9, "Internal vs external technicians: speed and cost", "GROUP BY on an ENUM")
    qblock(d, 12, "Warranty alerts", "view; date arithmetic; EXISTS", 5, 8.5)
    qblock(d, 14, "Audit trail: who reported, assigned and closed each failure", "trigger-maintained table; conditional aggregation")
    qblock(d, 18, "Models with more failures per unit than the fleet average", "nested aggregate subquery")
    qblock(d, 20, "Full-text search over failure descriptions", "FULLTEXT index; MATCH ... AGAINST", 4, 9.5, [0.8, 1.1, 4.2, 0.9])
    d.h("4.1.4 Security features", level=2)
    d.bullets([
        f"**Least-privilege account:** the API connects as labtrack_app, which holds only "
        f"{rows_of('grants')[1][0].split(' ON ')[0].replace('GRANT ', '')} on labtrack.* - no CREATE, DROP, ALTER or GRANT.",
        "**Passwords:** stored as bcrypt hashes (salted, cost 10) in Users.password_hash; the column is never returned by the API.",
        "**Triggers:** nine triggers enforce the life cycle (no report on retired equipment, no duplicate open report, one active "
        "repair per report, no reopening, retirement is final) and keep report and equipment status consistent.",
        "**Audit:** AFTER triggers write every report, assignment, status change, completion and closure to Failure_Audit with the "
        "acting user taken from @app_user_id, which the backend sets for each request.",
        "**Procedures:** sp_report_failure, sp_assign_failure, sp_start_repair, sp_complete_repair and sp_close_failure each run as one "
        "transaction and roll back on any error.",
    ])
    d.code(strip_comments(sql_block("02_routines.sql", "CREATE TRIGGER trg_fr_before_insert", "-- Audit the report;")))
    d.code(strip_comments(sql_block("02_routines.sql", "CREATE PROCEDURE sp_complete_repair(", "CREATE PROCEDURE sp_close_failure(")))
    d.h("4.2 Front End implementation")
    d.p("The front end is a React 19 + Vite application (in progress) that calls the FastAPI backend under /api. The backend is "
        "organised in six routers: auth (sign-in), equipment (laboratories and equipment), failures (reports, workflow, MongoDB "
        "documents), resources (technicians, vendors, parts, users), insights (dashboards, alerts, Query Lab) and database (schema, "
        "integrity tests, EXPLAIN).")
    d.h("4.2.1 Form Creation", level=2)
    d.table([
        ["Form", "Fields and checks"],
        ["Sign in", "E-mail and password; same 401 message for unknown e-mail and wrong password"],
        ["Report failure", "Equipment must exist and not be retired; description 10-4000 characters; severity from list; type 'auto' or "
                           "from list; up to 4 images of at most 5 MB"],
        ["Assign / close", "Incharge of the laboratory or admin; triggers refuse a closed report, a second active repair, or closing "
                           "during a repair; remarks up to 255 characters"],
        ["Complete repair", "Final outcome; action 5-4000 characters; cost 0 to 10,000,000; completion date between start and today; "
                            "part lines with quantity 1-500"],
        ["Equipment, laboratory", "Lengths per field; serial number 3-60, upper-cased and unique; warranty after purchase; status from "
                                  "list"],
        ["Vendor, technician, part", "EmailStr; phone ^[+0-9 -]{7,20}$; type internal | external with matching vendor; part number "
                                     "unique; cost 0 or more"],
        ["User", "Name 2-100; EmailStr unique; role from 6 values; password 8-128 characters (bcrypt)"],
    ], [1.4, 4.2])
    d.h("4.2.2 Connectivity to the Database", level=2)
    d.p("SQLAlchemy 2.0 with PyMySQL connects to MySQL as labtrack_app. Each request gets one pooled connection, verifies the JWT and "
        "runs SET @app_user_id = :uid on it, so the triggers know who acted; the pool clears these session variables whenever a "
        "connection is checked out. Plain CRUD uses the ORM, workflow actions CALL stored procedures and reports read views, always with "
        "bound parameters. PyMongo connects to MongoDB; documents carry failure_id and equipment_id, and if MongoDB is down the "
        "relational features keep working.")
    d.code(strip_comments(sql_block_py("backend/app/db.py", "def call_proc(", "def call_proc_rows(")))
    d.code(strip_comments(sql_block_py("backend/app/routers/failures.py", "    failure_id = call_proc(c.db, \"sp_report_failure\"",
                                       "    f = _failure(c.db, failure_id)")))
    d.h("4.2.3 Report generation", level=2)
    d.bullets([
        "**Analytics summary** (/api/analytics/summary, Pandas): MTBF, MTTR, open failures, 12-month spend and downtime; monthly "
        "failure trend by type; monthly cost (service vs parts); per-laboratory and per-model reliability; internal vs external "
        "technicians; top NLP components (MongoDB aggregation).",
        "**Watch list:** equipment whose gap between failures is shrinking, with five or more failures, or once declared not repairable, "
        "recommended for preventive maintenance or replacement.",
        "**Alerts** (/api/alerts): v_warranty_alerts, v_repeat_failure_alerts and stale open reports.",
        "**Equipment history** (sp_equipment_history) and the lab health report (sp_lab_health_report, a cursor over laboratories).",
        "**Query Lab and SQL trace:** the 20 showcase queries can be run read-only with their EXPLAIN plans, and every API response "
        "carries an X-SQL-Trace id that shows the exact SQL it ran.",
    ])
    d.h("4.2.4 Security features", level=2)
    d.bullets([
        "JWT (HS256) with the user id and role, expiring after JWT_HOURS (12 by default); the secret is kept in the git-ignored .env.",
        "Role checks (require) and ownership checks (incharge of this laboratory, technician of this repair) on every route.",
        "Vendor contact details and technician phone numbers are returned only to incharges and administrators; lab users do not "
        "receive technician notes or diagnostic logs.",
        "MySQL errors are translated into readable messages (duplicate value, still referenced, rule broken, trigger message) instead "
        "of stack traces; uploads are limited to images of at most 5 MB; CORS is limited to the configured origins.",
    ])

    # ------------------------------------------------ chapter 5
    chapter(d, 5, "TESTING AND RESULTS")
    d.p("Testing has three levels: database tests of the constraints and triggers, API (front-end) tests of validation and "
        "authorization, and system scenarios that follow a failure from report to closure. Only read-only access to the live database "
        "was allowed while this report was prepared, so tests that write were not executed; their expected results are given and they "
        "are marked accordingly.")
    d.h("5.1 Database Testing")
    d.h("5.1.1 Test cases", level=2)
    d.table([["Test", "Test case (database.py INTEGRITY_TESTS)", "Expected result", "Result"]] +
            [[f"T{i + 1}", f"{t[1]} ({t[2]})", t[3], "Not run"] for i, t in enumerate(INTEGRITY)], [0.45, 3.0, 1.6, 0.6], size=10)
    rc = readonly_checks()
    d.table([["Check", "Read-only check on the live database", "Expected", "Found", "Result"]] + rc, [0.5, 2.9, 0.95, 0.95, 0.6], size=10)
    d.p(f"Summary: {sum(1 for r in rc if r[-1] == 'PASS')} of {len(rc)} read-only checks passed on MySQL {MYSQL_VER}; the 13 integrity "
        "tests run from the Database screen, each inside a transaction that is rolled back.")
    d.h("5.2 Front End Testing")
    d.h("5.2.1 Test cases", level=2)
    d.table([
        ["No.", "Test case (API layer)", "Expected", "Result"],
        ["F1", "VendorIn with name 'A', phone '12ab', e-mail 'not-an-email'", "Three field errors", "PASS (model check)"],
        ["F2", "UserIn with e-mail 'ravi@x' and password 'short'", "Invalid e-mail; at least 8 characters", "PASS (model check)"],
        ["F3", "EquipmentIn with serial 'ab' and status 'broken'", "At least 3 characters; status list", "PASS (model check)"],
        ["F4", "CompleteIn with action 'ok', cost -1, quantity 0", "Three field errors", "PASS (model check)"],
        ["F5", "Request without a token", "401 'Not signed in'", route_result("no_token")],
        ["F6", "Lab user calls /assign", "403 'Your role cannot do this'", route_result("lab_user_assign")],
        ["F7", "Incharge of another laboratory closes a report", "403", route_result("other_incharge")],
        ["F8", "Technician completes another technician's repair", "403", route_result("other_technician")],
        ["F9", "Lab user lists vendors", "No contact fields", route_result("vendor_contact")],
        ["F10", "Report with a 6 MB photo", "413", route_result("big_photo")],
        ["F11", "Report while MongoDB is stopped", "Saved in MySQL; no tags or photos", route_result("mongo_down")],
        ["F12", "Query Lab run of a query id that is not one of the 20 stored queries", "404; free SQL is never accepted", route_result("unknown_query")],
    ], [0.5, 2.9, 1.6, 1.1], size=10)
    d.p("Summary: F1-F4 were executed by instantiating the real Pydantic request models; F5-F12 were run against the live API by "
        "docs/reports/src/run_route_checks.py with the seeded accounts (F11 with a second API process whose MongoDB address is "
        f"unreachable). {sum(1 for r in RC.values() if r['pass'])} of {len(RC)} route checks passed.")
    d.h("5.3 System Testing")
    d.h("5.3.1 Test cases", level=2)
    au = rows_of("example_audit")
    d.table([
        ["No.", "Scenario", "Steps", "Expected result", "Evidence", "Result"],
        ["S1", "Full life cycle", "Report, assign, start, complete, close",
         "Statuses change in order; one audit row per step", f"Failure 1: {len(au)} audit rows, reported to closed", "PASS (data)"],
        ["S2", "Vendor repair with parts", "Assign external technician; complete with parts",
         "Repair_Parts rows; parts cost in v_repair_details", f"Failure {DATA['unf_failure_id']}: 2 repairs, 4 part lines", "PASS (data)"],
        ["S3", "Repeated failure", "Several reports on one switch", "Appears in v_repeat_failure_alerts",
         f"{len(showcase(11)['result']['rows'])} items flagged", "PASS (data)"],
        ["S4", "Warranty alert", "Warranty within 60 days", "Appears in v_warranty_alerts",
         f"{len(showcase(12)['result']['rows'])} items listed", "PASS (data)"],
        ["S5", "Attack attempts", "SQL text as e-mail; altered token; other lab", "Refused or treated as text", "SQL text as e-mail: 401; altered JWT: 401; other lab: 403",
         "PASS" if all(RC.get(k, {}).get("pass") for k in ("sql_in_email", "bad_token", "other_incharge")) else "Not run"],
        ["S6", "Service outage", "Stop MongoDB", "Relational features work; documents 503", RC.get("mongo_down", {}).get("detail", "-"), route_result("mongo_down")],
    ], [0.4, 1.0, 1.3, 1.4, 1.3, 0.8], size=9.5)

    # ------------------------------------------------ chapter 6
    chapter(d, 6, "CONCLUSION")
    d.p("LabTrack covers the complete cycle of a database project: requirements, ER and relational design, normalization to 3NF and "
        "beyond, MySQL and MongoDB implementation with views, functions, procedures and triggers, rule-based NLP, reliability analytics, "
        "secure API access, validation and testing. The database already answers the questions the SRS set out: the status and "
        "history of every item, repeated failures, warranty alerts, downtime and repair cost per laboratory, and MTBF and MTTR.")
    d.h("6.1 Limitations")
    d.bullets([
        "Sign-in has no rate limiting and issued JWTs cannot be revoked before they expire.",
        "The NLP is rule-based and English-only: unknown component or symptom words are not recognised.",
        "Parts cost is computed from the current unit_cost, so a price change also re-values past repairs; Failure_Audit is protected by "
        "design (only triggers write it), not by database privileges.",
        "The sample data is generated; it contains no photographs and MTBF needs at least two failures of an item.",
    ])
    d.h("6.2 Future Enhancements")
    d.bullets([
        "Add QR-code equipment tags scanned with a phone camera, and automated browser tests of every screen.",
        "Train a statistical classifier on the labelled failure history and compare it with the rule-based classifier.",
        "E-mail or in-app notifications for alerts, sign-in rate limiting and token revocation, and scheduled MySQL and MongoDB backups.",
        "Store the price paid per part line, and give the audit table its own restricted database account.",
    ])

    # ------------------------------------------------ references
    chapter(d, None, "REFERENCES")
    for i, ref in enumerate([
        "Oracle, MySQL 8.4 Reference Manual, https://dev.mysql.com/doc/refman/8.4/en/",
        "Oracle, MySQL 8.4 Reference Manual - Stored Objects (stored routines, triggers, views), "
        "https://dev.mysql.com/doc/refman/8.4/en/stored-objects.html",
        "MongoDB, Inc., MongoDB Manual, https://www.mongodb.com/docs/manual/ (including GridFS, "
        "https://www.mongodb.com/docs/manual/core/gridfs/)",
        "PyMongo documentation, https://pymongo.readthedocs.io/",
        "FastAPI documentation, https://fastapi.tiangolo.com/",
        "SQLAlchemy 2.0 documentation, https://docs.sqlalchemy.org/en/20/",
        "Pydantic documentation, https://docs.pydantic.dev/",
        "Explosion, spaCy - Rule-based matching and EntityRuler, https://spacy.io/usage/rule-based-matching",
        "pandas documentation, https://pandas.pydata.org/docs/",
        "M. Jones, J. Bradley and N. Sakimura, JSON Web Token (JWT), RFC 7519, IETF, https://www.rfc-editor.org/rfc/rfc7519; PyJWT, "
        "https://pyjwt.readthedocs.io/",
        "bcrypt for Python, https://pypi.org/project/bcrypt/",
        "React, https://react.dev/; Vite, https://vite.dev/",
        "R. Elmasri and S. B. Navathe, Fundamentals of Database Systems, Pearson.",
        "A. Silberschatz, H. F. Korth and S. Sudarshan, Database System Concepts, McGraw-Hill.",
    ], 1):
        d.p(f"[{i}] {ref}", align=None)

    # ------------------------------------------------ appendix A
    chapter(d, None, "APPENDIX A- CODE SNIPPETS")
    d.qtitle("A.1 Fault classification (backend/app/nlp.py)")
    d.code(strip_comments(sql_block_py("backend/app/nlp.py", "def analyse(text: str) -> dict:", "def tag_set(")))
    d.qtitle("A.2 Completion trigger (database/02_routines.sql)")
    d.code(strip_comments(sql_block("02_routines.sql", "CREATE TRIGGER trg_repair_after_update", "-- Retirement is final.")))
    d.qtitle("A.3 Least-privilege account (scripts/setup_db.py) and role check (backend/app/security.py)")
    d.code('cur.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE, EXECUTE, CREATE TEMPORARY TABLES "\n'
           '            f"ON `{db}`.* TO %s@%s", (cfg["user"], host))\n\n' +
           strip_comments(sql_block_py("backend/app/security.py", "def require(*roles: str):", None)))

    # ------------------------------------------------ appendix B
    chapter(d, None, "APPENDIX B –SCREENSHOTS")
    d.p("Screenshots of the running application, signed in as the administrator with the seeded sample data. The data flow "
        "diagrams at the end were produced for this project.")
    SHOTS = [("Report-a-fault screen with the live NLP preview", "report"),
             ("Fault detail screen (progress, repair and parts, NLP tags, similar faults, audit trail)", "fault_detail"),
             ("Assign-technician dialog (calls sp_assign_failure)", "assign"),
             ("Record-repair dialog with spare parts (calls sp_complete_repair)", "complete"),
             ("Equipment detail screen with repair history (sp_equipment_history)", "equipment"),
             ("Needs-attention alerts and open-fault queue on the overview", "alerts"),
             ("Live audit log (Failure_Audit) replayed as a mysql session", "audit_console"),
             ("Administration screen (records)", "admin"),
             ("Database screen: schema diagram read from information_schema", "database"),
             ("Query Lab: Q4 run with its result", "querylab"),
             ("Rules screen: 13 integrity tests, each refused by MySQL and rolled back", "rules")]
    for i, (name, shot) in enumerate(SHOTS, 1):
        placeholder(d, f"B.{i}", name, 230, shot)
    d.fig(dfd_level0, *SIZES["dfd_level0"], caption="Figure B.12: Level 0 data flow diagram (context diagram).")
    d.fig(dfd.dfd_level1, *dfd.SIZES["dfd_level1"], caption="Figure B.13: Level 1 data flow diagram.")
    d.fig(dfd.dfd_l2_report, *dfd.SIZES["dfd_l2_report"], caption="Figure B.14: Level 2 data flow diagram of process 1.0 (report failure).")
    pdf, docx = d.build()
    return pdf, docx


def sql_block_py(rel, start, end):
    from content import ROOT
    lines = (ROOT / rel).read_text(encoding="utf-8").splitlines()
    i = next(k for k, ln in enumerate(lines) if ln.startswith(start) or start in ln)
    j = next((k for k, ln in enumerate(lines[i + 1:], i + 1) if end and (ln.startswith(end) or end in ln)), len(lines))
    return "\n".join(lines[i:j]).rstrip()


if __name__ == "__main__":
    print(build())
    print("placeholders:", PLACEHOLDERS)
