"""A new NPC's Emotes heading (step 4 of the window's rebuild, piece 1; his "Emotes = the
weenie tab's Emotes", Dec 2): the NPC's emotes as a weenie tab shows a weenie's, a switch at its
head reading "Script" and "Outline". Script is the EmoteScript text (`core.scriptedit`), Outline
the advanced emote editor's outline (`core.emoteoutline.EmoteOutline`), the same two a weenie
tab's Emotes tab has; a panel imports `core` alone, so both come from there and the switch is
drawn here as the weenie tab's is drawn.

**What they show and where an edit goes.** The NPC being made has no weenie of its own until
Save: the other headings' picks make it (`make`). So each view shows the NPC as Save would write
it now (`_sql_weenie`, what the SQL heading shows), and an edit is put on it the way typing in the
SQL heading is (`sql_typed`, `core/npcsql.py`): sets that read back as what the Actions heading
writes are read into it, and the rest are kept as typed and saved over what the picks make - the
SQL heading's line says "Kept as typed: the emote sets", and a later change on Actions wins over
them, said there, as for any typed row. One NPC, one unsaved state and one Save: the top bar's.

A script that does not read is on nothing (half a chain is worse than none, as on a weenie tab):
its problems are listed under it and the line says so. Typing is put on the NPC 0.4 seconds
after it stops (making the NPC and reading it back on every key is a few
milliseconds, but the SQL heading's own typing waits for a pause too). Each edit is one step of
the tab's Undo (`npctab.py`), a burst of typing one step. The views are shown afresh from the
NPC when the heading is opened and after any other edit while it shows.

A mixin of `NpcTab` (npctab.py) alone.
"""
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (QButtonGroup, QHBoxLayout, QLabel, QPushButton, QStackedWidget, QVBoxLayout,
                               QWidget)

from core import theme
from core.emoteoutline import EmoteOutline
from core.roomy import loose
from core.scriptedit import ScriptEditor, names as script_names
from core.weenie.emotescript import render

EMOTES_TAB = "Emotes"
SCRIPT_VIEW, OUTLINE_VIEW = "Script", "Outline"
VIEW_TIPS = {SCRIPT_VIEW: "The NPC's emotes as EmoteScript text, typed: what reads is on the NPC once you pause",
             OUTLINE_VIEW: "The NPC's emotes as an outline: every trigger, test and branch, each row editable in "
                           "plain words. The same emotes as the script"}
PAUSE_MS = 400
NO_NPC = "Pick a race first: there is no NPC to show the emotes of."
SHOWN = ("The emotes this NPC is saved with. What reads is put on it as the SQL heading's typing is: what the Actions "
         "heading can hold is read into it, the rest kept as typed.")
NOT_READ = "Not on the NPC: the script has lines that do not read (listed under it). Nothing is put on until it reads."
TYPING_STEP, OUTLINE_STEP = "Typing in Script", "Outline"
REFUSED = "Not on the NPC: {why}"


class EmotesTab:
    """The Emotes heading of a new NPC's tab."""

    def _emotes_tab(self):
        page = QWidget()
        v = QVBoxLayout(page)
        head = QWidget(page)
        hl = QHBoxLayout(head)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(0)
        self.emo_group = QButtonGroup(head)
        self.emo_buttons = {}
        for name in (SCRIPT_VIEW, OUTLINE_VIEW):
            b = QPushButton(name, head)
            b.setCheckable(True)
            b.setToolTip(VIEW_TIPS[name])
            b.clicked.connect(lambda _c=False, n=name: self.emotes_view(n))
            self.emo_group.addButton(b)
            hl.addWidget(b)
            self.emo_buttons[name] = b
        hl.addStretch(1)
        c = theme.frame_colours()
        # the view shown stands out, as on a weenie tab's Emotes tab
        head.setStyleSheet(f"QPushButton {{ padding: 3px 14px; }} QPushButton:checked {{ background: {c['accent']}; "
                           f"color: {c['accent_text']}; font-weight: bold; border: 1px solid {c['tab_line']}; }}")
        self.emo_buttons[SCRIPT_VIEW].setChecked(True)
        v.addWidget(head)
        self.emo_line = loose(QLabel("", page))
        self.emo_line.setWordWrap(True)
        v.addWidget(self.emo_line)
        self.emo_script = ScriptEditor()
        self.emo_script.editor.setUndoRedoEnabled(False)     # Ctrl+Z is the tab's (npctab.py)
        self.emo_script.setMinimumHeight(160)
        self.emo_script.edited.connect(self._emotes_typed)
        self.emo_outline = EmoteOutline(self.lookups, self.projects, confirm=lambda t, x: self.confirm(t, x),
                                        choose_item=lambda title: self._choose_item(title),
                                        unsaved=lambda: bool(self.all_unsaved()))
        self.emo_outline.history_rows = lambda: [(r, role) for r, role in zip(self.history_rows(), ("undo", "redo"))]
        self.emo_outline.edited.connect(self._emotes_outlined)
        self.emo_views = QStackedWidget(page)
        self.emo_views.addWidget(self.emo_script)
        self.emo_views.addWidget(self.emo_outline)
        v.addWidget(self.emo_views, 1)
        self.emo_timer = QTimer(self)
        self.emo_timer.setSingleShot(True)
        self.emo_timer.setInterval(PAUSE_MS)
        self.emo_timer.timeout.connect(self._emotes_put_script)
        self.emo_weenie = None          # the NPC as last shown here
        self.emotes_page = page
        self.tabs.addTab(page, EMOTES_TAB)
        return page

    # ---- the two views --------------------------------------------------------------
    def emotes_view(self, name):
        """Show "Script" or "Outline". Outline only while the script reads (as a weenie tab's)."""
        if name == OUTLINE_VIEW and self.emo_timer.isActive():
            self._emotes_put_script()
        if name == OUTLINE_VIEW and self.emo_script.last is not None and self.emo_script.last.errors:
            self.emo_line.setText(NOT_READ)
            name = SCRIPT_VIEW
        self.emo_views.setCurrentWidget(self.emo_outline if name == OUTLINE_VIEW else self.emo_script)
        self.emo_buttons[name].setChecked(True)
        return name

    def emotes_shown_view(self):
        return OUTLINE_VIEW if self.emo_views.currentWidget() is self.emo_outline else SCRIPT_VIEW

    def emotes_show(self):
        """Both views from the NPC as it is now (the heading opened, or another edit made)."""
        self.emo_timer.stop()
        w = self._sql_weenie()
        self.emo_weenie = w
        if w is None:
            self.emo_script.show_text("")
            self.emo_script.recheck()
            self.emo_outline.hold(None)
            self.emo_line.setText(NO_NPC)
            return None
        self.emo_script.show_text(self._emotes_text(w))
        self.emo_script.recheck(w.class_id)
        self.emo_outline.hold(w)
        self.emo_line.setText(SHOWN)
        return w

    def _emotes_text(self, w):
        lk = self.lookups
        return render(w.emotes, names=script_names(None, lk), spells=getattr(lk, "spell_names", None) or {}) \
            if w.emotes else ""

    # ---- an edit put on the NPC -----------------------------------------------------
    def _emotes_typed(self):
        self.emo_timer.start()

    def _emotes_put_script(self):
        """The script as typed, put on the NPC when it reads."""
        self.emo_timer.stop()
        w = self.emo_weenie
        if w is None:
            return False
        script = self.emo_script.recheck(w.class_id)
        if script.errors:
            self.emo_line.setText(NOT_READ)
            return False
        return self._emotes_put(script.sets, TYPING_STEP, "emotes script")

    def _emotes_outlined(self):
        w = self.emo_weenie
        if w is None:
            return False
        if self._emotes_put(list(w.emotes), OUTLINE_STEP, None):
            self.emo_script.show_text(self._emotes_text(self.emo_weenie))
            self.emo_script.recheck(self.emo_weenie.class_id)
        return True

    def _emotes_put(self, sets, words, key):
        """`sets` put on the NPC as Save makes it now (`sql_typed`), one step of the tab's Undo."""
        fresh = self._sql_weenie()            # the picks as they are now, never a stale copy's
        if fresh is None:
            return False
        fresh.emotes = list(sets)
        self._emo_putting = True
        try:
            why = self.step_said(words, key, lambda: self.sql_typed(fresh))
        finally:
            self._emo_putting = False
        if why:
            self.emo_line.setText(REFUSED.format(why=why))
            return False
        self.emo_weenie = self._sql_weenie()
        self.emo_line.setText(SHOWN)
        if self.emotes_shown_view() == SCRIPT_VIEW:
            self.emo_outline.hold(self.emo_weenie)    # the outline follows; the script stays as typed
        return True
