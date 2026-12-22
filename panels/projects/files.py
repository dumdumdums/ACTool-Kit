"""Acting on what the Folders page lists and the Ranges page shows: a folder marked as
reference, a new subfolder, WCIDs claimed into ranges (the map's right click), a range
stretched, and the weenie list exported as a `.csv`.

A part of `ProjectsPanel` (its methods), split out of `view.py` (`view.py`'s docstring
says how the panel works).
"""
import os
from core.counting import counted
from core import projects as pj
from core.pathsay import said as native

from .common import CLAIM_APART


class Files:
    def _tree_folder(self):
        """(assigned folder, subfolder) picked in the Folders list; the project's one folder
        when nothing is picked; None, with a word, when it cannot be told."""
        name = self._need_project()
        if name is None:
            return None
        if self.picked_folder is not None:
            return self.picked_folder
        folders = self.projects.registry.get(name).folders
        if len(folders) == 1:
            return (folders[0], "")
        self.say("Pick a folder in the list first." if folders
                 else f"{name} has no folders yet: assign one first.")
        return None

    def mark_folder(self, on):
        got = self._tree_folder()
        if got is None:
            return
        folder, rel = got
        name = self.current()
        try:
            changed = self.projects.registry.mark_reference(name, [rel + "/"], on)
        except pj.ProjectError as err:
            return self._refused(err)
        where = os.path.join(folder, rel.replace("/", os.sep))
        self.say((f"{where} is reference: what is in it now, and what lands in it later, raises no "
                  "problem and takes no number." if on else f"{where} is no longer reference.")
                 if changed else f"{where} was {'already' if on else 'not'} marked.")
        self.refresh(pick=name)

    def new_subfolder(self):
        got = self._tree_folder()
        if got is None:
            return
        folder, rel = got
        parent = os.path.join(folder, rel.replace("/", os.sep)) if rel else folder
        folder_name = self.ask_text("New subfolder", f"Name of the new folder inside {parent}")
        if folder_name is None:
            return
        try:
            path = self.projects.registry.new_subfolder(parent, folder_name)
        except pj.ProjectError as err:
            return self._refused(err)
        self._queue([folder])
        self.say(f"Made {native(path)}.")

    def add_wcids_to_ranges(self, name, wcids):
        """The one question for bringing WCIDs into a project's ranges: which range
        stretches to cover them, or ranges of their own. Asked from a right click on
        the map."""
        plan = self.projects.registry.claim_wcids(name, wcids, apply=False, floor=self.hold_floor)
        if not plan.count:
            self.say(" ".join(plan.lines()))
            if plan.refused:
                self.tell("Nothing added", "\n".join(plan.lines()))
            return
        ranges = self.projects.registry.get(name).ranges
        if ranges:
            # he says which range takes them; the last choice is the tool's own way
            # (a new range for each run, or the range a run touches)
            items = [f"Stretch {r.text()} to cover them" for r in ranges] + [CLAIM_APART]
            pick = self.ask_choice("Add WCIDs to the ranges",
                                   f"Which range of \"{name}\" takes the {counted(plan.count, 'WCID')} to add?",
                                   items)
            if pick is None:
                return self.say("No range was changed.")
            if pick < len(ranges):
                return self._stretch(name, pick, wcids)
        if not self.confirm("Add WCIDs to the ranges", f"Add {counted(plan.count, 'WCID')} to the ranges of "
                            f"\"{name}\"?\n\n" + "\n".join(plan.lines())):
            return self.say("No range was changed.")
        done = self.projects.registry.claim_wcids(name, wcids, floor=self.hold_floor)
        self.say(f"Added {counted(done.count, 'WCID')} to the ranges of {name}."
                 + (f" {len(done.refused)} refused: inside another project's range." if done.refused else "")
                 + self._joined())
        self.refresh(pick=name)

    def _stretch(self, name, index, wcids):
        """Grow the range picked over the selected WCIDs, after one question."""
        reg = self.projects.registry
        plan = reg.stretch_range(name, index, wcids, apply=False, floor=self.hold_floor)
        if not plan.grows:
            self.say(" ".join(plan.lines()) or "No range was changed.")
            if plan.blocked or plan.refused:
                self.tell("Nothing added", "\n".join(plan.lines()))
            return
        if not self.confirm("Stretch the range", f"Stretch a range of \"{name}\"?\n\n"
                            + "\n".join(plan.lines())):
            return self.say("No range was changed.")
        done = reg.stretch_range(name, index, wcids, floor=self.hold_floor)
        self.say(f"The range is now {done.first:,} to {done.last:,}: {counted(len(done.covered), 'WCID')} added."
                 + (f" {len(done.refused)} refused: inside another project's range." if done.refused else "")
                 + self._joined())
        self.refresh(pick=name)

    # ---- using a project --------------------------------------------------------------
    def file_rows(self):
        """File's rows for this panel (core/filemenu.py): Reload from disk (F5), every
        assigned folder read again; Export weenie list as .csv… (Ctrl+S)."""
        return [(self.buttons["rescan"], "reload"), (self.buttons["export"], "save")]

    def export_list(self):
        name = self._need_project()
        if name is None:
            return
        survey = self.projects.survey
        items = survey.listed(name)
        path = self.save_path(pj.csv_name(name))
        if not path:
            return
        try:
            n = pj.export_csv(path, items, survey.status)
        except OSError as err:
            return self._refused(f"The list could not be written: {err.strerror or err}.")
        self.say(f"Wrote {n:,} weenies to {native(path)}.")
