"""Unsaved edits kept against a crash (`core/weenie/drafts.py`), offered back over the
weenie's own tables when it is opened again, and the window's closing question
(`core/unsaved.py`). Last time's edits to every weenie are the window's one line at start
(`shell/framedrafts.py`, `offer_drafts`; step 14), which opens their tabs.

A part of `WeeniePanel` (its methods, unchanged), split out of `view.py` with no
change in behaviour (`view.py`'s docstring says how the panel works).
"""
import os

from core.weenie.sqlread import SqlParseError, parse


class Drafts:
    # ---- unsaved edits, kept against a crash -----------------------------------
    def keep_draft(self):
        """Write what Save would write - to the drafts, not the file."""
        if not (self.drafts is not None and self.weenie is not None
                and self.path and self.dirty):
            return False
        try:
            text = self.writer.write(self.weenie)
        except Exception:
            # Save will say why when it is pressed; the previous draft stands.
            return False
        return self.drafts.put(self.path, text,
                               getattr(self.weenie, "newline", "\n") or "\n",
                               self._source, unwritten=getattr(self, "handed", False)
                               and not os.path.isfile(self.path))     # handed over unsaved, never written

    def flush_draft(self):
        """Write the draft now if one is waiting on its timer."""
        self.sqltab.flush()                 # SQL typed a moment ago is read first
        if self._draft_timer.isActive():
            self._draft_timer.stop()
            self.keep_draft()

    def _drop_draft(self, path):
        self._draft_timer.stop()
        if self.drafts is not None and path:
            self.drafts.drop(path)

    # ---- the window closing: asked by the shell with every panel's work ---------
    def unsaved_work(self):
        """What closing would lose, for the shell's one question (core/unsaved.py):
        the open weenie's edits, named; one Save all cannot write without asking
        (its WCID changed, or no file yet) says so."""
        self.commit_header()            # a name typed and not yet left is work too
        self.flush_draft()
        if self._open_job is not None:
            return []           # the weenie shown is going: the click that asked for the next gave up its edits
        if not (self.dirty and self.weenie is not None):
            return []
        what = f"weenie {self.weenie.class_id} {self.weenie.name or ''}".rstrip()
        if not self.path:
            return [what + " (no file yet: File \u25b8 Save weenie as… asks where, so Save all skips it)"]
        what += f" ({os.path.basename(self.path)})"
        if self.weenie.class_id != self._saved_wcid:
            return [what + " - its WCID was changed: File \u25b8 Save weenie asks how to save it, so Save all skips it"]
        return [what]

    def unsaved_files(self):
        """The file this holder has changes not saved to, for `core.unsaved.Unsaved.holds`
        (the Explorer's Delete refuses such a file): [path], or none."""
        return [self.path] if self.path and self.unsaved_work() else []

    def save_unsaved(self):
        """Save all: the open weenie's edits written as Save writes them; [why not]."""
        what = self.unsaved_work()
        if not what:
            return []
        if not self.path or self.weenie.class_id != self._saved_wcid:
            return [f"weenie {self.weenie.class_id} not saved: it needs a question answered "
                    "(File \u25b8 Save weenie or Save weenie as…, on the weenie's tab)"]
        if self.save_current():
            return []
        return [f"{what[0]} not saved: {self.status.text()}"]

    def discard_unsaved(self):
        """Discard all: the edits go, and their draft, so nothing is offered back."""
        if self.dirty and self.path:
            self._drop_draft(self.path)
        self._draft_timer.stop()
        self.dirty = False

    def _offer_one(self, path):
        d = self.drafts.get(path) if self.drafts is not None else None
        if d is None:
            self.recover.hide()
            return False
        warn = (" <b>The file has changed on disk since</b> - restoring and "
                "saving would overwrite that change."
                if d.file_changed() else "")
        self.recover_text.setText(
            f"This weenie has unsaved edits from {d.when()}.{warn}")
        self.restore.show()
        self.forget.show()
        self.recover.show()
        return True

    def restore_draft(self, path=None):
        """Put a draft's edits back, open and unsaved. Nothing is written."""
        path = path or self.path
        d = self.drafts.get(path) if (self.drafts is not None and path) else None
        if d is None:
            self.status.setText("No unsaved edits are kept for this weenie")
            return False
        self._cancel_open()                   # what they restore is shown, not a weenie on its way
        try:
            weenie = parse(d.text, path)
        except SqlParseError as exc:
            self.status.setText(f"The unsaved edits would not read back - {exc}")
            return False
        weenie.newline = d.newline
        if not (self.path and self._key(self.path) == self._key(path)):
            # not opened from its file first (the file is gone): the number the
            # edits carry is the one Save writes back, and Save renames nothing
            self._saved_wcid = weenie.class_id
            self._saved_name = weenie.name or ""
        self.weenie = weenie
        self.path = path
        self._source = d.source
        self._sync_header()
        self._fill_identity()
        self._fill_tabs()
        self.scripttab.reset()
        self.sqltab.reset()
        self.saveas.setEnabled(True)
        self.recover.hide()
        self._touch()
        self._draft_timer.stop()          # the draft already says exactly this
        gone = "" if os.path.exists(path) else " (the file itself is gone; Save writes it)"
        self.status.setText(f"Restored the unsaved edits from {d.when()}{gone}"
                            " - not saved")
        return True

    def discard_draft(self):
        """Throw the kept edits away. The weenie file is not touched."""
        self._drop_draft(self.path)
        self.recover.hide()
        self.status.setText("Unsaved edits thrown away")
        return True
