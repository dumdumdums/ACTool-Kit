"""The Script tab: emotes as EmoteScript text.

A grid is the wrong shape for a real emote script. The one that prompted this is 700
lines of "one more reward at this probability", and the chain an author thinks in is
a tree while the database stores flat sets joined by a quest string. So the text is
the editing surface, and the grid stays for poking at a single field.

Load brings in a `.es` file written anywhere; Apply compiles it onto the open weenie;
File ▸ Save .es… writes it back out (a row of File while this tab is shown). Nothing is applied while
there are errors, because half a chain is worse than none.

**On a weenie tab** (step 2 of the window's rebuild, piece 3; his "go", Dec 2) the tab has two
views, a switch at its head reading "Script" and "Outline" (`add_outline`): Script is all of
the above, Outline the advanced emote editor's outline (`core.emoteoutline.EmoteOutline`)
over the same weenie, so the weenie tab's Save writes what either changed. The Outline is the
advanced emote editor ("Advanced editor…" went with the whole panel, step 14); "Save .es…" is a button beside "Load .es…" at
the head of the script, and both are rows of File under the tab's "Weenie" heading
(`load_es`, `save_es`). Which view may be shown is the tab's to say (`may_show`). Each
edit put on the weenie tells a weenie tab what it was, for its Undo (`_put`'s `step`, the
tab's `next_step`; piece 5, `undo.py`): typing a burst ("Typing in Script"), and a paste,
a loaded `.es`, a library Insert and Apply a step each.

The editor itself - the text, its problem list, the rule that nothing with an
error is applied - is `core.scriptedit`, shared with the Encounters panel's
script pane. What is here is this tab's own: the buttons, the library, and
applying as you type.
"""
import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QLabel, QPushButton, QSplitter,
                               QStackedWidget, QVBoxLayout, QWidget)

from core.counting import counted
from core import settings, viewswitch, vscodeview
from core.fileact import FileRow
from core.scriptedit import (ScriptEditor, check_text, names as script_names, read_file, refusal,
                             write_file)
from core.weenie.emotescript import render

from .library import EmoteLibrary

K = "panel.weenie.script."
READ_ONLY = "This weenie is read-only here: nothing in its emotes can be changed"
LOAD_ES, SAVE_ES = "Load .es\u2026", "Save .es\u2026"
SCRIPT_VIEW, OUTLINE_VIEW = "Script", "Outline"
# the words of a step of a weenie tab's Undo (`undo.py`): typing is a burst, the others one step each
TYPING_STEP, PASTE_STEP, LOAD_STEP, INSERT_STEP = "Typing in Script", "Paste in Script", "Load .es", "Insert in Script"
CODE_STEP = "Saved in VS Code"
VIEW_TIPS = {SCRIPT_VIEW: "The emotes as EmoteScript text, typed: what reads is on the weenie at once",
             OUTLINE_VIEW: "The emotes as an outline: every trigger, test and branch, each row editable in plain "
                           "words. The same weenie as the script: an edit in one shows in the other"}


class ScriptTab(QWidget):
    def __init__(self, panel):
        super().__init__()
        self.panel = panel
        self.path = None
        self.applied = None
        self._dirty = False
        self._step = None                 # what an edit about to come is, for a weenie tab's Undo

        # the text over its problems, shared with the Encounters panel's pane
        self.edit = ScriptEditor(K + "split")
        self.edit.edited.connect(self._changed)
        self.editor, self.problems, self.split = self.edit.editor, self.edit.problems, self.edit.split

        self.status = QLabel("")
        # Not word-wrapped: a wrapping label in a horizontal bar asks for height
        # for its width, and the bar then claimed a third of the tab. Anything
        # long enough to wrap belongs in the problem list underneath anyway.
        self.status.setTextInteractionFlags(Qt.TextSelectableByMouse)

        load = QPushButton(LOAD_ES)
        load.setToolTip("Read a script written anywhere into the editor")
        load.clicked.connect(lambda _c=False: self.load_file())
        # a row of File while this tab is shown; Load .es… one too on
        # a weenie tab
        self.save_es = FileRow(SAVE_ES, self, lambda: self.save_file(),
                               tip="Write the script in the editor to a .es file you choose")
        self.load_es = FileRow(LOAD_ES, self, lambda: self.load_file(), tip=load.toolTip())
        self.outline = self.views = self.view_buttons = None      # a weenie tab's (`add_outline`)
        self._may_show = None
        rebuild = QPushButton("From weenie")
        rebuild.setToolTip("Rewrite the script from the weenie's current emotes")
        rebuild.clicked.connect(lambda _c=False: self.refresh(force=True))
        # There is no Apply button: an edit that compiles is already on the weenie.
        # A button that can never do anything is how a tool starts to rot.
        self._load = load
        bar = QHBoxLayout()
        self.bar = bar
        for b in (load, rebuild):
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

        # the script's own page: on a weenie tab one of two views (`add_outline`)
        self.script_page = QWidget()
        sl = QVBoxLayout(self.script_page)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.addLayout(bar)
        # The stretch is load-bearing: with both items at stretch 0 Qt shares the
        # spare height between them, and the button bar took a third of the tab.
        sl.addWidget(across, 1)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.addWidget(self.script_page, 1)

        # the same text in his own VS Code, docked (Windows; nothing of VS Code starts until it is shown)
        self.code_switch = None
        if vscodeview.available():
            self.code_switch = vscodeview.Switch(self.edit.show_code)
            view = vscodeview.CodeView(".es", self._working_name)
            view.saved.connect(self._code_saved)
            view.closed.connect(self._code_closed)
            view.said.connect(lambda text: self.status.setText(text) if self.edit.code_shown() else None)
            self.edit.add_code(view, self.code_switch)
            bar.insertWidget(0, self.code_switch.head)

        open_at_start = settings.load_value(K + "library.open", False, cast=bool)
        self.lib_button.setChecked(bool(open_at_start))
        self.library.setVisible(bool(open_at_start))

    # ---- a weenie tab's two views (piece 3) ------------------------------------------
    def add_outline(self, outline, may_show=None):
        """Make this a weenie tab's Emotes tab: the switch "Script" | "Outline" at its head
        over the two views, Script shown; "Save .es…" a button
        beside "Load .es…". `may_show(view)` is asked before a view is shown: False keeps
        the one shown (it says why)."""
        self.outline, self._may_show = outline, may_show
        # the switch the landblock tab's "Map" | "SQL" shares (`core.viewswitch`)
        head, self.view_group, self.view_buttons = viewswitch.make((SCRIPT_VIEW, OUTLINE_VIEW), VIEW_TIPS,
                                                                   self.show_view)
        self.views = QStackedWidget()
        lay = self.layout()
        lay.removeWidget(self.script_page)
        self.views.addWidget(self.script_page)
        self.views.addWidget(outline)
        lay.addWidget(head)
        lay.addWidget(self.views, 1)
        self.view_head = head
        self.save_es_btn = QPushButton(SAVE_ES)
        self.save_es_btn.setToolTip(self.save_es.toolTip())
        self.save_es_btn.clicked.connect(lambda _c=False: self.save_es.trigger())
        self.bar.insertWidget(1, self.save_es_btn)
        return head

    def view(self):
        """The view shown: "Script" or "Outline" (always Script on the whole panel)."""
        return OUTLINE_VIEW if self.views is not None and self.views.currentWidget() is self.outline else SCRIPT_VIEW

    def show_view(self, name):
        """Show "Script" or "Outline", if the tab lets it (`may_show`). Whether it is shown."""
        if self.views is None:
            return name == SCRIPT_VIEW
        ok = self._may_show(name) if self._may_show is not None else True
        if ok:
            self.views.setCurrentWidget(self.outline if name == OUTLINE_VIEW else self.script_page)
        self.view_buttons[self.view()].setChecked(True)
        return bool(ok) and self.view() == name

    # ---- the script in the docked VS Code (core/vscodeview.py) -----------------------
    def _working_name(self):
        w = self.panel.weenie
        return "" if w is None else f"{w.class_id} {w.name or w.class_name or ''}".strip()

    def show_code(self, name):
        """The switch "Toolkit" | "VS Code" over the script's text. Whether VS Code is shown."""
        return self.edit.show_code(name == vscodeview.CODE)

    def _code_closed(self, why):
        """VS Code's window went: the script's own box again."""
        if self.edit.code_shown():
            self.code_switch.picked = True      # not started again by "Always" on this box
            self.show_code(vscodeview.TOOLKIT)
            self.editor.viewport().update()
            self.status.setText(f"{why} Back in the toolkit's box.")

    def _code_saved(self, text):
        """VS Code saved its copy of the script: taken as typing in the box is, one step of Undo."""
        if text == self.text() or self.editor.isReadOnly():
            return False
        self._step = (CODE_STEP, None)
        try:
            self._set_text(text)
            self._changed()
        finally:
            self._step = None
        return True

    def show_library(self, on):
        """Open or close the library, and remember which."""
        self.library.setVisible(bool(on))
        settings.save_value(K + "library.open", bool(on))
        return bool(on)

    def set_editable(self, on):
        """Off for a weenie only looked at (ACE's own, from the library): the script
        can be read, searched and saved as a .es file, not typed into or loaded."""
        self.editor.setReadOnly(not on)
        if self.edit.code_shown():
            self.edit.code.put(self.text(), not on)
        self._load.setEnabled(bool(on))
        self.load_es.setEnabled(bool(on))
        if self.outline is not None:
            self.outline.set_locked("" if on else READ_ONLY)

    def insert_text(self, text):
        """Put library text in at the cursor, on its own line."""
        if not text or self.editor.isReadOnly():
            return False
        cursor = self.editor.textCursor()
        block = cursor.block().text()
        prefix = "" if (not block.strip() or cursor.atBlockStart()) else "\n"
        self._step = (INSERT_STEP, None)          # a step of its own on a weenie tab's Undo
        try:
            cursor.insertText(prefix + text.rstrip("\n") + "\n")
        finally:
            self._step = None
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
        self.status.setText(f"{counted(len(w.emotes), 'set')} from the weenie")
        self.recheck(None if prepared is None else prepared[1:])
        return True

    def _render(self, w):
        """The weenie's emotes as text, weenies named from the stock names (the whole panel's
        list named them from its folder first; step 14 took it out)."""
        return self.writer()(w)

    def writer(self):
        """`_render` with the names as they are now: a function of a weenie that holds
        the names, not the panel, so the panel's reader may run it on its own thread."""
        lk = getattr(self.panel, "lookups", None)
        names = script_names(None, lk)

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
        step = self._step or ((PASTE_STEP, None) if self.editor.pasting else (TYPING_STEP, "script"))
        script = self.recheck()
        # An edit that compiles goes straight onto the weenie. The parse has
        # already happened for the problem list, so this costs an assignment -
        # and it means what you see in the editor is what the weenie holds,
        # rather than what it held when you last remembered to press a button.
        if script is not None and not script.errors:
            if self._put(script, step):
                self.status.setText(f"{counted(len(script.sets), 'set')} on the weenie "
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
                "")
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
        if self.views is not None:
            self.show_view(SCRIPT_VIEW)          # what was loaded, and its problems, are the script's
        self._set_text(text)
        self._dirty = True
        script = self.recheck()
        applied = not script.errors and self._put(script, (LOAD_STEP, None))
        self.status.setText(
            f"Loaded {os.path.basename(path)} - {counted(len(script.sets), 'set')}"
            + (f", {counted(len(script.errors), 'problem')} - nothing applied"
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
                os.path.dirname(self.path) if self.path else (""),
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
        self._put(script, ("Apply script", None))
        self.status.setText(
            f"Applied - {counted(before, 'set')} replaced by {len(script.sets)} - not saved")
        return True

    def _put(self, script, step=None):
        """Put a compiled script onto the open weenie. Assumes it has no errors. `step`:
        (words, burst key) for a weenie tab's Undo (`undo.py`, `next_step`)."""
        w = self.panel.weenie
        if w is None:
            return False
        w.emotes = script.sets          # compiled with the weenie's id (`compile`)
        note = getattr(self.panel, "next_step", None)
        if step is not None and note is not None:
            note(*step)
        self.panel._touch()
        self.panel.refresh_emotes()
        self.applied = len(script.sets)
        return True

