"""
gui.py - a small desktop window built with tkinter (it ships with Python).

Buttons: Browse... / Extract / Copy all / Save CSV / Clear.
The window only handles clicks and display; all the real work happens in
extractor.extract(), the same function the command line uses.
"""

import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .extractor import SUPPORTED_TYPES, extract, format_report, save_csv, total
from .rules import ACTIONS


class DataExtractorApp:
    """The main window. ``self.groups`` holds the latest results."""

    def __init__(self, root):
        self.root = root
        self.groups = None
        root.title("Data Extractor")
        root.geometry("520x480")

        # --- file picker row ---
        top = ttk.Frame(root, padding=10)
        top.pack(fill="x")
        self.path_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.path_var).pack(side="left", fill="x", expand=True)
        ttk.Button(top, text="Browse...", command=self.browse).pack(side="left", padx=4)
        ttk.Button(top, text="Extract", command=self.run_extract).pack(side="left")

        # --- results area ---
        self.output = tk.Text(root, height=20, font=("Consolas", 11))
        self.output.pack(fill="both", expand=True, padx=10)

        # --- action buttons + status line ---
        bottom = ttk.Frame(root, padding=10)
        bottom.pack(fill="x")
        ttk.Button(bottom, text="Copy all", command=self.copy_all).pack(side="left")
        ttk.Button(bottom, text="Save CSV", command=self.save).pack(side="left", padx=4)
        ttk.Button(bottom, text="Clear", command=self.clear).pack(side="left")
        self.status = ttk.Label(bottom, text="Pick a form to start.")
        self.status.pack(side="right")

    def browse(self):
        """Let the user pick a form file."""
        patterns = " ".join(f"*{ext}" for ext in SUPPORTED_TYPES)
        path = filedialog.askopenfilename(filetypes=[("Forms", patterns)])
        if path:
            self.path_var.set(path)

    def run_extract(self):
        """Read the chosen file and show the grouped results."""
        path = self.path_var.get().strip()
        if not os.path.isfile(path):
            messagebox.showwarning("Data Extractor", "Pick a file first.")
            return
        try:
            self.groups = extract(path)
        except Exception as error:   # show any reading problem instead of crashing
            messagebox.showerror("Data Extractor", f"Could not read the file:\n{error}")
            return
        self.output.delete("1.0", "end")
        self.output.insert("end", format_report(self.groups))
        self.status.config(text=f"{total(self.groups)} code(s) found")

    def copy_all(self):
        """Copy every code, one per line, with no headings."""
        if not self.groups:
            return
        codes = [code for action in ACTIONS for code in self.groups[action]]
        self.root.clipboard_clear()
        self.root.clipboard_append("\n".join(codes))
        self.status.config(text=f"Copied {len(codes)} code(s)")

    def save(self):
        """Save the results to a CSV file the user names."""
        if not self.groups:
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv")
        if path:
            save_csv(self.groups, path)
            self.status.config(text="Saved")

    def clear(self):
        """Empty the results for the next form."""
        self.groups = None
        self.path_var.set("")
        self.output.delete("1.0", "end")
        self.status.config(text="Pick a form to start.")


def run():
    """Open the window and wait until it is closed."""
    root = tk.Tk()
    DataExtractorApp(root)
    root.mainloop()
