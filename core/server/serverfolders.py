"""Explorer ▸ Outdoor spawns and Explorer ▸ Spells: the current project's own files of ACE's
`encounter` and `spell` tables (step 13 of the window's rebuild, of the drawings "Outdoor
spawns" and "Spell": "mock ups for outdoor spawns and spell tab looks good"). In `core` because the
window builds the Explorer's parts as it starts and the shell imports no panel's code then; the shell
owns them, as it owns Explorer ▸ EmoteScript files (`core/esfiles.py`). A double click opens a file as
a read-only tab (`core/server/servertabs.py`).

**What each lists.** The `.sql` files in the folder `core.projectfolders.folder_for` names for the
kind - `encounters` for outdoor spawns (ACE's `encounter` table; not the encounter builder's Scripted
fights), `spells` for spells - and in the folders under it, each under its folder. The folder is found,
never made: with none the heading still counts 0 and its line says so. A row is `(folders, "", name,
path)` for `core/explorer.py`, the name the file's without ".sql", so the filter matches it: ACE-World
names an outdoor spawns file for its landblock (`1B2C.sql`) and a spell file for its id and name
(`00002 Strength Self I.sql`), so the filter narrows outdoor spawns by landblock and spells by name or
id (by the file's name; a file named otherwise is found by its own name). Nothing
in a file is read to list it.

**Where the work happens:** on screen, as `core/landblock/landblockfolder.py`'s. A project's folder holds tens of
small files; nothing is read but names. The listing is kept and made again when the current project
changes, when a save into one of the project's folders is told (`Projects.wrote`, heard through
`watch_scans`), at More ▸ Reload from disk, or when a folder it listed has a new modified time.

**A file's right click**: Open alone, bold. Nothing edits these files yet.
"""
import os

from PySide6.QtGui import QAction

from core import projectfolders as PF
from core import rightclick
from core.projectfolder import ProjectFolder

SPAWNS, SPELLS = "spawns", "spells"     # the Explorer parts' owner ids, and a tab's "spawns:<n>", "spells:<n>"
SUFFIX = ".sql"
NO_SERVICE = "No project list in this window."
OPEN = "Open"


def listing(folder):
    """([(folders, "", name, path)] of the `.sql` files in `folder` and under it, {folder: modified
    time} of every folder read)."""
    rows, stamps = [], {}
    for at, dirs, files in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        try:
            stamps[at] = os.stat(at).st_mtime_ns
        except OSError:
            continue
        rel = os.path.relpath(at, folder)
        parts = tuple(p for p in rel.replace("\\", "/").split("/") if p and p != ".")
        for f in sorted(files):
            if f.lower().endswith(SUFFIX) and not f.startswith("."):
                rows.append((parts, "", f[:-len(SUFFIX)], os.path.normpath(os.path.join(at, f))))
    return rows, stamps


class ServerFolder(ProjectFolder):
    """The Explorer part (`core/projectfolder.py`: `rows`, `note`, `changed`, `reload`, `scope`,
    `settled`), and a file's right click (`menu_rows`). Each kind says its own words below."""
    owner = title = kind = ""
    no_service = NO_SERVICE
    no_project = no_folders = no_folder = none_found = open_tip = ""
    listing = staticmethod(listing)

    def _find(self, project):
        return PF.folder_for(project, self.kind)

    def menu_rows(self, path, host):
        """Open, bold."""
        act = QAction(OPEN, self)
        act.setToolTip(self.open_tip)
        act.triggered.connect(lambda _c=False: host.open_item(self.owner, path))
        self._actions = [act]
        return [rightclick.Row(act, bold=True)]


_NO_FOLDERS = "{name} has no folders yet: Project ▸ Project folders ▸ Assign… gives it one."


class SpawnsFolder(ServerFolder):
    owner, title, kind = SPAWNS, "Outdoor spawns", PF.ENCOUNTERS
    no_project = ("No project: pick one with the Project picker on the top bar, and its outdoor spawns files "
                  "are listed here.")
    no_folders = _NO_FOLDERS
    no_folder = "No encounters folder in {name}: its outdoor spawns files (ACE's encounter table) are listed here."
    none_found = "No outdoor spawns files in {name}'s encounters folder."
    open_tip = "Open this outdoor spawns file as a tab (read-only)"


class SpellsFolder(ServerFolder):
    owner, title, kind = SPELLS, "Spells", PF.SPELLS
    no_project = "No project: pick one with the Project picker on the top bar, and its spell files are listed here."
    no_folders = _NO_FOLDERS
    no_folder = "No spells folder in {name}: its spell files (ACE's spell table) are listed here."
    none_found = "No spell files in {name}'s spells folder."
    open_tip = "Open this spell file as a tab (read-only)"
