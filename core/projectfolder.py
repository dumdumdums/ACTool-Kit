"""What the Explorer's project-folder parts share (code review 2.2, Dec 11): Explorer ▸ Clothing mods
(`core/clothingfolder.py`), ▸ Landblocks (`core/landblock/landblockfolder.py`), ▸ Outdoor spawns and ▸ Spells
(`core/server/serverfolders.py`), ▸ EmoteScript files (`core/esfiles.py`) and the Quests/Events rows and
those built on them (`core/questrows.py`, `core/treasurerows.py`, `core/recipe/reciperows.py`). Each was a
near copy of one QObject; this is that QObject once, and each part a subclass keeping its own names.

**What is the same in all of them**: the current project (`project`), listed again when it changes
(`_project_changed`) or a file is written here (`touched`, which drops the listing and says
`changed`), More ▸ Reload from disk (`reload`), the kept listing and its check against the folders'
modified times (`_fresh`), the rows (`rows`: None with no project or one with no folders, [] with no
folder yet so the heading still counts 0), the line under an empty heading (`note`), the project's
name as the part's scope (`scope`) and `settled` (read on screen, never waiting on a thread).

**What each says for itself**, as small hooks:
- `listing`, a function `folder -> (rows, {folder: modified time})`: which files and what a row is;
- `folder_kind`, the `core.projectfolders` kind its folder is (`folder` finds it, never makes it),
  or its own `folder()`;
- `no_service`, `no_project`, `no_folders`, `no_folder`, `none_found`: its words, each formatted by
  `_said` (with the project's `name`; a kind with more words to fill says them there);
- `hears_saves`: whether a save told into or around its folder (`Projects.wrote`, through
  `watch_scans`) lists it again. EmoteScript files does not: it is told by its own Rename and Delete.

Right clicks, the readers on threads and their `stop()` stay with each part: they differ.
`core/scriptedfights.py`'s part is not one of these: it keeps a read of every folder of the project on
a thread, not a listing of one folder, and shares only `reload`'s three lines.
"""
import os

from PySide6.QtCore import QObject, Signal

from core import projectfolders as PF
from core.projects import norm

NO_SERVICE = "No project list in this window."
NO_FOLDERS = "{name} has no folders yet: Project ▸ Project folders ▸ Assign to current project… gives it one."


class ProjectFolder(QObject):
    """The Explorer part (`core/explorer.py`'s `rows`, `note`, `changed`, `reload`, `scope`,
    `settled`) over one folder of the current project."""
    changed = Signal()

    title = ""
    folder_kind = None                 # the `core.projectfolders` kind of its folder
    hears_saves = True                 # listed again when a save is told into or around its folder
    no_service, no_folders = NO_SERVICE, NO_FOLDERS
    no_project = no_folder = none_found = ""

    @staticmethod
    def listing(folder):
        """([(folders, wcid or "", name, path)], {folder: modified time}) of what `folder` holds."""
        raise NotImplementedError

    def __init__(self, services):
        super().__init__()
        self.projects = services.get("projects") if services is not None else None
        self._kept = None                  # (folder, rows, {folder: modified time})
        self.listed = 0                    # times a folder was read, for the suites
        self._actions = []
        if self.projects is not None:
            self.projects.listen(self._project_changed)
            if self.hears_saves and hasattr(self.projects, "watch_scans"):
                self.projects.watch_scans(self._scan_told)

    def project(self):
        return self.projects.current_project() if self.projects is not None else None

    def folder(self):
        """The current project's folder for the kind as `core.projectfolders` finds it (not made), or
        None with no project or one it cannot place."""
        p = self.project()
        if p is None:
            return None
        try:
            return self._find(p)
        except Exception:   # noqa: BLE001 - a project it cannot place has none
            return None

    def _find(self, project):
        return PF.folder_for(project, self.folder_kind)

    def _project_changed(self, _what):
        self.touched()

    def _scan_told(self, scan):
        """A save told (any panel's): listed again when it went into the folder, under it, or into a
        folder holding it."""
        folder, at = self.folder(), getattr(scan, "folder", None)
        if not folder or not at:
            return
        a, f = norm(at), norm(folder)
        if a == f or a.startswith(f.rstrip("/\\") + os.sep) or f.startswith(a.rstrip("/\\") + os.sep):
            self.touched()

    def touched(self):
        """A file of the folder written, renamed or removed: listed again, the tree told."""
        self._kept = None
        self.changed.emit()

    def reload(self):
        """More ▸ Reload from disk."""
        self.touched()
        return 1

    def _fresh(self, folder):
        kept = self._kept
        if kept is None or kept[0] != folder:
            return False
        for at, when in kept[2].items():
            try:
                if os.stat(at).st_mtime_ns != when:
                    return False
            except OSError:
                return False
        return bool(kept[2]) or not os.path.isdir(folder)

    def rows(self):
        """The folder's rows ([] with no folder yet, so the heading still counts 0), or None with no
        project or one with no folders (`folder` is then None: `core.projectfolders.folder_for`)."""
        folder = self.folder()
        if not folder:
            return None
        if not self._fresh(folder):
            got, stamps = self.listing(folder) if os.path.isdir(folder) else ([], {})
            self.listed += 1
            self._kept = (folder, got, stamps)
        return list(self._kept[1])

    def _said(self, text, project):
        """One of the part's lines, filled in for the project (None before there is one)."""
        return text.format(name=project.name) if project is not None else text

    def note(self):
        if self.projects is None:
            return self.no_service
        p = self.project()
        if p is None:
            return self._said(self.no_project, None)
        if not p.folders:
            return self._said(self.no_folders, p)
        folder = self.folder()
        if not folder or not os.path.isdir(folder):
            return self._said(self.no_folder, p)
        return self._said(self.none_found, p)

    def scope(self):
        p = self.project()
        return p.name if p is not None else None

    @staticmethod
    def settled():
        return True                        # read on screen: never waiting on a thread
