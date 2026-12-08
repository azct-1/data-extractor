"""
Command line entry point.

    python -m data_extractor samples/checkbox_form.docx
    python -m data_extractor samples/header_form.pdf --csv results.csv
    python -m data_extractor samples/checkbox_form.docx --debug
    python -m data_extractor --gui
"""

import argparse
import sys

from .docx_reader import UnreadableDocumentError
from .extractor import UnsupportedFileError, extract, format_report, save_csv, total


def main(argv=None):
    """Parse the arguments, run the extraction, print the report. Returns an exit code."""
    parser = argparse.ArgumentParser(
        prog="data_extractor",
        description="List the reference codes to ADD, REMOVE and UPDATE in a Word or PDF form.")
    parser.add_argument("file", nargs="?", help="a .docx, .docm or .pdf form")
    parser.add_argument("--csv", metavar="PATH", help="also save the results to a CSV file")
    parser.add_argument("--debug", action="store_true", help="show how each table was read")
    parser.add_argument("--gui", action="store_true", help="open the desktop window instead")
    args = parser.parse_args(argv)

    if args.gui:
        from .gui import run
        run()
        return 0
    if not args.file:
        parser.error("give a file to read, or use --gui")

    try:
        groups = extract(args.file, debug=args.debug)
    except (UnsupportedFileError, UnreadableDocumentError, FileNotFoundError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    print(format_report(groups))
    print(f"\n{total(groups)} code(s) found.")
    if args.csv:
        save_csv(groups, args.csv)
        print(f"Saved to {args.csv}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
