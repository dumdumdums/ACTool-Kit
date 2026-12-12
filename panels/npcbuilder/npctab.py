"""A new NPC's tab (step 4 of the window's rebuild, piece 1 and Dec 2
"good"; the canvas boards "New-NPC-window" and "NPC-open"; `docs/Shell and saving.md` and the
NPC Builder's notes, "Decided").

The NPC Builder offers it as its middle part (`meta.py`, `core.panes.MIDDLE`): + New ▸ NPC…, File
▸ New ▸ NPC… and the New tab's NPC… row open the New NPC window (`core/npcnew.py`, the shell's),
which asks the name, the race and male or female, and the frame opens a tab "New NPC: <name>"
with the answer (`Frame.new_npc`). Each NPC is a tab of its own: nothing on screen is forgotten,
so the whole panel's "Forget it and start a blank NPC?" is never asked here. The WCID is still
chosen at Save. The shell imports this module the first time an NPC's tab opens.

**Today's widgets, not new ones.** A tab is an `NpcBuilder` made with a `tab_id` (`view.py`): the
same Who box, race buttons, Look, Clothes, Actions, Many and SQL, the same Save, the same 3D view
and Roll. It takes none of the hand-offs (the Quest builder's New NPC: the shell takes that one,
below), and it offers its File and Edit rows and registers its unsaved work under its own tab id,
so its × asks the frame's one-tab question about it alone. The whole NPC Builder panel is gone
(out of the panel list at step 7, its code at step 14).

**The layout** (`_build_tab`, the board "NPC-open"): in the middle, Who (Name, WCID, Details,
folded to one line as today) with the race buttons and male or female under it, always shown;
then the headings Look, Clothes, Actions, Many, SQL and Emotes, one showing (Emotes is a weenie
tab's Emotes: Script and Outline, `emotestab.py`; SQL is typed into as today, and the
bottom dock's SQL Preview shows the same SQL read-only: `sql_preview`, what Save would write now,
and, while there is no WCID to write it under, the tab's own words in its place, `sql_none`). The right
pane (`side()`): the NPC Inspector, `inspector.py`'s - Preview with Head close up, the view (its right
click: Model / Texture, Dressed, Clothing mod), the size line and "About this look", the folded rows
Roll a random look and Saved looks. (A saved NPC's tab has "Edit in NPC Builder" below them; this tab is the builder already, so none; Edit > Edit NPC stays.)

**Undo and Redo** (`core/history.py`, as a weenie tab's: back to when the tab opened, 200 steps;
Ctrl+Z and Ctrl+Y the tab's in every box). A step is a whole copy of what the NPC is made from
(`_tab_state`): the look Roll changes (`look_state`: race and sex, face, head and plating, the
worn list, split bands), what it does, the kill list, the name, a class name typed, the level,
the three ticks, the stock NPC its stats come from, and what is kept as typed in SQL or Emotes.
Two states are the same step when all of that is the same and the NPC writes the same SQL
(`_same_state`): what is kept as typed is compared by what it writes. Every change ends in
`_refresh_save` (a click, typing, a roll, a read-back), so a step is recorded there
(`_note_step`), its words worked out from the two states or said by the edit (`step_said`:
"Roll", "Saved look", "SQL tab", "Typing in Script", "Outline"). A roll is one step: "Undo roll"
beside Randomise is Edit ▸ Undo while the step to undo is a roll or a saved look put back. What
comes in by no edit of his - the stock NPCs read, so the stats list fills - replaces the state
it stands on (`History.rebase`), never a step. Many's names, pattern and ticks are not steps: Many
makes other NPCs, never this one.

**Saving** (File, `file_rows`): Save is the top bar's Save and Ctrl+S, "Save as…" (was
"Save NPC as…") Ctrl+Shift+S; Export ▸ holds Save picture as PNG…; under a heading "NPC
Builder": Copy what an NPC does…, Quest from a template…, Save as template… and Save all N NPCs.
Once saved the tab becomes that weenie's tab (`saved_as`, `Frame._npc_saved`): the weenie tab,
Properties and the rest, with this panel's Look, Clothes, Actions and Many beside them (piece 2,
`savedtab.py`). "Open in the Weenie panel" is gone from SQL.

**The Quest builder's New NPC…** (`Frame.new_npc_sent`) opens a tab with the banner "Making an
NPC for the quest …" and "Cancel: back to the Quest builder" at its head; Save sends it back
there as today (`saving.py`).
"""
import copy

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from core import history, npc, npcsql
from core.fileact import FileRow, changed
from core.roomy import Pages

from .emotestab import EmotesTab
from .inspector import SideBlock
from .npcaction import ONE_ONLY_TAB
from .view import NpcBuilder

TITLE, TITLE_NONE = "New NPC: {name}", "New NPC"
NO_NPC_YET = "{title} has no SQL to show yet: pick a race and a face first."
NO_WCID_YET = "{title} has no WCID to show yet, so no SQL Preview: {why}"
NO_WCID_FREE = "no WCID of the project's range is free."
GIVE_NAME_TAB = "Give the NPC a name, in the Name box at the top."
SAVE_AS_WORDS = "Save as…"
SAVE_TIP = ("Write the NPC again into the file it was saved to, under the same WCID. Before it has been saved, the "
            "same as \"Save as…\".")
SAVE_AS_TIP = ("Save it as a new NPC: into the current project's NPCs folder under its next free WCID, never over a "
               "file. Before it is saved, the same as Save.")
EXPORT_WORDS, EXPORT_TIP = "Export ▸", "Export: the 3D view's picture as a PNG"
HEADING = "NPC Builder"
MANY_FIRST = "Open the Many heading and type the names first: Save all N NPCs saves the NPCs listed there"
NEW_WORDS, NEW_TIP = "New ▸", "New: an NPC, a weenie, or a project"
UNDO_WORDS, REDO_WORDS = "Undo", "Redo"
UNDO_TIP, REDO_TIP = "Undo: {words}", "Redo: {words}"
NO_UNDO = "Nothing to undo: the NPC is as its tab opened"
NO_REDO = "Nothing to redo"
UNDONE, REDONE = "Undone: {words}.", "Redone: {words}."
UNDO_ROLL_TIP = "Put back what was there before the last roll or saved look: Edit ▸ Undo, while that is the last step"
NO_UNDO_ROLL = "Nothing to put back: the last step is not a roll"
ROLL_STEP, LOOK_STEP, SQL_STEP = "Roll", "Saved look", "SQL tab"
PROPERTY_STEP = "Property set from another tab"
ROLL_STEPS = (ROLL_STEP, LOOK_STEP)
# what the window's line and its questions say of it; the line adds "Not saved:" itself
UNSAVED, UNSAVED_NO_NAME = "a new NPC, {name}", "a new NPC with no name"
# a section of the state -> the words of a step that changed it, and the burst it belongs to
SECTIONS = (("name", "Name", "name"), ("class", "Class name", "class"), ("level", "Level", "level"),
            ("ticks", "Who's ticks", None), ("race", "Race and sex", None), ("look", "Look", None),
            ("worn", "Clothes", None), ("stats", "Stats copied from", None), ("does", "Actions", "actions"),
            ("key", SQL_STEP, None))


def build(services, path, tab_id, opener=None, base=None, new=None):
    return NpcTab(services, path, tab_id, opener, base, new)


class NpcTab(SideBlock, EmotesTab, NpcBuilder):
    saved_as = Signal(str)          # the file it was first saved to: the frame turns the tab into its weenie's
    dock_changed = Signal()         # what Save would write may have changed (the bottom dock's SQL Preview)
    one_only = ONE_ONLY_TAB         # the Actions heading names this tab's rows
    edit_button = False             # the Inspector's "Edit in NPC Builder": this tab is the builder already
    _history = None
    _restoring = False
    _step_note = None
    _emo_putting = False
    _want = (None, None)
    _discarded = False
    closed = False
    path = None                     # what the frame asks a tab of one thing for (no file until saved)

    def __init__(self, services, path, tab_id, opener=None, base=None, new=None):
        super().__init__(services, tab_id=tab_id)
        new = dict(new or {})
        self.opener = opener
        self.refused = ""
        self._want = (new.get("race"), new.get("sex"))
        self.give_name.setText(GIVE_NAME_TAB)
        history.claim_keys(self)           # Ctrl+Z and Ctrl+Y anywhere in the tab are its Undo and Redo
        self.sql.setUndoRedoEnabled(False)
        if new.get("quest") is not None:   # the Quest builder's New NPC… (`Frame.new_npc_sent`)
            self.new_npc_for({"quest": new.get("quest") or "", "project": new.get("project") or ""})
        self.name.setText(new.get("name") or "")   # after the quest's blank NPC, which empties the Name box
        self._say_source()

    # ---- the layout -------------------------------------------------------------------
    def _build_tab(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        self._status_line(lay)
        self._quest_row(lay)               # at the head of the tab
        self._who_box(self, lay)
        self._body_strip(self, lay)
        self.tabs = Pages(self)
        lay.addWidget(self.tabs, 1)
        self._side = QWidget()
        sl = QVBoxLayout(self._side)
        sl.setContentsMargins(4, 2, 4, 4)
        self._side_block(self._side, sl)      # the NPC Inspector (inspector.py)
        self._all_tabs()
        # the headings in the board's order, Look, Clothes, Actions, Many, SQL, Emotes
        bar = self.tabs.tabBar()
        bar.moveTab(self.tabs.indexOf(self.many_page), self.tabs.indexOf(self.save_page))
        self._emotes_tab()
        self.tabs.currentChanged.connect(lambda _i: self._heading_changed())

    def side(self):
        """The right pane's part: Preview - the 3D view, its lines and Roll."""
        return self._side

    def _heading_changed(self):
        if self.tabs.currentWidget() is self.emotes_page:
            self.emotes_show()

    # ---- what the frame asks of a tab of one thing ---------------------------------------
    def holds(self, path):
        return False                       # a new NPC holds no file: Save turns it into the weenie's tab

    def holds_base(self, _wcid):
        return False

    def tab_title(self):
        name = self.name.text().strip()
        return TITLE.format(name=name) if name else TITLE_NONE

    def tab_wcid(self):
        """The WCID the NPC was saved under (the tab bar shows it); None before a Save."""
        return self.saved_wcid()

    def _say_source(self):
        fm = self.services.get("filemenu")
        if fm is not None:
            fm.set_source_current(self.tab_id)     # the picked project's line; and the tab's title with it (the frame reads it then)

    def _name_changed(self, text):
        super()._name_changed(text)
        changed(self.services, self.tab_id)

    def let_go(self):
        """The tab closed: its Undo ended, its workers stopped, its number hold let go, and what
        the projects and the Folders menu tell it no longer heard (they hold it weakly, but a
        closed tab's widgets are gone before Python lets it go)."""
        self.closed = True
        if self._history is not None:
            self._history.end()
        if getattr(self.projects, "release", None) is not None:
            self.projects.release(self.hold_key)
        self.stop()

    def _project_changed(self, what):
        if not self.closed:
            super()._project_changed(what)

    def _folder_told(self, scan):
        if not self.closed:
            super()._folder_told(scan)

    def _place_changed(self, key):
        if not self.closed:
            super()._place_changed(key)

    def _start_race(self):
        """The race and sex the New NPC window asked."""
        rid, sid = self._want
        return (int(rid) if rid is not None else 0), sid

    # ---- unsaved work: a new NPC is unsaved until it is saved -----------------------------
    def new_unsaved(self):
        if self.face is None or self.cat is None or self._discarded:
            return []
        if self.saved_here is None:
            name = self.name.text().strip()
            return [UNSAVED.format(name=name) if name else UNSAVED_NO_NAME]
        return super().new_unsaved()

    def new_discard(self):
        super().new_discard()
        if self.saved_here is None:
            self._discarded = True

    def _save(self, again):
        first = self.saved_here is None
        path = super()._save(again)
        if path is not None:
            self._discarded = False
            if self._history is not None and self._history.started():
                self._history.mark_saved()
            if first:
                self.saved_as.emit(path)   # the frame turns this tab into the weenie's tab
        return path

    # ---- File and Edit --------------------------------------------------------------------
    def _rows(self):
        got = getattr(self, "_tab_rows", None)
        if got is None:
            def row(words, tip, **kw):
                return FileRow(words, self, tip=tip, enabled=kw.pop("enabled", False), layout=True, **kw)
            got = self._tab_rows = {
                "new": row(NEW_WORDS, NEW_TIP, enabled=True, submenu="new"),
                "save_as": row(SAVE_AS_WORDS, SAVE_AS_TIP, slot=self.save),
                "save_all": row("Save everything not saved", ""),     # the shell's own row goes here
                "heading": row(HEADING, "", heading=True),
                "undo": row(UNDO_WORDS, NO_UNDO, slot=self.undo), "redo": row(REDO_WORDS, NO_REDO, slot=self.redo)}
        for a in (self.again_btn, self.copy_npc_btn, self.template_use_btn, self.template_save_btn,
                  self.many_save_btn, self.png_btn):
            a.layout = True                 # File keeps the order given (`core/filemenu.py`)
        return got

    def file_rows(self):
        """File on a new NPC's tab: New ▸, Save, Save as…, Save everything not saved,
        Export ▸ (Save picture as PNG…), then under "NPC Builder" Copy what an NPC does…, Quest
        from a template…, Save as template… and Save all N NPCs - on every heading, each greyed
        with its reason where it has nothing to act on."""
        super().file_rows()                 # today's greying and tips, which the rows read
        r = self._rows()
        r["save_as"].setEnabled(self.save_btn.isEnabled())
        r["save_as"].setToolTip(SAVE_AS_TIP if self.save_btn.isEnabled() else self.save_btn.toolTip())
        self.png_row()
        if self.many_last is None:           # Many works its batch out only while shown (many.py)
            self.many_save_btn.setEnabled(False)
            self.many_save_btn.setToolTip(MANY_FIRST)
        export = getattr(self, "_export_row", None)
        if export is None:
            export = self._export_row = FileRow(EXPORT_WORDS, self, tip=EXPORT_TIP, layout=True)
            export.submenu = (self.png_btn,)
        return [(r["new"], "new"), (self.again_btn, "save"), (r["save_as"], "save_as"), (r["save_all"], "save_all"),
                export, None, r["heading"], self.copy_npc_btn, self.template_use_btn, self.template_save_btn,
                self.many_save_btn]

    def edit_rows(self):
        """Edit on a new NPC's tab: Undo and Redo, the tab's own history."""
        self._lights()
        r = self._rows()
        return [(r["undo"], "undo"), (r["redo"], "redo")] + self.edit_npc_rows()

    def history_rows(self):
        r = self._rows()
        return r["undo"], r["redo"]

    # ---- Undo and Redo -------------------------------------------------------------------
    def _hist(self):
        if self._history is None:
            self._history = history.History(copy.deepcopy, self._same_state)
        return self._history

    def _tab_state(self):
        """What the NPC is made from now, or None before there is one."""
        if self.face is None or self.cat is None or self.race is None:
            return None
        return {"race": (self.race["id"], self.sex["id"] if self.sex else None),
                "look": self.look_state(), "does": copy.deepcopy(self.does), "kill": list(self.kill_creatures),
                "name": self.name.text(), "class": self.class_name.text() if self.class_typed else None,
                "level": self.level.value(), "stats": self.stats.currentData(),
                "ticks": [b.isChecked() for b in (self.attackable, self.talk, self.give)],
                "typed": copy.deepcopy(self.typed), "said": list(self._typed_said), "key": self._new_key()}

    @staticmethod
    def _same_state(a, b):
        return all(a.get(k) == b.get(k) for k in a if k not in ("typed", "said"))

    @staticmethod
    def _section(a, b, k):
        if k == "look":
            keep = ("worn",)
            return {x: v for x, v in a["look"].items() if x not in keep} != \
                {x: v for x, v in b["look"].items() if x not in keep}
        if k == "worn":
            return a["look"].get("worn") != b["look"].get("worn")
        if k == "does":
            return a["does"] != b["does"] or a["kill"] != b["kill"]
        return a.get(k) != b.get(k)

    def step_words(self, a, b):
        """(words, burst key) of the step from state `a` to state `b`."""
        changed_ = [(w, key) for k, w, key in SECTIONS if self._section(a, b, k)]
        if a.get("race") != b.get("race"):      # a race picked changes its look too: one step, so named
            return "Race and sex", None
        if not changed_:
            return SQL_STEP, None
        if len(changed_) > 2 or (changed_[-1][0] == SQL_STEP and len(changed_) > 1):
            changed_ = [c for c in changed_ if c[0] != SQL_STEP] or changed_
        if len(changed_) == 1:
            return changed_[0]
        return f"{changed_[0][0]} and {len(changed_) - 1} more", None

    def step_said(self, words, key, fn):
        """Run `fn` as one step called `words` (a burst `key`, or one of its own)."""
        self._step_note = (words, key or object())
        try:
            return fn()
        finally:
            self._step_note = None

    def randomise(self):
        return self.step_said(ROLL_STEP, None, lambda: NpcBuilder.randomise(self))

    def put_back_look(self, name):
        return self.step_said(LOOK_STEP, None, lambda: NpcBuilder.put_back_look(self, name))

    def sql_typed(self, w):
        if self._step_note is not None:
            return NpcBuilder.sql_typed(self, w)
        return self.step_said(SQL_STEP, "sql", lambda: NpcBuilder.sql_typed(self, w))

    def value_of(self, table, ty):
        """What the NPC would be saved with for one property, or 0 ("Use on the open weenie" says which
        weenies already point at a table: `core.usewindow`)."""
        if self.face is None or self.cat is None:
            return 0
        wcid, cid = self._sql_ids()
        return npcsql.props_of(self.make(wcid, cid or None)).get((table, ty)) or 0

    def apply_look(self, look):
        """Properties sent from another tab ("Use on the open weenie" of a Treasure table tab; `look` as
        `WeeniePanel.apply_look`'s): each kept as typed, as typing it into the SQL tab keeps it
        (`core.npcsql.Typed`), one Undo step. Not saved. What it did, in words."""
        who = self.tab_title()
        if self.face is None or self.cat is None:
            return f"{who}: pick a race and a face first: there is no NPC to put it on"
        wcid, cid = self._sql_ids()
        base = npcsql.props_of(self.make(wcid, cid or None, typed=False))
        done = []
        for table, ty, value in look.get("rows") or ():
            if self.value_of(table, ty) == value:
                continue
            self.typed.props[(table, ty)] = value
            self.typed.base[(table, ty)] = base.get((table, ty))
            done.append(npcsql.prop_words((table, ty)))
        if not done:
            return f"{who} already has the look of \"{look.get('name') or 'the template'}\""
        self.step_said(PROPERTY_STEP, None, self._refresh_all)
        return f"Set {', '.join(done)} on {who} from \"{look.get('name') or 'the template'}\" - not saved"

    def _refresh_save(self):
        super()._refresh_save()
        if self.again_btn.isEnabled():
            self.again_btn.setToolTip(SAVE_TIP)    # its greyed reason gone with the greying
        self._note_step()
        self.dock_changed.emit()

    # ---- the bottom dock's SQL Preview ------
    def _preview_wcid(self):
        """The WCID Save would write under now: the file's own once saved, else one typed in the WCID
        box, else the next free one of the project's range (`core.npc.next_wcid`, what Save takes);
        None when there is none."""
        return self.wcid_now()

    def sql_preview(self):
        """What Save would write now, by Save's own writer and `make`: the same text the SQL
        heading shows, read-only. None (the tab's own words in `sql_none`) while there is no NPC
        yet or no WCID to write it under: a WCID is never invented."""
        if self.face is None or self.cat is None:
            return None
        wcid = self._preview_wcid()
        if not wcid:
            return None
        cid = self.look_file_id() if self.has_look_file() else 0
        return self._sql_write(self.make(wcid, cid or None))

    def sql_none(self, title):
        """Why there is no SQL Preview: the dock shows these words in its place."""
        if self.face is None or self.cat is None:
            return NO_NPC_YET.format(title=title)
        _project, _folder, why = npc.where_to(self.projects)
        return NO_WCID_YET.format(title=title, why=why or NO_WCID_FREE)

    def _note_step(self):
        if self._restoring or self.filling:
            return False
        st = self._tab_state()
        if st is None:
            return False
        h = self._hist()
        if not h.started():
            h.start(st, saved=False)
            self._lights()
            return False
        if self._step_note is not None:
            words, key = self._step_note
        else:
            words, key = self.step_words(h.states[h.at][0], st)
        made = h.record(st, words, key)
        if made:
            self._lights()
            changed(self.services, self.tab_id)
            if (self.tabs.currentWidget() is getattr(self, "emotes_page", None) and not self._emo_putting):
                self.emotes_show()
        return made

    def _read(self, got):
        super()._read(got)
        self._rebase()

    def _stocked(self, got):
        super()._stocked(got)
        self._rebase()

    def _rebase(self):
        """What came in by no edit of his (the dat, the stock NPCs) is where the tab stands."""
        st = self._tab_state()
        if st is not None and self._history is not None and self._history.started():
            self._history.rebase(st)

    def _settle(self):
        """What is typed and not yet put on is put on first, as the step it is."""
        if self.emo_timer.isActive():
            self._emotes_put_script()
        self.sql_edit.flush()

    def undo(self):
        self._settle()
        got = self._hist().undo()
        if got is None:
            return False
        self._put_tab_state(got[0])
        self.say(UNDONE.format(words=got[1]))
        return True

    def redo(self):
        self._settle()
        got = self._hist().redo()
        if got is None:
            return False
        self._put_tab_state(got[0])
        self.say(REDONE.format(words=got[1]))
        return True

    def _put_tab_state(self, st):
        self._restoring = True
        try:
            self._put_state(st["look"])
            self.typed = st["typed"]
            self._typed_said = list(st["said"])
            self._sql_key = None
            self.sql_edit.put("")              # typing put aside: _refresh_save writes the text
            self.set_action(st["does"])
            self.kill_creatures = list(st["kill"])
            self._fill_kill_list()
            for b, on in zip((self.attackable, self.talk, self.give), st["ticks"]):
                b.setChecked(on)
            self.level.setValue(st["level"])
            self.name.setText(st["name"])
            self.class_typed = st["class"] is not None
            if self.class_typed:
                self.class_name.setText(st["class"])
            k = self.stats.findData(st["stats"])
            if k >= 0:
                self.stats.setCurrentIndex(k)
            self._refresh_all()
        finally:
            self._restoring = False
        if self.tabs.currentWidget() is self.emotes_page:
            self.emotes_show()
        self._lights()
        changed(self.services, self.tab_id)

    def _lights(self):
        r = self._rows()
        h = self._hist()
        u, w = h.undo_words(), h.redo_words()
        r["undo"].setEnabled(u is not None)
        r["undo"].setToolTip(UNDO_TIP.format(words=u) if u is not None else NO_UNDO)
        r["redo"].setEnabled(w is not None)
        r["redo"].setToolTip(REDO_TIP.format(words=w) if w is not None else NO_REDO)
        roll = u in ROLL_STEPS
        self.undo_roll_tab.setEnabled(roll)
        self.undo_roll_tab.setToolTip(UNDO_ROLL_TIP if roll else NO_UNDO_ROLL)

    def _undo_roll_pressed(self):
        self.undo()

    def _roll_refresh(self):
        super()._roll_refresh()
        if self._history is not None:
            self._lights()
