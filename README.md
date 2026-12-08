# Data Extractor

[![tests](https://github.com/azct-1/data-extractor/actions/workflows/tests.yml/badge.svg)](https://github.com/azct-1/data-extractor/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Security scans](https://img.shields.io/badge/bandit%20%7C%20pip--audit-clean-brightgreen)

**Pulls reference codes out of Word and PDF change-request forms and sorts them into ADD, REMOVE and UPDATE.**

People fill these forms in by hand. Each one is a set of tables where checkboxes show which codes are picked and what should happen to them. Before this tool existed, someone had to read every form line by line and retype the codes. That was slow and easy to get wrong.

> This is a public, generalized rebuild of an internal tool I designed and built at work. About 100 teammates used it, and leadership approved it for team rollout. The code was rewritten and simplified for this public version, and all business rules, names, codes and sample files here are invented.

## Try the live demo

**How to use it:** Pick a sample form from the menu (or upload your own .docx or .pdf) and click **Extract**. The codes appear sorted into ADD, REMOVE and UPDATE, and you can download them as a CSV.

The demo runs the same `extract()` function as the command line. Uploads are capped at 5 MB, read once, then deleted. The sample forms are invented. The demo's code is in [`demo/streamlit_app.py`](demo/streamlit_app.py).

## Highlights

- **Real users, real problem.** It replaced a manual, error-prone retyping step for a team of about 100.
- **Debugging from file internals.** I traced missing results down to how Word stores checkboxes in its XML (see [Debugging log](#debugging-log)).
- **Tested.** 29 automated tests, run on every push by GitHub Actions, covering each checkbox style, edge case, safety check and the web demo.
- **Secure by default.** Safe XML parsing, size limits, pinned dependencies and clean security scans.
- **Built to be read.** Every module and function is documented for the next developer.

## What it does

```
$ python -m data_extractor samples/checkbox_form.docx

ADD (2)
  4821-QX
  7710-AB

REMOVE (2)
  1185-HJ
  2290-C

UPDATE (1)
  X1042-AB

5 code(s) found.
```

- Reads **.docx / .docm** (Word) and **.pdf** files
- Sorts every selected code under its action: **ADD**, **REMOVE** or **UPDATE**
- Skips sections that shouldn't count, like an "Archived codes" table
- Ignores codes that are only *mentioned* in a "Notes:" cell
- Removes duplicates and excluded placeholder codes
- Has a command line, a small desktop window and CSV export

## Debugging log

The bugs worth telling. Each one shows what went wrong, why, how it was fixed, and the test that keeps it fixed.

### 1. Only 6 of 60+ codes found

- **Symptom:** On a real form, the tool listed 6 codes. The form had more than 60 checked.
- **Cause:** Word saves a checkbox in three different ways, and the reader only knew one of them:

  | Style | What's in the file | Where the checked state lives |
  |---|---|---|
  | Legacy form field (Word 97–2003) | `<w:ffData><w:checkBox><w:default w:val="1"/>` | An attribute. **No ☒ character at all** |
  | Content control (Word 2010+) | `<w14:checkbox><w14:checked w14:val="1"/>` + a drawn `☒` | An attribute *and* a symbol, so it can get counted twice |
  | Typed symbol | `<w:t>☒</w:t>` | The text itself |

  The reader only searched for the ☒ character, so it never saw legacy boxes. On top of that, a "skip this section" flag was set but never reset, so every table after the first skipped one was quietly thrown away.
- **How I found it:** I unzipped the .docx, read `word/document.xml` directly, and compared the boxes Word showed with what the XML actually held. I also added a `--debug` flag that prints how each table is read.
- **Fix:** `docx_reader.py` turns all three styles into the same two characters (☒ / ☐) in one place, so the rules only ever handle one format. The skip flag now belongs to one table only.
- **Proof:** the sample form uses all three styles. `test_word_sample_form` checks the exact result.

### 2. A checked box was ignored for no visible reason

- **Symptom:** "☒ Change" was clearly checked on screen, but the action wasn't picked up.
- **Cause:** Word had hidden a **zero-width space** (an invisible character) between the box and the word, which broke the pattern match.
- **Fix:** every piece of text goes through `clean_text()`, which strips invisible characters before any rule runs.
- **Proof:** `test_hidden_zero_width_space_does_not_break_action_detection`

### 3. "Archived" codes showing up in PDF results

- **Symptom:** In PDFs, codes listed under "Archived codes" were counted as UPDATE.
- **Cause:** the PDF reader only treated lines *starting* with "Codes…" as headings. "Archived codes" didn't match, so the previous heading's action carried on into the archived list.
- **Fix:** a line with no code that names a skipped section now counts as a heading that switches reading off.
- **Proof:** `test_archived_heading_switches_reading_off`

### Smaller ones

- **"Add" vs "Addison":** a checked item named "Addison report" was read as the action *Add*. Action words now match as whole words only.
- **Spaced hyphens:** people type `2290 - C` as often as `2290-C`, so both are normalized to `2290-C`.

## How it works

```
form.docx ──► docx_reader.py ──┐
                               ├──► rules.py ──► {"ADD": [...], "REMOVE": [...], "UPDATE": [...]}
form.pdf  ──► pdf_reader.py ───┘
```

| File | Job |
|---|---|
| `data_extractor/rules.py` | The shared rules. Works on plain text only, so it's easy to test |
| `data_extractor/docx_reader.py` | Opens the .docx (it's a zip of XML) and normalizes all checkbox styles |
| `data_extractor/pdf_reader.py` | Works out which kind of PDF it has (checkbox style, or headings like "Codes to be Added") and reads it that way |
| `data_extractor/extractor.py` | `extract(path)`, the single entry point that both interfaces call |
| `data_extractor/__main__.py` | Command line |
| `data_extractor/gui.py` | Desktop window (tkinter) |
| `samples/make_samples.py` | Builds the invented sample forms, with the Word file assembled by hand from XML so each checkbox style is visible |
| `tests/` | pytest suite, rule-level and end to end |

**How a code gets picked:** a code with its own checkbox counts only if that box is ☒. The table's action comes from a checked **Add / Delete / Change** box and carries down to the rows below it. A row where all three action boxes are empty resets it to "nothing selected."

## Design choices

- **One shape for the data.** Both readers turn their file into plain text, and all the rules work on that text. Adding a new file type means writing one reader, not new rules.
- **Rules live in one file.** The business rules are constants at the top of `rules.py`, so they can change without touching the logic.
- **Standard library first.** Word files are read with `zipfile` and XML parsing only, with no Word install and no heavy dependency.

## Run it

Requires Python 3.10+.

```bash
python -m pip install -r requirements.txt
python samples/make_samples.py                               # build the sample forms

python -m data_extractor samples/checkbox_form.docx          # Word form
python -m data_extractor samples/header_form.pdf             # PDF form
python -m data_extractor samples/checkbox_form.docx --debug  # show how each table was read
python -m data_extractor samples/checkbox_form.docx --csv results.csv
python -m data_extractor --gui                               # desktop window

python -m pytest                                             # run the tests
```

To run the web demo on your own computer (needs Python 3.11+):

```bash
python -m pip install -r demo/requirements.txt
streamlit run demo/streamlit_app.py
```

## Configuring the rules

The business rules are plain constants at the top of `data_extractor/rules.py`:

```python
EXCLUDED_SUFFIXES = {"Z"}                          # codes like 5000-Z are dropped
SKIP_SECTION_WORDS = ("archived", "out of scope")  # sections to ignore
DETAIL_LABELS = re.compile(r"(notes?|see also|replaces)\s*:", re.IGNORECASE)
```

## Security

- **No secrets, accounts or network access.** The tool only reads the file you give it, and nothing leaves your computer.
- **Safe XML parsing** with `defusedxml`, which refuses XML bombs and external-entity tricks hidden in a Word file.
- **Size limits** turn away huge files and zip bombs *before* they're unpacked (100 MB per file, 50 MB of unpacked XML).
- **Clear errors** for fake, damaged or unsafe files, instead of a crash.
- **Pinned dependencies**: exact versions, checked with `pip-audit` (no known vulnerabilities). The code is scanned with `bandit` (no issues) and `detect-secrets` (nothing found).

## What I'd add next

- Text recognition (OCR) for scanned PDFs and pictures pasted into forms (the internal version does this)
- A batch mode for a whole folder of forms
- Packaging as a one-click installer

## Tech

Python · `zipfile` + `defusedxml` for Word XML · `pdfplumber` for PDFs · `tkinter` · `pytest` · GitHub Actions
