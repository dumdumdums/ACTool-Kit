"""What the panel shows from the survey in hand: `refresh`, the folder tree
and the weenie table beside it (filled, sorted, searched), the Problems page, the
Events, Quests, Recipes and Treasure pages (`_show_others`), and the lines under
the Recipes and Treasure pages.

A part of `ProjectsPanel` (its methods, unchanged), split out of `view.py` with no
change in behaviour (`view.py`'s docstring says how the panel works).
"""
import os
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QListWidgetItem, QTreeWidgetItem
from core import projects as pj
from core import projectsql as psql
from core.pathsay import said as native
from core import settings

from .common import BASE, K, NAME_COLUMN, PROJECT, selected_paths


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
        self._show_others(survey)
        self._show_ranges(survey)

    # ---- the folder tree and the weenie table ----------------------------------------
    def _fill_tree(self, survey, project):
        """The project's folders and subfolders, from the scans in hand. Hidden
        when there is one folder with nothing inside it to pick."""
        nodes = survey.tree(project.name)
        keep = self.picked_folder
        marks = pj.Refs(project.references)
        self.tree.blockSignals(True)
        self.tree.clear()
        top = QTreeWidgetItem([f"All weenies  ({len(survey.listed(project.name)):,})"])
        top.setData(0, Qt.UserRole, None)
        self.tree.addTopLevelItem(top)
        pick = top
        for folder, total, subs in nodes:
            node = QTreeWidgetItem([f"{os.path.basename(folder.rstrip('/' + os.sep)) or folder}  ({total:,})"
                                    + ("  (reference)" if marks.all else "")])
            node.setToolTip(0, folder)
            node.setData(0, Qt.UserRole, (folder, ""))
            self.tree.addTopLevelItem(node)
            if keep == (folder, ""):
                pick = node
            made = {"": node}
            for rel, n in subs:
                parent = made.get(rel.rpartition("/")[0], node)
                ref = marks.holds("", "/" + rel + "/x")
                child = QTreeWidgetItem([f"{rel.rpartition('/')[2]}  ({n:,})"
                                         + ("  (reference)" if ref else "")])
                child.setToolTip(0, os.path.join(folder, rel.replace("/", os.sep)))
                child.setData(0, Qt.UserRole, (folder, rel))
                parent.addChild(child)
                made[rel] = child
                if keep == (folder, rel):
                    pick = child
        self.tree.expandAll()
        self.tree.setCurrentItem(pick)
        self.tree.blockSignals(False)
        self.tree.setVisible(not (len(nodes) <= 1 and not any(subs for _f, _t, subs in nodes)))

    def tree_pick(self, folder=None, rel=""):
        """Pick a node of the tree: no folder for "All weenies". True if it is there."""
        def walk(item):
            yield item
            for i in range(item.childCount()):
                yield from walk(item.child(i))
        want = None if folder is None else (folder, rel)
        for i in range(self.tree.topLevelItemCount()):
            for item in walk(self.tree.topLevelItem(i)):
                if item.data(0, Qt.UserRole) == want:
                    self.tree.setCurrentItem(item)
                    return True
        return False

    def _fill_weenies(self):
        """The weenie table: the picked project's files, those in and below the
        folder picked in the tree, reference files greyed (or left out)."""
        name = self.current()
        if name is None:
            return
        survey = self.projects.survey
        project = survey.project(name)
        item = self.tree.currentItem()
        self.picked_folder = item.data(0, Qt.UserRole) if item is not None else None
        under = None
        if self.picked_folder is not None:
            folder, rel = self.picked_folder
            under = os.path.join(folder, rel.replace("/", os.sep)).rstrip("/" + os.sep) + os.sep
        items = survey.listed(project.name)
        rows, hay, tips, dim = [], [], [], []
        hide = self.hide_refs.isChecked()
        for i in items:
            f = i.found
            if (under is not None and not f.path.startswith(under)) or (hide and i.reference):
                continue
            status, band = survey.status(i), survey.band_word(i)
            rows.append((f.wcid, f.name or f.class_name, pj.type_name(f.type), status, band,
                         f.path[len(i.folder.rstrip("/" + os.sep)) + 1:]))
            hay.append(f"{f.wcid} {f.name} {f.class_name} {status} {band}".lower())
            tips.append(native(f.path))
            dim.append(i.reference)
        self.wmodel.set_rows(rows, hay, tips, dim, self.sorted_by)
        self._filtered()

    def _hide_refs_toggled(self, on):
        settings.save_value(K + "hiderefs", bool(on))
        self._fill_weenies()

    def weenie_paths(self):
        return selected_paths(self.wview, self.wproxy, self.wmodel)

    def _header_clicked(self, column):
        again = self.sorted_by[0] == column and self.sorted_by[1] == Qt.AscendingOrder
        self.sort_weenies(column, Qt.DescendingOrder if again else Qt.AscendingOrder)

    def sort_weenies(self, column, order):
        """Order the weenie table by a column, ascending or descending."""
        self.sorted_by = (column, order)
        self.wview.horizontalHeader().setSortIndicator(column, order)
        self.wmodel.sort_rows(column, order)
        self._filtered()

    def _names_shown(self):
        """The Name of every row the Weenies table shows, in its order: the model's
        own rows where the search keeps them all, else through the filter."""
        model, proxy = self.wmodel, self.wproxy
        if proxy.rowCount() == model.rowCount():
            return [str(row[NAME_COLUMN] or "") for row in model.rows]
        return [proxy.index(r, NAME_COLUMN).data() for r in range(proxy.rowCount())]

    def _filtered(self):
        self.wproxy.set_text(self.filter.text())
        shown, total = self.wproxy.rowCount(), self.wmodel.rowCount()
        word = "weenie" if total == 1 else "weenies"
        self.count.setText(f"{total:,} {word}" if shown == total
                           else f"{shown:,} of {total:,} {word}")
        self.wwrap.refresh()

    def _show_problems(self, survey):
        found = survey.problems()
        notes = survey.notes()                    # listed after the problems, and not counted
        self.pmodel.set_rows([(p.kind, p.project, p.text, "; ".join(native(x) for x in p.paths)) for p in found + notes])
        for col in (0, 1):                  # Problem and Project: as wide as their words, never cut
            self.pview.resizeColumnToContents(col)
        counts = survey.other_counts()
        self.other_note.setText(
            "Other SQL in the folders, counted and not checked: "
            + "; ".join(f"{n:,} {kind}" for kind, n in sorted(counts.items())) + "." if counts else "")
        self.other_note.setToolTip(self.other_note.text())
        self.other_note.setVisible(bool(counts))
        self.pages.setTabText(self.pages.indexOf(self.pview.parentWidget()),
                              f"Problems ({len(found)})" if found else "Problems")

    def _others_scope(self):
        """A page's choice of rows changed: show it, reading base ACE first if needed."""
        if any(page.scope == BASE for page in (self.events, self.quests, self.recipes, self.treasure)):
            self.read_base()
        self._show_others(self.projects.survey)

    def _base_file(self, path):
        """A base ACE file as the File column shows it: below the base folder holding it."""
        if path is None:
            return "(shipped with the toolkit)"
        for root in (self.baseace.folders if self.baseace is not None else ()):
            r = root.rstrip("/" + os.sep) + os.sep
            if path.startswith(r):
                return path[len(r):]
        return path

    def _show_others(self, survey):
        """The Events, Quests, Recipes and Treasure pages, from what the scans hold,
        each showing the picked project's, every project's or base ACE's rows."""
        name = self.current()
        base = self.projects.base_lists

        def file_of(o):
            return o.other.path[len(o.folder.rstrip("/" + os.sep)) + 1:]

        def fill(page, kind, row_of, note="", status=None):
            rows, hay, tips, dim = [], [], [], []
            if page.scope == BASE:
                if base is None:
                    return page.set_rows([], [], [], [], "Reading Base ACE…")
                mine = {}
                for r, o in survey.rows(kind):
                    if not o.reference:
                        mine.setdefault(pj.Survey._key(kind, r), o.project)
                for r, path in base.rows.get(kind, ()):
                    owner = mine.get(pj.Survey._key(kind, r))
                    row = row_of(r) + (f'replaced by "{owner}"' if owner else "Base ACE", "Base ACE",
                                       self._base_file(path))
                    rows.append(row)
                    hay.append(" ".join(str(v) for v in row).lower())
                    tips.append(native(path) or "")
                    dim.append(False)
                return page.set_rows(rows, hay, tips, dim, base.said.get(kind, ""))
            for r, o in survey.rows(kind):
                if page.scope == PROJECT and o.project != name:
                    continue
                said = (status(r, o) if status else "") or survey.status(o)
                row = row_of(r) + (said, o.project, file_of(o))
                rows.append(row)
                hay.append(" ".join(str(v) for v in row).lower())
                tips.append(native(o.other.path))
                dim.append(o.reference)
            page.set_rows(rows, hay, tips, dim, note)

        fill(self.events, psql.EVENT, lambda r: (
            r[0], r[1], psql.utc_text(r[1]), r[2], psql.utc_text(r[2]), f"{r[3]} {psql.state_name(r[3])}"))
        fill(self.quests, psql.QUEST, lambda r: (
            r[0], r[1], psql.span_text(r[1]), r[2], psql.solves_text(r[2]), r[3],
            "account-wide" if psql.account_wide(r[0]) else ""),
            "Account-wide: a quest named ACCOUNT_... is counted once per account by a mod on your "
            "server, not by ACE")

        def makes(r):
            if r[3]:
                return "(the file only deletes the recipe)"
            if not r[1]:
                return "(nothing made)"
            have = survey.who_has(r[1])
            return (have[0].found.name if have else survey.stock_name(r[1])) or "(a WCID no file here has)"

        fill(self.recipes, psql.RECIPE, lambda r: (r[0], makes(r), r[1], r[2]), self.recipe_note(survey))
        meant = survey.meant_tables()
        marked = {(pj.norm(o.other.path), k, t) for o, k, t in meant}
        fill(self.treasure, psql.TREASURE, lambda r: (r[1], r[0], r[2]),
             (self.treasure_note(survey) or
              f"Next unused type past ACE-World's and your projects': wielded "
              f"{survey.next_id('wielded')}, death {survey.next_id('death')}")
             + (f". {len(meant):,} stock table(s) marked as edited on purpose: not a problem" if meant else ""),
             lambda r, o: "edited on purpose" if (pj.norm(o.other.path), r[0], r[1]) in marked else "")

    def recipe_note(self, survey):
        """The Recipes page's line: the picked project's recipe id ranges and next id."""
        name = self.current()
        reading = " (Base ACE's recipe ids are still being read)" if self.projects.base_lists is None else ""
        if name is None:
            return f"One past every recipe id in use: {survey.next_id('recipe')}{reading}"
        project = survey.project(name)
        if not project.recipe_ranges:
            return (f'"{project.name}" has no recipe id ranges (Recipe id ranges > Add…). One past every '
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
                           + (f", {len(r.bands)} band(s)" if r.bands else "")
                           for r in project.treasure_ranges)
        return (f'Treasure types of "{project.name}": {ranges}. Next free: '
                + ("none, they are full" if nxt is None else f"{nxt}"))
