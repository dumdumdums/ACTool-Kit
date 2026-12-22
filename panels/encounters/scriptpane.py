"""The Build page's script pane: the emotes of the box picked, as EmoteScript.

It is the one thing
beside the canvas (the page otherwise has no side panel, by his earlier call):
the editor is `core.scriptedit`, the same one the Weenie panel's Emotes tab uses.

* **What it shows.** A heading naming the weenie (WCID, name, kind), then its
  emotes written as EmoteScript, read from the draft when the draft has the
  weenie and from its file when not. A weenie with no emotes gives an empty
  editor to type in. A box that is not a weenie of this folder - the empty box,
  "+ N more", a row that ends a roll, one of ACE-World's own - gives a one-line
  note and nothing to edit.
* **Where the work happens.** Writing a weenie's emotes as text is quick for an
  ordinary weenie and not for the largest: ACE-World-16PY-Patches' 43398
  Nalicana (509 sets, 1,250 lines) took 28-32ms to read and 127-135ms to write
  as text (container, 2 cores, Nov 14). A click must not hold the window that
  long, so the reading and the writing are done on a worker thread
  (`_Writer`, a thread that lives while it has a job); the heading is shown at once, the editor
  is read-only until the text arrives, and a result for a box no longer picked
  is dropped. A file's text is kept while its size and time are unchanged, so
  clicking back to a box costs nothing. Checking the text (syntax and the emote
  rules) stays on the window thread, as the Emotes tab does it as you type.
* **Applying as you type**. There is no Apply button. Each keystroke checks the text; text with no
  error is applied to the draft once typing pauses (`APPLY_MS`, a single-shot
  timer started again by each keystroke, so a word typed is one apply, not one
  a letter), by the Build page (`Builder.apply_script`) as every other step is.
  Text with an error is not applied, and its problems are listed. **A burst of
  typing is one Undo**: every apply of the same weenie's typing joins the step
  before it (`Draft.apply(group=…)`) until another box is picked, "From the
  weenie" or a file is loaded, another step is taken, or typing stops for
  `BURST_GAP` seconds. What the draft holds after an apply is what the pane
  shows, so the text is not written again from the weenie (the caret stays
  where it is); the tree is drawn again only when what the boxes show changed
  (`Builder.apply_script`). Another step taken while typing waits for its pause
  applies the typing first (`flush`).
* **Load .es… and File ▸ Save .es…**. A file's text replaces the editor's and is applied the same
  way, at once when it has no error; typing not applied is asked about first.
  Reading and writing are `core.scriptedit.read_file` and `write_file`, the
  Weenie panel's Load and Save. The folder last used is remembered; the file
  dialogs are the attributes `ask_open` and `ask_save`.
* **Another box picked** while the text has an error asks whether to keep
  fixing it or discard it (`Builder.ask_unapplied`); with no error the typing
  is applied first and nothing is asked.
"""
import os
import threading
import time

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import QFileDialog, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from core.counting import counted
from core.fileact import FileRow
from core import gcwindow
from core.encounter import canvas as cv
from core.roomy import Flow
from core import projectfolders, settings
from core.scriptedit import ScriptEditor, read_file, write_file
from core.weenie import sqlread
from core.weenie.emotescript import render

K = "panel.encounters.build.script."
NOTHING = "Click a box to see its emotes here, as a script."
APPLY_MS = 600              # typing applied once it pauses this long
BURST_GAP = 3.0             # seconds without a keystroke that end a burst of typing (one Undo)


class _Names:
    """The names a script is written with: the folder read (with the draft
    laid over it) first, then the stock names. Only `get` is asked."""

    def __init__(self, enc, stock):
        self.enc, self.stock = enc, stock or {}

    def get(self, wcid, default=None):
        p = self.enc.part(wcid) if self.enc is not None else None
        if p is not None and p.name:
            return p.name
        return self.stock.get(wcid, default)


class _Writer(QObject):
    """Reads a weenie's file (when it is not in the draft) and writes its emotes
    as text, on a thread of its own. Touches no widget: the text crosses back as
    a signal, queued to the window thread since it is emitted from another.

    The thread lives only while there is a job: `ask` starts one when none is
    running, and it ends when the latest job is done, so nothing is left running
    when the window closes (a QThread kept for the panel's life aborted this
    suite's process at exit when a panel was not stopped, and the shell stops no
    panel). Only the latest job is done: one asked for while another is being
    written replaces any waiting."""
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
            token, emotes, path, names, spells = job
            last = token
            try:
                if emotes is None:
                    emotes = sqlread.parse_file(path).emotes
                text = render(emotes, names=names, spells=spells) if emotes else ""
            except Exception as err:            # a file that vanished, or a draft changed mid-write
                self.done.emit(token, None, f"{type(err).__name__}: {err}")
                continue
            self.done.emit(token, text, None)


class ScriptPane(QWidget):
    """The pane on the Build page's right. `follow(box)` shows a box."""
    arrived = Signal()

    def __init__(self, builder):
        super().__init__()
        self.builder = builder
        self.wcid = None             # the weenie shown, or None for a note
        self.key = None              # the key of the box it was picked on
        self.label = ""
        self.dirty = False           # typed in since it was shown or applied
        self.stale = False           # the weenie changed underneath unapplied typing
        self.shown_text = None       # the text as written from the weenie
        self.waiting = False         # a text is on its way
        self._token = 0
        self._cache = {}             # (path, size, mtime) -> text
        self._key = None             # the cache key of the text asked for, None for a draft's weenie
        self._words = None           # what to say when the text arrives, instead of how many sets
        self._writer = _Writer()
        self._writer.done.connect(self._arrive)
        self.burst = 0               # which burst of typing an apply belongs to: one Undo each
        self._last_key = 0.0
        self.live = None             # the emotes the last apply put on the weenie: the text shown is theirs
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(APPLY_MS)
        self.timer.timeout.connect(self.flush)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 0, 0, 0)
        self.heading = QLabel(NOTHING)
        self.heading.setTextInteractionFlags(Qt.TextSelectableByMouse)
        # cut short rather than as wide as the name: the pane may be dragged narrow
        self.heading.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.heading.setStyleSheet("font-weight: bold;")
        lay.addWidget(self.heading)
        bar = QWidget()
        flow = Flow(bar)
        self.reload_button = QPushButton("From the weenie")
        self.reload_button.setToolTip("Write the script again from the weenie's emotes as they are now, "
                                      "losing what was typed and not applied")
        self.reload_button.clicked.connect(lambda _=False: self.reload())
        flow.addWidget(self.reload_button)
        self.load_button = QPushButton("Load .es…")
        self.load_button.setToolTip("Put an EmoteScript file in the editor in place of its text: checked, "
                                    "and put on the weenie in the draft at once when it has no error")
        self.load_button.clicked.connect(lambda _=False: self.load_file())
        flow.addWidget(self.load_button)
        # a row of File while the Complex Encounter page is shown
        self.save_button = FileRow("Save .es\u2026", self, lambda: self.save_file(),
                                   tip="Write the script pane's text to an EmoteScript file")
        lay.addWidget(bar)
        # the file questions, replaced in tests: a path, or None
        self.ask_open = lambda start: QFileDialog.getOpenFileName(
            self, "Load an emote script", start, "EmoteScript (*.es);;All files (*)")[0] or None
        self.ask_save = lambda start: QFileDialog.getSaveFileName(
            self, "Save the script", start, "EmoteScript (*.es);;All files (*)")[0] or None
        self.status = QLabel("")              # one line, the rest in its tooltip: the pane keeps its room
        self.status.setWordWrap(False)
        self.status.setFixedHeight(self.status.fontMetrics().height() + 4)
        self.status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        lay.addWidget(self.status)
        self.edit = ScriptEditor(K + "split")
        self.edit.edited.connect(self._typed)
        self.edit.editor.setPlaceholderText("No emotes yet: type them here; they are put on the weenie in "
                                            "the draft as you pause.")
        lay.addWidget(self.edit, 1)
        self.setMinimumWidth(80)
        self._enable()

    # ---- showing -----------------------------------------------------------
    def say(self, text):
        self.status.setText(text)
        self.status.setToolTip(text)

    def text(self):
        return self.edit.text()

    def _enable(self):
        # read-only while its first text is on the way; typing already there stays editable
        on = self.wcid is not None and (self.dirty or not self.waiting) and not self.builder.read_only()
        self.edit.editor.setReadOnly(not on)
        self.reload_button.setEnabled(on)
        self.load_button.setEnabled(on)
        self.save_button.setEnabled(on)

    def note(self, text):
        """No weenie to show: a one-line note, and nothing to edit."""
        self.wcid, self.label, self.dirty, self.stale, self.shown_text = None, "", False, False, None
        self.waiting, self.live = False, None
        self.timer.stop()
        self.burst += 1
        self._token += 1
        self.heading.setText(text)
        self.heading.setToolTip(text)
        self.edit.show_text("")
        self.edit.problems.clear()
        self.say("")
        self._enable()

    def follow(self, box):
        """Show the box: its weenie's script, or a note saying why there is none.
        The same weenie again keeps unapplied typing and only checks whether it
        changed underneath."""
        b = self.builder
        enc = b.panel.enc
        if box is None:
            return self.note(NOTHING if b.tree is not None or b.gate.ok else b.gate.message)
        if box.kind == cv.END:
            return self.note("This row ends the roll above: it is no weenie, so it has no emotes.")
        if box.wcid is None:
            return self.note("\"+ N more\" stands for boxes not drawn: click it to draw them, then pick one.")
        if enc is None or enc.part(box.wcid) is None:
            return self.note(f"{b.panel.label(box.wcid)} is a Base ACE weenie, not in this folder: its emotes "
                             f"cannot be read or changed here.")
        same = box.wcid == self.wcid
        self.wcid, self.key = box.wcid, box.key
        self.label = b.panel.label(box.wcid)
        head = f"{self.label} - {box.words or box.kind}"
        self.heading.setText(head)
        self.heading.setToolTip(head)
        if not same:
            self.timer.stop()
            self.burst += 1
            self.live = None
            self.dirty, self.stale, self.shown_text = False, False, None
            self.edit.show_text("")
            self.edit.problems.clear()
            self.say("")
        self.request()

    def reload(self):
        """"From the weenie": the weenie's script again, the typing dropped."""
        if self.wcid is None:
            return False
        self.timer.stop()
        self.burst += 1
        self.dirty, self.stale, self.live = False, False, None
        self.shown_text = None
        self.request()
        return True

    def applied(self, words):
        """The Build page applied the text: the draft's weenie now holds what is
        shown, so the text is kept as typed (the caret where it is)."""
        b = self.builder
        self.dirty, self.stale = False, False
        self.timer.stop()
        w = b.draft.weenies.get(self.wcid) if b.draft is not None else None
        self.live = w.emotes if w is not None else None
        self.shown_text = self.text()
        self.say(words)
        self._enable()

    def flush(self):
        """Apply typing waiting for its pause now (the timer, or a step about to
        be taken). True when something was applied."""
        self.timer.stop()
        if self.wcid is None or not self.dirty or self.stale:
            return False
        return bool(self.builder.apply_script())

    def request(self):
        """Ask for the weenie's text: from the cache at once, else from the worker."""
        b = self.builder
        wcid, d = self.wcid, b.draft
        self._token += 1
        token = self._token
        self._words = None
        names = _Names(b.panel.enc, b.panel.stock)
        spells = getattr(b.panel.lookups, "spell_names", None) or {}
        if d is not None and wcid in d.weenies and self.live is not None and d.weenies[wcid].emotes is self.live:
            self.waiting = False            # the draft holds what is shown: nothing to write again
            self._enable()
            return None
        self.live = None
        if d is not None and wcid in d.weenies:
            job = (token, d.weenies[wcid].emotes, None, names, spells)
            self._key = None
        else:
            path = b.panel.enc.part(wcid).path
            try:
                st = os.stat(path)
                key = (path, st.st_size, st.st_mtime_ns)
            except OSError:
                key = None
            self._key = key
            if key in self._cache:
                return self._arrive(token, self._cache[key], None)
            job = (token, None, path, names, spells)
        self.waiting = True
        self._enable()
        if not self.dirty:
            self.say(f"Reading the emotes of {self.label}…")
        self._writer.ask(job)
        return None

    def _arrive(self, token, text, error):
        if token != self._token:
            return                              # for a box no longer picked, or an older state of it
        self.waiting = False
        if text is None:
            self.say(f"The emotes of {self.label} could not be read - {error}")
            self._enable()
            return
        if self._key is not None:
            self._cache[self._key] = text
        if self.dirty:
            if self.shown_text is not None and text != self.shown_text:
                self.stale = True
                self.timer.stop()
                self.say(f"{self.label} changed underneath (a step on the page changed its emotes). Your "
                         f"typing is kept and not applied; \"From the weenie\" shows it as it is now.")
        else:
            if text != self.text():
                self.edit.show_text(text)
            self.shown_text = text
            script = self.edit.recheck(self.wcid)
            self.say(self._words or (f"{counted(len(script.sets), 'set')} from the weenie" if text else
                                     f"{self.label} has no emotes: type them here."))
            self._words = None
        self._enable()
        self.arrived.emit()

    def load_file(self, path=None):
        """"Load .es…": the file's text in place of the editor's, checked as
        typing is and applied the same way: at once when it has no error, as a
        step of its own. Typing not applied is asked about first. True when
        loaded."""
        if self.wcid is None:
            return False
        if self.builder.read_only():
            self.builder.refuse()
            return False
        if self.dirty and not self.builder.panel.ask_yes(
                f"The script of {self.label} has typing that is not applied. Replace it with a file?"):
            return False
        if path is None:
            path = self.ask_open(settings.load_value(K + "es folder", "") or "")
            if not path:
                return False
        text, why = read_file(path)
        if text is None:
            self.say(f"{os.path.basename(path)} was not loaded. {why}")
            return False
        settings.save_value(K + "es folder", os.path.dirname(path))
        self.timer.stop()
        self.burst += 1
        self.edit.show_text(text)
        self.dirty, self.stale = True, False
        script = self.edit.recheck(self.wcid)
        name = os.path.basename(path)
        if script.errors:
            self.say(f"Loaded {name}: {counted(len(script.sets), 'set')}, {counted(len(script.errors), 'problem')} - "
                     f"nothing is applied until mended.")
        elif not self.builder.apply_script():
            self.say(f"Loaded {name}: {counted(len(script.sets), 'set')}, not applied - {self.status.text()}")
        else:
            self.say(f"Loaded {name}: {counted(len(script.sets), 'set')}, put on the weenie in the draft. Not written "
                     f"yet; Undo takes it back.")
        self._enable()
        return True

    def save_file(self, path=None):
        """"Save .es…": the editor's text to a file. True when written."""
        if self.wcid is None:
            return False
        if self.builder.read_only():
            self.builder.refuse()
            return False
        made = []
        if path is None:
            # the current project's ES folder (core/projectfolders.py), else where the last went
            _name, into = projectfolders.for_current(self.builder.panel.projects, projectfolders.ES)
            start = into or settings.load_value(K + "es folder", "") or ""
            made = projectfolders.make_for_dialog(into) if into else []
            path = self.ask_save(os.path.join(start, self.label + ".es"))
            if not path:
                projectfolders.unmake(made)
                return False
        why = write_file(path, self.text())
        projectfolders.unmake(made)          # only a folder left empty: one saved into stays
        if why:
            self.say(why)
            return False
        settings.save_value(K + "es folder", os.path.dirname(path))
        self.say(f"Saved {os.path.basename(path)}.")
        return True

    def _typed(self):
        if self.wcid is None:
            return
        now = time.monotonic()
        if now - self._last_key > BURST_GAP:
            self.burst += 1                 # a pause long enough ends a burst: the next apply is a new Undo
        self._last_key = now
        self.dirty = True
        script = self.edit.recheck(self.wcid)
        if script.errors:
            self.timer.stop()
            self.say(f"{counted(len(script.errors), 'problem')}: nothing is applied until mended.")
        elif not self.stale:
            self.timer.start()
            self.say("Typing: put on the weenie in the draft when you pause.")

    def stop(self):
        """Ask for nothing more: a text on its way is dropped when it arrives."""
        self.timer.stop()
        self._token += 1
        self._writer.job = None
        self._writer.finish()
