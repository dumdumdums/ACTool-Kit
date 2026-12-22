"""The landblock's file: opened, saved into the project, the project's version, the
File menu's rows and the window closing, the SQL written, and the server's GUIDs
already taken (`view.py`'s docstring, "A landblock file in, and saved into the
project", says how).

A part of `PlacementPanel` (its methods, unchanged), split out of `view.py` with no
change in behaviour.
"""
import copy
import os

from PySide6.QtWidgets import QFileDialog, QInputDialog, QMessageBox

from core.counting import counted
from core.prompts import warning_box
from core import baseace, newgen, placealone, placeedit, placement, projectfolders, settings
from core.landblock import landblockfiles
from core.fileact import may_reload

from .common import (BACK_TO, BACK_TO_INSTANCES, CHANGED_MARK, GEN_SAVE_ELSEWHERE, GENERATOR, INCLUDE_BASE,
                     INSTANCES, K, LOOK_BASE, LOOKING, MAKE_COPY_NO_PROJECT, native, ONLY_OWN, ONLY_OWN_WORDS, OPEN_FILE_LABEL,
                     SAVE_ALL, SAVE_ALL_WORDS, SAVE_ANYWAY, SAVE_AS_TIP, SAVE_TIP, SELECT)


class LandblockFile:
    # ---- a landblock's file: opened, saved into the project, the project's version ----
    def ask_landblock_file(self):
        """A landblock file to open: the file dialog, in the current project's
        landblocks folder when it has one, else the folder last loaded from."""
        start = landblockfiles.folder_of(self.projects.current_project()) \
            if self.projects is not None else None
        if not start or not os.path.isdir(start):
            start = settings.load_value(K + "sqldir", "") or ""
        path, _ = QFileDialog.getOpenFileName(self, OPEN_FILE_LABEL[:-1], start,
                                              "SQL (*.sql);;All files (*)")
        return path

    def ask_project(self, names):
        """Which project to save into, from the Project menu's list; None to stop."""
        name, ok = QInputDialog.getItem(
            self, "Save into which project?",
            "There is no current project. Save into (it becomes the current project):",
            names, 0, False)
        return name if ok and name else None

    def _dropped(self, paths):
        """Files dropped on the map: the first opened as "Open a landblock file…" does."""
        if self.gate_said():
            self.say(self.gate_said())
            return
        self.open_landblock_file(paths[0])
        if len(paths) > 1:
            self.say(self.said + f"; {counted(len(paths) - 1, 'more file')} dropped were not opened")

    def open_landblock_file(self, path=None):
        """Open a landblock's SQL file and show that landblock with it: its rows replace
        whatever was loaded for that landblock (the file replaces the whole landblock
        on the server, LandblockInstanceWriter.cs:23-26). A file with rows on several
        landblocks opens the first and says so."""
        path = native(path or self.ask_landblock_file())
        if not path:
            return
        name = os.path.basename(path)
        got = placement.read_files([path])
        lbs = landblockfiles.landblocks_of(got)
        emptied = [] if lbs else landblockfiles.emptied_landblocks(path)
        if emptied:                  # only its DELETE: that landblock, with nothing on it
            lb = emptied[0]
            if not self._may_drop(f"open {name} in its place"):
                return
            settings.save_value(K + "sqldir", os.path.dirname(path))
            self.building = self.stashed = None
            self._drop_own([lb])
            self.own.merge(got)
            self.open_landblock(lb)
            self.base_off.add(lb)        # the file empties the whole landblock: Base ACE's rows too
            self.opened_empty[lb] = path   # the header names it, nothing placed
            self.landblock_files[lb] = path
            self._recompose()
            self._fill_generators()
            self.building = None
            self.relayout()
            self._edited()
            self.say(f"Opened {name}: landblock {self.dungeon_names.label(lb)} with nothing placed "
                     f"on it; saving it empties the landblock on the server")
            return
        if not lbs:
            why = f": {got.problems[0]}" if got.problems else ""
            self.say(f"{name} places no landblock instances, so it opens no landblock{why}. "
                     "Weenie files with generator rows are read with File \u25b8 Load SQL\u2026")
            return
        lb = lbs[0]
        if not self._may_drop(f"open {name} in its place"):
            return
        settings.save_value(K + "sqldir", os.path.dirname(path))
        self.building = self.stashed = None
        self._drop_own(lbs)
        self.own.merge(got)
        self.open_landblock(lb)
        self._edited()
        self.landblock_files[lb] = path
        n = sum(1 for r in got.instances if landblockfiles.landblock_of_row(r) == lb)
        more = (f"; it also has rows for {', '.join(f'0x{x:04X}' for x in lbs[1:])}, not shown"
                if len(lbs) > 1 else "")
        self.say(f"Opened {name}: {counted(n, 'instance')} on {self.dungeon_names.label(lb)}{more}")

    def _drop_own(self, lbs):
        """Take what was loaded for these landblocks away: a landblock file replaces the
        whole landblock (LandblockInstanceWriter.cs:23-26)."""
        gone = {r.value("guid") for r in self.own.instances
                if landblockfiles.landblock_of_row(r) in lbs}
        self.own.instances = [r for r in self.own.instances if r.value("guid") not in gone]
        self.own.links = [r for r in self.own.links if r.value("parent_GUID") not in gone]

    def _held(self):
        """The building with edits: the one shown, or the one set aside while base
        ACE's original is looked at."""
        return self.building if self.building is not None else self.stashed

    def _showing_version(self):
        """Whether the project's own file for this landblock is what is drawn."""
        return (self.version is not None and not self.looking_base
                and self.landblock not in self.base_off and not self._own_count(self.landblock))

    def _back_text(self):
        return BACK_TO.format(self.version.project if self.version is not None else "the project")

    def _find_version(self):
        """The current project's file for the landblock shown (`landblockfiles`), read
        here: a few kilobytes."""
        lb = self.landblock
        project = self.projects.current_project() if self.projects is not None else None
        self.version = None if lb is None or project is None else \
            landblockfiles.project_version(project, lb, self.version_cache)
        self._show_version_line()

    def _show_version_line(self):
        """The line over the map: whose version of the landblock is shown, and the
        button to look at base ACE's original instead."""
        lb, v = self.landblock, self.version
        if lb is None:
            self.base_look.setVisible(False)
            self.version_label.setText("No landblock open: pick one in the list, or open a "
                                       "landblock file (File \u25b8 Open a file\u2026, Ctrl+O)")
            return
        self.base_look.blockSignals(True)
        self.base_look.setChecked(self.looking_base)
        self.base_look.blockSignals(False)
        self.base_look.setVisible(v is not None and not self._own_count(lb))
        self.base_look.setText(self._back_text() if self.looking_base else LOOK_BASE)
        self._line_new_gen = self.new_gen is not None
        if self.new_gen is not None:      # what Save writes now: the new generator
            req = self.new_gen
            self.base_look.setVisible(False)
            self.version_label.setText(
                f"New generator {req.wcid} {req.name}, not saved yet: File \u25b8 Save generator "
                f"writes its weenie file into {req.project}'s folder"
                + (", then the landblock's instances with its own row"
                   if req.with_instance else ""))
            return
        project = self.projects.current() if self.projects is not None else None
        empty = self.opened_empty.get(lb)
        if empty is not None and v is not None and os.path.normcase(v.path) == os.path.normcase(empty):
            empty = None                   # the project's own file: said as its version
        if self._own_count(lb):
            said = (f"Showing the file you opened for 0x{lb:04X}; File \u25b8 Save landblock writes it into "
                    + (f"{project}'s landblocks folder" if project else "a project you pick"))
        elif empty is not None:
            said = (f"Showing the file you opened for 0x{lb:04X} ({os.path.basename(empty)}): "
                    f"nothing placed{self._removes_said(lb)}; File \u25b8 Save landblock writes it into "
                    + (f"{project}'s landblocks folder" if project else "a project you pick"))
        elif v is not None and self.looking_base:
            said = (f"Looking at Base ACE's original of 0x{lb:04X}, read-only - "
                    f"{v.project}'s version is kept")
        elif v is not None:
            said = (f"Showing {v.project}'s version - saved {v.saved()} "
                    f"({os.path.basename(v.path)})")
            if not v.count():             # its DELETE line alone: an empty landblock
                said += ": nothing placed" + self._removes_said(lb)
        elif project:
            said = (f"Showing Base ACE's spawns - {project} has no file for 0x{lb:04X} yet; "
                    f"File \u25b8 Save landblock writes {landblockfiles.file_name(lb)} into its landblocks folder")
        else:
            said = ("Showing Base ACE's spawns - no current project: File \u25b8 Save landblock asks which project "
                    "to save into")
        b = self._held()
        if b is not None and b.mode == INSTANCES and b.landblock == lb and self._building_unsaved(b):
            said += CHANGED_MARK            # from the first change until Save, or Undo back to what was read
        self.version_label.setText(said)

    def _removes_said(self, lb):
        """"; on import it removes Base ACE's N instances" for a landblock file placing
        nothing where base ACE has rows (once they are in hand), else ""."""
        rows = self.base_rows(lb)
        n = len(rows) if rows else 0
        return f"; on import it removes Base ACE's {n:,} instance{'s' if n != 1 else ''}" if n else ""

    def why_not_saved(self):
        """Why Save cannot write now ("" when it can): said in its tooltip, greyed."""
        b = self.building
        if b is None:
            return "Nothing to save: " + (self.why_locked() or "nothing is built")
        if b.mode != INSTANCES:
            return GEN_SAVE_ELSEWHERE    # his: the landblock's Save does no double duty
        return ""

    def _show_adding(self):
        """Under the map: what a placed weenie becomes now; "How a weenie is placed",
        its generator list and the generator's own Save buttons follow what is built."""
        if not hasattr(self, "add_to"):
            return
        self._sync_way()
        b = self.building
        gen = b is not None and b.mode == GENERATOR
        if gen:
            name = self.new_gen.name if self.new_gen is not None else self.name_of(b.generator)
            said = f"Placing rows of generator {b.generator} {name}".rstrip()
        elif self.mode() is LOOKING:
            said = "Just looking (locked): nothing is placed"
        elif b is not None and b.link_parent is not None and b.index_of(b.link_parent) is not None:
            w = b.items[b.index_of(b.link_parent)].value("weenie_Class_Id")
            said = f"Placing instances linked to 0x{b.link_parent:08X} {self.name_of(w)}".rstrip()
        elif self.link_pending:
            said = "Placing a linkable generator: click where it stands"
        elif self.way_waiting:
            said = "Choose the generator under \"How a weenie is placed\": nothing is placed until then"
        else:
            said = "Placing landblock instances"
        self.adding_label.setText(said)
        self.instances_button.setEnabled(self.mode() != INSTANCES or self.way_waiting
                                         or (b is not None and b.link_parent is not None))
        self.instances_button.setToolTip(
            "Weenies placed become landblock instances again, attached to no generator"
            if self.mode() != INSTANCES else "Weenies placed are landblock instances already")
        self.gen_save.setEnabled(gen and (self.new_gen is not None or bool(b.source_file)))
        self.gen_save.setToolTip(
            "Choose a generator under \"How a weenie is placed\" first" if not gen else
            "Write the new generator: its weenie file into the project's folder, then, when "
            "it stands in the landblock, the landblock's instances with its own row - each "
            "after a question" if self.new_gen is not None else
            "Replace the generator rows in the weenie file they came from, after a question"
            if b.source_file else
            "Its weenie file is not known: File \u25b8 Save generator as\u2026 writes the rows to a file")
        self.gen_save_as.setEnabled(gen)
        self.gen_save_as.setToolTip("Write this generator to a file you choose" if gen else
                                    "Choose a generator under \"How a weenie is placed\" first")
        if not self.add_to.view().isVisible():      # not from under an open list
            self._fill_add_to()
        self._show_how()
        self._show_settings()

    def _show_save_state(self):
        """Save and Save as…: greyed, saying why, when there is nothing they can write."""
        why = self.why_not_saved()
        if (self.new_gen is not None) != getattr(self, "_line_new_gen", False):
            self._show_version_line()    # a new generator begun, saved or dropped
        self.project_save_button.setEnabled(not why)
        self.project_save_button.setToolTip(why or SAVE_TIP)
        self.save_button.setEnabled(not why)
        self.save_button.setToolTip(why or SAVE_AS_TIP)
        self._show_adding()

    def _look_at_base(self, on):
        """"Base ACE's original" pressed or released: base's rows, read-only, with the
        building set aside (its edits kept), or the project's version back with it."""
        if on == self.looking_base:
            return
        if on:
            if self.building is not None and self.building.mode == INSTANCES:
                self.stashed = self.building
            self.building, self.sel_item = None, None
            self.looking_base = True
            self._want_base_file()
        else:
            self.looking_base = False
            b, self.stashed = self.stashed, None
            self.building = b if b is not None and b.mode == self.mode() \
                and b.landblock == self.landblock else None
        self.set_tool(SELECT)
        self._recompose()
        self._fill_generators()
        self._edited()
        self._show_version_line()
        self._say_landblock()

    def _project_changed(self, what):
        """The current project, or a project's folders, changed: which file is the
        landblock's own is decided again - keeping what is built when it is the same
        file, else after the usual question."""
        if what not in ("current", "registry"):
            return
        self._project_listed = None                  # "Project weenies" is the new project's
        self.to_place_page.project_changed()         # its list is the project's own
        if self.pages.currentWidget() is self.project_page:
            self.fill_project_weenies()
        if what == "current":
            self._ask_names()                        # its folders are where its weenies are read
        before = self.version.path if self.version is not None else None
        lb = self.landblock
        project = self.projects.current_project()
        now = None if lb is None or project is None else \
            landblockfiles.project_version(project, lb, self.version_cache)
        if (now.path if now is not None else None) == before:
            self.version = now
            self._show_version_line()
            return
        if lb is not None and self.has_unsaved() and not self._reloading:
            # No question, and nothing lost: what is built stays, and the line
            # says so. Open the landblock again for the new project's version.
            self._show_version_line()
            self.say(f"Still showing what was built here, which is not saved; open the landblock again for "
                     f"{project.name if project else 'Base ACE'}'s version")
            return
        self.version = now
        self.looking_base, self.stashed = False, None
        if lb is None:
            return
        self.building, self.sel_item = None, None
        self._recompose()
        self._fill_generators()
        self._edited()
        self._show_version_line()
        self._say_landblock()

    def save(self, quiet=False, copy=False):
        """Save: the landblock's instances into the current project's landblocks folder,
        as ACE names the file, or over the project's own file for it - no folder
        question; with no current project, the project is asked first. A file there
        that this page did not open is replaced only after a yes. Afterwards it is the
        project's version, shown by default. `quiet`: Save all's - it asks nothing, and where
        a question would be needed it writes nothing and says why.

        Two halves, so that Write the traps… can ask every question before anything is
        written: `save_asked` asks all Save's questions and writes nothing,
        `save_write` writes what they settled. True when the file was written. `copy`: Make project copy's,
        which asks nothing about Base ACE's rows in the file - copying them is what it is for."""
        asked = self.save_asked(quiet, copy)
        return asked is not None and self.save_write(asked)

    def save_asked(self, quiet=False, copy=False):
        """Save's questions, every one, and nothing written: (project, landblock, path, the
        text, what to add to the status line), or None when it is not to be written (said
        why). Its one change before writing is Include them's, base ACE's rows put back into
        the landblock being built, as before."""
        b = self.building
        if b is None:
            self.say("Nothing to save: " + (self.why_locked() or "nothing is built"))
            return
        if b.mode != INSTANCES:
            self.say(self.why_not_saved())
            return
        if self._sql_blocks():
            return
        project = self.projects.current_project() if self.projects is not None else None
        if project is None:
            names = [p.name for p in self.projects.registry.projects] \
                if self.projects is not None else []
            if names and quiet:
                self.say("Not saved: there is no current project to save into (Project \u25b8 pick one, or "
                         "File \u25b8 Save landblock asks which)")
                return
            if not names:
                self.say("Not saved: there is no project to save into - make one on the Project "
                         "tab, or use File \u25b8 Save landblock as\u2026")
                return
            name = self.ask_project(names)
            if not name:
                self.say("Not saved")
                return
            project = self.projects.registry.find(name)
        lb = b.landblock
        path = landblockfiles.target(project, lb, self.version_cache)
        if not path:
            self.say(f"Not saved: {project.name} has no folder to save into - give it one on the Project "
                     "tab, or use File \u25b8 Save landblock as\u2026")
            return
        name = os.path.basename(path)
        own = self.version is not None and self.version.path == path \
            and landblockfiles.unchanged_since(self.version)
        if quiet and os.path.exists(path) and not own:
            self.say(f"Not saved: {name} is already in {project.name}'s landblocks folder and was not "
                     f"opened from here, so replacing it needs a yes (File \u25b8 Save landblock)")
            return
        if os.path.exists(path) and not own and not self.ask_yes(
                f"{name} is already in {project.name}'s landblocks folder. Replace it with "
                f"landblock 0x{lb:04X} as built here?"):
            self.say("Not saved")
            return
        first = not os.path.exists(path)
        text, put_back = self._whole_landblock(quiet)
        if text is None:
            return
        base_n = len(self.base_rows(lb) or [])
        theirs = self.building.base_kept(self.base_rows(lb) or []) if first and base_n and not put_back and not copy \
            else []
        if theirs:
            # a new file of the project holding Base ACE's rows: asked which, every time
            if quiet:
                self.say(f"Not saved: {len(theirs):,} of 0x{lb:04X}'s instances are Base ACE's, and File \u25b8 Save "
                         f"landblock asks whether {name} holds them")
                return
            answer = self.ask_base_kept(self._kept_question(lb, theirs, name))
            if answer is None:
                self.say("Not saved")
                return
            mine = len(self.building.items) - len(theirs)
            if answer == ONLY_OWN:
                names = getattr(self.lookups, "weenie_names", {}) or {}
                text = self.building.instances_sql(names, leave_out={it.value("guid") for it in theirs})
                put_back = (f"; only the project's own {counted(mine, 'instance')}, without Base ACE's "
                            f"{len(theirs):,}: importing it removes them from a server that has them")
            else:
                put_back = (f"; the file holds Base ACE's {counted(len(theirs), 'instance')} on 0x{lb:04X} as well as "
                            f"yours: importing it adds them to a server that lacks them")
        return project, lb, path, text, put_back

    def ask_base_kept(self, question):
        """Save all, Only the project's own, or Cancel: SAVE_ALL, ONLY_OWN or None. Cancel is the default, so
        Enter writes nothing. Asked every time: a landblock's file is server content."""
        box = warning_box(self, "Base ACE's rows are in this file", question)
        every = box.addButton(SAVE_ALL_WORDS, QMessageBox.AcceptRole)
        own = box.addButton(ONLY_OWN_WORDS, QMessageBox.DestructiveRole)
        cancel = box.addButton(QMessageBox.Cancel)
        box.setDefaultButton(cancel)
        box.exec()
        return {id(every): SAVE_ALL, id(own): ONLY_OWN}.get(id(box.clickedButton()))

    def _kept_question(self, lb, theirs, name):
        """The question for a new file holding Base ACE's rows: how many of the landblock's are Base ACE's,
        each weenie named and counted, and what each answer does on import. ACE's /import-sql landblock runs
        the file's SQL as it is (DeveloperContentCommands.cs:969-989, ImportSQL 1216-1229, at 7aab12b), and
        the file begins by deleting every instance of the landblock (LandblockInstanceWriter.cs:24-27), so
        the file is the whole landblock on the server afterwards."""
        counts, order = {}, []
        for it in theirs:
            wcid = it.value("weenie_Class_Id")
            what = self.name_of(wcid) or (it.label() or "").strip("/* ") or f"WCID {wcid}"
            if what not in counts:
                order.append(what)
            counts[what] = counts.get(what, 0) + 1
        listed = ", ".join(f"{counts[n]} {n}" if counts[n] > 1 else n for n in order)
        total = len(self.building.items)
        return (f"{len(theirs):,} of the {counted(total, 'instance')} on 0x{lb:04X} "
                f"{'is' if len(theirs) == 1 else 'are'} Base ACE's, not this "
                f"project's: "
                f"{listed}.\n\nImporting {name} (/import-sql landblock) deletes every instance on 0x{lb:04X} "
                f"and puts back only what the file holds.\n\n{SAVE_ALL_WORDS} writes them too: a server that "
                f"lacks them gets them.\n{ONLY_OWN_WORDS} writes the project's {total - len(theirs):,} alone: a "
                f"server that has them loses them.")

    def make_project_copy(self):
        """Make project copy: the landblock written into the current project's
        landblocks folder under its own number (`landblockfiles.target`: the project's file for it keeps its
        name, else `XXXX.sql`), by the writer File \u25b8 Save landblock uses (`save_write`). What is built
        here, edited or opened from a file, goes through Save's own questions (`save`); a landblock only
        looked at is Base ACE's, its rows and GUIDs as its file has them (`_copy_base_asked`). The file the
        project already has is asked about first; No leaves it as it is. True when written."""
        lb = self.landblock
        if lb is None:
            self.tell_saved("Nothing to copy: no landblock is open")
            return False
        if self.projects is None or self.projects.current_project() is None:
            self.tell_saved(MAKE_COPY_NO_PROJECT)
            return False
        if self.has_unsaved() or self._own_count(lb):
            return self.save(copy=True)
        if self.base is None and self.base_sources():
            self._copy_waiting = True           # Base ACE's landblock files are still being listed (its worker)
            self.tell_saved(f"Make project copy: 0x{lb:04X} is made as soon as Base ACE's landblock files are listed")
            return False
        asked = self._copy_base_asked()
        return asked is not None and self.save_write(asked)

    _copy_waiting = False

    def copy_when_listed(self):
        """Base ACE's landblock files were just listed (`_base_ready`): a Make project copy asked before is made."""
        if self._copy_waiting:
            self._copy_waiting = False
            if self.landblock is not None:
                self.make_project_copy()

    def _copy_base_asked(self):
        """The questions of a copy of Base ACE's landblock, nothing written: the same tuple `save_asked` gives
        `save_write`, or None (said why). Base ACE's file is read here when its worker has not brought it."""
        lb = self.landblock
        project = self.projects.current_project()
        found = self.base.of(lb) if self.base is not None else None
        if found is None:
            self.tell_saved(f"Not copied: Base ACE has no file for 0x{lb:04X}"
                     + ("" if self.base is not None else " (its landblock files are still being listed)"))
            return None
        path = landblockfiles.target(project, lb, self.version_cache)
        if not path:
            self.tell_saved(f"Not copied: {project.name} has no folder to copy into - give it one on the Project tab")
            return None
        if os.path.exists(path) and not self.ask_yes(
                f"{os.path.basename(path)} is already in {project.name}'s landblocks folder. Replace it with "
                f"Base ACE's landblock 0x{lb:04X}?"):
            self.tell_saved("Not copied")
            return None
        got = self.base_read.get(lb)
        reading = got[1] if got is not None else placement.read_files([found.path])
        building = placeedit.Building.for_instances(reading, lb)
        names = getattr(self.lookups, "weenie_names", {}) or {}
        n = len(building.items)
        return project, lb, path, building.instances_sql(names), f"; Base ACE's {counted(n, 'instance')} as they are"

    def save_write(self, asked):
        """Write what `save_asked` settled, asking nothing: True when the file was written
        (said in the status line), False when the disk refused (said why)."""
        project, lb, path, text, put_back = asked
        try:
            projectfolders.make_folder(os.path.dirname(path))
        except OSError as err:
            self.say(f"Not written: {os.path.dirname(path)} could not be made "
                     f"({err.strerror or err})")
            return False
        if not self.write_text(path, text):
            return False
        self._saved_into(project.name, lb, path)
        self.landblock_files[lb] = path
        if self.projects.current() != project.name:
            self.projects.set_current(project.name)     # re-decides: the file just written
        self._read_server()                 # it may be one of the server's own files
        self.say(f"Saved {native(path)} into {project.name}'s landblocks folder" + put_back)
        return True

    def ask_base_removed(self, question):
        """Save anyway, put base ACE's rows back in, or stop: INCLUDE_BASE (the
        default), SAVE_ANYWAY or None."""
        box = warning_box(self, "Base ACE's rows are not in this file", question)
        include = box.addButton("Include them", QMessageBox.AcceptRole)
        anyway = box.addButton("Save anyway", QMessageBox.DestructiveRole)
        box.addButton(QMessageBox.Cancel)
        box.setDefaultButton(include)
        box.exec()
        return {id(include): INCLUDE_BASE, id(anyway): SAVE_ANYWAY}.get(
            id(box.clickedButton()))

    def _base_pending(self, lb):
        """Whether base ACE has rows for the landblock that are not in hand yet."""
        if not self.base_sources():
            return False
        if self.base is None:
            return True
        return self.base.of(lb) is not None and lb not in self.base_read

    def _whole_landblock(self, quiet=False):
        """(the text a landblock's file is written with, what to add to the status
        line), or (None, "") when it is not to be written. The file replaces the
        whole landblock on the server (it begins by deleting it,
        LandblockInstanceWriter.cs:23-26), so base ACE's rows there that are not in
        it - hidden, cleared, or missing from the file opened, never one taken away
        here with Delete - are asked about by name: put them back (the default; a
        row of yours holding one of their GUIDs is given a new one), save without
        them, or stop."""
        b = self.building
        lb = b.landblock
        if self._base_pending(lb):
            self.say("Not saved: still reading Base ACE's placements for this landblock - "
                     "a landblock's file must hold them too")
            return None, ""
        base = self.base_rows(lb) or []
        missing = [r for r in b.base_missing(base)
                   if (r.value("guid"), r.value("weenie_Class_Id"))
                   not in self.left_out.get(lb, ())]
        if not missing:
            return self.sql_text(), ""
        if quiet:
            self.say(f"Not saved: this file would remove Base ACE's {counted(len(missing), 'instance')} on "
                     f"0x{lb:04X} from your server, which File \u25b8 Save landblock asks about")
            return None, ""
        answer = self.ask_base_removed(self._removed_question(lb, missing))
        if answer is None:
            self.say("Not saved")
            return None, ""
        if answer == SAVE_ANYWAY:
            self.left_out.setdefault(lb, set()).update((r.value("guid"),
                                                        r.value("weenie_Class_Id"))
                                                       for r in missing)
            return self.sql_text(), (f"; without Base ACE's {counted(len(missing), 'instance')} "
                                     f"on 0x{lb:04X}: importing it removes them from the "
                                     f"server")
        links = self.base_read[lb][1].links if lb in self.base_read else []
        renumbered = b.include(missing, links)
        self._edited()
        said = f"; Base ACE's {counted(len(missing), 'instance')} put back in"
        if renumbered:
            said += ("; given new GUIDs, as theirs were Base ACE's: "
                     + ", ".join(f"0x{o:08X} → 0x{n:08X}" for o, n in renumbered[:4])
                     + (f" and {len(renumbered) - 4:,} more" if len(renumbered) > 4 else ""))
        return self.sql_text(), said

    def _removed_question(self, lb, rows):
        """The question for base ACE's rows a landblock's file would leave out, each
        weenie named and counted, in the file's order."""
        counts, order = {}, []
        for r in rows:
            wcid = r.value("weenie_Class_Id")
            name = (self.name_of(wcid) or (placeedit.Item.of(r).label() or "").strip("/* ")
                    or f"WCID {wcid}")
            if name not in counts:
                order.append(name)
            counts[name] = counts.get(name, 0) + 1
        what = ", ".join(f"{counts[n]} {n}" if counts[n] > 1 else n for n in order)
        return (f"This file will remove Base ACE's {counted(len(rows), 'instance')} on 0x{lb:04X} "
                f"from your server: {what}. A landblock's file replaces the whole landblock "
                f"when it is imported.\n\nInclude them puts them back in the file (any of "
                f"yours using their GUIDs get new ones); Save anyway writes it without them.")

    def _saved_into(self, project, lb, path):
        """A landblock just saved: its file is the project's version now, shown by
        default; what was loaded for it goes (the same rows), and the undo starts again."""
        self.version = landblockfiles.read_version(project, lb, path, self.version_cache)
        self.opened_empty.pop(lb, None)     # the project's version now, said as such
        self.pending.pop(lb, None)          # the generators' own rows are in the file now
        self.moved.pop(lb, None)
        self._drop_own([lb])
        self.looking_base, self.stashed = False, None
        self.building, self.sel_item = None, None
        self._recompose()
        self._fill_generators()
        self._edited()
        self._show_version_line()

    # ---- the window closing: asked by the shell with every panel's work ---------
    def edit_rows(self):
        """Edit's rows: Undo (Ctrl+Z), Redo (Ctrl+Y), Duplicate
        (Ctrl+D) and Delete (Del) of the thing picked, Paste SQL…, Discard changes… (once "Clear
        placements") and Rename… (the landblock open; once "Name it…"). File's rows are the
        landblock tab's (`lbtab.py`, `file_rows`)."""
        self.name_button.setEnabled(self.landblock is not None)
        return [(self.undo_row, "undo"), (self.redo_row, "redo"), None,
                (self.dup_row, "duplicate"), (self.delete_row, "delete"), None,
                self.paste_button, self.clear_button, None, self.name_button]

    def _reload_said(self):
        lb = self.landblock
        path = self.landblock_files.get(lb) if lb is not None else None
        self.reload_row.setEnabled(bool(path))
        self.reload_row.setToolTip(f"Read {os.path.basename(path)} again: the landblock as its file has it"
                                   if path else "Open a landblock file first: only a landblock opened from a "
                                   "file (or saved to one) is read again")

    def reload(self):
        """File ▸ Reload from disk: the landblock shown read again from the file it was
        opened from or last saved to, asking first when what is built here is not saved
        (`core.fileact.may_reload`). False when nothing was read."""
        lb = self.landblock
        path = self.landblock_files.get(lb) if lb is not None else None
        if not path:
            self.say("Nothing to read again: open a landblock file first")
            return False
        if not os.path.exists(path):
            self.say(f"Not read again: {native(path)} is no longer there")
            return False
        if self.has_unsaved() and not may_reload(self, f"Landblock 0x{lb:04X}"):
            return False
        self._reloading = True               # asked already: _may_drop does not ask again
        try:
            self.open_landblock_file(path)
        finally:
            self._reloading = False
        return True

    def unsaved_work(self):
        """What is built here and not written: a landblock's placements or a
        generator's rows, a new generator, the Relative placement generator page's
        rows. Save all writes a landblock or a new generator into the current project
        when it can without a question (`save_unsaved`), and names what it leaves."""
        out = []
        b = self._held()
        if b is not None and self._building_unsaved(b):
            if self.new_gen is not None:
                what = f"new generator {self.new_gen.wcid} {self.new_gen.name}"
            elif b.mode == INSTANCES:
                what = f"landblock 0x{b.landblock:04X}"
            else:
                what = f"generator {b.generator}'s rows"
            out.append(what)
        return out

    def save_unsaved(self):
        """Save all: what it can write without asking is written (a landblock's placements
        into the current project's landblocks folder, as File \u25b8 Save landblock does; a new
        generator into its project's folder, the plan already named it); [what is left and
        why] for the rest - each named, so the close question says what stays."""
        left = []
        b = self._held()
        if b is not None and self._building_unsaved(b):
            name = self.unsaved_work()[0].split(" (")[0]
            if self.new_gen is not None and self.new_gen.project:
                self.save_new_generator(asked=True)
            elif b.mode == INSTANCES and self.new_gen is None and not self.basics_edit:
                self.save(quiet=True)
            else:
                left.append(f"{name} not saved: it needs a question answered (File \u25b8 Save generator, "
                            "or an \"as\u2026\" row, on the Landblock editor)")
            if not left and self.has_unsaved():
                left.append(f"{name} not saved: {self.said}")
        return left

    def discard_unsaved(self):
        """Discard all: nothing here is kept between runs, so letting go is closing."""

    # ---- writing ------------------------------------------------------------------
    def _lookups_for_writer(self):
        if self._writer_lookups is None:
            if hasattr(self.lookups, "death_tier"):
                self._writer_lookups = self.lookups
            else:
                from core.weenie.comments import Lookups
                self._writer_lookups = Lookups()
        return self._writer_lookups

    def _weenie_file(self, path):
        """((the weenie, its newline, how many generator rows it has), None) for the
        generator's own file when it reads, writes back unchanged, and still holds
        as many of its rows as were read from it; else (None, why). One of the base
        ACE library's is never written."""
        if baseace.is_library(path):
            return None, ("it is Base ACE's own, read from the built-in library, which is "
                          "never written: copy it into a project first")
        w, newline, why = placeedit.weenie_file_roundtrips(path, self._lookups_for_writer())
        if w is None:
            return None, why
        have = len(w.rows("weenie_properties_generator"))
        n = sum(1 for r in self.reading.generators + self.folder_rows.generators
                if r.path == path and r.value("object_Id") == self.building.generator)
        # written from here since it was read: it holds what was written, so a second
        # Save generator is not refused as "changed since it was read"
        n = self.written_rows.get((path, self.building.generator), n)
        if have != n or w.class_id != self.building.generator:
            return None, (f"it now holds {counted(have, 'generator row')} for {w.class_id}, where "
                          f"{n} were read for {self.building.generator}: it has changed "
                          f"since it was read")
        return (w, newline, have), None

    def _new_gen_sql(self, wcid):
        """(the new generator's weenie SQL, its file name, class name, what its counts
        say, the landblock instance SQL or None, that instance's GUID, why there is
        none). Raises ValueError for a name the writer refuses."""
        b, req = self.building, self.new_gen
        sql, filename, class_name, said = placealone.new_generator_weenie(
            wcid, req.name, b.generator_rows(), self._lookups_for_writer(), radius=b.radius,
            regen=req.regen, delay=req.delay, alive=req.alive, first=req.first)
        inst = guid = None
        why = "" if req.with_instance else "the generator itself is not placed in the landblock"
        if req.with_instance:
            if b.anchor is None:
                why = "click the floor where the generator stands first"
            elif self.server_folders and self._server_now() is None:
                self._want_server()
                why = ("the server landblock folders are still being read, for the GUIDs "
                       "taken (a few seconds: try again)")
            else:
                a = b.anchor
                names = dict(getattr(self.lookups, "weenie_names", {}) or {})
                names[wcid] = req.name
                inst, guid = newgen.instance_sql(self.reading, self.landblock, self.plan,
                                                 self._server_now(), wcid, a.cell, a.origin,
                                                 a.rotation, names)
        return sql, filename, class_name, said, inst, guid, why

    def new_generator_text(self):
        """Show SQL for the new generator: its weenie file, then the landblock's
        instances with its own row, each under a comment line saying what it is."""
        req = self.new_gen
        try:
            sql, filename, _c, _s, inst, guid, why = self._new_gen_sql(req.wcid)
        except ValueError as err:
            return f"-- not made: {err}\n"
        parts = [f"-- {filename}: a new file in {req.folder}\n{sql}"]
        parts.append(f"-- landblock 0x{self.landblock:04X}'s instances, the generator's own "
                     f"row 0x{guid:08X} added\n{inst}" if inst is not None else
                     f"-- landblock instances not written: {why}\n")
        return "\n".join(parts)

    def save_new_generator(self, asked=False):
        """Save generator, for a new one: its weenie file into the project's folder
        (the project's next free WCID now, said when it is not the one the form
        showed), after a yes - and nothing else. Where it also stands in the landblock, its own row is kept
        for the landblock (`pending`): among the instances the next time they are
        edited, and written by the landblock's own Save."""
        b, req = self.building, self.new_gen
        if req.project and hasattr(self.projects, "reread"):
            self.projects.reread(req.project)       # the next free number from the files on disk now
        wcid, taken_said = newgen.retake(self.projects, req)
        if wcid is None:
            self.say(f"Not written: {taken_said}")
            return
        try:
            sql, filename, class_name, _said, inst, guid, why = self._new_gen_sql(wcid)
        except ValueError as err:
            self.say(f"Not written: {err}")
            return
        if req.with_instance and b.anchor is None:
            self.say("Not written: click the floor where the generator stands first")
            return
        path = os.path.join(req.folder, filename)
        if os.path.exists(path):
            self.say(f"Not written: {filename} is already in that folder, and a new weenie "
                     f"never replaces a file")
            return
        problems = newgen.problems(self.projects, wcid, req.name, path)
        if not (asked and not problems and not taken_said) and not self.confirm_new_generator(
                (taken_said + ". " if taken_said else "")
                + f"Write {filename} ({class_name}) into {req.folder}? WCID {wcid} is the next "
                  f"free number of project {req.project}. {_said[0].upper()}{_said[1:]}."
                + (" Its own spot in the landblock is not written by this: the landblock's "
                   "Save writes it." if req.with_instance else "")
                + ("\n\n" + "\n".join(problems) if problems else ""),
                plain=not problems and not taken_said):
            self.say("Not written")
            return
        try:
            projectfolders.make_folder(req.folder)          # its Weenies/Generators, made when first needed
        except OSError as err:
            self.say(f"Not written: {req.folder} could not be made ({err.strerror or err})")
            return
        if not self.write_text(path, sql):
            return
        b.mark_saved()                       # its rows are in the file: leaving asks nothing
        placed = req.with_instance
        if placed:                           # its own row, for the landblock's Save
            a = b.anchor
            self.pending.setdefault(self.landblock, []).append(
                (wcid, a.cell, tuple(a.origin), tuple(a.rotation)))
            b.anchor = placeedit.Anchor(a.cell, a.origin, a.rotation,
                                        what="its own spot, written when the landblock is saved")
        self._became_ordinary(wcid, path, req.name)
        said = f"Wrote {native(path)}: a new generator, {class_name}, with {counted(len(b.items), 'row')}."
        # the map goes back to the landblock's own things (a generator's spawns drawn alone hid
        # them, and a drag on the map did nothing there); the generator is still one pick
        # away in the box
        self.back_to_instances()
        if placed:
            said += " Its own spot in the landblock is not written yet: Save writes the landblock with it."
        self.say(said)

    def _add_pending(self):
        """Put the generators saved from here, and not yet in the landblock's file,
        among the instances being edited - once a building, and only when their GUIDs
        can be picked (the server folders read)."""
        b = self.building
        rows = self.pending.get(self.landblock)
        if b is None or b.mode != INSTANCES or getattr(b, "pending_in", False) \
                or not (rows or self.moved.get(self.landblock)):
            return
        if self.server_folders and b.server is None:
            return                          # `_server_ready` comes back here
        b.pending_in = True
        moves = self.moved.get(self.landblock, {})
        for wcid, cell, origin, rotation in rows or ():
            b.add(wcid, cell, origin, rotation)
        for guid, (cell, origin, rotation) in moves.items():
            for k, it in enumerate(b.items):
                if it.value("guid") == guid:
                    here = b.pose(it)
                    if here is not None and here[0] == cell and tuple(here[1]) == tuple(origin) \
                            and tuple(here[2]) == tuple(rotation):
                        continue                  # already there: nothing to do, no step
                    b.move(k, cell, origin)
                    b.turn(k, placement.heading_of(*rotation))

    def _became_ordinary(self, wcid, path, name):
        """The new generator is saved: it is one of the list, and stays picked."""
        b = self.building
        b.generator, b.source_file = wcid, path
        try:
            got = placement.read_files([path])
            self._take_rows(got.generators)
            self.folder_facts.update(got.weenies)
            b.facts = got.weenies.get(wcid)
        except Exception:                # noqa: BLE001 - the list is a convenience
            pass
        self.new_gen = None
        self._fill_generators()
        self.gen_wcid = wcid
        self._edited()

    def sql_text(self):
        b = self.building
        if b is None:
            return ""
        if self.new_gen is not None:
            return self.new_generator_text()
        names = getattr(self.lookups, "weenie_names", {}) or {}
        if b.mode == INSTANCES:
            return b.instances_sql(names)
        rows = placeedit.generator_rows_sql(b.generator, b.generator_rows(),
                                            self._lookups_for_writer())
        inst = self._moved_instance_sql()
        if inst is None:
            return rows
        return (f"{rows}\n-- landblock 0x{b.landblock:04X}'s instances, the generator's own "
                f"row 0x{b.anchor.guid:08X} where it now stands\n{inst}")

    def _moved_instance_sql(self):
        """The landblock's instance SQL with the generator's own instance where it was
        dragged, while its rows are built; None when it was not moved."""
        b = self.building
        a = b.anchor if b is not None and b.mode == GENERATOR else None
        if a is None or a.guid is None or not a.moved:
            return None
        names = getattr(self.lookups, "weenie_names", {}) or {}
        return placeedit.instances_with_moved(self.reading, b.landblock, self.plan, a.guid,
                                              a.cell, a.origin, a.rotation, names)

    def _sql_title(self):
        b = self.building
        if self.new_gen is not None:
            return f"New generator {self.new_gen.wcid}, {self.new_gen.name}"
        return (f"Landblock 0x{b.landblock:04X}'s instances" if b.mode == INSTANCES
                else f"Generator {b.generator}'s rows")

    def _landblock_name(self, landblock):
        """(what a landblock's instance SQL is offered as, the folders made for it):
        ACE's own name for its file, XXXX.sql and nothing after it
        (LandblockInstanceWriter.cs:15-22, `landblockfiles.file_name`) - a server took
        "0134.sql" where "0134 Yaraq Meeting Hall.sql" did not import - in the
        current project's landblocks folder (`core/projectfolders.py`, made for the
        dialog and taken away again if left empty) when there is one, else in the
        folder last saved into."""
        filename = landblockfiles.file_name(landblock)
        _project, into = projectfolders.for_current(self.projects, projectfolders.LANDBLOCKS)
        if not into:
            return filename, []
        try:
            made = projectfolders.make_for_dialog(into)
        except OSError:
            return filename, []
        return os.path.join(into, filename), made

    def show_sql(self):
        if self.building is not None:
            self.show_text(self._sql_title(), self.sql_text())

    def save_as(self):
        """The page's Save as…: the landblock's instances. A generator has its own
        (`save_generator_as`), in "How a weenie is placed" over the weenie list."""
        b = self.building
        if b is not None and b.mode != INSTANCES:
            self.say(self.why_not_saved())
            return
        if self._sql_blocks():
            return
        self._save_as()

    def _save_as(self):
        b = self.building
        if b is None:
            return
        if self.new_gen is not None:
            self.save_new_generator()
            return
        made = []
        if b.mode == INSTANCES:
            name, made = self._landblock_name(b.landblock)
        else:
            name = f"{b.generator} generator rows.sql"
        path = self.ask_save(f"Save {self._sql_title()}", name)
        if not path:
            projectfolders.unmake(made)
            return
        inst = self._moved_instance_sql()
        put_back = ""
        if b.mode == INSTANCES:
            text, put_back = self._whole_landblock()
            if text is None:
                projectfolders.unmake(made)
                return
        else:
            text = self.sql_text() if inst is None else placeedit.generator_rows_sql(
                b.generator, b.generator_rows(), self._lookups_for_writer())
        wrote = self.write_text(path, text)
        projectfolders.unmake(made)          # only a folder left empty: one written into stays
        if not wrote:
            return
        settings.save_value(K + "sqldir", os.path.dirname(path))
        said = f"Wrote {native(path)}" + put_back
        if b.mode == GENERATOR and b.radius is not None:
            said += (f". Its GeneratorRadius {b.radius:g} is the weenie's, not a row's, so it "
                     f"is not in that file: File \u25b8 Save generator writes it")
        if b.mode == INSTANCES:
            self._read_server()             # it may be one of the server's own files
        elif inst is not None:
            said += self._keep_moved_instance()
            self._edited()
        self.say(said)

    def _keep_moved_instance(self):
        """After the rows of a generator that was dragged: where its own landblock row
        now stands is kept for the landblock (`moved`), put on that row the next time
        the instances are edited and written by the landblock's Save - no file is asked
        for here. What to add to the status line."""
        b = self.building
        a = b.anchor
        self.moved.setdefault(b.landblock, {})[a.guid] = (a.cell, tuple(a.origin),
                                                          tuple(a.rotation))
        return (f". The generator was dragged: its own landblock row 0x{a.guid:08X} is "
                f"moved when the landblock is saved (\"{BACK_TO_INSTANCES}\", then Save)")

    def write_into_weenie(self):
        b = self.building
        if b is None or b.mode != GENERATOR or not b.source_file:
            return
        path = b.source_file
        name = os.path.basename(path)
        got, why = self._weenie_file(path)
        if got is None:
            self.say(f"{name} is left alone: {why}. Show SQL or Save as… give the rows "
                     f"alone, to paste.")
            return
        w, newline, have = got
        new = b.generator_rows()
        edits = dict(self.basics_edit)
        labels = {key: label for key, label, _m, _s, _t in newgen.BASICS}
        set_said = ", ".join(f"{labels[k].lower()} {edits[k]:g}" for k in labels if k in edits)
        # the scatter way's Radius, where it differs from the file's
        radius, was = b.radius, placealone.radius_of(w)
        if radius is not None and radius != was:
            set_said += (", " if set_said else "") + (
                f"GeneratorRadius {radius:g}" + (f" (it is {was:g})" if was is not None
                                                 else " (it has none)"))
            edits_radius = True
        else:
            edits_radius = False
        if not self.ask_yes(f"Write {counted(len(new), 'generator row')} into {name}, in place of "
                            f"the {have} it has"
                            + (f", and its settings ({set_said})" if set_said else "")
                            + "? Nothing else in the file changes."):
            self.say("Not written")
            return
        if edits:
            w = placealone.set_basics(copy.deepcopy(w), edits)
        if edits_radius:
            w = placealone.with_radius(w, radius)
        text = placeedit.weenie_with_rows(w, new, self._lookups_for_writer())
        if not self.write_text(path, text, newline):
            return
        self.basics_edit, self.basics_from = {}, None      # read again: the file has them now
        if edits_radius:                    # what was read of the file has it now too
            for f in (self.folder_facts.get(b.generator), self.reading.weenies.get(b.generator)):
                if f is not None:
                    f.radius = radius
        self.written_rows[(path, b.generator)] = len(new)
        said = f"Wrote {counted(len(new), 'generator row')} into {native(path)}" \
            + (f", and its settings ({set_said})" if set_said else "")
        if self._moved_instance_sql() is not None:
            said += self._keep_moved_instance()
        self._edited()
        self.say(said)

    # ---- weenie folders -------------------------------------------------------
    def _keep_folders(self):
        """A weenie folder place changed: what was read from the folders is read again."""
        self.folder_facts, self.folder_rows = {}, placement.Reading()
        self.asked_for = set()
        self._ask_names()
        self.relayout()
        if self.alone is not None:
            self.alone.folders_changed()

    # ---- the server's landblock folders: GUIDs already taken ----------------------
    def _server_now(self):
        """The reading of the folders as they are now, or None (none read yet)."""
        s = self.server
        return s if s is not None and s.folders == self.server_folders else None

    def _read_server(self):
        """Ask the worker to read the folders (again: a file may have changed)."""
        if not self.server_folders:
            self.server = None
            return
        self.server_asked = list(self.server_folders)
        self.want_server.emit(list(self.server_folders))

    def _want_server(self):
        """Ask for the folders' reading where none is in hand and none was asked for:
        a run begun on a generator's rows, or just looking, makes no instances and so
        had asked for none - and a new generator's own instance then waited for ever
        ("still being read")."""
        if self.server_folders and self._server_now() is None \
                and self.server_asked != self.server_folders:
            self._read_server()

    def _server_ready(self, got):
        if got.folders != self.server_folders:
            return                          # read for folders since changed; another comes
        self.server = got
        b = self.building
        if b is not None and b.mode == INSTANCES:
            b.server = got
            if (self.pending.get(self.landblock) or self.moved.get(self.landblock)) \
                    and not getattr(b, "pending_in", False):
                self._add_pending()
                self._edited()
            self._update_edit_state()
            self._fill_checks()
            self._say_guids()

    def _guids_known(self):
        """Whether a new instance's GUID can be picked now: refused, and said, while
        the server folders are being read."""
        b = self.building
        if b is None or b.mode != INSTANCES or not self.server_folders \
                or b.server is not None:
            return True
        self.say("Still reading the server landblock folders, to know which GUIDs are "
                 "taken: nothing is placed until then")
        return False

    def guid_text(self):
        """How many ids a new thing on this landblock skips, in a sentence for someone who
        has never seen ACE's SQL; what a
        GUID is and where the server's folders are set go in `guid_tip`."""
        b = self.building
        if b is None or b.mode != INSTANCES:
            return ""
        here, there = b.guids_taken()
        lb = f"0x{b.landblock:04X}"
        if not self.server_folders:
            return f"{len(here):,} ids are in use on landblock {lb} (counted from the rows loaded here only)"
        if b.server is None:
            return (f"{len(here):,} ids are in use on landblock {lb} in the rows loaded here; "
                    f"still counting the server's landblock files")
        said = (f"{len(here) + len(there):,} ids are in use on landblock {lb}: {len(here):,} "
                f"here, {len(there):,} more in the server's landblock files")
        bad = b.server.unread
        if bad:
            said += f" ({counted(len(bad), 'file')} there did not read whole; see Checks)"
        return said

    def guid_tip(self):
        """The detail under `guid_text`: what a GUID is, where the count comes from, and
        what to set for the server's own files to be counted too."""
        b = self.building
        if b is None or b.mode != INSTANCES:
            return ""
        here, there = b.guids_taken()
        lb = f"0x{b.landblock:04X}"
        what = ("Every thing placed on a landblock has its own id number (a GUID) that nothing "
                "else on the server may share; a new thing is given the next one nobody uses.")
        if not self.server_folders:
            return (f"{what}\n\n{len(here):,} GUIDs are taken on {lb}, counted from the rows "
                    f"loaded here alone: no server landblock folders were given, so the server's "
                    f"own files are not looked at. Set them in Folders \u25b8 Other folders (optional) \u25b8 Server "
                    f"landblock folders.")
        if b.server is None:
            return (f"{what}\n\n{len(here):,} GUIDs are taken on {lb} in the rows loaded here; "
                    f"the server landblock folders are still being read.")
        tip = (f"{what}\n\n{len(here) + len(there):,} GUIDs are taken on {lb}: {len(here):,} "
               f"loaded here, {len(there):,} more in the server landblock folders.")
        bad = b.server.unread
        if bad:
            names = ", ".join(os.path.basename(p) or p for p, _w in bad[:3])
            tip += (f"\n{counted(len(bad), 'file')} there did not read whole: {names}"
                    + (f" and {len(bad) - 3} more" if len(bad) > 3 else "") + "; see Checks.")
        return tip

    def _say_guids(self):
        """The ids line on the status line, its detail the tooltip."""
        self.say(self.guid_text())
        self.status.setToolTip(self.guid_tip() or self.said)

    def _server_folders_changed(self):
        self.server = None
        if self.building is not None and self.building.mode == INSTANCES:
            self.building.server = None
        self._read_server()
        self._update_edit_state()
        self._fill_checks()
        if self.building is not None and self.building.mode == INSTANCES:
            self._say_guids()
