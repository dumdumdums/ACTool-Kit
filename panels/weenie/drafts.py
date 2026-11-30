"""Unsaved edits kept against a crash (`core/weenie/drafts.py`), offered back a row
a weenie, and the window's closing question (`core/unsaved.py`).

A part of `WeeniePanel` (its methods, unchanged), split out of `view.py` with no
change in behaviour (`view.py`'s docstring says how the panel works).
"""
import os

from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSizePolicy, QWidget

from core.weenie.sqlread import SqlParseError, parse

from .common import DRAFTS_LISTED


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
                               self._source)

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

    def offer_drafts(self):
        """Offer back the unsaved edits left from last time: a row a weenie, with
        Restore and Discard, over the weenie's own tables, until each is dealt with
        (`restore_left`, `discard_left`) - whatever is opened meanwhile. Not a
        dialog: the panel is built while the program starts, and must never block.
        The open weenie's own draft, and those dealt with this run, are not listed.
        Returns how many there are."""
        while self._left_lay.count():
            item = self._left_lay.takeAt(0)
            if item.widget() is not None:
                item.widget().hide()         # gone from view now, not when the loop next turns
                item.widget().deleteLater()
        if self.drafts is None:
            self.leftover.hide()
            return 0
        here = self._key(self.path) if self.path else None
        found = [d for d in self.drafts.all()
                 if self._key(d.path) not in self._dealt and self._key(d.path) != here]
        self.left_paths = [d.path for d in found[:DRAFTS_LISTED]]
        if not found:
            self.leftover.hide()
            return 0
        n = len(found)
        head = QLabel(f"You had unsaved edits to {n} weenie{'s' if n != 1 else ''} "
                      "when the program last closed:")
        head.setWordWrap(True)
        self._left_lay.addWidget(head)
        self.leftover_text = head
        for d in found[:DRAFTS_LISTED]:
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            gone = "" if os.path.exists(d.path) else " (its file is gone)"
            name = QLabel(f"{os.path.basename(d.path)}{gone} - {d.when()}")
            name.setToolTip(d.path)
            name.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            back = QPushButton("Restore")
            back.setToolTip("Open this weenie with the edits put back, unsaved")
            back.clicked.connect(lambda _c=False, p=d.path: self.restore_left(p))
            drop = QPushButton("Discard")
            drop.setToolTip("Throw these edits away. The file is not touched.")
            drop.clicked.connect(lambda _c=False, p=d.path: self.discard_left(p))
            h.addWidget(name, 1)
            h.addWidget(back)
            h.addWidget(drop)
            self._left_lay.addWidget(row)
        if n > DRAFTS_LISTED:
            more = QLabel(f"and {n - DRAFTS_LISTED} more, listed as these are dealt with")
            self._left_lay.addWidget(more)
        self.leftover.show()
        return n

    def leftover_said(self):
        """Every line the offer shows, as text (for the suites)."""
        out = []
        for i in range(self._left_lay.count()):
            w = self._left_lay.itemAt(i).widget()
            if w is None:
                continue
            labels = [w] if isinstance(w, QLabel) else w.findChildren(QLabel)
            out += [lb.text() for lb in labels]
        return "\n".join(out)

    def restore_left(self, path):
        """Restore one weenie's edits from last time: opened with them put back,
        unsaved. Refused while another weenie has unsaved edits."""
        if self.dirty and (not self.path or self._key(self.path) != self._key(path)):
            said = (f"Save or close {os.path.basename(self.path or '')} first: it has unsaved edits")
            self.status.setText(said)
            return False
        if os.path.exists(path) and not self.open_file(path):
            return False
        if not self.restore_draft(path):
            return False
        self.offer_drafts()          # it is the weenie open now, so no longer listed
        return True

    def discard_left(self, path):
        """Throw one weenie's edits from last time away; its file is not touched."""
        if self.drafts is not None:
            self.drafts.drop(path)
        self._dealt.add(self._key(path))
        if self.path and self._key(self.path) == self._key(path) and not self.dirty:
            self.recover.hide()
        self.offer_drafts()
        self.status.setText(f"Unsaved edits to {os.path.basename(path)} thrown away; the file was not touched")
        return True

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

    def save_unsaved(self):
        """Save all: the open weenie's edits written as Save writes them; [why not]."""
        what = self.unsaved_work()
        if not what:
            return []
        if not self.path or self.weenie.class_id != self._saved_wcid:
            return [f"weenie {self.weenie.class_id} not saved: it needs a question answered "
                    "(File \u25b8 Save weenie or Save weenie as…, on the Weenie panel)"]
        if self.save_current():
            return []
        return [f"{what[0]} not saved: {self.status.text()}"]

    def discard_unsaved(self):
        """Discard all: the edits go, and their draft, so nothing is offered back."""
        if self.dirty and self.path:
            self._drop_draft(self.path)
        self._draft_timer.stop()
        self.dirty = False

    def open_draft(self, path):
        """Open a weenie the list of unsaved edits names."""
        if os.path.exists(path):
            return self.open_file(path)
        # The file has gone - moved, renamed or deleted - but the edits are
        # whole: what Save would have written. Restoring them writes it back.
        return self.restore_draft(path)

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
            # edits carry is the one Save writes back, and no renumbering is asked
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
