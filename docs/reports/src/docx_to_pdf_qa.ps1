# QA helper: converts a .docx to PDF with Microsoft Word (read-only open) so the
# Word layout can be checked page by page. Usage: docx_to_pdf_qa.ps1 <in.docx> <out.pdf>
param([string]$In, [string]$Out)
$w = New-Object -ComObject Word.Application
$w.Visible = $false
try {
    $d = $w.Documents.Open($In, $false, $true)
    $d.ExportAsFixedFormat($Out, 17)
    $d.Close($false)
} finally { $w.Quit() }
