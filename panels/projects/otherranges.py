"""The number spaces that are not WCIDs: wielded treasure type ranges' named bands
(a treasure range's "Split into bands…" on the Ranges page) and the next free recipe id
and treasure type ("Next free" with Recipe ids or Treasure types shown). The ranges
themselves are added, changed and removed on the Ranges page like any other.

A part of `ProjectsPanel` (its methods), split out of `view.py` (`view.py`'s docstring
says how the panel works).
"""
from PySide6.QtWidgets import QDialog
from core.counting import counted
from core import projects as pj
from core import projectsql as psql

from .questions import TreasureBandsDialog


class OtherRanges:
    # ---- wielded treasure type ranges' bands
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

    def _treasure_changed(self, notes):
        if notes:
            self.tell("Treasure type ranges overlap", "\n\n".join(notes))
        self.refresh(pick=self.current())
        self.say(self.treasure_note(self.projects.survey)
                 or f'"{self.current()}" has no treasure type ranges (Numbers: Treasure types, Add a range…).')

    def _treasure_bands_at(self, name, index):
        """Split into bands… for one treasure type range: its named bands asked for and set
        (the Ranges page with Treasure types shown)."""
        try:
            bands = self.ask_treasure_bands(name, index)
            if bands is None:
                return
            kept = self.projects.registry.set_treasure_bands(name, index, bands)
        except pj.ProjectError as err:
            return self._refused(err)
        self._treasure_changed([])
        self.say(f"{counted(len(kept), 'band')} in treasure types "
                 f"{self.projects.registry.get(name).treasure_ranges[index].text()}."
                 if kept else "The treasure type range has no bands now.")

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

    # ---- recipe ids
    def next_recipe_id(self):
        """Say the picked project's next free recipe id; returns it (or None)."""
        name = self._need_project()
        if name is None:
            return None
        self.say(self.recipe_note(self.projects.survey))
        return self.projects.survey.next_recipe_id(name)
