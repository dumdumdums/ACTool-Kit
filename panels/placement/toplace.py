"""The Landblock editor's "To place" tab.

What an encounter or a quest needs standing in the world, rows grouped by where they
came from, each ticked by the map and never by hand: `core.toplace` decides what is on
the list and whether it stands (its docstring has the rule and ACE's lines). This page
only shows it and places through the editor's own placing: "Place" puts the editor in
placing landblock instances with the row's WCID as the weenie to place (a double click on the row does
the same), so the next
click on the map places it through the same check, Undo and Save as any other; nothing
is written here but the list itself, kept per project (`toplace.save`).

What stands is read on a thread (`core.placedreader`): the project's landblocks
folder whenever the current project changes, a save is told (`Projects.wrote`, heard
through `watch_scans`) or the editor writes a file; the landblock open with edits not
saved is taken from the editor as it is now (`live`), cheaply, after every edit.
"""
import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QCheckBox, QHBoxLayout, QInputDialog, QLabel, QMenu, QPushButton, QVBoxLayout,
                               QWidget)

from core import projectfolders, toplace
from core.landblock import landblockfiles
from core.encounter import saved as sv
from core.placedreader import PlacedReader, Runner
from core.roomy import Flow, loose

TITLE = "To place"
HOW = ("What an encounter or a quest needs standing in the world. Press Place on a row (or double-click the "
       "row), then click the map. "
       "A row ticks itself once its thing is on a landblock.")
EMPTY = ("Nothing to place yet. When you build a fight on the Scripted fight tab or a quest on the Quest "
         "tab, the things that must stand in the world - its generators, building blocks, levers, a "
         "quest's NPC - are listed here, and each ticks itself once it is on a landblock.")
NOT_KEPT = "The To place list could not be kept: {why}."
NO_PROJECT = "Pick a project in the Project menu first: the list is kept for each project."
LOAD_SAVED, LOAD_QUEST, LOAD_OPEN = "A saved encounter…", "A quest from this project…", \
    "What the Scripted fight tab has open"
NONE_LINE = "Made by the generators above, or not things in the world."
PLACE, PLACING, SHOW = "Place", "Placing…", "Show"


class _Row(QWidget):
    """One row of the list: a double click anywhere on it, its tick and words included, does what its button
    does."""
    button = None

    def mouseDoubleClickEvent(self, event):
        if self.button is not None and self.button.isEnabled():
            self.button.click()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)


class ToPlacePage(QWidget):
    def __init__(self, view):
        super().__init__()
        self.view = view
        self.project = None             # the current project's name, whose list this is
        self.groups = []                # [toplace.Group]
        self.placed = {}                # {WCID: [toplace.Spot]} in the project's files
        self.read_once = False          # the files have answered at least once for this project
        self.states = []
        self.armed = None               # (WCID, how many stood when Place was pressed)
        self._shown = None              # what the rows were last drawn from
        self.reader = PlacedReader()
        self.reader.done.connect(self._placed_arrived)
        self.quests = Runner()
        self.quests.done.connect(self._quests_arrived)
        self._quest_token = None
        # the questions, replaced by the tests
        self.ask_menu = self._ask_menu
        self.ask_item = self._ask_item
        self.ask_yes = view.ask_yes

        lay = QVBoxLayout(self)
        self.heading = QLabel(TITLE)
        self.heading.setWordWrap(True)    # "To place: 0 of 4 done" set the tab's least width: 270 on Windows
        f = QFont(self.heading.font())
        f.setBold(True)
        self.heading.setFont(f)
        lay.addWidget(self.heading)
        self.how = loose(QLabel(HOW))
        self.how.setWordWrap(True)
        lay.addWidget(self.how)
        bar = QWidget()
        flow = Flow(bar)
        self.load_button = QPushButton("Load")
        self.load_button.setToolTip("Put an encounter or a quest on the list: " + ", ".join(
            (LOAD_SAVED, LOAD_QUEST, LOAD_OPEN)))
        self.load_button.clicked.connect(lambda *_a: self.load())
        self.remove_button = QPushButton("Remove…")
        self.remove_button.setToolTip("Take an encounter or a quest off the list, after a question. "
                                      "Nothing placed is changed")
        self.remove_button.clicked.connect(lambda *_a: self.remove())
        flow.addWidget(self.load_button)
        flow.addWidget(self.remove_button)
        lay.addWidget(bar)
        # the empty list: what it is for, and the two ways to fill it
        self.empty = QWidget()
        el = QVBoxLayout(self.empty)
        el.setContentsMargins(0, 0, 0, 0)
        self.empty_label = loose(QLabel(EMPTY))
        self.empty_label.setWordWrap(True)
        el.addWidget(self.empty_label)
        ebar = QWidget()
        eflow = Flow(ebar)
        self.empty_saved = QPushButton("Load a saved encounter…")
        self.empty_saved.clicked.connect(lambda *_a: self.load_saved())
        self.empty_quest = QPushButton("Load a quest…")
        self.empty_quest.clicked.connect(lambda *_a: self.load_quest())
        eflow.addWidget(self.empty_saved)
        eflow.addWidget(self.empty_quest)
        el.addWidget(ebar)
        lay.addWidget(self.empty)
        self.rows_box = QWidget()
        self.rows_lay = QVBoxLayout(self.rows_box)
        self.rows_lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.rows_box)
        lay.addStretch(1)
        self.ticks, self.buttons, self.lines, self.group_heads, self.row_widgets = {}, {}, {}, [], {}
        self.none_label = None
        projects = view.projects
        if projects is not None and hasattr(projects, "watch_scans"):
            projects.watch_scans(self._scan_kept)
        self.project_changed()

    # ---- the questions --------------------------------------------------------------
    def _ask_menu(self, items):
        menu = QMenu(self)
        acts = [menu.addAction(t) for t in items]
        got = menu.exec(self.load_button.mapToGlobal(self.load_button.rect().bottomLeft()))
        return items[acts.index(got)] if got in acts else None

    def _ask_item(self, title, label, lines):
        got, ok = QInputDialog.getItem(self, title, label, lines, 0, False)
        return lines.index(got) if ok and got in lines else None

    # ---- the project, and what stands in its files -------------------------------------
    def _project(self):
        p = self.view.projects
        return p.current_project() if p is not None else None

    def project_changed(self):
        """The current project changed (or the page is made): its list, and its files read."""
        project = self._project()
        name = project.name if project is not None else None
        if name != self.project:
            self.project = name
            self.groups = toplace.load(name) if name else []
            self.placed, self.read_once, self.armed = {}, False, None
        self.files_changed()
        self.refresh()

    def files_changed(self):
        """Read the project's landblocks folder again (on the reader's thread)."""
        project = self._project()
        folder = landblockfiles.folder_of(project) if project is not None else None
        self.reader.read(folder, project.name if project is not None else "")

    def _scan_kept(self, scan):
        """A folder of a project was read again (a save in any panel): when it is the
        current project's, what stands may have changed."""
        project = self._project()
        if project is not None and any(os.path.normcase(os.path.abspath(scan.folder)) ==
                                       os.path.normcase(os.path.abspath(f)) for f in project.folders):
            self.files_changed()

    def _placed_arrived(self, token, got):
        if token != self.reader.latest():
            return              # an older read: a newer one is on its way
        self.placed = got if isinstance(got, dict) else {}
        self.read_once = True
        self.refresh()

    def live(self):
        """(landblock, [(WCID, cell)], saved) of the landblock being edited, or None."""
        v = self.view
        b = v._held()
        if b is None or b.mode != "instances":
            return None
        things = [(it.value("weenie_Class_Id"), it.value("obj_Cell_Id", 0)) for it in b.items]
        return (b.landblock, [(w, c) for w, c in things if isinstance(w, int)], not v._building_unsaved(b))

    def _standing(self, wcid):
        live = self.live()
        return len(toplace.with_live(self.placed, live).get(wcid, ()))

    # ---- after an edit on the map ------------------------------------------------------
    def edited(self):
        """The editor changed what is built: a row placed ticks, and Place lets go once
        the thing it was pressed for stands."""
        if self.armed is not None:
            wcid, before = self.armed
            v = self.view
            if self._standing(wcid) > before:
                self.armed = None
                v.set_tool("select")
                v.say(f"Placed {wcid} {v.name_of(wcid)} from To place: it ticks there"
                      + (" (not saved yet: Save writes it)" if v.has_unsaved() else ""))
            elif v.to_place != wcid or v.tool != "place":
                self.armed = None
        self.refresh()

    def let_go(self):
        """The editor's Place went up (Esc, Move, a click on Move): the row is no longer armed."""
        if self.armed is not None:
            self.armed = None
            self.refresh()

    # ---- the list ----------------------------------------------------------------------

    def refresh(self):
        self.states = toplace.status(self.groups, self.placed, self.live())
        done, total = toplace.counts(self.groups, self.states)
        v = self.view
        i = v.pages.indexOf(self)
        if i >= 0:
            v.pages.setTabText(i, f"{TITLE} ({total - done})" if total - done else TITLE)
        has = bool(self.groups)
        self.heading.setText(f"{TITLE}: {done} of {total} done" if has else TITLE)
        self.how.setVisible(has)
        self.empty.setVisible(not has)
        self.empty_label.setText(EMPTY if self.project else NO_PROJECT)
        for w in (self.load_button, self.empty_saved, self.empty_quest):
            w.setEnabled(bool(self.project))
        self.remove_button.setEnabled(has)
        armed = self.armed[0] if self.armed is not None else None
        sig = ([g.blob() for g in self.groups], [[(s.done, s.words) for s in ss] for ss in self.states], armed)
        if sig == self._shown:
            return
        self._shown = sig
        self._draw_rows(armed)

    def _draw_rows(self, armed):
        while self.rows_lay.count():
            item = self.rows_lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.deleteLater()
        self.ticks, self.buttons, self.lines, self.group_heads, self.row_widgets = {}, {}, {}, [], {}
        self.none_label = None
        none = {}
        for gi, (g, states) in enumerate(zip(self.groups, self.states)):
            done = sum(1 for s in states if s.done)
            head = loose(QLabel(f"{g.title}  ·  {done} of {len(g.rows)} placed"))
            f = QFont(head.font())
            f.setBold(True)
            head.setFont(f)
            head.setWordWrap(True)
            self.rows_lay.addWidget(head)
            self.group_heads.append(head)
            for ri, (r, s) in enumerate(zip(g.rows, states)):
                self.rows_lay.addWidget(self._row(gi, ri, r, s, armed))
            for k, n in g.none.items():
                none[k] = none.get(k, 0) + n
        if self.groups:
            words = toplace.Group(toplace.ENCOUNTER, "", [], none).none_words()
            head = QLabel("Needs no place")
            f = QFont(head.font())
            f.setBold(True)
            head.setFont(f)
            self.rows_lay.addWidget(head)
            self.none_label = loose(QLabel((words + ". " if words else "Nothing else. ") + NONE_LINE))
            self.none_label.setWordWrap(True)
            self.rows_lay.addWidget(self.none_label)

    def _row(self, gi, ri, r, s, armed):
        w = _Row()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 2, 0, 2)
        tick = QCheckBox()
        tick.setChecked(s.done)
        tick.setAttribute(Qt.WA_TransparentForMouseEvents)     # ticked by the map, never by hand
        tick.setFocusPolicy(Qt.NoFocus)
        tick.setToolTip("Ticked once it stands on a landblock" if not s.done else "It stands on a landblock")
        h.addWidget(tick, 0, Qt.AlignTop)
        col = QVBoxLayout()
        name = loose(QLabel(f"{r.wcid} {r.name}".strip()))
        name.setWordWrap(True)
        line = loose(QLabel(s.words))
        line.setWordWrap(True)
        line.setToolTip(s.words)
        col.addWidget(name)
        col.addWidget(line)
        h.addLayout(col, 1)
        if s.done:
            button = QPushButton(SHOW)
            button.setToolTip("Open its landblock and pick it on the map")
            button.clicked.connect(lambda *_a, w_=r.wcid, sp=s.spots: self.show(w_, sp))
        else:
            button = QPushButton(PLACING if armed == r.wcid else PLACE)
            button.setToolTip("The next click on the map places it, as a plain landblock instance")
            button.clicked.connect(lambda *_a, w_=r.wcid: self.place(w_))
        h.addWidget(button, 0, Qt.AlignTop)
        w.button = button
        w.setToolTip(f"Double-click: {button.text()}, as its button does")
        self.ticks[(gi, ri)] = tick
        self.buttons[(gi, ri)] = button
        self.row_widgets[(gi, ri)] = w
        self.lines[(gi, ri)] = line
        return w

    def place(self, wcid):
        """Arm the map to place this weenie as a landblock instance with the next click: a plain one,
        or linked to the link parent chosen under "How a weenie is placed" (kept,
        Dec 20; only a generator's building is left, after the question)."""
        v = self.view
        for g in self.groups:           # its own name for the row: the picked label says it, not "WCID"
            for r in g.rows:
                if r.wcid == wcid and r.name:
                    v.known_names[wcid] = r.name
        if v.landblock is None:          # a landblock tab always has one; a generator's heading places its own way
            v.say(f"Open a landblock first, then press Place again for {wcid}")
            return False
        if v.mode() != "instances":
            v.back_to_instances()
            if v.mode() != "instances":
                return False             # a generator's edits kept, after the question
        v.set_to_place(wcid)
        v._arm_place()
        if v.tool != "place":
            return False                 # the editor said why it cannot place now
        self.armed = (wcid, self._standing(wcid))
        b = v.building
        parent = b.link_parent if b is not None and b.mode == "instances" else None
        how = "as a landblock instance"
        if parent is not None:
            pi = b.index_of(parent)
            pn = v.name_of(b.items[pi].value("weenie_Class_Id")) if pi is not None else ""
            how = f"linked to 0x{parent:08X} {pn}".rstrip()
        v.say(f"The next click places {wcid} {v.name_of(wcid)} {how}, and ticks it in "
              f"To place; Esc to stop")
        self.refresh()
        return True

    def show(self, wcid, spots):
        """Open the landblock it stands on and pick it there."""
        v = self.view
        if not spots:
            return False
        lb = spots[0].landblock
        if v.landblock != lb:
            v.open_landblock(lb)
            if v.landblock != lb:
                return False             # unsaved work kept, after the question
        if not v.show_first(wcid):
            v.say(f"{wcid} stands on 0x{lb:04X}, but it is not drawn yet: the landblock's floors may "
                  f"still be read")
            return False
        return True

    # ---- Load and Remove ---------------------------------------------------------------
    def load(self):
        if not self.project:
            self.view.say(NO_PROJECT)
            return
        got = self.ask_menu([LOAD_SAVED, LOAD_QUEST, LOAD_OPEN])
        if got == LOAD_SAVED:
            self.load_saved()
        elif got == LOAD_QUEST:
            self.load_quest()
        elif got == LOAD_OPEN:
            self.load_open()

    def _keep(self):
        """The list kept for the project; "" or why it could not be, said too: it stands in this tab
        all the same, until it is closed."""
        try:
            toplace.save(self.project, self.groups)
        except OSError as err:
            why = NOT_KEPT.format(why=err.strerror or err)
            self.view.say(why)
            return why
        return ""

    def add(self, group, first=False):
        self.groups = (toplace.put_first if first else toplace.put)(self.groups, group)
        why = self._keep()
        self._shown = None
        self.refresh()
        done = sum(1 for s in self.states[[g.key for g in self.groups].index(group.key)] if s.done)
        return f"{group.title}: {len(group.rows)} to stand in the world, {done} placed. In the To place tab." + (f" {why}" if why else "")

    def load_saved(self):
        if not self.project:
            return self.view.say(NO_PROJECT)
        found = [x for x in sv.listing() if not isinstance(x[3], str)]
        if not found:
            return self.view.say("No saved encounters yet: the Scripted fight tab's \"Save this encounter…\" keeps "
                                 "one")
        lines = [f"{n}  ({k} weenies, saved {when})" for n, _p, when, k in found]
        i = self.ask_item("Load a saved encounter", "Which saved encounter? Its weenies are listed under the "
                          "numbers they had when it was saved:", lines)
        if i is None:
            return None
        try:
            group = toplace.from_saved(sv.load(found[i][1]))
        except ValueError as err:
            return self.view.say(f"Not loaded: {err}")
        self.view.say(self.add(group))
        return group

    def load_quest(self):
        """Read the project's quests on a thread, then ask which (`_quests_arrived`)."""
        project = self._project()
        if project is None:
            return self.view.say(NO_PROJECT)
        weenies = [f for f in project.folders if os.path.isdir(f)]
        quest_folder = projectfolders.folder_for(project, projectfolders.QUESTS)
        qf = [quest_folder] if quest_folder and os.path.isdir(quest_folder) else []
        from core import baseace
        from core.encounter import quests as Q
        self.view.say(f"Reading {project.name}'s quests…")
        self._quest_token = self.quests.ask(lambda: Q.read_project(weenies, qf, lib=baseace.library()))
        return self._quest_token

    def _quests_arrived(self, token, reading):
        if token != self.quests.latest() or token != self._quest_token:
            return
        self._quest_token = None
        if isinstance(reading, Exception) or reading is None:
            return self.view.say(f"The project's quests could not be read: {reading}")
        found = [g for g in reading.quests if g.npc]
        if not found:
            return self.view.say("This project has no quest with an NPC yet: the Quest tab makes one")
        lines = [f"{g.name} - NPC {g.npc} {getattr(reading.boxes.get(g.npc), 'name', '')}".rstrip()
                 for g in found]
        i = self.ask_item("Load a quest", "Which quest?", lines)
        if i is None:
            return None
        group = toplace.from_quest(found[i], reading)
        self.view.say(self.add(group))
        return group

    def load_open(self):
        h = self.view.handoff
        got = h.fetch_open_encounter() if h is not None else "There is no hand-off between panels here"
        if isinstance(got, str):
            return self.view.say(got)
        try:
            group = toplace.from_blob(got)
        except ValueError as err:
            return self.view.say(f"Not loaded: {err}")
        self.view.say(self.add(group))
        return group

    def take(self, req):
        """The hand-off's: an encounter or a quest from the Encounters pages."""
        try:
            group = toplace.from_blob(req.get("group") or {})
        except ValueError as err:
            return f"Not taken: {err}"
        if not self.project:
            return NO_PROJECT
        if req.get("project") and req["project"] != self.project:
            return (f"Not taken: it is {req['project']}'s, and the current project is {self.project}. Pick "
                    f"{req['project']} in the Project menu first.")
        said = self.add(group, first=True)       # the fight whose Place opened the tab: listed first
        v = self.view
        v.pages.setCurrentWidget(self)
        v.say(said)
        return said

    def remove(self):
        if not self.groups:
            return False
        i = self.ask_item("Remove from To place", "Take which off the list?", [g.title for g in self.groups])
        if i is None:
            return False
        g = self.groups[i]
        if not self.ask_yes(f"Take {g.title} off the To place list? Nothing placed on a landblock is changed."):
            return False
        self.groups = [x for x in self.groups if x is not g]
        why = self._keep()
        self._shown = None
        self.refresh()
        self.view.say(f"{g.title} is off the To place list" + (f". {why}" if why else ""))
        return True

    def finish(self):
        self.reader.finish()
        self.quests.finish()
