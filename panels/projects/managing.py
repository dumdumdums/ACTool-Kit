"""Projects and their folders: a new project, adopting a content folder,
rename and delete; a folder assigned, made, moved, unassigned or sent to the bin;
and the current project (the Project menu's), and a project picked
in the list.

A part of `ProjectsPanel` (its methods, unchanged), split out of `view.py` with no
change in behaviour (`view.py`'s docstring says how the panel works).
"""
import os
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QLabel, QVBoxLayout
from core import githubsync
from core import projectblocks
from core import projectfolders
from core import projects as pj
from core.pathsay import said as native
from core import settings

from .common import K, NO_CURRENT, NO_PROJECT_YET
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
        out in the toolkit's own folders (which work with the server), after a short question (the folders to be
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
        content_said = os.path.normpath(content)
        hint = pj.content_parent_hint(content)
        lead = ""
        if hint is not None:
            lead = (f"{content_said} looks like a content folder's own {self._hint_kind(content)} folder: a project made here "
                    f"would sit inside it. The content folder is probably {hint} "
                    "(Folders \u25b8 Server content folder).\n\n")
        # the blocks each kind would get (Project \u25b8 New project ranges\u2026, core/projectblocks.py),
        # worked out before the question so it can show them; _confirm_new_project adds them
        self.new_project_ranges = [self._more_range(p) if p.block is None else p
                                   for p in projectblocks.plan(self.projects)]
        # content_folder is a setting in the server's database, not a config file line
        # (ACEmulator/ACE @ aadedb3: PropertyManager.cs:677; /fetchstring and
        # /modifystring: AdminCommands.cs:4447 and 4459; a path with spaces needs double
        # quotes: CommandManager.cs:219-226)
        if not self._confirm_new_project(lead + f"Make the project \"{name.strip()}\" in {content_said}?\n"
                            "AC Toolkit will automatically organize everything into sub folders.\n\n"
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
        given = projectblocks.give(registry, project.name, self.new_project_ranges)
        # the current project through the door the Project menu uses: every
        # panel and the menu bar are told as when he picks it there
        self.projects.set_current(project.name)
        self.say(f"Made the project {project.name} in {native(root)}: {sum(1 for f in made if os.path.normpath(f) != os.path.normpath(root))} folders made in it. "
                 f"{project.name} is now the current project." + (" " + projectblocks.given_text(given) if given else ""))
        self.refresh(pick=project.name)
        self._queue([root])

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
            said = (f"No folder in {native(content)} holds a sql or json folder that is not already "
                    "part of a project.")
            stray = pj.misplaced_in_content(content)
            if stray:
                said += (" These look like projects put inside the content folder's own sql or json "
                         "folder, where ACE never reads them: " + ", ".join(native(f) for f in stray)
                         + f". Move each into {native(content)}, then choose Adopt again.")
            return self.say(said)
        found = self.ask_adopt(found)
        if not found:
            return self.say("Nothing was ticked, so no project was made.")
        made, notes = self.projects.registry.adopt(found)
        self.say(f"Made {len(made)} project(s): {', '.join(made)}." + (" " + " ".join(notes) if notes else ""))
        if notes:
            self.tell("Not adopted", "\n".join(notes))
        self.refresh(pick=made[0] if made else None)
        self._queue([f for f in found if os.path.basename(os.path.normpath(f)) in made])

    def move_into_content(self):
        """Project \u25b8 "Move into the content folder…": asks which project, then shows every file that moves and where, every file that
        stays and every folder that goes to the bin (`projectfolders.listing`; his: "make
        sure they know what's being moved"), and only on Move moves the files into
        `<content folder>\\<its folder's name>`, sorted into the sub folders the toolkit makes
        (`core.projectfolders.move_plan`). The project's folders become the one folder.
        Refused, with nothing moved, while any panel holds unsaved work (a later save
        would write the old place again), for a project kept on GitHub (its clone is its
        folder), and wherever the plan is."""
        content = self.content_folder()
        if not content:
            return self.say("Set the server content folder first (Folders \u25b8 Server content folder).")
        registry = self.projects.registry
        picked = self.current()
        names = sorted((p.name for p in registry.projects), key=lambda n: (n != picked, n.casefold()))
        if not names:
            return self.say("There is no project to move. Make one with New project, or Adopt the content folder.")
        shown = []
        for n in names:
            root = projectfolders.root_of(registry.get(n))
            shown.append(f"{n}  \u2014  {native(root)}" if root else f"{n}  \u2014  (no folder)")
        pick = self.ask_choice("Move into the content folder",
                               f"Which project should be moved into {native(content)}?", shown)
        if pick is None:
            return
        name = names[pick]
        pending = self.unsaved.pending() if self.unsaved is not None else []
        if pending:
            return self.tell("Not done", "Save or discard your unsaved work first, so nothing is saved to "
                             "the old place afterwards:\n\n" + self.unsaved.said(pending))
        if githubsync.link_of(name) is not None:
            return self._refused(pj.ProjectError(f"\"{name}\" is kept on GitHub: its files live in its clone, "
                                                 "so they are not moved."))
        project = registry.get(name)
        plan = projectfolders.move_plan(project, content, registry)
        if plan.refused:
            return self._refused(pj.ProjectError(plan.refused))
        if plan.done:
            return self.say(f"\"{name}\" is sorted into AC Toolkit's sub folders already, in "
                            f"{native(plan.target)}.")
        if not self.ask_move(f"Move {len(plan.moves)} file(s) of \"{name}\" into {native(plan.target)}, sorted into "
                             "AC Toolkit's sub folders? Every file and where it goes is listed below; "
                             "nothing moves until you press Move.",
                             projectfolders.listing(plan, projectfolders.root_of(project))):
            return
        root = projectfolders.root_of(project)
        done, failed = projectfolders.carry_out(plan)
        moved = {k: v for k, v in projectfolders.mapped(plan, project, root).items()
                 if not failed or k in {projectfolders._key(s) for s, _d in done}}
        self.projects.registry.moved_into(name, plan.target, plan.olds, moved, keep_olds=bool(failed))
        binned = [d for d in projectfolders.left_empty(plan) if self.bin(d)] if not failed else []
        for f in plan.olds:
            self.projects.drop_scan(f)
        self.refresh(pick=name)
        self._queue(list(self.projects.registry.get(name).folders))
        if failed:
            return self.tell("Stopped part-way", f"{len(done)} of {len(plan.moves)} file(s) moved before this "
                             f"one failed:\n\n{failed}\n\nThe old folders are still part of \"{name}\" beside "
                             f"{native(plan.target)}, so every file is read wherever it is.")
        self.say(f"Moved {len(done)} file(s) of {name} into {native(plan.target)}"
                 + (f"; {len(binned)} empty folder(s) went to the bin." if binned else "."))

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
         "move": self.move_folder, "delfolder": self.delete_folder}[key]()
        return ""

    def _choose_folder(self, title, label):
        """(project, folder) of the shown project's folders, asked for by name: each as
        Folders and ranges shows it, the one picked there first. None when cancelled or
        there is none, said."""
        name = self._need_project()
        if name is None:
            return None
        rows = [(self.tree.topLevelItem(i).text(0), self.tree.topLevelItem(i).data(0, Qt.UserRole)[0])
                for i in range(self.tree.topLevelItemCount())]
        if not rows:
            self.say(f"\"{name}\" has no folder.")
            return None
        first = pj.norm(self.picked_folder[0]) if self.picked_folder is not None else None
        rows.sort(key=lambda r: pj.norm(r[1]) != first)
        pick = self.ask_choice(title, label.format(name=name), [text for text, _f in rows])
        if pick is None:
            return None
        return name, rows[pick][1]

    def unassign_folder(self):
        """Project \u25b8 Project folders \u25b8 Unassign…: asks which of the project's folders to take out; the folder stays on disk."""
        got = self._choose_folder("Unassign", "Which folder should be taken out of \"{name}\"? It stays on disk.")
        if got is None:
            return
        name, folder = got
        try:
            self.projects.registry.unassign_folder(name, folder)
        except pj.ProjectError as err:
            return self._refused(err)
        self.projects.drop_scan(folder)
        self.say(f"{native(folder)} is no longer part of {name}; the folder is still on disk.")
        self.refresh()

    def move_folder(self):
        """Project \u25b8 Project folders \u25b8 Move a folder to another project…: asks which folder, of every
        project's, then which project it should belong to; in the registry alone. The
        folder picked in Folders and ranges is offered first, then the rest of the
        shown project's, then every other project's, each with its project's name."""
        registry = self.projects.registry
        if len(registry.projects) < 2:
            return self.say("There is no other project to move a folder to.")
        rows = registry.all_folders()
        if not rows:
            return self.say("No project has a folder to move.")
        shown = self.current()
        first = pj.norm(self.picked_folder[0]) if self.picked_folder is not None else None
        rows.sort(key=lambda r: (pj.norm(r[1]) != first, r[0] != shown))
        pick = self.ask_choice("Move folder", "Which folder should be moved to another project?",
                               [f"{native(f)}  (in {n})" for n, f in rows])
        if pick is None:
            return
        name, folder = rows[pick]
        others = [p.name for p in registry.projects if p.name != name]
        pick = self.ask_choice("Move folder", f"Which project should {native(folder)} belong to? It is part "
                               f"of \"{name}\" now.", others)
        if pick is None:
            return
        try:
            self.projects.registry.move_folder(folder, others[pick])
        except pj.ProjectError as err:
            return self._refused(err)
        self.say(f"{native(folder)} is part of {others[pick]} now; nothing on disk changed.")
        self.refresh()

    def delete_folder(self):
        """Project \u25b8 Project folders \u25b8 Delete folder… (to the bin): asks which of the project's folders
        (`_choose_folder`), then asks again before it goes; taken out of the project and sent to the bin, never deleted outright.
        One the bin refuses stays assigned and is said."""
        got = self._choose_folder("Delete folder", "Which folder of \"{name}\" should go to the bin?")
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
        self.no_current.setText(NO_CURRENT if self.plist.count() else NO_PROJECT_YET)
        self.no_current.setVisible(now is None)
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
