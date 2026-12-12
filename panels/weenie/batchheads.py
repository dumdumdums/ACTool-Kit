"""A weenie's tab: the Batch maker beside the weenie's own headings (step 12 of the window's rebuild,
piece 1).

Tools ▸ Batch maker while this tab is shown, and "Batch maker…" in the weenie's right click in
Explorer ▸ Weenies, ask the shell's maker (`batch_maker`, lent by `Frame.open_item`: this panel
imports nothing of the Batch maker's) for the heading, the first time, and show it. What comes back
- a "companion" - is the Batch maker's `BatchHeading` (`panels/batch/ontab.py`), and this module is
all the weenie tab knows of it:

* the heading says when the weenie has edits not saved, since the copies are made from its saved file
  (`dirty`, told to the companion's `edits_changed`); its copies not written are the window's unsaved
  work, asked about at the tab's × and the window's close (`Frame._batch_headings` adds its numbers to
  the tab's).
* its page, a heading "Batch maker" last in the tab's bar, kept for the
  tab's life once made; the weenie copied is this tab's, read from its file each time it is shown.
* the right pane is left as it is: the weenie's Inspector and References stay while it is shown.
* the bottom dock while it is shown: Files to write is the companion's table (today's "What will be
  written", `files_offered`, `files_to_write`, `files_columns`) and Problems its notes
  (`batch_problems`, which the tab's `problems` answers in place of the weenie's).
* File: "Write the files" under a small heading "Batch maker" (`batch_file_rows`), lit while the
  heading is shown and there is something to write, greyed with a tip otherwise; listed on every
  weenie tab while the window has a Batch maker to lend. Save, Ctrl+S and Save weenie stay the
  weenie's.
* Undo: nothing the heading does is a step of the tab's Undo; its boxes keep their own typing undo
  (`core.history.free`, set by the companion).
"""
from core.fileact import FileRow
from core.problems import NOTE, WARNING, Problem

HEADING = "Batch maker"
WRITE = "Write the files"            # the Batch maker's row (`panels/batch/view.py`; a suite checks the two agree)
NO_MAKER = "This window has no Batch maker to show"
NOT_SHOWN = "The Batch maker could not be shown: {why}"
SHOWN = "{title}: the Batch maker heading"
NOT_SHOWN_TIP = ("Lit while this tab's Batch maker heading is shown with copies to write: Tools ▸ Batch maker, "
                 "or Batch maker… in the weenie's right click, shows it")
NOTHING_TIP = "Nothing to write yet: the Batch maker needs this weenie's file and at least one copy"
PLACE = "Batch maker"                # where a note is, in Problems


class BatchHeadings:
    """Mixed into `WeenieTab`."""
    batch_maker = None        # (host) -> companion or None: lent by the shell
    batch = None              # the companion, once made

    @property
    def dirty(self):
        """Whether the tab holds edits not saved. A property only so that the Batch maker's heading, which
        says so, is told when it changes (`dirty` is set in many places: opening, editing, saving)."""
        return self.__dict__.get("_dirty_now", False)

    @dirty.setter
    def dirty(self, value):
        was = self.__dict__.get("_dirty_now", False)
        self.__dict__["_dirty_now"] = value
        if bool(value) != bool(was) and self.batch is not None and not getattr(self, "closed", False):
            self.batch.edits_changed()

    def batch_shown(self):
        """Whether the Batch maker heading is the one shown."""
        return self.batch is not None and self.tabs.currentWidget() is self.batch.page

    def batch_show(self):
        """Tools ▸ Batch maker on this tab, and the Explorer's "Batch maker…": the heading shown (made
        the first time), this weenie's file the one copied. What it did, in words."""
        if self.batch is None:
            if self.batch_maker is None or self.closed:
                return NO_MAKER
            try:
                comp = self.batch_maker(self)
            except Exception as exc:              # noqa: BLE001 - a broken heading, not a broken tab
                said = NOT_SHOWN.format(why=f"{type(exc).__name__}: {exc}")
                self.status.setText(said)
                return said
            if comp is None:
                return NO_MAKER
            self.batch = comp
            self.tabs.addTab(comp.page, HEADING)
            self.tabs.currentChanged.connect(lambda _i: self._batch_follow())
        self.tabs.setCurrentWidget(self.batch.page)
        if self.weenie is not None:
            self.batch.load()
        else:
            self._batch_wants_load = True     # still being read: its file once it is (`batch_read`)
        self._batch_follow()
        return SHOWN.format(title=self.tab_title())

    def batch_read(self):
        """The weenie is read: the Batch maker asked for while it was still being read (the Explorer's
        "Batch maker…" opens the tab and asks at once) reads its file now."""
        if getattr(self, "_batch_wants_load", False) and self.weenie is not None and self.batch is not None:
            self._batch_wants_load = False
            self.batch.load()

    def _batch_follow(self):
        """The heading shown or hidden: the dock asks again (Files to write, Problems), and File."""
        if self.batch is not None and self.batch_shown() and self.batch.panel._scan_wanted:
            self.batch.panel.scan_folder()      # a folder read wanted while it was hidden
        self.batch_changed()

    def batch_changed(self):
        """The plan changed, or the heading shown did: the bottom dock and File follow."""
        if getattr(self, "closed", False):
            return
        self.dock_changed.emit()
        fm = self.services.get("filemenu")
        if fm is not None and hasattr(fm, "changed"):
            fm.changed(self.tab_id)

    # ---- the bottom dock -----------------------------------------------------------------
    def files_offered(self):
        """Files to write: offered while the heading is shown with copies in its plan."""
        return self.batch_shown() and bool(self.batch.files())

    def files_to_write(self):
        return self.batch.files(), ""

    @property
    def files_columns(self):
        """The table's columns, today's "What will be written"'s, while the heading is shown."""
        return tuple(self.batch.columns) if self.batch_shown() else None

    def batch_problems(self):
        """Problems while the heading is shown: its notes, a row each (None while it is not shown)."""
        if not self.batch_shown():
            return None
        return [Problem(NOTE if level == "note" else WARNING, text, PLACE) for level, text in self.batch.problems()]

    # ---- File ----------------------------------------------------------------------------
    def batch_file_rows(self):
        """File's rows for the Batch maker, under their small heading: the companion's "Write the files",
        lit while it is shown with something to write; a greyed stand-in before it is made. [] when
        the window has no Batch maker to lend."""
        if self.batch_maker is None:
            return []
        head = getattr(self, "_batch_head_row", None)
        if head is None:
            head = self._batch_head_row = FileRow(HEADING, self, tip="", enabled=False, layout=True, heading=True)
        if self.batch is None:
            row = getattr(self, "_batch_stand_in", None)
            if row is None:
                row = self._batch_stand_in = FileRow(WRITE, self, tip=NOT_SHOWN_TIP, enabled=False, layout=True)
            return [None, head, row]
        row = self.batch.write_row
        row.layout = True
        shown, ready = self.batch_shown(), self.batch.ready()
        row.setEnabled(shown and ready)
        row.setToolTip(self.batch.write_tip if shown and ready else NOTHING_TIP if shown else NOT_SHOWN_TIP)
        return [None, head, row]

    def batch_let_go(self):
        if self.batch is not None:
            self.batch.let_go()
