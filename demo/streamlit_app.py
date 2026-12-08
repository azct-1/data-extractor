"""
streamlit_app.py - the live web demo for Data Extractor.

Run it locally with:

    python -m pip install -r demo/requirements.txt
    streamlit run demo/streamlit_app.py

It is a thin web front end. All the real work happens in data_extractor.extract(),
the same function the command line and the desktop window call, so the demo can
never drift from the tool it shows off.

Safety notes:
* No accounts, keys or network calls. The page only reads the file it is given.
* Uploads are capped at 5 MB (see .streamlit/config.toml) and limited to .docx,
  .docm and .pdf. The tool's own size limits and safe XML parsing still apply.
* An upload is written to a private temporary folder only long enough to read it,
  then deleted. Nothing is kept, logged or shared between visitors.
"""

import contextlib
import io
import os
import sys
import tempfile

import streamlit as st

# Make the data_extractor package importable when Streamlit runs this file from
# the demo/ folder (locally or on Streamlit Community Cloud).
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from data_extractor import extract, to_csv_text, total  # noqa: E402
from data_extractor.docx_reader import UnreadableDocumentError  # noqa: E402
from data_extractor.extractor import SUPPORTED_TYPES, UnsupportedFileError  # noqa: E402
from data_extractor.rules import ACTIONS  # noqa: E402

REPO_URL = "https://github.com/azct-1/data-extractor"
SAMPLES = {
    "Sample Word form (all 3 checkbox styles)": os.path.join(REPO_ROOT, "samples", "checkbox_form.docx"),
    "Sample PDF form (section headings)": os.path.join(REPO_ROOT, "samples", "header_form.pdf"),
}
HOW_TO_USE = (
    "Pick a sample form from the menu (or upload your own .docx or .pdf) and click "
    "**Extract**. The codes appear sorted into ADD, REMOVE and UPDATE, and you can "
    "download them as a CSV."
)
ACTION_HELP = {
    "ADD": "Codes to be added",
    "REMOVE": "Codes to be removed",
    "UPDATE": "Codes to be changed",
}


def run_extract(path):
    """Run the extractor and capture its --debug notes. Returns (groups, notes)."""
    notes = io.StringIO()
    with contextlib.redirect_stdout(notes):
        groups = extract(path, debug=True)
    return groups, notes.getvalue().strip()


def extract_upload(uploaded):
    """Read an uploaded file through a temporary folder that is deleted right after."""
    extension = os.path.splitext(uploaded.name)[1].lower()
    if extension not in SUPPORTED_TYPES:
        raise UnsupportedFileError("Please upload a .docx, .docm or .pdf file.")
    with tempfile.TemporaryDirectory() as folder:
        # A fixed file name: the visitor's own file name is never used as a path.
        path = os.path.join(folder, "upload" + extension)
        with open(path, "wb") as handle:
            handle.write(uploaded.getvalue())
        return run_extract(path)


def show_results(groups, notes, source_name):
    """Show the three action columns, the CSV download and the reading notes."""
    count = total(groups)
    st.success(f"Found {count} code{'s' if count != 1 else ''} in **{source_name}**.")

    columns = st.columns(len(ACTIONS))
    for column, action in zip(columns, ACTIONS):
        codes = groups.get(action, [])
        with column:
            st.metric(action, len(codes), help=ACTION_HELP[action])
            if codes:
                st.code("\n".join(codes), language=None)
            else:
                st.caption("None")

    st.download_button(
        "Download results as CSV",
        data=to_csv_text(groups),
        file_name="extracted_codes.csv",
        mime="text/csv",
    )

    with st.expander("See how the form was read"):
        st.caption("The same notes the command line prints with --debug.")
        st.code(notes or "(no notes)", language=None)


def main():
    st.set_page_config(page_title="Data Extractor demo", page_icon="📄", layout="centered")

    st.title("Data Extractor")
    st.write(
        "Pulls reference codes out of Word and PDF forms and sorts them into "
        "**ADD**, **REMOVE** and **UPDATE**."
    )
    st.info("**How to use this demo:** " + HOW_TO_USE)

    source = st.radio(
        "Choose a form",
        ["Use a sample form", "Upload my own"],
        horizontal=True,
        label_visibility="collapsed",
    )

    sample_name = uploaded = None
    if source == "Use a sample form":
        sample_name = st.selectbox("Sample form", list(SAMPLES))
        st.caption("The sample forms are invented. They contain no real data.")
    else:
        uploaded = st.file_uploader("Upload a form", type=[ext.lstrip(".") for ext in SUPPORTED_TYPES])
        st.caption(
            "Up to 5 MB. Your file is read once, then deleted. "
            "Please use test files, not documents with personal information."
        )

    if st.button("Extract", type="primary"):
        try:
            if sample_name:
                groups, notes = run_extract(SAMPLES[sample_name])
                show_results(groups, notes, sample_name)
            elif uploaded is not None:
                groups, notes = extract_upload(uploaded)
                show_results(groups, notes, uploaded.name)
            else:
                st.warning("Upload a file first, or switch to a sample form.")
        except (UnsupportedFileError, UnreadableDocumentError) as error:
            st.error(f"That file couldn't be read: {error}")

    st.divider()
    st.caption(
        f"A public rebuild of a tool I built at work. Code, tests and debugging log: "
        f"[{REPO_URL.removeprefix('https://')}]({REPO_URL})"
    )


# Streamlit runs this file as "__main__"; the guard lets tests import the helpers.
if __name__ == "__main__":
    main()
