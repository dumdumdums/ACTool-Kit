"""The Plan's CSV buttons and windows ("Home and Plan", piece 6): "Import CSV…" and "Export CSV…" at the end of
the button row after a thin divider, on Weenies and on Other things. The rules are `core.plancsv`; this file is
the file pickers and the one window that shows what an import would do before it does anything.

All windows are made through `core.prompts` (the theme's outline sign, never Qt's own); the file pickers are
`QFileDialog`'s, as the other panels open them. A suite replaces `PlanTab.pick_save`, `pick_open` and
`ask_import`.
"""
import os

from PySide6.QtWidgets import QFileDialog, QMessageBox

from core import prompts

IMPORT, EXPORT = "Import CSV…", "Export CSV…"
IMPORT_TIP = "Read rows from a CSV file saved by Excel or Google Sheets: shown first, nothing changes until you confirm"
EXPORT_TIP = "Write this table to a CSV file Excel and Google Sheets open: one line a row, one column a field"
EXPORT_TITLE, IMPORT_TITLE = "Export CSV", "Import CSV"
FILTER = "CSV files (*.csv);;All files (*)"
DO_IMPORT, DONT = "Import", "Cancel"
SHOWN_LINES = 12                    # the problems named in the window itself; the rest under Show Details


def pick_save(parent, suggested):
    path, _ = QFileDialog.getSaveFileName(parent, EXPORT_TITLE, suggested, FILTER)
    return path or None


def pick_open(parent, start):
    path, _ = QFileDialog.getOpenFileName(parent, IMPORT_TITLE, start, FILTER)
    return path or None


def file_name(project, what):
    """'MyProject weenies.csv': spaces, never underscores."""
    return f"{project or 'Plan'} {what}.csv"


def import_box(parent, path, lines, can):
    """The window `ask_import` shows, not run: (box, the button that goes ahead or None). What the import would do is
    an ordinary question, so it wears the question sign; with nothing it can take
    (`can` False) it is a notice, kept with the outline warning sign."""
    head = f"{os.path.basename(path)}\n\n" + "\n".join(lines[:1 + SHOWN_LINES])
    more = lines[1 + SHOWN_LINES:]
    if more:
        head += f"\n… and {len(more)} more lines under Show Details."
    if can:
        box = QMessageBox(QMessageBox.Question, IMPORT_TITLE, head, QMessageBox.NoButton, parent)
    else:
        box = prompts.warning_box(parent, IMPORT_TITLE, head, QMessageBox.NoButton)
    if more or len(lines) > 1:
        box.setDetailedText("\n".join(lines))
    if not can:
        box.addButton(QMessageBox.Ok)
        return box, None
    go = box.addButton(DO_IMPORT, QMessageBox.AcceptRole)
    box.setDefaultButton(box.addButton(DONT, QMessageBox.RejectRole))
    return box, go


def ask_import(parent, path, lines, can):
    """Show what the import would do (`lines`, from `Result.lines`) and ask: True to go ahead. With nothing it can
    take (`can` False) the window only says so, with OK."""
    box, go = import_box(parent, path, lines, can)
    box.exec()
    return go is not None and box.clickedButton() is go
