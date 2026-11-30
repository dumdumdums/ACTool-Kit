"""A row of the File menu as a panel keeps it.

Each save, write and export a panel had as a button is now a row of File. The panel keeps the row as a `FileRow`: a `QAction` it owns
and never puts on screen. Its words, whether it is greyed and its tooltip are set
where the button's were, `setVisible(False)` says the row does not apply here, and
the shell's File shows it from those (`MainWindow.fill_file`). `click()` runs it as
clicking its row does, so code and suites that pressed the button press the row.
"""
from PySide6.QtGui import QAction

from . import prompts

RELOAD = "Reload from disk"          # File ▸ Open's one name for every re-read
DISCARD = "Discard changes\u2026"      # Edit's one name for every discard
RELOAD_PROMPT = "file.reload"         # core/prompts.py: the question before it drops changes


class FileRow(QAction):
    """`section` is File's section the row goes in ("new", "open", "save"; None
    follows its role, `core.filemenu.section_of`); an Edit row leaves it None."""

    def __init__(self, words, parent, slot=None, tip="", enabled=True, section=None):
        super().__init__(words, parent)
        self.section = section
        if tip:
            self.setToolTip(tip)
        self.setEnabled(enabled)
        if slot is not None:
            self.triggered.connect(lambda _c=False: slot())

    def isHidden(self):
        """Whether the row is left out of File (it does not apply here), as a hidden
        button's `isHidden` said."""
        return not self.isVisible()

    def isVisibleTo(self, _widget):
        """Whether the row is offered in File: a row is never on any widget, so what a
        button's `isVisibleTo` asked is whether it is offered at all."""
        return self.isVisible()

    def click(self):
        """Run the row as a click on it in File does: nothing while it is greyed."""
        self.trigger()


def offer(services, pid, rows, unsaved=None, edit=None):
    """Offer a panel's rows to the File menu (and its Edit rows to Edit), when the
    window has one (a suite that builds a panel alone may not):
    `core.filemenu.FileMenu.offer`."""
    menu = (services or {}).get("filemenu")
    if menu is not None:
        menu.offer(pid, rows, unsaved, edit)
    return menu


def changed(services, pid):
    """Tell File that what the panel offers has changed (a tab switched)."""
    menu = (services or {}).get("filemenu")
    if menu is not None:
        menu.changed(pid)


def may_reload(panel, what):
    """True to read `what` again from its file, losing the changes not saved in it:
    asked through `core.prompts` (it can be turned off, since nothing on disk is
    lost). A test answers for him by setting `panel.confirm_reload` to a callable."""
    instead = getattr(panel, "confirm_reload", None)
    return prompts.ask(RELOAD_PROMPT, panel, RELOAD,
                       f"{what} has changes that are not saved.\n\nRead it again from its file and lose them?",
                       instead=instead, buttons=("Reload", "Keep my changes"))
