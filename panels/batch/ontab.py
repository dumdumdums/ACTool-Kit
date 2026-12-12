"""The Batch maker on a weenie's tab (step 12 of the window's rebuild, piece 1).

Tools ▸ Batch maker with a weenie tab shown, and "Batch maker…" in a weenie's right click in
Explorer ▸ Weenies, show the Batch maker on that weenie's own tab: a heading "Batch maker" in its
bar, the tab staying the weenie's. This panel offers a part of the kind `core.panes.HEADINGS`
(`meta.py`); the shell lends every weenie tab a maker for it (`Frame._batch_headings`), as it lends
the Icon Editor's, so neither panel imports the other. What `build` gives back - a "companion" - is
all the weenie tab knows of it (`panels/weenie/batchheads.py`):

* `page`: the middle of the heading - today's Batch maker (`BatchPanel`, made with the tab's id): its
  steps "How many, and which numbers", "Text to change in each copy", "Also set on every copy" and
  "Where to write them", numbered 1 to 4, the same widgets and words. The weenie copied is the tab's:
  its file, read each time the heading is shown (`load`), as today's "Use the weenie open in the
  Weenie panel" read the file the Weenie panel had open - edits not saved in the tab are not in it,
  and nothing is said of them, as today.
* `files()` and `problems()`: "What will be written" as the bottom dock's Files to write (one table,
  today's columns) and its notes as Problems, from the same plan (`BatchPanel.file_cells`,
  `note_lines`).
* `write_row`: today's "Write the files", asking what it asks today; the tab lists it in File under
  a small heading "Batch maker" and lights it while the heading is shown with something to write.
* the copies not written are the window's unsaved work, as the old panel's were (`BatchPanel.unsaved_work`,
  registered with the window's `unsaved`): closing the tab or the window asks with every other tab's
  question and buttons, and the tab's dot follows them.
* the right pane is not touched: the weenie's Inspector and References stay.

Its thread (the folder reader, today's) is asked to read only while the heading is shown
(`BatchPanel.shown`), and is stopped when the tab closes (`let_go`) or the program quits.
"""
from core import history

from .view import FILE_COLUMNS, NO_PROBLEMS, WARNING, BatchPanel

NO_FILE = "{title} is in no file yet: save it first. The copies are made from the weenie's file"
# the heading's line while the weenie has edits not saved
EDITS_NOT_SAVED = ("This weenie has changes you have not saved. The copies are made from its saved file, so they "
                   "will not have those changes. Save the weenie first (File \u25b8 Save weenie).")


class BatchHeading:
    """The Batch maker over one weenie tab."""

    def __init__(self, services, host):
        self.services = services or {}
        self.host = host
        self.panel = BatchPanel(self.services, on_tab=getattr(host, "tab_id", None) or "batch",
                                shown=host.batch_shown, opener=getattr(host, "opener", None))
        self.panel.plan_changed = host.batch_changed
        self.page = self.panel
        self.write_row = self.panel.write_button
        self.write_tip = self.write_row.toolTip()
        self.columns = FILE_COLUMNS
        history.free(self.panel)          # its boxes keep their own typing undo: not the tab's Undo
        self.edits_changed()

    def edits_changed(self):
        """The weenie's Modified changed, or the heading was made: the line saying its edits are not in
        the copies is shown while it has a file and edits not saved."""
        host = self.host
        edits = bool(getattr(host, "dirty", False) and getattr(host, "path", "") and host.weenie is not None)
        note = self.panel.edits_note
        note.setText(EDITS_NOT_SAVED if edits else "")
        note.setVisible(edits)

    def load(self):
        """The heading shown: the tab's weenie, from its file, is the one copied. What it did, in words."""
        panel = self.panel
        path = getattr(self.host, "path", "") or ""
        if not path:
            panel.source, panel.source_path = None, ""
            panel.source_label.setText(NO_FILE.format(title=self.host.tab_title()))
            panel.refresh()
            return panel.source_label.text()
        if not panel.load_source(path):
            return panel.status.text() or panel.source_label.text()
        return panel.source_label.text()

    def ready(self):
        """Whether there is something to write: a weenie and at least one copy."""
        p = self.panel
        return p.source is not None and p.plan is not None and bool(p.plan.rows)

    def files(self):
        """Files to write: a row of today's table a copy."""
        return self.panel.file_cells()

    def problems(self):
        """"What will be written"'s notes: [(level, text)], NOTE or WARNING; "No problems found." left
        to the dock, which says it of an empty list."""
        if self.panel.source is None:
            return [(WARNING, self.panel.source_label.text())]
        return [(lv, text) for lv, text in self.panel.note_lines() if text != NO_PROBLEMS]

    def let_go(self):
        """The tab closed: the reader's thread stopped, its numbers no longer held."""
        self.panel.discard_unsaved()      # the tab is gone: its copies are no longer the window's to ask about
        self.panel.stop()
        pr = self.panel.projects
        if pr is not None and hasattr(pr, "release"):
            pr.release(self.panel.hold_key)


def build(services, host):
    """The shell's maker (`Frame._batch_headings`): the Batch maker over a weenie's tab."""
    return BatchHeading(services, host)
