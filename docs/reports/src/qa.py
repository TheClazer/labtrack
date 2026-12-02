"""Render output pages to PNG (and docx text check) and grep for leaked template content."""
import re, sys
from pathlib import Path
import pymupdf
from docx import Document
OUT = Path(__file__).resolve().parent.parent
SHOT = Path(sys.argv[2]) if len(sys.argv) > 2 else OUT / "src" / "qa"
SHOT.mkdir(exist_ok=True)
BAD = re.compile(r"VrikshaDB|Pratik|Nishanth|species|PostgreSQL|Flask|pgcrypto|vk_|Open-Meteo|(?-i:\bNone\b)|&lt;|&gt;|<b>|\*\*|~~", re.I)
for base in sys.argv[1].split(","):
    pdf = OUT / f"{base}.pdf"
    d = pymupdf.open(pdf)
    print(base, "pages:", len(d))
    for i, p in enumerate(d):
        t = p.get_text()
        for m in BAD.finditer(t):
            print(f"  LEAK p{i+1}: ...{t[max(0,m.start()-40):m.end()+40]!r}")
        p.get_pixmap(dpi=75).save(SHOT / f"{base}_p{i+1:02d}.png")
    dx = OUT / f"{base}.docx"
    if dx.exists():
        doc = Document(dx)
        txt = "\n".join(p.text for p in doc.paragraphs) + "\n".join(c.text for t in doc.tables for r in t.rows for c in r.cells)
        for m in BAD.finditer(txt):
            print(f"  DOCX LEAK: ...{txt[max(0,m.start()-40):m.end()+40]!r}")
        print("  docx tables:", len(doc.tables), "pictures:", len(doc.inline_shapes), "sections:", len(doc.sections))
