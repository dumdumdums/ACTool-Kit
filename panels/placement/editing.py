"""Building: the mode, a `core.placeedit.Building` made and merged, clicks that place,
drags and turns, Heading and Height, Delete, Duplicate, Undo and Redo (`view.py`'s
docstring says how the editor works).

A part of `PlacementPanel` (its methods, unchanged), split out of `view.py` with no
change in behaviour.
"""
import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QListWidgetItem

from core.counting import counted
from core import placealone, placeedit, placement, placephysics, settings, linkable, prompts
from core.landblock import landblockfiles

from .common import (GENERATOR, HEIGHT_TIP, INSTANCES, K, LOOKING, _metres, MODES, NOT_WRITTEN, PLACE, ROW,
                     SELECT)
from .pickers import NewGenForm


class Editing:
    # ---- building ------------------------------------------------------------
    def mode(self):
        return MODES[max(self.mode_box.currentIndex(), 0)][0]

    def _may_drop(self, doing):
        """Whether edits not saved may be lost, asking when there are some: one question
        naming each unsaved thing, with Save, Discard and Cancel, and no way to turn it
        off."""
        if not self.has_unsaved() or self._reloading:
            return True
        return self.ask_drop(f"What you have built here is not saved. {doing[0].upper()}{doing[1:]} and lose it?",
                             doing)

    def _building_unsaved(self, b):
        """The one test of unsaved work, for the question before something drops it
        (`_may_drop`), the closing window (`unsaved_work`) and the header: what is built
        is not what was read or last written (`Building.changed`: where the undo
        history stands against where it stood then, so undoing every edit is unchanged),
        or a new generator or a filed generator's basics typed are not written."""
        return b.changed() or self.new_gen is not None or bool(self.basics_edit)

    def has_unsaved(self):
        b = self._held()
        return b is not None and self._building_unsaved(b)

    def _mode_changed(self, _i):
        if self.building is not None and self.building.mode != self.mode() \
                and not self._may_drop("stop building it"):
            self.mode_box.blockSignals(True)
            self.mode_box.setCurrentIndex(next(i for i, m in enumerate(MODES)
                                               if m[0] == self.building.mode))
            self.mode_box.blockSignals(False)
            return
        self.start_building(self.mode())
        if self.mode() is LOOKING and self.landblock is not None:
            self.say("Locked: things can be looked at and picked, not moved. Press "
                     "\"Lock: on\", over the map, to edit again.")

    def start_building(self, mode, generator=None):
        """Begin anew: nothing (LOOKING), this landblock's instances, or a generator's
        rows (the one in the generator box unless named). No floor plan is needed:
        without one, a thing moved keeps its cell and height (`_moved`), and nothing
        new is placed."""
        self.building, self.sel_item, self.new_gen = None, None, None
        self.basics_edit, self.basics_from, self.basics_file = {}, None, None
        self.anchor_picked = False
        self.set_tool(SELECT)
        self.spot_button.setChecked(False)
        self.stashed = None
        if mode is not LOOKING and self.landblock is not None and not self.looking_base:
            self._make_building(mode, generator)
        self._edited()

    def _make_building(self, mode, generator=None):
        if mode == INSTANCES:
            self.building = placeedit.Building.for_instances(self.reading, self.landblock,
                                                             self.plan)
            self.building.server = self._server_now()
            self._read_server()
            self._add_pending()
            return
        wcid = generator if generator is not None else self._generator_wanted()
        if wcid is None:
            return
        rows = self.reading.generator_rows(wcid) or self.folder_rows.generator_rows(wcid)
        base, _u = placement.lay_out(self._both(), self.landblock, self.facts(),
                                     rotation_offset=self.turned.isChecked() or False)
        copies = [t for t in base if t.wcid == wcid and t.how in (placement.FROM_INSTANCE,
                                                                  placement.FROM_CELL)]
        anchor = None
        if copies:
            t = copies[0]
            more = f" (the first of {len(copies)})" if len(copies) > 1 else ""
            own = t.how == placement.FROM_INSTANCE and t.row is not None
            anchor = placeedit.Anchor(t.cell, t.origin, t.rotation,
                                      what=f"{t.how}, {t.row.where()}{more}",
                                      guid=t.row.value("guid") if own else None)
        self.building = placeedit.Building.for_generator(
            wcid, rows, self.landblock, self.plan, self.facts().get(wcid), anchor,
            self.turned.isChecked())

    def _centre_of(self, wcid):
        """The centre of a weenie's first sphere as the server takes it - the
        Setup's at the weenie's DefaultScale, or the dummy sphere's, unscaled
        (core/placephysics.py, spheres_for) - from its Setup in the portal dat; None
        while that is not known yet; why not, as text, when it cannot be."""
        body = self._body_of(wcid)
        if not isinstance(body, tuple):
            return body
        spheres, scale, _wtype = body
        return tuple(placephysics.spheres_for(spheres, scale)[0][:3])

    def base_rows(self, lb=None):
        """Base ACE's own instance rows for a landblock (the one shown), when they are
        in hand - shown or not - else None."""
        lb = self.landblock if lb is None else lb
        got = self.base_read.get(lb) if lb is not None else None
        if got is None:
            return None
        return [row for row in got[1].instances
                if landblockfiles.landblock_of_row(row) == lb]

    def _generator_wanted(self):
        """The generator whose rows are built next: one opened from the map or chosen in "How a weenie
        is placed" (`gen_wcid`; the old generator box, typed or picked, went with the whole panel)."""
        return self.gen_wcid

    def _generator_picked(self):
        wcid = self._generator_wanted()
        if wcid is None:
            self.say("Type a generator's WCID, or pick one loaded")
            return
        if self.building is not None and self.building.generator != wcid \
                and not self._may_drop("build another generator's rows"):
            return
        if self.mode() != GENERATOR:
            self.mode_box.setCurrentIndex(2)           # starts it
        else:
            self.start_building(GENERATOR, wcid)

    def new_gen_form(self):
        """The form, told whether the landblock open is a dungeon or open land (its words differ)."""
        return NewGenForm(self.projects, set(), self, dungeon=bool(getattr(self.plan, "dungeon", False)))

    def ask_new_generator(self):
        """The form for a new generator: a newgen.Request, or None when cancelled.
        Replaced by the tests."""
        form = self.new_gen_form()
        if form.exec() != QDialog.Accepted:
            return None
        return form.request()

    def new_generator(self):
        """"New generator…": ask for a name, a project and whether it stands in the
        landblock; then the next click on the floor puts it there. It exists only in
        memory until Save as."""
        b = self.building
        self.gen_wcid = b.generator if b is not None and b.mode == GENERATOR else None
        if self.landblock is None:
            self.say("Open a landblock first: a new generator is made on its floor plan")
            return
        if not self._may_drop("start a new generator"):
            return
        req = self.ask_new_generator()
        if req is None:
            self.say("No new generator made")
            return
        self.mode_box.blockSignals(True)
        self.mode_box.setCurrentIndex(next(i for i, m in enumerate(MODES) if m[0] == GENERATOR))
        self.mode_box.blockSignals(False)
        self.start_building(GENERATOR, req.wcid)
        if self.building is None:
            return
        self._want_server()                 # its own instance needs the GUIDs taken
        self.new_gen = req
        self.spot_button.setChecked(True)
        self.say("Click the floor where the generator stands")
        self._show_save_state()             # Save is the new generator's now

    def _fill_generators(self):
        """The generators loaded, any with rows (`gen_wcids`): the choices of "How a weenie is placed"
        under the exact and relative ways (`_fill_add_to`)."""
        self.gen_wcids = sorted({r.value("object_Id") for r in self.reading.generators
                                 + self.folder_rows.generators
                                 if isinstance(r.value("object_Id"), int)})
        self._fill_add_to()

    def _both(self):
        both = placement.Reading()
        both.merge(self.reading)
        both.generators += [r for r in self.folder_rows.generators
                            if r.value("object_Id") not in self.reading.weenies]
        return both

    def _merge_building(self, facts):
        """Put what is being built first in `things`, the rest after it to be seen
        around it: in instance mode every instance is the building's; in generator
        mode that generator's rows are."""
        b = self.building
        b.plan = self.plan
        b.rotation_offset = self.turned.isChecked()
        b.sphere_of = self._centre_of
        b.wall_of = self._wall_of
        base = self.base_rows(b.landblock) or []
        b.base_guids = {g for g in (r.value("guid") for r in base) if isinstance(g, int)}
        anchor_thing = None
        if b.mode == GENERATOR:
            b.facts = facts.get(b.generator)
            if b.anchor is not None:
                anchor_thing = placement.Thing(b.generator, b.anchor.cell, b.anchor.origin,
                                               b.anchor.rotation, None,
                                               f"Where the generator stands: {b.anchor.what}")
        how = {placeedit.IN_CELL: placement.FROM_CELL,
               placeedit.RELATIVE: placement.FROM_RELATIVE,
               placeedit.AT_GENERATOR: placement.FROM_GENERATOR}
        mine, gone = [], []
        for k, it in enumerate(b.items):
            got = b.pose(it)
            kind = b.where_kind(it)
            if b.mode == GENERATOR and it.value("weenie_Class_Id") == linkable.PLACEHOLDER:
                gone.append((it, linkable.PLACEHOLDER_WHY))   # never made: not a thing on the map
                continue
            if got is None or kind not in how:
                gone.append((it, self._why_not(kind)))
                continue
            where = it.value("where_Create", 0) or 0
            if b.mode == INSTANCES:
                t = placement.Thing(it.value("weenie_Class_Id"), got[0], got[1], got[2], it,
                                    placement.FROM_INSTANCE)
            else:
                t = placement.Thing(it.value("weenie_Class_Id"), got[0], got[1], got[2], it,
                                    how[kind], None if kind == placeedit.IN_CELL
                                    else anchor_thing, bool(where & placement.TREASURE))
            mine.append(t)
            self.thing_item.append(k)
        if b.mode == INSTANCES:
            rest = [t for t in self.things if t.how != placement.FROM_INSTANCE]
            unplaced = list(self.unplaced)
        else:
            rest = [t for t in self.things if not (t.row is not None
                    and t.row.table == placement.GENERATOR
                    and t.row.value("object_Id") == b.generator)]
            unplaced = [(r, w) for r, w in self.unplaced if r.value("object_Id") != b.generator]
        self.anchor_at = None
        if anchor_thing is not None and self._anchor_draggable():
            guid = b.anchor.guid
            rest = [t for t in rest if not (
                guid is not None and t.how == placement.FROM_INSTANCE and t.row is not None
                and t.row.value("guid") == guid)]
            self.anchor_at = len(mine)
            mine.append(anchor_thing)
        self.things = mine + rest
        self.unplaced = gone + unplaced
        if self.sel_item is not None and self.sel_item >= len(b.items):
            self.sel_item = None

    def _anchor_draggable(self):
        """Whether the generator itself can be dragged and turned on the map: a
        generator's rows being built, standing by a spot set on the map (a new one's
        among them) or by its own landblock instance on this landblock."""
        b = self.building
        return (b is not None and b.mode == GENERATOR and b.anchor is not None
                and (b.anchor.preview or b.anchor.guid is not None))

    def _why_not(self, kind):
        if kind == placeedit.SCATTER:
            return "scattered at random around its generator (Scatter): drawn as a square, twice its radius wide"
        if kind == placeedit.ELSEWHERE:
            return "made in its generator's inventory or shop: not on the map"
        return "placed from the generator, which stands nowhere yet: set its spot"

    def _level_at(self, cell, z):
        if self.plan is None:
            return None
        c = self.plan.cells.get(cell)
        return c.level if c is not None else self.plan.level_of_height(z)

    def _item_of(self, i):
        return self.thing_item[i] if 0 <= i < len(self.thing_item) else None

    def _edited(self, select=None):
        """After any edit: lay it all out again, and the controls and checks."""
        if select is not None:
            self.sel_item, self.anchor_picked = select, False
        self.relayout()
        self._update_edit_state()
        self._fill_checks()
        if self.sel_item is not None and self.sel_item in self.thing_item:
            self.show_thing(self.thing_item.index(self.sel_item))
        elif self.anchor_picked and self.anchor_at is not None:
            self.show_thing(self.anchor_at)
        if getattr(self, "to_place_page", None) is not None:
            self.to_place_page.edited()             # a row placed ticks; Place lets go once it stands

    def _update_edit_state(self):
        b = self.building
        building = b is not None
        gen = building and b.mode == GENERATOR
        self.edit_tools.setVisible(self.mode() is not LOOKING)
        self._show_mode()
        for w in (self.spot_button, self.relative_new, self.switch_button):
            w.setVisible(self.mode() == GENERATOR)
        self.head_box.setVisible(self.mode() is not LOOKING)
        self.edit_float.place()               # its buttons come and go with the mode
        self.head_box.setEnabled(self.mode() is not LOOKING)
        self.note_line.setText(NOT_WRITTEN + (" \u00b7 " + self.guid_text()
                                               if self.guid_text() else ""))
        if self.guid_text():
            self.note_line.setToolTip(f"{self.note_line.text()}\n\n{self.guid_tip()}")
        it = b.items[self.sel_item] if building and self.sel_item is not None else None
        movable = it is not None and b.movable(it)
        self.sql_button.setEnabled(building)
        self._show_save_state()
        self.sql_follow()                      # a landblock tab's SQL view, while it is shown (`lbtab.py`)
        self._show_version_line()
        self.spot_button.setEnabled(gen)
        self.dup_button.setEnabled(movable)
        self.delete_button.setEnabled(it is not None)
        self.undo_button.setEnabled(building and b.can_undo())
        self.redo_button.setEnabled(building and b.can_redo())
        kind = b.where_kind(it) if it is not None else None
        self.switch_button.setEnabled(gen and b.anchor is not None
                                      and kind in (placeedit.IN_CELL, placeedit.RELATIVE))
        self.switch_button.setText("Make it fixed in its cell" if kind == placeedit.RELATIVE
                                   else "Make it relative")
        turned = (placement.heading_of(*b.pose(it)[2]) if movable else
                  placement.heading_of(*b.anchor.rotation)
                  if self.anchor_picked and self._anchor_draggable() else None)
        if turned is not None:
            self.heading.blockSignals(True)
            self.heading.setValue(turned % 360.0)
            self.heading.blockSignals(False)
        self._show_height()
        self._show_server_fix()

    def _fill_checks(self):
        self.checks.clear()
        if self.building is None:
            return
        b = self.building
        if b.mode == INSTANCES and b.server is not None:
            for path, why in b.server.unread:
                item = QListWidgetItem(f"In the server folders, {os.path.basename(path) or path} "
                                       f"did not read whole: {why} ({path})")
                item.setSizeHint(ROW)
                self.checks.addItem(item)
        for k, what in b.checks(self._level_at):
            it = b.items[k]
            wcid = it.value("weenie_Class_Id")
            item = QListWidgetItem(f"{wcid} {self.name_of(wcid)}: {what} ({it.where()})")
            item.setToolTip(getattr(what, "tip", what))
            item.setData(Qt.UserRole, k)
            item.setSizeHint(ROW)
            self.checks.addItem(item)
        if b.mode == INSTANCES:               # generators' own rows, after the instances
            for rc in self.row_checks:
                wcid = rc.row.value("weenie_Class_Id")
                for copy, what in self._row_lines(rc, quiet=True):
                    item = QListWidgetItem(f"{wcid} {self.name_of(wcid)}{copy}: {what} "
                                           f"(row of generator {rc.gen_wcid}, {rc.row.where()})")
                    item.setToolTip(getattr(what, "tip", str(what)))
                    item.setSizeHint(ROW)
                    self.checks.addItem(item)
            at = {it.value("guid"): k for k, it in enumerate(b.items)}
            for guid, what in self._again_lines(None):      # a fight's start made once
                k = at.get(guid)
                if k is None:
                    continue
                wcid = b.items[k].value("weenie_Class_Id")
                item = QListWidgetItem(f"{wcid} {self.name_of(wcid)}: {what} ({b.items[k].where()})")
                item.setToolTip(what.tip)
                item.setData(Qt.UserRole, k)
                item.setSizeHint(ROW)
                self.checks.addItem(item)
        for i in sorted(self.flagged):
            k = self._item_of(i)
            if k is None:
                continue
            wcid = b.items[k].value("weenie_Class_Id")
            item = QListWidgetItem(f"{wcid} {self.name_of(wcid)}: closer than "
                                   f"{self.closeness.value():g} m to another thing")
            item.setData(Qt.UserRole, k)
            item.setSizeHint(ROW)
            self.checks.addItem(item)
        self._ask_checks()

    def _check_clicked(self, item):
        k = item.data(Qt.UserRole)
        if k is not None and k in self.thing_item:
            i = self.thing_item.index(k)
            self.sel_item = k
            self.map.selected = i
            self.map.update()
            self.show_thing(i)
            self._update_edit_state()
            self._say_pick()

    def _picked_for_edit(self, i):
        self._scatter_pick(i)
        self.sel_item = self._item_of(i)
        self.anchor_picked = i >= 0 and i == self.anchor_at
        self._update_edit_state()
        self._say_pick()

    def _spot_toggled(self, on):
        if on and self.tool != SELECT:          # one at a time
            self.set_tool(SELECT)
        self._placing_changed(on)

    def _placing_changed(self, _on=False):
        if self.tool != SELECT and self.spot_button.isChecked():
            self.spot_button.blockSignals(True)
            self.spot_button.setChecked(False)
            self.spot_button.blockSignals(False)
        self.map.placing = self._placing()
        self.map.placing_spares = self.tool == PLACE     # not while setting a generator's spot
        self.map.setCursor(Qt.CrossCursor if self.map.placing else Qt.ArrowCursor)
        self._show_how()

    def _snap_changed(self, value):
        settings.save_value(K + "snap", value)
        self.map.snap_step = value

    def spot(self, x, y, level, keep_z=None):
        """(z, cell) at (x, y): the floor's height on the level there (else keep_z),
        and the cell holding that point by the cells' BSP (None when none does). Where
        no room's floor is and the landblock has open ground, the ground's height there
        and the land cell x and y number it into (core/placeland.py) - on it, not over
        it: the server lifts a body dipping under its feet onto the ground itself."""
        got = placeedit.floor_at(self.plan, x, y, level, room=placeedit.ROOM) \
            if self.plan is not None else None
        land = getattr(self.plan, "land", None) if self.plan is not None else None
        if got is None and land is not None and land.cell_at(x, y) is not None:
            return land.height_at(x, y), land.cell_at(x, y).cell_id
        # on a floor a thing stands a little over it, as ACE-World's own do (STAND)
        z = got[0] + placeedit.STAND if got is not None else keep_z
        if z is None or self.plan is None:
            return z, None
        return z, placeedit.cell_at(self.plan, (x, y, z))

    def _clicked_at(self, x, y):
        """A click while Place (or "Set the generator's spot") is down."""
        why = self.why_not_placed()
        if why:
            self.say(why)
            return
        if not self.spot_button.isChecked():
            self.place_at(x, y)
            return
        b = self.building
        level = self.current_level()
        z, cell = self.spot(x, y, level)
        if z is None:
            self.say("There is no floor there to stand the generator on"
                     + ("" if level is None else " on this level"))
            return
        if self.spot_button.isChecked():
            if cell is None:
                self.say("That spot is inside none of the landblock's cells (by their BSP)")
                return
            # it keeps the facing it has; one standing nowhere yet faces the heading box's
            what = None
            if self.new_gen is not None and self.new_gen.with_instance:
                what = "the new generator's own spot: written as a landblock instance"
            b.set_anchor(cell, (x, y, z), b.anchor.rotation if b.anchor is not None
                         else placement.rotation_for_heading(self.heading.value()), what)
            self.spot_button.setChecked(False)
            stands = (f"The generator stands at {x:.2f} {y:.2f} {z:.2f} in 0x{cell:08X}, "
                      + ("and is written as a landblock instance when saved"
                         if what else "for the preview: it is not written anywhere"))
            self._edited()
            # what comes next is its rows: Place goes down for the weenie chosen, or
            # the line says where one is chosen
            if self.to_place is None:
                self.say(stands + ". Now choose a weenie to place in the Weenies column: "
                         "what you place are its rows")
            else:
                self._arm_place()
                self.say(stands + ". " + self._place_said() + ": what you place are "
                         "its rows")

    def place_at(self, x, y):
        """Put the weenie to place down at (x, y): on the floor there, in the cell
        whose BSP holds it - or say why not."""
        why = self.why_not_placed()
        if why:
            self.say(why)
            return
        b = self.building
        if b.mode == GENERATOR and self.scatter_way:
            self._add_scattered()
            return
        level = self.current_level()
        z, cell = self.spot(x, y, level)
        if z is None:
            low = placeedit.floor_at(self.plan, x, y, level) if self.plan is not None else None
            self.say(("There is a floor there, but no room over it: nothing can stand "
                      "there, so the server would not make it" if low is not None else
                      "There is no floor there") + ("" if level is None else " on this level"))
            return
        if self.to_place is None:
            self.say("Choose a weenie to place first, in the Weenies column")
            return
        if not self._base_in_hand() or not self._guids_known():
            return
        relative = b.mode == GENERATOR and self.relative_new.isChecked()
        if relative and b.anchor is None:
            self.say("Set the generator's spot first: a relative row is placed from it")
            return
        if cell is None and not relative:
            self.say("That spot is inside none of the landblock's cells (by their BSP)")
            return
        like = b.items[self.sel_item] if (b.mode == GENERATOR and self.sel_item is not None) \
            else None
        # the view stays where it is: a map left fitted is fitted again whenever its size
        # changes (`MapView.resizeEvent`), and what placing changes round the map (the
        # line under it, the edit tools) changed its size, so the map jumped
        self.map.fitted = None
        k = b.add(self.to_place, cell, (x, y, z),
                  placement.rotation_for_heading(self.heading.value()), relative, like)
        guid = b.items[k].value("guid") if b.mode == INSTANCES else None
        # what it is begins the line (`_show_pick_status`): "31000300 Three Mite Chief
        # (ScratchThree): Placed at ..."
        said = (f"Placed in {self.dungeon_names.label(self.landblock)} at {x:.1f}, {y:.1f}, {z:.1f} m"
                + ("" if guid is None else f" as 0x{guid:08X}; {self.guid_text()}"))
        linkable_stood = self.link_pending and guid is not None
        if linkable_stood:
            # the linkable generator itself just stood: what is placed next is linked to it
            self.link_pending, b.link_parent = False, guid
            back, self.place_after_link = self.place_after_link, None
            if back is not None:
                self.set_to_place(back)
            said += ". Weenies placed from now on are linked to it" + (
                "" if back is not None else ": choose one to place")
        elif guid is not None and b.parent_of(k) is not None:
            said += f", linked to 0x{b.parent_of(k):08X}"
        self.say(said)
        self._edited(k)
        b.name_step(f"placed {self.name_of(self.to_place) or self.to_place}", None, k)
        self._say_pick(self.said)
        # one placement a press: the tool goes back to Move/select unless Shift is held, so a
        # second click moves or picks and never makes another copy by accident
        shift, self.map.click_shift = self.map.click_shift, False
        if not shift and not linkable_stood:        # a linkable generator's own click: its linked things come next
            self.set_tool(SELECT)
            self._say_pick(said)

    def _add_scattered(self):
        """A click under the scatter way: one Scatter row of the weenie to place added
        to the generator's table, wherever the click was - the server scatters it round
        the generator (GeneratorProfile.cs:352-388), so the spot clicked is not written.
        Written as `placealone.add_scatter` writes them: cell 0, offset 0, its fields
        copied from the row picked, else a new row's - but always made (-1) until its
        chance is set in the table, a copied rung meaning nothing at the ladder's end.
        One row a weenie: a weenie the table has already is not added again."""
        b = self.building
        if self.to_place is None:
            self.say("Choose a weenie to place first, in the Weenies column")
            return
        name = self.name_of(self.to_place) or self.to_place
        if self._scatter_has(self.to_place):
            self.say(f"{name} ({self.to_place}) is in the table already: set how many of it there")
            return
        self.map.fitted = None               # the view stays where it is (`place_at`)
        like = b.items[self.sel_item] if self.sel_item is not None else None
        k = placealone.add_scatter(b, self.to_place, like)
        b.items[k].put(probability="-1")     # always made until a chance is set in the table
        self.say(f"Added {name} ({self.to_place}), scattered around the generator")
        self._edited(k)
        b.name_step(f"added {name}, scattered", None, k)

    def _anchor_moved(self, x, y, heading=None):
        """The generator itself dragged to (x, y), or turned to a heading: the cell and
        the floor's height under it taken as for any thing; its relative rows go with
        it, its rows in cells of their own stay (they are written where they are)."""
        b = self.building
        a = b.anchor
        if heading is not None:
            n = b.move_anchor(a.cell, a.origin, placement.rotation_for_heading(heading))
            what = f"The generator turned to face {heading:.1f}° (0 north, 90 east)"
        else:
            cell, z = a.cell, a.origin[2]
            if self.plan is not None:
                z, cell = self.spot(x, y, self.level_of(self.things[self.anchor_at]),
                                    keep_z=a.origin[2])
                if cell is None:
                    self.say("Not moved: that spot is inside none of the landblock's cells")
                    self.relayout()
                    return
            n = b.move_anchor(cell, (x, y, z))
            what = f"The generator moved to {x:.2f} {y:.2f} {z:.2f} in 0x{cell:08X}"
        stay = sum(b.where_kind(it) == placeedit.IN_CELL for it in b.items)
        self.anchor_picked = True
        self._edited()
        b.name_step(what[:1].lower() + what[1:], None, None)
        said = what + (f"; its {counted(n, 'row')} relative to it moved with it" if n else
                       "; it has no rows relative to it")
        if stay:
            said += f"; its {counted(stay, 'row')} at exact spots stayed where they are"
        if a.guid is not None and self.new_gen is None:
            said += (f". Its own landblock instance 0x{a.guid:08X} is written where it now "
                     "stands by Show SQL and Save as…")
        self.say(said)

    def _moved(self, i, x, y):
        if i == self.anchor_at and self._anchor_draggable():
            self._anchor_moved(x, y)
            return
        k = self._item_of(i)
        if k is None:
            self.relayout()
            return
        b = self.building
        t = self.things[i]
        if self.plan is None:
            # no floor plan to find a floor or a cell in: the row keeps both. In a
            # dungeon ACE finds the cell again from the spot when the thing is made
            # (WorldObject.cs:187-189 and 745-764, AdjustDungeonCells)
            b.move(k, t.cell, (x, y, t.origin[2]))
            self._edited(k)
            self.say(f"Moved; it keeps its cell 0x{t.cell:08X} and height {t.origin[2]:g}. "
                     + self.why_no_plan() + ", so no floor or cell is found under it")
            return
        z, cell = self.spot(x, y, self.level_of(t), keep_z=t.origin[2])
        if cell is None and b.where_kind(b.items[k]) == placeedit.IN_CELL:
            self.say("Not moved: that spot is inside none of the landblock's cells")
            self.relayout()
            return
        b.move(k, cell, (x, y, z))
        self._edited(k)
        self._did(f"moved to {x:.2f} {y:.2f} {z:.2f}", f"Moved to {x:.1f}, {y:.1f}, {z:.1f} m")

    def _turned(self, i, delta):
        if i == self.anchor_at and self._anchor_draggable():
            a = self.building.anchor
            self._anchor_moved(0, 0, (placement.heading_of(*a.rotation) + delta) % 360.0)
            return
        k = self._item_of(i)
        if k is None:
            return
        got = self.building.pose(self.building.items[k])
        heading = (placement.heading_of(*got[2]) + delta) % 360.0
        self.building.turn(k, heading)
        self._edited(k)
        self._did(f"turned to face {heading:.1f}°", f"Turned to face {heading:.1f}° (0 north, 90 east)")

    def _heading_set(self, value):
        b = self.building
        if b is not None and self.sel_item is None and b.anchor is not None and (
                self.new_gen is not None or self.anchor_picked) and self._anchor_draggable():
            a = b.anchor             # the generator picked, or nothing and a new one: it turns
            if abs((placement.heading_of(*a.rotation) - value + 180.0) % 360.0 - 180.0) >= 1e-6:
                self._anchor_moved(0, 0, value)
            return
        if b is None or self.sel_item is None or not b.movable(b.items[self.sel_item]):
            return
        got = b.pose(b.items[self.sel_item])
        if abs((placement.heading_of(*got[2]) - value + 180.0) % 360.0 - 180.0) < 1e-6:
            return
        b.turn(self.sel_item, value)
        self._edited(self.sel_item)
        self._did(f"turned to face {value:.1f}°", f"Turned to face {value:.1f}° (0 north, 90 east)")

    def _height_target(self):
        """(what the Height box moves, its height now, "") or (None, None, why not), as
        the Heading box picks what it turns: the thing picked when the map moves it, or
        the generator itself where it is dragged and turned. Greyed, with its reason,
        while the map is locked or just looking, nothing is picked, or what is picked
        is not moved here."""
        b = self.building
        why = self.why_locked()
        if why:
            return None, None, why
        if self.sel_item is not None and 0 <= self.sel_item < len(b.items):
            it = b.items[self.sel_item]
            got = b.pose(it)
            if got is not None and b.movable(it):
                return ("item", self.sel_item), got[1][2], ""
            kind = b.where_kind(it)
            return None, None, "Its height is not set here: " + (
                "it stands at its generator, so it goes where the generator goes"
                if kind == placeedit.AT_GENERATOR else self._why_not(kind))
        if b.anchor is not None and (self.new_gen is not None or self.anchor_picked):
            if self._anchor_draggable():
                return ("anchor", None), b.anchor.origin[2], ""
            return None, None, ("The generator's height is not set here: it stands by a row "
                                "or a file of its own")
        return None, None, "Pick a thing on the map first"

    def _show_height(self):
        """The Height box from what is picked: its z, or greyed with the reason (the
        tooltip). Setting it makes no edit."""
        _what, z, why = self._height_target()
        box = self.height_box
        box.blockSignals(True)
        box.setValue(z if not why else box.minimum())
        box.setSpecialValueText("" if not why else "-")
        box.blockSignals(False)
        box.setEnabled(not why)
        box.setToolTip(HEIGHT_TIP if not why else why)

    def _height_set(self, value):
        """Typed (Enter, or leaving the box) or stepped: the thing's z becomes `value`,
        its x, y and cell as they are (as "Raise it" and the SQL tab's z do: the server
        finds a dungeon thing's cell again from its spot), as one edit, one Undo for each
        change, none when the number did not change; then checked again."""
        what, z, why = self._height_target()
        if why:
            self._show_height()
            return
        if abs(value - z) < 5e-7:
            return
        b = self.building
        said = f"height changed from {_metres(z)} m to {_metres(value)} m"
        if what[0] == "anchor":
            a = b.anchor
            n = b.move_anchor(a.cell, (a.origin[0], a.origin[1], value))
            self.anchor_picked = True
            self._edited()
            self._did(f"the generator's {said}", before=None, after=None)
            if n:
                self._say_pick(f"The generator's {said}; its {counted(n, 'row')} relative to it moved with it")
            return
        k = what[1]
        cell, (x, y, _z), _rot = b.pose(b.items[k])
        b.move(k, cell, (x, y, value))
        self._edited(k)
        self._did(said)

    def _nothing_to_edit(self):
        """Why the thing picked cannot be edited, said; True when it cannot."""
        why = self.why_locked() or ("" if self.sel_item is not None else
                                    "The generator itself is moved and turned here, not "
                                    "copied or taken away: its rows are what is built"
                                    if self.anchor_picked else "Pick a thing on the map first")
        if why:
            self.say(why)
        return bool(why)

    def delete_picked(self):
        if self._nothing_to_edit():
            return
        b = self.building
        before = b.dropped
        gone = self.sel_item
        b.delete(gone)
        self.sel_item = None
        self._edited()
        self._did("taken away", "Taken away" + (f", with {counted(b.dropped - before, 'link row')} naming it"
                                                if b.dropped > before else ""), before=gone, after=None)

    def duplicate_picked(self):
        b = self.building
        if self._nothing_to_edit():
            return
        if not b.movable(b.items[self.sel_item]):
            self.say("Not copied: it stands at its generator")
            return
        if not self._base_in_hand() or not self._guids_known():
            return
        cell, origin, _r = b.pose(b.items[self.sel_item])
        k = b.duplicate(self.sel_item, cell, origin)
        self._edited(k)
        self._did("a copy made", "A copy on top of it, picked: drag it where it goes", before=None)

    def switch_picked(self):
        b = self.building
        if b is None or self.sel_item is None:
            return
        relative = b.where_kind(b.items[self.sel_item]) == placeedit.IN_CELL
        done = b.set_relative(self.sel_item, relative)
        self._edited(self.sel_item)
        if done:
            self._did("made relative to the generator" if relative else "made fixed in its cell",
                      "Now relative to the generator" if relative else "Now fixed in its cell")

    def undo(self):
        b = self.building
        if b is not None and b.undo():
            if not b.can_undo() and getattr(b, "pending_in", False):
                # everything is taken back, what this landblock kept from the generator
                # page too: a building made again is what was read, not those put back
                self.pending.pop(b.landblock, None)
                self.moved.pop(b.landblock, None)
            self._undone("Undone", 1)

    def redo(self):
        if self.building is not None and self.building.redo():
            self._undone("Redone", 2)

    def _undone(self, word, which):
        """After Undo or Redo: the thing the step touched is picked again (when it is
        still there), and the status line says what was undone or done again, then the
        check of what is picked now."""
        b = self.building
        what, k = b.last_info[0], b.last_info[which]
        self.sel_item = k if k is not None and k < len(b.items) else None
        if self.sel_item is not None:
            self.anchor_picked = False
        self._edited()
        self._say_pick(f"{word}: {what or 'the last change'}")
