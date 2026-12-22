"""Projects and their folders: a new project (the New project window, which also makes one of a
folder already there and finds the projects in the content folder),
rename, delete and merge, a project moved to another location; a folder assigned, made, moved, unassigned or sent to the bin;
and the current project (the Project menu's), and a project picked
in the list.

A part of `ProjectsPanel` (its methods, unchanged), split out of `view.py` with no
change in behaviour (`view.py`'s docstring says how the panel works).
"""
import os
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QLabel, QVBoxLayout
from core.counting import counted
from core import githubsync
from core import projectblocks
from core import projectfolders
from core import projects as pj
from core.pathsay import said as native
from core import settings

from .common import K, NO_CURRENT, NO_PROJECT_YET
from .questions import AdoptDialog, LocationDialog, NewProjectDialog

# where the sentences that once said "choose Adopt again" now send the user
FIND_AGAIN = "Project \u25b8 New project\u2026 \u25b8 Find projects in the server content folder\u2026 again"

REPO_LEFT = "{name} is renamed, but its GitHub repo could not be kept under the new name: {why}. Use Attach to a repo\u2026 again."
MOVED_NOT_KEPT = ("The {n} of \"{name}\" moved into {target}, but the project list could not be saved, so it "
                  "still names the old folder: {why}\n\nAdd {target} to the project with Assign\u2026 on the Project tab.")


class Managing:
    # ---- projects -------------------------------------------------------------
    def content_folder(self):
        """The server content folder set in the Folders menu, or "" (`core/places.py`)."""
        if self.places is None:
            return ""
        from core import places as P
        return self.places.get(P.CONTENT) or ""

    def new_project(self, tail=""):
        """Project ▸ New project… and the Project tab's "+ New project…": one window
        (`ask_new_project`, `questions.NewProjectDialog`) in place of the chain of questions it
        replaced, and nothing made until Create. A new, empty project gets its folder, with the sub
        folders the toolkit makes (which work with the server), where the window says: by itself
        `<server content folder>\\<name>` (`Registry.content_project`, as New project always did),
        anywhere by Browse… (`Registry.project_at`). One made from a folder already there takes that
        folder as it is, nothing on disk made or moved (`Registry.adopt_folder`). Either way the
        ranges Overall project ranges gives are added (`core/projectblocks.py`), it becomes the
        current project when ticked, a line says what was made, and its folder is read. No server
        content folder is needed: the window offers to set one."""
        # the blocks each kind would get (Project ▸ Overall project ranges…, core/projectblocks.py),
        # shown in the window; a kind with none left is asked about there (_more_range), not before
        self.new_project_ranges = projectblocks.plan(self.projects)
        got = self.ask_new_project()
        if got is None:
            return
        how, name, folder, current = got
        registry, content = self.projects.registry, self.content_folder()
        try:
            if how == "folder":
                project, root = registry.adopt_folder(name, folder, content)
                made = None
            else:
                project, root, made = registry.project_at(name, folder, content)
        except pj.ProjectError as err:
            return self._refused(err)
        given = projectblocks.give(registry, project.name, self.new_project_ranges)
        # the current project through the door the Project menu uses: every
        # panel and the menu bar are told as when he picks it there
        if current:
            self.projects.set_current(project.name)
        if made is None:
            said = f"Made the project {project.name} from {native(root)}; nothing on disk was made or moved."
            if not content or not pj.norm(root).startswith(pj.norm(content).rstrip(os.sep) + os.sep):
                said += (" To keep it in the server content folder, Project ▸ Project folders ▸ "
                         "Change project location… moves it there.")
        else:
            n = sum(1 for f in made if os.path.normpath(f) != os.path.normpath(root))
            said = f"Made the project {project.name} in {native(root)}: {n} folders made in it."
        said += (f" {project.name} is now the current project." if current else "") \
            + (" " + projectblocks.given_text(given) if given else "")
        if tail and isinstance(tail, str):      # started from Home (friction 16): its pointer on, and returned to say
            said += " " + tail
        else:
            tail = ""
        self.say(said)
        self._result = said                     # kept in front of the reading's sum-up (`_lead`), not said over at once
        self.refresh(pick=project.name)
        self._queue([root])
        return said if tail else None

    def new_project_dialog(self):
        """The New project window (`questions.NewProjectDialog`), built and not shown: its checks
        from `Registry.check_place`, its Browse… from `ask_folder`, its ranges from
        `new_project_ranges`, Find projects… from `adopt_content`."""
        if getattr(self, "new_project_ranges", None) is None:
            self.new_project_ranges = projectblocks.plan(self.projects)
        registry = self.projects.registry

        def check(how, name, folder):
            try:
                registry.check_place(name, folder, self.content_folder(), existing=how == "folder")
            except pj.ProjectError as err:
                return str(err)
            return ""

        def more(at):
            self.new_project_ranges[at] = self._more_range(self.new_project_ranges[at])

        def find():
            made = self.adopt_content()
            return bool(made), ("" if made else self.said)

        return NewProjectDialog(self, self.content_folder(), check, lambda: self.new_project_ranges, more,
                                lambda title, start: self.ask_folder(title, start), self._ask_content_folder, find,
                                self.new_project_details, self._content_hint,
                                lambda space, a, b: projectblocks.new_range_fault(registry, space, a, b))

    def ask_new_project(self):
        """(how, name, folder, current) from the New project window on Create, or None. A test replaces it."""
        dlg = self.new_project_dialog()
        got = dlg.values() if dlg.exec() == QDialog.Accepted else None
        dlg.deleteLater()
        return got

    def _content_hint(self, content):
        """The warning when the server content folder looks like a content folder's own sql or json
        folder (`pj.content_parent_hint`): a project made there would sit inside it. "" otherwise."""
        hint = pj.content_parent_hint(content)
        if hint is None:
            return ""
        return (f"{native(content)} looks like a content folder's own {self._hint_kind(content)} folder: a project "
                f"made here would sit inside it. The content folder is probably {native(hint)} "
                "(Folders ▸ Server content folder).")

    def new_project_details(self, root):
        """What "Show the folders that will be made" shows for a new, empty project at `root`: every
        folder to be made comes first, then the one thing to do for the server and the server's note."""
        tree = projectfolders.ace_tree(root)
        up = os.path.dirname(os.path.normpath(root))
        shown = "\n".join(native(os.path.relpath(f, up)) for f in tree)
        # content_folder is a setting in the server's database, not a config file line
        # (ACEmulator/ACE @ aadedb3: PropertyManager.cs:677; /fetchstring and
        # /modifystring: AdminCommands.cs:4447 and 4459; a path with spaces needs double
        # quotes: CommandManager.cs:219-226)
        return ("The folders that will be made:\n" + shown + "\n\n"
                "AC Toolkit will automatically organize everything into sub folders.\n\n"
                "Later, to try it in game: point the server's content_folder (a setting in "
                "the server's database, not a line of Config.js) at this project's folder.\n\n"
                "The server's content_folder is a setting kept in the server's database, not a "
                "line in a config file: in game, /fetchstring content_folder shows it and "
                "/modifystring content_folder <path> changes it (a path with spaces goes inside "
                "double quotes). The server's /import-sql reads <content folder>\\sql, not a "
                "project's folder inside it: point content_folder at the project's folder to "
                "import it, and use /import-sql-folders for weenies in the kind folders. The "
                "json folders stay empty: the toolkit writes SQL.")

    def _more_range(self, planned):
        """A kind with no free block left for a new project: asked; Yes
        asks for the range's numbers, keeps it for every new project
        (`projectblocks.add_range`) and finds the block in it. No, or no numbers, leaves
        the kind with no range, as `planned` says."""
        if not self.ask_more_range(planned):
            return planned

        def has_block(first, last):
            return projectblocks.find_block(self.projects, planned.space, [(first, last)], planned.size) is not None
        got = self.more_range_numbers(planned.space, planned.size, has_block)
        if got is None:
            return planned
        projectblocks.add_range(planned.space, *got)
        ranges = planned.ranges + [tuple(got)]
        return projectblocks.Planned(planned.space, ranges, planned.size,
                                     projectblocks.find_block(self.projects, planned.space, ranges, planned.size))

    def _ask_content_folder(self):
        """The server content folder, asked for and set as the Folders menu sets it (the New project
        window's "Set the server content folder…"); "" when cancelled, or refused (said)."""
        if self.places is None:
            return ""
        path = self.ask_folder("Choose or make the server content folder", "")
        if not path:
            return ""
        from core import places as P
        try:
            self.places.set(P.CONTENT, path)
        except (ValueError, OSError) as err:
            self._refused(err)
            return ""
        return self.content_folder()

    @staticmethod
    def _hint_kind(content):
        """"json" when the folder is named json, else "sql" (the word the hint uses)."""
        return "json" if os.path.basename(os.path.normpath(content)).casefold() == "json" else "sql"

    def ask_adopt(self, found):
        """The folders ticked in the Adopt dialog (paths), or None for Cancel."""
        dlg = AdoptDialog(self, found)
        return dlg.ticked() if dlg.exec() == QDialog.Accepted else None

    def adopt_content(self):
        """The New project window's "Find projects in the server content folder…": a project of each folder in
        the content folder that looks like one, after a question listing them. Nothing on disk changes.
        Returns the names of the projects made ([] when none; what happened is said)."""
        content = self.content_folder()
        if not content:
            self.say("Set the server content folder first (Folders \u25b8 Server content folder).")
            return []
        found = pj.adoptable(self.projects.registry, content)
        if not found:
            hint = pj.content_parent_hint(content)
            if hint is not None:
                self.say(f"{native(content)} looks like a content folder's own {self._hint_kind(content)} "
                         f"folder, not the content folder itself. Set Folders \u25b8 Server content "
                         f"folder to {hint}, then choose {FIND_AGAIN}.")
                return []
            said = (f"No folder in {native(content)} holds a sql or json folder that is not already "
                    "part of a project.")
            stray = pj.misplaced_in_content(content)
            if stray:
                said += (" These look like projects put inside the content folder's own sql or json "
                         "folder, where ACE never reads them: " + ", ".join(native(f) for f in stray)
                         + f". Move each into {native(content)}, then choose {FIND_AGAIN}.")
            self.say(said)
            return []
        found = self.ask_adopt(found)
        if not found:
            self.say("Nothing was ticked, so no project was made.")
            return []
        made, notes = self.projects.registry.adopt(found)
        self.say(f"Made {counted(len(made), 'project')}: {', '.join(made)}." + (" " + " ".join(notes) if notes else ""))
        if notes:
            self.tell("Not adopted", "\n".join(notes))
        self.refresh(pick=made[0] if made else None)
        self._queue([f for f in found if os.path.basename(os.path.normpath(f)) in made])
        return made

    def location_dialog(self, names, current):
        """The "Move a project to another location" window (`questions.LocationDialog`),
        built and not shown: its plans come from `core.projectfolders.location_plan`, its
        Browse… from `ask_folder`."""
        registry = self.projects.registry
        content = self.content_folder()
        return LocationDialog(
            self, names, current,
            folders_of=lambda n: list(registry.get(n).folders),
            content_for=lambda n: projectfolders.content_target(registry.get(n), content),
            plan_for=lambda n, t, s: projectfolders.location_plan(registry.get(n), t, content, s, registry),
            browse=lambda start: self.ask_folder("Move the project to", start or content))

    def ask_location(self, names, current):
        """(project, target, sort) from the window on Move, or None. A test replaces it."""
        dlg = self.location_dialog(names, current)
        got = dlg.values() if dlg.exec() == QDialog.Accepted else None
        dlg.deleteLater()
        return got

    def change_location(self):
        """Project \u25b8 Project folders \u25b8 "Change project location…": the window
        (`ask_location`) asks which project, the current one first, and where to; it lists
        each folder and where it lands, every file behind "Show every file". Only on Move
        are the files moved (`core.projectfolders.location_plan`, `carry_out`): as they are,
        the main folder becoming the target and each further folder landing inside it under
        its own name; or, ticked, sorted into the sub folders the toolkit makes (with "Use
        the server content folder", what "Move into the content folder…" did). The
        project's folders become the one folder, its reference marks following their files;
        the emptied old folders go to the bin. Refused, with nothing moved, while any panel
        holds unsaved work (a later save would write the old place again), for a project
        kept on GitHub (its clone is its folder), and wherever the plan is. A failure
        part-way keeps what moved where it is and the old folders in the project. The place
        may be a folder that holds things already: they stay as they are, are
        never written over (a clash refuses the move first), and are read as the project's
        after; the lines said, and "Stopped part-way", say so."""
        registry = self.projects.registry
        current = self.projects.current()          # marked "(the current project)"; with none, the one picked here first
        first = current or self.current()
        names = sorted((p.name for p in registry.projects), key=lambda n: (n != first, n.casefold()))
        if not names:
            return self.say("There is no project to move. Make one with Project \u25b8 New project\u2026")
        pending = self.unsaved.pending() if self.unsaved is not None else []
        if pending:
            return self.tell("Not done", "Save or discard your unsaved work first, so nothing is saved to "
                             "the old place afterwards:\n\n" + self.unsaved.said(pending))
        got = self.ask_location(names, current)
        if got is None:
            return
        name, target, sort = got                     # the window is modal: nothing was edited meanwhile
        if githubsync.link_of(name) is not None:
            return self._refused(pj.ProjectError(f"\"{name}\" is kept on GitHub: its files live in its clone, "
                                                 "so they are not moved."))
        project = registry.get(name)
        plan = projectfolders.location_plan(project, target, self.content_folder(), sort, registry)
        if plan.refused:
            return self._refused(pj.ProjectError(plan.refused))
        if plan.done:
            return self.say(f"\"{name}\" is sorted into AC Toolkit's sub folders already, in {native(plan.target)}."
                            if sort else f"\"{name}\" is in {native(plan.target)} already: there is nothing to move.")
        done, failed = projectfolders.carry_out(plan)
        moved = {k: v for k, v in projectfolders.mapped(plan, project, plan.root).items()
                 if not failed or k in {projectfolders._key(s) for s, _d in done}}
        try:
            self.projects.registry.moved_into(name, plan.target, plan.olds, moved, keep_olds=bool(failed))
        except pj.ProjectError as err:
            return self.tell("Not done", MOVED_NOT_KEPT.format(
                n=counted(len(done), "file"), name=name, target=native(plan.target), why=err))
        binned = [d for d in projectfolders.left_empty(plan) if self.bin(d)] if not failed else []
        for f in plan.olds:
            self.projects.drop_scan(f)
        self.refresh(pick=name)
        self._queue(list(self.projects.registry.get(name).folders))
        if failed:
            return self.tell("Stopped part-way", f"{len(done)} of {counted(len(plan.moves), 'file')} moved before this "
                             f"one failed:\n\n{failed}\n\nThe old folders are still part of \"{name}\" beside "
                             f"{native(plan.target)}, so every file is read wherever it is."
                             + (f" Nothing that was in {native(plan.target)} before was touched." if plan.existing else ""))
        self.say(f"Moved {counted(len(done), 'file')} of {name} to {native(plan.target)}"
                 + (", sorted into AC Toolkit's sub folders" if sort else "")
                 + (f"; {counted(len(binned), 'empty folder')} went to the bin" if binned else "")
                 + (f"; the {counted(plan.existing, 'thing')} already there "
                    f"{'stays as it was and is' if plan.existing == 1 else 'stay as they were and are'} "
                    f"read as part of {name} now." if plan.existing else "."))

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
        try:
            githubsync.rename_link(name, project.name)       # its GitHub repo goes with it
        except OSError as err:
            self.tell("Not remembered", REPO_LEFT.format(name=project.name, why=err.strerror or err))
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
        try:
            self.projects.registry.remove_project(name)
        except pj.ProjectError as err:
            return self._refused(err)
        for folder in folders:
            self.projects.drop_scan(folder)
        try:
            githubsync.drop_link(name)                       # a new project of this name has no repo
        except OSError:
            pass                                         # only a project of the same name would meet it
        left = []
        if got[1]:
            for folder in folders:
                if os.path.isdir(folder) and not self.bin(folder):
                    left.append(folder)
        self.say(f"Deleted the project {name}." + (f" Its {counted(len(folders), 'folder')} went to the bin."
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
            path = registry.assign_folder(name, folder, absorb=bool(inner), content=self.content_folder())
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
            path = self.projects.registry.new_folder(parent, folder_name, name, content=self.content_folder())
        except pj.ProjectError as err:
            return self._refused(err)
        self.say(f"Made {native(path)} and assigned it to {name}.")
        self.refresh()
        self._queue([path])

    def folder_from_menu(self, key):
        """A row of the menu bar's Project \u25b8 Folders (`core.handoff.FOLDER_ROWS`), done
        here for the current project: it is picked in the list first (the panel follows
        it anyway). With no current project, the one picked here."""
        now = self.projects.current()
        if now is not None and now != self.current():
            self.refresh(pick=now)
        {"assign": self.assign_folder, "newfolder": self.new_folder, "unassign": self.unassign_folder,
         "move": self.move_folder, "location": self.change_location}[key]()
        return ""

    def unassign_folder(self):
        """Project \u25b8 Project folders \u25b8 Unassign folder for current project…, and the panel's
        Unassign…: which project, which of its folders (each as Folders
        and ranges shows it, the one picked there first), and a tick to send it to the bin
        as well. Unticked, the folder leaves the project and stays on disk. Ticked, one more
        question, then it goes to the system's bin and out of the project, never deleted
        outright; one the bin refuses stays assigned and is said."""
        registry = self.projects.registry
        if not registry.projects:
            return self._need_project()
        start = self.current()            # the current project: the list follows it
        first = pj.norm(self.picked_folder[0]) if self.picked_folder is not None else None
        choices = []
        for p in registry.projects:
            rows = self._folders_as_shown(p.name)
            if p.name == self.current():
                rows.sort(key=lambda r: pj.norm(r[1]) != first)
            choices.append((p.name, rows))
        if not any(rows for _n, rows in choices):
            return self.say("No project has a folder.")
        got = self.ask_unassign(choices, start)
        if got is None:
            return
        name, folder, to_bin = got
        if to_bin:
            return self._bin_folder(name, folder)
        try:
            registry.unassign_folder(name, folder)
        except pj.ProjectError as err:
            return self._refused(err)
        self.projects.drop_scan(folder)
        self.say(f"{native(folder)} is no longer part of {name}; the folder is still on disk.")
        self.refresh()

    def _bin_folder(self, name, folder):
        """Unassign a folder with its tick on: asks once more, naming it, then sends it to the
        bin and takes it out of the project (what "Delete folder… (to the bin)" did, his,
        Nov 30: "a confirmation prompt after")."""
        if not self.confirm("Send to the bin", f"Send {native(folder)}, with everything in it, to the system's bin, "
                            f"and take it out of \"{name}\"?\n\nIt is not deleted outright: it can be put "
                            "back from the bin."):
            return
        if os.path.isdir(folder) and not self.bin(folder):
            return self.tell("Not moved to the bin", f"The bin would not take {native(folder)}; it is still part of "
                             f"\"{name}\".")
        try:
            self.projects.registry.unassign_folder(name, folder)
        except pj.ProjectError as err:
            return self._refused(err, f"{native(folder)} went to the bin, but is still listed as part of {name}.")
        self.projects.drop_scan(folder)
        self.say(f"{native(folder)} went to the bin and is no longer part of {name}.")
        self.refresh()

    def move_folder(self):
        """Project \u25b8 Project folders \u25b8 Move a folder or merge projects…, and the panel's row; in the registry alone, nothing on disk moves. Moving
        one folder offers every project's: the one picked in Folders and ranges first, then
        the rest of the shown project's, then every other project's, each with its project's
        name. Merging (`_merge`) moves every folder and range of one project into another."""
        registry = self.projects.registry
        if len(registry.projects) < 2:
            return self.say("There is no other project to move a folder to.")
        rows = registry.all_folders()
        shown = self.current()
        first = pj.norm(self.picked_folder[0]) if self.picked_folder is not None else None
        rows.sort(key=lambda r: (pj.norm(r[1]) != first, r[0] != shown))
        folders = [(n, f, f"{native(f)}  (in {n})") for n, f in rows]
        projects = [(p.name, list(p.folders),
                     [f"Range of {space}: {r.text(space)}" for space in pj.SPACES for r in p.ranges_of(space)])
                    for p in registry.projects]
        got = self.ask_move_folder(folders, projects, shown)
        if got is None:
            return
        how, what, into = got
        if how == "merge":
            return self._merge(what, into)
        try:
            registry.move_folder(what, into)
        except pj.ProjectError as err:
            return self._refused(err)
        self.say(f"{native(what)} is part of {into} now; nothing on disk changed.")
        self.refresh()

    def _merge(self, source, into):
        """Every folder and range of `source` becomes `into`'s and `source` leaves the list
        (`Registry.merge_projects`, which refuses what it cannot hold); `into` becomes the
        current project when `source` was. Refused, with nothing changed, when `source` is
        kept on GitHub: its repo would be left attached to no project.
        No question about unsaved work, as Delete project… asks none."""
        if githubsync.link_of(source) is not None:
            return self._refused(pj.ProjectError(
                f"\"{source}\" is kept on GitHub, so it cannot be merged into another project: detach it from "
                "its repo first (GitHub pane). Nothing was changed."))
        was_current = self.projects.current() == source
        try:
            said = self.projects.registry.merge_projects(source, into)
        except pj.ProjectError as err:
            return self._refused(err)
        if was_current:
            self.projects.set_current(into)
        self.say(f"Merged {source} into {into}: its folders and ranges are {into}'s now and {source} has left the "
                 "list; nothing on disk changed." + ("" if not said else " " + " ".join(said))
                 + (f" {into} is now the current project." if was_current else ""))
        self.refresh(pick=into)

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
            item.setToolTip("The current project: every tab saves new things into it" if mine else
                            "Pick it, or choose it in the Project menu, to make it the one every tab saves "
                            "into")
        self.no_current.setText(NO_CURRENT if self.plist.count() else NO_PROJECT_YET)
        self.no_current.setVisible(now is None)
        self.buttons["current"].setEnabled(self.current() is not None and self.current() != now)

    def make_current(self):
        name = self.current()
        if name is None:
            return
        self.projects.set_current(name)
        self.say(f"{name} is the current project: every tab saves new things into it.")

    def _project_changed(self, what):
        """The current project may have changed: the list
        follows the one current project, wherever it was changed."""
        if what == "current":
            self._follow_current()
        else:
            self._told_timer.start()         # a project, folder, range or mark changed, here or elsewhere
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
        """Another project picked in the list: its folders, and the rows that follow the project
        picked (Make this the current project is greyed for the current one)."""
        # A single click only selects; a double-click
        # makes it current (`make_current_by_hand`), as the Project menu does. The answer is
        # -.
        self._project_picked()
        self._mark_current()

    def _project_picked(self):
        name = self.current()
        self.shown = name
        if name is None:
            self.tree.clear()
            self.picked_folder = None
            return
        settings.save_value(K + "last", name)
        survey = self.projects.survey
        self._fill_tree(survey, survey.project(name))
