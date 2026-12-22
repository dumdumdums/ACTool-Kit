"""Explorer ▸ Landblocks: the current project's own landblock files (step 5 of the window's
rebuild, piece 1; his "B", Nov 30, and the canvas board "Landblock-open"). The Landblock editor
offers it as its Content part (`panels/placement/meta.py`); it lives in `core` because the window
builds the Explorer's parts as it starts, and the shell imports no panel's code then. A double
click opens a file as a landblock tab (the editor's own `MIDDLE` part, `panels/placement/lbtab.py`).

**What it lists.** The files in the project's landblocks folder (`core.landblock.landblockfiles.folder_of`,
found, never made) and the folders under it whose names ACE imports as a landblock's
(`XXXX*.sql`, four hex digits first: `is_landblock_name`), each under
its folder. A row is `(folders, "", name, path)` for `core/explorer.py`: no WCID, so the filter
matches the name, and the name is the file's without ".sql". Landblocks the project has no file
for are not listed: they are opened from Library ▸ Base ACE ▸ Landblocks (type the number), which the
note under an empty list says, or by a double click on that note, which asks which landblock to open
(`note_double`, 5c: `core/landblock/landblockpick.py`).

**Where the work happens:** on screen, as `core/esfiles.py`'s. A landblocks folder holds tens of
small files, and listing it is a millisecond; nothing is read but names. The listing is kept and
made again when the current project changes, when a save into one of the project's folders is
told (`Projects.wrote`, heard through `watch_scans`, for a folder holding the landblocks folder
or under it), at More ▸ Reload from disk, or when a folder it listed has a new modified time.

**A file's right click**: Open alone, bold. Rename and Delete wait for him.
"""
from PySide6.QtGui import QAction

from core import folderwalk, rightclick
from core.landblock import landblockfiles
from core.projectfolder import ProjectFolder

OWNER = "placement"                     # the Landblock editor's id: its tab is "placement:<n>"
TITLE = "Landblocks"
NO_SERVICE = "No project list in this window."
NO_PROJECT = "No project: pick one with the Project picker on the top bar, and its landblock files are listed here."
NO_FOLDERS = "{name} has no folders yet: Project ▸ Project folders ▸ Assign to current project… gives it one."
OPEN_ONE = ("Double-click here to choose a landblock to open, or Library \u25b8 Base ACE, type the landblock's "
            "number.")
NO_LANDBLOCKS = "No landblocks folder in {name} yet: a landblock saved into the project makes it. " + OPEN_ONE
NONE_FOUND = "No landblock files in {name}'s landblocks folder. " + OPEN_ONE
OPEN = "Open"
OPEN_TIP = "Open this landblock file as a tab"


def is_landblock_name(name):
    """A file ACE's /import-sql takes as a landblock's: XXXX*.sql (`core/landblock/landblockfiles.py`)."""
    return (name.casefold().endswith(landblockfiles.SQL) and len(name) >= 8
            and all(c in "0123456789abcdefABCDEF" for c in name[:4]))


def listing(folder):
    """([(folders, "", name, path)] of the landblock files in `folder` and under it, {folder:
    modified time} of every folder read)."""
    def keep(f, path):
        if is_landblock_name(f):
            return f[:-len(landblockfiles.SQL)]
        return None
    return folderwalk.listing(folder, keep)


class LandblockFolder(ProjectFolder):
    """The Explorer part (`core/projectfolder.py`: `rows`, `note`, `changed`, `reload`, `scope`,
    `settled`), and a file's right click (`menu_rows`)."""
    title = TITLE
    no_service, no_project, no_folders = NO_SERVICE, NO_PROJECT, NO_FOLDERS
    no_folder, none_found = NO_LANDBLOCKS, NONE_FOUND
    listing = staticmethod(listing)
    _scan_kept = ProjectFolder._scan_told    # its name here before the base (tests/test_landblock_tab.py)

    def _find(self, project):
        return landblockfiles.folder_of(project)

    @staticmethod
    def note_double(host):
        """The line under an empty Landblocks double-clicked: the window asks which landblock to
        open and opens it (`host.choose_landblock`, the same window "Place in the Landblock editor…" asks with no
        landblock tab open). Its tab's id, or None."""
        return host.choose_landblock()

    def menu_rows(self, path, host):
        """Open, bold."""
        act = QAction(OPEN, self)
        act.setToolTip(OPEN_TIP)
        act.triggered.connect(lambda _c=False: host.open_item(OWNER, path))
        self._actions = [act]
        return [rightclick.Row(act, bold=True)]
