"""The NPC Builder's shared words and sizes, and the small widgets and helpers its
parts use: the column that scrolls down only, the grip, and
turning names into words. Moved from view.py as they were.
"""
import re
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QFrame, QPushButton, QScrollArea

K = "panel.npcs."
NO_DAT = "Set the client's portal dat in Folders ▸ Client portal dat: races and faces are read from it."
READING = "Reading character creation from the dat…"
GIVE_NAME = "Give the NPC a name, over the 3D view."
# the SQL tab, typed into. The words
# of the rules he approved are his; the rest
SQL_HINT = ("This is what Save writes. Type here: a name, class name, level, the ticks, the look, the "
            "clothes and what it does are read back into the other tabs; anything else is kept as typed.")
SQL_ON = "read into the other tabs; not saved"
SQL_NOT_READ = "Not read as a weenie"
FROM_PICKS = "From the picks"
# K25: the look file an NPC's SQL points at, read back into the split and plating
LOOK_FILE_READ = ("Its look file, {file}, is read back into the Colours and Plating steps: Save writes that "
                  "same file again.")
KEPT = "Kept as typed: {what} - no pick on the other tabs shows {them}."
REPLACED = "Your typed {what} {was} replaced by {source}."
WCID_TYPED = "The WCID is chosen at Save, or typed in the WCID box beside the name; typed here it is not used."
# the WCID box beside the name
WCID_CAPTION = "WCID"
WCID_HINT = "next free"
WCID_TIP_NEW = ("The WCID Save writes it under: {now}. Type another to use it instead (warned of, never refused); "
                "clear the box for the next free one.")
WCID_TIP_SAVED = ("Its WCID: {now}. Type another and press Enter to renumber the saved NPC: the Rename… window, as "
                  "the Explorer's, lists what changes - its file's name, its .es copy and every reference.")
WCID_NOT_NUMBER = "Not changed: a WCID has to be a positive whole number."
WCID_NOT_RENAMED = "WCID left at {wcid}: {why}"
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
SAVE_NPC, SAVE_NEW = "Save", "Save as…"    # File's rows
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
