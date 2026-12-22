#!/usr/bin/env python3
"""AC Toolkit."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def services():
    """What every panel is handed, named and checked (core/services.py). The handoff is how one panel passes something
    to another without importing it (core/handoff.py)."""
    from core import settings
    from core.baseace import BaseAce
    from core.filemenu import FileMenu
    from core.githubuse import GitHubUse
    from core.handoff import Handoff
    from core.places import Places
    from core.projects import Projects
    from core.unsaved import Unsaved
    from core.weenie.comments import Lookups
    from core.weenie.drafts import Drafts
    from core.services import made
    from core import baseupdate
    # a Base ACE library updated from GitHub, if one is in use (core/baseupdate.py)
    baseupdate.restore()
    lookups = Lookups()
    # ACE-World's own weenies are the registry's built-in reference: their
    # numbers are taken whatever folders a project has
    # and so are the ids of its treasure tables, the only other ids the index ships
    treasure = {"wielded": set(lookups.wielded), "death": set(lookups.death_tier)}
    projects = Projects(stock=lookups.weenie_names, stock_treasure=treasure)
    out = {"lookups": lookups, "handoff": Handoff(),
            "drafts": Drafts(settings.data_dir("unsaved weenies")),
            "projects": projects,
            # where ACE-World's own SQL is, set once for every panel (core/baseace.py)
            "baseace": BaseAce(),
            # every panel's unsaved work, asked about once when the window closes
            # (core/unsaved.py)
            "unsaved": Unsaved(),
            # what the File menu offers for the panel shown (core/filemenu.py)
            "filemenu": FileMenu(),
            # GitHub for projects: off until Project ▸ Use GitHub for projects is
            # ticked, and who is signed in (core/githubuse.py)
            "github": GitHubUse()}
    # every file and folder set once - the dat, the weenie and the mod
    # folders, base ACE - for the Folders menu and the panels (core/places.py)
    out["places"] = Places(out["baseace"])
    # every service made, each what core/services.py says it is, or the toolkit stops here
    return made(out)


GROUPS_AFTER_MS = 2000      # how long after the window shows Base ACE's groups are asked for


def _base_groups():
    from core import basegroups
    basegroups.prepare()


def main():
    from PySide6.QtWidgets import QApplication
    from shell.window import MainWindow
    from core import theme
    from shell import appicon

    appicon.set_app_id()                  # Windows: our icon on the taskbar, not Python's
    app = QApplication(sys.argv)
    app.setApplicationName("AC Toolkit")
    app.setOrganizationName("ACToolkit")
    app.setWindowIcon(appicon.load())     # title bar, taskbar, Alt+Tab (shell/appicon.py)
    theme.apply(app)                      # whatever was chosen last
    from core import gcwindow
    gcwindow.install()                    # cycles collected on the window's thread only, before any worker
    log = os.environ.get("ACTK_WINDOW_LOG")
    if log:                               # find stray windows.bat: every window shown, recorded
        from core import windowlog
        windowlog.start(log)
    win = MainWindow(services())
    if log:
        windowlog.ignore(win)
    win.show()
    # with nothing pointing at the client or the server, the setup window, once; then, with no
    # answer saved, Overall project ranges, once (core/projectblocks.py)
    from PySide6.QtCore import QTimer
    QTimer.singleShot(0, win.start_questions)
    # Base ACE's creatures and items under their headings for the Plan's Start from… (core/basegroups.py): made on
    # its own thread once, kept on disk, read again on later starts; asked a moment after the window is up, and
    # imported only then, so the start pays nothing for it
    QTimer.singleShot(GROUPS_AFTER_MS, _base_groups)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
