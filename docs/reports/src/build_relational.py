"""LabTrack_Relational_Schema.pdf / .docx - follows VrikshaDB_Relational_Schema.pdf (one landscape page, no footer)."""
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas

from common import OUT, SRC, Cv, diagram_png
from diagrams import relational_page

W, H = landscape(A4)


def build():
    pdf = OUT / "LabTrack_Relational_Schema.pdf"
    c = canvas.Canvas(str(pdf), pagesize=(W, H))
    c.setTitle("Relational Schema: LabTrack")
    c.setAuthor("Harsha Nyamagouda, Ishan Aditya")
    relational_page(Cv(c, H))
    c.showPage()
    c.save()

    png = diagram_png(relational_page, W, H, SRC / "figures" / "LabTrack_Relational_Schema_page.png", dpi=250)
    doc = Document()
    sec = doc.sections[0]
    sec.orientation = WD_ORIENT.LANDSCAPE
    sec.page_width, sec.page_height = Pt(W), Pt(H)
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(sec, side, Pt(8))
    sec.header_distance = sec.footer_distance = Pt(0)
    p = doc.paragraphs[0] if doc.paragraphs else doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(0)
    p.add_run().add_picture(str(png), width=Pt(W - 20))
    doc.core_properties.title = "Relational Schema: LabTrack"
    doc.core_properties.author = "Harsha Nyamagouda, Ishan Aditya"
    docx = OUT / "LabTrack_Relational_Schema.docx"
    doc.save(str(docx))
    return pdf, docx


if __name__ == "__main__":
    print(build())
