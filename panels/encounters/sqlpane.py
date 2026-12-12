"""The Complex Encounter page's SQL pane: the whole weenie of the box picked, as the
SQL its file holds, typed into.

the SQL editor on the Complex Encounter page is typed into
and the box follows as he types, as the Weenie panel's SQL tab does, in a tab
beside "Emote script" in the right pane. The editor is `core.sqledit`, the same
one the Weenie panel's tab uses; this is the Encounters panel's side of it.

* **What it shows.** A heading naming the weenie (as the script pane's does), then
  its SQL: written from the draft's weenie when the draft has it and from its file
  when not, as the Weenie panel's tab writes it. A box that is no weenie - the empty
  box, "+ N more", a row that ends a roll - gives a one-line note and nothing to
  edit. **One of ACE's own** (a weenie that is not in the folder read, or is the base
  library's) is shown as ACE has it, read only, with a line saying why.
* **Applying as he types.** The text is read by the file parser 0.3 seconds after
  the typing stops (`core.sqledit`); where it reads it is put on the draft by
  the Build page (`Builder.apply_sql`, a draft step `set_weenie`), the draft's
  weenie replaced whole. Text that does not read, or that changes the weenie's
  number or is not one weenie, changes nothing, and the line says why. **A burst of
  typing is one Undo**: every apply of the same weenie's typing joins the step
  before it until another box is picked, "From the weenie" is pressed, another
  step is taken, or typing stops for `BURST_GAP` seconds.
* **Beside the script pane.** The two edit the same weenie, so whichever
  applies, the other is shown again from the draft (its unapplied typing is kept,
  and said to have been written over, as the script pane says it). A step on
  the page does the same to both.
* **Where the work happens.** The text is written, and a file read, on a worker
  thread (`_Writer`, a thread that lives while it has a job, as the script pane's
  does): the heading is shown at once, the editor is read-only until the text
  arrives, and a result for a box no longer picked is dropped. A file's text is
  kept while its size and time are unchanged.
* **Another box picked** while the text does not read asks whether to keep fixing
  it or discard it (`Builder.ask_unapplied`); text that reads is applied first and
  nothing is asked.
"""
import os
import threading
import time

from PySide6.QtCore import QObject, QSize, Qt, Signal
from PySide6.QtWidgets import QLabel, QSizePolicy, QVBoxLayout, QWidget

from core import baseace
from core import gcwindow
from core.roomy import Pages
from core.encounter import canvas as cv
from core.encounter import copies as cp
from core.sqledit import SqlEditor
from core.weenie import sqlread
from core.weenie.sqlwrite import WeenieWriter

NOTHING = "Click a box to see its weenie here, as SQL."
HINT = ("This is the weenie's whole file. Type here: once it reads as a weenie it is put on the "
        "weenie in the draft, and nothing is written to a file until you write the files.")
ON_DRAFT = "put on the weenie in the draft; not written yet, Undo takes it back"
WHY_READ_ONLY = ("This is a Base ACE weenie, so it is shown as it is and cannot be changed here. "
                 "Make a copy for your project to change it.")
BURST_GAP = 3.0             # seconds without a keystroke that end a burst of typing (one Undo)


def raw_text(path):
    """A file's text as it is (a base library entry through its own reader)."""
    return path.read_text()[0] if hasattr(path, "read_text") else sqlread.read_text(path)[0]


class _Writer(QObject):
    """Writes a weenie's SQL (reading its file first when it is not in the draft) on a
    thread of its own, as the script pane's does: it touches no widget and the text
    crosses back as a signal. The thread lives only while there is a job, and only
    the latest job is done."""
    done = Signal(object, object, object)       # token, the text or None, what went wrong or None

    def __init__(self):
        super().__init__()
        self.job = None
        self._busy = False
        self._thread = None
        self._lock = threading.Lock()

    def finish(self, seconds=5):
        """Wait for the thread that is writing, if there is one (no job is left for it
        once `job` is None): a pane stopped with a text half written left the thread
        running behind it."""
        thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(seconds)

    def ask(self, job):
        with self._lock:
            self.job = job
            if self._busy:
                return
            self._busy = True
        gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self):
        last = None
        while True:
            with self._lock:
                job = self.job
                if job is None or job[0] == last:
                    self._busy = False
                    return
            token, make = job
            last = token
            try:
                text = make()
            except Exception as err:            # a file that vanished, or a draft changed mid-write
                self.done.emit(token, None, f"{type(err).__name__}: {err}")
                continue
            self.done.emit(token, text, None)


class PaneTabs(Pages):
    """The Build page's right-hand tabs, "Emote script" and "SQL": wide enough to
    read, and no taller than their least height. The page sits in a scroll area that
    lays it out at its preferred height for its width, and the editor's own wish
    (about 380 pixels, with the problem list as much again) made the page taller
    than a 450-high window, the canvas's tree pushed below what could be seen.
    Each pane is in a scroll area of its own here (`Pages`), so this is the one
    preferred size the page reads: a pane's own would change nothing."""

    def sizeHint(self):
        return QSize(320, self.minimumSizeHint().height())


class SqlPane(QWidget):
    """The pane on the Build page's right, its second tab. `follow(box)` shows a box."""
    arrived = Signal()

    def __init__(self, builder):
        super().__init__()
        self.builder = builder
        self.wcid = None             # the weenie shown, or None for a note
        self.key = None              # the key of the box it was picked on
        self.label = ""
        self.readonly = False        # one of ACE's own
        self.stale = False           # the weenie changed underneath typing not applied
        self.shown_text = None       # the text as written from the weenie
        self.waiting = False         # a text is on its way
        self.burst = 0               # which burst of typing an apply belongs to: one Undo each
        self._last_key = 0.0
        self._token = 0
        self._cache = {}             # (path, size, mtime) -> text
        self._key = None
        self.live = None             # the weenie the last apply put in the draft: the text shown is its ...
        self.live_group = None       # ... for as long as no other step has been taken (`Draft.group`)
        self._writer = _Writer()
        self._writer.done.connect(self._arrive)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 0, 0, 0)
        self.heading = QLabel(NOTHING)
        self.heading.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.heading.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.heading.setStyleSheet("font-weight: bold;")
        lay.addWidget(self.heading)
        self.why = QLabel("")          # why it cannot be typed into: one line, the rest its tooltip
        self.why.setFixedHeight(self.why.fontMetrics().height() + 4)
        self.why.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.why.hide()
        lay.addWidget(self.why)
        self.edit = SqlEditor(lambda: self.wcid, lambda w: self.edit.text(), self._apply, self._unread,
                              hint=HINT, on_weenie=ON_DRAFT, from_label="From the weenie", compact=True,
                              rewrite=lambda: self.reload())
        self.edit.stale = False        # never written by the editor itself: the pane writes it (`put`)
        self.edit.edited.connect(self._typed)
        self.edit.editor.setPlaceholderText("Nothing here yet.")
        lay.addWidget(self.edit, 1)
        self.setMinimumWidth(80)
        self._enable()

    # ---- state ---------------------------------------------------------------
    @property
    def dirty(self):
        """Typed here and not on the draft: unread, or read and not taken."""
        return self.edit.unread or self.edit.broken is not None

    def text(self):
        return self.edit.text()

    def say(self, text):
        self.edit.say(text)

    def _enable(self):
        # read-only while its first text is on the way; typing already there stays editable
        on = (self.wcid is not None and not self.readonly and (self.dirty or not self.waiting)
              and not self.builder.read_only())
        self.edit.set_editable(on)

    def note(self, text):
        """No weenie to show: a one-line note, and nothing to edit."""
        self.wcid, self.label, self.readonly, self.stale, self.shown_text = None, "", False, False, None
        self.waiting, self.live = False, None
        self.burst += 1
        self._token += 1
        self.heading.setText(text)
        self.heading.setToolTip(text)
        self.why.hide()
        self._clear()
        self._enable()

    def _clear(self):
        self.edit.timer.stop()
        self.edit.broken, self.edit.unread = None, False
        self.edit.put("")
        self.edit.say("")

    # ---- showing ---------------------------------------------------------------
    def follow(self, box):
        """Show the box: its weenie's SQL, or a note saying why there is none. The same
        weenie again keeps typing not applied and only checks whether it changed
        underneath."""
        b = self.builder
        enc = b.panel.enc
        if box is None:
            return self.note(NOTHING if b.tree is not None or b.gate.ok else b.gate.message)
        if box.kind == cv.END:
            return self.note("This row ends the roll above: it is no weenie, so it has no SQL.")
        if box.wcid is None:
            return self.note("\"+ N more\" stands for boxes not drawn: click it to draw them, then pick one.")
        d = b.draft
        part = enc.part(box.wcid) if enc is not None else None
        own = not ((d is not None and box.wcid in d.weenies)
                   or (part is not None and not baseace.is_library(part.path)))
        same = box.wcid == self.wcid and own == self.readonly
        self.wcid, self.key, self.readonly = box.wcid, box.key, own
        self._heading(box)
        self.why.setText(WHY_READ_ONLY if own else "")
        self.why.setToolTip(WHY_READ_ONLY if own else "")
        self.why.setVisible(own)
        if not same:
            self.burst += 1
            self.live = None
            self.stale, self.shown_text = False, None
            self._clear()
        self.request()

    def _heading(self, box):
        self.label = self.builder.panel.label(box.wcid)
        head = f"{self.label} - {box.words or box.kind}" + (" - read only" if self.readonly else "")
        self.heading.setText(head)
        self.heading.setToolTip(head)

    def reload(self):
        """"From the weenie": the weenie's SQL again, the typing dropped."""
        if self.wcid is None:
            return False
        self.burst += 1
        self.stale, self.live, self.shown_text = False, None, None
        self.edit.timer.stop()
        self.edit.broken, self.edit.unread = None, False
        self.request()
        return True

    def mark_stale(self):
        """The other tab applied: the weenie is not as this one shows it."""
        if self.wcid is not None:
            self.live = None
            self.request()

    def request(self):
        """Ask for the weenie's text: from the cache at once, else from the worker."""
        b = self.builder
        wcid, d = self.wcid, b.draft
        self._token += 1
        token = self._token
        if (not self.readonly and d is not None and wcid in d.weenies and self.live is not None
                and d.weenies[wcid] is self.live and d.group == self.live_group):
            self.waiting = False            # the draft holds what is shown: nothing to write again
            self._enable()
            return None
        self.live = None
        writer = WeenieWriter(b.panel.lookups)
        self._key = None
        if self.readonly:
            enc, stock = b.panel.enc, b.stock_files
            folders = b.panel.baseace.sources(baseace.WEENIES) if b.panel.baseace is not None else []

            def make():
                path = cp.source(enc, wcid, folders, stock)
                if path is None:
                    raise OSError(cp.missing_said(wcid, folders))
                return raw_text(path)
        elif d is not None and wcid in d.weenies:
            weenie = d.weenies[wcid]
            make = lambda: writer.write(weenie)                       # noqa: E731
        else:
            path = b.panel.enc.part(wcid).path
            try:
                st = os.stat(path)
                self._key = (path, st.st_size, st.st_mtime_ns)
            except OSError:
                self._key = None
            if self._key in self._cache:
                return self._arrive(token, self._cache[self._key], None)
            make = lambda: writer.write(sqlread.parse_file(path))     # noqa: E731
        self.waiting = True
        self._enable()
        if not self.dirty:
            self.say(f"Reading the SQL of {self.label}…")
        self._writer.ask((token, make))
        return None

    def _arrive(self, token, text, error):
        if token != self._token:
            return                              # for a box no longer picked, or an older state of it
        self.waiting = False
        if text is None:
            self.say(f"The SQL of {self.label} could not be read - {error}")
            self._enable()
            return
        if self._key is not None:
            self._cache[self._key] = text
        if self.dirty:
            if self.shown_text is not None and text != self.shown_text:
                self.stale = True
                self.edit.timer.stop()
                self.say(f"{self.label} changed underneath (a step on the page, or the emote script, changed "
                         f"it). Your typing is kept and not applied; \"From the weenie\" shows it as it is now.")
        else:
            self.edit.put(text)
            self.shown_text = text
            if self.readonly:
                self.say("A Base ACE weenie: shown as it is, read only.")
        self._enable()
        self.arrived.emit()

    # ---- typing and applying ---------------------------------------------------
    def _typed(self):
        now = time.monotonic()
        if now - self._last_key > BURST_GAP:
            self.burst += 1                 # a pause long enough ends a burst: the next apply is a new Undo
        self._last_key = now

    def _apply(self, weenie):
        """The editor read the text as a weenie: the Build page puts it on the draft.
        A sentence when it will not (nothing is applied), else None."""
        if self.wcid is None or self.readonly:
            return "There is no weenie of this folder to put it on: pick a box."
        if self.stale:
            return (f"{self.label} changed underneath this text, so it is not applied: "
                    f"\"From the weenie\" shows it as it is now.")
        return self.builder.apply_sql(self, weenie)

    def _unread(self, _why):
        self._enable()

    def applied(self):
        """The Build page put the text on the draft: the draft's weenie now holds what is
        shown, so the text is kept as typed (the caret where it is)."""
        b = self.builder
        self.stale = False
        d = b.draft
        self.live = d.weenies.get(self.wcid) if d is not None else None
        self.live_group = d.group if d is not None else None
        box = b.canvas.box()
        if box is not None and box.wcid == self.wcid:
            self._heading(box)          # its name may be what was typed
        self.shown_text = self.text()

    def flush(self):
        """Read typing waiting for its pause now (the timer, or a step about to be
        taken). Returns why it does not read, or None when the weenie is what the
        text says."""
        if self.wcid is None:
            return None
        return self.edit.flush()

    def drop_typing(self):
        """Typing let go (Discard all): it was never on a weenie."""
        self.edit.timer.stop()
        self.edit.broken, self.edit.unread = None, False

    def stop(self):
        """Ask for nothing more: a text on its way is dropped when it arrives."""
        self.edit.timer.stop()
        self._token += 1
        self._writer.job = None
        self._writer.finish()
