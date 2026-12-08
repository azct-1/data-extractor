"""
docx_reader.py - read a Word form (.docx or .docm) into table rows of plain text.

A .docx file is really a .zip archive. The visible document lives in
``word/document.xml``. We open it with the standard library only (zipfile +
ElementTree), so no Word installation and no third-party package are needed.

The hard part: Word has THREE different ways to store a checkbox
------------------------------------------------------------------
1. Legacy form field (Word 97-2003 style)::

       <w:ffData><w:checkBox><w:default w:val="1"/></w:checkBox></w:ffData>

   There is no ☒ character at all - the state is an attribute. ``<w:checked>``
   wins over ``<w:default>`` when both exist.

2. Content-control checkbox (Word 2010+)::

       <w14:checkbox><w14:checked w14:val="1"/></w14:checkbox>
       ... <w:t>☒</w:t>

   The state is stored as an attribute AND a symbol is drawn as text.

3. A plain symbol typed or pasted into the text: ``<w:t>☒</w:t>``.

Every style is converted to the same two characters, ☒ (checked) and ☐
(unchecked), so the rules in rules.py only ever deal with one format.
Missing style 1 and part of style 3 is what originally made the tool return
6 codes instead of the 60+ that were really on a form.
"""

import zipfile

# defusedxml is a drop-in replacement for the standard XML parser that refuses
# the known XML attacks: "billion laughs" (a tiny file that expands into
# gigabytes and freezes the computer) and external entities (XML that tries to
# read other files on your computer or call out to the internet).
from defusedxml import DefusedXmlException
from defusedxml import ElementTree as ET

from .rules import CELL_BREAK, clean_text, mask_detail_codes

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
W14 = "{http://schemas.microsoft.com/office/word/2010/wordml}"

# Symbols different fonts use for a checked / unchecked box. They are all
# mapped to the standard pair.
CHECKED_SYMBOLS = {"☒", "☑", "☒", "☑"}
UNCHECKED_SYMBOLS = {"☐", "☐"}


# A real form's document.xml is well under 5 MB. Anything far bigger is either
# not a form or a "zip bomb" (a small zip that unpacks to a huge file), so it
# is refused before it is unpacked into memory.
MAX_XML_BYTES = 50 * 1024 * 1024


class UnreadableDocumentError(ValueError):
    """Raised when a file is not a valid Word document or is suspiciously large."""


def load_document_xml(path):
    """Open the Word file and return the root XML element of the main document.

    Safety checks, in order:
    1. The file must be a real zip archive containing word/document.xml.
    2. Its unpacked size is read from the zip's table of contents and checked
       against MAX_XML_BYTES *before* anything is unpacked.
    3. The XML is parsed with defusedxml (see the import above).
    """
    try:
        with zipfile.ZipFile(path) as archive:
            info = archive.getinfo("word/document.xml")
            if info.file_size > MAX_XML_BYTES:
                raise UnreadableDocumentError(
                    f"{path} is too large to be a form ({info.file_size:,} bytes unpacked).")
            return ET.fromstring(archive.read(info))
    except (zipfile.BadZipFile, KeyError, ET.ParseError) as error:
        raise UnreadableDocumentError(f"{path} is not a valid Word document.") from error
    except DefusedXmlException as error:
        raise UnreadableDocumentError(
            f"{path} contains unsafe XML and was not opened.") from error


def _is_on(element):
    """A Word on/off attribute: missing value means on; "0"/"false"/"off" mean off."""
    if element is None:
        return False
    value = element.get(W + "val", element.get(W14 + "val", "1"))
    return value.lower() not in ("0", "false", "off")


def legacy_checkbox_symbol(ff_data):
    """Return '☒' or '☐' for a legacy form-field checkbox, or None if the
    <w:ffData> element is some other kind of form field (e.g. a text field)."""
    box = ff_data.find(W + "checkBox")
    if box is None:
        return None
    checked = box.find(W + "checked")
    state = _is_on(checked) if checked is not None else _is_on(box.find(W + "default"))
    return "☒" if state else "☐"


def element_text(element):
    """Return all the text inside ``element`` in document order.

    * <w:t> text runs are kept as they are (with box symbols normalized).
    * Legacy checkboxes become ☒ / ☐.
    * Content-control checkboxes use their stored state, and the symbol Word
      drew for them is skipped so the box is not counted twice.
    * The start of every table cell is marked with CELL_BREAK.
    """
    pieces = []
    skip_next_symbol = False
    for node in element.iter():
        if node.tag == W + "tc":
            pieces.append(CELL_BREAK)
        elif node.tag == W + "ffData":
            symbol = legacy_checkbox_symbol(node)
            if symbol:
                pieces.append(symbol)
        elif node.tag == W14 + "checkbox":
            pieces.append("☒" if _is_on(node.find(W14 + "checked")) else "☐")
            skip_next_symbol = True
        elif node.tag == W + "t" and node.text:
            text = node.text
            if skip_next_symbol and text.strip() and text.strip()[0] in CHECKED_SYMBOLS | UNCHECKED_SYMBOLS:
                text = text.strip()[1:]       # drop the drawn symbol, keep any label after it
                skip_next_symbol = False
            for symbol in CHECKED_SYMBOLS:
                text = text.replace(symbol, "☒")
            for symbol in UNCHECKED_SYMBOLS:
                text = text.replace(symbol, "☐")
            pieces.append(text)
    return mask_detail_codes(clean_text(" ".join(pieces)))


def read_tables(path):
    """Return the document's tables as a list of ``(heading, rows)`` pairs.

    * ``heading`` is the last non-empty paragraph above the table (often the
      section title, e.g. "Archived codes"), or "" if there is none.
    * ``rows`` is the list of row texts.

    Only top-level tables are returned (``findall`` looks at direct children
    only); a table nested inside a cell is read as part of that cell's text,
    which is what a person reading the form would expect.
    """
    body = load_document_xml(path).find(W + "body")
    tables, heading = [], ""
    for child in body:                       # body children are in page order
        if child.tag == W + "p":
            text = element_text(child).strip()
            if text:
                heading = text
        elif child.tag == W + "tbl":
            rows = [element_text(row) for row in child.findall(W + "tr")]
            tables.append((heading, rows))
            heading = ""                      # a heading belongs to one table
    return tables
