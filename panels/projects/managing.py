"""Projects and their folders: a new project, adopting a content folder,
rename and delete; a folder assigned, made, moved, unassigned or sent to the bin;
and the current project (the Project menu's), and a project picked
in the list.

A part of `ProjectsPanel` (its methods, unchanged), split out of `view.py` with no
change in behaviour (`view.py`'s docstring says how the panel works).
"""
import os
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QLabel, QListWidgetItem, QVBoxLayout
from core import githubsync
from core import projectfolders
from core import projects as pj
from core.pathsay import said as native
from core import settings

from .common import K, NO_PROJECT_YET
from .questions import AdoptDialog


class Managing:
    # ---- projects -------------------------------------------------------------
    def content_folder(self):
        """The server content folder set in the Folders menu, or "" (`core/places.py`)."""
        if self.places is None:
            return ""
        from core import places as P
        return self.places.get(P.CONTENT) or ""

    def new_project(self):
        """A project must have a folder, made inside the server content folder and laid
        out as ACE lays out a content folder, after a short question (the folders to be
        made are behind a "Show Details\u2026" button). With no content folder set, it is
        asked for right here (`ask_folder`) and set as Folders \u25b8 Server content
        folder; cancelled or refused, no project is made."""
        name = self.ask_text("New project", "Name of the project")
        if name is None:
            return
        content = self.content_folder() or self._ask_content_folder()
        if not content:
            return
        registry = self.projects.registry
        try:
            registry._check_name(name)
            root = os.path.join(content, pj.check_folder_name(name.strip()))
        except pj.ProjectError as err:
            return self._refused(err)
        tree = projectfolders.ace_tree(root)
        shown = "\n".join(os.path.relpath(f, content) for f in tree)
        made = set()
        for f in tree:                       # every folder made: the layout's own and their parents under the project's
            f = os.path.normpath(f)
            while f != os.path.normpath(root) and len(f) > len(os.path.normpath(root)):
                made.add(f)
                f = os.path.dirname(f)
        count = len(made)
        there = " (it is there already: what it holds is kept, and only what is missing is made)" \
            if os.path.isdir(root) else ""
        content_said, root_said = os.path.normpath(content), os.path.normpath(root)
        hint = pj.content_parent_hint(content)
        lead = ""
        if hint is not None:
            lead = (f"{content_said} looks like a content folder's own {self._hint_kind(content)} folder: a project made here "
                    f"would sit inside it. The content folder is probably {hint} "
                    "(Folders \u25b8 Server content folder).\n\n")
        # content_folder is a setting in the server's database, not a config file line
        # (ACEmulator/ACE @ aadedb3: PropertyManager.cs:677; /fetchstring and
        # /modifystring: AdminCommands.cs:4447 and 4459; a path with spaces needs double
        # quotes: CommandManager.cs:219-226)
        if not self._confirm_new_project(lead + f"Make the project \"{name.strip()}\" in {content_said}?\n\n"
                            f"Its folder {root_said}{there} is laid out as ACE lays out a content folder, "
                            f"with {count} folders in it.\n\n"
                            "Later, to try it in game: point the server's content_folder (a setting in "
                            "the server's database, not a line of Config.js) at this project's folder.", shown,
                            "The server's content_folder is a setting kept in the server's database, not a "
                            "line in a config file: in game, /fetchstring content_folder shows it and "
                            "/modifystring content_folder <path> changes it (a path with spaces goes inside "
                            "double quotes). The server's /import-sql reads <content folder>\\sql, not a "
                            "project's folder inside it: point content_folder at the project's folder to "
                            "import it, and use /import-sql-folders for weenies in the kind folders. The "
                            "json folders stay empty: the toolkit writes SQL."):
            return
        try:
            project, root, made = registry.content_project(name, content)
        except pj.ProjectError as err:
            return self._refused(err)
        # the current project through the door the Project menu uses: every
        # panel and the menu bar are told as when he picks it there
        self.projects.set_current(project.name)
        self.say(f"Made the project {project.name} in {native(root)}: {sum(1 for f in made if os.path.normpath(f) != os.path.normpath(root))} folders made in it. "
                 f"{project.name} is now the current project.")
        self.refresh(pick=project.name)
        self._queue([root])

    def _ask_content_folder(self):
        """The server content folder, asked for and set as the Folders menu sets it;
        "" (and a line saying why no project was made) when cancelled or refused."""
        none = "No project was made: a project needs a folder"
        where = "Set one in Folders \u25b8 Server content folder, then choose New project again."
        if self.places is None:
            self.say(f"{none}. {where}")
            return ""
        path = self.ask_folder("Choose or make the server content folder", "")
        if not path:
            self.say(f"{none}, and no server content folder was chosen. {where}")
            return ""
        from core import places as P
        try:
            self.places.set(P.CONTENT, path)
        except (ValueError, OSError) as err:
            self._refused(err)
            return ""
        got = self.content_folder()
        if not got:
            self.say(f"{none}: the server content folder was not set. {where}")
        return got

    @staticmethod
    def _hint_kind(content):
        """"json" when the folder is named json, else "sql" (the word the hint uses)."""
        return "json" if os.path.basename(os.path.normpath(content)).casefold() == "json" else "sql"

    def ask_adopt(self, found):
        """The folders ticked in the Adopt dialog (paths), or None for Cancel."""
        dlg = AdoptDialog(self, found)
        return dlg.ticked() if dlg.exec() == QDialog.Accepted else None

    def adopt_content(self):
        """A project of each folder in the content folder that looks like one, after
        a question listing them. Nothing on disk changes."""
        content = self.content_folder()
        if not content:
            return self.say("Set the server content folder first (Folders \u25b8 Server content folder).")
        found = pj.adoptable(self.projects.registry, content)
        if not found:
            hint = pj.content_parent_hint(content)
            if hint is not None:
                return self.say(f"{native(content)} looks like a content folder's own {self._hint_kind(content)} "
                                f"folder, not the content folder itself. Set Folders \u25b8 Server content "
                                f"folder to {hint}, then choose Adopt again.")
            return self.say(f"No folder in {native(content)} holds a sql or json folder that is not already "
                            "part of a project.")
        found = self.ask_adopt(found)
        if not found:
            return self.say("Nothing was ticked, so no project was made.")
        made, notes = self.projects.registry.adopt(found)
        self.say(f"Made {len(made)} project(s): {', '.join(made)}." + (" " + " ".join(notes) if notes else ""))
        if notes:
            self.tell("Not adopted", "\n".join(notes))
        self.refresh(pick=made[0] if made else None)
        self._queue([f for f in found if os.path.basename(os.path.normpath(f)) in made])

    def rename_project(self):
        name = self._need_project()
        if name is None:
            return
        new = self.ask_text("Rename project", "New name", name)
        if new is None or new == name:
            return
        try:
            project = self.projects.registry.rename_project(name, new)
        except pj.ProjectError as err:
            return self._refused(err)
        githubsync.rename_link(name, project.name)       # its GitHub repo goes with it
        self.refresh(pick=project.name)

    def ask_delete_project(self, name, folders):
        """(yes, also send its folders to the bin) for "Delete project…", or None."""
        dlg = QDialog(self)
        dlg.setWindowTitle("Delete project")
        lay = QVBoxLayout(dlg)
        text = QLabel(f"Take the project \"{name}\" out of the list? Its WCID, recipe and treasure "
                      "ranges go with it. Its folders and files are not touched unless you tick below.")
        text.setWordWrap(True)
        lay.addWidget(text)
        tick = QCheckBox("Also send its folders to the bin:\n" + "\n".join(native(f) for f in folders))
        tick.setEnabled(bool(folders))
        lay.addWidget(tick)
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(dlg.accept)
        box.rejected.connect(dlg.reject)
        lay.addWidget(box)
        return (True, tick.isChecked()) if dlg.exec() == QDialog.Accepted else None

    def remove_project(self):
        """"Delete project…": out of the registry, its ranges with it; its folders
        sent to the bin only when he ticks that (the bin, never deleted outright).
        The current project deleted makes "No project" current (the registry says so)."""
        name = self._need_project()
        if name is None:
            return
        folders = list(self.projects.registry.get(name).folders)
        got = self.ask_delete_project(name, folders)
        if not got:
            return
        for folder in folders:
            self.projects.drop_scan(folder)
        try:
            self.projects.registry.remove_project(name)
        except pj.ProjectError as err:
            return self._refused(err)
        githubsync.drop_link(name)                       # a new project of this name has no repo
        left = []
        if got[1]:
            for folder in folders:
                if os.path.isdir(folder) and not self.bin(folder):
                    left.append(folder)
        self.say(f"Deleted the project {name}." + (f" Its {len(folders)} folder(s) went to the bin."
                                                  if got[1] and not left else "")
                 + (" The bin would not take: " + ", ".join(native(f) for f in left) if left else ""))
        if left:
            self.tell("Not moved to the bin", "These folders were left where they are:\n\n" + "\n".join(native(f) for f in left))
        self.refresh()

    # ---- folders ----------------------------------------------------------------
    def assign_folder(self):
        name = self._need_project()
        if name is None:
            return
        folder = self.ask_folder(f"Folder to assign to {name}")
        if not folder:
            return
        registry = self.projects.registry
        inner = registry.absorbed_by(name, folder) if registry.inside_own(name, folder) is None else []
        if inner and not self.confirm("Assign folder", f"{native(folder)} holds folders already part of \"{name}\":\n\n"
                                      + "\n".join(native(f) for f in inner) + "\n\nAssign it in their place? Its files are read "
                                      "once; nothing on disk changes."):
            return
        try:
            path = registry.assign_folder(name, folder, absorb=bool(inner))
        except pj.ProjectError as err:
            return self._refused(err)
        for f in inner:
            self.projects.drop_scan(f)
        self.refresh()
        self._queue([path])

    def new_folder(self):
        name = self._need_project()
        if name is None:
            return
        parent = self.ask_folder("Where should the new folder go?")
        if not parent:
            return
        folder_name = self.ask_text("New folder", "Name of the new folder")
        if folder_name is None:
            return
        try:
            path = self.projects.registry.new_folder(parent, folder_name, name)
        except pj.ProjectError as err:
            return self._refused(err)
        self.say(f"Made {native(path)} and assigned it to {name}.")
        self.refresh()
        self._queue([path])

    def unassign_folder(self):
        name = self._need_project()
        item = self.folders.currentItem()
        if name is None:
            return
        if item is None:
            return self.say("Pick a folder in Folders and ranges first.")
        folder = item.data(Qt.UserRole)
        try:
            self.projects.registry.unassign_folder(name, folder)
        except pj.ProjectError as err:
            return self._refused(err)
        self.projects.drop_scan(folder)
        self.say(f"{native(folder)} is no longer part of {name}; the folder is still on disk.")
        self.refresh()

    def _picked_folder(self):
        """(project, folder picked in Folders and ranges), or None, said."""
        name = self._need_project()
        if name is None:
            return None
        item = self.folders.currentItem()
        if item is None:
            self.say("Pick a folder in Folders and ranges first.")
            return None
        return name, item.data(Qt.UserRole)

    def move_folder(self):
        """Give the picked folder to another project, in the registry alone."""
        got = self._picked_folder()
        if got is None:
            return
        name, folder = got
        others = [p.name for p in self.projects.registry.projects if p.name != name]
        if not others:
            return self.say("There is no other project to move it to.")
        pick = self.ask_choice("Move folder", f"Which project should {folder} belong to?", others)
        if pick is None:
            return
        try:
            self.projects.registry.move_folder(folder, others[pick])
        except pj.ProjectError as err:
            return self._refused(err)
        self.say(f"{native(folder)} is part of {others[pick]} now; nothing on disk changed.")
        self.refresh()

    def delete_folder(self):
        """Take the picked folder out of the project and send it to the bin, after a
        question; one the bin refuses stays assigned and is said."""
        got = self._picked_folder()
        if got is None:
            return
        name, folder = got
        if not self.confirm("Delete folder", f"Send {native(folder)}, with everything in it, to the system's bin, "
                            f"and take it out of \"{name}\"?\n\nIt is not deleted outright: it can be put "
                            "back from the bin."):
            return
        if os.path.isdir(folder) and not self.bin(folder):
            return self.tell("Not moved to the bin", f"The bin would not take {native(folder)}; it is still part of "
                             f"\"{name}\".")
        self.projects.registry.unassign_folder(name, folder)
        self.projects.drop_scan(folder)
        self.say(f"{native(folder)} went to the bin and is no longer part of {name}.")
        self.refresh()

    # ---- the current project (the Project menu's) ----------------------------------
    def _mark_current(self):
        """The list says which project is the current one; picking another in the
        list makes it the current one (`_picked_by_hand`)."""
        now = self.projects.current()
        for i in range(self.plist.count()):
            item = self.plist.item(i)
            mine = item.data(Qt.UserRole) == now
            item.setText(item.data(Qt.UserRole + 1) + ("  - current" if mine else ""))
            f = item.font()
            f.setBold(mine)
            item.setFont(f)
            item.setToolTip("The current project: every panel saves new things into it" if mine else
                            "Pick it, or choose it in the Project menu, to make it the one every panel "
                            "saves into")
        self.no_current.setVisible(now is None and self.plist.count() > 0)
        self.buttons["current"].setEnabled(self.current() is not None and self.current() != now)

    def make_current(self):
        name = self.current()
        if name is None:
            return
        self.projects.set_current(name)
        self.say(f"{name} is the current project: every panel saves new things into it.")

    def _project_changed(self, what):
        """The current project may have changed: the list
        follows the one current project, wherever it was changed."""
        if what == "current":
            self._follow_current()
        self._mark_current()

    def _follow_current(self):
        """Select the current project in the list and show it, as if picked there.
        No current project leaves the list as it is."""
        name = self.projects.current()
        if name is None or name == self.current():
            return
        for i in range(self.plist.count()):
            if self.plist.item(i).data(Qt.UserRole) == name:
                self._following = True
                try:
                    self.plist.setCurrentRow(i)      # tells _picked_by_hand, which sets nothing new
                finally:
                    self._following = False
                return

    def make_current_by_hand(self, _item=None):
        """A double-click on a project's row: it becomes the current project."""
        name = self.current()
        if name is not None and name != self.projects.current():
            self.projects.set_current(name)

    def _picked_by_hand(self):
        """Another project picked in the list: its tables, and the pages that show
        the picked project's events, quests, recipes and treasure."""
        # A single click only selects; a double-click
        # makes it current (`make_current_by_hand`), as the Project menu does. The answer is
        # -.
        self._project_picked()
        self._show_others(self.projects.survey)

    def _project_picked(self):
        name = self.current()
        self.shown = name
        if name is None:
            self.wmodel.set_rows([])
            self.folders.clear()
            self.rmodel.set_rows([])
            self.tree.clear()
            self.tree.hide()
            self.rangeline.set_full("")
            self.count.setText(NO_PROJECT_YET)
            return
        settings.save_value(K + "last", name)
        survey = self.projects.survey
        project = survey.project(name)
        self._fill_tree(survey, project)
        self._fill_weenies()
        fills = survey.fill(project.name)
        self.rangeline.set_full(survey.ranges_short(project.name))
        self.folders.clear()
        scanned = {norm for norm in self.projects.scans}
        missing = {pj.norm(f) for _p, f in survey.missing}
        for folder in project.folders:
            key = pj.norm(folder)
            note = ("  (not found on disk)" if key in missing else
                    "  (not read yet)" if key not in scanned else "")
            item = QListWidgetItem(folder + note)
            item.setData(Qt.UserRole, folder)
            self.folders.addItem(item)
        self.rmodel.set_rows([
            (f.range.first, f.range.last, f.range.note, f.used, f.size,
             "full" if f.next_free is None else f.next_free, f.elsewhere) for f in fills])
        self.rview.resizeColumnsToContents()
