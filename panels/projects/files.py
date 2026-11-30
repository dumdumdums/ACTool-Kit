"""Acting on the files listed: stock treasure tables marked as edited on
purpose, Delete… to the bin, marking a file or a folder as reference, a new
subfolder, the selected WCIDs claimed into ranges, Show in folder, Open in the
Weenie panel, and the weenie list exported as a `.csv`.

A part of `ProjectsPanel` (its methods, unchanged), split out of `view.py` with no
change in behaviour (`view.py`'s docstring says how the panel works).
"""
import os
from core import emotefiles
from core import projects as pj
from core.pathsay import said as native

from .common import CLAIM_APART, selected_rows


class Files:
    def mark_meant(self, paths, on):
        """Mark the stock treasure tables in these files as edited on purpose (or
        not), each under the project whose folder holds it. Returns how many changed."""
        survey = self.projects.survey
        want = {pj.norm(p) for p in paths}
        rows = (survey.stock_tables() if on else survey.meant_tables())
        by_project = {}
        for o, kind, ttype in rows:
            if pj.norm(o.other.path) in want:
                by_project.setdefault(o.project, []).append(
                    (kind, ttype, pj.ref_key(o.folder, o.other.path)))
        if not by_project:
            self.say("None of the selected files holds a stock treasure table"
                     + (" that is a problem." if on else " marked as edited on purpose."))
            return 0
        changed = 0
        for pname, marks in by_project.items():
            changed += self.projects.registry.mark_meant(pname, marks, on)
        self.refresh(pick=self.current())
        self.say(f"{changed} stock treasure table(s) "
                 + ("marked as edited on purpose: no longer a problem." if on
                    else "listed as a problem again."))
        return changed

    # ---- acting on files ----------------------------------------------------------------
    def _reread(self, paths):
        """Drop and read again the scan of each assigned folder holding one of the paths."""
        folders = []
        for p in paths:
            _project, folder = self.projects.project_of(p)
            if folder is not None and folder not in folders:
                folders.append(folder)
        for folder in folders:
            self.projects.drop_scan(folder)
        self.refresh(pick=self.current())
        self._queue(folders)

    def delete_files(self, paths):
        """Move the files to the system's bin, after a question that lists them."""
        if not paths:
            return self.say("Select the rows to delete first.")
        ok, no = pj.deletable(self.projects.registry, paths)
        if not ok:
            return self._refused("Nothing was deleted: " + "; ".join(f"{p} is {why}" for p, why in no[:5]) + ".")
        shown = "\n".join(f"{os.path.basename(p)}   in {native(os.path.dirname(p))}" for p in ok[:8])
        more = f"\n… and {len(ok) - 8} more" if len(ok) > 8 else ""
        # A weenie's EmoteScript copy goes with it (core/emotefiles.py), named in the
        # question, one edited by hand said to be so.
        scripts = emotefiles.for_delete(ok)
        es_shown = ""
        if scripts:
            es_shown = ("\n\nWith their EmoteScript copies:\n" + "\n".join(
                f"{os.path.basename(e)}" + ("   (edited by hand)" if edited else "") for e, edited in scripts[:8])
                + (f"\n… and {len(scripts) - 8} more" if len(scripts) > 8 else ""))
        if not self.confirm("Delete files", f"Move {len(ok)} file(s) to the system's bin?\n\n{shown}{more}"
                            f"{es_shown}\n\nThey are not deleted outright: they can be put back from the bin "
                            "(the Recycle Bin on Windows)."):
            return self.say("Nothing was deleted.")
        left = []
        gone_sql = []
        for p in ok:
            try:
                done = bool(self.bin(p))
            except OSError:
                done = False
            if not done or os.path.exists(p):
                left.append(p)
            else:
                gone_sql.append(p)
        # each EmoteScript copy goes only where its weenie went
        for e, _edited in emotefiles.for_delete(gone_sql):
            try:
                done = bool(self.bin(e))
            except OSError:
                done = False
            if not done or os.path.exists(e):
                left.append(e)
        gone = len(ok) - len([p for p in left if p in ok])
        moved = f"Moved {os.path.basename(ok[0])} to the bin." if gone == 1 and len(ok) == 1 \
            else f"Moved {gone} file(s) to the bin."
        said_now = moved + (f" {len(left)} could not be moved." if left else "")
        self._result = said_now          # kept in front of what the reading begun next says
        self._reread(ok)
        self.say(said_now)
        if left:
            self.tell("Not moved to the bin", "The bin would not take these, and they were left where "
                      "they are (nothing is deleted outright):\n" + "\n".join(native(p) for p in left[:12])
                      + (f"\n… and {len(left) - 12} more" if len(left) > 12 else ""))

    def mark_reference(self, paths, on):
        """Mark the files as reference in the project each belongs to (or unmark them)."""
        if not paths:
            return self.say("Select the rows first.")
        keys = {}
        for p in paths:
            project, folder = self.projects.project_of(p)
            if project is not None:
                keys.setdefault(project.name, []).append(pj.ref_key(folder, p))
        changed = sum(self.projects.registry.mark_reference(name, ks, on) for name, ks in keys.items())
        self.say(f"{changed} file(s) marked as reference: they raise no problem and take no number."
                 if on else f"{changed} file(s) are no longer reference.")
        self.refresh(pick=self.current())

    def _tree_folder(self):
        """(assigned folder, subfolder) picked in the tree; the project's one folder
        when nothing narrower is picked; None, with a word, when it cannot be told."""
        name = self._need_project()
        if name is None:
            return None
        if self.picked_folder is not None:
            return self.picked_folder
        folders = self.projects.registry.get(name).folders
        if len(folders) == 1:
            return (folders[0], "")
        self.say("Pick a folder in the tree first." if folders
                 else f"{name} has no folders yet: assign one first.")
        return None

    def mark_folder(self, on):
        got = self._tree_folder()
        if got is None:
            return
        folder, rel = got
        name = self.current()
        changed = self.projects.registry.mark_reference(name, [rel + "/"], on)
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

    def claim_selected(self):
        """Give the project the selected WCIDs that are not inside its ranges yet."""
        name = self._need_project()
        if name is None:
            return
        rows = selected_rows(self.wview, self.wproxy)
        wcids = [self.wmodel.rows[r][0] for r in rows if not self.wmodel.dim[r]]
        if not wcids:
            return self.say("Select the weenies whose WCIDs to add first (reference files take none).")
        self.add_wcids_to_ranges(name, wcids)

    def add_wcids_to_ranges(self, name, wcids):
        """The one question for bringing WCIDs into a project's ranges: which range
        stretches to cover them, or ranges of their own. Asked from the Weenies
        page's "Add to ranges" and from a right click on the map."""
        plan = self.projects.registry.claim_wcids(name, wcids, apply=False)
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
                                   f"Which range of \"{name}\" takes the {plan.count:,} WCID(s) to add?",
                                   items)
            if pick is None:
                return self.say("No range was changed.")
            if pick < len(ranges):
                return self._stretch(name, pick, wcids)
        if not self.confirm("Add WCIDs to the ranges", f"Add {plan.count:,} WCID(s) to the ranges of "
                            f"\"{name}\"?\n\n" + "\n".join(plan.lines())):
            return self.say("No range was changed.")
        done = self.projects.registry.claim_wcids(name, wcids)
        self.say(f"Added {done.count:,} WCID(s) to the ranges of {name}."
                 + (f" {len(done.refused)} refused: inside another project's range." if done.refused else "")
                 + self._joined())
        self.refresh(pick=name)

    def _stretch(self, name, index, wcids):
        """Grow the range picked over the selected WCIDs, after one question."""
        reg = self.projects.registry
        plan = reg.stretch_range(name, index, wcids, apply=False)
        if not plan.grows:
            self.say(" ".join(plan.lines()) or "No range was changed.")
            if plan.blocked or plan.refused:
                self.tell("Nothing added", "\n".join(plan.lines()))
            return
        if not self.confirm("Stretch the range", f"Stretch a range of \"{name}\"?\n\n"
                            + "\n".join(plan.lines())):
            return self.say("No range was changed.")
        done = reg.stretch_range(name, index, wcids)
        self.say(f"The range is now {done.first:,} to {done.last:,}: {len(done.covered):,} WCID(s) added."
                 + (f" {len(done.refused)} refused: inside another project's range." if done.refused else "")
                 + self._joined())
        self.refresh(pick=name)

    def show_in_folder(self, paths):
        if not paths:
            return self.say("Select a row first.")
        folder = os.path.dirname(paths[0])
        self.show_folder(folder)
        self.say(f"Showing {native(folder)}.")

    def open_row_in_weenie_panel(self):
        """The selected weenie's file, opened in the Weenie panel (the first, of several)."""
        paths = self.weenie_paths()
        if not paths:
            return self.say("Select a row first.")
        return self.say(self.handoff.send_open_file(paths[0]))

    # ---- using a project --------------------------------------------------------------
    def open_in_weenie_panel(self):
        name = self._need_project()
        if name is None:
            return
        folders = list(self.projects.registry.get(name).folders)
        if not folders:
            return self.say(f"{name} has no folders yet: assign one first.")
        self.say(self.handoff.send_open_folders({"name": name, "folders": folders}))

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
