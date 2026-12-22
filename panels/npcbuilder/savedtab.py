"""A saved NPC's headings on its weenie tab (step 4 of the window's rebuild, piece 2
and Dec 2; `core/npcsaved.py` says what passes, `panels/weenie/npcheads.py` how the weenie tab
takes them).

The shell lends a weenie tab the NPC Builder's `build` here (`Frame._npc_headings`, the part
`core.panes.HEADINGS` of `meta.py`), and the tab calls it once it shows a weenie that is an NPC.
What it gets is a `SavedNpc`: today's `NpcBuilder`, made with no File rows and no unsaved work of
its own (the weenie tab holds those), whose pages are handed to the tab as headings - Actions
always, and Look (the race buttons over today's Look steps), Clothes and Many where the NPC's
look reads back - and whose Preview (the NPC Inspector of `inspector.py`: the 3D view, its link
"About this look", the folded Roll and Saved looks rows) takes the weenie's in the right pane while
Look is offered. "Edit in NPC Builder" is a part of its own (`edit_part`) under whichever Inspector
shows, on every NPC's tab, greyed with the reason while Look is not offered;
it and Edit ▸ Edit NPC show the Look heading. Its SQL page is made and never shown: the weenie
tab has its own SQL, and its Emotes is the advanced editor.

**Read** (`follow`): the weenie is read into the picks as SQL typed into the SQL heading is
(`sql_typed`, `core/npcsql.py`) - the race and sex, the face, the name, the clothes, the look file
it points at (K25, `core.npcsaved.read_look`) - with the tab's WCID, and what it does as "Open an
NPC…" read it (`core.npcopen.Opened`, through the Quest builder's `described`), so an NPC with
other emotes kept beside its quest is edited as before. The look reads back when no look row is
kept as typed and its look file, if any, was read; otherwise Look, Clothes and Many are not
offered and the tab says why. Actions is greyed, with the reason, for an NPC whose emotes are
not in the builder's format.

**Put** (`_push`, at the end of every change, `_refresh_save`): what the picks make now against
what they made at the last read or put - only the rows that differ (`core.npcsaved.delta`), put
on the tab's weenie (`npcsaved.put`); what it does through `core.npcopen.plan` on the tab's
weenie; one step of the tab's Undo, worded by what changed ("Look", "Clothes", "Actions",
"Race and sex", "Roll", "Saved look"). A change to the look file's colours alone (a split piece,
the plating) is a step too, the weenie unchanged. What comes by no edit of his - the dat read,
the stock NPCs, a palette set's members, a folder or the mod's place changed - is never put:
what the picks make is taken as it stands (`_quietly`).

**Save** is the weenie tab's. Once its file is written, `after_save` writes the look file into
the clothing mod's folder when what it holds differs from what is there (live on the server, as
every NPC save has since Dec 1) and a new quest's file, and the save line names each; an NPC
pointing at a look file that could not be read back says so on the save line, its colours left
as they were (K25).
"""
import copy
import os

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from core import npc, npcsaved, npcsql, saveasks
from core import npcaction as D
from core.dat import modjson, tailor
from core.pathsay import said as native
from core.roomy import loose, scrolling

from .npcaction import ONE_ONLY_SAVED
from .inspector import SideBlock, EDIT_NO_LOOK
from .view import NpcBuilder

LOOK, CLOTHES, ACTIONS, MANY = "Look", "Clothes", "Actions", "Many"
HEADINGS = (LOOK, CLOTHES, ACTIONS, MANY)
LOOK_HEADS = (LOOK, CLOTHES, MANY)
ROLL_STEP, LOOK_STEP = "Roll", "Saved look"
# the Look heading not offered, said on the Actions heading
NO_LOOK = ("Look, Clothes and Many are not shown: this NPC's look does not read back into the NPC tab's picks "
           "({why}). Its look is edited on the property tabs, as any weenie's.")
NO_ACTIONS = "{why} Its emotes are on the Emotes heading, Script or Outline."
# a stock NPC's look read back (open item 18, his N1-N4 of Dec 8)
KEPT_TABLES = "Kept as it has them, not character creation's for the race: {what}."
KEPT_WORDS = "Kept as typed: {what} (ACE reads the race and sex from ints 188 and 113)."
OWN_OUTFIT = ("Its own outfit, ClothingBase 0x{cid:08X} (PaletteTemplate {template}, Shade {shade}), is kept as it is "
              "and drawn while it wears nothing: a colour split is refused, as its look file would take the outfit's place.")
KEPT_ALONE = "Kept as typed: {what} (with no ClothingBase, ACE reads neither)."
RACE_DUE = ("Its race and sex are in words only: the next change here also writes HeritageGroup (int 188) and "
            "Gender (int 113), as ACE reads them at spawn - nothing a player sees changes.")
WHY_NO_RACE = ("ACE reads no race and sex from it (no HeritageGroup and Gender, as ints 188 and 113 or as words it can "
               "parse), so it has no face to pick")
WHY_BODY = "its body, Setup {setup}, is none the NPC tab offers a {who}: a statue's or a creature's"
WHY_FACE = ("part of its face is pinned in a way the Look tab cannot hold ({what}): ACE draws what is pinned and "
            "rolls the rest at each spawn")
LOOK_FILE_SAID = "its look file, on the server: {path}"
LOOK_FILE_FAILED = "its look file NOT saved to the server: {why}; Save again tries again"


def build(services, host):
    return SavedNpc(services, host)


class _HostPages(QObject):
    """What the NPC Builder's code asks of `self.tabs`, answered from the weenie tab's own bar:
    the pages it adds are kept here (`pages`), and the one shown is the weenie tab's."""
    currentChanged = Signal(int)

    def __init__(self, host, parent):
        super().__init__(parent)
        self.host = host
        self.pages = {}                   # title -> page
        self.areas = {}                   # the area given to the bar -> page
        self.hold = QWidget()             # the page not offered (SQL): made, never shown
        self.hold.setLayout(QVBoxLayout())
        self._least = 0
        host.tabs.currentChanged.connect(self.currentChanged.emit)

    def addTab(self, page, label):
        self.pages[label] = page
        if label not in HEADINGS:
            self.hold.layout().addWidget(page)
        return len(self.pages) - 1

    def area(self, label, widget):
        a = scrolling(widget)
        self.areas[a] = self.pages[label]
        return a

    def currentWidget(self):
        w = self.host.tabs.currentWidget()
        return self.areas.get(w, w)

    def setCurrentWidget(self, page):
        for a, p in self.areas.items():
            if p is page:
                self.host.tabs.setCurrentWidget(a)
                return

    def count(self):
        return self.host.tabs.count()

    def widget(self, i):
        w = self.host.tabs.widget(i)
        return self.areas.get(w, w)

    def tabText(self, i):
        return self.host.tabs.tabText(i)

    def currentIndex(self):
        return self.host.tabs.currentIndex()

    def removeTab(self, _i):
        return None

    def tabBar(self):
        return self.host.tabs.tabBar()

    def style(self):
        return self.host.tabs.style()

    def minimumWidth(self):
        return self._least

    def setMinimumWidth(self, w):
        self._least = w                   # the weenie tab's width is its own: not set from here


class SavedNpc(SideBlock, NpcBuilder):
    """The NPC Builder's headings over a weenie tab's NPC (module docstring)."""
    one_only = ONE_ONLY_SAVED       # the Actions heading names the weenie tab's rows

    def __init__(self, services, host):
        self.host = host
        self._host_w = None               # the weenie as last read or put
        self._mine = None                 # what the picks made then
        self._mine_does = None
        self._mine_look = None
        self._busy = 0                    # reading or putting: no change is put
        self._said_as = None              # (words, key) an edit says of itself (Roll, Saved look)
        self._wanted = False              # a weenie to read once the dat is
        self.opened = None                # core.npcopen.Opened of the weenie, for Actions
        self.look_ok = False
        self.look_why = "the dat is not read yet"
        self.look_kept = ""               # what of a stock NPC's look is kept as it is, in words (open item 18)
        self._race_due = {}               # ints 188 and 113 the next put writes (core.npcsql.race_ints)
        self.actions_why = ""
        quiet = {k: services.get(k) for k in ("places", "projects", "handoff", "lookups")}
        super().__init__(quiet, tab_id=f"{host.tab_id}:npc")

    # ---- the layout -------------------------------------------------------------------
    def _build_tab(self):
        lay = QVBoxLayout(self)
        self._status_line(lay)
        self._quest_row(lay)
        self._who_box(self, lay)          # the name and the rest are the weenie tab's: never shown
        self.tabs = _HostPages(self.host, self)
        self.look_head = QWidget()
        lh = QVBoxLayout(self.look_head)
        lh.setContentsMargins(0, 0, 0, 0)
        self.look_said = loose(QLabel(""))
        self.look_said.setWordWrap(True)
        self.look_said.hide()
        lh.addWidget(self.look_said)
        self._body_strip(self.look_head, lh)
        self._side = QWidget()
        sl = QVBoxLayout(self._side)
        sl.setContentsMargins(0, 2, 0, 0)
        self._side_block(self._side, sl)      # the NPC Inspector (inspector.py)
        # "Edit in NPC Builder" in a part of its own (item 21, Dec 8): under whichever Inspector shows,
        # greyed with the reason when the look does not read back (`edit_part`)
        self._edit_part = QWidget()
        el = QVBoxLayout(self._edit_part)
        el.setContentsMargins(0, 2, 0, 0)
        sl.removeWidget(self.edit_btn)
        el.addWidget(self.edit_btn)
        self._all_tabs()
        lh.addWidget(self.tabs.pages[LOOK], 1)
        # at the head of Actions: why Look is not offered, or Actions greyed
        self.heads_line = loose(QLabel(""))
        self.heads_line.setWordWrap(True)
        self.heads_line.setStyleSheet("color: #b05000;")
        self.heads_line.hide()
        self.tabs.pages[ACTIONS].layout().insertWidget(0, self.heads_line)
        self.hide()

    def pages(self):
        """[(heading, page)] for the weenie tab: each in its own scroll area."""
        got = getattr(self, "_given", None)
        if got is None:
            p = self.tabs.pages
            got = self._given = [(LOOK, self.tabs.area(LOOK, self.look_head))] + [
                (t, self.tabs.area(t, p[t])) for t in (CLOTHES, ACTIONS, MANY)]
        return got

    def side_part(self):
        """The Preview's part for the right pane (the 3D view, its lines and Roll): shown in place of
        the weenie's own while Look is offered."""
        return self._side

    def edit_part(self):
        """The part holding "Edit in NPC Builder" for the right pane, shown on every NPC's tab under the
        Inspector shown: the Preview's when Look is offered, else the weenie's own (item 21, Dec 8)."""
        return self._edit_part

    def edit_rows(self):
        """Edit's row under "NPC" on a saved NPC's tab: Edit NPC (the weenie tab's own rows are
        its Undo and the rest)."""
        return self.edit_npc_rows()

    def edit_npc_why(self):
        return "" if self.look_ok else EDIT_NO_LOOK.format(why=self.look_why)

    def _show_look(self):
        return bool(self.host.npc_heading(LOOK))

    def file_rows(self):
        """File's rows under "NPC" on a saved NPC's tab: Copy what an NPC does…, Quest from
        a template…, Save as template… and Save all N NPCs, each greyed with its reason."""
        for a in (self.copy_npc_btn, self.template_use_btn, self.template_save_btn, self.many_save_btn):
            a.layout = True
        if self.many_last is None:
            self.many_save_btn.setEnabled(False)
            self.many_save_btn.setToolTip("Open the Many heading and type the names first: Save all N NPCs saves "
                                          "the NPCs listed there")
        return [self.copy_npc_btn, self.template_use_btn, self.template_save_btn, self.many_save_btn]

    def export_rows(self):
        """File ▸ Export ▸ on a saved NPC's tab: "Save picture as PNG…", the new NPC tab's row (the same
        button, words, file name and dialog), greyed with its reason while there is no picture."""
        self.png_btn.layout = True
        return (self.png_row(),)

    def let_go(self):
        self.closed = True
        if getattr(self.projects, "release", None) is not None:
            self.projects.release(self.hold_key)
        self.stop()

    closed = False

    # ---- what comes by no edit of his: taken as it stands, never put ---------------------
    def _quietly(self, fn, *a):
        if self.closed:
            return None
        self._busy += 1
        try:
            return fn(*a)
        finally:
            self._busy -= 1
            if self._wanted and self.cat is not None and self.face is not None:
                self._read_host()
            elif self._mine is not None:
                self._take_as_is()

    def _read(self, got):
        self._quietly(super()._read, got)

    def _stocked(self, got):
        self._quietly(super()._stocked, got)

    def _setted(self, *a):
        self._quietly(super()._setted, *a)

    def _paletted(self, *a):
        self._quietly(super()._paletted, *a)

    def _counted(self, *a):
        self._quietly(super()._counted, *a)

    def _textured(self, *a):
        self._quietly(super()._textured, *a)

    def _pictured(self, *a):
        self._quietly(super()._pictured, *a)

    def _place_changed(self, key):
        self._quietly(super()._place_changed, key)

    def _project_changed(self, what):
        self._quietly(super()._project_changed, what)

    def _folder_told(self, scan):
        self._quietly(super()._folder_told, scan)

    def _start_race(self):
        w = self._host_w
        if w is not None:
            ints = w.props(npc.T_INT)
            return int(ints.get(npc.I_HERITAGE) or 0), ints.get(npc.I_GENDER)
        return super()._start_race()

    def _start_reading(self):
        dat = self._dat()
        if dat and dat != self.dat_read and not self.asked["open"]:
            self._ask("open", {"dat": dat})
            self._stock_later = True

    # ---- the weenie read ---------------------------------------------------------------------
    def _sql_ids(self):
        wcid = int(self.host.weenie.class_id) if self.host.weenie is not None else 0
        return wcid, (self.look_file_id() if self.has_look_file() else 0)

    def _read_back(self, got, w):
        got = dict(got)
        got.pop("does", None)             # what it does is read as "Open an NPC…" read it (`_read_actions`)
        super()._read_back(got, w)

    def follow(self, w):
        """The tab's weenie, read into the headings (an edit elsewhere, opened, read again)."""
        if self._busy or self.closed or w is None:
            return False
        if self._host_w is not None and npcsaved.same_dress(w, self._host_w):
            return False
        self._host_w = copy.deepcopy(w)
        if self.cat is None or self.face is None:
            self._wanted = True
            self._start_reading()
            return False
        self._read_host()
        return True

    def _read_host(self):
        self._wanted = False
        first = self._mine is None
        self._race_due = npcsql.race_ints(self._host_w)
        w = npcsql.with_race_ints(self._host_w)        # read as the builder's own, the two ints written (N1)
        self._busy += 1
        try:
            NpcBuilder.sql_typed(self, w)
            self._read_actions(w)
            self.look_ok, self.look_why = self._look_reads()
            if self.own_outfit:
                self._refresh_all()       # drawn in its own outfit (showing.py), read only now
            self._take_as_is()
        finally:
            self._busy -= 1
        self._show_heads()
        if first:
            self.host.npc_rebase()        # the dat read and the weenie read back: where the tab stands

    def _look_reads(self):
        """(whether the look reads back into the picks, why not in words). A stock NPC's own (open item 18,
        his N1-N4 of Dec 8) does not block it: the tables character creation sets, its own or none (N2);
        its race and sex in words while ACE reads them from ints 188 and 113; its own outfit, a dat
        ClothingBase with its PaletteTemplate and Shade (N3), which is drawn and refuses a split (N4).
        Each is kept as it is and said (`look_kept`)."""
        lb = self.read_look
        self.own_outfit, self.look_kept = None, ""
        if lb is not None and not lb.ok:
            return False, npcsaved.NOT_READ.format(file=lb.file, why=lb.why)
        kept = {k for k in self.typed.props if k in npcsql.LOOK_KEYS}
        tables = kept & npcsql.CHARGEN_TABLES
        words = kept & npcsql.RACE_WORDS if not kept & {npcsql.HERITAGE, npcsql.GENDER} else set()
        outfit = self._own_outfit(kept, lb)
        alone = set()                     # a PaletteTemplate or Shade with no ClothingBase: ACE reads neither
        if npcsql.CLOTH not in kept and not self.has_look_file():
            alone = {k for k in kept & {npcsql.TEMPLATE, npcsql.CSHADE} if self.typed.props[k] is not npcsql.GONE}
        block = kept - tables - words - alone - (npcsql.OUTFIT_KEYS if outfit else set())
        if block:
            return False, self._why_not(block)
        self.own_outfit = outfit
        self.look_kept = " ".join(filter(None, (
            self._kept_line(tables, KEPT_TABLES), self._kept_line(words, KEPT_WORDS),
            self._kept_line(alone, KEPT_ALONE), OWN_OUTFIT.format(**outfit) if outfit else "")))
        return True, ""

    def _own_outfit(self, kept, lb):
        """{cid, template, shade} of the NPC's own outfit - a ClothingBase of the dat's, no look file -
        when its ClothingBase is kept as typed, else None."""
        if npcsql.CLOTH not in kept or lb is not None:
            return None
        cid = self.typed.props.get(npcsql.CLOTH)
        if cid is npcsql.GONE or cid not in self.clothes.cloths:
            return None
        t, sh = self.typed.props.get(npcsql.TEMPLATE), self.typed.props.get(npcsql.CSHADE)
        return {"cid": int(cid), "template": None if t is npcsql.GONE else t,
                "shade": None if sh is npcsql.GONE else sh}

    def _kept_line(self, keys, words):
        if not keys:
            return ""
        what = [npcsql.prop_words(k) + (" none" if self.typed.props[k] is npcsql.GONE else "") for k in keys]
        return words.format(what=", ".join(sorted(what)))

    def _why_not(self, block):
        """Why the look does not read back, in words: no race ACE can read, a body no race offers, part
        of the face pinned, else the rows kept (open item 18's stage 4:)."""
        out = []
        race, sex = npcsql.ace_race(self._host_w) if self._host_w is not None else (None, None)
        if block & {npcsql.HERITAGE, npcsql.GENDER} and (race is None or sex is None):
            out.append(WHY_NO_RACE)
            block = block - {npcsql.HERITAGE, npcsql.GENDER} - npcsql.RACE_WORDS
        if npcsql.SETUP in block:
            v = self.typed.props[npcsql.SETUP]
            out.append(WHY_BODY.format(setup="none" if v is npcsql.GONE else f"0x{int(v):08X}",
                                       who=f"{self.race['name']} {self.sex['name'].lower()}"))
            block = block - {npcsql.SETUP}
        face = sorted(npcsql.prop_words(k) + (" none" if self.typed.props[k] is npcsql.GONE else "")
                      for k in block & npcsql.FACE_KEYS)
        if face:
            out.append(WHY_FACE.format(what=", ".join(face)))
            block = block - npcsql.FACE_KEYS
        if block:
            out.append("kept as they are, no pick showing them: "
                       + ", ".join(sorted(npcsql.prop_words(k) for k in block)))
        return "; ".join(out)

    def _read_actions(self, w):
        from core import npcopen as O
        from core.encounter.quests import described
        rows, _folder = self._quest_rows()
        self.opened = O.Opened(wcid=w.class_id, name=w.name or "", path=self.host.path or "",
                               weenie=copy.deepcopy(w), read=O.for_actions(described(w, rows, self.action_names)),
                               rows=rows)
        self.actions_why = ""
        if not self.opened.ok:
            self.actions_why = self.opened.why_not()
            self.set_action(D.blank())
            return
        lost = self.set_action(self.opened.does())
        if lost:
            self.actions_why = (f"{self.opened.label} cannot be edited here: the heading cannot show all of what it "
                                "does (" + "; ".join(lost) + "), so a change would lose the rest.")
            self.set_action(D.blank())

    def _show_heads(self):
        for t in LOOK_HEADS:
            self.host.npc_shown(t, self.look_ok)
        page = self.tabs.pages[ACTIONS]
        for w in self._action_parts():
            w.setEnabled(not self.actions_why)
        said = self._heads_said()
        self.heads_line.setText(said)
        self.heads_line.setToolTip(said)
        self.heads_line.setVisible(bool(said))
        page.updateGeometry()
        self.edit_npc_rows()              # "Edit in NPC Builder" greyed, or not, with its reason
        self.host._npc_side()

    def _heads_said(self):
        """The line at the head of the Actions heading: why Actions or Look is greyed, what is kept."""
        said = NO_ACTIONS.format(why=self.actions_why) if self.actions_why else ""
        if not self.look_ok and self.cat is not None:
            said = (said + " " if said else "") + NO_LOOK.format(why=self.look_why)
        lb = self.read_look
        if self.look_ok and lb is not None and lb.line():
            said = (said + " " if said else "") + lb.line()
        if self.look_ok and self.look_kept:
            said = (said + " " if said else "") + self.look_kept
        if self.look_ok and self._race_due and not self._race_put():
            said = (said + " " if said else "") + RACE_DUE
        return said

    def _action_parts(self):
        """The Actions page's own boxes: all but the line at its head (greyed with the reason)."""
        lay = self.tabs.pages[ACTIONS].layout()
        out = []
        for i in range(lay.count()):
            w = lay.itemAt(i).widget()
            if w is not None and w is not self.heads_line:
                out.append(w)
        return out

    def _made(self):
        wcid, cid = self._sql_ids()
        return self.make(wcid, cid or None)

    def _look_key(self):
        if not self.has_look_file():
            return None
        return copy.deepcopy((self.split, self.split_shade, self.plating_swaps()))

    def _take_as_is(self):
        """What the picks make now is where they stand: nothing is put."""
        if self.face is None or self.cat is None or self.host.weenie is None:
            return
        self._mine = self._made()
        self._mine_does = copy.deepcopy(self.does)
        self._mine_look = self._look_key()

    # ---- an edit put on the weenie -------------------------------------------------------
    def _refresh_save(self):
        super()._refresh_save()
        self._push()

    def _push(self):
        if self._busy or self.closed or self._mine is None or self.face is None or self.cat is None:
            return False
        w = self.host.weenie
        if w is None:
            return False
        now = self._made()
        d = npcsaved.delta(self._mine, now)
        acts = not self.actions_why and not D.same(self.does, self._mine_does, self.action_names)
        look = self._look_key() != self._mine_look
        if not d and not acts and not look:
            return False
        put = w
        if acts:
            from core import npcopen as O
            rows, folder = self._quest_rows()
            self.opened.weenie, self.opened.read = copy.deepcopy(w), self.opened.read
            from core.encounter.quests import described
            self.opened.read = O.for_actions(described(w, rows, self.action_names))
            p = O.plan(self.opened, self.does, folder, self.lookups, self.action_names)
            if p.refused:
                self._say_open("Not put on the NPC yet: " + " ".join(p.refused))     # under the buttons, as Open said it
                acts = False
                if not d and not look:
                    return False
            else:
                self._say_open("")
                put = p.weenie
        if d:
            put = npcsaved.put(put, d)
        if self._race_due and self.look_ok and not self._race_put():
            put = npcsql.with_race_ints(put)             # Save writes them, as on the builder's own (N1)
        words, key = self._words(d, acts, look)
        self._mine, self._mine_look = now, self._look_key()
        if acts:
            self._mine_does = copy.deepcopy(self.does)
        self._busy += 1
        try:
            self.host.npc_put(put, words, key)
            self._host_w = copy.deepcopy(self.host.weenie)
            if self._race_due:
                self.heads_line.setText(self._heads_said())    # the ints written: its line no longer says so
                self.heads_line.setToolTip(self.heads_line.text())
        finally:
            self._busy -= 1
        return True

    def _race_put(self):
        """Whether the tab's weenie has ints 188 and 113 a stock NPC's strings gave (`_race_due`)."""
        w = self.host.weenie
        return w is not None and not npcsql.race_ints(w)

    def _words(self, d, acts, look):
        if self._said_as is not None:
            return self._said_as
        race = {(npc.T_INT, npc.I_HERITAGE), (npc.T_INT, npc.I_GENDER)}
        if race & set(d.props):
            return "Race and sex", None
        said = []
        if look or d.whole or any(k in npcsql.LOOK_KEYS for k in d.props):
            said.append(LOOK)
        if npcsaved.CREATE_LIST in d.rows:
            said.append(CLOTHES)
        if acts:
            said.append(ACTIONS)
        if not said:
            said.append(LOOK if d else ACTIONS)
        if len(said) == 1:
            return said[0], ("actions" if said[0] == ACTIONS else None)
        return f"{said[0]} and {len(said) - 1} more", None

    def _said_step(self, words, fn):
        self._said_as = (words, None)
        try:
            return fn()
        finally:
            self._said_as = None

    def randomise(self):
        return self._said_step(ROLL_STEP, lambda: NpcBuilder.randomise(self))

    def put_back_look(self, name):
        return self._said_step(LOOK_STEP, lambda: NpcBuilder.put_back_look(self, name))

    # ---- one history: the weenie tab's ---------------------------------------------------------
    def state(self):
        if self.face is None or self.cat is None or self.race is None or self._mine is None:
            return None
        return {"look": self.look_state(), "does": copy.deepcopy(self.does), "kill": list(self.kill_creatures),
                "typed": copy.deepcopy(self.typed), "read": copy.deepcopy(self.read_look),
                "stats": self.stats.currentData(), "name": self.name.text(), "level": self.level.value(),
                "ticks": [b.isChecked() for b in (self.attackable, self.talk, self.give)]}

    def put_state(self, st, w):
        """Undo or Redo on the tab: the headings as they were at that step, over weenie `w`."""
        if st is None:
            self._host_w = None
            return self.follow(w)
        self._busy += 1
        try:
            self._put_state(st["look"])
            self.typed, self.read_look = copy.deepcopy(st["typed"]), copy.deepcopy(st["read"])
            self.set_action(st["does"])
            self.kill_creatures = list(st["kill"])
            self._fill_kill_list()
            for b, on in zip((self.attackable, self.talk, self.give), st["ticks"]):
                b.setChecked(on)
            self.level.setValue(st["level"])
            self.name.setText(st["name"])
            k = self.stats.findData(st["stats"])
            if k >= 0:
                self.stats.setCurrentIndex(k)
            self._host_w = copy.deepcopy(w)
            self._read_actions_quiet(w)
            self._refresh_all()
            self._take_as_is()
        finally:
            self._busy -= 1
        return True

    def _read_actions_quiet(self, w):
        from core.encounter.quests import described
        if self.opened is not None:
            rows, _f = self._quest_rows()
            self.opened.weenie = copy.deepcopy(w)
            from core import npcopen as O
            self.opened.read = O.for_actions(described(w, rows, self.action_names))

    # ---- the weenie tab's Save ----------------------------------------------------------------
    def _look_to_write(self):
        """(target, the look, its text) the look file Save would write into the mod's folder - what
        `after_save` writes when it differs from what is there - or None."""
        cid = npcsaved.look_id_of(self.host.weenie)
        if not (self.look_ok and self.has_look_file() and cid):
            return None
        mod = self.mod_folder()
        look = self.look_file(cid)
        target = os.path.join(modjson.json_dir(mod), modjson.file_name(cid)) if mod else ""
        return target, look, tailor.dump(*look)

    def before_save(self):
        """Before the weenie's file is written: a look file there that is a different look - not
        this NPC's own as read back or last written - is gone over only once he says so (his
        "good", Dec 2; core/saveasks.py). "" to go on, else the line saying it was left as it was."""
        got = self._look_to_write()
        if got is None or not got[0]:
            return ""
        target, _look, text = got
        if saveasks.other_look(target, text, self.own_looks()) and self.ask_other_look(target) != saveasks.OVER:
            return saveasks.NOT_SAVED_OTHER.format(file=native(target))
        return ""

    def after_save(self, path):
        """Once the NPC's file is written: its look file into the clothing mod's folder where what
        it holds differs, and each new quest's file. (words for the save line, whether the look
        file failed)."""
        said, failed = [], False
        cid = npcsaved.look_id_of(self.host.weenie)
        got = self._look_to_write()
        if got is not None:
            mod = self.mod_folder()
            target, look, text = got
            if saveasks.look_text(target) != text:
                try:
                    if not mod or not os.path.isdir(mod):
                        raise tailor.TailorError("set Folders ▸ Clothing mod folder" if not mod else
                                                 f"the clothing mod's folder is not there: {mod}")
                    done = tailor.save_live(mod, *look)
                    said.append(LOOK_FILE_SAID.format(path=native(done)))
                    self.look_written = (done, text)
                    was = self.read_look
                    self.read_look = npcsaved.LookBack(cid, modjson.file_name(cid), done, kept=(
                        was.kept if was is not None and was.ok and was.cid == cid else None))   # kept at every Save
                    self._show_heads()    # a look file with no note is the toolkit's now: its line says so
                except (tailor.TailorError, OSError) as err:
                    said.append(LOOK_FILE_FAILED.format(why=getattr(err, "strerror", None) or err))
                    failed = True
        elif self.read_look is not None and not self.read_look.ok and cid == self.read_look.cid:
            said.append("it " + self.read_look.said())
        if not self.actions_why:
            said += [s for s in self.action_save_quests(self.action_result()) if "already there" not in s]
        return "; ".join(said), failed
