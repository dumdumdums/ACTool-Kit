"""Light and dark themes.

In `core` rather than `shell` because a panel may want to know which theme is active
when it paints something itself - a palette swatch, an icon grid - and a panel may
not import the shell.

Built on QPalette over the Fusion style rather than a stylesheet. Fusion honours a
palette consistently across platforms, while the native Windows style ignores much
of it, which is exactly where a hand-written stylesheet ends up leaking light
backgrounds through combo popups and headers.
"""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette

from . import settings

SYSTEM, LIGHT, DARK = "system", "light", "dark"
THEMES = (SYSTEM, LIGHT, DARK)
LABELS = {SYSTEM: "Follow system", LIGHT: "Light", DARK: "Night"}
_KEY = "ui.theme"

# The one grey for text that is present but not editable - a read-only cell,
# a row already spoken for. Mid enough to read on either background.
DIM = "#8b95a3"

# One place for the dark colours, so nothing drifts between widgets.
_D = {
    "window": "#1e2228", "base": "#15181d", "alt": "#1a1e24",
    "text": "#d8dde4", "dim": DIM, "button": "#262b33",
    "highlight": "#3d6ea5", "highlight_text": "#ffffff",
    "tooltip_bg": "#2b313a", "link": "#79a8d8", "border": "#333a44",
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


def secondary(label):
    """Draw a label in `secondary_colour` of its own palette. Returns it."""
    pal = label.palette()
    pal.setColor(QPalette.WindowText, secondary_colour(pal))
    label.setPalette(pal)
    return label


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
    # Disabled widgets must still read as disabled, or everything looks live.
    for g in (QPalette.Disabled,):
        p.setColor(g, QPalette.Text, c(_D["dim"]))
        p.setColor(g, QPalette.ButtonText, c(_D["dim"]))
        p.setColor(g, QPalette.WindowText, c(_D["dim"]))
        p.setColor(g, QPalette.Highlight, c("#2f3742"))
        p.setColor(g, QPalette.HighlightedText, c(_D["dim"]))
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


def apply(app, name=None):
    """Apply a theme to the running application. Returns the name applied."""
    name = name if name in THEMES else saved()
    resolved = name
    if name == SYSTEM:
        resolved = DARK if _system_is_dark(app) else LIGHT

    try:
        app.setStyle("Fusion")
    except Exception:
        pass

    if resolved == DARK:
        app.setPalette(_dark_palette())
        app.setStyleSheet(_dark_sheet())
    else:
        app.setPalette(app.style().standardPalette())
        app.setStyleSheet("")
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
