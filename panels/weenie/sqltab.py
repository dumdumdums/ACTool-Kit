"""The SQL tab: the open weenie as the SQL Save would write, typed into directly.

Every other tab is a view of one part of the weenie. This one is the whole of it,
for the edit that is quicker typed than clicked: a block of rows pasted from
another file, a value changed in twenty places with find and replace.

The text shown is what Save would write now - ACE's layout, comments and all -
not the file as it lies on disk, so what is read here is what would be saved.
It is written only when the tab is looked at: writing the largest weenie costs
far more than any other tab's refresh, and most weenies are never looked at here.

Typing applies itself, as the Emotes tab's does: a moment after the typing stops
the text is read by the same parser that reads a file - on a thread of the panel's
own (`reader.py`), so the largest weenie's text does not hold the window at every
pause - and if it reads, it *is* the open weenie - every other tab follows. While it does not read, nothing
changes, one line says where the parser stopped, and Save is refused until it
reads again or "From weenie" puts the weenie's own text back. Half a weenie is
worse than none.

What is typed is never re-laid-out under the cursor. Save still writes ACE's
layout, so a file saved from here and opened again may be spaced differently
from what was typed, with the same rows.

The box itself is `core.sqledit.SqlEditor`, shared with the Encounters panel's SQL
pane; this is the Weenie panel's callbacks to it, and nothing else.
"""
from core import vscodeview
from core.sqledit import FROM_WEENIE, HINT, READS, WAIT, SqlEditor     # noqa: F401  the tests read these here


class SqlTab(SqlEditor):
    def __init__(self, panel):
        self.panel = panel
        super().__init__(lambda: panel.weenie, lambda w: panel.writer.write(w), lambda w: panel.sql_applied(w),
                         lambda _why: panel.sql_unread(), lambda: panel.path,
                         read_elsewhere=lambda text, path, done: panel.read_sql(text, path, done))
        # the same text in his own VS Code, docked (Windows; nothing of VS Code starts until it is shown)
        if vscodeview.available():
            self.add_code(vscodeview.CodeView(".sql", lambda: working_name(panel)),
                          vscodeview.Switch(self.show_code))


def working_name(panel):
    """What a weenie's working copy is called in the docked VS Code: its WCID and name."""
    w = panel.weenie
    return "" if w is None else f"{w.class_id} {w.name or w.class_name or ''}".strip()
