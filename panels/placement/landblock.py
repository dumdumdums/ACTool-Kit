"""The landblock shown: the dats and the landblock list, a landblock opened and its
floor plan, placements read, Base ACE's placements, and what is laid out on the map
(`view.py`'s docstring says how the editor works).

A part of `PlacementPanel` (its methods, unchanged), split out of `view.py` with no
change in behaviour.
"""
import copy
import os

from PySide6.QtCore import QEvent, Qt

from core import (baseace, landblockfiles, placeedit, placeland, placement, placephysics, placescenery,
                  settings, places as places_mod)
from core.dat import graphicsizes, cells

from .common import (BASE_ONLY, CENTRE_LEAST, colour_for, em, EVERY_LEVEL, GENERATOR, INSTANCES, K, LIST_EM,
                     LIST_SHARE, LOOKING, native, NO_CELL_DAT, NO_PORTAL_DAT, open_land_said, thing_frame)


class LandblockShown:
    # ---- the dats -------------------------------------------------------------
    def _find_dats(self):
        """(cell dat, portal dat) from the Folders menu's places."""
        return self.places.get(places_mod.CELLDAT), self.places.get(places_mod.DAT)

    def _dats_from_places(self):
        """Open what the places name, again when either changed."""
        cell, portal = self._find_dats()
        if (cell, portal) == (self.cell_path, self.portal_path) and self.dat_open:
            return
        self.open_dats(cell, portal)

    def _place_changed(self, key):
        """The Folders menu changed a place this page reads."""
        if key in (places_mod.DAT, places_mod.CELLDAT):
            self._dats_from_places()
        elif key == places_mod.BASEACE:
            self._shared_changed()
        elif key == places_mod.SERVERLB:
            self._server_folders_changed()
        elif key in (places_mod.WEENIES, places_mod.EXTRAWEENIES):
            self._keep_folders()
        self._tip_options()

    def open_dats(self, cell, portal):
        self.cell_path, self.portal_path = cell, portal
        self.lb_model.land = None
        if not (cell and portal):
            self.dat_open = self.dat_opening = False
            self.plan = None
            self._fill_from_base()
            self.say(NO_CELL_DAT if not cell else NO_PORTAL_DAT)
            return
        self.plan, self.landblock = None, None
        self.dat_opening = True        # the list is the dat's alone: base ACE's waits for it
        self.lb_model.set_rows([])
        self._filter()
        self.say(f"Opening {os.path.basename(cell)} and {os.path.basename(portal)}…")
        self.want_open.emit(cell, portal)

    def _fill_from_base(self):
        """With no cell dat open the landblocks are the ones base ACE's files place
        something on, named; the floor plan needs the cell dat."""
        if self.dat_open or self.dat_opening:
            return
        got = self.base
        rows = [] if got is None else [(lb, BASE_ONLY, f.count)
                                       for lb, f in sorted(got.where.items())]
        self.lb_model.set_rows(rows)
        self._filter()

    def _opened(self, got):
        if (got["cell"], got["portal"]) != (self.cell_path, self.portal_path):
            return                  # for dats since changed: the answer for these comes after it
        self.progress_bar.hide()
        self.dat_opening = False
        if got["error"]:
            self.dat_open = False
            self.lb_model.land = None
            self.lb_model.set_rows([])
            self.say(f"Could not open the dats: {got['error']}")
            return
        self.dat_open = True
        rows = got["landblocks"]
        land = got.get("land")
        self.lb_model.land = set(land) if land is not None else {r[0] for r in rows}
        self.lb_model.set_rows(rows)
        dungeons = sum(1 for r in rows if r[1] == cells.DUNGEON)
        self.id_said = None
        self.say(f"{dungeons:,} dungeon landblock(s); {len(rows) - dungeons:,} more with "
                 f"cells (the insides of buildings, or no LandblockInfo). Pick one.")
        self._filter()          # after the line above: a full id typed meanwhile is spoken of
        if self.landblock is not None:
            # one was opened while the dats were still being read (base ACE's list, or a
            # handoff): its floor plan was never asked for, and it is not replaced by
            # the one remembered from last time
            self.plan_said = self.plan_land_said = ""
            self.say(f"Reading landblock {self.dungeon_names.label(self.landblock)}…")
            self.want_plan.emit(self.landblock)
            return
        last = settings.load_value(K + "landblock", None, int)
        if last is not None and self.lb_model.row_of(last) >= 0:
            self.lb_list.setCurrentIndex(self.lb_model.index(self.lb_model.row_of(last), 0))

    def _id_why(self, lb):
        """One line for a landblock id typed in full that the dat does not offer."""
        if self.dat_opening:
            return f"0x{lb:04X}: your dats are still being read; it can be opened in a moment."
        if not self.dat_open:
            if not self.cell_path:
                how = "set Folders \u25b8 Client cell dat"
            elif not self.portal_path:
                how = "set Folders \u25b8 Client portal dat"
            else:
                how = "the client dats could not be opened"
            return (f"0x{lb:04X} is not on the list, and the list is only looked up in the "
                    f"client's dats: {how}.")
        return (f"0x{lb:04X} is not a landblock in your client's cell dat: it has no ground "
                f"and no cells there.")

    def _enter_in_find(self):
        """Enter in the find box opens the landblock a full id names, when it is offered."""
        lb = self.lb_model.exact
        if lb is not None and self.lb_model.has_exact():
            self.open_landblock(lb)

    def _list_moved(self, _pos, index):
        """The handle between the list and the map was dragged: the width is his now."""
        if index == 1:
            self._list_dragged = True
            settings.save_value(K + "listdragged", True)

    def _list_room(self):
        """The width the landblock list's pane needs for its typical names: the 9th
        tenth's of the rows' words by the font's measure, the scroll bar, the frame and
        some slack - at most LIST_EM digit widths and LIST_SHARE of the window."""
        lv = self.lb_list
        fm = lv.fontMetrics()
        widths = sorted(fm.horizontalAdvance(self.lb_model.data(self.lb_model.index(r, 0)))
                        for r in range(min(self.lb_model.rowCount(), 3000)))
        if not widths:
            return 0
        typical = widths[min(len(widths) - 1, int(len(widths) * 0.9))]
        extra = lv.verticalScrollBar().sizeHint().width() + 2 * lv.frameWidth() + 16
        total = sum(self.split.sizes()) or 1000
        return min(typical + extra, em(fm, LIST_EM), int(total * LIST_SHARE))

    def _widen_list(self):
        """Open the list's pane wider when its names are cut: the room comes from the
        map's pane, never taking it under its least. Only ever wider, and not once he
        has dragged the list's handle."""
        if self._list_dragged or not hasattr(self, "split"):
            return
        want = self._list_room()
        sizes = self.split.sizes()
        if want <= sizes[0]:
            return
        give = min(want - sizes[0], max(sizes[1] - CENTRE_LEAST, 0))
        if give > 0:
            self.split.setSizes([sizes[0] + give, sizes[1] - give, sizes[2]])

    def _filter(self, *_a):
        settings.save_value(K + "buildings", self.with_buildings.isChecked())
        self.lb_model.set_filter(self.search.text(), self.with_buildings.isChecked())
        if not self.lb_model.has_exact():
            if self.id_said is None:
                self.id_said = self.said
            self.say(self._id_why(self.lb_model.exact))
        elif self.id_said is not None:
            was, self.id_said = self.id_said, None
            self.say(was)
        if self.landblock is not None and self.lb_model.row_of(self.landblock) >= 0:
            self.lb_list.selectionModel().blockSignals(True)
            self.lb_list.setCurrentIndex(self.lb_model.index(self.lb_model.row_of(self.landblock), 0))
            self.lb_list.selectionModel().blockSignals(False)

    def _progress(self, what, done, total):
        self.progress_bar.setRange(0, max(total, 1))
        self.progress_bar.setValue(done)
        # said on the bar, not in the status line: the line's last word (Saved, Opened...) stays until the
        # next action, and indexing a folder that was just written replaced it within two seconds
        self.progress_bar.setFormat(f"{what}: {done:,} of {total:,}".replace("%", "%%"))
        self.progress_bar.setToolTip(f"{what}: {done:,} of {total:,}")
        self.progress_bar.show()

    # ---- a landblock ----------------------------------------------------------
    def _pick_landblock(self, current, _previous=None):
        lb = current.data(Qt.UserRole) if current.isValid() else None
        if lb is None:
            return
        self.open_landblock(lb)

    def eventFilter(self, obj, event):
        """A double click on the landblock list's row for the landblock already open
        reads it again (`read_again`); taken from the double-click event itself, as a
        list refilled between the two clicks voids the view's own signal (Traps)."""
        if event.type() == QEvent.MouseButtonDblClick and obj is self.lb_list.viewport() \
                and event.button() == Qt.LeftButton:
            idx = self.lb_list.indexAt(event.position().toPoint())
            lb = idx.data(Qt.UserRole) if idx.isValid() else None
            if lb is not None and lb == self.landblock:
                self.read_again()
                return True
        return super().eventFilter(obj, event)

    def read_again(self):
        """The landblock open, read again: what is built here is let go, after the usual question when it is
        changed; the project's file for it and Base ACE's are read again from disk, and
        it is laid out anew. SQL loaded or a file opened for it stays loaded."""
        lb = self.landblock
        if lb is None or not self._may_drop(f"read 0x{lb:04X} again"):
            return
        self.building = self.stashed = None
        self.pending.pop(lb, None)
        self.moved.pop(lb, None)
        self.version_cache.clear()
        self._refresh_own()
        self.base_read.pop(lb, None)
        self.open_landblock(lb)

    def open_landblock(self, lb):
        if lb != self.landblock and not self._may_drop("open another landblock"):
            self._filter()
            return
        self.building, self.sel_item = None, None
        self.looking_base, self.stashed = False, None
        self.base_off.discard(lb)          # opened anew: base ACE's rows are back
        self.opened_empty.pop(lb, None)    # and an empty file opened for it is let go
        self.left_out.pop(lb, None)        # and a file without them is asked about again
        self.landblock = lb
        if self.search.text() and self.lb_model.row_of(lb) < 0:
            self.search.setText("")        # opened from elsewhere (Dereth Surface): the filter was for another one
        self._filter()                     # and the list shows the one open as picked
        self._find_version()
        self.plan_said = self.plan_land_said = ""
        if self.plan is not None and self.plan.landblock != lb:
            self.plan = None               # never the last landblock's floors under this one
            self._draw_floors()
            self.map.set_ground(None)
            self.map.show_ground = True
        self._recompose()
        self._fill_generators()
        self._want_base_file()
        settings.save_value(K + "landblock", lb)
        self._update_edit_state()         # the tools over the map: shown before the fit
        if not self.dat_open:
            self.plan_said = "no floor plan (set Folders \u25b8 Client cell dat)"
            self.relayout()        # no plan is coming to make what is edited: make it here
            self._update_edit_state()
            self._say_landblock()
            return
        self.say(f"Reading landblock {self.dungeon_names.label(lb)}…")
        self.want_plan.emit(lb)

    def _plan_ready(self, plan):
        self.progress_bar.hide()
        if plan.landblock != self.landblock:
            return                         # one asked for before the last pick
        self.plan = plan
        self.level.blockSignals(True)
        self.level.clear()
        self.level.addItem(EVERY_LEVEL, None)
        shells = getattr(plan, "shells", set())
        for i, (lo, hi) in enumerate(plan.levels):
            if i in shells:
                continue                   # nothing can stand there: not a place to build
            self.level.addItem(f"Level {i + 1}: height {lo:g} to {hi:g}" if lo != hi
                               else f"Level {i + 1}: height {lo:g}", i)
        self.level.blockSignals(False)
        refused = f", {len(plan.refused):,} would not read" if plan.refused else ""
        shell = ""
        if shells:
            names = ", ".join(str(i + 1) for i in sorted(shells))
            shell = (f"; level{'s' if len(shells) > 1 else ''} {names} "
                     f"{'have' if len(shells) > 1 else 'has'} no room to stand (a shell "
                     f"under the roof): drawn dimmed, not offered to build on")
        # the landblock's name goes in front when it is said (_say_landblock): a name
        # typed or found later is then said too
        self.plan_said = (f"{len(plan.cells):,} cells{refused}, {len(plan.levels)} level(s)"
                          + shell)
        land = getattr(plan, "land", None)
        self.plan_land_said = ""
        if land is not None:                 # open land (core/placeland.py)
            said = open_land_said(land)
            if not plan.cells:               # the open land is the whole map: said whatever the tick
                self.plan_said = said
            elif plan.dungeon:               # a dungeon's: said while View > Open land is ticked
                self.plan_land_said = f"{said[0].lower()}{said[1:]}"
            else:                            # buildings on open land: the ground is always drawn
                self.plan_said = f"{self.plan_said}; {said[0].lower()}{said[1:]}"
        self.map.set_ground(placeland.ground_picture(land) if land is not None else None,
                            getattr(plan, "building_outlines", ()) if land is not None else (),
                            placescenery.picture(land) if land is not None else ())
        self.map.show_ground = self._ground_wanted()
        self._draw_floors()
        self.relayout()            # what is edited is made here, if it was not before
        self._say_landblock()      # after it: the things on the open land are counted
        self._update_edit_state()
        self._fill_checks()
        self.fit()

    def current_level(self):
        i = self.level.currentIndex()
        return None if i <= 0 else self.level.itemData(i)

    def _level_changed(self, _i):
        self._draw_floors()
        self._show_things()

    def _draw_floors(self):
        if self.plan is None:
            self.map.set_floors([], [], [])
            return
        lv = self.current_level()
        shells = getattr(self.plan, "shells", set())
        if lv is None:                     # every level: a shell's floors dimmed
            floors = self.plan.floors()
            shown = [f for f in floors if self.plan.cells[f[0]].level not in shells]
            dimmed = [f for f in floors if self.plan.cells[f[0]].level in shells]
        else:
            shown = self.plan.floors(lv)
            dimmed = [f for f in self.plan.floors() if self.plan.cells[f[0]].level != lv]
        outline = [o[:4] for o in self.plan.outline if lv is None or o[4] == lv]
        self.map.set_floors(shown, dimmed, outline)

    def fit(self):
        bounds = None
        if self.plan is not None:
            bounds = self.plan.bounds(self.current_level()) or self.plan.bounds()
            if getattr(self.plan, "land", None) is not None and self.map.show_ground:
                b = (0.0, 0.0, placeland.BLOCK, placeland.BLOCK)           # open land: the whole landblock
                bounds = b if bounds is None else (min(bounds[0], b[0]), min(bounds[1], b[1]),
                                                   max(bounds[2], b[2]), max(bounds[3], b[3]))
        pts = [it for it in self.map.items if it["shown"]]
        if pts:
            xs = [it["x"] for it in pts]
            ys = [it["y"] for it in pts]
            b = (min(xs), min(ys), max(xs), max(ys))
            bounds = b if bounds is None else (min(bounds[0], b[0]), min(bounds[1], b[1]),
                                               max(bounds[2], b[2]), max(bounds[3], b[3]))
        self.map.fit(bounds)

    # ---- placements -----------------------------------------------------------
    def load_files(self):
        paths = [native(p) for p in self.ask_files() or ()]
        if not paths:
            return
        settings.save_value(K + "sqldir", os.path.dirname(paths[0]))
        self.add_reading(placement.read_files(paths))

    def paste(self):
        text = self.ask_text()
        if text.strip():
            self.add_reading(placement.read_sql(text))

    def add_reading(self, got):
        shown = self.base_shown
        self.own.merge(got)
        self._recompose()
        self._fill_generators()
        if self.building is not None and not self.building.changed():
            self.building = None              # built again from what is now loaded
        n = len(got.instances) + len(got.generators)
        note = f"; {len(got.problems)} problem(s): {got.problems[0]}" if got.problems else ""
        if shown is not None and self.base_shown is None:
            note += "; " + self.base_said     # base's rows went: this file replaces them
        self.relayout()
        self.say(f"Read {len(got.instances):,} landblock instance(s) and "
                 f"{len(got.generators):,} generator row(s){note}" if n or note
                 else "Nothing placed in that SQL")

    def clear_placements(self):
        if not self._may_drop("clear the placements"):
            return
        self.building, self.sel_item = None, None
        self.own = placement.Reading()
        if self.landblock is not None:
            self.base_off.add(self.landblock)
        self._recompose()
        self.folder_rows = placement.Reading()
        self.asked_for = set()
        self.relayout()
        self.say("Placements cleared, Base ACE's with them: untick and tick \"Show base "
                 "ACE's spawns\", or open the landblock again, to draw them again"
                 if self.base_read.get(self.landblock) and self.show_base.isChecked()
                 else "Placements cleared")

    # ---- base ACE's placements --------------------------------------------------
    def _own_count(self, lb):
        """How many instances the SQL the user loaded has on a landblock."""
        return sum(1 for row in self.own.instances if landblockfiles.landblock_of_row(row) == lb)

    def base_sources(self):
        """Where base ACE's landblock files are read from (`core.baseace.sources`):
        the landblock folders found in the base ACE folder, the patches first, else
        the built-in library (`[baseace.LIBRARY]`), else none."""
        return self.baseace.sources(baseace.LANDBLOCKS) if self.baseace is not None else []

    def weenie_folders(self):
        """Where a placed weenie's own file is looked for: Folders \u25b8 Weenie folder,
        then Extra weenie folders, then base ACE's weenies - the base ACE folder's
        weenie folders, else the built-in library."""
        out = []
        project = self.projects.current_project() if self.projects is not None else None
        if project is not None:              # the project's own first: its weenies are placed too
            out.extend(f for f in project.folders if os.path.isdir(f))
        own = self.places.get(places_mod.WEENIES)
        if own:
            out.append(own)
        out.extend(self.folders)
        if self.baseace is not None:
            out.extend(self.baseace.sources(baseace.WEENIES))
        return list(dict.fromkeys(out))

    def gate_said(self):
        """Why the Landblock page is shut, in a sentence, or "" when it is open: it
        is open whenever base ACE has landblocks - the built-in library's, or a base
        ACE folder's - and shut only with no folder and the library missing."""
        if self.base_sources():
            return ""
        if baseace.library() is None:
            return baseace.library_said()
        return "Base ACE is not available to this panel."

    def _gate(self):
        """Show the Landblock page's tools or, with no landblock folder known, the
        sentence and the button in their place."""
        said = self.gate_said()
        self.gate_label.setText(said)
        self.gate_box.setVisible(bool(said))
        self.split.setVisible(not said)
        self.split.setEnabled(not said)
        for it in (self.open_file_item, self.load_button, self.paste_button, self.clear_button):
            it.setEnabled(not said)         # File's and Edit's rows are not under the shut page

    def _shared_changed(self):
        """The one base ACE folder was set, changed or forgotten in some panel:
        whatever is read from it here is read again."""
        self._base_folders_changed()
        self._keep_folders()

    def _recompose(self):
        """`reading`: what the user loaded and, for the landblock shown, the current
        project's own file for it (`version`) or else base ACE's instances and their
        links - unless the user's SQL has instances there (a landblock file deletes
        the whole landblock first), the checkbox is off, or "Clear placements" took
        them away. "Base ACE's original" (`looking_base`) shows base's in place of the
        project's, read-only."""
        r = placement.Reading()
        r.merge(self.own)
        self.base_shown, self.base_said = None, ""
        lb = self.landblock
        got = self.base_read.get(lb) if lb is not None else None
        if self._showing_version():
            v = self.version
            rows, links = landblockfiles.rows_on(v.reading, lb)
            r.instances += rows
            r.links += links
            r.problems += v.reading.problems
            r.files += [v.path]
            self.base_said = (f"{len(rows):,} instances from {v.project}'s "
                              f"{os.path.basename(v.path)}")
        elif got is not None and self.show_base.isChecked() and lb not in self.base_off:
            found, reading = got
            mine = self._own_count(lb)
            rows = [row for row in reading.instances
                    if isinstance(row.value("obj_Cell_Id", 0), int)
                    and (row.value("obj_Cell_Id", 0) >> 16) & 0xFFFF == lb]
            if mine:
                self.base_said = (
                    f"Base ACE's {len(rows):,} instances are not shown: the SQL you loaded "
                    f"has {mine:,} on 0x{lb:04X}, and a landblock file replaces the whole "
                    f"landblock")
            else:
                guids = {row.value("guid") for row in rows}
                r.instances += rows
                r.links += [ln for ln in reading.links if ln.value("parent_GUID") in guids]
                r.problems += reading.problems
                r.files += reading.files
                self.base_shown = found
                self.base_said = (f"{len(rows):,} instances from Base ACE ({found.said()})"
                                  + (f"; {found.also()}" if found.also() else ""))
        self.reading = r

    def _say_landblock(self):
        """The status line for the landblock shown: its cells (a dungeon's open land
        while View \u25b8 Open land is ticked; a landblock with no cells, its open land
        whatever the tick), how many of the weenies placed were found (the count line,
        said here, on opening, and never over a placement), and base ACE's part."""
        if self.landblock is None:
            return
        said = self.dungeon_names.label(self.landblock)
        plan_said = self.plan_said
        if self.plan_land_said and self.open_land_box.isChecked():
            plan_said = f"{plan_said}; {self.plan_land_said}" if plan_said else self.plan_land_said
        parts = [x for x in (plan_said, self.count_said, self.base_said) if x]
        if parts:
            said += ": " + "; ".join(parts)
        if self.base_shown is not None and not self.weenie_folders() \
                and not self.told_no_folders:
            self.told_no_folders = True
            said += ("; generators are drawn without what they spawn until a weenie folder "
                     "is set (Folders \u25b8 Weenie folder)")
        note = self._land_note()
        self.say(said + (f"; {note}" if note else ""))
        self.landblock_line = self.said

    def _base_changed(self):
        """Base ACE's rows for this landblock came, went or were switched: lay it
        all out again, and build again from what is now there."""
        self._recompose()
        self._fill_generators()
        if self.building is not None and not self.building.changed():
            self.building = None
        self._edited()
        self._say_landblock()

    def _read_base(self):
        if self.base_sources():
            self.want_base.emit(self.base_sources())

    def _base_ready(self, got):
        if got.folders != self.base_sources():
            return                          # read for folders since changed; another comes
        self.progress_bar.hide()
        self.base = got
        self._gate()
        self._fill_from_base()
        bad = (f"; {len(got.unread):,} did not read whole ({os.path.basename(got.unread[0][0])}: "
               f"{got.unread[0][1]})") if got.unread else ""
        where = self.baseace.said(baseace.LANDBLOCKS).split(": ", 1)[-1]
        self.say(f"Base ACE: {len(got.where):,} landblocks in {got.files:,} file(s), from "
                 f"{where}{bad}")
        self._want_base_file()

    def _want_base_file(self):
        """Ask the worker for the base file of the landblock shown, when it is
        wanted and not yet in hand."""
        lb = self.landblock
        if lb is None or self.base is None or lb in self.base_read:
            return                  # read shown or not: its GUIDs, and what a save drops
        found = self.base.of(lb)
        if found is not None:
            self.base_asked = lb
            self.want_base_file.emit(lb, found)

    def _base_file_ready(self, got):
        lb, found, reading = got
        if self.base is None or self.base.of(lb) is not found:
            return                          # the folders changed since it was asked for
        self.base_read[lb] = (found, reading)
        if self.base_asked == lb:
            self.base_asked = None
        if lb == self.landblock:
            self._base_changed()

    def _base_in_hand(self):
        """Whether an instance may be placed now: refused, and said, while base
        ACE's rows for this landblock are still on their way."""
        b = self.building
        if b is None or b.mode != INSTANCES or not self.base_sources():
            return True
        if self.base is not None and self.base_asked != self.landblock:
            return True
        self.say("Still reading Base ACE's placements for this landblock: nothing is "
                 "placed until they are drawn")
        return False

    def _show_base_changed(self, on):
        b = self.building
        if b is not None and b.mode == INSTANCES and b.changed() and self.base_read.get(
                self.landblock) and not self._may_drop(
                    "show Base ACE's spawns" if on else "take Base ACE's spawns away"):
            self.show_base.blockSignals(True)
            self.show_base.setChecked(not on)
            self.show_base.blockSignals(False)
            return
        settings.save_value(K + "showbase", on)
        if b is not None and b.mode == INSTANCES:
            self.building = None
        if on:
            self.base_off = set()
            self._want_base_file()
        self._base_changed()

    def _base_folders_changed(self):
        self.base, self.base_read, self.base_asked = None, {}, None
        self.base_off = set()
        self._fill_from_base()
        self._gate()
        self._read_base()
        self._base_changed()

    def facts(self):
        """{wcid: Facts}: what the loaded SQL says, else what the folders say."""
        out = dict(self.folder_facts)
        out.update(self.reading.weenies)
        return out

    def relayout(self):
        """Lay out what the SQL places on this landblock, then draw it. Asks the
        folders about any WCID not yet looked for, and the dat for any Setup."""
        if self.landblock is None:
            self.things, self.unplaced = [], []
            self._show_things()
            return
        both = placement.Reading()
        both.merge(self.reading)
        both.generators += [r for r in self.folder_rows.generators
                            if r.value("object_Id") not in self.reading.weenies]
        facts = self.facts()
        self.things, self.unplaced = placement.lay_out(
            both, self.landblock, facts, rotation_offset=self.turned.isChecked(),
            settled=self.settled_spots if self.building is not None
            and self.building.mode == INSTANCES else None)
        self.scatter_rows = both.generators
        self.thing_item = []
        if self.mode() is not LOOKING and self.building is None and not self.looking_base:
            self._make_building(self.mode())
        if self.building is not None:
            self._merge_building(facts)
        new = {t.wcid for t in self.things if not t.treasure} - self.asked_for
        if new and self.weenie_folders():
            self.asked_for |= new
            self.want_weenies.emit(self.weenie_folders(), set(self.asked_for))
        setups = {f.setup for f in facts.values() if f.setup} - set(self.footprints)
        if setups and self.portal_path:
            self.want_footprints.emit(sorted(setups))
        self._show_things()

    def _take_rows(self, rows):
        """Add generator rows read from the folders, those not held already. The worker
        reads again every weenie asked for so far each time it is asked for more, and a
        row read again is a new object for the same line of the same file: held under
        its own id it was held once for every asking, and base ACE's 0x01F8 showed its
        four placeholder rows "x20" (each generator's row once for each of five askings)
        - and every real row of every generator that many times as well."""
        have = {(r.value("object_Id"), str(r.path), r.line, r.table)
                for r in self.folder_rows.generators}
        for r in rows:
            key = (r.value("object_Id"), str(r.path), r.line, r.table)
            if key not in have:
                have.add(key)
                self.folder_rows.generators.append(r)

    def _weenies_ready(self, got):
        facts, rows, said, wanted = got
        self.answered |= wanted
        self.progress_bar.hide()
        self.folder_facts.update(facts)
        self._take_rows(rows.generators)
        self._fill_generators()
        # the count belongs to the landblock's own line, said on opening: it arrives
        # after it, and after a placement, so it is said only while that line is what
        # the status shows - never over a placement's verdict
        self.count_said = said
        self.relayout()
        if self.pick_status is not None:
            self._show_pick_status()
        elif self.landblock_line is not None and self.said == self.landblock_line:
            self._say_landblock()

    def _footprints_ready(self, got):
        self.footprints.update(got)
        self._show_things()

    def _touches_ready(self, got):
        """Setups' touch shapes from the portal dat, for a hot spot's reach: they come
        before the footprints, which lay everything out again."""
        self.touches.update(got)

    def _reach_of(self, f):
        """A hot spot's or a pressure plate's reach (`placeedit.hot_reach`) from its Setup's
        touch as the open dat read it, else as the toolkit's library has it (read once, when
        one first needs it); None for anything else."""
        if f is None or f.weenie_type not in placeedit.TOUCHERS:
            return None
        return placeedit.hot_reach(f, self.touches.get(f.setup), graphicsizes.load())

    def _bodies_ready(self, got):
        """Setups' spheres, for the room and walls checks: they come just before the
        footprints, which lay everything out again."""
        self.bodies.update(got)

    def name_of(self, wcid):
        f = self.facts().get(wcid)
        if f is not None and f.name:
            return f.name
        if self.lookups is not None:
            return self.lookups.weenie_names.get(wcid) or self.known_names.get(wcid, "")
        return self.known_names.get(wcid, "")

    def level_of(self, thing):
        if self.plan is None:
            return None
        c = self.plan.cells.get(thing.cell)
        return c.level if c is not None else self.plan.level_of_height(thing.origin[2])

    def _show_things(self):
        lv = self.current_level()
        facts = self.facts()
        dist = self.closeness.value()
        self.flagged = set()
        if dist > 0:
            for i, j in placement.too_close(self.things, dist):
                self.flagged |= {i, j}
        items = []
        named = {}                          # each weenie's hover text, worked out once
        self.reaches = {}                   # each hot spot's reach, worked out once a weenie
        for i, t in enumerate(self.things):
            f = facts.get(t.wcid)
            if t.wcid not in self.reaches and not t.treasure:
                got_reach = self._reach_of(f)
                if got_reach is not None:
                    self.reaches[t.wcid] = got_reach
            outline = wire = frame = None
            got = self.footprints.get(f.setup) if f is not None and f.setup else None
            if got and len(got[0]) >= 3:
                s = f.scale if f.scale else 1.0
                outline = []
                for hx, hy in got[0]:
                    p = placement.rotate(t.rotation, (hx * s, hy * s, 0.0))
                    outline.append((t.origin[0] + p[0], t.origin[1] + p[1]))
                wire = got[2] if len(got) > 2 else None
                frame = thing_frame(t.rotation, s)
            items.append({"x": t.origin[0], "y": t.origin[1],
                          "facing": placement.facing_of(*t.rotation),
                          "wire": wire, "frame": frame,
                          "outline": outline, "colour": colour_for(t.wcid),
                          "label": self._caption_of(t, f),
                          "title": self.name_of(t.wcid) or str(t.wcid),   # over it when picked
                          "tip": named.get(t.wcid) or named.setdefault(t.wcid, self.thing_named(t.wcid)),
                          "flagged": i in self.flagged,
                          "reach": None if t.treasure or t.wcid not in self.reaches
                          else self.reaches[t.wcid].radius,
                          "reach_clip": t.wcid in self.reaches and self.reaches[t.wcid].what == "Hot spot",
                          "shown": t.wcid not in self.hidden
                          and (lv is None or self.level_of(t) == lv)})
            # footprints can arrive after what is built was dropped and before the
            # things are laid out again: nothing is anyone's to edit then
            mine = self.building is not None and i < len(self.thing_item)
            items[-1]["no_room"] = mine and self._no_room(self.thing_item[i])
            items[-1]["indoors"] = mine and self._indoors(self.thing_item[i]) is not None
            items[-1]["editable"] = (mine and self.building.movable(
                self.building.items[self.thing_item[i]])) or i == self.anchor_at
            items[-1]["context"] = self.building is not None and not mine \
                and i != self.anchor_at
        # the server moves X and Y each by up to the radius (PhysicsObj.cs:1401-1404): a
        # square of side twice the radius
        self.map.squares = []
        rows, facts = self._scatter_rows_now(facts)
        for x, y, r, gen, _row in placeedit.scatter_squares(rows, self.things, facts):
            if gen.wcid not in self.hidden and (lv is None or self.level_of(gen) == lv):
                self.map.squares.append((x, y, r if r else 0.5,
                                         "somewhere in here" if r else
                                         "somewhere near here (no GeneratorRadius)"))
        self.map.show_reach = self.reach_box_on
        self.map.set_things(items)
        self._ask_checks()
        self.map.link_lines = self._link_lines()
        if self.sel_item is not None and self.sel_item in self.thing_item:
            self.map.selected = self.thing_item.index(self.sel_item)
        elif self.anchor_picked and self.anchor_at is not None:
            self.map.selected = self.anchor_at
        self._update_template()
        self._fill_legend()
        self._fill_not_drawn()

    def _scatter_rows_now(self, facts):
        """(rows, facts) to draw the Scatter squares from: the rows read, but for a
        generator being built its rows as built and its radius as set here (the
        scatter way's Radius), so a row added or a radius changed is drawn at once."""
        b = self.building
        if b is None or b.mode != GENERATOR:
            return self.scatter_rows, facts
        rows = [r for r in self.scatter_rows if r.value("object_Id") != b.generator] + b.items
        f = copy.copy(facts.get(b.generator)) or placement.Facts(b.generator)
        f.radius = b.radius_now(self._radius_new())
        return rows, {**facts, b.generator: f}

    def _caption_of(self, t, f):
        """The name written beside a generator's square on the map (`MapView.
        generator_captions`), or None for any other thing: a weenie is a generator when
        its file gives it a GeneratorType."""
        if f is None or f.generator_type is None or getattr(t, "treasure", False):
            return None
        return self.name_of(t.wcid) or str(t.wcid)

    def _link_lines(self):
        """A line from each linkable generator to every instance linked to it, for
        the things drawn (those of what is built come first in `things`)."""
        b = self.building
        if b is None or b.mode != INSTANCES or not b.links:
            return []
        at = {}
        for i, k in enumerate(self.thing_item):
            if k < len(b.items) and i < len(self.map.items) and self.map.items[i]["shown"]:
                at[b.items[k].value("guid")] = (self.map.items[i]["x"], self.map.items[i]["y"])
        return [at[p] + at[c] for p, c in ((ln.value("parent_GUID"), ln.value("child_GUID")) for ln in b.links)
                if p in at and c in at]

    def _no_room(self, k):
        """Whether the server could not make item k of what is built where it stands
        (`Building.no_room`, or the walls check: `_wall_of`): marked on the map."""
        b = self.building
        it = b.items[k]
        got = b.pose(it)
        if got is None or b.where_kind(it) not in (placeedit.IN_CELL, placeedit.RELATIVE):
            return False
        if b.no_room(it, *got):
            return True
        v = self._wall_of(it, *got) if not isinstance(b.centre_of(
            it.value("weenie_Class_Id")), str) else None
        return v is not None and v.kind == placephysics.NOT_MADE

    def _indoors(self, k):
        """The room the server makes item k in when it is written outdoors - taken
        into a building's room (core/placeland.py) - else None: marked on the map and
        said in its text."""
        b = self.building
        got = b.pose(b.items[k])
        if got is None or (got[0] & 0xFFFF) >= placeedit.INDOOR_FIRST:
            return None
        if isinstance(b.centre_of(b.items[k].value("weenie_Class_Id")), str):
            return None
        v = self._wall_of(b.items[k], *got)
        if v is None or v.kind not in (placephysics.MADE, placephysics.MOVED, placephysics.PASSED):
            return None
        return v.cell if (v.cell & 0xFFFF) >= placeedit.INDOOR_FIRST else None
