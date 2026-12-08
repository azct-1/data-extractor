"""
rules.py - the text rules every document goes through, no matter its file type.

Word and PDF readers turn a document into plain text (with checkboxes written as
the characters ☒ = checked and ☐ = unchecked). Everything in this module works on
that plain text, which is why it can be tested without any real files.

Vocabulary used throughout the project
--------------------------------------
reference code : the ID we are hunting for, e.g. ``4821-QX`` or ``X1042-AB``.
action         : what the form asks for that code: ADD, REMOVE or UPDATE.
action box     : a checkbox labelled "Add", "Delete" or "Change" on a form row.
"""

import re

# ---------------------------------------------------------------------------
# Reference codes
# ---------------------------------------------------------------------------

# A reference code is 1-5 digits, a hyphen, then 1-3 capital letters.
# An optional leading "X" marks a custom code (X1042-AB).
# Spaces around the hyphen are allowed because forms are typed by people and
# "4821 - QX" shows up as often as "4821-QX".
CODE_PATTERN = re.compile(r"\b(X?\d{1,5})\s*-\s*([A-Z]{1,3})\b")

# Codes whose letter part is exactly one of these are dropped from results.
# (In the original tool this was a business rule; here it is a configurable
# example: "Z" codes are placeholders that should never be acted on.)
EXCLUDED_SUFFIXES = {"Z"}

# A section of the form whose heading contains any of these words is skipped
# entirely, e.g. an "Archived codes" table kept only for history.
SKIP_SECTION_WORDS = ("archived", "out of scope")

# Text after one of these labels describes a code; any code mentioned there is
# context, not a selection ("Notes: replaces 1200-AB").
DETAIL_LABELS = re.compile(r"(notes?|see also|replaces)\s*:", re.IGNORECASE)

# Readers put this character where one table cell ends and the next begins, so
# a "Notes:" stretch can stop at the end of its own cell.
CELL_BREAK = "␞"

# ---------------------------------------------------------------------------
# Actions
# ---------------------------------------------------------------------------

ACTIONS = ("ADD", "REMOVE", "UPDATE")

# The word printed next to a checked action box -> the action we report.
ACTION_WORDS = {"add": "ADD", "delete": "REMOVE", "change": "UPDATE"}

CHECKBOX = re.compile(r"(☒|☐)")

# "\b" (word boundary) matters: without it a checked item called "Addison
# report" would be read as the action "Add".
ACTION_WORD = re.compile(r"\s*(add|delete|change)\b", re.IGNORECASE)

ALL_ACTION_BOXES_EMPTY = re.compile(
    r"☐\s*add\b.*?☐\s*delete\b.*?☐\s*change\b", re.IGNORECASE | re.DOTALL
)

# Zero-width characters Word sometimes hides inside text (for example right
# before "Add"). They are invisible on screen but break the regexes above, so
# they are removed first. This was the cause of a real "missing results" bug.
_INVISIBLE = dict.fromkeys((0x200B, 0x200C, 0x200D, 0x2060, 0xFEFF))


def clean_text(text):
    """Return ``text`` as a string with invisible zero-width characters removed."""
    return str(text or "").translate(_INVISIBLE)


def normalize_code(digits, letters):
    """Join the two regex groups into the standard form: ('4821', 'QX') -> '4821-QX'."""
    return f"{digits}-{letters}"


def mask_detail_codes(text):
    """Hide codes that only appear inside "Notes:"-style descriptions.

    A detail stretch runs from its label to the end of the table cell or the
    next checkbox, whichever comes first. Codes inside it become "[detail]" so
    later steps never count them. Cell-break markers are turned into spaces.

    >>> mask_detail_codes("☒ 4821-QX Notes: replaces 1200-AB")
    '☒ 4821-QX Notes: replaces [detail]'
    """
    text = str(text or "")
    parts, pos = [], 0
    for label in DETAIL_LABELS.finditer(text):
        if label.start() < pos:           # already inside an earlier stretch
            continue
        stop = re.compile("[" + CELL_BREAK + "☒☐]").search(text, label.end())
        end = stop.start() if stop else len(text)
        parts.append(text[pos:label.end()])
        parts.append(CODE_PATTERN.sub("[detail]", text[label.end():end]))
        pos = end
    parts.append(text[pos:])
    return "".join(parts).replace(CELL_BREAK, " ")


def is_skipped_section(text):
    """True when the text belongs to a section that should be ignored."""
    lower = text.lower()
    return any(word in lower for word in SKIP_SECTION_WORDS)


def checked_action(text):
    """Return the action ('ADD', 'REMOVE', 'UPDATE') of the first *checked*
    action box in the text, or None when no action box is checked.

    The text is split on checkbox characters, so ``parts`` alternates between
    plain text and a box: [text, box, text, box, text...]. For every checked
    box we look at the words right after it.
    """
    parts = CHECKBOX.split(text)
    for i in range(1, len(parts) - 1, 2):
        if parts[i] == "☒":
            word = ACTION_WORD.match(parts[i + 1])
            if word:
                return ACTION_WORDS[word.group(1).lower()]
    return None


def all_action_boxes_empty(text):
    """True when a row shows Add, Delete and Change boxes with none checked."""
    return bool(ALL_ACTION_BOXES_EMPTY.search(text))


def selected_codes(text, include_unboxed=False):
    """Return the codes in ``text`` that are selected.

    How "selected" is decided:
    * A code controlled by its own checkbox (the nearest box before it) counts
      only if that box is checked (☒).
    * An action box (☒ Add) is *not* a code's own box - it applies to the
      whole row - so it is ignored here.
    * A code with no box of its own counts only when ``include_unboxed`` is
      True (used for rows whose action box is already checked).
    """
    # (position, is_checked) for every box, last box first so ``next`` below
    # finds the closest box *before* a code.
    boxes = [(m.start(), m.group(1) == "☒") for m in CHECKBOX.finditer(text)][::-1]
    found = []
    for match in CODE_PATTERN.finditer(text):
        box = next((b for b in boxes if b[0] < match.start()), None)
        if box is not None and ACTION_WORD.match(text, box[0] + 1, match.start()):
            box = None  # that box is an action box, not this code's own box
        is_selected = box[1] if box is not None else include_unboxed
        if is_selected:
            found.append(normalize_code(*match.groups()))
    return found


def final_filter(codes):
    """Remove excluded codes and duplicates while keeping the original order.

    ``dict.fromkeys`` keeps the first time each code appears, which is an easy
    way to de-duplicate without sorting.
    """
    kept = (c for c in codes if c.split("-")[1] not in EXCLUDED_SUFFIXES)
    return list(dict.fromkeys(kept))


def read_rows(rows):
    """Turn the rows of one table into (code, action) pairs.

    ``rows`` is a list of row texts in reading order. The table's action can be
    set by one row (☒ Add) and then applies to the rows under it, until another
    row checks a different action or shows all three action boxes empty.
    """
    pairs = []
    current_action = None
    for row in rows:
        if is_skipped_section(row):
            continue
        row_action = checked_action(row)
        if row_action:
            current_action = row_action
        elif all_action_boxes_empty(row):
            current_action = None        # a new, unselected set of boxes
        if current_action is None:
            continue
        # Codes on the same row as a checked action box need no box of their own.
        pairs.extend((code, current_action)
                     for code in selected_codes(row, include_unboxed=bool(row_action)))
    return pairs


def group_by_action(pairs):
    """Turn (code, action) pairs into {'ADD': [...], 'REMOVE': [...], 'UPDATE': [...]},
    filtered and de-duplicated."""
    groups = {action: [] for action in ACTIONS}
    for code, action in pairs:
        groups[action].append(code)
    return {action: final_filter(codes) for action, codes in groups.items()}
