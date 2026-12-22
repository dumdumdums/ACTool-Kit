"""A row of the File menu as a panel keeps it.

Each save, write and export a panel had as a button is now a row of File. The panel keeps the row as a `FileRow`: a `QAction` it owns
and never puts on screen. Its words, whether it is greyed and its tooltip are set
where the button's were, `setVisible(False)` says the row does not apply here, and
the shell's File shows it from those (`MainWindow.fill_file`). `click()` runs it as
clicking its row does, so code and suites that pressed the button press the row.
"""
import os

from PySide6.QtCore import QUrl
from PySide6.QtGui import QAction, QDesktopServices

from .counting import counted
from . import prompts
from .pathsay import said

RELOAD = "Reload from disk"          # File ▸ Open's one name for every re-read
DISCARD = "Discard changes\u2026"      # Edit's one name for every discard
RELOAD_PROMPT = "file.reload"         # core/prompts.py: the question before it drops changes
MARK_REFERENCE, UNMARK_REFERENCE = "Mark as reference", "Unmark"      # a file's right click (the Projects tab's drawing)
SHOW_IN_FOLDER = "Show in folder"
HISTORY = "History on GitHub\u2026"      # the GitHub pane's own words (core/githubpane.py, GITHUB_FILE_HISTORY)


class FileRow(QAction):
    """`section` is File's section the row goes in ("new", "open", "save"; None
    follows its role, `core.filemenu.section_of`); an Edit row leaves it None."""

    def __init__(self, words, parent, slot=None, tip="", enabled=True, section=None,
                 layout=False, heading=False, submenu=None):
        super().__init__(words, parent)
        self.section = section
        self.submenu = submenu       # a menu the shell fills ("new": + New's rows), the row's slot its key
        self.layout, self.heading = layout, heading      # a panel's own File layout (`core/filemenu.py`)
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


def _action(words, tip, slot):
    act = QAction(words)
    act.setToolTip(tip)
    act.triggered.connect(lambda _c=False: slot())
    return act


def project_rows(services, path, say, have=(), show_folder=None):
    """The rows a right click on a file of a project's folder (the Explorer's) gets after its
    part's own, each shown only where it applies:
    Mark as reference or Unmark, for a weenie or a file holding an event, quest, recipe or
    treasure table that a project's folder holds (`Projects.reference_of`); Show in folder, for
    a file that is there; History on GitHub\u2026, where the GitHub pane can show it and the
    part has not given it already (`have`, the part's own rows). They act through the
    "projects" and "handoff" services, so no panel is imported; `say` is given a sentence
    for the status line; `show_folder` (replaced by a test) opens a folder in the system's
    file browser."""
    services = services or {}
    projects, handoff = services.get("projects"), services.get("handoff")
    rows = []
    if projects is not None and path:
        state = projects.reference_of(path)
        if state is not None:
            on = not state[1]

            def mark(on=on):
                changed = projects.mark_reference_files([path], on)
                say(f"{counted(changed, 'file')} marked as reference: no problem raised and no number taken."
                    if on else f"{counted(changed, 'file is', 'files are')} no longer reference.")
            rows.append(_action(
                MARK_REFERENCE if on else UNMARK_REFERENCE,
                "The file is kept to look at: it raises no problem and takes no WCID" if on
                else "The file counts as the project's content again", mark))

        def show():
            folder = os.path.dirname(path)
            (show_folder or (lambda f: QDesktopServices.openUrl(QUrl.fromLocalFile(f))))(folder)
            say(f"Showing {said(folder)}.")
        if os.path.isfile(path):
            rows.append(_action(SHOW_IN_FOLDER, "Open the folder this file is in", show))
    if (handoff is not None and path and handoff.file_history_offered()
            and not any(getattr(r, "text", lambda: None)() == HISTORY for r in have)):
        rows.append(_action(HISTORY, "Every version of this file on GitHub, from the GitHub pane",
                            lambda: say(handoff.send_file_history(path) or "")))
    return rows


def table_meant_row(services, path, say, after=None):
    """The Treasure table tab's one row at a time: "Edited on purpose" for a stock table its
    project lists as a problem, "A problem again" once marked; None for any other file.
    `after` runs when a mark changed (the tab's own refresh)."""
    projects = (services or {}).get("projects")
    if projects is None or not path:
        return None
    state = projects.table_meant(path)
    if state is None:
        return None
    on = not state

    def mark():
        changed = projects.mark_tables_meant([path], on)
        say(f"{counted(changed, 'stock treasure table')} "
            + ("marked as edited on purpose: no longer a problem." if on else "listed as a problem again."))
        if after is not None:
            after()
    return _action(
        MEANT_WORDS[on], MEANT_TIPS[on], mark)


MEANT_WORDS = {True: "Edited on purpose", False: "A problem again"}
MEANT_TIPS = {
    True: "Edited on purpose - not a problem: this stock treasure table was changed on purpose and "
          "leaves the Problems list (kept per project)",
    False: "This stock treasure table is listed as a problem again"}
