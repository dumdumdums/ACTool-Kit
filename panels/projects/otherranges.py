"""The number spaces that are not WCIDs: wielded treasure type ranges and
their named bands (the Treasure page) and recipe id ranges (the Recipes page),
each added, changed, removed and its next free number said.

A part of `ProjectsPanel` (its methods, unchanged), split out of `view.py` with no
change in behaviour (`view.py`'s docstring says how the panel works).
"""
from PySide6.QtWidgets import QDialog
from core import projects as pj
from core import projectsql as psql

from .questions import (RecipeRangeDialog, TreasureBandsDialog, recipe_range_lines, stock_use_text,
                        treasure_range_lines)


class OtherRanges:
    # ---- wielded treasure type ranges ---------------------------------------------
    def ask_treasure_range(self, start=None):
        """(first, last, name) typed for a treasure type range, or None."""
        survey = self.projects.survey
        dlg = RecipeRangeDialog(self, start, treasure_range_lines(survey), "treasure type",
                                lambda a, b: stock_use_text(survey.stock_treasure.get("wielded", ()), a, b,
                                                            "wielded treasure tables", "types"))
        return dlg.values() if dlg.exec() == QDialog.Accepted else None

    def treasure_bands_dialog(self, name, index):
        survey = self.projects.survey
        r = survey.project(name).treasure_ranges[index]
        mine = [row[1] for row, o in survey.rows(psql.TREASURE)
                if o.project == survey.project(name).name and row[0] == "wielded" and not o.reference]
        return TreasureBandsDialog(self, r, lambda a, b: sum(1 for t in mine if a <= t <= b))

    def ask_treasure_bands(self, name, index):
        """The bands he wants for a treasure range (a list, empty for none), or None."""
        dlg = self.treasure_bands_dialog(name, index)
        return dlg.values() if dlg.exec() == QDialog.Accepted else None

    def _treasure_input(self, start=None):
        got = self.ask_treasure_range(start)
        if got is None:
            return None
        first, last, note = got
        return pj.parse_wcid(first, "first treasure type"), pj.parse_wcid(last, "last treasure type"), note

    def _pick_treasure_range(self, name, verb):
        ranges = self.projects.registry.get(name).treasure_ranges
        if not ranges:
            self.say(f'"{name}" has no treasure type ranges.')
            return None
        if len(ranges) == 1:
            return 0
        return self.ask_choice(f"{verb} a treasure type range", "Which range",
                               [f"{r.first:,} to {r.last:,}" + (f" ({r.note})" if r.note else "")
                                for r in ranges])

    def _treasure_changed(self, notes):
        if notes:
            self.tell("Treasure type ranges overlap", "\n\n".join(notes))
        self.refresh(pick=self.current())
        self.say(self.treasure_note(self.projects.survey)
                 or f'"{self.current()}" has no treasure type ranges (Treasure type ranges > Add…).')

    def add_treasure_range(self):
        name = self._need_project()
        if name is None:
            return
        try:
            got = self._treasure_input()
            if got is None:
                return
            notes = self.projects.registry.add_treasure_range(name, *got)
        except pj.ProjectError as err:
            return self._refused(err)
        self._treasure_changed(notes)

    def change_treasure_range(self):
        name = self._need_project()
        index = self._pick_treasure_range(name, "Change") if name is not None else None
        if index is None:
            return
        r = self.projects.registry.get(name).treasure_ranges[index]
        try:
            got = self._treasure_input((r.first, r.last, r.note))
            if got is None:
                return
            notes = self.projects.registry.set_treasure_range(name, index, *got)
        except pj.ProjectError as err:
            return self._refused(err)
        self._treasure_changed(notes)

    def treasure_bands(self):
        name = self._need_project()
        index = self._pick_treasure_range(name, "Divide") if name is not None else None
        if index is None:
            return
        self._treasure_bands_at(name, index)

    def _treasure_bands_at(self, name, index):
        """Bands… for one treasure type range: its named bands asked for and set
        (also the Ranges page's Split into bands… with Treasure types shown)."""
        try:
            bands = self.ask_treasure_bands(name, index)
            if bands is None:
                return
            kept = self.projects.registry.set_treasure_bands(name, index, bands)
        except pj.ProjectError as err:
            return self._refused(err)
        self._treasure_changed([])
        self.say(f"{len(kept)} band(s) in treasure types "
                 f"{self.projects.registry.get(name).treasure_ranges[index].text()}."
                 if kept else "The treasure type range has no bands now.")

    def remove_treasure_range(self):
        name = self._need_project()
        index = self._pick_treasure_range(name, "Remove") if name is not None else None
        if index is None:
            return
        r = self.projects.registry.get(name).treasure_ranges[index]
        if not self.confirm("Remove a treasure type range",
                            f'Take treasure types {r.first:,} to {r.last:,} away from "{name}"'
                            + (", with its bands" if r.bands else "") + "? No file is changed."):
            return
        try:
            self.projects.registry.remove_treasure_range(name, index)
        except pj.ProjectError as err:
            return self._refused(err)
        self._treasure_changed([])

    def next_treasure_id(self):
        """Say the picked project's next free wielded treasure type, and each
        band's; returns the lines (or None)."""
        name = self._need_project()
        if name is None:
            return None
        lines = self.projects.survey.next_treasure_lines(name)
        self.say("; ".join(lines))
        self.tell("Next free treasure type", "\n".join(lines))
        return lines

    # ---- recipe id ranges and stock treasure tables ---------------------------------
    def ask_recipe_range(self, start=None):
        """(first, last, name) typed for a recipe id range, or None."""
        survey = self.projects.survey
        dlg = RecipeRangeDialog(self, start, recipe_range_lines(survey), "recipe id",
                                lambda a, b: stock_use_text(survey.stock_recipes, a, b, "recipes", "ids"))
        return dlg.values() if dlg.exec() == QDialog.Accepted else None

    def _recipe_input(self, start=None):
        got = self.ask_recipe_range(start)
        if got is None:
            return None
        first, last, note = got
        return pj.parse_wcid(first, "first recipe id"), pj.parse_wcid(last, "last recipe id"), note

    def _pick_recipe_range(self, name, verb):
        ranges = self.projects.registry.get(name).recipe_ranges
        if not ranges:
            self.say(f'"{name}" has no recipe id ranges.')
            return None
        if len(ranges) == 1:
            return 0
        return self.ask_choice(f"{verb} a recipe id range", "Which range",
                               [f"{r.first:,} to {r.last:,}" + (f" ({r.note})" if r.note else "")
                                for r in ranges])

    def _recipes_changed(self, notes):
        if notes:
            self.tell("Recipe id ranges overlap", "\n\n".join(notes))
        self.refresh(pick=self.current())
        self.say(self.recipe_note(self.projects.survey))

    def add_recipe_range(self):
        name = self._need_project()
        if name is None:
            return
        try:
            got = self._recipe_input()
            if got is None:
                return
            notes = self.projects.registry.add_recipe_range(name, *got)
        except pj.ProjectError as err:
            return self._refused(err)
        self._recipes_changed(notes)

    def change_recipe_range(self):
        name = self._need_project()
        if name is None:
            return
        index = self._pick_recipe_range(name, "Change")
        if index is None:
            return
        r = self.projects.registry.get(name).recipe_ranges[index]
        try:
            got = self._recipe_input((r.first, r.last, r.note))
            if got is None:
                return
            notes = self.projects.registry.set_recipe_range(name, index, *got)
        except pj.ProjectError as err:
            return self._refused(err)
        self._recipes_changed(notes)

    def remove_recipe_range(self):
        name = self._need_project()
        if name is None:
            return
        index = self._pick_recipe_range(name, "Remove")
        if index is None:
            return
        r = self.projects.registry.get(name).recipe_ranges[index]
        if not self.confirm("Remove a recipe id range",
                            f'Take recipe ids {r.first:,} to {r.last:,} away from "{name}"? '
                            "No file is changed."):
            return
        try:
            self.projects.registry.remove_recipe_range(name, index)
        except pj.ProjectError as err:
            return self._refused(err)
        self._recipes_changed([])

    def next_recipe_id(self):
        """Say the picked project's next free recipe id; returns it (or None)."""
        name = self._need_project()
        if name is None:
            return None
        self.say(self.recipe_note(self.projects.survey))
        return self.projects.survey.next_recipe_id(name)
