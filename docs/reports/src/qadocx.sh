#!/bin/sh
# usage: qadocx.sh Base  -> converts docx with Word into scratch dir and makes a montage
S='C:\Users\RAYYAN~1\AppData\Local\Temp\claude\40accad2a0cfd53f\a63a670f-d229-4b9e-9349-2bdd807826b5\scratchpad'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File docx_to_pdf_qa.ps1 "D:/Work/harshadbms/docs/reports/$1.docx" "$S/$1_docx.pdf" && \
../../.venv/Scripts/python.exe -c "
import pymupdf,sys
d=pymupdf.open(sys.argv[1]); n=len(d); print('docx pages', n)
cols=4; pages=list(range(n))
for k in range(0,n,8):
    sub=pages[k:k+8]
    pix=[d[i].get_pixmap(dpi=40) for i in sub]
    w=max(p.width for p in pix); h=max(p.height for p in pix)
    rows=(len(pix)+cols-1)//cols
    M=pymupdf.open(); pg=M.new_page(width=w*cols,height=h*rows)
    for j,p in enumerate(pix):
        r=pymupdf.Rect((j%cols)*w,(j//cols)*h,(j%cols)*w+p.width,(j//cols)*h+p.height); pg.insert_image(r,pixmap=p); pg.draw_rect(r,color=(1,0,0))
    pg.get_pixmap(dpi=72).save(sys.argv[1][:-4]+f'_m{k//8+1}.png')
" "$S/$1_docx.pdf"
