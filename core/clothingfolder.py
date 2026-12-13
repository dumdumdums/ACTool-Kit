"""Explorer ▸ Clothing mods: the `.json` files of the current project's "clothing mods" folder (step
10 of the window's rebuild, piece 2, the design notes). In `core`
because the window builds the Explorer's parts as it starts and imports no panel's code then.

**What it lists.** The `.json` files in the folder `core.projectfolders.folder_for(project,
CLOTHING)` names for the current project, and in the folders under it, each under its folder, by file
name. It is found, never made, to be listed: with no "clothing mods" folder the heading still reads
"Clothing mods (0)" and its line says so. A row is `(folders, "", file name, path)` for
`core/explorer.py`: no WCID, so the filter matches the file's name and the sort by WCID is by name.

**A double click** opens the Appearance editor's tab with that look shown: the part says `tool` (the
title of the panel's `TOOL` part), and the frame's `open_item` opens or shows that tab and asks it to
`show_file(path)` (`panels/models/apptab.py`). A file the toolkit did not save (no ACToolkit note)
is listed and says so on the tab when opened.

**Where the work happens:** on screen. The folder holds a handful of files; it is listed again when
the project changes, a save is told (`Projects.wrote`) into it, More ▸ Reload from disk, or a folder
it listed has a new modified time (one `stat` a folder each time the tree is made).
"""
import os

from core import projectfolders as PF
from core.projectfolder import ProjectFolder

TITLE = "Clothing mods"
TOOL = "Appearance editor"            # the title of that panel's tab of its own a row opens in
SUFFIX = ".json"
NO_SERVICE = "No project list in this window."
NO_PROJECT = "No project: pick one with the Project picker on the top bar, and its clothing mods are listed here."
NO_FOLDERS = "{name} has no folders yet: Project ▸ Project folders ▸ Assign to current project… gives it one."
NO_FOLDER = "No clothing mods folder in {name} yet: the Appearance editor's Save puts looks in the mod's folder, not here."
NONE_FOUND = "No .json files in {name}'s clothing mods folder."


def listing(folder):
    """([(folders, "", name, path)] of the `.json` files in `folder` and under it, {folder: modified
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
        for f in files:
            if f.lower().endswith(SUFFIX) and not f.startswith("."):
                rows.append((parts, "", f, os.path.normpath(os.path.join(at, f))))
    return rows, stamps


class ClothingFolder(ProjectFolder):
    """The Explorer part (`core/projectfolder.py`: `rows`, `note`, `changed`, `reload`, `scope`,
    `settled`)."""
    title = TITLE
    tool = TOOL                        # a double click opens this tab of the panel and shows the file in it
    folder_kind = PF.CLOTHING
    no_service, no_project, no_folders = NO_SERVICE, NO_PROJECT, NO_FOLDERS
    no_folder, none_found = NO_FOLDER, NONE_FOUND
    listing = staticmethod(listing)
