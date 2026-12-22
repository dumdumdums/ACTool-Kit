"""A weenie tab's Edit ▸ Undo and Redo (step 2 of the window's rebuild, piece 5; his "go",
Dec 2, "let's keep moving"; `docs/Shell and saving.md`, "Decided").

**One history a tab** (`core.history.History`): every change made in the tab is a step -
a property cell, Add property, Remove selected, the header's WCID, Name, Type and Class
name, the Generator, the row tabs (Creates, Body parts and the rest), the SQL tab, Script
and Outline. They all reach the weenie through the panel's one door, `_touch`, so a step
is recorded there (`_record`), after the change, as a whole copy of the weenie and the
script's text; a `_touch` that left the weenie as it was (a read-only refusal, a value
typed back as it was) makes none. Outline's own Undo is folded in: on a weenie tab its
edits are steps here like any other, and its right click offers the tab's Undo and Redo
(`EmoteOutline.history_rows`).

**What a step is called** (`step_words`): worked out from the two weenies, so no edit
needs to say what it did - "Value of CreatureType", "Add Burden", "Remove 3 properties",
"WCID", "Name", "Class name", "Type", "Generator", the row tab's name ("Creates",
"Body parts"), "Emotes"; where the edit knows better it says so first (`next_step`):
"Typing in Script", "Paste in Script", "Load .es", "Insert in Script", "SQL tab",
"Outline: <what it did>", "Restored unsaved edits". Edit's tips are "Undo: <words>" and
"Redo: <words>".

**Bursts** (`core.history`): typing in one box - the Script box, an Outline box, the SQL
tab's text - is one step until another box is edited, Undo or Redo is pressed, or the
typing pauses for two seconds (`BURST`, mine). A paste or a loaded `.es` is a step of its
own, never joined to typing.

**Starting again**: a weenie opened, read again (Reload from disk, Discard changes…),
renamed (Rename… reads the new file), written as a new file (Save weenie as…, a new
weenie made), or closed starts the history again on what is shown (`history_start`). A
save does not: it marks the state the file now holds (`mark_saved`), so undoing back to
it clears Modified and redoing past it sets it again.

**Before stepping** (`_settle`): what is typed and not yet applied is applied first, as
the step it is - an open property cell, a header box, an Outline box, the SQL tab's
text - so Ctrl+Z in a box takes back what was typed there. Ctrl+Z and Ctrl+Y anywhere in
the tab are the tab's (`core.history.claim_keys`, his "a", Dec 2), and the boxes' own undo
is off where it would compete (the Script box and the SQL tab's).

**Cost** (`docs/Weenie panel.md`, "Current state", has the figures): every step deep-
copies the weenie and compares it with the last; nothing is written as SQL.
"""
import copy
import os

from PySide6.QtWidgets import QAbstractItemDelegate, QAbstractItemView, QApplication

from core.counting import counted
from core import history
from core.fileact import FileRow
from core.dat import tailor
from core.propmeta import PROPERTY_OWNERS
from core.weenie.csfmt import enum_get_name
from core.weenie.model import TABLE_ORDER

from .common import TABS as PROPERTY_TABS
from .rowtab import TABS as ROW_TABS

UNDO_WORDS, REDO_WORDS = "Undo", "Redo"
UNDO_TIP, REDO_TIP = "Undo: {words}", "Redo: {words}"
NO_UNDO = "Nothing to undo: the weenie is as it was opened or last read from its file"
NO_REDO = "Nothing to redo"
UNDONE, REDONE = "Undone: {words}", "Redone: {words}"
FILE_WROTE = "; its ClothingBase file {cid} put {back} in {where}"      # back: "back" (Undo) or "again" (Redo)
FILE_CHANGED = ("; its ClothingBase file {cid} in {where} was changed since the look was saved there, so it "
                "was left as it is: the weenie and the server may now differ")
FILE_KEPT = ("; the ClothingBase file {cid} the save made is left in {where} (the toolkit deletes nothing "
             "there): no weenie points at it now")
FILE_FAILED = "Not {did}: its ClothingBase file {cid} in {where} cannot be written ({why}). Nothing was changed"
BURST = 2.0                       # seconds of pause that end a burst of typing
EMOTE_WORDS = "Emotes"
GENERATOR = "weenie_properties_generator"
_PROPERTY_TABLES = {table for _t, table in PROPERTY_TABS}
_PLACE = {t: i for i, t in enumerate(TABLE_ORDER)}


def _file_of(state):
    """The file effect a step carries - {"path", "before", "after"} - or None."""
    return state[3] if len(state) > 3 else None


def _ORDER(table):
    """The tables in the file's order, so a step's words never follow a dict's."""
    return _PLACE.get(table, len(_PLACE)), table
_ROW_TITLES = {spec.table: title for title, specs in ROW_TABS for spec in specs}


def _name(table, ty):
    return enum_get_name(PROPERTY_OWNERS[table], ty) or f"property {ty}"


def _property_words(table, before, after):
    """The words for a change in one property table, or None when it holds none."""
    old = {r.get("type"): r.get("value") for r in before}
    new = {r.get("type"): r.get("value") for r in after}
    added = [t for t in new if t not in old]
    gone = [t for t in old if t not in new]
    changed = [t for t in new if t in old and new[t] != old[t]]
    if added and not gone and not changed:
        return f"Add {_name(table, added[0])}" if len(added) == 1 else f"Add {len(added)} properties"
    if gone and not added and not changed:
        return f"Remove {_name(table, gone[0])}" if len(gone) == 1 else f"Remove {len(gone)} properties"
    if changed and not added and not gone:
        return f"Value of {_name(table, changed[0])}" if len(changed) == 1 else f"{len(changed)} values"
    if len(added) == 1 and len(gone) == 1 and not changed:
        return f"{_name(table, gone[0])} made {_name(table, added[0])}"
    if before == after:
        return None
    return next(title for title, t in PROPERTY_TABS if t == table) + " tab"


def step_words(before, after):
    """What changed from weenie `before` to `after`, in a few words."""
    if before is None or after is None:
        return "Edit"
    if before.class_id != after.class_id:
        return "WCID"                    # a renumber re-keys every row: nothing else is named
    said = []
    if (before.name or "") != (after.name or ""):
        said.append("Name")
    elif before.class_name != after.class_name:
        said.append("Class name")
    if before.type != after.type:
        said.append("Type")
    for table in sorted(set(before.tables) | set(after.tables), key=_ORDER):
        b, a = before.rows(table), after.rows(table)
        if b == a or (said and said[0] == "Name"):
            continue                     # a rename changes a row of its own
        if table in _PROPERTY_TABLES:
            words = _property_words(table, b, a)
        elif table == GENERATOR:
            words = "Generator"
        else:
            words = _ROW_TITLES.get(table, table)
        if words and words not in said:
            said.append(words)
    if before.emotes != after.emotes:
        said.append(EMOTE_WORDS)
    if not said:
        return "Edit"
    return said[0] if len(said) == 1 else f"{said[0]} and {len(said) - 1} more"


class Undoing:
    """Mixed into `WeenieTab`, after `WeeniePanel` (whose `__mro__[1]` a suite reads)."""

    def _history_rows(self):
        got = getattr(self, "_undo_rows", None)
        if got is None:
            got = self._undo_rows = (FileRow(UNDO_WORDS, self, lambda: self.undo(), enabled=False, layout=True),
                                     FileRow(REDO_WORDS, self, lambda: self.redo(), enabled=False, layout=True))
        return got

    def _history(self):
        h = getattr(self, "history", None)
        if h is None:
            # a step is the weenie, the script's text, a saved NPC's headings (`npcheads.py`) and, for a look
            # the Appearance editor wrote a file for, that file's effect (a fourth part, set by `_record`): two
            # are the same when the weenie and the headings are
            h = self.history = history.History(copy.deepcopy, lambda a, b: a[0] == b[0] and a[2:3] == b[2:3],
                                               burst=BURST)
            self._step_note = None
            self._stepping = False
        return h

    def _state(self):
        npc = getattr(self, "npc_state", None)
        return (self.weenie, self.scripttab.text() if self.weenie is not None else "", npc() if npc else None)

    def history_start(self):
        """Begin again on what is shown: nothing to undo, nothing to redo."""
        self._history().start(self._state(), saved=not self.dirty)
        self._step_note = None
        self._lights()

    def next_step(self, words, key=None):
        """The edit about to reach `_touch` says what it is (and the burst it belongs to)."""
        self._history()
        self._step_note = (words, key)

    def _record(self):
        h = self._history()
        note, self._step_note = self._step_note, None
        effect, self._file_effect = getattr(self, "_file_effect", None), None     # the file a look wrote, this step's
        if self._stepping or self.weenie is None:
            return False
        if not h.started():
            h.start(self._state(), saved=False)
            return False
        before = h.states[h.at][0][0]
        words, key = note if note is not None else (None, None)
        if words is None:
            words = step_words(before, self.weenie)
            key = None
        made = h.record(self._state(), words, key)
        if made:
            if effect:
                state, said = h.states[h.at]
                h.states[h.at] = (state[:3] + (dict(effect),), said)      # the file this step wrote
            self._lights()
        return made

    def mark_saved(self):
        h = self._history()
        if h.started():
            h.mark_saved()
        self._lights()

    def _lights(self):
        """Undo and Redo lit while there is a step, each tip naming it. The window reads them
        each time Edit opens and each time a key is pressed (`shell/window.py`), so it is not
        told: telling it at every step made a step of the largest fixture weenie 25ms, not 7."""
        undo, redo = self._history_rows()
        h = self._history()
        u, r = h.undo_words(), h.redo_words()
        undo.setEnabled(u is not None)
        undo.setToolTip(UNDO_TIP.format(words=u) if u is not None else NO_UNDO)
        redo.setEnabled(r is not None)
        redo.setToolTip(REDO_TIP.format(words=r) if r is not None else NO_REDO)

    # ---- stepping ---------------------------------------------------------------
    def _settle(self):
        """What is typed and not yet applied is applied, as the step it is."""
        focus = QApplication.focusWidget()
        for view in self.findChildren(QAbstractItemView):
            if view.state() == QAbstractItemView.EditingState and focus is not None and view.isAncestorOf(focus):
                editor = focus
                while editor is not None and editor.parentWidget() is not view.viewport():
                    editor = editor.parentWidget()
                if editor is not None:
                    view.commitData(editor)
                    view.closeEditor(editor, QAbstractItemDelegate.NoHint)
        self.commit_header()
        if getattr(self, "outline", None) is not None:
            self.outline._adv_flush()
        if self.weenie is not None:
            self.sqltab.flush()

    def undo(self):
        """Edit ▸ Undo: the tab as it was before the last step. Says what it did."""
        if self._held is not None or self.weenie is None:
            return self._step_said(NO_UNDO)
        self._settle()
        h = self._history()
        effect = _file_of(h.states[h.at][0]) if h.at > 0 else None
        words, refused = self._file_back(effect, True)
        if refused:
            return self._step_said(refused)
        got = h.undo()
        if got is None:
            return self._step_said(NO_UNDO)
        return self._step_to(got[0], UNDONE.format(words=got[1]) + words)

    def redo(self):
        """Edit ▸ Redo: the step Undo last took back, made again. Says what it did."""
        if self._held is not None or self.weenie is None:
            return self._step_said(NO_REDO)
        self._settle()
        h = self._history()
        effect = _file_of(h.states[h.at + 1][0]) if h.at < len(h.states) - 1 else None
        words, refused = self._file_back(effect, False)
        if refused:
            return self._step_said(refused)
        got = h.redo()
        if got is None:
            return self._step_said(NO_REDO)
        return self._step_to(got[0], REDONE.format(words=got[1]) + words)

    def _file_back(self, effect, undoing):
        """(words to add to the line, "") after the ClothingBase file a step wrote is put back (Undo) or
        written again (Redo) - `tailor.put_back` - or ("", the line) when the write failed: nothing is
        stepped then, the step stays, and the weenie and the file are as they were. A file changed since
        the save is left, said in the words, and the step goes on."""
        if not effect:
            return "", ""
        what, why = tailor.put_back(effect, undoing)
        cid, where = os.path.basename(effect["path"]), os.path.basename(os.path.dirname(effect["path"]))
        if what == tailor.FAILED:
            return "", FILE_FAILED.format(did="undone" if undoing else "redone", cid=cid, where=where, why=why)
        if what == tailor.WROTE:
            self._looks_read_again()
            return FILE_WROTE.format(cid=cid, where=where, back="back" if undoing else "again"), ""
        if what == tailor.CHANGED:
            return FILE_CHANGED.format(cid=cid, where=where), ""
        if what == tailor.KEPT:
            return FILE_KEPT.format(cid=cid, where=where), ""
        return "", ""

    def _step_said(self, said):
        self.status.setText(said)
        self._lights()
        return said

    def _step_to(self, state, said):
        """Show `state` (a copy of the history's): the weenie and the script's text, every
        tab filled from it; Modified as the file says (`History.modified`)."""
        weenie, script = state[0], state[1]
        weenie.newline = self.weenie.newline
        self._stepping = True
        try:
            self._npc_restore = state[2] if len(state) > 2 else None      # a saved NPC's headings as they were
            self.weenie = weenie
            self._typed = False
            self._sync_header()
            self._fill_identity()
            self._fill_tabs()
            st = self.scripttab                            # the text as it was, typed or written: not written again
            st.path, st.applied, st._dirty = None, None, False
            st.edit.show_text(script)
            st.status.setText(f"{counted(len(weenie.emotes), 'set')} from the weenie")
            st.recheck()
            self.sqltab.reset()
            modified = self._history().modified()
            self.dirty = modified
            self.save.setEnabled(modified or (self.base_wcid is not None and not self.path))
            self._reload_said()
            if modified:
                if self.drafts is not None:
                    self._draft_timer.start()
            elif self.path:
                self._drop_draft(self.path)                    # back to the file: no draft to keep
            self._follow_look()
            self.dock_changed.emit()
        finally:
            self._stepping = False
        self.status.setText(said)
        self._lights()
        return said

    def history_end(self):
        h = getattr(self, "history", None)
        if h is not None:
            h.end()
        history.let_go(self)
