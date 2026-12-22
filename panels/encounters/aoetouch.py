"""The AoE Hot Spots Generators page's Graphics list: the dat's touch shapes read on a thread of
their own (`_TouchReader`), and the list filled, opened and used (`TouchList`, a part of
`PatternPage`).

Moved out of `patterns.py` as it was; `patterns.py` imports every name again."""
import os
import threading

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QLabel, QLineEdit, QPushButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget

from core import places, rightclick, settings
from core import gcwindow
from core.dat import graphicsizes as GS
from core.dat import touchshapes as TS
from core.encounter import patterns as PT
from core.roomy import Flow, loose

from .aoecommon import (USE_GRAPHIC, TIP_USE_GRAPHIC, NO_DAT, FROM_LIBRARY, READING, TIP_TOUCH_LIST, NO_SHAPE_SIZE,
                        SHOWS_WORDS)


class _TouchReader(QObject):
    """Reads the dat's touch shapes (`core.dat.touchshapes.load`) on a Python thread of its
    own, which lives only while it reads. Touches no widget: the answer crosses to the window
    thread as a queued signal, with the token it was asked with."""
    done = Signal(int, object, str)         # token, the Reading or None, what went wrong or ""

    def __init__(self):
        super().__init__()
        self.thread = None
        self.cancel = False

    def start(self, token, path, cache):
        self.finish()
        self.cancel = False
        gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
        self.thread = threading.Thread(target=self._run, args=(token, path, cache), daemon=True)
        self.thread.start()

    def _run(self, token, path, cache):
        try:
            got, why = TS.load(path, cache, should_stop=lambda: self.cancel), ""
            if got is not None:
                got.body = TS.body(path)     # the player's balls, for how far a spot reaches one
        except Exception as err:            # not a dat, or one that vanished mid-read
            got, why = None, f"{type(err).__name__}: {err}"
        if not self.cancel:
            self.done.emit(token, got, why)

    def finish(self):
        """Stop a read under way and wait for its thread."""
        self.cancel = True
        t = self.thread
        if t is not None and t is not threading.current_thread():
            t.join(10)
        self.thread = None


class _Tree(QTreeWidget):
    """The list's tree, saying when its width changes so the Name column can follow the pane."""
    widened = Signal()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.widened.emit()


class TouchList:
    # ---- the touch shapes ----------------------------------------------------------
    def _touch_page(self):
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(4, 4, 4, 4)
        self.touch_status = loose(QLabel(""))
        self.touch_status.setWordWrap(True)
        lay.addWidget(self.touch_status)
        self.touch_search = QLineEdit()
        self.touch_search.setPlaceholderText("Search by name or Setup")
        self.touch_search.textChanged.connect(lambda *_: self.fill_touch())
        lay.addWidget(self.touch_search)
        self.touch_tree = _Tree()
        self.touch_tree.widened.connect(self._fit_touch_columns)
        self.touch_tree.setColumnCount(4)
        self.touch_tree.setHeaderLabels(["Name", "Touch size", "Setup", "Shows"])
        self.touch_tree.setToolTip(TIP_TOUCH_LIST)
        self.touch_tree.setUniformRowHeights(True)
        self.touch_tree.setIndentation(12)      # the list is in the narrow right pane: a band's rows give up less width
        # selecting a row is for looking (the 3D view); a double click or the button applies it
        self.touch_tree.itemSelectionChanged.connect(self._touch_selected)
        self.touch_tree.itemClicked.connect(lambda _item, _c: self._touch_selected())   # the same row again
        self.touch_tree.itemActivated.connect(lambda item, _c: self._touch_used(item))     # a double click: use it
        self.touch_tree.itemExpanded.connect(lambda item: self._band_open(item, True))
        self.touch_tree.itemCollapsed.connect(lambda item: self._band_open(item, False))
        lay.addWidget(self.touch_tree, 1)
        uses = QWidget()
        uf = Flow(uses)
        self.use_graphic = QPushButton(USE_GRAPHIC)
        self.use_graphic.setToolTip(TIP_USE_GRAPHIC)
        self.use_graphic.setEnabled(False)
        self.use_graphic.clicked.connect(lambda _=False: self._use_selected())
        uf.addWidget(self.use_graphic)
        # a right click on a Setup of the Graphics list: Use this graphic, greyed on a band's
        # row (core/rightclick.py)
        rightclick.attach(self.touch_tree, lambda hit: [self.use_graphic] if hit is not None else [])
        lay.addWidget(uses)
        self.touch_page = box
        return box

    def load_touch(self):
        """Read the dat's touch shapes on the reader's thread; the stock sizes meanwhile."""
        self._touch_started = True
        path = self.places.get(places.DAT) if self.places is not None else ""
        self._touch_token += 1
        lib = GS.load()
        # the shipped library's rows at once, the dat's when read (core/dat/graphicsizes.py)
        self.touch, self.touch_from = (lib.reading() if lib else None), ""
        if not path or not os.path.isfile(path):
            self._touch_reader.finish()
            self.touch_said = (FROM_LIBRARY.format(n=len(self.touch.rows), shaped=len(self.touch.shaped),
                                                   dat=lib.built.get("dat") or "a client dat",
                                                   hint=places.hint(places.DAT))
                               if lib else NO_DAT.format(hint=places.hint(places.DAT)))
        else:
            self.touch_said = READING
            self._touch_reader.start(self._touch_token, path, settings.cache_dir("touch shapes"))
            self.touch_from = path
        self.fill_touch()

    def _touch_arrived(self, token, reading, why):
        if token != self._touch_token:
            return                          # asked for a dat since
        if reading is None:
            self.touch, self.touch_from = None, ""
            self.touch_said = f"The touch shapes could not be read: {why or 'stopped'}. Only the stock sizes are offered."
        else:
            self.touch = reading
            shown = len(reading.rows) - len(reading.shaped)
            self.touch_said = (f"{len(reading.shaped):,} Setups have a touch shape"
                               + (f" and {shown:,} more show something with none" if shown else "")
                               + f", of {reading.setups:,} in the dat"
                               + (f" ({reading.refused:,} would not read)" if reading.refused else "") + ".")
        self.fill_touch()
        self.refresh()

    def _place_changed(self, key):
        if key == places.DAT and self._touch_started:
            self.load_touch()
        if key == places.DAT:
            self._ensure_graphic()
        if key in (places.DAT, places.HIGHDAT):
            self.changed_view()             # the picture measured again from this dat

    def touch_sizes(self):
        """{Setup: touch radius} of the dat, or None before it is read."""
        return None if self.touch is None else {t.setup: t.radius for t in self.touch.rows if t.shapes}

    def touch_row(self, setup):
        return None if self.touch is None else self.touch.by_setup().get(setup)

    def fill_touch(self):
        """The list again, from the search: five bands, then the Setups with no shape, each closed
        unless opened by hand; while searching, every group and folder with a match open, and closed again as he left them when the search is cleared."""
        tree = self.touch_tree
        tree.setUpdatesEnabled(False)
        was = tree.blockSignals(True)       # opened here is not opened by hand (`_band_open`)
        tree.clear()
        searching = bool(self.touch_search.text().strip())
        self.touch_bands = []
        if self.touch is not None:
            # nothing hidden but by the search; roundness counts only in choosing a fit
            # and no effect laid down only while moving
            bands = TS.banded([t for t in self.touch.rows if not t.moving], self.touch_search.text(), round_only=False)
            for i, ((_lo, _hi, words), rows) in enumerate(zip(TS.GROUPS, bands)):
                top = QTreeWidgetItem([f"{words}: {len(rows):,}"])
                top.setData(0, Qt.UserRole, ("band", i))
                if i == 0:
                    top.setText(0, f"{words}: {len(rows):,}. {TS.TINY_WORDS}")
                folders = TS.foldered(rows)
                if folders is None:                 # what they show is not known: one flat list
                    top.addChildren([self._touch_item(t) for t in rows])
                tree.addTopLevelItem(top)
                top.setFirstColumnSpanned(True)
                top.setToolTip(0, top.text(0))          # a heading row spans every column but is cut at the pane's edge: whole in its tip
                for key, fwords, frows in folders or ():
                    f = QTreeWidgetItem([f"{fwords}: {len(frows):,}"])
                    f.setData(0, Qt.UserRole, ("folder", (i, key)))
                    f.addChildren([self._touch_item(t) for t in frows])
                    f.setToolTip(0, f.text(0))
                    top.addChild(f)
                    f.setFirstColumnSpanned(True)
                    f.setExpanded((i, key) in self._open_folders or (searching and bool(frows)))
                top.setExpanded(i in self._open_bands or (searching and bool(rows)))
                self.touch_bands.append(rows if folders is None else [t for _k, _w, fr in folders for t in fr])
        tree.blockSignals(was)
        tree.setUpdatesEnabled(True)
        self.touch_search.setEnabled(self.touch is not None)
        self.touch_status.setText(self.touch_said)
        self._fit_touch_columns()

    def _fit_touch_columns(self):
        """Touch size, Setup and Name each as wide as the widest of their words, the rows of closed groups
        too (Qt measures only the rows showing), a name to at most 420 pixels, so none is cut."""
        tree = self.touch_tree
        fm = tree.fontMetrics()
        wide = [fm.horizontalAdvance(tree.headerItem().text(c)) + 24 for c in range(3)]
        stack = [tree.topLevelItem(i) for i in range(tree.topLevelItemCount())]
        while stack:
            it = stack.pop()
            stack += [it.child(i) for i in range(it.childCount())]
            if it.isFirstColumnSpanned():
                continue                        # a band's or folder's row runs across: it needs no column
            depth = 0
            up = it.parent()
            while up is not None:
                depth, up = depth + 1, up.parent()
            for c in range(3):
                wide[c] = max(wide[c], fm.horizontalAdvance(it.text(c)) + 16
                              + (tree.indentation() * (depth + 1) if c == 0 else 0))
        for c in range(3):
            tree.setColumnWidth(c, min(wide[c], 420))
        # Name is first and always reads whole in the narrow pane: never wider than what shows, so
        # the other columns follow it to the right, reached by scrolling
        room = tree.viewport().width()
        if room > 60 and tree.columnWidth(0) > room - 2:
            tree.setColumnWidth(0, room - 2)

    def _touch_item(self, t):
        # a Setup with no name shows its id in the Name cell, so runs of rows tell apart without the sideways
        # scroll; display only: search and the sort (unnamed first within a size,
        # then by Setup) read the empty name as before
        name = (t.name or f"0x{t.setup:08X}") + (f" ({TS.STOCK_WORDS})" if t.stock else "")
        item = QTreeWidgetItem([name, f"{TS.size_words(t.width)} across" if t.shapes else NO_SHAPE_SIZE, f"0x{t.setup:08X}",
                                SHOWS_WORDS.get(t.shows, "")])
        item.setData(0, Qt.UserRole, ("row", t.setup))
        words, warn = TS.facts(t)
        lib = GS.load().get(t.setup)
        plays = ""
        if lib is not None and lib.effect_reach is not None:
            plays = (f" One play of its effect lasts about {lib.ends:g} s." if lib.ends is not None else
                     f" Its effect goes on {GS.PLAY_LIMIT:g} s or longer.")
        item.setToolTip(0, words + (" " + warn if warn else "") + plays)
        return item

    def touch_items(self, band):
        """A band's rows as the list has them, in order: through its folders when it has them."""
        top = self.touch_tree.topLevelItem(band)
        out = []
        for i in range(top.childCount() if top is not None else 0):
            c = top.child(i)
            if (c.data(0, Qt.UserRole) or ("",))[0] == "folder":
                out += [c.child(k) for k in range(c.childCount())]
            else:
                out.append(c)
        return out

    def _band_open(self, item, opened):
        what = item.data(0, Qt.UserRole)
        if what and what[0] == "band":
            (self._open_bands.add if opened else self._open_bands.discard)(what[1])
        elif what and what[0] == "folder":
            (self._open_folders.add if opened else self._open_folders.discard)(tuple(what[1]))

    def selected_setup(self):
        """The Setup of the list's selected row, or None."""
        items = self.touch_tree.selectedItems()
        what = items[0].data(0, Qt.UserRole) if items else None
        return what[1] if what and what[0] == "row" else None

    def _touch_selected(self):
        """A row selected: shown in the 3D view at once. The form is left as it is."""
        setup = self.selected_setup()
        self.use_graphic.setEnabled(setup is not None)
        if setup is not None:
            self.preview_setup(setup)

    def _touch_used(self, item):
        what = item.data(0, Qt.UserRole)
        if what and what[0] == "row":
            self.use_setup(what[1])

    def _use_selected(self):
        setup = self.selected_setup()
        if setup is not None:
            self.use_setup(setup)

    def use_setup(self, setup):
        """"Use this graphic" on a row of the Graphics list, or a double click: that Setup is each spot's graphic, written as a new weenie
        of the project (`patterns.from_setup`, `new_picture`), and everything follows as for a
        picked weenie - the fit, the drawings, the 3D view, the files."""
        t = self.touch_row(setup)
        self.set_graphic(PT.from_setup(setup, (t.name if t is not None else "") or ""))
