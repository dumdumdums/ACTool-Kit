"""The NPC Builder's shared words and sizes, and the small widgets and helpers its
parts use: the column that scrolls down only, the two panes, the grip, and
turning names into words. Moved from view.py as they were.
"""
import re
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QFrame, QPushButton, QScrollArea, QSplitter
from core import settings

K = "panel.npcs."
NO_DAT = "Set the client's portal dat in Folders ▸ Client portal dat: races and faces are read from it."
READING = "Reading character creation from the dat…"
GIVE_NAME = "Give the NPC a name, over the 3D view."
# the SQL tab, typed into. The words
# of the rules he approved are his; the rest
SQL_HINT = ("This is what Save NPC writes. Type here: a name, class name, level, the ticks, the look, the "
            "clothes and what it does are read back into the other tabs; anything else is kept as typed.")
SQL_ON = "read into the other tabs; not saved"
SQL_NOT_READ = "Not read as a weenie"
SQL_READ_ONLY = "Read-only while {label} is open for editing on the Actions tab."
FROM_PICKS = "From the picks"
KEPT = "Kept as typed: {what} - no pick on the other tabs shows {them}."
REPLACED = "Your typed {what} {was} replaced by {source}."
WCID_TYPED = "The WCID is chosen at Save; typed here it is not used."
WIELD_TYPED = "These Wield rows are kept as typed beside the split colours: in game the clothes hide the split."
FIXED_TYPED = "{what} {is_} the same on every NPC the builder makes: typed here, not used."
LOOK_TYPED = "{what} {comes} from the look file: change it on the Colours or Plating tab."
STATS_EDITED = "edited in the SQL tab"
RACE_TYPED = "{what} typed: now {now}. As picking {them} on the Look tab does, this was set again: {reset}."
RANDOM_TYPED = "Typed away, so now a Random feature on spawn: {what}."
SWATCH = 30                       # a colour button's side, in pixels
STRIP_CELL = 48                   # an eye, nose or mouth picture's cell
HEAD_CELL = 64                    # a hair style's 3D thumbnail
# rows of a face grid shown, the rest scrolling inside the grid: the eyes and nose, half
# the page wide each, three; the head and the mouth across the page, two (measured at
# 1100x760: the whole Face step then shows without scrolling)
HEAD_ROWS, STRIP_ROWS, MOUTH_ROWS = 2, 3, 2
RACE_PIC = 56                     # the picture on a race's button: its side
FACE_BAR = 9                      # the bars that divide the Face step's frames, which drag
SQL_TAB = "SQL"          # was "Save"; its saves are rows of File
SAVE_NPC, SAVE_NEW, PUT_NPC = "Save NPC", "Save as a new NPC", "Put NPC on server"    # File's rows
LOOK_TAB, CLOTHES_TAB = "Look", "Clothes"   # "Look" for every race, the steps differing
STEP_MARGIN = 8                   # a step's frame's sides: as a tab page's margins were
GRIP = 9                          # the grip under the face's frames: its height
RANDOM = "Random feature on spawn"   #, for a part left to the server
ASK_MS = 120                      # clicks closer together than this ask for pictures once


class _DownOnly(QScrollArea):
    """A scroll area that scrolls down only: as wide as what it holds needs, and as
    short as one line, so a long form over the 3D view never holds the window tall."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

    def minimumSizeHint(self):
        w = self.widget()
        need = w.minimumSizeHint().width() if w is not None else 0
        return QSize(need + self.verticalScrollBar().sizeHint().width(), self.fontMetrics().height() * 2)

    def sizeHint(self):
        """As tall as what it holds is at the width it has, so it asks for no more."""
        w = self.widget()
        if w is None:
            return super().sizeHint()
        hint = w.sizeHint()
        if w.layout() is not None and w.layout().hasHeightForWidth() and self.width() > 0:
            return QSize(hint.width(), w.layout().totalHeightForWidth(self.width()))
        return hint

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if event.oldSize().width() != event.size().width():
            self.updateGeometry()


class _Panes(QSplitter):
    """The 3D view's column and the tabs' side by side, the bar between them dragged and
    kept with the settings; in a window too narrow for both, one over the other, the view
    on top (that arrangement is not kept). Its least width is one column's and its least
    height side by side's, so the panel is never larger than when they could only lie side
    by side; stacked, it asks for the height of both (`heightForWidth`), which the shell's
    panel scrolls to."""

    def __init__(self, parent, key):
        super().__init__(Qt.Horizontal, parent)
        self.key = key
        self.side = None              # the columns' widths side by side, kept while stacked
        policy = self.sizePolicy()
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)
        self.splitterMoved.connect(self._moved)

    def _columns(self):
        return self.widget(0).minimumSizeHint(), self.widget(1).minimumSizeHint()

    def side_width(self):
        """The width both columns need side by side."""
        left, right = self._columns()
        return left.width() + right.width() + self.handleWidth()

    def minimumSizeHint(self):
        if self.count() < 2:
            return super().minimumSizeHint()
        left, right = self._columns()
        return QSize(max(left.width(), right.width()), max(left.height(), right.height()))

    def heightForWidth(self, width):
        left, right = self._columns()
        if width >= self.side_width():
            return max(left.height(), right.height())
        return left.height() + right.height() + self.handleWidth()

    def resizeEvent(self, event):
        stack = self.count() == 2 and self.width() < self.side_width()
        want = Qt.Vertical if stack else Qt.Horizontal
        if self.orientation() != want:
            if stack:
                self.setOrientation(Qt.Vertical)
                left, _right = self._columns()
                h = max(self.height(), 1)
                top = max(left.height(), h * 2 // 5)
                self.setSizes([top, max(1, h - top)])
            else:
                self.setOrientation(Qt.Horizontal)
                if self.side:
                    self.setSizes(self.side)
            self.updateGeometry()
        super().resizeEvent(event)
        if not stack and self.count() == 2:
            self.side = self.sizes()

    def _moved(self, *_a):
        if self.orientation() == Qt.Horizontal:
            self.side = self.sizes()
            settings.keep_splitter(self, self.key)


class _Grip(QFrame):
    """A bar to drag up or down: says how far as it is dragged, and when let go."""
    dragged = Signal(int)
    let_go = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(GRIP)
        self.setCursor(Qt.SizeVerCursor)
        self.setObjectName("faceGrip")
        self.setStyleSheet("QFrame#faceGrip { background: palette(mid); margin: 3px 24px; border-radius: 1px; }")
        self._from = None

    def mousePressEvent(self, event):
        self._from = event.globalPosition().y()

    def mouseMoveEvent(self, event):
        if self._from is not None:
            y = event.globalPosition().y()
            dy = int(y - self._from)
            if dy:
                self._from = y
                self.dragged.emit(dy)

    def mouseReleaseEvent(self, event):
        if self._from is not None:
            self._from = None
            self.let_go.emit()


def _words(name):
    """An enum's name in words: GearKnight -> Gear Knight."""
    import re
    return " ".join(re.findall(r"[A-Z][a-z]*|[a-z]+|\d+", name or "")) or name


def _template_words(race, template):
    name = next((n for t, n, _c in race.get("templates") or () if t == template), None)
    return f"{_words(name)} ({template})" if name else f"Colour {template}"


def _clear(layout):
    """Take every widget out of a layout and let it go."""
    while layout.count():
        item = layout.takeAt(0)
        w = item.widget() if item is not None else None
        if w is not None:
            w.hide()
            w.deleteLater()


def _swatch(parent, rgb, tip):
    b = QPushButton(parent)
    b.setCheckable(True)
    b.setFixedSize(SWATCH, SWATCH)
    r, g, bl = rgb or (128, 128, 128)
    b.setStyleSheet(f"QPushButton {{ background: rgb({r},{g},{bl}); border: 1px solid #555; }}"
                    f"QPushButton:checked {{ border: 3px solid palette(highlight); }}")
    b.setToolTip(tip)
    return b


def _no_time(text):
    """SQL with its last_Modified taken out: two writes a second apart compare the same."""
    return re.sub(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d", "", text)


def _listed(words):
    """"a", "a and b", "a, b and c"."""
    words = list(words)
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]
