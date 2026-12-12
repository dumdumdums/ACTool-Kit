"""The Treasure table tab's Inspector page "Roll preview": "A tab
that previews what a creature would look like from a random roll of the wielded table. It shows the
creature the table is being used on, or a Town Crier if no weenie is assigned. It shows a 3D image
of that creature wearing the roll and a list of what was rolled. Each press of a roll button draws a
fresh result. No odds are shown."

**The creature**: when the tab was opened from a
weenie tab's References, the preview shows and dresses that weenie (`TableTab.set_creature`, given by
`core.handoff.send_open_treasure(path, by=...)`; the newest opener wins). Opened any other way, or when
that weenie is not a Creature (WeenieType 10) with a Setup, it is the Town Crier, Base ACE's 5772
(Setup 0x0200004E), read from the Base ACE library, and the line says why when it fell back. Nothing
else records which weenie uses a table (no project scan keeps a weenie's WieldedTreasureType, and the
Data ID row of a weenie tab opens nothing). Without the library, or without 5772 in it, the 3D view
says so in words and the list still works.

**Where the work happens.** A press rolls (`core.treasureroll.roll`, microseconds) and reads each
rolled item's weenie - the current project's file, else Base ACE's entry - on the window thread: a
few small files, each read once a press. The 3D view is a `core.look3d.LookView`: the dat is read
and the creature dressed on its shared worker thread, never here. Which worn things show is the
worker's answer (the Scene's request "unshown"); the list is written again when it comes.

the page's name; the creature being a WeenieType Creature only (10: a Vendor is not
taken), read from the file the weenie's tab was opened from as saved, else the project's or Base ACE's
weenie by WCID; a new opener clearing the result; nothing is rolled until Roll is pressed; a result stays until the
next press, edits to the table meanwhile changing nothing shown; the list's words; the small print.
"""
import os
import random

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QListWidget, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from core import baselib
from core import look3d
from core import treasureroll as TR
from core.weenie import appearance

TITLE = "Roll preview"
ROLL = "Roll"
ROLL_TIP = "Roll this table once, as ACE's server rolls it, and show what the creature would wear and hold"
NOT_ROLLED = "Press Roll: each press draws a fresh result."
ROLLED_NOTHING = "This roll gave nothing."
ON_CRIER = ("On a Town Crier (Base ACE {wcid}): the toolkit does not know which creature this table is used "
            "on.")
ON_WEENIE = "On {name} ({wcid}), the weenie this table was opened from."
FELL_BACK = "On a Town Crier (Base ACE {wcid}), not {name} ({who}): {why}."
WHY_UNREAD = "its file could not be read"
WHY_TYPE = "it is not a Creature (WeenieType {n})"
WHY_SETUP = "it has no Setup to draw"
NO_LIBRARY = "No 3D view: Base ACE's library cannot be read ({why}). The list still shows what was rolled."
NO_CRIER = "No 3D view: Base ACE's library has no Town Crier ({wcid}). The list still shows what was rolled."
NOT_SEEN = "; its ClothingBase has no look for the creature's Setup 0x{setup:08X}, so it is not seen"
SMALL_PRINT = ("Rolled as ACE's server rolls a wielded table (WorldObject_Equipment.cs), a fresh roll each press. "
               "The rows roll in this file's order: ACE reads them with no ORDER BY, so the order they roll in on "
               "your server is not settled. Worn and held as ACE equips a creature (Monster_Inventory.cs). Not "
               "drawn: held weapons and shields, the creature's own create-list clothes, and anything whose "
               "ClothingBase has no look for its Setup.")
CREATURE = 10                         # WeenieType Creature (the generated enum)
LIMIT = 1_000_000                     # a weenie file larger than this is not read


def _read(path):
    try:
        if os.path.getsize(path) > LIMIT:
            return None
        with open(path, "rb") as fh:
            return fh.read()
    except OSError:
        return None


class RollPage(QWidget):
    """The page. `tab` is the Treasure table tab: its table, names and services."""

    def __init__(self, tab, parent=None):
        super().__init__(parent)
        self.tab = tab
        services = tab.services or {}
        self.places = services.get("places")
        self.projects = services.get("projects")
        self.rng = random.Random()            # a suite seeds its own
        self.library = baselib.open           # a suite replaces it: () -> a Library, or raises baselib.Missing
        self.outcome = None
        self.creature = None                  # the appearance record of the creature shown, once read
        self.creature_id = None               # its WCID
        self.creature_name = ""
        self.fell_back = ""                   # why the opening weenie is not the creature, or ""
        self.crier_words = ""                 # how the line names the creature
        self.sent = None                      # look_key of the look last given the view
        self.unshown = None                   # ClothingBases the view's answer says change nothing
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        self.on_words = QLabel("")
        self.on_words.setWordWrap(True)
        lay.addWidget(self.on_words)
        self.roll_btn = QPushButton(ROLL)
        self.roll_btn.setToolTip(ROLL_TIP)
        self.roll_btn.clicked.connect(lambda _c=False: self.roll())
        lay.addWidget(self.roll_btn, 0, Qt.AlignLeft)
        self.no_view = QLabel("")
        self.no_view.setWordWrap(True)
        self.no_view.hide()
        lay.addWidget(self.no_view)
        self.view = None
        if self.places is not None:
            self.view = look3d.LookView(self.places)
            self.view.setMinimumHeight(120)
            self.view.shown.connect(self._view_answered)
            self.view.hide()
            lay.addWidget(self.view, 3)
        self.rolled = QListWidget()
        self.rolled.setWordWrap(True)
        self.rolled.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        self.rolled.addItem(NOT_ROLLED)
        lay.addWidget(self.rolled, 2)
        self.small = QLabel(SMALL_PRINT)
        self.small.setWordWrap(True)
        f = self.small.font()
        f.setPointSizeF(max(6.0, f.pointSizeF() * 0.85))
        self.small.setFont(f)
        lay.addWidget(self.small)
        self.creature_changed()

    # ---- reading ---------------------------------------------------------------------
    def _lib(self):
        """(the Base ACE library, "") or (None, why not)."""
        try:
            return self.library(), ""
        except baselib.Missing as exc:
            return None, str(exc)

    def _project_files(self):
        """{WCID: file} of the current project's weenies."""
        project = self.projects.current_project() if self.projects is not None and hasattr(
            self.projects, "current_project") else None
        survey = getattr(self.projects, "survey", None) if project is not None else None
        if survey is None:
            return {}
        return {i.found.wcid: i.found.path for i in survey.listed(project.name)}

    def text_of(self, wcid, files, lib):
        """A weenie's text: the current project's file, else Base ACE's, else None."""
        path = files.get(wcid)
        if path:
            raw = _read(path)
            if raw:
                return raw
        return lib.data("weenies", wcid) if lib is not None else None

    def creature_changed(self):
        """The weenie that opened the table is new (or none): the creature is read again, the line says
        who, and an earlier roll is cleared (it was drawn on another creature)."""
        self.creature = None
        self.outcome = None
        lib, _why = self._lib()
        self._pick(lib)
        self._fill()
        if self.view is not None:
            self.view.hide()
            self.no_view.hide()

    def _pick(self, lib):
        """Choose the creature: the weenie that opened the table when it is a Creature with a Setup, else
        the Town Crier; the line says which. Sets creature, creature_id, creature_name and fell_back."""
        by = getattr(self.tab, "creature_by", None)
        self.fell_back = ""
        if by:
            wcid = by.get("wcid") or 0
            name = by.get("name") or f"WCID {wcid}"
            raw = _read(by["path"]) if by.get("path") else None
            if not raw:
                raw = self.text_of(wcid, self._project_files(), lib)
            rec = appearance.scan_bytes(raw) if raw else None
            if rec is None:
                self.fell_back = WHY_UNREAD
            elif rec["type"] != CREATURE:
                self.fell_back = WHY_TYPE.format(n=rec["type"])
            elif not rec["setup"]:
                self.fell_back = WHY_SETUP
            else:
                self.creature, self.creature_id, self.creature_name = rec, wcid, name
                self.on_words.setText(ON_WEENIE.format(name=name, wcid=wcid))
                return
            self.on_words.setText(FELL_BACK.format(wcid=TR.TOWN_CRIER, name=name, who=wcid, why=self.fell_back))
        else:
            self.on_words.setText(ON_CRIER.format(wcid=TR.TOWN_CRIER))
        if self.creature_id != TR.TOWN_CRIER:
            self.creature = None
        if lib is not None and self.creature is None:
            raw = lib.data("weenies", TR.TOWN_CRIER)
            self.creature = appearance.scan_bytes(raw) if raw else None
        self.creature_id = TR.TOWN_CRIER
        self.creature_name = (self.creature or {}).get("name") or "Town Crier"

    # ---- a press ---------------------------------------------------------------------
    def roll(self):
        """One fresh roll: the list, and the creature wearing it in the 3D view."""
        table = self.tab.table
        rows = list(table.rows) if table is not None and table.kind == "wielded" else []
        rolled = TR.roll(rows, self.rng)
        lib, why = self._lib()
        self._pick(lib)
        files = self._project_files()
        items = {r.wcid: TR.facts(r.wcid, lambda w: self.text_of(w, files, lib)) for r in rolled}
        self.outcome = TR.dressing(rolled, items)
        self.unshown = None
        self._fill()
        self._show_look(lib, why)
        return self.outcome

    def _name(self, wcid):
        return (self.tab.names or {}).get(wcid) or f"WCID {wcid}"

    def lines(self):
        """The list's lines, as shown."""
        return [self.rolled.item(i).text() for i in range(self.rolled.count())]

    def _fill(self):
        self.rolled.clear()
        if self.outcome is None:
            self.rolled.addItem(NOT_ROLLED)
            return
        if not self.outcome.lines:
            self.rolled.addItem(ROLLED_NOTHING)
            return
        worn_cloth = {id(r): cloth for r, cloth, _t, _s in self.outcome.worn}
        setup = (self.creature or {}).get("setup") or 0
        for r, _status, words in self.outcome.lines:
            stack = f" x{r.stack}" if r.stack is not None else ""
            if self.unshown and worn_cloth.get(id(r)) in self.unshown:
                words += NOT_SEEN.format(setup=setup)
            self.rolled.addItem(f"{self._name(r.wcid)} ({r.wcid}){stack}: {words}")

    def _show_look(self, lib, why):
        if self.view is None:
            return
        if self.creature is None:
            return self._no_view(NO_LIBRARY.format(why=why) if lib is None else
                                 NO_CRIER.format(wcid=TR.TOWN_CRIER))
        self.no_view.hide()
        self.view.show()
        look = TR.wearer_look(self.creature, self.outcome.worn,
                              words=f"{self.creature_name} ({self.creature_id})")
        self.sent = look3d.look_key(look)
        self.view.set_look(look, now=True)

    def _no_view(self, words):
        self.view.hide()
        self.no_view.setText(words)
        self.no_view.show()

    def _view_answered(self, got):
        """The worker drew the newest look: mark what is worn but has no look for the Setup."""
        if look3d.look_key(got.get("look")) != self.sent or self.outcome is None:
            return
        scene = got.get("scene")
        unshown = set((scene.request.get("unshown") or ()) if scene is not None else ())
        if unshown != (self.unshown or set()):
            self.unshown = unshown
            self._fill()
