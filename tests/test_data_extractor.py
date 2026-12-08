"""
Tests for Data Extractor. Run from the project folder with:

    python -m pytest

The rule tests use small strings, so they run instantly and need no files.
The end-to-end tests build the invented sample forms first.
"""

import os
import subprocess
import sys

import pytest

from data_extractor import extract
from data_extractor.pdf_reader import header_action, pairs_from_header_lines
from data_extractor.rules import (checked_action, final_filter, mask_detail_codes, read_rows,
                            selected_codes)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLES = os.path.join(ROOT, "samples")


# ---------------------------------------------------------------- rules


def test_checked_action_reads_the_checked_box():
    assert checked_action("☐ Add ☒ Delete ☐ Change") == "REMOVE"


def test_checked_action_ignores_words_that_only_start_with_add():
    # "Addison" begins with "Add" but is not the action box.
    assert checked_action("☒ Addison report") is None


def test_selected_codes_uses_each_codes_own_box():
    assert selected_codes("☒ 4821-QX ☐ 3302-AB") == ["4821-QX"]


def test_spaced_hyphen_is_normalized():
    assert selected_codes("☒ 2290 - C") == ["2290-C"]


def test_codes_in_notes_are_not_selected():
    text = mask_detail_codes("☒ 1185-HJ ␞ Notes: replaced by 1190-HJ")
    assert selected_codes(text) == ["1185-HJ"]


def test_final_filter_removes_duplicates_and_excluded_codes():
    assert final_filter(["X1042-AB", "5000-Z", "X1042-AB"]) == ["X1042-AB"]


def test_all_empty_action_boxes_reset_the_action():
    rows = ["☒ Add ☐ Delete ☐ Change", "☒ 1111-AA",
            "☐ Add ☐ Delete ☐ Change", "☒ 2222-BB"]
    assert read_rows(rows) == [("1111-AA", "ADD")]


def test_hidden_zero_width_space_does_not_break_action_detection():
    from data_extractor.rules import clean_text
    assert checked_action(clean_text("☒​ Change")) == "UPDATE"


# ---------------------------------------------------------------- PDF headings


@pytest.mark.parametrize("line, expected", [
    ("Codes to be Added", "ADD"),
    ("Codes to be Removed", "REMOVE"),
    ("Codes to be Updated", "UPDATE"),
    ("4821-QX  Sales summary", None),
    ("Sample form", None),
])
def test_header_action(line, expected):
    assert header_action(line) == expected


def test_archived_heading_switches_reading_off():
    lines = ["Codes to be Added", "1111-AA", "Archived codes", "9999-AA"]
    assert pairs_from_header_lines(lines) == [("1111-AA", "ADD")]


# ---------------------------------------------------------------- end to end


@pytest.fixture(scope="session", autouse=True)
def sample_files():
    """Build the sample forms once before the end-to-end tests run."""
    subprocess.run([sys.executable, os.path.join(SAMPLES, "make_samples.py")],
                   check=True, capture_output=True)


def test_word_sample_form():
    groups = extract(os.path.join(SAMPLES, "checkbox_form.docx"))
    assert groups == {
        "ADD": ["4821-QX", "7710-AB"],       # legacy boxes; unchecked 3302-AB left out
        "REMOVE": ["1185-HJ", "2290-C"],     # content controls; 1190-HJ in Notes left out
        "UPDATE": ["X1042-AB"],              # typed symbols; 5000-Z and duplicate left out
    }                                        # archived 9999-AA and unselected 6060-BB left out


def test_pdf_sample_form():
    pytest.importorskip("pdfplumber")
    path = os.path.join(SAMPLES, "header_form.pdf")
    if not os.path.exists(path):
        pytest.skip("reportlab not installed, so the sample PDF was not built")
    groups = extract(path)
    assert groups == {"ADD": ["4821-QX", "7710-AB"], "REMOVE": ["1185-HJ"],
                      "UPDATE": ["X1042-AB"]}


def test_unsupported_file_type():
    from data_extractor.extractor import UnsupportedFileError
    with pytest.raises(UnsupportedFileError):
        extract("notes.txt")


# ---------------------------------------------------------------- safety


def test_xml_bomb_is_refused(tmp_path):
    """A "billion laughs" document must be rejected, not expanded in memory."""
    import zipfile
    from data_extractor.docx_reader import UnreadableDocumentError
    bomb = ('<?xml version="1.0"?><!DOCTYPE d [<!ENTITY a "aaaaaaaaaa">'
            '<!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;">]><d>&b;</d>')
    path = tmp_path / "bomb.docx"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml", bomb)
    with pytest.raises(UnreadableDocumentError, match="unsafe XML"):
        extract(str(path))


def test_not_a_real_word_file_gives_a_clear_error(tmp_path):
    from data_extractor.docx_reader import UnreadableDocumentError
    path = tmp_path / "fake.docx"
    path.write_text("this is not a zip file")
    with pytest.raises(UnreadableDocumentError):
        extract(str(path))
