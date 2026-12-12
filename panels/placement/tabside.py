"""A landblock tab's right pane (step 5 of the window's rebuild, piece 1; his "B", Nov 30, and
the canvas board "Landblock-open"): four headings in place of the Landblock editor's seven -
**Weenies** (with "How a weenie is placed" over Base ACE, Project and Templates),
**To place**, **Traps** (piece 2: the editor's Traps tab as it is, its checks in the bottom dock's
Problems) and **Inspector**.

**The cleaner pane**: the headings are one row of plain words, the one shown underlined
in the frame's tab line (`WordPages`, the frame's colours, Night and Light), and the weenie lists'
row under Weenies the same. "Not on the map" is no heading on a landblock tab: the editor's page is kept aside with Checks, and its rows are notes in the
bottom dock's Problems (`lbtab.off_map_problems`). A generator's weenie tab keeps it as a heading
(`gentab.py`: its Problems are the weenie tab's, another panel's), passed in `headings`.

`TabSide` answers what the editor's code asks of its right pane (`WrapPages`' calls: `addTab`,
`indexOf`, `setCurrentWidget`, `currentWidget`, `currentIndex`, `setCurrentIndex`, `count`,
`widget`, `tabText`, `setTabText`, `currentChanged`), so the editor's pages are added to it as
they are to the panel's: a weenie list goes under Weenies, a heading of its own goes on the outer
row, and the pages the tab moves elsewhere - Checks (its
Problems) - are kept, built and never shown. `currentWidget` is the weenie
list shown while Weenies is the heading shown, so the editor's own tests of which list is shown
(`_page_shown`, "How a weenie is placed") read the same.
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QSplitter, QVBoxLayout, QWidget

from core import theme
from core.roomy import WrapPages

WEENIES, TO_PLACE, NOT_ON_MAP, TRAPS, INSPECTOR = "Weenies", "To place", "Not on the map", "Traps", "Inspector"
# a landblock tab's outer headings, in order (the editor adds Traps after To place, the tab Inspector last)
HEADINGS = (WEENIES, TO_PLACE, TRAPS, INSPECTOR)
# the editor's labels for the weenie lists, under Weenies (`common.BASE_TAB` and its neighbours);
# "Templates" is the mock-up's shorter word
INNER_WORDS = {"Base ACE weenies": "Base ACE", "Project weenies": "Project", "Template weenies": "Templates"}
HOW_SPLIT = (260, 420)      # "How a weenie is placed" over the lists, as the Weenies tab's top third
WORDS_SIZE = 0.92           # the headings' words against the pane's (the mock-up's 12 to 13)
# a heading's words: muted, the one shown underlined (`core.theme.words_sheet`, shared with a weenie tab's
# Inspector and References)
WORDS_SHEET, words_sheet = theme.WORDS_SHEET, theme.words_sheet


class WordPages(WrapPages):
    """A `WrapPages` whose headings are plain words, the one shown underlined (`words_sheet`)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.heading_row().setStyleSheet(words_sheet())
        theme.listen(self.restyle)

    def addTab(self, page, label):
        index = super().addTab(page, label)
        button = self._buttons[index]            # the mock-up's headings are a size under the pane's words
        f = button.font()
        f.setPointSizeF(f.pointSizeF() * WORDS_SIZE)
        button.setFont(f)
        return index

    def restyle(self):
        self.heading_row().setStyleSheet(words_sheet())


class TabSide(QWidget):
    currentChanged = Signal(int)

    def __init__(self, parent=None, headings=HEADINGS):
        super().__init__(parent)
        self.headings = tuple(headings)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.outer = WordPages()
        self.inner = WordPages()
        self.weenies = QSplitter(Qt.Vertical)        # "How a weenie is placed" over the lists
        self.weenies.setChildrenCollapsible(False)
        self.weenies.addWidget(self.inner)
        self.outer.addTab(self.weenies, WEENIES)
        lay.addWidget(self.outer, 1)
        self.kept = QWidget()                          # the pages built and not shown here
        self.kept.hide()
        self._all = []                                 # every page added, in order: (page, where)
        self.outer.currentChanged.connect(lambda *_a: self._changed())
        self.inner.currentChanged.connect(lambda *_a: self._changed())

    def _changed(self):
        self.currentChanged.emit(self.currentIndex())

    # ---- what the editor adds ------------------------------------------------------
    def addTab(self, page, label):
        if label in INNER_WORDS:
            self.inner.addTab(page, INNER_WORDS[label])
            self._all.append((page, self.inner))
        elif any(str(label).startswith(h) for h in self.headings[1:]):
            # the editor adds To place and Traps in this order, and the tab Inspector last
            self.outer.addTab(page, label)
            self._all.append((page, self.outer))
        else:                                          # Checks, Not on the map: kept, not shown here
            page.setParent(self.kept)
            self._all.append((page, None))
        return len(self._all) - 1

    def set_how(self, box):
        """"How a weenie is placed" over the weenie lists, once."""
        self.weenies.insertWidget(0, box)
        box.show()
        self.weenies.setSizes(list(HOW_SPLIT))

    # ---- WrapPages' answers ----------------------------------------------------------
    def _where(self, page):
        return next((w for p, w in self._all if p is page), None)

    def count(self):
        return len(self._all)

    def widget(self, index):
        return self._all[index][0] if 0 <= index < len(self._all) else None

    def indexOf(self, page):
        return next((i for i, (p, _w) in enumerate(self._all) if p is page), -1)

    def currentWidget(self):
        if self.outer.currentWidget() is self.weenies:
            return self.inner.currentWidget()
        return self.outer.currentWidget()

    def currentIndex(self):
        return self.indexOf(self.currentWidget())

    def setCurrentIndex(self, index):
        page = self.widget(index)
        if page is not None:
            self.setCurrentWidget(page)

    def setCurrentWidget(self, page):
        where = self._where(page)
        if where is self.inner:
            self.inner.setCurrentWidget(page)
            self.outer.setCurrentWidget(self.weenies)
        elif where is self.outer:
            self.outer.setCurrentWidget(page)
        # a page kept aside (Checks) is not shown here: nothing changes

    def tabText(self, index):
        page = self.widget(index)
        where = self._where(page)
        return where.tabText(where.indexOf(page)) if where is not None else ""

    def setTabText(self, index, text):
        page = self.widget(index)
        where = self._where(page)
        if where is not None:
            where.setTabText(where.indexOf(page), text)

    def heading_shown(self):
        """The outer heading shown: "Weenies", "To place", "Traps" or "Inspector" (or a heading
        passed in, "Not on the map" on a generator's tab)."""
        return self.outer.tabText(self.outer.currentIndex()).split(" (")[0]

    def show_heading(self, heading):
        for i in range(self.outer.count()):
            if self.outer.tabText(i).split(" (")[0] == heading:
                self.outer.setCurrentIndex(i)
                return True
        return False
