"""Ranges and the Ranges page: "All ranges…", a range added, changed or removed and
its conflicts asked about, a conflict's numbers taken out of a range (`take_out_actions`,
`take_out`), what was joined said (`_joined`), the map and its table picked from either,
the right clicks on both and on a project of the list, bands split, changed, removed and a
Levers band split off, the next free number, and the page shown from the survey in hand.

A part of `ProjectsPanel` (its methods), split out of `view.py` (`view.py`'s docstring
says how the panel works).
"""
from PySide6.QtCore import QModelIndex, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QColorDialog
from core.counting import counted
from core import rangeasks, rightclick
from core import projects as pj
from core import rangemap as rm

from .common import ALL_RANGES, EXCLUDE, KEEP


class Ranges:
    def show_all_ranges(self):
        """"All ranges…": every range of the project picked, a line each, with its
        bands' taken and size - what the one short line leaves out."""
        name = self.current()
        if not name:
            return self.tell(ALL_RANGES, "No project is picked.")
        line = self.projects.survey.ranges_line(name)
        head, _, rest = line.partition(": ")
        text = line if ";  " not in rest and not self.projects.survey.project(name).ranges \
            else head + "\n\n" + "\n".join(rest.split(";  "))
        self.all_ranges_text = text
        return self.tell(f"{ALL_RANGES[:-1]} of {name}", text)

    # ---- the number space the Ranges page shows ---------------
    space = pj.WCIDS                    # the "Numbers:" choice
    # no WCID range below 100,000 or above 2,147,483,647 from any action on the tab; there is no control for it: a suite that predates the floor and drives the panel with
    # small numbers sets it False on its own panel, as the one way to keep those checks as they were
    hold_floor = True

    def _sp(self):
        """The number space a range action works in: the Ranges page's choice while
        that page is shown, else WCIDs (Folders and ranges, the drop-downs elsewhere)."""
        return self.space if self.pages.currentWidget() is self.ranges_page else pj.WCIDS

    def _ssurvey(self, space=None):
        """The survey as that number space sees it (`Survey.in_space`)."""
        space = self._sp() if space is None else space
        return self.projects.survey if space == pj.WCIDS else self.projects.number_survey(space)

    def _ranges(self, name, space=None):
        """The project's ranges of that number space, in the registry."""
        return self.projects.registry.get(name).ranges_of(self._sp() if space is None else space)

    def choose_space(self, space):
        """The "Numbers:" choice: the map, the table and the buttons work in that space."""
        if space not in pj.SPACES or space == self.space:
            return
        self.space = space
        if self.space_box.currentText() != space:
            self.space_box.setCurrentText(space)
        self.range_pick = None
        self._show_ranges(self.projects.survey)
        self.fit_all()
        self.say(f"Ranges shows {space}." + (
            f" They are numbers here: 0x{pj.CLOTHING_FIRST:08X} is {pj.CLOTHING_FIRST:,}; a range's First "
            "and Last are typed in hex, with or without 0x (10000100)." if space == pj.CLOTHING_IDS else ""))

    # ---- ranges -------------------------------------------------------------------
    def _range_input(self, start):
        got = self.ask_range(start)
        if got is None:
            return None
        first, last, note = got[:3]
        sp = self._sp()      # ClothingBase ids are typed in hex, with or without 0x
        return (pj.parse_number(sp, first, "first number" if sp == pj.CLOTHING_IDS else "first WCID"),
                pj.parse_number(sp, last, "last number" if sp == pj.CLOTHING_IDS else "last WCID"), note) + tuple(got[3:])

    def add_range(self, start=None):
        name = self._need_project()
        if name is None:
            return
        try:
            got = self._range_input(start)
            if got is None:
                return
            # his: a conflict does not stop the range - it is said, number by
            # number, with the choice of leaving those numbers out; the project's own
            # ranges are not conflicts, only what others hold
            sp = self._sp()
            found = self._ssurvey(sp).conflicts(name, got[0], got[1], own=False)
            choice = self.ask_conflicts(self._conflicts_said(name, got, found)) if found else KEEP
            if choice is None:
                return self.say("No range was added.")
            if choice == EXCLUDE:
                pieces = pj.without(got[0], got[1], found)
                if not pieces:
                    return self.say(f"Every number of {got[0]:,} to {got[1]:,} is taken: no range was added.")
                joined = []
                for a, b in pieces:
                    self.projects.registry.add_range(name, a, b, *got[2:], space=sp, floor=self.hold_floor)
                    joined += self.projects.registry.join_said
                self.say(f"Added to {name}, leaving out what was taken: "
                         + ", ".join(f"{a:,} to {b:,}" if a != b else f"{a:,}" for a, b in pieces) + "."
                         + "".join(" " + j for j in joined))
                return self.refresh(pick=name)
            notes = self.projects.registry.add_range(name, *got, space=sp, floor=self.hold_floor)
        except pj.ProjectError as err:
            return self._refused(err, f"No range was added to {name}.")
        if found:                       # he was told before he chose: no second window
            self.say(f"Added {got[0]:,} to {got[1]:,} to {name} with {counted(len(found), 'conflict')}; "
                     "listed under Problems." + self._joined())
            return self.refresh(pick=name)
        self._ranges_changed(notes, got)

    def _joined(self):
        """What the last range change joined, or kept apart beside it, with a space
        before it ("" when nothing): said after what the change itself says."""
        return "".join(" " + line for line in self.projects.registry.join_said)

    # ---- a conflict's numbers taken out ----------------
    def take_out_actions(self, name, index, lo, hi):
        """[(label, what to do)]: for each conflict of one range of `name` within lo..hi -
        another project's range overlapping it, or another project's weenie inside it -
        taking its numbers out of this range; for a range, out of that one instead."""
        reg, survey, sp = self.projects.registry, self._ssurvey(), self._sp()
        r = reg.get(name).ranges_of(sp)[index]
        lo, hi = max(lo, r.first), min(hi, r.last)
        acts, covered = [], []

        def span(a, b):
            return f"{a:,}" if a == b else f"{a:,} to {b:,}"
        for p in reg.projects:
            if p.name == reg.get(name).name:
                continue
            for qi, q in enumerate(p.ranges_of(sp)):
                if q.first <= hi and lo <= q.last:
                    a, b = max(r.first, q.first), min(r.last, q.last)
                    covered.append((a, b))
                    acts.append((f"Take {span(a, b)} out of this range ({p.name}'s range {q.first:,} to "
                                 f"{q.last:,} has them)…", lambda a=a, b=b: self.take_out(name, index, a, b)))
                    acts.append((f"Take {span(a, b)} out of {p.name}'s range {q.first:,} to {q.last:,}…",
                                 lambda p=p.name, qi=qi, a=a, b=b: self.take_out(p, qi, a, b)))
        seen = set()
        for item, _own in survey.intruders(name, lo, hi):
            w = item.found.wcid
            if w in seen or any(a <= w <= b for a, b in covered):
                continue
            seen.add(w)
            acts.append((f"Take {w:,} out of this range ({item.found.name or item.found.class_name}, a weenie "
                         f"of {item.project})…", lambda w=w: self.take_out(name, index, w, w)))
        return acts[:12]

    def take_out(self, name, index, first, last):
        """Take first..last out of a range of `name`, after one question saying what it
        becomes and which of the project's own weenies would be left outside its ranges."""
        reg, sp = self.projects.registry, self._sp()
        try:
            plan = reg.cut_range(name, index, first, last, apply=False, space=sp)
        except pj.ProjectError as err:
            return self._refused(err)
        project = reg.get(name)
        rest = [r for i, r in enumerate(project.ranges_of(sp)) if i != index]
        left = sorted({i.found.wcid: i for i in self._ssurvey(sp).by_project.get(project.name, [])
                       if plan.first <= i.found.wcid <= plan.last
                       and not any(i.found.wcid in r for r in rest)}.items())
        if left:
            names = ", ".join(f"{w} {i.found.name or i.found.class_name}" for w, i in left[:8]) \
                + (f" and {len(left) - 8} more" if len(left) > 8 else "")
            mine = (f"{project.name} has {counted(len(left), 'weenie')} in {plan.span()}: {names}, which would then be "
                    f"outside {project.name}'s ranges (listed under Problems).")
        else:
            mine = f"{project.name} has no weenie in {plan.span()}."
        text = (f"Take {plan.span()} out of {project.name}'s range {plan.was.text()}?\n\n"
                + "\n".join(plan.lines()) + "\n" + mine)
        if not self.confirm("Take numbers out of a range", text):
            return self.say("No range was changed.")
        try:
            done = reg.cut_range(name, index, first, last, space=sp)
        except pj.ProjectError as err:
            return self._refused(err)
        self.range_pick = None
        self.say(f"Took {done.span()} out of {project.name}'s range {done.was.text()}. " + done.lines()[0])
        self.refresh(pick=project.name)

    # ---- a range bar's end dragged on the map ---------------------
    def _edge_plan(self, name, index, end, want):
        """(range as it is, first, last it would become, words for the line under the map)."""
        r = self._ranges(name)[index]
        reach, why = self._ssurvey().edge_room(name, index, end, want)
        if self.hold_floor and self._sp() == pj.WCIDS:        # the floor and the top: a bar's end stops there
            if end == "first" and reach < min(pj.WCID_FLOOR, r.first):
                reach, why = min(pj.WCID_FLOOR, r.first), f"a WCID range starts at {pj.WCID_FLOOR:,} or above"
            elif end == "last" and reach > max(pj.WCID_TOP, r.last):
                reach, why = max(pj.WCID_TOP, r.last), f"a WCID range ends at {pj.WCID_TOP:,} or below"
        first, last = (r.first, reach) if end == "last" else (reach, r.last)
        more = (last - first + 1) - r.size
        if more == 0:
            words = f"{name}'s range {r.text()}: as it is"
        else:
            words = (f"{name}'s range {r.text()} becomes {first:,} to {last:,} ({more:+,}): let go to "
                     + ("grow" if more > 0 else "shrink") + " it")
        if reach != want and why:
            words += f". It stops at {reach:,}: {why}."
        return r, first, last, words

    def edge_dragging(self, name, index, end, want):
        """As a bar's end moves: what the range would become, drawn and said under the map."""
        try:
            _r, first, last, words = self._edge_plan(name, index, end, want)
        except (pj.ProjectError, IndexError):
            return
        self.map.show_stretch(first, last)
        self._map_hovered(words)

    def edge_dropped(self, name, index, end, want):
        """A bar's end let go: the range grows or shrinks to where it may, and joins a
        range it now touches (`join_ranges`)."""
        try:
            r, first, last, words = self._edge_plan(name, index, end, want)
            if (first, last) == (r.first, r.last):
                self._map_hovered("")
                return self.say(f"{name}'s range {r.text()} is as it was." + (
                    words[words.index(" It stops"):] if " It stops" in words else ""))
            self.projects.registry.set_range(name, index, first, last, r.note, space=self._sp(), floor=self.hold_floor)
        except (pj.ProjectError, IndexError) as err:
            return self._refused(err, f"Not changed: the range of {name} is kept as it was.")
        self._map_hovered("")
        self.say(f"{name}'s range {r.text()} is now {first:,} to {last:,}."
                 + (words[words.index(" It stops"):] if " It stops" in words else "") + self._joined())
        self.refresh(pick=name)

    def edge_cancelled(self):
        self._map_hovered("Cancelled: the range is as it was.")
        self.say("Cancelled: the range is as it was.")

    def _conflicts_said(self, name, got, found):
        """The question's text: each conflict's numbers and what has them (`core/rangeasks.py`)."""
        return rangeasks.conflicts_said(name, got, found)

    def ask_conflicts(self, text):
        """EXCLUDE (leave the taken numbers out), KEEP (add the whole range anyway) or
        None (add nothing): `core/rangeasks.py`."""
        return rangeasks.ask_conflicts(self, text)

    def _picked_range(self):
        """The index of the picked range of the picked project: the one picked on the map or in its
        table (its project becomes the picked project)."""
        pick = self.range_pick
        if pick is None or pick[0] is None or self.projects.registry.find(pick[0]) is None:
            self.say("Pick a range on the map or in the table first.")
            return None
        if pick[0] != self.current():
            self.pick_project(pick[0])
        return pick[1]

    def pick_project(self, name):
        for i in range(self.plist.count()):
            if self.plist.item(i).data(Qt.UserRole) == name:
                self.plist.setCurrentRow(i)

    # ---- the Ranges page ---------------------------------------------------------------
    def fit_all(self):
        self.map.view.fit_all()
        self.map.relayout()

    def fit_project(self):
        name = self._need_project()
        if name is None:
            return
        if not self.map.view.fit_project(name):
            return self.say(f"{name} has no ranges and no weenies to show yet.")
        self.map.relayout()

    def _map_hovered(self, words):
        self.hover.set_full(words)

    def pick_range(self, key, zoom=False):
        """Pick a range, a band or a free stretch on the map and in the table at
        once; `zoom` fills the map with the range picked."""
        self.range_pick = key
        self.map.view.picked = key if key is not None and key[0] is not None else None
        if zoom:
            r = self._ssurvey().project(key[0]).ranges[key[1]]
            self.map.view.fit_span(r.first, r.last)
        self.map.relayout()
        row = next((r for r, row in enumerate(self.amodel.rows) if row[-1] == key), None)
        if row is None:
            self.aview.clearSelection()
            self.aview.setCurrentIndex(QModelIndex())
        else:
            self.aview.selectRow(row)

    def _range_row_picked(self, current, _previous=None):
        if not current.isValid():
            return
        key = self.amodel.rows[current.row()][-1]
        self.range_pick = key
        self.map.view.picked = key if key[0] is not None else None
        self.map.relayout()

    def map_clicked(self, hit):
        """A click on the map: a weenie's own mark in no range is said; a
        range is picked and, when it was not the one picked, filled into view;
        empty space is remembered for "Add a range here…"."""
        self.free_run = hit.free
        if hit.project and len(hit.wcids) == 1 and hit.first == hit.last and hit.index is None:
            return self.say(rm.describe(self.map.view, hit))     # a weenie's own mark, in no range
        if hit.project and hit.index is not None:
            key = (hit.project, hit.index, hit.band)
            before = self.range_pick
            self.pick_range(key, zoom=before is None or before[:2] != key[:2])
            return self.say(rm.describe(self.map.view, hit))
        self.pick_range(None)
        if hit.free is not None:
            self.say(f"Free run {hit.free[0]:,} to {hit.free[1]:,}: Add a range here… gives it to "
                     f"{self.current() or 'a project'}.")

    def map_actions(self, hit):
        """[(label, what to do)] for a right click at a place of the map: on a run of
        a project's weenies outside its ranges, bringing it in; on a range, its
        actions and stretching it over the project's outside weenies; anywhere
        else, a range there."""
        if hit.project and hit.index is not None:
            self.pick_range((hit.project, hit.index, hit.band))
            sp = self._sp()
            acts = [("Change…", self.change_picked), ("Remove", self.remove_picked)]
            if sp in (pj.WCIDS, pj.TREASURE_TYPES):         # recipe and ClothingBase ranges have no bands
                acts.append(("Split into bands…", self.split_into_bands))
            name, index = hit.project, hit.index
            if sp == pj.WCIDS and self._levers_band(name, index, hit.band) is not None:
                acts.append(("Split off a Levers band…", self.split_levers))
            acts.append(("Add a range here…", lambda: self._add_range_at(name, (hit.first, hit.last))))
            acts.append(("Colour…", lambda: self.colour_range(name, index)))
            if self._ranges(name)[index].colour:
                acts.append(("Use the project's colour", lambda: self.colour_range(name, index, "")))
            out = [i.found.wcid for i in self.projects.survey.outside_ranges(hit.project)] if sp == pj.WCIDS else []
            if out:
                acts.append((f"Stretch to cover {name}'s weenies outside it…",
                             lambda: self._stretch(name, index, sorted(set(out)))))
            taken = self.take_out_actions(name, index, hit.first, hit.last)    # the conflicts under the pointer
            return acts + taken + [None, (ALL_RANGES, lambda: self._all_ranges_of(name))]
        if hit.project and hit.outside is not None and self._sp() == pj.WCIDS:
            first, last, wcids = hit.outside
            name = hit.project
            span = f"{first:,}" if first == last else f"{first:,}-{last:,}"
            return [(f"Add {span} to {name}'s ranges", lambda: self.add_wcids_to_ranges(name, list(wcids)))]
        # empty space anywhere: a folded gap, the stock lane, the axis and under the lanes too.
        # The lane's project where there is one, else the project picked; the free
        # run under the pointer, else the numbers of that pixel (Add range asks
        # about whatever is taken there)
        lanes = self.map.view.space.lanes
        name = hit.project or (lanes[hit.lane].project if isinstance(hit.lane, int) and not isinstance(hit.lane, bool)
                               and 0 <= hit.lane < len(lanes) else self.current())
        if not name:
            return [("Add a range here…", self._need_project)]
        self.free_run = hit.free or (hit.first, hit.last)
        self.pick_project(name)
        return [("Add a range here…", self.add_range_here)]

    def ask_colour(self, start=""):
        """"#rrggbb" picked in the standard colour dialog, or None."""
        got = QColorDialog.getColor(QColor(start) if start else QColor("#3d85c6"), self, "Colour of the range")
        return got.name() if got.isValid() else None

    def colour_range(self, name, index, colour=None):
        """Give a range a colour of its own (asked for with `ask_colour` unless
        `colour` is given; "" goes back to its project's)."""
        reg = self.projects.registry
        try:
            r = self._ranges(name)[index]
            if colour is None:
                colour = self.ask_colour(r.colour)
                if colour is None:
                    return self.say("No colour was changed.")
            reg.set_colour(name, index, colour, space=self._sp())
        except (pj.ProjectError, IndexError) as err:
            return self._refused(err)
        self.say(f"{r.text()} of {name} " + (f"is now drawn in {colour}." if colour else
                                              f"is drawn in {name}'s colour again."))
        self.refresh(pick=name)

    def map_menu(self, hit, where):
        actions = self.map_actions(hit)
        if actions:
            self.show_menu(actions, where)

    def _project_rows(self, hit):
        """The project list's right click (core/rightclick.py), the rows of the drawing: Make this
        the current project, Rename…; Delete project…; then File's Export weenie list as .csv… and Reload from disk, kept from
        before. Nothing off a row."""
        if hit is None or self.plist.item(hit.row()) is None:
            return []
        b = self.buttons
        return ([b["current"], b["rename"], None, b["remove"], None]
                + rightclick.from_rows(self.file_rows, b["export"], b["rescan"]))

    def _add_range_at(self, name, numbers):
        """"Add a range here…" from a range's right click: the project of that range, and with
        `numbers` (first, last) the numbers under the pointer typed in; with none, the window blank."""
        self.pick_project(name)
        if numbers is None:
            return self.add_range()
        self.free_run = numbers
        self.add_range_here()

    def _all_ranges_of(self, name):
        """"All ranges…" from a range's right click: that project's."""
        self.pick_project(name)
        self.show_all_ranges()

    def table_actions(self, row):
        """[(label, what to do)] for a right click on a row of the Ranges page's table:
        a range's or a band's own actions, as on the map; on a free stretch, a range
        there."""
        if not 0 <= row < len(self.amodel.rows):
            return []
        key = self.amodel.rows[row][-1]
        if key[0] is None:                      # a free stretch: (None, first, last)
            if self._need_project() is None:
                return []
            self.free_run = (key[1], key[2])
            return [("Add a range here…", self.add_range_here)]
        self.pick_range(key)
        name, index = key[0], key[1]
        acts = [("Change…", self.change_picked), ("Remove", self.remove_picked)]
        if self._sp() in (pj.WCIDS, pj.TREASURE_TYPES):
            acts.append(("Split into bands…", self.split_into_bands))
        if self._sp() == pj.WCIDS and self._levers_band(name, index, key[2]) is not None:
            acts.append(("Split off a Levers band…", self.split_levers))
        acts.append(("Add a range here…", lambda: self._add_range_at(name, None)))
        acts.append(("Colour…", lambda: self.colour_range(name, index)))
        r = self._ranges(name)[index]
        if r.colour:
            acts.append(("Use the project's colour", lambda: self.colour_range(name, index, "")))
        taken = self.take_out_actions(name, index, r.first, r.last)       # every conflict of the range
        return acts + taken + [None, (ALL_RANGES, lambda: self._all_ranges_of(name))]

    def _table_menu(self, pos):
        index = self.aview.indexAt(pos)
        if not index.isValid():
            return
        self.aview.setCurrentIndex(index)
        actions = self.table_actions(index.row())
        if actions:
            self.show_menu(actions, self.aview.viewport().mapToGlobal(pos))

    def map_selected(self, lane_project, first, last, where):
        """A stretch of the map dragged over with the right button: offered as a range
        of that lane's project (the picked project on the stock lane or the axis)."""
        name = lane_project or self.current()
        if not name:
            return self.say("Make a project first: New project.")
        self.show_menu(self.selection_actions(name, first, last), where)

    def selection_actions(self, name, first, last):
        def add():
            self.pick_project(name)
            self.add_range(start=(first, last, ""))
        return [(f"Add {first:,} to {last:,} as a range of {name}…", add)]

    def add_range_here(self):
        """Add range…, with the free run last clicked on the map already typed."""
        if self.free_run is None:
            return self.say("Click an empty stretch of the map first: the free run under the pointer "
                            "is offered.")
        self.add_range(start=(self.free_run[0], self.free_run[1], ""))

    def change_picked(self):
        """Change… on the Ranges page: the picked band, or the picked range."""
        pick = self.range_pick
        if pick is not None and pick[0] is not None and pick[2] is not None and self._sp() == pj.WCIDS:
            return self.change_band()
        self.change_range()

    def remove_picked(self):
        pick = self.range_pick
        if pick is not None and pick[0] is not None and pick[2] is not None and self._sp() == pj.WCIDS:
            return self.remove_band()
        self.remove_range()

    def split_into_bands(self):
        """Divide the picked range into bands by kind."""
        index = self._picked_range() if self._need_project() is not None else None
        if index is None:
            return
        name = self.current()
        sp = self._sp()
        if sp == pj.TREASURE_TYPES:                 # named bands, as the Treasure page's Bands… makes them
            return self._treasure_bands_at(name, index)
        if sp != pj.WCIDS:
            return self.say(f"{sp[:-1]} ranges have no bands.")
        try:
            bands = self.ask_bands(name, index)
            if bands is None:
                return
            kept = self.projects.registry.set_bands(name, index, bands)
        except pj.ProjectError as err:
            return self._refused(err)
        self.say(f"{counted(len(kept), 'band')} in {self.projects.registry.get(name).ranges[index].text()}."
                 if kept else "The range has no bands now.")
        self.refresh(pick=name)

    def change_band(self):
        index = self._picked_range()
        if index is None:
            return
        name, band = self.current(), self.range_pick[2]
        r = self.projects.registry.get(name).ranges[index]
        try:
            got = self.ask_band(name, index, band)
            if got is None:
                return
            kind, first, last, note = got
            new = pj.Band(pj.parse_wcid(first, "first WCID"), pj.parse_wcid(last, "last WCID"), kind, note)
            self.projects.registry.set_bands(name, index, [b for i, b in enumerate(r.bands) if i != band] + [new])
        except pj.ProjectError as err:
            return self._refused(err, f"Not changed: the band {r.bands[band].text()} is kept as it was.")
        self.range_pick = (name, index, None)
        self.say(f"The band is now {pj.shown(pj.kind_name(kind))} {new.first:,} to {new.last:,}.")
        self.refresh(pick=name)

    def remove_band(self):
        index = self._picked_range()
        if index is None:
            return
        name, band = self.current(), self.range_pick[2]
        r = self.projects.registry.get(name).ranges[index]
        if not self.confirm("Remove band", f"Take the band {r.bands[band].text()} away from {r.text()} "
                            f"of \"{name}\"? Its numbers become unassigned; weenies stay where they are."):
            return
        try:
            self.projects.registry.set_bands(name, index, [b for i, b in enumerate(r.bands) if i != band])
        except pj.ProjectError as err:
            return self._refused(err)
        self.range_pick = (name, index, None)
        self.refresh(pick=name)

    def _levers_band(self, name, index, band):
        """The index of the Controllers band a Levers band can be split from: the
        band picked when it is one, else the range's only Controllers band; None
        when there is none, or the project already has a Levers band."""
        project = self.projects.registry.find(name) if name else None
        if project is None or not 0 <= index < len(project.ranges) or pj.has_levers_band(project):
            return None
        bands = project.ranges[index].bands
        if band is not None:
            return band if 0 <= band < len(bands) and bands[band].kind == pj.CONTROLS else None
        found = [i for i, b in enumerate(bands) if b.kind == pj.CONTROLS]
        return found[0] if len(found) == 1 else None

    def split_levers(self):
        """Cut a Controllers band in two where he says: from that number to the
        band's end becomes a Levers band. Nothing is renumbered."""
        index = self._picked_range() if self._need_project() is not None else None
        if index is None:
            return
        name = self.current()
        pick = self.range_pick if self.pages.currentWidget() is self.ranges_page else None
        band = self._levers_band(name, index, pick[2] if pick else None)
        if band is None:
            project = self.projects.registry.get(name)
            return self.say(f'"{name}" already has a Levers band.' if pj.has_levers_band(project)
                            else "Pick a Building blocks band first (on the map or in the table).")
        b = self.projects.registry.get(name).ranges[index].bands[band]
        start = b.first + (b.size + 1) // 2
        text = self.ask_text("Split off a Levers band",
                             f"The band {b.text()} holds building blocks and levers alike. From which number "
                             f"should the Levers band start ({b.first + 1:,} to {b.last:,})? Numbers "
                             "below it stay Building blocks. No weenie is renumbered: a lever already "
                             "below it stays, and is then noted as another kind.", str(start))
        if text is None:
            return
        try:
            low, high = self.projects.registry.split_levers(name, index, band,
                                                            pj.parse_wcid(text, "first number"))
        except pj.ProjectError as err:
            return self._refused(err)
        self.range_pick = (name, index, None)
        self.say(f"Split: {low.text()}, and {high.text()}. New levers take their numbers there.")
        self.refresh(pick=name)

    def next_free(self):
        """Say the picked project's next free WCID, and each band's."""
        name = self._need_project()
        if name is None:
            return
        sp = self._sp()
        if sp == pj.RECIPE_IDS:
            return self.next_recipe_id()
        if sp == pj.TREASURE_TYPES:
            return self.next_treasure_id()
        if sp == pj.CLOTHING_IDS:
            c, _r = self.projects.next_clothing_id(name, {i.found.wcid for i in self._ssurvey(sp).items})
            lines = [f"Next free ClothingBase id in {name}: " + (f"0x{c:08X} ({c:,})" if c is not None else
                     "none: " + ("every ClothingBase range is full." if self._ranges(name, sp)
                                 else f"{name} has no ClothingBase range."))]
        else:
            lines = self.projects.survey.next_free_lines(name)
        self.say("; ".join(lines))
        self.tell("Next free", "\n".join(lines))

    def _ranges_header_clicked(self, column):
        again = self.asorted is not None and self.asorted[0] == column and self.asorted[1] == Qt.AscendingOrder
        self.sort_ranges(column, Qt.DescendingOrder if again else Qt.AscendingOrder)

    def sort_ranges(self, column, order):
        """Order the Ranges table by a column, on the model's own rows."""
        self.asorted = (column, order)
        head = self.aview.horizontalHeader()
        head.setSortIndicatorShown(True)
        head.setSortIndicator(column, order)
        self.amodel.sort_rows(column, order)
        self.pick_range(self.range_pick)

    def change_range(self):
        index = self._picked_range() if self._need_project() is not None else None
        if index is None:
            return
        name = self.current()              # the range's own project: picking it may have changed the project
        sp = self._sp()
        r = self._ranges(name, sp)[index]
        self._changing = index
        try:
            got = self._range_input((r.first, r.last, r.note) + ((r.colour,) if r.colour else ()))
            if got is None:
                return
            notes = self.projects.registry.set_range(name, index, *got, space=sp, floor=self.hold_floor)
        except pj.ProjectError as err:
            # the reason alone stood on the status line after the box closed, and read as
            # the range itself (a tester saw "1,500,000 to 150,000" on the Projects
            # panel while the Weenies tab, rightly, said 1,500,000 to 15,000,000)
            return self._refused(err, f"Not changed: {r.text()} of {name} is kept as it was.")
        finally:
            self._changing = None
        self._ranges_changed(notes, got)

    def remove_range(self):
        index = self._picked_range() if self._need_project() is not None else None
        if index is None:
            return
        name = self.current()              # the range's own project: picking it may have changed the project
        sp = self._sp()
        r = self._ranges(name, sp)[index]
        if not self.confirm("Remove range", f"Take {r.text()} away from \"{name}\"? Weenies "
                            "in it stay where they are."
                            + (f" Its {counted(len(r.bands), 'band goes', 'bands go')} with it." if r.bands else "")):
            return
        try:
            self.projects.registry.remove_range(name, index, space=sp)
        except pj.ProjectError as err:
            return self._refused(err)
        self._ranges_changed([])

    def _ranges_changed(self, notes, added=None):
        """After a range was added, changed or removed: say which ranges it
        overlaps, and which weenies of other projects already sit inside it."""
        text = []
        if notes:
            self.say(" ".join(notes) + self._joined())
            text.append("\n".join(notes) + "\n\nThe range was kept; it is listed "
                        "under Problems.")
        inside = self._ssurvey().intruders(self.current(), added[0], added[1]) if added else []
        if inside:
            lines = [f"{i.found.wcid} {i.found.name or i.found.class_name} - project {i.project}, "
                     + (f"in its own range {own.text()}" if own is not None else "outside its ranges")
                     for i, own in inside[:12]]
            if len(inside) > 12:
                lines.append(f"… and {len(inside) - 12} more")
            text.append(f"{counted(len(inside), 'weenie of another project has', 'weenies of other projects have')} a "
                        f"WCID inside {added[0]:,} to {added[1]:,}:\n" + "\n".join(lines))
            if not notes:
                self.say(f"{counted(len(inside), 'weenie of another project is', 'weenies of other projects are')} "
                         f"inside {added[0]:,} to {added[1]:,}."
                         + self._joined())
        if text:
            self.tell("Ranges overlap" if notes else "Other projects' weenies in this range",
                      "\n\n".join(text))
        elif self._joined():
            self.say(self._joined().strip())
        self.refresh(pick=self.current())

    def _show_ranges(self, survey):
        """The Ranges page: the map and its table, from the survey in hand, in the
        number space chosen ("Numbers:")."""
        if self.space != pj.WCIDS:
            survey = self.projects.number_survey(self.space)
            self.map.set_space(rm.Space(survey, sorted(survey.stock)))
        else:
            self.map.set_space(rm.Space(survey, self.stock_numbers))
        lines = self.map.view.space.overlap_lines()
        self.overlaps.set_full(("Overlaps: " + ";  ".join(lines)) if lines else "")
        self.overlaps.setVisible(bool(lines))
        rows = []
        for r in survey.range_table():
            free = None if r.used is None else r.size - r.used
            rows.append((r.project, r.name, r.what, pj.shown(r.kind), r.first, r.last, r.used, r.size,
                         r.size if r.what == "free" else free, r.next_free, r.other_kind, r.key))
        self.amodel.hues = {r.key: r.colour for r in survey.range_table() if r.colour and r.what == "range"}
        self.amodel.set_rows(rows, order=self.asorted)
        pick = self.range_pick
        if pick is not None and not any(row[-1] == pick for row in rows):
            pick = None
        self.pick_range(pick)
