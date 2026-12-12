"""The question put when a range runs into numbers already taken: its text, and the
question itself with its three answers - leave those numbers out (EXCLUDE), add the
whole range anyway (KEEP), or Cancel (None).

Shared by the Project panel's Add range and the GitHub pane's steps that take a repo's
project file (Attach, Get the latest, a whole project stepped back), so both ask in
the same words. Moved here from the Project panel's `ranges.py` unchanged when the
GitHub drop-down left that panel for the GitHub pane (`core/githubpane.py`).
"""
from PySide6.QtWidgets import QMessageBox

from core import projects as pj
from core.prompts import warning_box

EXCLUDE, KEEP = "exclude", "keep"            # the answers to a range that conflicts


def conflicts_said(name, got, found):
    """The question's text: each conflict's numbers and what has them."""
    lines = [(f"{a:,} to {b:,}" if a != b else f"{a:,}") + f": {why}" for a, b, why in found[:15]]
    if len(found) > 15:
        lines.append(f"… and {len(found) - 15} more")
    left = pj.without(got[0], got[1], found)
    return (f"{got[0]:,} to {got[1]:,} for {name} conflicts with what is already taken:\n\n"
            + "\n".join(lines) + "\n\n"
            + (f"Leave those numbers out? The range would then be "
               + ", ".join(f"{a:,} to {b:,}" if a != b else f"{a:,}" for a, b in left) + "."
               if left else "Every number of it is taken, so leaving them out leaves nothing."))


def ask_conflicts(parent, text):
    """EXCLUDE (leave the taken numbers out), KEEP (add the whole range anyway) or
    None (add nothing)."""
    box = warning_box(parent, "This range conflicts", text)
    out = box.addButton("Leave those numbers out", QMessageBox.AcceptRole)
    keep = box.addButton("Add the whole range anyway", QMessageBox.DestructiveRole)
    box.addButton(QMessageBox.Cancel)
    box.setDefaultButton(out)
    box.exec()
    return EXCLUDE if box.clickedButton() is out else KEEP if box.clickedButton() is keep else None
