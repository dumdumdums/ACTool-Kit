"""Where a pop-up window goes: wholly inside the screen it opens on.

A window the toolkit opens beside what was clicked (the Encounters "+ Add" window,
the pickers for a weenie, the weenie-to-place search of the Landblock editor, the
flag list) was put with a plain `move(point)`. Under a box near the bottom of a
1920x1080 screen with the taskbar below, its lower part, with the button that
confirms, was past the bottom edge and out of reach.

`place(window, at)` puts it right (and `centre_on(window, panel)` puts it centred on a
panel, as every pop-up of the Encounters panel is):

* the screen is the one the point is on (`QGuiApplication.screenAt`, else the
  window's own, else the primary), and the room is its `availableGeometry()`, which
  leaves the taskbar out;
* the window is moved left or up when it would cross the right or bottom edge, and
  never past the area's own left or top;
* a window taller or wider than the room is made smaller, and a list in it (a table
  or list widget: whatever scrolls) is given the least height `SHORT` so it can
  shrink and scrolls instead, while the buttons under it keep their place: a window's
  layout gives the room that is left to its list, never to its buttons.

The frame: a title bar and borders (Windows) are outside the window's own rectangle.
Before the window is shown they are known once its native window is made
(`QWidget.create()`), and that is done first; `frame_margins` reads them from the
difference of `frameGeometry()` and `geometry()` and the window is fitted as a
frame. Where that guess is off (a window system that fills the frame in only on
showing), the window is fitted once more as soon as it has been shown, from the
frame it really has.

A window that shows or hides a part of itself while it is open ("Show every file", a line that says
what is wrong) is made with `keep_room(window)`, and the part turned with `turn(window, part, on)`: Qt
works out a window's least height without the lines its wrapped words take, so a part shown was drawn
over what is under it.

`fit` is the sums alone, on rectangles, with no screen: given the frame wanted
(its top left and size) and the room, the frame to use. `area_override` is for a
test: a QRect that stands for the screen's available area, whichever screen the
point is on. Qt's own QMenu and combo-box lists already keep themselves on screen
and are not placed here. Qt widgets only; no panel's code.
"""
import weakref

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, QSize, Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QAbstractScrollArea
from shiboken6 import isValid

SHORT = 80                   # the least height a list keeps when the window is taller than the room
area_override = None         # a QRect a test sets: the available area of every screen


def fit(want, size, area):
    """The frame to use: `size` (a QSize) as near `want` (the QPoint of its top left)
    as the QRect `area` allows. Wider or taller than the area, it is cut to it; it is
    moved left or up when it would cross the right or bottom edge, and never beyond
    the area's left or top."""
    w, h = min(size.width(), area.width()), min(size.height(), area.height())
    x = max(area.left(), min(want.x(), area.left() + area.width() - w))
    y = max(area.top(), min(want.y(), area.top() + area.height() - h))
    return QRect(x, y, w, h)


def screen_at(point):
    """The screen a global point is on, or None. A test replaces it to stand a screen with a taskbar in."""
    return QGuiApplication.screenAt(point)


def area_at(point, widget=None):
    """The available area (taskbar left out) of the screen `point` is on."""
    if area_override is not None:
        return QRect(area_override)
    screen = screen_at(point)
    if screen is None and widget is not None:
        screen = widget.screen()
    if screen is None:
        screen = QGuiApplication.primaryScreen()
    return screen.availableGeometry()


def frame_margins(window):
    """(left, top, right, bottom) the window's frame adds to its own rectangle."""
    fg, g = window.frameGeometry(), window.geometry()
    return (g.left() - fg.left(), g.top() - fg.top(), fg.right() - g.right(), fg.bottom() - g.bottom())


def _wanted_size(window):
    """The size the window would be shown at: the one it was given, else its hint."""
    size = window.size() if window.testAttribute(Qt.WA_Resized) else window.sizeHint()
    return size.expandedTo(window.minimumSizeHint())


def place(window, at, _again=True, middle=False):
    """Put `window` (a dialog, or a popup widget) with its frame's top left at the
    global point `at` when that leaves it wholly inside the screen's available area,
    else moved and cut as `fit` says. With `middle`, `at` is where the frame's centre
    is wanted instead (`centre_on`). The window is not shown. Returns the frame
    rectangle given."""
    layout = window.layout()
    if layout is not None:
        layout.activate()
    window.create()                              # the frame's size is known from here on
    left, top, right, bottom = frame_margins(window)
    extra = QSize(left + right, top + bottom)
    area = area_at(at, window)
    room = area.size() - extra                   # what the window's own rectangle may have
    size = _wanted_size(window)
    if size.height() > room.height() or size.width() > room.width():
        for lst in window.findChildren(QAbstractScrollArea):
            lst.setMinimumHeight(min(lst.minimumHeight(), SHORT))
        if layout is not None:
            layout.invalidate()
            layout.activate()
        least = window.minimumSizeHint()
        window.setMinimumSize(min(least.width(), room.width()), min(least.height(), room.height()))
        size = size.boundedTo(room)
    whole = size + extra
    want = QPoint(at.x() - whole.width() // 2, at.y() - whole.height() // 2) if middle else at
    frame = fit(want, whole, area)
    inner = frame.size() - extra
    if window.size() != inner:
        window.resize(inner)
    window.move(frame.topLeft())                  # a window's own move() is its frame's top left
    if _again:
        _fit_when_shown(window, at, middle)
    return frame


def centre_on(window, over, at=None):
    """Put `window` centred on the widget `over` (a panel), kept wholly inside the available
    area of the screen its centre is on, as `place` keeps it. With no `over`, centred on the
    global point `at` (or on that screen's available area, with no point either). The window
    is not shown. Returns the frame rectangle given."""
    if over is not None:
        middle = over.mapToGlobal(over.rect().center())
    elif at is not None:
        middle = QPoint(at)
    else:
        middle = area_at(QPoint(0, 0), window).center()
    return place(window, middle, middle=True)


def _fit_when_shown(window, at, middle=False):
    """Fit the window once more as soon as it has been shown, from the frame it really has.
    The window is held by a weak reference: nothing here keeps it alive, or runs once it is gone."""
    ref, handle = weakref.ref(window), window.windowHandle()
    if handle is None:
        return

    def again():
        w = ref()
        if w is not None and isValid(w):
            place(w, at, _again=False, middle=middle)

    def shown(visible):
        if visible:
            handle.visibleChanged.disconnect(shown)
            QTimer.singleShot(0, again)

    handle.visibleChanged.connect(shown)


def _room(window):
    """The height the window's own rectangle may have on the screen it is on."""
    _left, top, _right, bottom = frame_margins(window)
    return area_at(window.frameGeometry().center(), window).height() - top - bottom


def _shorten(window):
    """The window is taller than the screen: its lists may shrink and scroll, its buttons keep their place."""
    for lst in window.findChildren(QAbstractScrollArea):
        lst.setMinimumHeight(min(lst.minimumHeight(), SHORT))


class _Room(QObject):
    """Holds a window's least height at what its parts need at the width it has, the lines of its wrapped
    words counted, as anything in it is shown, hidden or said again."""

    def eventFilter(self, obj, event):
        if isinstance(event, QEvent) and event.type() in (QEvent.LayoutRequest, QEvent.Resize, QEvent.Show):
            self.hold(obj)
        return False

    def hold(self, window):
        layout = window.layout()
        if layout is None:
            return
        need, room = layout.totalMinimumHeightForWidth(window.width()), _room(window)
        if need > room:
            _shorten(window)
            layout.invalidate()
            need = min(layout.totalMinimumHeightForWidth(window.width()), room)
        if need > 0 and window.minimumHeight() != need:
            window.setMinimumHeight(need)             # grows the window too, when it is shorter


def keep_room(window):
    """Nothing in `window` is ever drawn over what is under it, whatever it shows or hides (`_Room`)."""
    window._room_kept = _Room(window)
    window.installEventFilter(window._room_kept)


def turn(window, part, on):
    """Show or hide `part` (a widget) of the open `window`, which grows by what the part asks for - no
    taller than its screen, and moved up where it would cross the bottom - and shrinks back by as much
    when the part is hidden again."""
    was = window.height()
    part.setVisible(on)
    layout = window.layout()
    if not window.isVisible() or layout is None:
        return
    layout.invalidate()
    layout.activate()
    kept = getattr(window, "_room_kept", None)
    if kept is not None:
        kept.hold(window)               # the least height it has now, not the one it had with the part
    if not on:
        window.resize(window.width(), was - getattr(window, "_room_added", 0))    # never under its least height
        window._room_added = 0
        return
    window.resize(window.width(), max(was, min(layout.totalHeightForWidth(window.width()), _room(window))))
    window._room_added = window.height() - was
    area, frame = area_at(window.frameGeometry().center(), window), window.frameGeometry()
    if frame.bottom() > area.bottom():
        window.move(frame.left(), max(area.top(), frame.top() - (frame.bottom() - area.bottom())))
