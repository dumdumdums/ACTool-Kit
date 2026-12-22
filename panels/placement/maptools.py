"""The panel's controls over the map: the View and Edit tools windows and the menus,
the Legend, the tools (Select, Place, Rotate), right clicks, what a thing is when picked
and "Put it where the server will" (`view.py`'s docstring says how the editor works).

A part of `PlacementPanel` (its methods, unchanged), split out of `view.py` with no
change in behaviour.
"""
from PySide6.QtCore import QModelIndex, QPersistentModelIndex, QPointF, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QGuiApplication, QIcon, QPainter, QPixmap, QPen
from PySide6.QtWidgets import QDoubleSpinBox, QHBoxLayout, QLabel, QListWidgetItem, QMenu, QStyle, QWidget

from core.counting import counted
from core import baseace, placeedit, placement, placephysics, placeworld, rightclick, settings, traps as TR, places as places_mod
from core.fileact import FileRow
from core.windowfit import place
from core.roomy import Flow

from .floatview import FloatPanel
from .common import (action_button, COPY_LOC, colour_for, CutButton, DELETE_KEYS, DOWN_KEYS, DUP_KEYS, EDIT_CORNERS,
                     edit_row, EDIT_TOOLS, ElideLabel, em, FIT_KEYS,
                     HEIGHT_LIMIT, INDOORS_NOTE, INSTANCES, Item, K, keyed, LAND_NOTE, LAND_ROW,
                     LAND_ROW_TEXT, LAND_TIP, LEGEND_COUNT_ROLE, LEGEND_EM, LEGEND_ICON, LEGEND_LEAST,
                     LEGEND_NAME_EM, LEGEND_ROWS, LEGEND_SHARE, LEGEND_SLACK, LINK_HERE, LOOKING,
                     NO_NAME, NO_WEENIE, NOT_BUILT, NOT_WRITTEN, page_button, PAST_EDGE,
                     PAST_ROW, PAST_ROW_TEXT, PAST_TIP, PLACE,
                     PLACE_LABEL_LEAST, PLACE_LABEL_WIDTH, placement_row, PUT, PUT_LABEL, PUT_TIP, RAISE,
                     FIRE_COLOUR, FIRE_ROW, FIRE_TEXT, FIRE_TIP, OFTEN_ROW, OFTEN_TEXT, OFTEN_TIP, RAISE_LABEL, RAISE_TIP, REACH_EDGE, REACH_ROW, REACH_TIP, HEAR_EDGE, HEAR_ROW, HEAR_TIP, PLATE_ROW, REDO_KEYS,
                     ROTATE, ROTATE_KEYS, ROW, SAVE_AS_TIP, SAVE_LANDBLOCK, SAVE_LANDBLOCK_AS, SAVE_TIP,
                     SELECT, SELECT_KEYS, SELECTED_NONE, tool_toggle, UNDO_KEYS, UP_KEYS)
from .common import WholeLabel
from .pickers import WeeniePicker

FACING_NORTH = (1.0, 0.0, 0.0, 0.0)      # the rotation of a spot on the floor: w x y z, north


class MapTools:
    # ---- the two menus ------------------------------------------------------------
    def _build_menus(self, flow):
        """The row over the map: the weenie to place, a button that opens its search. What is
        edited is said by the landblock tab's lock row (`lbtab.py`; the old Mode drop-down and its
        generator box went with the whole panel, step 14). The view choices float over the map
        (`_build_view_float`), and the edit tools (`_build_edit_float`)."""
        self.mode_box.currentIndexChanged.connect(lambda *_a: self._show_mode())
        self.level_up = Item(keyed("Level up", UP_KEYS))
        self.level_up.setToolTip("Draw the next level up")
        self.level_up.triggered.connect(lambda *_a: self.step_level(1))
        self.level_down = Item(keyed("Level down", DOWN_KEYS))
        self.level_down.setToolTip("Draw the next level down")
        self.level_down.triggered.connect(lambda *_a: self.step_level(-1))
        self._build_view_float()

        self._build_edit_float()

        self._tip_options()
        self._show_mode()
        flow.addWidget(self.to_place_label)            # alone on its row: cut short where the row is narrower

    def _build_view_float(self):
        """The view choices, floating in a corner of the map (floatview.FloatPanel):
        the level drawn with a step up and down, Fit, base ACE's spawns, wireframes,
        the closeness flag and whether a generator's offsets turn with it. The keys
        stay the page's own (PgUp, PgDown, Ctrl+0), written in each button's tooltip."""
        self.view_float = FloatPanel(self.map, K + "viewfolded")
        level_row = QWidget()
        lh = QHBoxLayout(level_row)
        lh.setContentsMargins(0, 0, 0, 0)
        lh.addWidget(QLabel("Level"))
        lh.addWidget(self.level, 1)
        self.level_up_button = action_button("\u25b2", self.level_up, UP_KEYS)
        self.level_down_button = action_button("\u25bc", self.level_down, DOWN_KEYS)
        lh.addWidget(self.level_up_button)
        lh.addWidget(self.level_down_button)
        self.fit_tool = action_button("Fit", self.fit_button, FIT_KEYS)
        for w in (level_row, self.fit_tool, self.show_base, self.wire_box, self.links_box, self.open_land_box,
                  self.reach_box, self.plate_box, self.hear_box, self.close_row, self.turned):
            self.view_float.add(w)

    def _build_edit_float(self):
        """The editing tools, in a window of their own inside the map, where the
        Edit drop-down's items were: what a press does (Move, Place, Rotate, one down),
        the weenie to place, the heading and the snap, Duplicate and Delete, Undo and
        Redo, and - while a generator's rows are built - its own spot and how new rows
        are placed. Each button is its item (`tool_toggle`, `page_button`): the same
        tooltip, the same key, greyed and hidden when the item is. It stands top left,
        folds, and moves where it is dragged (floatview)."""
        self.edit_float = FloatPanel(self.map, K + "editfolded", EDIT_TOOLS, EDIT_CORNERS)

        def line(*widgets):
            box = QWidget()
            h = QHBoxLayout(box)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(2)
            for w in widgets:
                h.addWidget(w)
            h.addStretch(1)
            return self.edit_float.add(box)

        self.edit_float.add(placement_row(self))
        self.selected_line = ElideLabel(SELECTED_NONE)     # what is selected now
        self.edit_float.add(self.selected_line)
        # "Choose weenie…" is gone: a weenie is chosen in the Weenies column;
        # Undo and Redo are Edit's rows; Duplicate and Delete stay here as well as in Edit
        self.rotate_tool = tool_toggle("Rotate", self.rotate_button)
        line(self.rotate_tool)
        self.edit_float.add(self.head_box)
        self.edit_float.add(self.snap_row)
        self.dup_tool = page_button("Duplicate", self.dup_button)
        self.delete_tool = page_button("Delete", self.delete_button)
        line(self.dup_tool, self.delete_tool)
        self.spot_tool = tool_toggle("Set the generator's spot", self.spot_button)
        self.relative_tool = tool_toggle("New rows relative", self.relative_new)
        self.switch_tool = page_button("Make it relative", self.switch_button)
        self.switch_button.changed.connect(lambda: self.switch_tool.setText(self.switch_button.text()))
        for w in (self.spot_tool, self.relative_tool, self.switch_tool):
            self.edit_float.add(w)
        self.edit_tool_buttons = (self.move_tool, self.place_tool, self.rotate_tool,
                                  self.dup_tool, self.delete_tool,
                                  self.spot_tool, self.relative_tool, self.switch_tool)

    def legend_cap(self):
        """The widest the Legend may be: LEGEND_EM digit widths of its font, and at most
        LEGEND_SHARE of the map, never under `legend_least` - room for part of every name. In a
        small window on Windows that is more than half the map, and no corner is then clear
        of a thing picked under it: the Legend steps aside for the moment (`floatview`,
        `steps_aside`) rather than be cut to WCIDs and counts with no name."""
        return max(self.legend_least(), min(em(self.legend.fontMetrics(), LEGEND_EM),
                                            int(self.map.width() * LEGEND_SHARE)))

    def _legend_room(self):
        """What a Legend row needs besides its words: its tick, its icon, some slack, the
        scroll bar and the frame."""
        lg = self.legend
        style = lg.style()
        tick = style.pixelMetric(QStyle.PM_IndicatorWidth) + style.pixelMetric(
            QStyle.PM_CheckBoxLabelSpacing)
        return tick + LEGEND_ICON + LEGEND_SLACK + lg.verticalScrollBar().sizeHint().width() + 2 * lg.frameWidth()

    def legend_least(self):
        """The narrowest the Legend is: LEGEND_LEAST pixels, and room for every row's WCID and
        count with LEGEND_NAME_EM digit widths of name between, by the font's own measure:
        a share of a small map is too narrow for that where words are drawn wide (Windows)."""
        lg = self.legend
        fm = lg.fontMetrics()
        ends = max((fm.horizontalAdvance(f"{lg.item(r).data(Qt.UserRole)}    \u00d7{n}")
                    for r in range(lg.count())
                    if (n := lg.item(r).data(LEGEND_COUNT_ROLE)) is not None), default=0)
        return max(LEGEND_LEAST, self._legend_room() + ends + em(fm, LEGEND_NAME_EM)) if ends else LEGEND_LEAST

    def _size_legend(self):
        """The legend as tall as its rows, to LEGEND_ROWS of them, and as wide as its
        longest, to LEGEND_EM digit widths: more scrolls inside it."""
        lg = self.legend
        rows = max(1, min(lg.count(), LEGEND_ROWS))
        # the longest row by the font's own measure (every row's size hint is ROW, which
        # sizeHintForColumn would answer with): its words, its tick and some slack - up
        # to LEGEND_EM and to LEGEND_SHARE of the map, the rest cut with "..." (the
        # whole name the row's tooltip). It stands in the map's lower right corner
        fm = lg.fontMetrics()
        # measured on each row's whole words (its tooltip's first line), never on words
        # this cut before: those made the Legend a little narrower at each resize
        longest = max((fm.horizontalAdvance(lg.item(r).toolTip().split("\n")[0] or lg.item(r).text())
                       for r in range(lg.count())), default=0)
        room = self._legend_room()          # the icon's square too
        want = longest + room
        cap = self.legend_cap()
        wide = max(LEGEND_LEAST, min(cap, want))
        lg.setFixedSize(wide, rows * ROW.height() + 2 * lg.frameWidth())
        # past the cap a row's name is cut, never its WCID or its count; the whole row
        # is its tooltip. Its words set with its signals held: a row's text changing is
        # `itemChanged`, which is a tick to `_legend_changed`
        held = lg.blockSignals(True)
        for r in range(lg.count()):
            it = lg.item(r)
            wcid, n = it.data(Qt.UserRole), it.data(LEGEND_COUNT_ROLE)
            if n is None:
                continue                    # the open land's row
            whole = it.toolTip().split("\n")[0]     # the row's whole words (a second line says why no picture)
            if fm.horizontalAdvance(whole) <= wide - room:
                if it.text() != whole:
                    it.setText(whole)
                continue
            head, tail = f"{wcid}  ", f"  \u00d7{n}"
            name = whole[len(head):len(whole) - len(tail)]
            left = max(0, wide - room - fm.horizontalAdvance(head + tail))
            it.setText(head + fm.elidedText(name, Qt.ElideRight, left) + tail)
        lg.blockSignals(held)
        self.legend_float.place()

    def _show_mode(self):
        """The mode or the generator changed: the landblock tab says it on its lock row (`lbtab.py`)."""

    def step_level(self, by):
        """PgUp and PgDown, and View's Level up and down: the next level drawn."""
        n = self.level.count()
        if n <= 1:
            self.say("No levels to step through: " + (self.why_no_plan() or "one level only"))
            return
        self.level.setCurrentIndex(min(max(self.level.currentIndex() + by, 0), n - 1))

    def _rotate_key(self):
        self.set_tool(SELECT if self.tool == ROTATE else ROTATE)

    @property
    def folders(self):
        """The extra weenie folders: Folders \u25b8 Extra weenie folders."""
        return self.places.all(places_mod.EXTRAWEENIES)

    @property
    def server_folders(self):
        """The server's landblock folders: Folders \u25b8 Server landblock folders."""
        return self.places.all(places_mod.SERVERLB)

    def folders_said(self):
        """What the map reads folders from, and which Folders entries set each."""
        b = self.baseace
        weenies = b.said(baseace.WEENIES) if b is not None else "Base ACE: none"
        lands = b.said(baseace.LANDBLOCKS) if b is not None else "Base ACE: none"
        return (f"Weenies are looked for in Folders \u25b8 Other folders (optional) \u25b8 Weenie folder, then Extra "
                f"weenie folders ({len(self.folders)}), then {weenies}. Base landblocks: {lands}. "
                f"GUIDs are taken from {counted(len(self.server_folders), 'folder')} of Folders \u25b8 Other folders "
                f"(optional) \u25b8 Server landblock folders.")

    def _tip_options(self):
        self.load_button.setToolTip("Landblock files, weenie files with generators, or both: everything placed "
                                    "on this landblock is drawn.\n\n" + self.folders_said())

    # ---- the controls for building ------------------------------------------------
    def _build_edit_tools(self, holder):
        """The Edit menu's generator items, the heading and the snap, and the one line saying
        nothing is written yet (`holder`, a line of its own over the row)."""
        line = QHBoxLayout(holder)
        line.setContentsMargins(0, 0, 0, 0)
        self.spot_button = Item("Set the generator's spot")
        self.spot_button.setCheckable(True)
        self.spot_button.setToolTip(
            "The next click puts the generator there - for the preview only, it is not "
            "written anywhere. Without it, the generator stands where an instance or a "
            "row of the SQL loaded puts it.")
        self.relative_new = Item("New rows relative to the generator")
        self.relative_new.setCheckable(True)
        self.relative_new.setToolTip(
            "A generator row placed with this ticked is Specific with cell 0: an offset "
            "from the generator, moving and turning with it. Unticked, it is Specific in "
            "the cell under the click.")
        self.relative_new.setChecked(settings.load_value(K + "relative", False, bool))
        head = self.head_box = QWidget()
        hh = Flow(head)                       # Heading and Height: side by side, or one over the other
        hh.setContentsMargins(4, 0, 4, 0)
        turn_row = QWidget()
        th = QHBoxLayout(turn_row)
        th.setContentsMargins(0, 0, 0, 0)
        th.addWidget(QLabel("Heading"))
        self.heading = QDoubleSpinBox()
        self.heading.setRange(0.0, 360.0)
        self.heading.setDecimals(2)
        self.heading.setWrapping(True)
        self.heading.setSingleStep(5.0)
        self.heading.setSuffix("°")
        self.heading.setKeyboardTracking(False)
        self.heading.setToolTip("ACE's heading: 0 faces north, 90 east. Sets the thing "
                                "picked, and what new things face. Shift and the wheel "
                                "over the map turn the thing picked too.")
        th.addWidget(self.heading)
        hh.addWidget(turn_row)
        up_row = self.height_row = QWidget()
        uh = QHBoxLayout(up_row)
        uh.setContentsMargins(0, 0, 0, 0)
        uh.addWidget(QLabel("Height"))
        self.height_box = QDoubleSpinBox()
        self.height_box.setRange(-HEIGHT_LIMIT, HEIGHT_LIMIT)
        self.height_box.setDecimals(6)           # the six places a position is written to
        self.height_box.setSingleStep(placephysics.LIFT)
        self.height_box.setSuffix(" m")
        self.height_box.setKeyboardTracking(False)    # one change when typing ends, not one a digit
        uh.addWidget(self.height_box)
        hh.addWidget(up_row)
        self.switch_button = Item("Make it relative")
        self.switch_button.setToolTip("Change the generator row picked between Specific in "
                                      "its cell and Specific relative to the generator; it "
                                      "stays where it is on the map")
        self.snap_row = QWidget()
        sh = QHBoxLayout(self.snap_row)
        sh.setContentsMargins(4, 0, 4, 0)
        sh.addWidget(QLabel("Snap"))
        self.snap_box = QDoubleSpinBox()
        self.snap_box.setRange(0.0, 50.0)
        self.snap_box.setDecimals(2)
        self.snap_box.setSingleStep(0.25)
        self.snap_box.setSuffix(" m")
        self.snap_box.setSpecialValueText("off")
        self.snap_box.setToolTip("Places and drags land on a grid of this step; off at 0")
        self.snap_box.setValue(settings.load_value(K + "snap", 0.0, float))
        sh.addWidget(self.snap_box)
        self.map.snap_step = self.snap_box.value()
        self.sql_button = Item("Show SQL")
        # Save landblock and Save landblock as… are rows of File
        self.project_save_button = FileRow(SAVE_LANDBLOCK, self, tip=SAVE_TIP)
        self.save_button = FileRow(SAVE_LANDBLOCK_AS, self, tip=SAVE_AS_TIP)
        # what is not yet written and the GUIDs taken, read whole
        self.note_line = WholeLabel(NOT_WRITTEN)
        self.unsaved_note = self.guid_note = self.note_line
        line.addWidget(self.note_line)
        self.spot_button.toggled.connect(self._spot_toggled)
        self.relative_new.toggled.connect(lambda on: settings.save_value(K + "relative", on))
        # ticked or unticked in Edit tools: the exact or the relative way, not the scatter way
        self.relative_new.toggled.connect(lambda *_a: setattr(self, "scatter_way", False))
        self.relative_new.toggled.connect(lambda *_a: self._show_adding())   # the way follows
        self.heading.valueChanged.connect(self._heading_set)
        self.height_box.valueChanged.connect(self._height_set)
        self._fill_generators()
        self.switch_button.triggered.connect(lambda *_a: self.switch_picked())
        self.snap_box.valueChanged.connect(self._snap_changed)
        self.sql_button.triggered.connect(lambda *_a: self.show_sql())
        self.save_button.triggered.connect(lambda *_a: self.save_as())

    def _build_tool_row(self):
        """The Edit menu's tools - what a press on the map does (Select and move, Place,
        Rotate: one at a time, `set_tool`), and the edits of the thing picked - and the
        weenie to place with the "…" that searches for it, which stay on the row. Picking
        a weenie puts Place down; Esc puts it back to Select and move."""
        def tool(text, keys, tip, checkable=False):
            b = Item(keyed(text, keys) if keys else text)
            b.setToolTip(tip)
            b.setCheckable(checkable)
            return b

        self.select_button = tool("Select and move", SELECT_KEYS, "Press a thing to pick it; "
                                  "drag it to move it. Drag the knob on the thing picked to "
                                  "turn it. What a press does unless Place or Rotate is on.",
                                  True)
        self.place_button = tool("Place the weenie chosen", "", "Each click on a floor places "
                                 "the weenie named on the row there, and a thing already "
                                 "there is still picked and dragged; Esc or Move stops. "
                                 "Choosing a weenie puts it on.", True)
        self.rotate_button = tool("Rotate", ROTATE_KEYS, "Drag around the thing picked to turn "
                                  "it to face the pointer (Shift and the wheel turn it too)",
                                  True)
        self.dup_button = tool("Duplicate", DUP_KEYS, "A copy on top of the thing picked, "
                               "picked, to drag away")
        self.delete_button = tool("Delete", DELETE_KEYS, "Take the thing picked away")
        self.undo_button = tool("Undo", UNDO_KEYS, "Take back the last edit")
        self.redo_button = tool("Redo", REDO_KEYS, "Do again what Undo took back")
        # Edit's rows: each runs what its item and the page's key did, lit and
        # greyed with the item, its tip saying why
        self.undo_row = edit_row(self, "Undo", self.undo_button, self.undo)
        self.redo_row = edit_row(self, "Redo", self.redo_button, self.redo)
        self.dup_row = edit_row(self, "Duplicate", self.dup_button, self.duplicate_picked)
        self.delete_row = edit_row(self, "Delete", self.delete_button, self.delete_picked)
        # The weenie to place, cut short to the room the row has, is itself the button
        # that finds another: one control where a label and a "…" button were, so the
        # row stays one line on Windows (`CutButton`).
        self.to_place_label = self.pick_button = CutButton(
            NO_WEENIE, PLACE_LABEL_WIDTH, PLACE_LABEL_LEAST)
        self.to_place_label.setToolTip(self._pick_tip("No weenie chosen to place."))
        self.select_button.setChecked(True)
        self.select_button.triggered.connect(lambda *_a: self.set_tool(SELECT))
        self.place_button.toggled.connect(self._place_toggled)
        self.rotate_button.triggered.connect(
            lambda on: self.set_tool(ROTATE if on else SELECT))
        # the weenie to place is shown, not chosen, here: a click on it does nothing, so it is drawn flat
        self.pick_button.setAutoRaise(True)
        self.pick_button.setFocusPolicy(Qt.NoFocus)
        self.pick_button.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.dup_button.triggered.connect(lambda *_a: self.duplicate_picked())
        self.delete_button.triggered.connect(lambda *_a: self.delete_picked())
        self.undo_button.triggered.connect(lambda *_a: self.undo())
        self.redo_button.triggered.connect(lambda *_a: self.redo())
        self.picker = WeeniePicker(self)
        self.picker.chosen.connect(self._picker_chose)

    # ---- the tools over the map ---------------------------------------------------
    def set_tool(self, which):
        """Select/Move, Place or Rotate: what a press on the map does."""
        self.tool = which
        for b, w in ((self.select_button, SELECT), (self.place_button, PLACE),
                     (self.rotate_button, ROTATE)):
            b.blockSignals(True)
            b.setChecked(w == which)
            b.blockSignals(False)
        if which != PLACE:
            self.place_after_pick = None
        if getattr(self, "traps_page", None) is not None:
            self.traps_page.let_go()                # a click is a pick or a place now, not a trap's
        self.map.rotating = which == ROTATE
        self._placing_changed(False)
        for b in (self.move_tool, self.place_tool, self.rotate_tool):
            b.follow()
        if getattr(self, "to_place_page", None) is not None and which != PLACE:
            self.to_place_page.let_go()             # Place is up: no row is "Placing…" any more

    def _place_toggled(self, on):
        if not on:
            self.set_tool(SELECT)
            return
        why = self.why_not_placed()
        if why:
            self.say(why)
            self.set_tool(SELECT)
            return
        self.set_tool(PLACE)
        if self.to_place is None:
            self.say("Place is on: choose the weenie to put down in the Weenies column, "
                     "then click the floor")
        else:
            self.say(self._place_said())

    def _placing(self):
        return self.tool == PLACE or self.spot_button.isChecked()

    def why_locked(self):
        """Why the map edits nothing now, in a sentence, or ""."""
        if self.landblock is None:
            return "Open a landblock first: pick one in the list on the left"
        if self.looking_base:
            return (f"Looking at Base ACE's original (read-only): press \"{self._back_text()}\" "
                    "over the map to edit again")
        if self.mode() is LOOKING:
            return "Locked: press \"Lock: on\", over the map, to move, place or turn things"
        if self.building is None:
            if self.mode() is INSTANCES:
                return ("Nothing is built to edit yet: pick the landblock again in the list on "
                        "the left to make what you can move")
            return ("No generator is chosen to edit: pick one on the map and press \"Edit its spawns\" in "
                    "the Inspector")
        return ""

    def why_no_plan(self):
        """What is missing for a floor plan, and which control sets it; "" with one."""
        if self.plan is not None:
            if self.plan.floors() or getattr(self.plan, "land", None) is not None:
                return ""                  # floors, or open ground (core/placeland.py)
            return (f"{self.dungeon_names.label(self.landblock)} has no floors in the cell "
                    "dat to place on")
        if not self.cell_path:
            return ("No floor plan: no cell dat is set - choose it in Folders \u25b8 Client "
                    "cell dat")
        if not self.portal_path:
            return ("No floor plan: no portal dat is set - choose it in Folders \u25b8 Client "
                    "portal dat")
        return (f"No floor plan yet: {self.dungeon_names.label(self.landblock)}'s cells are "
                "still being read from the cell dat")

    def why_not_placed(self):
        """Why a click would place nothing now, or ""."""
        locked = self.why_locked()
        if locked:
            return locked
        if getattr(self, "way_waiting", False):
            return self._choose_first()
        no_plan = self.why_no_plan()
        return (no_plan + ": nothing can be placed without its floors") if no_plan else ""

    def _refused(self, i):
        """A thing that cannot be moved was dragged: say why."""
        locked = self.why_locked()
        if locked:
            self.say(locked)
        elif i >= len(self.thing_item):
            self.say("Not moved: it is not part of what is being edited (one generator's "
                     "rows) - it is only shown to see around them")
        else:
            self.say("Not moved: it stands at its generator, so it moves when the generator "
                     "does")

    def set_to_place(self, wcid):
        """The weenie Place puts down, shown beside it."""
        self.to_place = wcid
        name = self.name_of(wcid) if wcid is not None else ""
        text = NO_WEENIE if wcid is None else f"{name or 'WCID'} ({wcid})"
        self.to_place_label.set_whole(text)
        self.to_place_label.setToolTip(self._pick_tip(
            f"Place puts down {text}." if wcid is not None else "No weenie chosen to place."))
        self.placing_label.setText("Nothing picked to place" if wcid is None else
                                   f"Place puts {name or 'it'} ({wcid}) "
                                   f"where you click on the map")
        self._show_how()

    @staticmethod
    def _pick_tip(first):
        """The weenie to place's tooltip: what Place puts down, then where one is chosen."""
        return (f"{first}\nA weenie is chosen in the Weenies sections of the left column (or the To place "
                "tab); choosing one puts Place on.")

    def pop_up(self, widget, at):
        """Show a popup at a point of the screen; the tests replace it."""
        place(widget, at)
        widget.show()
        widget.search.setFocus()

    def show_menu(self, menu, at):
        """Run a menu at a point of the screen; the tests replace it."""
        menu.exec(at)

    def open_picker(self, place_at=None):
        """The small search under the weenie to place (the map's right-click "Pick a weenie to
        place here…"): a weenie by WCID or name. With
        place_at (x, y), the weenie picked is placed there at once."""
        self.place_after_pick = place_at
        self.picker.search.setText("")
        self.pop_up(self.picker, self.pick_button.mapToGlobal(
            self.pick_button.rect().bottomLeft()))

    def _arm_place(self):
        """Put Place down for the weenie to place: said so on the status line, and why
        not when the page cannot place now (locked, no landblock, no floor plan)."""
        why = self.why_not_placed()
        if why:
            self.say(why)
        elif self.tool != PLACE:
            self.place_button.setChecked(True)       # _place_toggled says what to click
        else:
            self.say(self._place_said())

    def _place_said(self):
        return (f"Click the floor to place {self.name_of(self.to_place) or 'WCID'} "
                f"({self.to_place}); hold Shift to place several; Esc to stop")

    def _picker_chose(self, wcid):
        spot = self.place_after_pick
        self.place_after_pick = None
        if self._hold_weenie(wcid):
            return
        self.set_to_place(wcid)
        if spot is not None:
            self.place_at(*spot)
        else:
            self._arm_place()

    # ---- right clicks (core/rightclick.py; the map's own menu is `_menu_at`) -------------------
    def _attach_right_clicks(self):
        """A right-click menu on the three weenie lists, the Legend and the Checks list: only
        rows this page already has - Put it where the server will, and the two the map's menu
        has ("Open in the Weenie panel", and Place for a weenie of a list, which a click on the
        row does)."""
        self._right_wcid = None
        self.open_weenie_row = Item("Open in a weenie tab", self)
        self.open_weenie_row.triggered.connect(lambda *_a: self.open_in_weenie_panel(self._right_wcid))
        self._right_place = {}               # list -> [its "Place this weenie" row, the row clicked]
        for lst, chose in ((self.name_list, self._name_chosen), (self.project_list, self._name_chosen),
                           (self.template_list, self._template_chosen)):
            row = Item("Place this weenie", self)
            self._right_place[lst] = [row, QPersistentModelIndex()]
            row.triggered.connect(lambda *_a, l=lst, c=chose: c(QModelIndex(self._right_place[l][1])))
            rightclick.attach(lst, lambda hit, l=lst: self._weenie_rows(l, hit))
        rightclick.attach(self.legend, self._legend_rows)
        # a click on a check picks its thing first, as a left click does (before the menu is built)
        self.checks.customContextMenuRequested.connect(self._pick_check_at)
        rightclick.attach(self.checks, self._check_rows)

    def _weenie_rows(self, lst, hit):
        """A weenie list's menu: Place this weenie (what a click on the row does; greyed, with
        why, when the page cannot place now) and Open in the Weenie panel."""
        if hit is None or not hit.isValid():
            return []
        place = self._right_place[lst][0]
        self._right_place[lst][1] = QPersistentModelIndex(hit)
        why = self.why_not_placed()
        place.setEnabled(not why)
        place.setToolTip(why or ("Make a copy of this template in the current project, then place the "
                                 "copy: Place goes down" if lst is self.template_list else
                                 "Choose this weenie to place: Place goes down, so a click on the "
                                 "floor puts it there"))
        return [place, *self._open_row(hit.data(Qt.UserRole))]

    def _open_row(self, wcid):
        """[Open in the Weenie panel] for a weenie, greyed when there is no Weenie panel."""
        if wcid is None or wcid == LAND_ROW:
            return []
        self._right_wcid = wcid
        no = self.handoff is None
        self.open_weenie_row.setEnabled(not no)
        self.open_weenie_row.setToolTip("No weenie tab to open it in" if no else
                                        "Show this weenie in a weenie tab")
        return [self.open_weenie_row]

    def _legend_rows(self, hit):
        if hit is None or not hit.isValid():
            return []
        return self._open_row(hit.data(Qt.UserRole))

    def _pick_check_at(self, pos):
        item = self.checks.itemAt(pos)
        if item is not None:
            self._check_clicked(item)

    def _check_rows(self, hit):
        """The Checks list's menu: Put it where the server will, for the thing a check is
        about (picked by the click); a line about files or a generator's row names none."""
        if hit is None or not hit.isValid():
            return []
        k = hit.data(Qt.UserRole)
        if k is None or k not in self.thing_item:
            return []
        return [rightclick.Row(self.put_button, shown=True)]

    def _menu_at(self, x, y, i):
        """A right click on the map: on a thing, what can be done to it; on the
        floor, placing there; on either, Move and Place, the one that is on ticked."""
        menu = QMenu(self)
        menu.setToolTipsVisible(True)      # a greyed row's hover says why (Link what is placed to this one)
        if i >= 0:
            self.map.selected = i
            self.map.picked.emit(i)
            self.map.update()
            menu.addAction("Duplicate", self.duplicate_picked)
            menu.addAction("Delete", self.delete_picked)
            b = self.building
            k = self.thing_item[i] if i < len(self.thing_item) else None
            for label, which, do in ((PUT_LABEL, PUT, self.put_where_server_will),
                                     (RAISE_LABEL, RAISE, self.raise_picked)):
                act = menu.addAction(label, do)
                why = self._server_fix(k, which)[1] if k is not None else NOT_BUILT
                act.setEnabled(why == "")
                act.setToolTip(why)
            if b is not None and b.mode == INSTANCES and k is not None:
                if b.parent_of(k) is not None:
                    menu.addAction(self.link_words(b.parent_of(k))[1], lambda: self.link_picked(False))
                elif b.link_parent is not None and b.items[k].value("guid") != b.link_parent:
                    menu.addAction(self.link_words(b.link_parent)[0], lambda: self.link_picked(True))
                # choose it as the parent of what is placed: a linkable generator, a door, a switch or a
                # pressure plate (core.linkable.PARENTS); anything else greyed, its hover saying why
                guid = b.items[k].value("guid")
                act = menu.addAction(LINK_HERE, lambda g=guid: self.link_to(g))
                why = self.parent_why_at(k)
                act.setEnabled(why == "" and guid != b.link_parent)
                act.setToolTip(why or ("What is placed is linked to it already" if guid == b.link_parent else ""))
            wcid = self.things[i].wcid if i < len(self.things) else None
            act = menu.addAction("Open in a weenie tab",
                                 lambda w=wcid: self.open_in_weenie_panel(w))
            act.setEnabled(wcid is not None and not self.things[i].treasure)
            if i < len(self.things) and not self.things[i].treasure:
                t = self.things[i]
                menu.addAction(COPY_LOC, lambda: self.copy_loc(t.cell, t.origin, t.rotation))
        else:
            what = (f"{self.name_of(self.to_place) or 'WCID'} ({self.to_place})"
                    if self.to_place is not None else "a weenie")
            act = menu.addAction(f"Place {what} here", lambda: self.place_at(x, y))
            act.setEnabled(self.to_place is not None)
            menu.addAction("Pick a weenie to place here…",
                           lambda: self.open_picker((x, y)))
            z, cell = self.spot(x, y, self.current_level())
            if z is not None and cell is not None:      # the cell under the spot, facing north
                menu.addAction(COPY_LOC, lambda: self.copy_loc(cell, (x, y, z), FACING_NORTH))
        # and the swap itself: the one on, ticked
        for text, which, do in (("Move", SELECT, lambda: self.set_tool(SELECT)),
                                ("Place", PLACE, lambda: self.place_button.setChecked(True))):
            act = menu.addAction(text, do)
            act.setCheckable(True)
            act.setChecked(self.tool == which)
        # Edit's Undo and Redo and Paste SQL…, with their keys, after the rows above (core/rightclick.py)
        rightclick.add(menu, rightclick.from_rows(self.edit_rows, self.undo_row, self.redo_row, self.paste_button),
                       self)
        self.menu = menu                      # what the tests look at
        self.show_menu(menu, self.map.mapToGlobal(self.map.to_screen(x, y).toPoint()))

    def copy_loc(self, cell, origin, rotation):
        """Copy the line /teleloc reads to the clipboard and say what was copied."""
        line = placeedit.teleloc_command(cell, origin, rotation)
        QGuiApplication.clipboard().setText(line)
        self.tell_saved(f"Copied: {line}")      # the tab's line, and the window's where there is one
        return line

    def open_in_weenie_panel(self, wcid):
        if self.handoff is None:
            self.say("No weenie tab to open it in")
            return
        self.say(self.handoff.send_open_weenie(wcid))

    def _aimed(self, i, heading):
        """The handle or Rotate turned a thing to face a heading."""
        if i == self.anchor_at and self._anchor_draggable():
            self._anchor_moved(0, 0, heading)
            return
        k = self._item_of(i)
        if k is None:
            self._refused(i)
            self._show_things()
            return
        self.building.turn(k, heading)
        self._edited(k)
        self._did(f"turned to face {heading:.1f}°",
                  f"Turned to face {heading:.1f}° (0 north, 90 east)")

    def _fill_legend(self):
        counts = {}
        for t in self.things:
            counts[t.wcid] = counts.get(t.wcid, 0) + 1
        bar = self.legend.verticalScrollBar()
        kept = bar.value()                  # the row in view stays in view (after Undo, say)
        self.legend.blockSignals(True)
        self.legend.clear()
        for wcid in sorted(counts):
            item = QListWidgetItem(self.legend_text(wcid, counts[wcid]))
            item.setData(Qt.UserRole, wcid)
            item.setData(LEGEND_COUNT_ROLE, counts[wcid])
            item.setForeground(QBrush(colour_for(wcid)))
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Unchecked if wcid in self.hidden else Qt.Checked)
            item.setSizeHint(ROW)
            icon, why = self.legend_icon(wcid)
            item.setIcon(icon)
            # cut short in a narrow legend: whole here, its first line; then why it has no picture
            item.setToolTip(item.text() + (f"\n{why}" if why else ""))
            self.legend.addItem(item)
        if self._ground_row():     # the open land's own row: the View window's tick, again
            item = QListWidgetItem(LAND_ROW_TEXT)
            item.setData(Qt.UserRole, LAND_ROW)
            item.setForeground(QBrush(QColor(150, 165, 185)))
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked)
            item.setSizeHint(ROW)
            item.setToolTip(LAND_TIP)
            self.legend.addItem(item)
        past = getattr(self.plan, "past", ()) if getattr(self, "plan", None) is not None else ()
        if past:                   # the cells past the landblock's count: off unless ticked
            self._add_circle_row(f"{PAST_ROW_TEXT} ({len(past):,})", PAST_ROW, self.past_box_on, PAST_EDGE,
                                 f"{self.plan.past_said()}.\n{PAST_TIP}")
        # one row and tick for each kind laid out
        for what, row, on, edge in (("Hot spot", REACH_ROW, self.reach_box_on, REACH_EDGE),
                                    ("Pressure plate", PLATE_ROW, self.plate_box_on, REACH_EDGE)):
            if any(r.what == what for r in self.reaches.values()):
                self._add_circle_row(placeedit.reach_row_text(what), row, on, edge, self.reach_tip(what))
        if self.hearers:
            self._add_circle_row(placeedit.SIGNAL_HEARING, HEAR_ROW, self.hear_box_on, HEAR_EDGE,
                                 self.hear_tip())
        pins = self.traps_page.pins if getattr(self, "traps_page", None) is not None else []
        if any(TR.is_projectile(p.spec) for p in pins):      # the Traps tab's own rows
            self._add_circle_row(FIRE_TEXT, FIRE_ROW, self.fire_box_on, FIRE_COLOUR, FIRE_TIP)
        if pins:
            self._add_circle_row(OFTEN_TEXT, OFTEN_ROW, self.often_box_on, FIRE_COLOUR, OFTEN_TIP)
        self.legend.blockSignals(False)
        self._circle_boxes()
        self._size_legend()
        bar.setValue(min(kept, bar.maximum()))

    def legend_wire(self, wcid):
        """(the segments the map draws a weenie's lines from, "") or (None, why there are
        none, in plain words): its Setup's wireframe, read on the worker with the map's
        footprints (`_footprints_ready`) - nothing is read here."""
        f = self.facts().get(wcid)
        if f is None:
            return None, "No picture: its weenie was not found, so its model is not known."
        if not f.setup:
            return None, "No picture: its weenie names no model (Setup)."
        if not self.portal_path:
            return None, ("No picture: no portal dat is set - choose it in Folders "
                          "\u25b8 Client portal dat.")
        if f.setup not in self.footprints:
            return None, "No picture yet: its model is still being read."
        got = self.footprints.get(f.setup)
        if not got or len(got[0]) < 3:
            return None, "No picture: its model is not in your dat."
        wire = got[2] if len(got) > 2 else None
        if wire is None or len(wire) < 4:
            return None, "No picture: its model has no lines to draw."
        return wire, ""

    def legend_icon(self, wcid):
        """(QIcon, why it is empty or "") for a Legend row: the weenie's lines as the map draws them with
        Wireframes on - its Setup's, seen from above, north up, unturned - in its own
        colour, fitted to a LEGEND_ICON square so a tall thing and a flat one both fit. No
        lines known: the same square, empty. Made from the segments the worker already
        read, kept per weenie and colour until its lines change (arrive late, say)."""
        size = LEGEND_ICON
        wire, why = self.legend_wire(wcid)
        colour = colour_for(wcid)
        key = (wcid, colour.rgb())
        got = self._legend_icons.get(key)
        if got is not None and got[0] is wire:        # the same lines (or none) as last time
            return got[1], why
        pix = QPixmap(size, size)
        pix.fill(Qt.transparent)
        if wire is not None:
            xs, ys = wire[0::2], wire[1::2]
            x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
            span = max(x1 - x0, y1 - y0, 1e-6)
            k = (size - 2) / span
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            p = QPainter(pix)
            pen = QPen(colour, 1)
            pen.setCosmetic(True)
            p.setPen(pen)
            for j in range(0, len(wire) - 3, 4):    # north up, as on the map
                p.drawLine(QPointF(size / 2 + (wire[j] - cx) * k, size / 2 - (wire[j + 1] - cy) * k),
                           QPointF(size / 2 + (wire[j + 2] - cx) * k, size / 2 - (wire[j + 3] - cy) * k))
            p.end()
        icon = QIcon(pix)
        self._legend_icons[key] = (wire, icon)
        return icon, why

    def legend_text(self, wcid, n):
        """A Legend row's whole words: "15 (no name) \u00d71" for a weenie with no name."""
        return f"{wcid}  {self.name_of(wcid) or NO_NAME}  \u00d7{n}"

    def _legend_clicked(self, item):
        """A Legend row clicked (not its tick): the first thing of that kind picked and
        the map centred on it. A thing on another level shows every level."""
        if self._legend_ticked:
            self._legend_ticked = False
            return                          # the click was on the tick: that hides or shows
        wcid = item.data(Qt.UserRole)
        if wcid in (LAND_ROW, REACH_ROW, PLATE_ROW, HEAR_ROW) or wcid in self.hidden:
            return
        self.show_first(wcid)

    def show_first(self, wcid):
        """Pick the first thing of a WCID and centre the map on it (a Legend row, and To
        place's Show). False when none is laid out here."""
        firsts = [i for i, t in enumerate(self.things) if t.wcid == wcid]
        if not firsts:
            return False
        i = next((j for j in firsts if self.map.items[j]["shown"]), firsts[0]) \
            if len(self.map.items) == len(self.things) else firsts[0]
        if len(self.map.items) == len(self.things) and not self.map.items[i]["shown"]:
            self.level.setCurrentIndex(0)   # Every level: the thing is drawn
        t = self.things[i]
        self.map.fitted = None
        self.map.centre = (t.origin[0], t.origin[1])
        self.map._regrid()
        self.map.selected = i
        self.map.picked.emit(i)
        self.map.update()
        return True

    def _fill_not_drawn(self):
        self.not_drawn.clear()
        for row, why in self.unplaced:
            wcid = row.value("weenie_Class_Id")
            name = self.name_of(wcid)
            item = QListWidgetItem(f"{wcid}{' ' + name if name else ''}: {why} ({row.where()})")
            item.setSizeHint(ROW)
            self.not_drawn.addItem(item)

    def _set_circle(self, row, on):
        """One kind of circle drawn or not, from its Legend row or its tick in the View window (one
        state, as "Open land" is): remembered, the map redrawn, and the other control made to
        agree without a second round."""
        if row == REACH_ROW:
            self.reach_box_on = self.map.show_reach = on
            key, box = "hotreach", self.reach_box
        elif row == PLATE_ROW:
            self.plate_box_on = self.map.show_plates = on
            key, box = "platereach", self.plate_box
        elif row == FIRE_ROW:
            self.fire_box_on = self.map.show_fire = on
            key, box = "firelines", None
        elif row == OFTEN_ROW:
            self.often_box_on = self.map.show_often = on
            key, box = "fireoften", None
        else:
            self.hear_box_on = self.map.show_hearing = on
            key, box = "hearreach", self.hear_box
        settings.save_value(K + key, on)
        if box is not None and box.isChecked() != on:
            box.blockSignals(True)
            box.setChecked(on)
            box.blockSignals(False)
        for r in range(self.legend.count()):
            item = self.legend.item(r)
            if item.data(Qt.UserRole) == row and (item.checkState() == Qt.Checked) != on:
                self.legend.blockSignals(True)
                item.setCheckState(Qt.Checked if on else Qt.Unchecked)
                self.legend.blockSignals(False)
        self.map.update()

    def _circle_boxes(self):
        """The View window's three ticks for the circles: always there, greyed with the reason
        while no weenie of their kind is laid out."""
        for box, what, laid in (
                (self.reach_box, "hot spot", any(r.what == "Hot spot" for r in self.reaches.values())),
                (self.plate_box, "pressure plate", any(r.what == "Pressure plate" for r in self.reaches.values())),
                (self.hear_box, "weenie that hears local signals", bool(self.hearers))):
            box.setEnabled(laid)
            box.setToolTip(
                f"Draw a circle round each {what} on this landblock: the same as the Legend's row of the "
                f"same name. Nothing is saved or checked by it." if laid
                else f"No {what} on this landblock")

    def _add_circle_row(self, text, row, on, edge, tip):
        """One Legend row with a tick for one kind of circle: its data `row` in place of a WCID.
        The tooltip's first line is the row's own words, which `_size_legend` measures."""
        item = QListWidgetItem(text)
        item.setData(Qt.UserRole, row)
        item.setForeground(QBrush(edge))
        item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
        item.setCheckState(Qt.Checked if on else Qt.Unchecked)
        item.setSizeHint(ROW)
        item.setToolTip(text + "\n" + tip)
        self.legend.addItem(item)

    def _legend_changed(self, item):
        self._legend_ticked = True          # a click on the tick: not a pick (`_legend_clicked`)
        QTimer.singleShot(0, self._legend_tick_done)
        wcid = item.data(Qt.UserRole)
        if wcid == LAND_ROW:                    # the ground and its caption, not a weenie
            # the same state as View's "Open land" (its handler redraws, refits and takes the
            # row off the Legend); put off a turn, the row being the one that was clicked
            QTimer.singleShot(0, lambda on=item.checkState() == Qt.Checked:
                              self.open_land_box.setChecked(on))
            return
        if wcid == PAST_ROW:                    # the cells past the count: drawn faded, or not
            self.past_box_on = item.checkState() == Qt.Checked
            settings.save_value(K + "pastcells", self.past_box_on)
            self._draw_floors()
            self._say_landblock()
            return
        if wcid in (REACH_ROW, PLATE_ROW, HEAR_ROW, FIRE_ROW, OFTEN_ROW):    # a kind of circle or line: remembered, drawn or not
            self._set_circle(wcid, item.checkState() == Qt.Checked)
            return
        if item.checkState() == Qt.Checked:
            self.hidden.discard(wcid)
        else:
            self.hidden.add(wcid)
        self._show_things()

    def reach_tip(self, what="Hot spot"):
        """The Legend's reach tooltip for one kind: what the circles are, then each one of
        that kind here that has none and why."""
        lines = [REACH_TIP]
        for wcid in sorted(self.reaches):
            r = self.reaches[wcid]
            if r.radius is None and r.what == what:
                lines.append(f"{wcid} {self.name_of(wcid) or NO_NAME}: {r.words}")
        return "\n".join(lines)

    def hear_tip(self):
        """The Legend's "Signal hearing" tooltip: what the circles are, then each listener
        here that has none and why."""
        lines = [HEAR_TIP]
        for wcid in sorted(self.hearers):
            r = self.hearers[wcid]
            if r.radius is None:
                lines.append(f"{wcid} {self.name_of(wcid) or NO_NAME}: {r.words}")
        return "\n".join(lines)

    def _legend_tick_done(self):
        self._legend_ticked = False

    def _closeness_changed(self, value):
        settings.save_value(K + "closer", value)
        self._show_things()
        if self.flagged:
            self.say(f"{len(self.flagged):,} things are closer than {value:g} m to another")

    def _ground_wanted(self):
        """Whether the open land under the floor plan is drawn: always on a landblock
        with no dungeon, where it is the map; under a dungeon, as View's "Open land" says."""
        plan = self.plan
        return (plan is not None and getattr(plan, "land", None) is not None
                and (not plan.dungeon or self.open_land_box.isChecked()))

    def _ground_row(self):
        """The Legend has the "Open land" row only where the tick is what shows the
        ground: a dungeon's open land, ticked. Elsewhere it is not a choice."""
        plan = self.plan
        return (plan is not None and getattr(plan, "land", None) is not None and plan.dungeon
                and self.open_land_box.isChecked())

    def _open_land_changed(self, on):
        """View \u25b8 Open land, and the Legend's row that stands for it: remembered; the
        ground, its trees and its caption drawn or not; the map fitted again (Fit frames
        what is drawn); the Legend's row there or gone."""
        settings.save_value(K + "openland", on)
        self.map.show_ground = self._ground_wanted()
        self.map.update()
        self._fill_legend()
        if self.plan is not None:
            self.fit()
        self._say_landblock()

    def _land_note(self):
        """"N things are on this landblock's open land: tick View \u25b8 Open land", while a
        dungeon's open land is not drawn and things stand on it (a cell under 0x0100): they
        are drawn and can be picked all the same, and checked."""
        plan = self.plan
        if plan is None or getattr(plan, "land", None) is None or not plan.dungeon \
                or self.open_land_box.isChecked():
            return ""
        n = sum(1 for t in self.things if 0 < (t.cell & 0xFFFF) < placeworld.E_INDOOR)
        return LAND_NOTE.format(n=n, s="" if n == 1 else "s", are="is" if n == 1 else "are") if n else ""

    def _wire_changed(self, on):
        """View \u25b8 Wireframes: both pages' maps, remembered."""
        settings.save_value(K + "wire", on)
        for m in (self.map,) + ((self.alone.map,) if self.alone is not None else ()):
            m.wireframes = on
            m.update()

    def _links_changed(self, on):
        """Views \u25b8 Lines to generators: the map's link lines, remembered."""
        settings.save_value(K + "genlines", on)
        self.map.show_links = on
        self.map.update()

    def _turned_changed(self, on):
        settings.save_value(K + "turned", on)
        self.relayout()
        if self.alone is not None:
            self.alone.turned_changed(on)

    # ---- what a thing is -----------------------------------------------------
    def describe(self, i):
        t = self.things[i]
        row = t.row
        if row is None:
            return (f"{self.name_of(t.wcid) or 'The generator'} - WCID {t.wcid}\n{t.how}\n"
                    f"Position: {t.origin[0]:.6f} {t.origin[1]:.6f} {t.origin[2]:.6f}\n"
                    f"Heading: {t.heading:.2f}° (0 north, 90 east)"
                    + ("\nThe generator being built: drag it or turn it - its rows relative "
                       "to it go with it, its rows in cells of their own stay"
                       if i == self.anchor_at else ""))
        if t.treasure:
            head = f"Death treasure table {t.wcid} (a Treasure row: not a weenie)"
        else:
            head = f"{self.name_of(t.wcid) or '(no name known)'} - WCID {t.wcid}"
        lines = [head, f"From: {t.how}, {row.where()}"]
        if self.base_shown is not None and row.path == self.base_shown.path:
            lines.append(f"Base ACE's: {self.base_shown.said()}")
        if t.anchor is not None:
            a = t.anchor
            lines.append(f"Generator: {self.name_of(a.wcid)} - WCID {a.wcid}, "
                         f"at {a.origin[0]:.3f} {a.origin[1]:.3f} {a.origin[2]:.3f}")
        lines.append(f"Cell: 0x{t.cell:08X}")
        x, y, z = t.origin
        lines.append(f"Position: {x:.6f} {y:.6f} {z:.6f}")
        lines.append(f"Heading: {t.heading:.2f}° (0 north, 90 east)")
        cols = ("obj_Cell_Id", "origin_X", "origin_Y", "origin_Z",
                "angles_W", "angles_X", "angles_Y", "angles_Z")
        lines.append("As written: " + " ".join(row.text.get(c) or "NULL" for c in cols))
        if row.table == placement.GENERATOR:
            where = row.value("where_Create", 0) or 0
            lines.append(f"where_Create {where} ({placement.where_text(where)}), "
                         f"generator {row.value('object_Id')}")
        else:
            lines.append(f"guid {row.text.get('guid')}")
        f = self.facts().get(t.wcid)
        if f is not None and f.setup:
            got = self.footprints.get(f.setup)
            size = f", {got[1]:.2f} tall" if got else ", Setup not in the portal dat"
            lines.append(f"Setup 0x{f.setup:08X}, scale {f.scale if f.scale else 1:g}{size}")
        if not t.treasure and t.wcid in self.hearers:
            lines.append(f"{self.hearers[t.wcid].what}: {self.hearers[t.wcid].words}")
        if not t.treasure and t.wcid in self.reaches:
            lines.append(f"{self.reaches[t.wcid].what}: {self.reaches[t.wcid].words}")
        elif not t.treasure:
            lines.append("Its weenie's Setup is not known: drawn as a dot. Add the folder "
                         "its file is in under Folders \u25b8 Other folders (optional) \u25b8 Extra weenie folders.")
        if self.plan is not None and t.cell not in self.plan.cells:
            lines.append(f"Cell 0x{t.cell:08X} is not one of this landblock's cells")
        if t.refused and not i < len(self.thing_item):
            lines.append(f"Check: {t.refused}")
        elif row.table == placement.GENERATOR and not i < len(self.thing_item):
            lines += self._rows_said(t)
        if i in self.flagged:
            lines.append(f"Closer than {self.closeness.value():g} m to another thing")
        if i < len(self.thing_item):
            k = self.thing_item[i]
            lines.append(self._built_said(self.building.items[k]))
            lines += self._check_lines(k)
            got = self.building.pose(self.building.items[k])
            v = self._wall_of(self.building.items[k], *got) if got is not None else None
            room = self._indoors(k)
            if room is not None:
                lines.append(INDOORS_NOTE.format(cell=room))
            if v is not None and v.unmet:
                lines.append(v.unmet)
            lines += self._rows_said(guid=self.building.items[k].value("guid"))
        elif self.building is not None:
            lines.append("Not part of what is being built: shown to see around it")
        return "\n".join(lines)

    def _built_said(self, item):
        """The detail line for a thing in what is built: "Being built" only for one not
        saved yet (added here, or changed since it was loaded or written); a saved one
        says it is saved and what can still be done with it."""
        movable = self.building.movable(item)
        if item.unsaved():
            return ("Being built, not saved yet: drag it, turn it, or Delete" if movable else
                    "Being built, not saved yet; it stands at the generator, so it is not moved here")
        return ("Saved as the file has it. Drag it, turn it, or Delete it to change it; nothing "
                "is written until File \u25b8 Save generator or Save landblock" if movable else
                "Saved as the file has it; it stands at the generator, so it is not moved here")

    def show_thing(self, i):
        if 0 <= i < len(self.things):
            self.info.setPlainText(self.describe(i))     # on the SQL tab; the tab shown stays
        self._show_server_fix()

    # ---- putting a thing where the server will, on his click only ------
    def _server_fix(self, k, which):
        """(the cell and spot to move item k to, "") when `which` (PUT, RAISE) can be
        done to it, else (None, why not) - a short reason, the buttons' tooltip."""
        b = self.building
        if b is None or k is None or not 0 <= k < len(b.items):
            return None, NOT_BUILT
        it = b.items[k]
        got = b.pose(it)
        if got is None or not b.movable(it) or self.why_locked():
            return None, "It cannot be moved here"
        if b.no_room(it, *got):
            return None, "The server will not make it"
        body = self._body_of(it.value("weenie_Class_Id"))
        if not isinstance(body, tuple):
            return None, "Not checked" if body is not None else "Still being checked"
        v = self._wall_of(it, *got)
        if v is None:
            return None, "Still being checked"
        if v.kind == placephysics.NOT_CHECKED:
            return None, "Not checked"
        if which == PUT:
            if v.server_moves():                 # pushed or moved past something (a drop alone is not)
                return (v.cell, tuple(v.origin)), ""
            if v.kind == placephysics.NOT_MADE:
                return None, "The server will not make it"
            return None, "The server makes it where it stands"
        if v.kind == placephysics.NOT_MADE and v.lift:
            x, y, z = got[1]
            return (got[0], (x, y, z + placephysics.LIFT)), ""
        if v.kind == placephysics.NOT_MADE:
            return None, f"Raised {placephysics.LIFT:g} m it would still not be made"
        return None, "The server makes it already"

    def _show_server_fix(self):
        k = self.sel_item if self.building is not None else None
        for button, which, tip in ((self.put_button, PUT, PUT_TIP),
                                   (self.raise_button, RAISE, RAISE_TIP)):
            why = self._server_fix(k, which)[1]
            button.setEnabled(why == "")
            button.setToolTip(tip if why == "" else why)

    def put_where_server_will(self):
        """Move the thing picked to the spot the check says the server will make it at
        - its cell and height as the check gives them, its heading kept: one edit,
        one Undo, then checked again."""
        self._server_move(PUT, "Put where the server will make it")

    def raise_picked(self):
        """Raise the thing picked 0.05 m, when the check says that is what it needs."""
        self._server_move(RAISE, f"Raised {placephysics.LIFT:g} m")

    def _server_move(self, which, said):
        k = self.sel_item
        to, why = self._server_fix(k, which)
        if to is None:
            self.say(why)
            return
        cell, (x, y, z) = to
        self.building.move(k, cell, (x, y, z))
        self._edited(k)
        self._did(f"{said[:1].lower()}{said[1:]}: {x:.3f} {y:.3f} {z:.3f}")

    def _hover(self, i):
        if 0 <= i < len(self.things):
            if self.pick_status is not None and self.pick_status[0] is not None \
                    and self._item_of(i) == self.pick_status[0]:
                return                         # pointing at the thing whose check is shown
            self.pick_status = None
            t = self.things[i]
            self.status.setText(f"{self.name_of(t.wcid)} ({t.wcid})  0x{t.cell:08X}  "
                                f"heading {t.heading:.1f}°  {t.row.where()}")
