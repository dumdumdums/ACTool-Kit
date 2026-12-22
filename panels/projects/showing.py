"""What the panel shows from the survey in hand: `refresh`, the Folders page's list
(`_fill_tree`: each assigned folder with its subfolders and their counts), the problems
held for the bottom dock (`_show_problems`, `problems()`), and the lines under the
Recipes and Treasure numbers (`recipe_note`, `treasure_note`).

A part of `ProjectsPanel` (its methods), split out of `view.py` (`view.py`'s docstring
says how the panel works).
"""
import os
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QListWidgetItem, QTreeWidgetItem
from core.counting import counted
from core import projects as pj
from core.pathsay import said as native
from core.problems import NOTE, WARNING, Problem


def folder_text(folder, total, note, reference):
    """An assigned folder as the Folders page's list shows it: its path, how many files are in and
    below it, and its notes."""
    return (f"{native(folder)}  ({total:,} file{'' if total == 1 else 's'})" + note
            + ("  (reference)" if reference else ""))


class Showing:
    # ---- showing --------------------------------------------------------------------
    def refresh(self, pick=None):
        """Show the registry and the scans in hand: the project list, and the
        picked project's tables."""
        survey = self.projects.survey
        keep = pick or self.current() or self.projects.current()
        self.plist.blockSignals(True)
        self.plist.clear()
        for p in self.projects.registry.projects:
            n = len(survey.by_project.get(p.name, ()))
            item = QListWidgetItem(f"{p.name}  ({n:,} weenies)")
            item.setData(Qt.UserRole, p.name)
            item.setData(Qt.UserRole + 1, item.text())
            self.plist.addItem(item)
            if p.name == keep:
                self.plist.setCurrentItem(item)
        self.plist.blockSignals(False)
        if self.plist.currentItem() is None and self.plist.count():
            self._following = True          # a default look, not a pick: it makes nothing current
            try:
                self.plist.setCurrentRow(0)
            finally:
                self._following = False
        self._mark_current()
        self._project_picked()
        self._show_problems(survey)
        self._show_ranges(survey)

    # ---- the Folders page's list ------------------------------------------------------
    def _folders_as_shown(self, name):
        """[(text, folder)]: a project's assigned folders as the Folders page's list shows
        them (`folder_text`), any project, shown or not: what Unassign a folder offers."""
        survey = self.projects.survey
        project = self.projects.registry.get(name)
        marks = pj.Refs(project.references)
        scanned = set(self.projects.scans)
        missing = {pj.norm(f) for _p, f in survey.missing}
        rows = []
        for folder, total, _subs in survey.tree(project.name):
            key = pj.norm(folder)
            note = ("  (not found on disk)" if key in missing else
                    "  (not read yet)" if key not in scanned else "")
            rows.append((folder_text(folder, total, note, marks.all), folder))
        return rows

    def _fill_tree(self, survey, project):
        """The project's folders, each with the subfolders the scan saw under it: a folder as
        its path and how many files are in and below it (a `.sql` of any kind), a subfolder as
        its name and its count, a note beside a folder not on disk, not read yet or marked as
        reference. What was picked stays picked when the list is filled again for the same
        project; with nothing picked, the first folder is."""
        nodes = survey.tree(project.name)
        keep = self.picked_folder
        marks = pj.Refs(project.references)
        scanned = set(self.projects.scans)
        missing = {pj.norm(f) for _p, f in survey.missing}
        self.tree.blockSignals(True)
        self.tree.clear()
        pick = None
        for folder, total, subs in nodes:
            key = pj.norm(folder)
            note = ("  (not found on disk)" if key in missing else
                    "  (not read yet)" if key not in scanned else "")
            node = QTreeWidgetItem([folder_text(folder, total, note, marks.all)])
            node.setToolTip(0, native(folder))
            node.setData(0, Qt.UserRole, (folder, ""))
            self.tree.addTopLevelItem(node)
            if pick is None or keep == (folder, ""):
                pick = node
            made = {"": node}
            for rel, n in subs:
                parent = made.get(rel.rpartition("/")[0], node)
                ref = marks.holds("", "/" + rel + "/x")
                child = QTreeWidgetItem([f"{rel.rpartition('/')[2]}  ({n:,})"
                                         + ("  (reference)" if ref else "")])
                child.setToolTip(0, native(os.path.join(folder, rel.replace("/", os.sep))))
                child.setData(0, Qt.UserRole, (folder, rel))
                parent.addChild(child)
                made[rel] = child
                if keep == (folder, rel):
                    pick = child
        self.tree.expandAll()
        if pick is not None:
            self.tree.setCurrentItem(pick)
        self.picked_folder = pick.data(0, Qt.UserRole) if pick is not None else None
        self.tree.blockSignals(False)

    def tree_pick(self, folder, rel=""):
        """Pick a folder or subfolder of the list. True if it is there."""
        def walk(item):
            yield item
            for i in range(item.childCount()):
                yield from walk(item.child(i))
        for i in range(self.tree.topLevelItemCount()):
            for item in walk(self.tree.topLevelItem(i)):
                if item.data(0, Qt.UserRole) == (folder, rel):
                    self.tree.setCurrentItem(item)
                    return True
        return False

    def _folder_picked(self, item):
        """A folder or subfolder picked in the list: what New subfolder…, Reference folder and
        Unmark folder act on."""
        self.picked_folder = item.data(0, Qt.UserRole) if item is not None else None

    def _folder_rows(self, hit):
        """The folder list's right click: on an assigned folder Unassign… and Move a folder or merge
        projects…, then New subfolder…, Reference folder and Unmark folder (deleting is a tick in
        Unassign's window); on a subfolder only the last three (the others act on a
        whole assigned folder). Nothing off a row."""
        item = self.tree.itemFromIndex(hit) if hit is not None else None
        if item is None:
            return []
        inside = [self.buttons["subfolder"], self.buttons["markfolder"], self.buttons["unmarkfolder"]]
        if item.parent() is not None:
            return inside
        return [self.buttons["unassign"], self.buttons["move"], None] + inside

    def _show_problems(self, survey):
        """The problems of the folders, held for the bottom dock (`problems()`): the
        survey's problems as warnings, its notes as notes, and the other SQL it counted
        and did not check as one more note. The panel lists none itself (step 13)."""
        found = survey.problems()
        notes = survey.notes()                    # listed after the problems, and not counted
        rows = []
        for level, group in ((WARNING, found), (NOTE, notes)):
            for p in group:
                where = "; ".join(native(x) for x in p.paths)
                text = p.text if not where or p.paths[0] in p.text or native(p.paths[0]) in p.text else f"{p.text} ({where})"
                rows.append(Problem(level, f"{p.kind}. {text}", p.project))
        rows += self._taken_by_others(survey)
        counts = survey.other_counts()
        if counts:
            rows.append(Problem(NOTE, "Other SQL in the folders, counted and not checked: "
                                + "; ".join(f"{n:,} {kind}" for kind, n in sorted(counts.items())) + "."))
        self._dock_rows = rows
        self.dock_changed.emit()

    TAKEN = "Taken by another project"

    def _taken_by_others(self, survey):
        """The column "Taken by other projects" (the old range table's) as problems of the dock: a weenie of another project inside one of a project's WCID ranges,
        that the survey does not list already - it lists the ranges that overlap, and a weenie
        outside its own project's ranges; what is left is a weenie of a project with no range."""
        rows = []
        for p in survey.projects:
            for r in p.ranges:
                for item, own in survey.intruders(p.name, r.first, r.last):
                    if own is None and not survey.project(item.project).ranges:
                        f = item.found
                        rows.append(Problem(WARNING, (
                            f"{self.TAKEN}. WCID {f.wcid} {f.name or f.class_name} in {native(f.path)} "
                            f"({item.project}, which has no WCID range) lies inside {r.text()} of "
                            f"\"{p.name}\"."), p.name))
        return rows

    def problems(self):
        """What the bottom dock's Problems lists while this tab is shown (`core.problems`)."""
        return list(self._dock_rows)

    def recipe_note(self, survey):
        """The Recipes page's line: the picked project's recipe id ranges and next id."""
        name = self.current()
        reading = " (Base ACE's recipe ids are still being read)" if self.projects.base_lists is None else ""
        if name is None:
            return f"One past every recipe id in use: {survey.next_id('recipe')}{reading}"
        project = survey.project(name)
        if not project.recipe_ranges:
            return (f'"{project.name}" has no recipe id ranges (Numbers: Recipe ids, Add a range…). One past every '
                    f"recipe id in use, Base ACE's included: {survey.next_id('recipe')}{reading}")
        nxt = survey.next_recipe_id(name)
        ranges = ", ".join(f"{r.first:,} to {r.last:,}" + (f" ({r.note})" if r.note else "")
                           for r in project.recipe_ranges)
        return (f'Recipe ids of "{project.name}": {ranges}. Next free: '
                + ("none, they are full" if nxt is None else f"{nxt}") + reading)

    def treasure_note(self, survey):
        """The Treasure page's line: the picked project's treasure type ranges,
        how many bands each has (Next id names them), and the next free type; ""
        with no project picked or none with ranges, when the page says the next
        type past every one in use instead."""
        name = self.current()
        project = survey.project(name) if name is not None else None
        if project is None or not project.treasure_ranges:
            return ""
        nxt = survey.next_treasure_id(name)
        ranges = ", ".join(f"{r.first:,} to {r.last:,}" + (f" ({r.note})" if r.note else "")
                           + (f", {counted(len(r.bands), 'band')}" if r.bands else "")
                           for r in project.treasure_ranges)
        return (f'Treasure types of "{project.name}": {ranges}. Next free: '
                + ("none, they are full" if nxt is None else f"{nxt}"))
