"""A saved NPC's weenie tab: the NPC Builder's headings beside the weenie's own (step 4 of the
window's rebuild, piece 2 and Dec 2; `core/npcsaved.py`).

A weenie tab whose weenie is an NPC (`core.npcsaved.is_saved_npc`) asks the shell's maker
(`npc_maker`, lent by `Frame.open_item`: this panel imports nothing of the NPC Builder's) for
its headings, once, when the weenie is first shown. What comes back - a "companion" - is the
NPC Builder's `SavedNpc` (`panels/npcbuilder/savedtab.py`), and this module is all the weenie
tab knows of it:

* its pages, by title (`pages`): Look and Clothes go first, before Int; Actions and Many just
  before Emotes. The weenie tab's own Look (the 3D view alone) is hidden while the companion
  offers a Look heading, whose Preview (the NPC Builder's 3D view and Roll) takes the right
  pane's place of the weenie's (`side_part`).
* one weenie: an edit on a heading reaches the weenie through `npc_put` - the weenie it made,
  every tab filled from it, one step of the tab's Undo with the heading's words; an edit
  anywhere else reaches the headings through `follow`, so they show the weenie as it is now.
* one history: a step keeps the companion's state beside the weenie (`npc_state`), so Undo
  puts both back as they were (`_npc_restore`); what the companion reads by no edit of his
  (the dat, then the weenie read back) replaces the state stood on (`npc_rebase`).
* one Save: once the weenie's file is written, the companion writes what is its own - the
  NPC's look file into the clothing mod's folder, a new quest's file - and the save line
  says so (`after_save`). Before anything is written, Save asks first where it would go over
  something not the NPC open: the NPC's file changed on disk since the tab opened, saved or read it
  again (go over it, Reload from disk, or cancel), and a look file there that is a different look.
"""
import os
from PySide6.QtCore import QTimer

from core.fileact import FileRow
from core import npcsaved, saveasks
from core.projects import norm

FIRST = ("Look", "Clothes")             # before the property tabs
BEFORE_EMOTES = ("Actions", "Many")     # beside Emotes
NPC_HEADING = "NPC"             # File's heading over the companion's own rows
# the Quest builder's "Open weenie" on an NPC's box (the hand-off's `send_npc_actions`; mine, the words)
ON_ACTIONS = "{title} is open on its Actions heading"
ACTIONS_SOON = "{title} opens on its Actions heading once it is read"
NOT_NPC = "{title} is not an NPC the NPC tab reads, so it has no Actions heading: its emotes are shown on Outline"
# a saved NPC's WCID box; the words mine
WCID_ON_SAVE = ("WCID left at {wcid}: a saved NPC is renumbered by pressing Enter in the WCID box, which opens "
                "Rename… and lists what changes")
WCID_NO_WINDOW = "WCID left at {wcid}: the Rename… window is not here"


class NpcHeadings:
    """Mixed into `WeenieTab`."""
    npc_maker = None          # (host) -> companion or None: lent by the shell
    npc = None                # the companion, once made
    _want_actions = False     # sent to open on Actions while it is read
    _npc_soon = False         # the headings asked for, to be made once the weenie is on screen
    _npc_putting = False
    _npc_restore = None

    # ---- its WCID box ----------------------------------------------------------------------
    def npc_renumber(self, n, saving=False):
        """A new WCID committed in a saved NPC's WCID box (`header.apply_wcid`): the old number put
        back in the box, then the shell's Rename… window over its file with `n` in it - its file's
        name, its .es copy and every reference move together, and this tab reads the renamed file
        (`moved_to`); refused while the tab has changes not saved, as Rename… is. Typed and then
        saved with Ctrl+S, nothing is renamed: the line says so and the save goes on."""
        old = self.weenie.class_id
        self._loading = True
        try:
            self.e_wcid.setText(str(old))
        finally:
            self._loading = False
        if saving:
            self.status.setText(WCID_ON_SAVE.format(wcid=old))
            return True
        h = self.services.get("handoff")
        said = h.send_rename_weenie(self.path, n) if h is not None else WCID_NO_WINDOW.format(wcid=old)
        if said:
            self.status.setText(said)
        return True

    # ---- made, once the weenie is shown --------------------------------------------------
    def npc_check(self):
        """The weenie shown is an NPC and has no headings yet: ask for them, a moment after it is
        on screen (making the NPC Builder's pages is about a quarter of a second: the weenie is
        shown first). Whether they were asked for."""
        if self.npc is not None or self.npc_maker is None or self.weenie is None or self.closed:
            return False
        if not npcsaved.is_saved_npc(self.weenie):
            self._actions_wanted()
            return False
        if not self._npc_soon:
            self._npc_soon = True
            QTimer.singleShot(0, self._npc_make)
        return True

    def _npc_make(self):
        self._npc_soon = False
        if self.npc is not None or self.npc_maker is None or self.weenie is None or self.closed:
            return False
        if not npcsaved.is_saved_npc(self.weenie):
            self._actions_wanted()
            return False
        try:
            comp = self.npc_maker(self)
        except Exception as exc:              # noqa: BLE001 - a broken heading, not a broken tab
            self.status.setText(f"The NPC tab's headings could not be shown: {type(exc).__name__}: {exc}")
            return False
        if comp is None:
            self._actions_wanted()
            return False
        self.npc = comp
        self._npc_place()
        comp.follow(self.weenie)
        self._actions_wanted()
        return True

    def _actions_wanted(self):
        if self._want_actions:
            self._want_actions = False
            said = self.show_actions()
            fm = self.services.get("filemenu")
            if fm is not None:
                fm.say(self.tab_id, said)

    def show_actions(self):
        """The hand-off's (`core.handoff.send_npc_actions`, the Quest builder's NPC box): the NPC's
        tab shown on its Actions heading, once it is read; one that is not an NPC on Outline.
        What it did, in words."""
        title = self.tab_title()
        if self.npc is not None and self.npc_heading("Actions"):
            return ON_ACTIONS.format(title=title)
        if self.weenie is None:
            self._want_actions = True
            return ACTIONS_SOON.format(title=title)
        self.show_outline()
        return NOT_NPC.format(title=title)

    def _npc_place(self):
        bar = self.tabs
        for title, page in self.npc.pages():
            if title in FIRST:
                at = sum(1 for t in FIRST[:FIRST.index(title)] if self._npc_index(t) >= 0)
            else:
                at = bar.indexOf(self.scripttab)
            bar.insertTab(at, page, title)
        for t in FIRST + BEFORE_EMOTES:
            if self._npc_index(t) >= 0 and t != "Actions":
                self.npc_shown(t, False)          # until the look reads back
        if self._side is not None:
            self._npc_side()

    def _npc_index(self, title, own=False):
        """The tab's index under `title`: the companion's page, or (`own`) the weenie's own."""
        pages = dict(self.npc.pages()) if self.npc is not None else {}
        for i in range(self.tabs.count()):
            if self.tabs.tabText(i) != title:
                continue
            mine = self.tabs.widget(i) is pages.get(title)
            if mine != own:
                return i
        return -1

    def npc_heading(self, title):
        """Show the companion's heading `title` ("Actions"). Whether it is there."""
        i = self._npc_index(title)
        if i < 0:
            return False
        self.tabs.setCurrentIndex(i)
        return True

    def _npc_side(self):
        """The companion's Preview in the right pane in place of the weenie's, while its Look is
        offered; the weenie's own while it is not. Under either, "Edit in NPC Builder" (item 21, Dec 8:
        an NPC's tab has it whether or not its look reads back; greyed with the reason when not)."""
        part = self.npc.side_part() if self.npc is not None else None
        if part is None or self._side is None:
            return
        if not self._side.isAncestorOf(part):
            self.side_add(part)
        on = bool(self.npc.look_ok)
        icon = self.icon_shown()               # the Icon Editor's Layers and Details stand in place (iconheads.py)
        part.setVisible(on and not icon)
        edit = self.npc.edit_part()            # "Edit in NPC Builder": on every NPC's tab, under either Inspector
        if not self._side.isAncestorOf(edit):
            self.side_add(edit, 0)
        edit.setVisible(not icon)
        w = getattr(self, "own_side", None)       # the Inspector with References (references.py)
        if w is not None:                      # the NPC's own Inspector has its heading (npcbuilder/inspector.py)
            w.setVisible(not on and not icon)

    def npc_shown(self, title, on):
        """The companion's heading `title` offered or not (Look, Clothes and Many only where the
        NPC's look reads back)."""
        i = self._npc_index(title)
        if i >= 0:
            self.tabs.setTabVisible(i, on)
        own = self._npc_index(title, own=True)
        if own >= 0:
            self.tabs.setTabVisible(own, not on)

    # ---- one weenie ----------------------------------------------------------------------
    def npc_put(self, weenie, words, key=None):
        """A heading changed the NPC: `weenie` is the tab's weenie now, every tab filled from
        it, one step of Undo called `words` (a burst `key`)."""
        if self.weenie is None or self.closed:
            return False
        weenie.newline = self.weenie.newline
        self._npc_putting = True
        try:
            self.weenie = weenie
            self._sync_header()
            self._fill_identity()
            self._fill_tabs()
            self.scripttab.refresh(force=True)
            self.sqltab.reset()
            self.next_step(words, key)
            self._touch()
        finally:
            self._npc_putting = False
        return True

    def npc_follow(self):
        """The weenie was changed elsewhere in the tab (or read again): the headings read it."""
        st, self._npc_restore = self._npc_restore, None
        if self.npc is None or self._npc_putting or self.weenie is None:
            return
        if st is not None:
            self.npc.put_state(st, self.weenie)
            return
        self.npc.follow(self.weenie)

    def npc_state(self):
        return self.npc.state() if self.npc is not None else None

    def npc_rebase(self):
        """What the companion read by no edit of his is where the tab stands, never a step."""
        h = getattr(self, "history", None)
        if h is not None and h.started() and self.weenie is not None:
            kept = h.states[h.at][0][3:]               # the file a look step wrote stays with it
            h.rebase(self._state())
            if kept:
                state, said = h.states[h.at]
                h.states[h.at] = (state[:3] + kept, said)
            self._lights()

    # ---- one Save ------------------------------------------------------------------------
    def ask_disk_changed(self, path):
        """The question before Save goes over the weenie's file changed on disk: OVER, RELOAD or
        CANCEL (core/saveasks.py; a test answers in its place)."""
        return saveasks.ask_changed(self, path, "this weenie" if self.npc is None else "this NPC", reload=True)

    def npc_before_save(self):
        """Save's questions on an NPC, before its file is written: "" to go on, else the line
        saying what was left as it was. A file another tab saved since is asked about by that
        question alone (`holding.py`), not twice."""
        if self.npc is None or not self.path:
            return ""
        over = getattr(self, "_overtaken", None)
        if not (over and over[0] == norm(self.path)) and saveasks.changed(self.path, self._source):
            got = self.ask_disk_changed(self.path)
            if got == saveasks.RELOAD:
                self._read_again()                # his answer: the changes here go, the file is read again
                return saveasks.NOT_SAVED_RELOAD.format(file=os.path.basename(self.path))
            if got != saveasks.OVER:
                return saveasks.NOT_SAVED_CHANGED.format(file=os.path.basename(self.path))
        return self.npc.before_save()

    def npc_after_save(self):
        """The companion's own files written after the weenie's: its words for the save line."""
        if self.npc is None:
            return ""
        said, failed = self.npc.after_save(self.path)
        if failed:                            # the NPC is not settled until its look file is on the server
            self.dirty = True
            self.save.setEnabled(True)
        return said

    def npc_file_rows(self):
        if self.npc is None:
            return []
        head = getattr(self, "_npc_head_row", None)
        if head is None:
            head = self._npc_head_row = FileRow(NPC_HEADING, self, tip="", enabled=False, layout=True, heading=True)
        return [None, head] + list(self.npc.file_rows())

    def npc_export_rows(self):
        """Rows for File ▸ Export ▸ on a saved NPC's tab: "Save picture as PNG…" (the NPC Builder's own)."""
        if self.npc is None:
            return ()
        return tuple(self.npc.export_rows())

    def npc_edit_rows(self):
        """Edit's "Edit NPC" under "NPC": only while this is an NPC's tab (hidden on any other)."""
        if self.npc is None:
            return []
        return list(self.npc.edit_rows())

    def npc_let_go(self):
        if self.npc is not None:
            self.npc.let_go()
