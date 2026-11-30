"""The Script tab: emotes as EmoteScript text.

A grid is the wrong shape for a real emote script. The one that prompted this is 700
lines of "one more reward at this probability", and the chain an author thinks in is
a tree while the database stores flat sets joined by a quest string. So the text is
the editing surface, and the grid stays for poking at a single field.

Load brings in a `.es` file written anywhere; Apply compiles it onto the open weenie;
File ▸ Save .es… writes it back out (a row of File while this tab is shown). "Advanced editor…" sends the weenie to the NPC Builder's
advanced emote editor through the hand-off: the one entry point the Weenie panel has to it. Nothing is applied while there are errors, because half a
chain is worse than none.

The editor itself - the text, its problem list, the rule that nothing with an
error is applied - is `core.scriptedit`, shared with the Encounters panel's
script pane. What is here is this tab's own: the buttons, the library, and
applying as you type.
"""
import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLabel, QPushButton, QSplitter, QVBoxLayout, QWidget

from core import settings
from core.fileact import FileRow
from core.scriptedit import (ScriptEditor, check_text, names as script_names, read_file, refusal,
                             write_file)
from core.weenie.emotescript import render

from .library import EmoteLibrary

K = "panel.weenie.script."
ADVANCED = "Advanced editor…"


class ScriptTab(QWidget):
    def __init__(self, panel):
        super().__init__()
        self.panel = panel
        self.path = None
        self.applied = None
        self._dirty = False

        # the text over its problems, shared with the Encounters panel's pane
        self.edit = ScriptEditor(K + "split")
        self.edit.edited.connect(self._changed)
        self.editor, self.problems, self.split = self.edit.editor, self.edit.problems, self.edit.split

        self.status = QLabel("")
        # Not word-wrapped: a wrapping label in a horizontal bar asks for height
        # for its width, and the bar then claimed a third of the tab. Anything
        # long enough to wrap belongs in the problem list underneath anyway.
        self.status.setTextInteractionFlags(Qt.TextSelectableByMouse)

        load = QPushButton("Load .es…")
        load.setToolTip("Read a script written anywhere into the editor")
        load.clicked.connect(lambda _c=False: self.load_file())
        # a row of File while this tab is shown
        self.save_es = FileRow("Save .es\u2026", self, lambda: self.save_file(),
                               tip="Write the script in the editor to a .es file you choose")
        rebuild = QPushButton("From weenie")
        rebuild.setToolTip("Rewrite the script from the weenie's current emotes")
        rebuild.clicked.connect(lambda _c=False: self.refresh(force=True))
        # There is no Apply button: an edit that compiles is already on the weenie.
        # A button that can never do anything is how a tool starts to rot.
        self._load = load
        # the NPC Builder's advanced emote editor, through the hand-off
        self.advanced = QPushButton(ADVANCED)
        self.advanced.setToolTip("Open this weenie's emotes in the NPC Builder's advanced emote editor: every "
                                 "trigger, test and branch as an outline, each row editable in plain words")
        self.advanced.clicked.connect(lambda _c=False: self.open_advanced())
        bar = QHBoxLayout()
        for b in (load, rebuild, self.advanced):
            bar.addWidget(b)
        bar.addWidget(self.status, 1)

        # The library sits beside the editor and inserts at the cursor. It is a
        # side pane rather than a dialog so you can read it while typing.
        self.library = EmoteLibrary(panel)
        self.library.insert.connect(self.insert_text)
        self.lib_button = QPushButton("Library")
        self.lib_button.setCheckable(True)
        self.lib_button.setToolTip(
            "What you can write, and your saved snippets")
        self.lib_button.toggled.connect(self.show_library)
        bar.insertWidget(3, self.lib_button)

        across = QSplitter(Qt.Horizontal)
        across.addWidget(self.edit)
        across.addWidget(self.library)
        across.setStretchFactor(0, 3)
        across.setSizes([820, 440])
        settings.restore_splitter(across, K + "across")
        across.splitterMoved.connect(
            lambda *_a: settings.keep_splitter(across, K + "across"))
        self.across = across

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.addLayout(bar)
        # The stretch is load-bearing: with both items at stretch 0 Qt shares the
        # spare height between them, and the button bar took a third of the tab.
        lay.addWidget(across, 1)

        open_at_start = settings.load_value(K + "library.open", False, cast=bool)
        self.lib_button.setChecked(bool(open_at_start))
        self.library.setVisible(bool(open_at_start))

    def open_advanced(self):
        """"Advanced editor…": the open weenie sent to the NPC Builder's advanced emote
        editor (`core.handoff.send_emotes`) - its file, or one of ACE's own by its WCID.
        It opens the file as it is on disk, so edits here must be saved first. What was
        said."""
        p = self.panel
        w = p.weenie
        reading = getattr(p, "reading", None)          # a weenie on its way: the one shown is not the one asked
        if w is None:
            said = "Open a weenie first"
        elif callable(reading) and reading() is not None:
            said = "A weenie is still being read: wait for it to open"
        elif getattr(p, "handoff", None) is None:
            said = "The NPC Builder cannot be reached from here"
        elif p.dirty or self._dirty:
            said = ("Save or discard the edits here first: the advanced editor opens the file as it is on disk")
        elif p.stock is not None and p.stock.get("template"):
            said = "A template opened read-only: \"Edit New\" makes a copy whose emotes can be edited there"
        elif p.stock is not None:
            said = p.handoff.send_emotes({"wcid": w.class_id, "base": True})
        elif p.path:
            said = p.handoff.send_emotes({"wcid": w.class_id, "path": p.path})
        else:
            said = "This weenie has no file yet: save it first"
        # the status is one line that does not wrap: a long answer (a path) is cut, whole in its tooltip
        self.status.setText(said if len(said) <= 60 else said[:59] + "…")
        self.status.setToolTip(said)
        return said

    def show_library(self, on):
        """Open or close the library, and remember which."""
        self.library.setVisible(bool(on))
        settings.save_value(K + "library.open", bool(on))
        return bool(on)

    def set_editable(self, on):
        """Off for a weenie only looked at (ACE's own, from the library): the script
        can be read, searched and saved as a .es file, not typed into or loaded."""
        self.editor.setReadOnly(not on)
        self._load.setEnabled(bool(on))

    def insert_text(self, text):
        """Put library text in at the cursor, on its own line."""
        if not text or self.editor.isReadOnly():
            return False
        cursor = self.editor.textCursor()
        block = cursor.block().text()
        prefix = "" if (not block.strip() or cursor.atBlockStart()) else "\n"
        cursor.insertText(prefix + text.rstrip("\n") + "\n")
        self.editor.setTextCursor(cursor)
        self.editor.setFocus()
        return True

    def reset(self, prepared=None):
        """Forget any edits and show the weenie that is now open.

        Called when the open weenie changes. Without it, a script typed against
        one weenie stayed in the editor over the next one, and Apply would have
        put it on the wrong weenie. `prepared`: the script already written and
        checked for it on the panel's reader thread (`preparer`), else made here.
        """
        self.path = None
        self.applied = None
        self._dirty = False
        return self.refresh(force=True, prepared=prepared)

    # ---- showing the weenie --------------------------------------------------
    def refresh(self, force=False, prepared=None):
        """Render the open weenie's emotes, unless the text has been edited.
        `prepared`: (text, Script, findings) made for it already (`preparer`)."""
        w = self.panel.weenie
        if w is None:
            self._set_text("")
            self.status.setText("")
            return False
        if self._dirty and not force:
            return False
        if prepared is None:
            self._set_text(self._render(w) if w.emotes else "")
        else:
            self._set_text(prepared[0])
        self._dirty = False
        self.status.setText(f"{len(w.emotes)} set(s) from the weenie")
        self.recheck(None if prepared is None else prepared[1:])
        return True

    def _render(self, w):
        """The weenie's emotes as text, weenies named from the folder open and,
        where it has none, from the stock names. The two are looked through, not
        copied together: copying the 44,731 stock names into the folder's, one at
        a time, was 4.6ms of every weenie opened, emotes or none."""
        return self.writer()(w)

    def writer(self):
        """`_render` with the names as they are now: a function of a weenie that holds
        the names, not the panel, so the panel's reader may run it on its own thread."""
        getter = getattr(self.panel, "names_by_wcid", None)
        lk = getattr(self.panel, "lookups", None)
        names = script_names(getter() if callable(getter) else None, lk)

        def write(w):
            return render(w.emotes, names=names, spells=getattr(lk, "spell_names", None) or {})
        return write

    def preparer(self):
        """What the panel's reader runs on its own thread for a weenie it has read, so
        that showing it here costs no writing or checking on the window thread:
        (text, Script, findings), as `refresh` would make them. Writing Vincadi's
        script and reading it back was about 55ms of the 94ms its opening held the
        window (container, Nov 20)."""
        write = self.writer()

        def prepare(w):
            text = write(w) if w.emotes else ""
            return (text,) + check_text(text, w.class_id)
        return prepare

    def _set_text(self, text):
        self.edit.show_text(text)

    def text(self):
        return self.editor.toPlainText()

    def _changed(self):
        self._dirty = True
        script = self.recheck()
        # An edit that compiles goes straight onto the weenie. The parse has
        # already happened for the problem list, so this costs an assignment -
        # and it means what you see in the editor is what the weenie holds,
        # rather than what it held when you last remembered to press a button.
        if script is not None and not script.errors:
            if self._put(script):
                self.status.setText(f"{len(script.sets)} set(s) on the weenie "
                                    f"- not saved")

    # ---- checking ------------------------------------------------------------
    def compile(self):
        """Parse what is in the editor. Returns the Script, errors and all."""
        w = self.panel.weenie
        return self.edit.compile(w.class_id if w else None)

    def recheck(self, checked=None):
        """Show syntax errors, then what the emote rules make of the result
        (`checked`: those already made, `ScriptEditor.recheck`)."""
        w = self.panel.weenie
        return self.edit.recheck(w.class_id if w else None, checked)

    def _goto(self, item):
        return self.edit.goto(item)

    # ---- the buttons ---------------------------------------------------------
    def load_file(self, path=None):
        """Read a script from disk into the editor. Does not touch the weenie."""
        if path is None:
            start = os.path.dirname(self.path) if self.path else (
                self.panel.folder or "")
            path, _ = QFileDialog.getOpenFileName(
                self, "Open an emote script", start,
                "EmoteScript (*.es);;All files (*)")
            if not path:
                return False
        text, why = read_file(path)
        if text is None:
            self.status.setText(why)
            return False
        self.path = path
        self._set_text(text)
        self._dirty = True
        script = self.recheck()
        applied = not script.errors and self._put(script)
        self.status.setText(
            f"Loaded {os.path.basename(path)} - {len(script.sets)} set(s)"
            + (f", {len(script.errors)} problem(s) - nothing applied"
               if script.errors else
               " - on the weenie, not saved" if applied else ""))
        return True

    def save_file(self, path=None):
        if path is None:
            base = "emotes.es"
            w = self.panel.weenie
            if w is not None:
                base = f"{w.class_id} {w.name or w.class_name or ''}".strip() + ".es"
            start = os.path.join(
                os.path.dirname(self.path) if self.path else (self.panel.folder or ""),
                base)
            path, _ = QFileDialog.getSaveFileName(
                self, "Save the script", start, "EmoteScript (*.es);;All files (*)")
            if not path:
                return False
        why = write_file(path, self.text())
        if why:
            self.status.setText(why)
            return False
        self.path = path
        self.status.setText(f"Saved {os.path.basename(path)}")
        return True

    def apply(self):
        """Replace the weenie's emotes with what the script compiles to."""
        w = self.panel.weenie
        if w is None:
            self.status.setText("Open a weenie first")
            return False
        script = self.compile()
        why = refusal(script)
        if why:
            self.status.setText(why)
            return False
        before = len(w.emotes)
        self._put(script)
        self.status.setText(
            f"Applied - {before} set(s) replaced by {len(script.sets)} - not saved")
        return True

    def _put(self, script):
        """Put a compiled script onto the open weenie. Assumes it has no errors."""
        w = self.panel.weenie
        if w is None:
            return False
        w.emotes = script.sets          # compiled with the weenie's id (`compile`)
        self.panel._touch()
        self.panel.refresh_emotes()
        self.applied = len(script.sets)
        return True

