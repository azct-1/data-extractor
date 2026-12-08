"""
extractor.py - the one function the command line and the window both call.

    extract("form.docx")  ->  {"ADD": [...], "REMOVE": [...], "UPDATE": [...]}

It picks the right reader for the file type, runs the shared rules, and
returns the codes grouped by action with duplicates and excluded codes removed.
"""

import csv
import io
import os

from .docx_reader import read_tables
from .pdf_reader import read_pdf
from .rules import ACTIONS, group_by_action, is_skipped_section, read_rows

WORD_TYPES = (".docx", ".docm")

# Forms are small. A file over this size is refused before it is opened, so a
# huge or booby-trapped file can't freeze the computer.
MAX_FILE_BYTES = 100 * 1024 * 1024
SUPPORTED_TYPES = WORD_TYPES + (".pdf",)


class UnsupportedFileError(ValueError):
    """Raised when the file is not a Word or PDF document."""


def extract(path, debug=False):
    """Read the form at ``path`` and return its codes grouped by action."""
    extension = os.path.splitext(path)[1].lower()
    if extension not in SUPPORTED_TYPES:
        raise UnsupportedFileError(
            f"{os.path.basename(path)} is not a supported file. Use one of: "
            + ", ".join(SUPPORTED_TYPES))

    if os.path.getsize(path) > MAX_FILE_BYTES:      # also raises FileNotFoundError
        raise UnsupportedFileError(f"{os.path.basename(path)} is too large to be a form.")

    if extension == ".pdf":
        pairs = read_pdf(path, debug=debug)
    else:
        pairs = []
        for number, (heading, rows) in enumerate(read_tables(path), start=1):
            if is_skipped_section(heading):
                if debug:
                    print(f"table {number}: skipped (heading {heading!r})")
                continue
            table_pairs = read_rows(rows)
            if debug:
                print(f"table {number}: {len(table_pairs)} code(s)")
            pairs.extend(table_pairs)
    return group_by_action(pairs)


def total(groups):
    """How many codes were found across all actions."""
    return sum(len(codes) for codes in groups.values())


def format_report(groups):
    """Return the results as readable text, one action per block."""
    blocks = []
    for action in ACTIONS:
        codes = groups.get(action, [])
        body = "\n".join(f"  {code}" for code in codes) if codes else "  (none)"
        blocks.append(f"{action} ({len(codes)})\n{body}")
    return "\n\n".join(blocks)


def _write_csv(groups, handle):
    """Write the results to an open text handle as two columns: action, code."""
    writer = csv.writer(handle)
    writer.writerow(["action", "code"])
    for action in ACTIONS:
        for code in groups.get(action, []):
            writer.writerow([action, code])


def to_csv_text(groups):
    """Return the results as CSV text, without touching the disk.

    The web demo uses this so a recruiter's download is built in memory.

    >>> to_csv_text({"ADD": ["4821-QX"], "REMOVE": [], "UPDATE": []}).splitlines()
    ['action,code', 'ADD,4821-QX']
    """
    buffer = io.StringIO(newline="")
    _write_csv(groups, buffer)
    return buffer.getvalue()


def save_csv(groups, path):
    """Save the results as a two-column CSV file: action, code."""
    with open(path, "w", newline="", encoding="utf-8") as handle:
        _write_csv(groups, handle)
