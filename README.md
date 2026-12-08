# Data Extractor

**Pulls reference codes out of Word and PDF change-request forms and sorts them into ADD, REMOVE and UPDATE.**

People fill these forms in by hand. Each one is a set of tables where checkboxes show which codes are picked and what should happen to them. Before this tool existed, someone had to read every form line by line and retype the codes. That was slow and easy to get wrong.

> This is a public, generalized rebuild of an internal tool I designed and built at work. About 100 teammates used it, and leadership approved it for team rollout. The code was rewritten and simplified for this public version, and all business rules, names, codes and sample files here are invented.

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

## The interesting problem: Word has three kinds of checkbox

The first version found **6 codes on a form that had 60+**. The cause was that Word saves a checkbox in three completely different ways:

| Style | What's in the file | Where the checked/unchecked state lives |
|---|---|---|
| Legacy form field (Word 97–2003) | `<w:ffData><w:checkBox><w:default w:val="1"/>` | An attribute. **No ☒ character at all.** |
| Content control (Word 2010+) | `<w14:checkbox><w14:checked w14:val="1"/>` + a drawn `☒` | An attribute *and* a symbol, so it can get counted twice |
| Typed symbol | `<w:t>☒</w:t>` | The text itself |

The original reader only looked for the ☒ character, so it never saw style 1. On top of that, a "currently in a skipped section" flag never got reset, which quietly threw away every table after the first skipped one.

The fix was to turn **every** style into the same two characters (☒ / ☐) in one place, `docx_reader.py`. After that, the selection rules only deal with one format. Each of these cases now has its own test.

Other real-world issues handled:
- **Invisible zero-width spaces** that Word hides before words like "Change". They're invisible on screen, but they break pattern matching.
- **"Add" vs "Addison"**: action words are matched as whole words only.
- **Spaced hyphens** (`2290 - C`) are normalized to `2290-C`.

## How it works

```
form.docx ──► docx_reader.py ──┐
                               ├──► rules.py ──► {"ADD": [...], "REMOVE": [...], "UPDATE": [...]}
form.pdf  ──► pdf_reader.py ───┘
```

| File | Job |
|---|---|
| `data_extractor/rules.py` | The shared rules. Works on plain text only, so it's easy to test |
| `data_extractor/docx_reader.py` | Opens the .docx (it's a zip of XML) using only Python's standard library and normalizes all checkbox styles |
| `data_extractor/pdf_reader.py` | Works out which kind of PDF it has (checkbox style, or headings like "Codes to be Added") and reads it that way |
| `data_extractor/extractor.py` | `extract(path)`, the single entry point that both interfaces call |
| `data_extractor/__main__.py` | Command line |
| `data_extractor/gui.py` | Desktop window (tkinter) |
| `samples/make_samples.py` | Builds the invented sample forms, with the Word file assembled by hand from XML so each checkbox style is visible |
| `tests/` | pytest suite, rule-level and end to end |

**How a code gets picked:** a code with its own checkbox counts only if that box is ☒. The table's action comes from a checked **Add / Delete / Change** box and carries down to the rows below it. A row where all three action boxes are empty resets it to "nothing selected."

## Run it

Requires Python 3.9+.

```bash
python -m pip install -r requirements.txt
python samples/make_samples.py                         # build the sample forms

python -m data_extractor samples/checkbox_form.docx          # Word form
python -m data_extractor samples/header_form.pdf             # PDF form
python -m data_extractor samples/checkbox_form.docx --debug  # show how each table was read
python -m data_extractor samples/checkbox_form.docx --csv results.csv
python -m data_extractor --gui                               # desktop window

python -m pytest                                       # run the tests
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

Python · `zipfile` + `defusedxml` for Word XML · `pdfplumber` for PDFs · `tkinter` · `pytest`
