"""What the bottom dock's Problems lists, as data. No Qt here.

The bottom dock (step 2 of the window's rebuild, piece 2; `core/dock.py`) shows, for the
tab shown, its problems, a row each, and the status bar counts them ("0 issues · 3
notes"). A tab offers them as a list of `Problem`s (`problems()`); a double click on a
row hands its `where` back to the tab (`go_to_problem(where)`), which alone knows what it
means: the frame never reads it.

The levels are those of the rules that find them (`core/weenie/findings.py`): an error
will not do what it looks like it does, a warning works but ACE or the database will
change it or complain, a note is worth knowing and nothing to fix. "Issues" on the status
bar are the errors and the warnings; "notes" the notes. Nothing here
blocks Save.
"""
from dataclasses import dataclass
from typing import Any

ERROR, WARNING, NOTE = "error", "warning", "note"
LEVELS = (ERROR, WARNING, NOTE)
_ORDER = {lv: i for i, lv in enumerate(LEVELS)}


@dataclass(frozen=True)
class Problem:
    level: str            # ERROR, WARNING or NOTE
    text: str             # what is wrong, in words
    place: str = ""       # where, in words: "Int: Bonded (33)", "Generator, row 2"
    where: Any = None     # what the tab goes to on a double click (its own; None: nowhere)
    source: str = ""      # the ACE code the rule comes from, for the row's tip


def in_order(problems):
    """Worst first; within a level, in the order given."""
    return sorted(problems, key=lambda p: _ORDER.get(p.level, len(LEVELS)))


def counts(problems):
    """(issues, notes): the errors and warnings, and the notes."""
    issues = sum(1 for p in problems if p.level in (ERROR, WARNING))
    return issues, sum(1 for p in problems if p.level == NOTE)


def count_words(problems):
    """The dock's count: "0 issues · 3 notes", "1 issue · 1 note"."""
    issues, notes = counts(problems)
    return (f"{issues} issue{'' if issues == 1 else 's'} · "
            f"{notes} note{'' if notes == 1 else 's'}")


def figure_words(problems):
    """The small figure on the strip's Problems heading: "1 · 1" (issues · notes), or ""
    when both are 0."""
    issues, notes = counts(problems)
    return f"{issues} · {notes}" if issues or notes else ""
