"""Last time's unsaved weenie edits: the status bar's one line at start (`offer_drafts`,
`_build_drafts_line`), Open them (`open_drafts`) and Later (`drafts_later`).

Moved out of `shell/frame.py` unchanged (code review, 3.2): `Frame` takes it in as a mixin, and its
behaviour is described in `shell/frame.py`'s docstring. Its words are `shell/framewords.py`'s.
"""
import os

from PySide6.QtWidgets import QHBoxLayout, QLabel, QToolButton, QWidget

from .framewords import WEENIE_OWNER, DRAFTS_LINE, DRAFTS_OPEN, DRAFTS_LATER, DRAFTS_OPENED, DRAFTS_GONE


class FrameDrafts:
    """Last time's unsaved weenie edits: the frame's part."""

    # ---- last time's unsaved weenie edits (step 14, his item 12) ----------------------------------
    def offer_drafts(self):
        """One line at start, while any weenie's unsaved edits were kept from last time (`core/weenie/
        drafts.py`, the `drafts` service): "N weenies have unsaved edits from last time", Open them
        and Not now. How many it names."""
        drafts = self.services.get("drafts")
        kept = drafts.all() if drafts is not None else []
        line = getattr(self, "drafts_line", None)
        if line is None:
            return 0
        self._drafts_kept = [d.path for d in kept]
        # kept for a file not written yet (a weenie handed over unsaved, item 33): opened on its kept text
        self._drafts_unwritten = {d.path: d.text for d in kept if d.unwritten}
        n = len(kept)
        if not n:
            line.hide()
        else:
            self.drafts_words.setText(DRAFTS_LINE.format(n=n, s="" if n == 1 else "s",
                                                         have="has" if n == 1 else "have"))
            line.show()
            self.statusBar().show()
        return n

    def open_drafts(self):
        """The line's Open them: each weenie with kept edits opened as its weenie tab, whose own row
        offers the edits back (Restore or Discard); a weenie whose file is gone is named, its edits kept.
        The tab ids opened."""
        self.drafts_line.hide()
        paths = list(getattr(self, "_drafts_kept", ()))
        opened, gone = [], []
        unwritten = getattr(self, "_drafts_unwritten", {})
        for p in paths:
            if not os.path.isfile(p) and p in unwritten:      # never written: its tab on the kept text, unsaved
                tid = self.open_draft_tab(WEENIE_OWNER, p, unwritten[p])
                if tid is not None:
                    opened.append(tid)
                continue
            if not os.path.isfile(p):
                gone.append(os.path.basename(p))
                continue
            tid = self.open_item(WEENIE_OWNER, p)
            if tid is not None:
                opened.append(tid)
        n = len(opened)
        said = DRAFTS_OPENED.format(n=n, s="" if n == 1 else "s")
        self.say(said + (DRAFTS_GONE.format(files=", ".join(gone)) if gone else ""))
        self._bar_shown()
        return opened

    def drafts_later(self):
        """The line's Not now: the line hidden; the edits stay kept, offered again at the next start."""
        self.drafts_line.hide()
        self._bar_shown()

    def _build_drafts_line(self):
        """The line itself, on the status bar beside the window's own line, hidden until offered."""
        line = self.drafts_line = QWidget()
        lay = QHBoxLayout(line)
        lay.setContentsMargins(0, 0, 0, 0)
        self.drafts_words = QLabel("")
        lay.addWidget(self.drafts_words)
        self.drafts_open = QToolButton()
        self.drafts_open.setText(DRAFTS_OPEN)
        self.drafts_open.clicked.connect(lambda _c=False: self.open_drafts())
        self.drafts_not_now = QToolButton()
        self.drafts_not_now.setText(DRAFTS_LATER)
        self.drafts_not_now.clicked.connect(lambda _c=False: self.drafts_later())
        lay.addWidget(self.drafts_open)
        lay.addWidget(self.drafts_not_now)
        self.statusBar().addWidget(line)
        line.hide()
