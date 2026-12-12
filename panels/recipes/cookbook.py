"""The cook book tab: sources on the left, the selected source's targets on the right.

A recipe starts when the player uses its source on one of its targets, so the tab
shows the source items and, for the one picked, its targets, each with its name.
Targets are added three ways: by weenie id (one, or a pasted list), by finding
weenies by name, and by "add all the matches"; an id already a target of that source
is refused with a sentence, never added twice.

There is no list of "categories" of items and no "every weapon" button: ACE's
files do not say which weenies are weapons or which slots they wear in, and the
names list the program ships (core/data/index.json) holds names only. A button
that guessed would put the wrong items in a recipe. Finding by name is what the
data supports.

The search runs on a `core.search.Haystack` built the first time something is typed
(about 0.2s for 44,731 names) and kept; each keystroke after that is a lookup, and
only the first 300 matches are put in the list.
"""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QGroupBox, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit,
                               QPushButton, QVBoxLayout, QWidget)

from core.recipe import cook, meaning
from core.recipe.files import parse_wcids
from core import rightclick
from core.roomy import Flow
from core.search import Haystack

from core.recipe.recipewidgets import WcidEdit

SHOWN = 300          # matches put in the list; "add all" uses every one


class CookTab(QWidget):
    def __init__(self, panel):
        super().__init__()
        self.panel = panel
        self.extra = []              # sources added here that have no target yet
        self.source = None           # the source picked
        self._hay = None
        self._found = []             # [(wcid, name)] for the search shown
        self._all_found = []

        lay = QVBoxLayout(self)
        about = QLabel(meaning.COOK_ABOUT)
        about.setWordWrap(True)
        lay.addWidget(about)
        self.summary = QLabel("")
        self.summary.setWordWrap(True)
        lay.addWidget(self.summary)

        box = QGroupBox("Crafting items (sources): the item the player uses")
        v = QVBoxLayout(box)
        self.sources = QListWidget()
        self.sources.setMinimumHeight(70)
        self.sources.setMaximumHeight(150)
        self.sources.currentRowChanged.connect(self._picked)
        v.addWidget(self.sources)
        bar = QWidget()
        flow = Flow(bar)
        self.source_pick = WcidEdit(panel.name_index)
        self.source_pick.setToolTip("The crafting item's weenie id: type it, or find it by name")
        self.source_edit = self.source_pick.edit
        self.source_edit.setPlaceholderText("weenie id")
        self.source_name = self.source_pick.label
        self.add_source_button = QPushButton("Add this crafting item")
        self.add_source_button.clicked.connect(self.add_source)
        self.remove_source_button = QPushButton("Remove the picked crafting item and what it works on")
        self.remove_source_button.clicked.connect(self.remove_source)
        v.addWidget(self.source_pick)
        for w in (self.add_source_button, self.remove_source_button):
            flow.addWidget(w)
        v.addWidget(bar)
        lay.addWidget(box)

        box = QGroupBox("Items the picked crafting item works on (targets)")
        v = QVBoxLayout(box)
        self.targets = QListWidget()
        self.targets.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.targets.setMinimumHeight(120)
        v.addWidget(self.targets)
        bar = QWidget()
        flow = Flow(bar)
        self.remove_button = QPushButton("Remove the selected targets")
        self.remove_button.clicked.connect(self.remove_selected)
        flow.addWidget(self.remove_button)
        self.open_button = QPushButton("Open in the Weenie panel")
        self.open_button.setToolTip("Show the selected target - or, with none selected, the source "
                                    "picked - in the Weenie panel, from the folder open there")
        self.open_button.clicked.connect(lambda _c=False: self.open_weenie())
        flow.addWidget(self.open_button)
        v.addWidget(bar)
        lay.addWidget(box)

        box = QGroupBox("Add items it works on")
        v = QVBoxLayout(box)
        self.every = QCheckBox("Add to every source, not only the one picked")
        v.addWidget(self.every)
        v.addWidget(QLabel("By weenie id: type one, or paste a list (commas, spaces or "
                           "new lines between)"))
        self.paste = QPlainTextEdit()
        self.paste.setFixedHeight(54)
        v.addWidget(self.paste)
        self.add_ids_button = QPushButton("Add these ids as targets")
        self.add_ids_button.clicked.connect(self.add_pasted)
        bar = QWidget()
        Flow(bar).addWidget(self.add_ids_button)
        v.addWidget(bar)

        v.addWidget(QLabel("By name: find weenies, pick some, add them"))
        self.find = QLineEdit()
        self.find.setPlaceholderText("Part of a weenie's name")
        self.find.textChanged.connect(lambda _t: self._timer.start(180))
        v.addWidget(self.find)
        self.results = QListWidget()
        self.results.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.results.setMinimumHeight(120)
        v.addWidget(self.results)
        bar = QWidget()
        flow = Flow(bar)
        self.add_selected_button = QPushButton("Add the selected")
        self.add_all_button = QPushButton("Add all matches")
        self.add_selected_button.clicked.connect(self.add_selected_results)
        self.add_all_button.clicked.connect(self.add_all_results)
        flow.addWidget(self.add_selected_button)
        flow.addWidget(self.add_all_button)
        v.addWidget(bar)
        self.note = QLabel("")
        self.note.setWordWrap(True)
        v.addWidget(self.note)
        # right clicks: each list's own buttons, a row needed except for Add all matches
        # (core/rightclick.py)
        rightclick.attach(self.sources, lambda hit: [self.remove_source_button] if hit is not None else [])
        rightclick.attach(self.targets, lambda hit: [self.remove_button, self.open_button]
                          if hit is not None else [])
        rightclick.attach(self.results, lambda hit: ([self.add_selected_button] if hit is not None else [])
                          + [self.add_all_button])
        lay.addWidget(box)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.search)

    # ---- showing ----------------------------------------------------------------
    def load(self, rfile):
        self.rfile = rfile
        self.extra = [s for s in self.extra if s not in cook.sources(rfile)]
        self.refresh()

    def source_ids(self):
        return cook.sources(self.rfile) + self.extra

    def refresh(self):
        keep = self.source
        ids = self.source_ids()
        self.sources.blockSignals(True)
        self.sources.clear()
        for s in ids:
            n = len(cook.targets_of(self.rfile, s))
            item = QListWidgetItem(f"{s}  {self.panel.names.get(s, '(not in the names loaded)')}"
                                   f"  -  {n} target{'s' if n != 1 else ''}")
            item.setData(Qt.UserRole, s)
            self.sources.addItem(item)
        self.source = keep if keep in ids else (ids[0] if ids else None)
        if self.source is not None:
            # still unheard: heard, the row picked would fill the targets a first
            # time and the line after this a second (half a second at 20,000)
            self.sources.setCurrentRow(ids.index(self.source))
        self.sources.blockSignals(False)
        self._show_targets()
        pairs = len(self.rfile.cook)
        self.summary.setText(
            f"{pairs} pair{'s' if pairs != 1 else ''}: {len(cook.sources(self.rfile))} "
            f"source{'s' if len(cook.sources(self.rfile)) != 1 else ''}. A recipe with no "
            "pair can never start.")

    def _show_targets(self):
        self.targets.clear()
        if self.source is None:
            return
        for t in cook.targets_of(self.rfile, self.source):
            name = self.panel.names.get(t)
            item = QListWidgetItem(f"{t}  {name}" if name else f"{t}  (not in the names loaded)")
            item.setData(Qt.UserRole, t)
            self.targets.addItem(item)

    def _picked(self, row):
        ids = self.source_ids()
        self.source = ids[row] if 0 <= row < len(ids) else None
        self._show_targets()

    def open_weenie(self):
        """The selected target, else the source picked, in the Weenie panel."""
        picked = self.targets.selectedItems()
        wcid = picked[0].data(Qt.UserRole) if picked else self.source
        handoff = self.panel.services.get("handoff")
        if wcid is None:
            said = "Pick a source or a target to open"
        elif handoff is None:
            said = "No Weenie panel to open it in"
        else:
            said = handoff.send_open_weenie(wcid)
        self._say(said)
        return said

    # ---- changing -----------------------------------------------------------------
    def _say(self, text):
        self.note.setText(text)
        self.panel.status.setText(text)

    def add_source(self):
        s = self.source_edit.value()
        if s is None:
            self._say("Type the source's weenie id first.")
            return False
        if s in self.source_ids():
            self._say(f"{s} is already a source.")
            return False
        self.extra.append(s)
        self.source = s
        self.refresh()
        self._say(f"Source {s} added; it starts nothing until it has a target.")
        return True

    def remove_source(self):
        if self.source is None:
            return
        s = self.source
        n = cook.remove_source(self.rfile, s)
        if s in self.extra:
            self.extra.remove(s)
        self.source = None
        self.refresh()
        self._say(f"Removed source {s} and its {n} target{'s' if n != 1 else ''}.")
        self.panel.changed()

    def remove_selected(self):
        if self.source is None:
            return 0
        ids = [i.data(Qt.UserRole) for i in self.targets.selectedItems()]
        n = cook.remove_targets(self.rfile, self.source, ids)
        if n and self.source not in cook.sources(self.rfile) and self.source not in self.extra:
            self.extra.append(self.source)        # the source stays, to be given targets again
        self.refresh()
        self._say(f"Removed {n} target{'s' if n != 1 else ''}.")
        if n:
            self.panel.changed()
        return n

    def add_targets(self, ids):
        """Add `ids` as targets of the source picked (or of every source). Returns
        (added, repeats)."""
        sources = self.source_ids() if self.every.isChecked() else (
            [self.source] if self.source is not None else [])
        if not sources:
            self._say("Pick a source first, or add one.")
            return [], []
        added, repeats = cook.add_targets(self.rfile, sources, ids)
        self.extra = [s for s in self.extra if s not in cook.sources(self.rfile)]
        self.refresh()
        self._say(cook.sentence(added, repeats, self.panel.names))
        if added:
            self.panel.changed()
        return added, repeats

    def add_pasted(self):
        good, bad = parse_wcids(self.paste.toPlainText())
        if bad:
            self._say("Not weenie ids, nothing added: " + ", ".join(bad[:8])
                      + (" ..." if len(bad) > 8 else ""))
            return [], []
        if not good:
            self._say("Type or paste at least one weenie id.")
            return [], []
        result = self.add_targets(list(dict.fromkeys(good)))
        if result[0] or result[1]:
            self.paste.clear()
        return result

    # ---- finding by name ----------------------------------------------------------
    def search(self):
        text = self.find.text().strip()
        self.results.clear()
        self._all_found = []
        if not text:
            self.note.setText("")
            return
        if self._hay is None:
            self._pairs = list(self.panel.names.items())
            self._hay = Haystack([n for _w, n in self._pairs])
        hits = self._hay.search(text)
        self._all_found = [self._pairs[i] for i, _l in hits]
        for w, n in self._all_found[:SHOWN]:
            item = QListWidgetItem(f"{n}  ({w})")
            item.setData(Qt.UserRole, w)
            self.results.addItem(item)
        more = len(self._all_found) - SHOWN
        self.note.setText(f"{len(self._all_found)} match"
                          f"{'es' if len(self._all_found) != 1 else ''}"
                          + (f"; the first {SHOWN} are listed, 'Add all matches' adds "
                             f"all {len(self._all_found)}" if more > 0 else "") + ".")
        self.add_all_button.setText(f"Add all {len(self._all_found)} matches"
                                    if self._all_found else "Add all matches")

    def add_selected_results(self):
        ids = [i.data(Qt.UserRole) for i in self.results.selectedItems()]
        if not ids:
            self._say("Select one or more of the matches first.")
            return [], []
        return self.add_targets(ids)

    def add_all_results(self):
        if not self._all_found:
            self._say("There are no matches to add.")
            return [], []
        return self.add_targets([w for w, _n in self._all_found])
