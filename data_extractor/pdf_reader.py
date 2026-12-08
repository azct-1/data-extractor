"""
pdf_reader.py - read a PDF form into (code, action) pairs.

PDF forms come in two flavours:

1. Checkbox style - a Word form that was saved as PDF. The ☒ / ☐ symbols
   survive as text, so each line can go through the same rules as Word rows.

2. Header style - forms where each table sits under a heading such as
   "Codes to be Added", "Codes to be Removed" or "Codes to be Updated", and
   every code in that table gets the heading's action.

The reader looks at the text line by line (pdfplumber gives us the text of
each page), works out which style the document is, and reads it that way.
"""

import re

from .rules import (CODE_PATTERN, clean_text, is_skipped_section, mask_detail_codes,
                    normalize_code, read_rows)

# Words in a heading that tell us the action for the table below it.
# Checked in this order; the word must be a whole word ("\b").
_HEADER_ACTIONS = (
    ("REMOVE", re.compile(r"\b(removed?|removal|deleted?|deletions?|inactivated?)\b")),
    ("UPDATE", re.compile(r"\b(updated?|updates|changed?|changes|modified)\b")),
    ("ADD", re.compile(r"\b(added|adds?|additions?|new)\b")),
)

# A heading line starts with a word like "Codes" and has no code on it.
_HEADER_START = re.compile(r"^(codes?|reference\s+codes?|items?)\b", re.IGNORECASE)


def header_action(line):
    """Return the action a heading line announces, or None if it is not a heading.

    >>> header_action("Codes to be Removed")
    'REMOVE'
    >>> header_action("4821-QX  Monthly report") is None
    True
    """
    text = line.strip().lower()
    if not _HEADER_START.match(text) or CODE_PATTERN.search(line):
        return None
    for action, pattern in _HEADER_ACTIONS:
        if pattern.search(text):
            return action
    return None


def read_lines(path):
    """Return every text line of the PDF, page after page."""
    import pdfplumber  # imported here so Word-only users don't need it installed

    lines = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            lines.extend(clean_text(line) for line in text.splitlines())
    return lines


def is_checkbox_style(lines):
    """A PDF is checkbox style when it shows checked or unchecked action boxes."""
    joined = " ".join(lines)
    return bool(re.search(r"[☒☐]\s*(add|delete|change)\b", joined, re.IGNORECASE))


def pairs_from_header_lines(lines, debug=False):
    """Read header-style lines: every code takes the action of the heading above it.

    A heading containing a skip word (e.g. "Archived codes") switches reading
    off until the next heading.
    """
    pairs, action, skipping = [], None, False
    for line in lines:
        new_action = header_action(line)
        has_code = bool(CODE_PATTERN.search(line))
        # A line is a heading when it announces an action, starts like a
        # heading ("Codes ..."), or names a skipped section ("Archived codes").
        if new_action or (not has_code and (_HEADER_START.match(line.strip())
                                            or is_skipped_section(line))):
            action, skipping = new_action, is_skipped_section(line)
            if debug:
                print(f"heading: {line.strip()!r} -> {action}{' (skipped)' if skipping else ''}")
            continue
        if action is None or skipping or is_skipped_section(line):
            continue
        for match in CODE_PATTERN.finditer(mask_detail_codes(line)):
            pairs.append((normalize_code(*match.groups()), action))
    return pairs


def read_pdf(path, debug=False):
    """Return (code, action) pairs for a PDF form of either style."""
    lines = read_lines(path)
    if is_checkbox_style(lines):
        if debug:
            print("checkbox-style PDF")
        return read_rows(lines)
    if debug:
        print("header-style PDF")
    return pairs_from_header_lines(lines, debug=debug)
