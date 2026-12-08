"""
make_samples.py - build the made-up sample forms used by the demo and the tests.

Every code, name and description here is invented. Run it from the project folder:

    python samples/make_samples.py

It writes:
    samples/checkbox_form.docx   Word form using all three checkbox styles
    samples/header_form.pdf      PDF form where headings set the action (needs reportlab)

The Word file is assembled by hand from XML so you can see exactly what Word
stores for each kind of checkbox (see docx_reader.py for the explanation).
"""

import os
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
W14_NS = "http://schemas.microsoft.com/office/word/2010/wordml"

# ---------------------------------------------------------------------------
# Small XML builders. Each returns a string of WordprocessingML.
# ---------------------------------------------------------------------------


def text(value):
    """A run of plain text."""
    return f'<w:r><w:t xml:space="preserve">{value}</w:t></w:r>'


def legacy_box(checked):
    """Style 1: legacy form-field checkbox - no symbol, state in <w:default>."""
    return ('<w:r><w:fldChar w:fldCharType="begin"><w:ffData><w:checkBox>'
            f'<w:default w:val="{1 if checked else 0}"/>'
            '</w:checkBox></w:ffData></w:fldChar></w:r>')


def content_control_box(checked):
    """Style 2: Word 2010+ content control - state attribute plus a drawn symbol."""
    symbol = "☒" if checked else "☐"
    return ('<w:sdt><w:sdtPr><w14:checkbox>'
            f'<w14:checked w14:val="{1 if checked else 0}"/>'
            '</w14:checkbox></w:sdtPr>'
            f'<w:sdtContent>{text(symbol)}</w:sdtContent></w:sdt>')


def symbol_box(checked):
    """Style 3: a box symbol typed straight into the text."""
    return text("☒" if checked else "☐")


def para(*runs):
    """A paragraph made of runs."""
    return "<w:p>" + "".join(runs) + "</w:p>"


def cell(*runs):
    """A table cell holding one paragraph."""
    return "<w:tc>" + para(*runs) + "</w:tc>"


def row(*cells):
    """A table row."""
    return "<w:tr>" + "".join(cells) + "</w:tr>"


def table(*rows):
    """A table."""
    return "<w:tbl>" + "".join(rows) + "</w:tbl>"


def action_boxes(box, add=False, delete=False, change=False):
    """One cell with the three action boxes drawn in the given checkbox style."""
    return cell(box(add), text(" Add  "), box(delete), text(" Delete  "),
                box(change), text(" Change"))


# ---------------------------------------------------------------------------
# The sample Word form
# ---------------------------------------------------------------------------


def build_document_xml():
    """Return the full word/document.xml for the sample form."""
    body = [
        para(text("Sample Change Request Form (all data invented)")),

        # Table 1 - legacy boxes. Add is checked; two codes picked, one not.
        para(text("Section 1 - Monthly reports")),
        table(
            row(action_boxes(legacy_box, add=True)),
            row(cell(legacy_box(True), text(" 4821-QX")), cell(text("Sales summary"))),
            row(cell(legacy_box(True), text(" 7710-AB")), cell(text("Inventory snapshot"))),
            row(cell(legacy_box(False), text(" 3302-AB")), cell(text("Not selected"))),
        ),

        # Table 2 - content-control boxes. Delete is checked.
        # The Notes cell mentions a code that must NOT be listed.
        para(text("Section 2 - Retired reports")),
        table(
            row(action_boxes(content_control_box, delete=True)),
            row(cell(content_control_box(True), text(" 1185-HJ")),
                cell(text("Notes: replaced by 1190-HJ"))),
            row(cell(content_control_box(True), text(" 2290 - C")), cell(text("Spaced hyphen"))),
        ),

        # Table 3 - typed symbols, Change checked. Includes:
        #   * a zero-width space hidden before "Change" (a real-world Word quirk)
        #   * a placeholder "Z" code that the rules exclude
        #   * a duplicate code
        para(text("Section 3 - Report updates")),
        table(
            row(cell(symbol_box(False), text(" Add  "), symbol_box(False), text(" Delete  "),
                     symbol_box(True), text("​ Change"))),
            row(cell(symbol_box(True), text(" X1042-AB")), cell(text("Custom code"))),
            row(cell(symbol_box(True), text(" 5000-Z")), cell(text("Placeholder - excluded"))),
            row(cell(symbol_box(True), text(" X1042-AB")), cell(text("Duplicate - listed once"))),
        ),

        # Table 4 - an archived section: everything checked, but all skipped.
        para(text("Archived codes (history only)")),
        table(
            row(action_boxes(symbol_box, add=True)),
            row(cell(symbol_box(True), text(" 9999-AA")), cell(text("Should never appear"))),
        ),

        # Table 5 - action boxes all empty: nothing here is selected.
        para(text("Section 5 - Proposed")),
        table(
            row(action_boxes(symbol_box)),
            row(cell(symbol_box(True), text(" 6060-BB")), cell(text("No action chosen"))),
        ),
    ]
    return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<w:document xmlns:w="{W_NS}" xmlns:w14="{W14_NS}"><w:body>'
            + "".join(body) + "</w:body></w:document>")


CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Override PartName="/word/document.xml" '
    'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
    '</Types>')

ROOT_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" '
    'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
    'Target="word/document.xml"/></Relationships>')


def write_docx(path):
    """Write the sample Word form to ``path``."""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", CONTENT_TYPES)
        archive.writestr("_rels/.rels", ROOT_RELS)
        archive.writestr("word/document.xml", build_document_xml())


# ---------------------------------------------------------------------------
# The sample PDF form (header style)
# ---------------------------------------------------------------------------

PDF_LINES = [
    "Sample Change Request Form (all data invented)",
    "",
    "Codes to be Added",
    "4821-QX   Sales summary",
    "7710-AB   Inventory snapshot   Notes: see also 1000-AB",
    "",
    "Codes to be Removed",
    "1185-HJ   Old regional report",
    "",
    "Codes to be Updated",
    "X1042-AB  Custom dashboard",
    "5000-Z    Placeholder (excluded by rule)",
    "",
    "Archived codes",
    "9999-AA   History only",
]


def write_pdf(path):
    """Write the header-style sample PDF. Returns False if reportlab is missing."""
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen import canvas
    except ImportError:
        return False
    page = canvas.Canvas(path, pagesize=letter)
    y = 740
    for line in PDF_LINES:
        page.setFont("Helvetica-Bold" if line.startswith(("Codes", "Archived")) else "Helvetica", 11)
        page.drawString(72, y, line)
        y -= 18
    page.save()
    return True


if __name__ == "__main__":
    docx_path = os.path.join(HERE, "checkbox_form.docx")
    write_docx(docx_path)
    print(f"wrote {docx_path}")
    pdf_path = os.path.join(HERE, "header_form.pdf")
    if write_pdf(pdf_path):
        print(f"wrote {pdf_path}")
    else:
        print("skipped the PDF (pip install reportlab to build it)")
