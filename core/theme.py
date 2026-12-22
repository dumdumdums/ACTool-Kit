"""Light and dark themes.

In `core` rather than `shell` because a panel may want to know which theme is active
when it paints something itself - a palette swatch, an icon grid - and a panel may
not import the shell.

Built on QPalette over the Fusion style rather than a stylesheet. Fusion honours a
palette consistently across platforms, while the native Windows style ignores much
of it, which is exactly where a hand-written stylesheet ends up leaking light
backgrounds through combo popups and headers.

**Night's few stylesheet rules are on each window, never on the application**. While the application has any stylesheet, Qt gives every
widget the stylesheet style, and every reparenting - `addWidget`, `addTab`, `setWidget`, a widget made
with a parent - sends the whole subtree moved a StyleChange and re-asks the style of each (QWidget's
`inheritStyle`, which runs whenever `qApp->styleSheet()` is not empty). A tab built bottom-up, each
container filled and then put in the next, paid it once a level: a weenie tab's open in Night had 6,468
StyleChange events and 121,000 calls of the style's Python `styleHint`, against 81 events in Light, and
took 1.09 s against 0.41 s (the container, measured with `tools/time the toolkit.py --only preview`).
A widget built with no parent and no stylesheet above it pays nothing, so the rules go on every window
of the program instead (`_put_sheet`): the main window and every other window with no parent (a
popped-out panel, a question box made with no parent), each given them as Qt makes its native window
(`QEvent.WinIdChange`, which comes before the window is first polished and sized, so its first look and
size are Night's: `_NewWindows`), and each window already made given them, or freed of them, at every
`apply`. A tab made off-window and put in once then pays one StyleChange a widget. A widget inside a
window reads the same rules from its window as it did from the application, so nothing is drawn
differently; the one difference is a widget that is never in a window (a grab of a widget never shown),
which is drawn without them. `tests/test_theme.py` checks the windows' rules and holds a weenie tab's
open under a ceiling of StyleChange events in Night.
"""
import weakref

from PySide6.QtCore import QEvent, QObject, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPalette, QPen
from PySide6.QtWidgets import QDialogButtonBox, QProxyStyle, QStyle, QWidget

from . import settings

SYSTEM, LIGHT, DARK = "system", "light", "dark"
THEMES = (SYSTEM, LIGHT, DARK)
LABELS = {SYSTEM: "Follow system", LIGHT: "Light", DARK: "Night"}
_KEY = "ui.theme"

# The one grey for text that is present but not editable - a read-only cell,
# a row already spoken for. Mid enough to read on either background.
DIM = "#8b95a3"

# One place for the dark colours, so nothing drifts between widgets. Night is a dark
# purple. Night has its own dim; `DIM` stays for the Light theme and for
# panels that paint it directly.
_D = {
    "window": "#171026", "base": "#0f0a18", "alt": "#140e20",
    "text": "#e4def0", "dim": "#9b90ad", "button": "#241a38",
    "highlight": "#4f2f8f", "highlight_text": "#ffffff",
    "tooltip_bg": "#2b2140", "link": "#b79bff", "border": "#2a1f40",
    "highlight_off": "#2a2140",
    # the frame's own (`frame_colours`): from the drawings "Frame-first" and "Night purple"
    "accent": "#6541c2",          # Save, filled
    "tab_line": "#7d63c6",        # the line under the tab shown
    "lit": "#3b2a6b",             # the icon bar's button shown
    "faint": "#6a5c85",           # a greyed button's words on the frame
    "edge": "#332650",            # the border of a pane's small buttons
    "box": "#9b90ad",             # the outline of a tick box, ticked or not (`PlainButtonsStyle`)
}
# The frame's colours in Light: the same parts as Night's, derived from
# Fusion's light palette - cards the window grey, the gaps between them a shade darker, the
# same purple accent - each pair checked with `contrast` in tests/test_frame.py.
_L = {
    "gap": "#d6d2de", "card": "#efefef", "border": "#bfb7cc", "text": "#000000",
    "dim": "#5f5870", "accent": "#6541c2", "accent_text": "#ffffff", "tab_line": "#6541c2",
    "lit": "#d8cdf3", "faint": "#7a7389", "edge": "#bfb7cc", "picked": "#308cc6", "picked_text": "#ffffff",
    # a pane's heading bar: Night's drawing has #3a2a78 under a #7b5cf0 line with white words;
    # Light takes the same accent: a pale tint of it, the accent as the line, the text colour
    "head": "#ddd2f6", "head_line": "#6541c2", "head_text": "#1d1633",
}


def _luminance(c):
    """WCAG relative luminance of a QColor."""
    def lin(v):
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * lin(c.redF()) + 0.7152 * lin(c.greenF()) + 0.0722 * lin(c.blueF())


def contrast(a, b):
    """WCAG contrast ratio of two QColors, 1 to 21."""
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


MIN_CONTRAST = 4.5


def secondary_colour(palette):
    """A grey for a short line of explanation under a box, from the palette in use: the
    text colour moved toward the window colour as far as it goes while it still reads
    against the window (4.5:1). Light and Night both set a palette, so it follows. The
    Encounters pop-up menu has its own copy of this (`panels/encounters/popups.py`:
    a panel's code cannot be imported here)."""
    text, window = palette.color(QPalette.Text), palette.color(QPalette.Window)
    best = QColor(text)
    for step in range(1, 21):
        t = step * 0.05
        c = QColor.fromRgbF(*(text.getRgbF()[i] * (1 - t) + window.getRgbF()[i] * t for i in range(3)))
        if contrast(c, window) < MIN_CONTRAST:
            break
        best = c
    return best


_hints = weakref.WeakSet()      # the labels `secondary` coloured, coloured again as a theme is applied


def secondary(label):
    """Draw a label that is only a hint in `secondary_colour` of its own palette, and again in the new
    theme's when one is applied while its window is open. Returns it. A hint is never drawn by greying the
    label (1.62:1 in Light) or in a fixed grey (`color: gray` is 3.43): tests/test_dialogs.py."""
    _tint(label, label.palette())
    _hints.add(label)
    return label


def _tint(label, palette):
    pal = label.palette()
    pal.setColor(QPalette.WindowText, secondary_colour(palette))
    label.setPalette(pal)


def mono(widget=None, size=10):
    """The fixed-width font, in one place rather than five.

    Consolas is on every Windows since Vista, which is where this program is used;
    the style hint is what gets a sensible monospace anywhere else.
    """
    from PySide6.QtGui import QFont
    font = QFont("Consolas")
    font.setStyleHint(QFont.Monospace)
    font.setPointSize(size)
    if widget is not None:
        widget.setFont(font)
        return widget
    return font


def frame_colours(name=None):
    """The colours of the window's frame (`shell/frame.py`, `core/sharedpanes.py`): the gaps
    between the cards ("gap", Night's deepest background), a card ("card", the window's colour)
    and its border, text and dimmed text, Save ("accent" and its words, "accent_text"), the line
    under the tab shown ("tab_line"), the icon bar's button shown ("lit"), a greyed button's
    words ("faint"), the border of a pane's small buttons ("edge") and a picked row ("picked",
    "picked_text", the theme's highlight) and a pane's heading bar ("head", under a "head_line", with
    "head_text"). For the theme applied
    last (`apply`), or the one named, DARK or LIGHT. The frame hard-codes no colour."""
    if (name or _applied) == DARK:
        d = _D
        return {"gap": d["base"], "card": d["window"], "border": d["border"], "text": d["text"],
                "dim": d["dim"], "accent": d["accent"], "accent_text": d["highlight_text"],
                "tab_line": d["tab_line"], "lit": d["lit"], "faint": d["faint"], "edge": d["edge"],
                "picked": d["highlight"], "picked_text": d["highlight_text"],
                "head": "#3a2a78", "head_line": "#7b5cf0", "head_text": "#ffffff"}
    return dict(_L)


# a row of headings as plain words: muted, the one shown in the text colour over the frame's tab line
# (a landblock tab's right pane, `panels/placement/tabside.py`, and a weenie tab's Inspector and References)
WORDS_SHEET = ("QToolButton {{ border: none; border-bottom: 2px solid transparent; background: transparent; "
               "padding: 3px 3px 2px 3px; color: {dim}; }} "
               "QToolButton:checked {{ color: {text}; border-bottom-color: {line}; }} "
               "QToolButton:hover {{ color: {text}; }}")


def words_sheet(name=None):
    """The style of a row of headings as underlined words, in the theme applied (or `name`'s)."""
    c = frame_colours(name)
    return WORDS_SHEET.format(dim=c["dim"], text=c["text"], line=c["tab_line"])


_applied = LIGHT
_listeners = []


def listen(fn):
    """`fn()` after every `apply`: the frame paints itself again in the new colours. A bound
    method is held weakly, so a window closed is let go."""
    _listeners.append(weakref.WeakMethod(fn) if hasattr(fn, "__self__") else (lambda: fn))


def saved():
    """The theme the user last chose."""
    v = settings.load_value(_KEY, SYSTEM)
    return v if v in THEMES else SYSTEM


def remember(name):
    if name in THEMES:
        settings.save_value(_KEY, name)


def _dark_palette():
    p = QPalette()
    c = QColor
    p.setColor(QPalette.Window, c(_D["window"]))
    p.setColor(QPalette.WindowText, c(_D["text"]))
    p.setColor(QPalette.Base, c(_D["base"]))
    p.setColor(QPalette.AlternateBase, c(_D["alt"]))
    p.setColor(QPalette.Text, c(_D["text"]))
    p.setColor(QPalette.Button, c(_D["button"]))
    p.setColor(QPalette.ButtonText, c(_D["text"]))
    p.setColor(QPalette.BrightText, c("#ff6b6b"))
    p.setColor(QPalette.Highlight, c(_D["highlight"]))
    p.setColor(QPalette.HighlightedText, c(_D["highlight_text"]))
    p.setColor(QPalette.ToolTipBase, c(_D["tooltip_bg"]))
    p.setColor(QPalette.ToolTipText, c(_D["text"]))
    p.setColor(QPalette.Link, c(_D["link"]))
    p.setColor(QPalette.PlaceholderText, c(_D["dim"]))
    # Disabled widgets must still read as disabled, or everything looks live: greyed words
    # are "faint", the frame's greyed-button colour, not "dim".
    for g in (QPalette.Disabled,):
        p.setColor(g, QPalette.Text, c(_D["faint"]))
        p.setColor(g, QPalette.ButtonText, c(_D["faint"]))
        p.setColor(g, QPalette.WindowText, c(_D["faint"]))
        p.setColor(g, QPalette.Highlight, c(_D["highlight_off"]))
        p.setColor(g, QPalette.HighlightedText, c(_D["faint"]))
        # Fusion draws a greyed menu row's words twice, the second in Light, offset by a pixel,
        # an etched shadow that reads as lit words; Light as the menu's own colour removes it.
        p.setColor(g, QPalette.Light, c(_D["base"]))
    return p


def _dark_sheet():
    """Only the few things a palette cannot reach."""
    return (
        f"QHeaderView::section {{ background:{_D['button']}; color:{_D['text']};"
        f" border:0; border-right:1px solid {_D['border']};"
        f" border-bottom:1px solid {_D['border']}; padding:4px; }}"
        f"QTableWidget {{ gridline-color:{_D['border']}; }}"
        f"QTableCornerButton::section {{ background:{_D['button']};"
        f" border:0; border-right:1px solid {_D['border']};"
        f" border-bottom:1px solid {_D['border']}; }}"
        f"QTabBar::tab {{ background:{_D['button']}; color:{_D['dim']};"
        f" padding:5px 11px; border:1px solid {_D['border']}; border-bottom:0; }}"
        f"QTabBar::tab:selected {{ background:{_D['base']}; color:{_D['text']}; }}"
        f"QTabWidget::pane {{ border:1px solid {_D['border']}; }}"
        f"QSplitter::handle {{ background:{_D['border']}; }}"
        f"QToolTip {{ background:{_D['tooltip_bg']}; color:{_D['text']};"
        f" border:1px solid {_D['border']}; }}"
    )


def box_window_colour(outline):
    """Fusion draws a tick box's frame in the palette's Window colour made 1.4 times darker
    (`QFusionStylePrivate::outline`), which against Night's window colour comes out nearly
    black: an unticked box showed no frame on Night's base colour. The one role that decides
    that frame is Window, and nothing else in the box reads it, so the style hands Fusion a
    Window colour 1.4 times lighter than the frame wanted (`outline` itself, ticked or not)."""
    h, s, v, a = QColor(outline).getHsv()
    return QColor.fromHsv(h, s, min(255, round(v * 1.4)), a)


def real_widget(widget):
    """The widget a style was asked about, or None when PySide handed over a stale wrapper of another
    kind. A widget made at the address a deleted layout item had can arrive wrapped as that item
    (a `QWidgetItem`): passing it on to Qt raised a TypeError inside whatever was running, and when
    that was a pane making its rows again on a change of theme (the weenie Inspector's `changeEvent`)
    the rows were left unmade. It came and went with the machine's load, and was the cause of the
    Inspector suite's theme checks failing. Every style takes None for the widget."""
    return widget if isinstance(widget, QWidget) else None


class PlainButtonsStyle(QProxyStyle):
    """Fusion with the icons off every dialog button. On Linux the platform theme answers SH_DialogButtonBox_ButtonsHaveIcons with yes,
    and QMessageBox and QDialogButtonBox then give each standard button Qt's own icon as they
    show. The order is one too: the action first, Cancel last, at the right, as Windows has it;
    a GNOME desktop's theme would put Cancel first. One answer here covers every window of the toolkit, in both themes. The main window sets a
    style of its own that its dialogs inherit (`shell/frame.py`, `_Gaps`), so that one is built
    on this class, and any other style set on a widget must be too, and set with `window_style`."""

    def styleHint(self, hint, option=None, widget=None, returnData=None):
        if hint == QStyle.SH_DialogButtonBox_ButtonsHaveIcons:
            return 0
        if hint == QStyle.SH_DialogButtonLayout:
            return QDialogButtonBox.WinLayout.value
        return super().styleHint(hint, option, real_widget(widget), returnData)

    def drawPrimitive(self, element, option, painter, widget=None):
        """Night's tick boxes and radio buttons: see `box_window_colour`. A checkable menu row, a list row, a
        QCheckBox, a group box's tick and a QRadioButton all reach Fusion through this primitive. Light
        goes straight to Fusion."""
        if _applied == DARK and element in (QStyle.PE_IndicatorCheckBox, QStyle.PE_IndicatorItemViewItemCheck,
                                                  QStyle.PE_IndicatorRadioButton):
            option = type(option)(option)
            live = bool(option.state & QStyle.State_Enabled)
            option.palette.setColor(QPalette.Window, box_window_colour(_D["box"] if live else _D["faint"]))
        super().drawPrimitive(element, option, painter, real_widget(widget))
        if _applied == DARK and element == QStyle.PE_IndicatorRadioButton:
            # Fusion's ring is a one-pixel line placed between pixels, so its brightest pixel is only about
            # 0.85 of the colour it was given; Night's ring is drawn again over it, square on the pixels.
            live = bool(option.state & QStyle.State_Enabled)
            painter.save()
            painter.setRenderHint(QPainter.Antialiasing, True)
            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(QColor(_D["box"] if live else _D["faint"]), 1))
            painter.drawEllipse(QRectF(option.rect).adjusted(1.5, 1.5, -0.5, -0.5))
            painter.restore()


    def drawControl(self, element, option, painter, widget=None):
        """A picked button (a checkable QPushButton that is on) is filled in the colour of a picked row, its
        words in that row's: Fusion draws one 1.1 to 1 darker
        than the rest in Night, 1.3 to 1 in Light, which nobody can tell apart. In the style and not a
        rule of a stylesheet, so Light has it too with no sheet."""
        if element in _PICKED_PARTS and option.state & QStyle.State_On:
            if element == QStyle.CE_PushButtonBevel:
                fill = option.palette.color(QPalette.Highlight)
                painter.save()
                painter.setRenderHint(QPainter.Antialiasing, True)
                painter.setPen(QPen(fill.lighter(130), 1))
                painter.setBrush(fill)
                painter.drawRoundedRect(QRectF(option.rect).adjusted(0.5, 0.5, -0.5, -0.5), 2, 2)
                painter.restore()
                return
            option = type(option)(option)
            option.palette.setColor(QPalette.ButtonText, option.palette.color(QPalette.HighlightedText))
        super().drawControl(element, option, painter, real_widget(widget))


_PICKED_PARTS = (QStyle.CE_PushButtonBevel, QStyle.CE_PushButtonLabel)


def window_style(widget, style):
    """Set `style` (built on `PlainButtonsStyle`) as `widget`'s own, kept alive until every widget that
    may still ask it something is gone. Not the widget's child: a QWidget deletes its children in the
    order they were added, so a dialog made under the window after its style was given to it (a child
    later in the list) was deleted after the style; in Night every widget under a window with a
    stylesheet reads its window's style through the stylesheet style, and a dialog still shown asks it
    `isActiveWindow` as it hides in its own destructor, a call into a deleted object: the program died
    of a segmentation fault (`QDialog::~QDialog` > `hide_sys` > `setActiveWindow` > `QWidget::palette`
    > `isActiveWindow`, Dec 12; Light reads the application's style and never crashed). Nor left to
    Python, which at exit lets go of its objects in any order. The application holds it instead (it is
    deleted after every widget), and it is let go once the widget is destroyed, its children with it."""
    from PySide6.QtWidgets import QApplication
    widget.setStyle(style)
    style.setParent(QApplication.instance())
    widget.destroyed.connect(style.deleteLater)
    return style


_style = None


def _plain_style():
    """The one style object, kept alive here: Qt does not own the one passed to setStyle
    from Python's side of things for as long as a reference is needed."""
    global _style
    if _style is None:
        _style = PlainButtonsStyle("Fusion")
    return _style


_sheet = ""             # the rules the theme applied puts on every window: Night's, or none
_sheeted = []           # weak references to the windows they were put on (one may since have a parent)
_new_windows = None     # the application's filter that gives each new window the rules, while there are any


def sheet():
    """The stylesheet the applied theme puts on each window ("" in Light). Never the application's: see
    the module's docstring."""
    return _sheet


def _put_sheet(w):
    """Put the applied theme's rules on window `w`, or take Night's off it in Light. A window that has a
    stylesheet of its own (none does today) is left as it is."""
    try:
        own = w.styleSheet()
    except RuntimeError:                     # its C++ side is gone
        return
    if own not in ("", _dark_sheet()) or own == _sheet:
        return
    w.setStyleSheet(_sheet)
    if _sheet and not any(r() is w for r in _sheeted):
        _sheeted.append(weakref.ref(w))


class _NewWindows(QObject):
    """Every window made with no parent is given the rules as Qt makes its native window: WinIdChange
    comes before the window is polished, laid out and sized, so it is drawn and sized in Night from its
    first look. A widget still being built off-window has no native window and is not touched."""

    def eventFilter(self, obj, event):
        if not isinstance(event, QEvent):    # a stale wrapper of another kind (see MouseNav, shell/frame.py)
            return False
        if event.type() == QEvent.WinIdChange and isinstance(obj, QWidget) and obj.isWindow() \
                and obj.parentWidget() is None:
            _put_sheet(obj)
        return False


def _windows(app):
    """The windows made so far with no parent, and those given the rules before (one may since have one)."""
    out = [w for w in app.topLevelWidgets()
           if w.testAttribute(Qt.WA_WState_Created) and w.parentWidget() is None]
    for r in list(_sheeted):
        w = r()
        if w is None:
            _sheeted.remove(r)
        elif not any(w is o for o in out):
            out.append(w)
    return out


def apply(app, name=None):
    """Apply a theme to the running application. Returns the name applied."""
    name = name if name in THEMES else saved()
    resolved = name
    if name == SYSTEM:
        resolved = DARK if _system_is_dark(app) else LIGHT

    try:
        app.setStyle(_plain_style())
    except Exception:
        pass

    global _applied, _sheet, _new_windows
    if resolved == DARK:
        app.setPalette(_dark_palette())
    else:
        app.setPalette(app.style().standardPalette())
    if app.styleSheet():
        app.setStyleSheet("")                # never the application's (the module's docstring)
    _sheet = _dark_sheet() if resolved == DARK else ""
    if _sheet and _new_windows is None:
        _new_windows = _NewWindows()
        app.installEventFilter(_new_windows)
    elif not _sheet and _new_windows is not None:
        app.removeEventFilter(_new_windows)
        _new_windows = None
    for w in _windows(app):
        _put_sheet(w)
    if not _sheet:
        _sheeted.clear()
    _applied = resolved
    for label in list(_hints):
        try:
            _tint(label, app.palette())
        except RuntimeError:                 # its window is gone
            _hints.discard(label)
    for ref in list(_listeners):
        fn = ref()
        if fn is None:
            _listeners.remove(ref)
            continue
        try:
            fn()
        except RuntimeError:          # its window's widgets are gone (a popped-out window put back)
            _listeners.remove(ref)
    return resolved


def _system_is_dark(app):
    """Best effort: Qt 6.5+ reports a colour scheme; otherwise infer from the palette."""
    try:
        from PySide6.QtGui import QGuiApplication
        hints = QGuiApplication.styleHints()
        scheme = getattr(hints, "colorScheme", None)
        if scheme is not None:
            return scheme() == Qt.ColorScheme.Dark
    except Exception:
        pass
    try:
        win = app.palette().color(QPalette.Window)
        return win.lightness() < 128
    except Exception:
        return False


def is_dark(app):
    try:
        return app.palette().color(QPalette.Window).lightness() < 128
    except Exception:
        return False
