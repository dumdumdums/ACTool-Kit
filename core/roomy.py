"""What lets the window be made small: pages that scroll, and rows that wrap.

A panel holds things with a least size of their own - a body diagram of
48-pixel pictures, a palette grid, rows of buttons, a table - and laid out
plainly the largest of them, in any panel opened, set the smallest size the
whole window could be: wider and taller than a 1280x720 screen once a body was
shown in the Appearance editor, so the window could not be shrunk and its right and
lower edges were off the screen. A line of wrapped text laid straight into a
window does worse: the least height then follows the width, and the window can
be made wider but not taller.

Nothing here decides a size. What does not fit is scrolled to (`scrolling`,
`Pages` for tabs, `Stack` for the shell's panels), or goes on the next line
(`Flow`, `Beside`, and `WrapPages`, tabs that all show at once, the row of them wrapping), or is picked from a list
at the end of the row (`ListedTabs`); a drop-down is cut short rather than as wide as its longest line
(`narrow`). Qt's widgets only; no panel's code.
"""
import shiboken6
from PySide6.QtCore import QEvent, QPoint, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QFontMetrics, QResizeEvent
from PySide6.QtWidgets import (QApplication, QComboBox, QFrame, QHBoxLayout, QLabel, QLayout, QMenu, QScrollArea, QSizePolicy,
                               QStackedWidget, QTabWidget, QToolButton, QVBoxLayout, QWidget)


def widgets_in(lay):
    """The widgets of a layout in its order, None for an item that is not one (a stretch, a
    spacing, a layout inside), leaving no Python wrapper of its items behind.

    `lay.itemAt(i)` on a layout of Qt's own gives a wrapper that PySide keeps as long as the
    layout lives, while the item is Qt's to delete: when its widget goes, Qt deletes the item and
    the wrapper stays, pointing at freed memory. A later object made at the same address then came
    back as that wrapper: File's Save everything, `m.addAction(...)`, returned a `QWidgetItem`
    (AttributeError on `setEnabled`), and an event filter
    was handed one (`shell/frame.py`, `MouseNav`). So each item's wrapper is let go here once its
    widget is read. A layout made in Python (`Flow`, `Beside`) keeps its items' wrappers itself:
    those are left alone."""
    own = type(lay).__module__.startswith("PySide6")
    got = []
    for i in range(lay.count()):
        item = lay.itemAt(i)
        if item is None:
            got.append(None)
            continue
        got.append(item.widget())
        if own:
            shiboken6.invalidate(item)    # the item stays Qt's; only the wrapper goes
    return got


def scrolling(widget):
    """A widget in a scroll area that gives it all the room there is, and bars
    to reach the rest when there is less than it needs."""
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.NoFrame)
    area.setWidget(widget)
    return area


def keep_room(label):
    """A red line's room is kept whether it shows or not: hidden, it keeps its size, so what is under it does not move."""
    sp = label.sizePolicy()
    sp.setRetainSizeWhenHidden(True)
    label.setSizePolicy(sp)
    label.setProperty("redline", True)
    return label


def enable_row(combo, row, on):
    """Grey a drop-down's row, or open it again, leaving no Python wrapper of its item behind.

    `combo.model().item(row)` gives a wrapper of an item Qt made, which PySide keeps as long as
    the model lives while the item is Qt's to delete: when the drop-down is filled again the item
    goes and the wrapper stays, pointing at freed memory, and a later object made at that address
    comes back as it. Opening a dat fills the Appearance editor's Body drop-down again and then
    the window's Folders menu: its `sub.addAction("Add…")` returned a `QStandardItem`
    (AttributeError on `triggered`) or the suite died of a segmentation fault, about one models
    run in eight. So the wrapper is let go here, as `widgets_in` does a layout's."""
    item = combo.model().item(row)
    if item is None:
        return
    item.setEnabled(bool(on))
    shiboken6.invalidate(item)        # the item stays Qt's; only the wrapper goes


def row_enabled(combo, row):
    """Whether a drop-down's row can be picked, asked of the model: no item's wrapper is made."""
    m = combo.model()
    return bool(m.flags(m.index(row, combo.modelColumn(), combo.rootModelIndex())) & Qt.ItemIsEnabled)


def narrow(combo, letters=8):
    """A drop-down that needs room for a few letters, not for its longest
    line: shown cut short when there is less, the list itself as wide as ever.
    Returns it."""
    combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    combo.setMinimumContentsLength(letters)
    return combo


def loose(label):
    """A wrapped label that no word can widen. A QLabel that wraps words still has a
    least width of its longest word, and a Windows path is one long word
    ("C:\\Users\\…\\900007 Broken.sql"): a status line naming a file made its panel
    wider than a 600-pixel window. With a least width of its own the label
    takes the room it is given and the word is cut at its edge; the whole text is
    the tooltip's to show. Returns the label."""
    label.setMinimumWidth(LOOSE)
    return label


LOOSE = 40


class Elided(QLabel):
    """One line that no length of text can widen: cut in the middle with "…" to the room
    it has, the whole text its tooltip (`full()`). For a line that can hold a path, which
    is one long word on Windows (the shell's line under its panels)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._full = ""
        self.setMinimumWidth(LOOSE)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)

    def setText(self, text):
        self._full = text
        self.setToolTip(text)
        self._fit()

    def full(self):
        return self._full

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()

    def _fit(self):
        room = max(self.width() - 6, 0)
        super().setText(QFontMetrics(self.font()).elidedText(self._full, Qt.ElideMiddle, room)
                        if room else self._full)


class Pages(QTabWidget):
    """A tab widget whose pages scroll. Pages are added, found and shown by
    the widget given, as with a plain QTabWidget; each sits in a scroll area
    of its own, so the widest or tallest page no longer sets how small the
    tabs - and so the window - can be."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._areas = {}                  # a page -> the scroll area holding it

    def addTab(self, page, label):
        self._areas[page] = scrolling(page)
        return super().addTab(self._areas[page], label)

    def indexOf(self, page):
        return super().indexOf(self._areas.get(page, page))

    def setCurrentWidget(self, page):
        super().setCurrentWidget(self._areas.get(page, page))

    def currentWidget(self):
        area = super().currentWidget()
        return next((page for page, a in self._areas.items() if a is area), area)

    def remove_page(self, page):
        """Take a page out (its scroll area let go, the page itself kept, with no parent): a page
        lent to these tabs for a while (the window's Test levers, `shell/toolpanes.py`). Whether it
        was here."""
        area = self._areas.pop(page, None)
        if area is None:
            return False
        self.removeTab(super().indexOf(area))
        area.takeWidget()
        page.setParent(None)
        area.deleteLater()
        return True


class _ListButton(QToolButton):
    """The arrow at the end of a `ListedTabs`' row: Space, Enter and Down press it, as a click does."""

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Down):
            self.click()
            return
        super().keyPressEvent(event)


class ListedTabs(QTabWidget):
    """A plain tab widget whose row, when its names do not all fit, ends in a small arrow button that
    is always in view: it lists every tab in order, the one shown ticked, and the one picked is shown
    and scrolled into view. `tip` is the button's tip and accessible name."""

    WATCHED = (QEvent.LayoutRequest, QEvent.Resize)      # a tab or its name changed (a font or a theme too); the room

    def __init__(self, tip, parent=None):
        super().__init__(parent)
        self.list_menu = QMenu(self)
        self.list_button = _ListButton()
        self.list_button.setText("\u25be")
        self.list_button.setAutoRaise(True)
        self.list_button.setToolTip(tip)
        self.list_button.setAccessibleName(tip)
        self.list_button.setFocusPolicy(Qt.StrongFocus)
        self.list_button.clicked.connect(lambda _c=False: self.show_list())
        self.setCornerWidget(self.list_button, Qt.TopRightCorner)
        self.list_button.hide()

    def event(self, event):
        done = super().event(event)
        if isinstance(event, QEvent) and event.type() in self.WATCHED:
            self._sync_list()
        return done

    def _sync_list(self):
        """The button only while the names need more than the whole row: asked of the tab widget's own
        width, which the button does not change, so it cannot come and go by itself."""
        button = getattr(self, "list_button", None)       # an event may come before it is made
        if button is not None:
            button.setVisible(self.tabBar().sizeHint().width() > self.width())

    def _fill_list(self):
        self.list_menu.clear()
        for i in range(self.count()):
            if not self.isTabVisible(i):
                continue
            row = self.list_menu.addAction(self.tabText(i).replace("&", "&&"))
            row.setCheckable(True)
            row.setChecked(i == self.currentIndex())
            row.setEnabled(self.isTabEnabled(i))
            row.triggered.connect(lambda _c=False, page=self.widget(i): self.show_page(page))

    def show_list(self):
        """The list, under the button; the row of the tab shown is the one lit, so the arrow keys start there."""
        self._fill_list()
        at = self.list_button.mapToGlobal(QPoint(0, self.list_button.height()))
        self.list_menu.popup(at)
        shown = next((a for a in self.list_menu.actions() if a.isChecked()), None)
        if shown is not None:
            self.list_menu.setActiveAction(shown)

    def show_page(self, page):
        """Show the tab and scroll its name into view, also where it was the one shown and the row had
        been scrolled away from it: Qt scrolls to the current tab only when it changes or the row is laid
        out again, so the row is laid out again."""
        self.setCurrentWidget(page)
        bar = self.tabBar()
        QApplication.sendEvent(bar, QResizeEvent(bar.size(), QSize()))


class WrapPages(QWidget):
    """Tabs that are all in view at once. A QTabWidget that has more tabs than room
    puts scroll arrows on its row and hides the rest; here each tab is a button on a `Flow` row that goes on
    to a second line, so at the pane's ordinary width no tab is off the end or cut
    short. The pane's least width stays as small as a tab widget's (`LOOSE`): only a
    pane squeezed narrower than its widest tab cuts that word, whole in its tooltip. Pages are added, found and shown by the widget given,
    each in a scroll area of its own, as `Pages` does, and the same calls answer:
    `addTab`, `indexOf`, `setCurrentWidget`, `currentWidget`, `currentIndex`,
    `setCurrentIndex`, `count`, `widget`, `tabText`, `setTabText` and `currentChanged`."""

    currentChanged = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pages, self._buttons, self._areas = [], [], {}
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        self._row = QWidget()
        self._flow = Flow(self._row, gap=2)
        lay.addWidget(self._row)
        self._stack = QStackedWidget()
        lay.addWidget(self._stack, 1)
        self._now = -1

    def addTab(self, page, label):
        area = scrolling(page)
        self._areas[page] = area
        self._pages.append(page)
        self._stack.addWidget(area)
        button = QToolButton()
        button.setText(label)
        button.setCheckable(True)
        button.setToolButtonStyle(Qt.ToolButtonTextOnly)
        button.setToolTip(label)
        button.setMinimumWidth(LOOSE)       # a pane squeezed past its tabs cuts the word, as the rest give way; its
                                            # least width is not the widest tab's (tab widgets stay shrinkable)
        index = len(self._buttons)
        button.clicked.connect(lambda _=False, i=index: self.setCurrentIndex(i))
        self._buttons.append(button)
        self._flow.addWidget(button)
        if self._now < 0:
            self.setCurrentIndex(0)
        return index

    def count(self):
        return len(self._pages)

    def indexOf(self, page):
        try:
            return self._pages.index(page)
        except ValueError:
            return -1

    def widget(self, index):
        if 0 <= index < len(self._pages):
            return self._pages[index]
        return None

    def currentIndex(self):
        return self._now

    def currentWidget(self):
        return self.widget(self._now)

    def setCurrentIndex(self, index):
        if not 0 <= index < len(self._pages):
            return
        for n, button in enumerate(self._buttons):
            button.setChecked(n == index)          # a click on the shown tab leaves it shown
        if index == self._now:
            return
        self._now = index
        self._stack.setCurrentWidget(self._areas[self._pages[index]])
        self.currentChanged.emit(index)

    def setCurrentWidget(self, page):
        index = self.indexOf(page)
        self.setCurrentIndex(index)

    def tabText(self, index):
        return self._buttons[index].text() if 0 <= index < len(self._buttons) else ""

    def setTabText(self, index, text):
        if 0 <= index < len(self._buttons):
            self._buttons[index].setText(text)
            self._flow.invalidate()

    def remove_page(self, page):
        """Take a page out, as `Pages.remove_page` does: its button and scroll area let go, the
        page kept with no parent; the page shown before it stays shown, else the first. Whether
        it was here."""
        index = self.indexOf(page)
        if index < 0:
            return False
        shown = self.currentWidget()
        self._pages.pop(index)
        button = self._buttons.pop(index)
        self._flow.removeWidget(button)
        button.deleteLater()
        for n, b in enumerate(self._buttons):
            b.clicked.disconnect()
            b.clicked.connect(lambda _=False, i=n: self.setCurrentIndex(i))
        area = self._areas.pop(page)
        self._stack.removeWidget(area)
        area.takeWidget()
        page.setParent(None)
        area.deleteLater()
        self._now = -1
        if self._pages:
            self.setCurrentIndex(self.indexOf(shown) if shown is not page else 0)
        return True

    def heading_row(self):
        """The row holding its headings' buttons, for a page that styles them (the landblock
        tab's underlined words, `panels/placement/tabside.py`)."""
        return self._row


class Stack(QStackedWidget):
    """A stack of pages, each in a scroll area of its own, added and found by
    the page itself: a page that is not showing no longer sets how small the
    window can be, and one that is showing scrolls when the window is smaller
    than it needs."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pages = []                  # the pages, by their place in the stack

    def addWidget(self, page):
        self._pages.append(page)
        return super().addWidget(scrolling(page))

    def widget(self, index):
        return self._pages[index] if 0 <= index < len(self._pages) else None

    def currentWidget(self):
        return self.widget(self.currentIndex())

    def indexOf(self, page):
        return self._pages.index(page) if page in self._pages else -1

    def setCurrentWidget(self, page):
        self.setCurrentIndex(self.indexOf(page))

    def remove_page(self, page):
        """Take a page out, with its scroll area: the pages after it move down one place.
        Returns where it was, or -1."""
        i = self.indexOf(page)
        if i < 0:
            return -1
        area = QStackedWidget.widget(self, i)
        self.removeWidget(area)
        self._pages.pop(i)
        area.deleteLater()
        return i


class Beside(QLayout):
    """A line of wrapped words with a button at its right end, or under it when the room is
    narrow: the line takes the width it is given and is as tall as its words need there
    (`heightForWidth`), never as a `Flow` would give it, at the label's own size hint. That
    hint is a narrow column for wrapped text, and the NPC Builder's line over its tabs ("Making
    an NPC for a new quest in Encounters' Quest builder ...") was laid out 60 pixels wide and
    250 tall on Windows, the whole panel pushed down under it.

    The button goes beside the words while they keep at least half the width, else under
    them. Its least size is the widest of the two, as `Flow`'s is; the words (a label made
    `loose`) can be cut narrower than that."""

    def __init__(self, parent, words, button, gap=4):
        super().__init__(parent)
        self._words, self._button, self._gap = words, button, gap
        self.setContentsMargins(0, 0, 0, 0)
        self.addWidget(words)
        self.addWidget(button)

    def addItem(self, item):
        pass                     # the two widgets are `addWidget`ed above and kept here

    def count(self):
        return 0

    def itemAt(self, i):
        return None

    def takeAt(self, i):
        return None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return self._words.wordWrap()

    def _plan(self, width):
        """(beside, the words' width, their height, the button's size) at `width`."""
        bs = self._button.sizeHint()
        room = width - bs.width() - self._gap
        beside = room * 2 >= width
        w = max(room if beside else width, 1)
        return beside, w, self._words.heightForWidth(w), bs

    def heightForWidth(self, width):
        beside, _w, h, bs = self._plan(width)
        return max(h, bs.height()) if beside else h + self._gap + bs.height()

    def setGeometry(self, rect):
        super().setGeometry(rect)
        beside, w, h, bs = self._plan(rect.width())
        self._words.setGeometry(QRect(rect.x(), rect.y(), w, h))
        if beside:
            self._button.setGeometry(QRect(rect.right() + 1 - bs.width(), rect.y(), bs.width(), bs.height()))
        else:
            self._button.setGeometry(QRect(rect.x(), rect.y() + h + self._gap, min(bs.width(), rect.width()),
                                           bs.height()))

    def minimumSize(self):
        return QSize(max(self._words.minimumSizeHint().width(), self._button.minimumSizeHint().width()),
                     self._button.minimumSizeHint().height())

    def sizeHint(self):
        return self.minimumSize()


class Flow(QLayout):
    """Widgets in a row that goes on to the next line when the row is full.

    A widget added with `add_shrinking` gives way instead of wrapping: where the
    rest of the line has less room than it asks for but at least its least
    width, it takes what is left of the line (it is the widget's own business to
    show itself cut short, its whole text in its tooltip). On Windows the
    same words are about twice as wide, and a weenie's name on the placement
    map's row was what pushed the row onto a second line.

    A widget whose size policy has `setRetainSizeWhenHidden(True)` keeps its place in the
    row while hidden, so what follows it does not jump left."""

    def __init__(self, parent=None, gap=6):
        super().__init__(parent)
        self._items, self._gap = [], gap
        self._shrinking = []               # widgets that give way rather than wrap
        self._filling = []                 # widgets that take what is left of their line
        self._right = []                   # widgets that sit at the right end of their line
        self.setContentsMargins(0, 0, 0, 0)

    def add_shrinking(self, widget):
        """Add a widget that takes what is left of a line rather than wrapping."""
        self._shrinking.append(widget)
        self.addWidget(widget)

    def add_filling(self, widget):
        """Add a widget that is made as wide as the rest of its line leaves it (a name box
        beside a label and a button); where the line wraps, it fills the line it is on."""
        self._filling.append(widget)
        self.addWidget(widget)

    def add_right(self, widget):
        """Add a widget that sits at the right end of its line, with those added so after it (a window's
        buttons: `wrapping_row`)."""
        self._right.append(widget)
        self.addWidget(widget)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._place(QRect(0, 0, width, 0), False)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._place(rect, True)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        """Room for its widest widget: everything else can wrap."""
        size = QSize(0, 0)
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        return size

    def _place(self, rect, move):
        """Lay the widgets out in `rect`, moving them if asked; the height used. A line is
        collected before it is placed: a widget that gives way and does not fit first takes
        the room it asks for from the widgets that give way before it on the line, down to
        their least, and only then takes what is left."""
        x, y = rect.x(), rect.y()
        line = 0
        row = []                                  # [item, widget, kept, width, height, least]

        def flush():
            at = rect.x()
            spare = rect.width() - (sum(e[3] for e in row) + self._gap * (len(row) - 1)) if row else 0
            for e in row:
                if spare > 0 and e[1] in self._filling:
                    e[3] += spare
                    spare = 0
                    break
            for item, widget, kept, w, h, _least in row:
                if spare > 0 and widget in self._right:
                    at += spare
                    spare = 0
                if move and not kept:
                    item.setGeometry(QRect(QPoint(at, y), QSize(w, h)))
                at += w + self._gap

        for item in self._items:
            widget = item.widget()
            kept = False
            if widget is not None and widget.isHidden():
                if not widget.sizePolicy().retainSizeWhenHidden():
                    continue
                kept = True                           # hidden, but its place stays: what follows does not jump
            hint = item.sizeHint()
            least = item.minimumSize().width()
            if hint.width() > rect.width():           # wider than the row: cut short, on a line of its own
                hint = QSize(max(rect.width(), least), hint.height())
            if row and x + hint.width() > rect.right() + 1:
                left = rect.right() + 1 - x
                spare = sum(e[3] - e[5] for e in row if e[1] in self._shrinking)
                # a widget that gives way needs only its least; any other needs all it asks for
                if left + spare >= (least if widget in self._shrinking else hint.width()):
                    need = hint.width() - left
                    for e in row:
                        if need <= 0:
                            break
                        if e[1] in self._shrinking:
                            take = min(need, e[3] - e[5])
                            e[3] -= take
                            need -= take
                            left += take
                            x -= take
                    hint = QSize(min(hint.width(), left), hint.height())
                else:
                    flush()
                    x, y, line, row = rect.x(), y + line + self._gap, 0, []
            row.append([item, widget, kept, hint.width(), hint.height(), least])
            x += hint.width() + self._gap
            line = max(line, hint.height())
        flush()
        return y + line - rect.y()


def button_row(*buttons, left=(), beside=None):
    """A window's last row, a layout: `buttons` at the right in the order given. One order in every window: the action (or actions) first, Cancel (or Close) last. `left` are buttons that
    act on what is listed and stand at the left; `beside` is a line of words that takes the room before
    the buttons (why Create is greyed). Nothing here makes a button the default: the window does. A row Qt
    makes (`QDialogButtonBox`, a question's) has the same order from `core.theme.PlainButtonsStyle`."""
    row = QHBoxLayout()
    for b in left:
        row.addWidget(b)
    if beside is not None:
        row.addWidget(beside, 1)
    else:
        row.addStretch(1)
    for b in buttons:
        row.addWidget(b)
    return row


def wrapping_row(*buttons, left=()):
    """`button_row` for a window that may be narrower than its buttons: a widget whose buttons go on to the
    next line when the row is full, still at the right (`Flow.add_right`)."""
    row = QWidget()
    flow = Flow(row)
    for b in left:
        flow.addWidget(b)
    for b in buttons:
        flow.add_right(b)
    return row


def one_line(row):
    """How wide a `wrapping_row` has to be for all of it to stand on one line. A window that opens at a
    count of letters asks this too: on Windows the buttons' words are wider for the same letters, and
    Close stood alone on a second line (`tests/test_dialogs.py`, his run of Dec 22)."""
    flow = row.layout()
    wide = [flow.itemAt(k).sizeHint().width() for k in range(flow.count())]
    return sum(wide) + flow._gap * (len(wide) - 1)


class WrapRows:
    """A table's rows made two lines high where one column's text does not fit.

    Rows
    keep a fixed height - every row sized by its content is a trap this project has
    been in - and only the rows whose text overflows the column are given a second
    line: the texts are measured once, when the rows or the column's width change
    (`refresh`, and a moment after the column is dragged), never while painting. A
    text that needs no measuring - too short to overflow whatever its letters - is
    passed over, so a table of ordinary names costs one length test a row.

    `texts()` gives the column's text for every row of the view, in the view's order,
    in one go (asking the model row by row was most of the time: 0.29s for 50,000
    rows against 0.03s; container). The view must wrap words (`setWordWrap(True)`).
    """
    PAD = 12                    # a cell's margins, left and right together

    def __init__(self, view, column, texts, height):
        self.view, self.column, self.texts, self.height = view, column, texts, height
        self.tall = set()
        self._timer = QTimer(view)
        self._timer.setSingleShot(True)
        self._timer.setInterval(120)
        self._timer.timeout.connect(self.refresh)
        view.horizontalHeader().sectionResized.connect(self._resized)

    def _resized(self, section, _old, _new):
        if section == self.column:
            self._timer.start()

    def overflowing(self):
        """The view's rows whose text is wider than the column."""
        fm = self.view.fontMetrics()
        room = self.view.columnWidth(self.column) - self.PAD
        widest = max(fm.horizontalAdvance("W"), 1)
        out = set()
        for row, text in enumerate(self.texts()):
            if text and len(text) * widest > room and fm.horizontalAdvance(text) > room:
                out.add(row)
        return out

    def refresh(self):
        """Measure again and set the heights: after the rows change or are sorted
        or filtered (a model reset puts every row back to one line by itself)."""
        want = self.overflowing()
        view, tall = self.view, 2 * self.height - 4
        if self.tall:
            # a row keeps its height when a filter takes rows out around it, so which
            # rows are tall now is read from the view, not from their old numbers
            for row in range(view.model().rowCount()):
                if row not in want and view.rowHeight(row) != self.height:
                    view.setRowHeight(row, self.height)
        for row in want:
            if view.rowHeight(row) != tall:
                view.setRowHeight(row, tall)
        self.tall = want
