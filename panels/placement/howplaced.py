""""How a weenie is placed": the box at the top of the Weenies tab, the
generator's Settings and Row tabs, the scatter way's button and table, linkable
generators, the templates and the weenies to place (`view.py`'s docstring, "How a
weenie is placed", says how).

A part of `PlacementPanel` (its methods, unchanged), split out of `view.py` with no
change in behaviour.
"""
import os
import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QHBoxLayout,
                               QLabel, QLineEdit, QListView, QPushButton, QVBoxLayout,
                               QWidget)

from core.counting import counted
from core import newgen, placealone, placeedit, placement, projectfolders, linkable
from core.fileact import FileRow
from core.encounter import stubs
from core.roomy import Pages, loose, narrow, scrolling

from .scattertable import ScatterTable
from .common import (ADD_INSTANCES, CHOOSE_GENERATOR, CHOOSE_ONE, CHOOSE_ROW, DROP_SCATTER, DROP_SCATTER_TIP,
                     EDITING_FIRST, GEN_HEADER, GENERATOR, INSTANCES, LINK_NEW, LINK_ROW, native,
                     LINK_IT, LINK_TO, UNLINK, UNLINK_FROM,
                     NEW_GENERATOR, NEW_ONE, NEW_ROW, NO_RADIUS, PLACE, RADIUS_TIP, ROW_FIELDS,
                     SAVE_GENERATOR, SAVE_GENERATOR_AS, SCATTER_FIRST, SCATTER_NO_COUNTS, SELECT, STAND_FIRST,
                     STEP_DONE, WAY_EXACT, WAY_INSTANCE, WAY_LINK, WAY_LISTED, WAY_RELATIVE, WAY_ROWS,
                     WAY_SCATTER, WAYS)
from .pickers import basic_boxes, build_template_page, LinkableAsk, name_rows


class HowPlaced:
    def _build_template_box(self):
        """The top third of the Weenies tab: "How a weenie is placed".
        "As" chooses one of five ways (`WAYS`), a line says what it means, and under it
        only what that way needs: the generator (those loaded or standing, or "A new
        one…"), how soon a linked thing comes back, the rows placed so far, the
        generator's own Save and Save as…, its Settings and Row tabs, and - under the
        relative way alone - the shape templates. Numbered steps say what to do, and a
        last line says what the next click on the map will do. The generator is stood
        before any weenie of it is placed: until then the weenie lists below are greyed
        (`_grey_lists`). The whole scrolls in the room it has."""
        box = self.template_box = QWidget()
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 4)
        # a header easy to see (his): bold, larger, on the selection's own colours
        self.gen_header = QLabel(GEN_HEADER)
        self.gen_header.setWordWrap(True)        # on Windows it made the tab 342 wide, past the pane's 260
        font = self.gen_header.font()
        font.setBold(True)
        font.setPointSizeF(font.pointSizeF() * 1.25)
        self.gen_header.setFont(font)
        self.gen_header.setAutoFillBackground(True)
        self.gen_header.setBackgroundRole(QPalette.Highlight)
        self.gen_header.setForegroundRole(QPalette.HighlightedText)
        self.gen_header.setContentsMargins(6, 3, 6, 3)
        v.addWidget(self.gen_header)
        inner = QWidget()
        iv = QVBoxLayout(inner)
        iv.setContentsMargins(2, 2, 2, 2)
        self.way, self.way_waiting = WAY_INSTANCE, False
        row = QHBoxLayout()
        row.addWidget(QLabel("As"))
        self.how = narrow(QComboBox(), 12)
        for way, text, meaning in WAYS:
            self.how.addItem(text, way)
            k = self.how.count() - 1
            self.how.setItemData(k, meaning, Qt.ToolTipRole)
        self.how.setToolTip("What a weenie placed on the map becomes")
        row.addWidget(self.how, 1)
        iv.addLayout(row)
        self.how_said = loose(QLabel())
        self.how_said.setWordWrap(True)
        iv.addWidget(self.how_said)
        gen_row = self.gen_row = QWidget()
        gr = QHBoxLayout(gen_row)
        gr.setContentsMargins(0, 0, 0, 0)
        gr.addWidget(QLabel("Generator"))
        self.add_to = narrow(QComboBox(), 12)
        self.add_to.setToolTip("The generator a weenie placed goes to: one listed, or a new one")
        gr.addWidget(self.add_to, 1)
        iv.addWidget(gen_row)
        self.scatter_drop = QPushButton(DROP_SCATTER)     # the scatter way's, in place of the list
        self.scatter_drop.setToolTip(DROP_SCATTER_TIP)
        iv.addWidget(self.scatter_drop)
        radius_row = self.radius_row = QWidget()     # the scatter way's: the square's size
        rr = QHBoxLayout(radius_row)
        rr.setContentsMargins(0, 0, 0, 0)
        rr.addWidget(QLabel("Radius"))
        self.radius_box = QDoubleSpinBox()
        self.radius_box.setRange(0.0, 500.0)
        self.radius_box.setDecimals(2)
        self.radius_box.setSingleStep(1.0)
        self.radius_box.setSuffix(" m")
        self.radius_box.setKeyboardTracking(False)
        self.radius_box.setToolTip(RADIUS_TIP)
        rr.addWidget(self.radius_box, 1)
        iv.addWidget(radius_row)
        self.scatter_table = ScatterTable()      # the weenies a scatter generator makes
        iv.addWidget(self.scatter_table)
        self.way_said = loose(QLabel())       # how soon a linked thing comes back; the rows so far
        self.way_said.setWordWrap(True)
        iv.addWidget(self.way_said)
        # Save generator and Save generator as… are rows of File while a generator is built here
        self.gen_save = FileRow(SAVE_GENERATOR, self)
        self.gen_save_as = FileRow(SAVE_GENERATOR_AS, self)
        self.steps_said = loose(QLabel())
        self.steps_said.setWordWrap(True)
        iv.addWidget(self.steps_said)
        self.next_said = loose(QLabel())
        self.next_said.setWordWrap(True)
        bold = self.next_said.font()
        bold.setBold(True)
        self.next_said.setFont(bold)
        iv.addWidget(self.next_said)
        self.tpl_show = QCheckBox("Show the template on the map")
        self.tpl_show.setToolTip("Draw, dashed, where the rows of the shape below would go")
        tpl = QWidget()
        tl = QVBoxLayout(tpl)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.addWidget(self.tpl_show)
        tl.addWidget(self.template_page)
        tl.addStretch(1)
        # the generator's own settings, the row picked, and - under the relative way
        # alone - the templates
        self.gen_tabs = Pages()
        self.settings_page = self._build_settings_page()
        self.rowset_page = self._build_rowset_page()
        self.tpl_tab = tpl
        self.gen_tabs.addTab(self.settings_page, "Settings")
        self.gen_tabs.addTab(self.rowset_page, "Row")
        self.gen_tabs.addTab(tpl, "Templates")
        self.gen_tabs.currentChanged.connect(lambda *_a: self._update_template())
        iv.addWidget(self.gen_tabs, 1)
        v.addWidget(scrolling(inner), 1)
        self.how.activated.connect(lambda *_a: self._how_chosen())
        self.add_to.activated.connect(lambda *_a: self._add_to_chosen())
        self.radius_box.valueChanged.connect(self._radius_set)
        self.scatter_drop.clicked.connect(lambda *_a: self.drop_scatter())
        st = self.scatter_table
        st.starts_set.connect(lambda k, n: self._scatter_field(k, "init_Create", n))
        st.keeps_set.connect(lambda k, n: self._scatter_field(k, "max_Create", n))
        st.chance_set.connect(self._scatter_chance)
        st.removed.connect(self._scatter_remove)
        st.count_set.connect(lambda key, n: self._basic_set(key, n))
        self.gen_save.triggered.connect(lambda *_a: self.save_generator())
        self.gen_save_as.triggered.connect(lambda *_a: self.save_generator_as())
        self.tpl_show.toggled.connect(lambda *_a: self._update_template())
        self._fill_add_to()
        return box

    def _build_settings_page(self):
        """The generator's basics (`newgen.BASICS`): a new generator's are written
        with it, one read from a file has them written back by Save generator."""
        page = QWidget()
        form = QFormLayout(page)
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.gen_basics = basic_boxes()
        for key, label, _most, _suffix, _tip in newgen.BASICS:
            form.addRow(label, self.gen_basics[key])
            self.gen_basics[key].setKeyboardTracking(False)
            self.gen_basics[key].valueChanged.connect(lambda _v, k=key: self._basic_set(k))
        self.basics_note = QLabel()
        self.basics_note.setWordWrap(True)
        form.addRow(self.basics_note)
        return page

    def _build_rowset_page(self):
        """The basics of the row picked on the map - one weenie the generator makes:
        its chance, how many, the most alive, the delay, and what frees it again."""
        page = QWidget()
        form = QFormLayout(page)
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.row_fields = {}
        tips = {col: tip for col, _name, tip in placealone.FIELDS}
        for col, label in ROW_FIELDS:
            if col == "when_Create":
                w = narrow(QComboBox(), 10)
                for name, value in placealone.WHEN:
                    w.addItem(f"{name} ({value})", value)
                w.activated.connect(lambda _i, c=col: self._row_field_set(c))
            else:
                w = QLineEdit()
                w.editingFinished.connect(lambda c=col: self._row_field_set(c))
            w.setToolTip(f"{col}: {tips[col]}")
            self.row_fields[col] = w
            form.addRow(label, w)
        self.row_note = QLabel()
        self.row_note.setWordWrap(True)
        form.addRow(self.row_note)
        return page

    def _generator_file_basics(self):
        """The basics of the generator being built as its weenie file has them, read
        once a generator; None where it has no file that reads."""
        b = self.building
        key = (b.generator, b.source_file)
        if self.basics_from != key:
            self.basics_from, self.basics_file = key, None
            got, _why = self._weenie_file(b.source_file)
            if got is not None:
                self.basics_file = placealone.basics_of(got[0])
        return self.basics_file

    def _show_settings(self):
        """The two settings tabs follow what is built and what is picked."""
        b = self.building
        gen = b is not None and b.mode == GENERATOR
        values, note, new = None, "Choose a generator under \"How a weenie is placed\" first.", False
        if gen and self.new_gen is not None:
            req, new = self.new_gen, True
            values = {"regen": req.regen, "delay": req.delay, "alive": req.alive, "first": req.first}
            note = "Written with the new generator when it is saved."
        elif gen and b.source_file:
            have = self._generator_file_basics()
            if have is None:
                note = "Its weenie file does not read whole: its settings are not shown."
            else:
                values = dict(have, **self.basics_edit)
                note = ("Changed: File \u25b8 Save generator writes them into its weenie file."
                        if self.basics_edit else "As its weenie file has them. File \u25b8 Save generator "
                        "writes what you change here.")
        elif gen:
            note = ("This generator's weenie file is not known, so its settings cannot be "
                    "read or written here.")
        for key, box in self.gen_basics.items():
            box.blockSignals(True)
            box.setEnabled(values is not None)
            if box.decimals() == 0:      # a count: "as its rows want" only for a new one
                box.setSpecialValueText("as its rows want" if new or values is None else "")
            box.setValue(float(values[key]) if values is not None
                         else float(newgen.BASIC_DEFAULTS[key]))
            box.blockSignals(False)
        self.basics_note.setText(note)
        it = b.items[self.sel_item] if gen and self.sel_item is not None \
            and self.sel_item < len(b.items) else None
        for col, w in self.row_fields.items():
            w.blockSignals(True)
            w.setEnabled(it is not None)
            if isinstance(w, QComboBox):
                value = (it.value(col, 0) or 0) if it is not None else 1
                if w.findData(value) < 0:
                    w.addItem(f"other ({value})", value)
                w.setCurrentIndex(w.findData(value))
            else:
                text = (it.text.get(col) or "NULL") if it is not None else ""
                w.setText("" if text == "NULL" else text)
            w.blockSignals(False)
        self.row_note.setText(
            "" if it is None and not gen else
            "Pick one of the generator's weenies on the map to change how it is made."
            if it is None else
            f"Row {self.sel_item + 1} of {len(b.items)}: "
            f"{self.name_of(it.value('weenie_Class_Id')) or 'WCID'} "
            f"({it.value('weenie_Class_Id')})")
        if it is None and not gen:
            self.row_note.setText("Choose a generator under \"How a weenie is placed\" first.")

    def _basic_set(self, key, value=None):
        """A basic typed on the Generator settings tab, or - `value` given - the scatter
        table's At most alive or Makes as it starts: a new generator's request takes it;
        one from a file keeps it until Save generator."""
        b = self.building
        if b is None or b.mode != GENERATOR:
            return
        if value is None:
            box = self.gen_basics[key]
            value = box.value() if box.decimals() else int(box.value())
        if self.new_gen is not None:
            setattr(self.new_gen, key, value)
        else:
            have = self._generator_file_basics() or {}
            if have.get(key) == value:
                self.basics_edit.pop(key, None)
            else:
                self.basics_edit[key] = value
        self._update_edit_state()

    def _row_field_set(self, col):
        """A field of the row picked, typed on the Row settings tab: one step to undo."""
        b = self.building
        if b is None or b.mode != GENERATOR or self.sel_item is None:
            return
        w = self.row_fields[col]
        text = str(w.currentData()) if isinstance(w, QComboBox) else w.text()
        k = self.sel_item
        try:
            changed = placealone.set_field(b, k, col, text)
        except ValueError as err:
            self.say(f"Not set: {err}")
            self._show_settings()
            return
        if changed:
            self.say(f"Row {k + 1}: {col} is now {b.items[k].text.get(col)}")
            self._edited(k)

    def _fill_add_to(self):
        """The generator list of "How a weenie is placed", for the way chosen: under the
        linkable way the linkable generators standing on the landblock, under the exact
        and relative ways the generators loaded (and the one being built), each list
        ending with "A new one…", and "Choose one…" first while none is chosen. Under the
        instance way it holds the landblock instances alone, and is hidden."""
        if not hasattr(self, "add_to"):
            return                          # the generators are listed before the tab is built
        b = self.building
        gen = b.generator if b is not None and b.mode == GENERATOR else None
        box = self.add_to
        box.blockSignals(True)
        box.clear()
        current = 0
        if self.way == WAY_LINK:
            pending = self.link_pending
            parent = b.link_parent if b is not None and b.mode == INSTANCES else None
            if parent is None and not pending:
                box.addItem(CHOOSE_ONE, CHOOSE_ROW)
            if b is not None and b.mode == INSTANCES:
                # the linkable generators standing here, then the doors, switches and pressure plates
                # (`core.linkable.PARENTS`): what is placed is linked to the one chosen
                can = self.linkable_wcids()
                for gens in (True, False):
                    for k, it in enumerate(b.items):
                        guid, w = it.value("guid"), it.value("weenie_Class_Id")
                        kind = self.parent_kind_at(k, can)
                        if kind is None or (kind == "generator") != gens:
                            continue
                        box.addItem(f"Linked to 0x{guid:08X} {self.name_of(w)}".rstrip()
                                    + ("" if gens else f" ({kind})"), f"{LINK_ROW}{guid}")
                        if guid == parent:
                            current = box.count() - 1
            box.addItem(NEW_ONE, LINK_NEW)
            if pending:
                current = box.count() - 1
        elif self.way in (WAY_EXACT, WAY_RELATIVE):
            if gen is None:
                box.addItem(CHOOSE_ONE, CHOOSE_ROW)
            wcids = list(self.gen_wcids)
            if gen is not None and gen not in wcids:
                wcids.append(gen)
            for w in wcids:
                name = self.new_gen.name if self.new_gen is not None and w == gen \
                    else self.name_of(w)
                box.addItem(f"Generator {w} {name}".strip(), w)
            box.addItem(NEW_GENERATOR, NEW_ROW)
            if gen is not None:
                current = max(box.findData(gen), 0)
        else:
            box.addItem(ADD_INSTANCES, None)
        box.setCurrentIndex(current)
        box.blockSignals(False)

    def _add_to_chosen(self):
        """A generator chosen in the list of "How a weenie is placed": one loaded, one
        standing, or a new one. Refused (edits not saved, a form cancelled), the list
        shows what is still built."""
        got = self.add_to.currentData()
        if got == CHOOSE_ROW:
            pass
        elif got is None:
            self.back_to_instances()
            if self.building is not None and self.mode() == INSTANCES:
                self.building.link_parent = None
                self.link_pending = False
        elif got == NEW_ROW:
            self.new_generator()
        elif got == LINK_NEW:
            self.new_linkable()
        elif isinstance(got, str) and got.startswith(LINK_ROW):
            self.link_to(int(got[len(LINK_ROW):]))
        else:
            self.gen_wcid = got
            self._generator_picked()
            self._stand_wanted()
        self._show_adding()

    def _stand_wanted(self):
        """A generator chosen under the relative or the scatter way that stands nowhere
        yet: the next click stands it (its rows are offsets from it, or scattered round
        it), before any weenie is placed."""
        b = self.building
        if (self.way in (WAY_RELATIVE, WAY_SCATTER) and b is not None and b.mode == GENERATOR
                and b.anchor is None and not self.spot_button.isChecked()):
            self.spot_button.setChecked(True)
            self.say("Click the map where the generator stands")

    # ---- how a weenie is placed ------------------------------------------
    def _how_chosen(self):
        """A way chosen in "As". The instance way goes back to landblock instances; a
        generator way waits for its generator to be chosen in the list under it (the
        lists greyed, a click placing nothing) unless one of that way is already being
        built. The exact and relative ways set which kind of row the next click writes:
        a row with its cell (put at that exact place) or one with none (an offset from
        the generator), GeneratorProfile.cs:320-345 at aadedb3. The scatter way leaves
        that tick alone: its rows are Scatter (`place_at`)."""
        want = self.how.currentData()
        b = self.building
        self.scatter_way = want == WAY_SCATTER
        if want == WAY_INSTANCE:
            self.way, self.way_waiting = WAY_INSTANCE, False
            self.back_to_instances()
            if self.building is not None and self.mode() == INSTANCES:
                self.building.link_parent = None
                self.link_pending = False
        elif want == WAY_LINK:
            if self.mode() != INSTANCES:
                self.back_to_instances()
            if self.mode() == INSTANCES:
                self.way = WAY_LINK
                b = self.building
                self.way_waiting = not self.link_pending and (b is None or b.link_parent is None)
        else:
            if want != WAY_SCATTER:
                self.relative_new.setChecked(want == WAY_RELATIVE)
            if self.mode() == GENERATOR and b is not None:
                self.way, self.way_waiting = want, False
                if want == WAY_RELATIVE:
                    self.gen_tabs.setCurrentWidget(self.tpl_tab)
                self._stand_wanted()
            else:
                self.way, self.way_waiting = want, True
                if b is not None and b.mode == INSTANCES:
                    b.link_parent = None        # the next click is no linked instance
                if self.link_pending:           # nor a linkable generator half chosen
                    self.link_pending = False
                    self.set_to_place(self.place_after_link)
                    self.place_after_link = None
                if self.tool == PLACE:
                    self.set_tool(SELECT)
        self._show_adding()

    def _sync_way(self):
        """The way follows what is built, however it was changed (the Edit menu, "Back
        to placing landblock instances", "New rows relative" in Edit tools)."""
        b = self.building
        if self.mode() == GENERATOR:
            self.way = (WAY_SCATTER if self.scatter_way else
                        WAY_RELATIVE if self.relative_new.isChecked() else WAY_EXACT)
            self.way_waiting = False
        elif self.link_pending or (b is not None and b.link_parent is not None):
            self.way, self.way_waiting = WAY_LINK, False
        elif not self.way_waiting:
            self.way = WAY_INSTANCE
        if self.way != WAY_SCATTER:
            self.scatter_way = False      # left by the Edit menu or Back to instances: not kept

    def stand_pending(self):
        """Whether the next click on the map stands a generator (no weenie placed)."""
        return self.spot_button.isChecked() or self.link_pending

    def _comes_back(self, wcid):
        """How soon a linkable generator makes a linked thing again, in words."""
        for r in self.reading.generators + self.folder_rows.generators:
            if r.value("object_Id") == wcid and r.value("weenie_Class_Id") == linkable.PLACEHOLDER:
                return linkable.words(float(r.value("delay", 0) or 0), r.value("when_Create", 0) or 0)
        for e in linkable.stock():
            if e["wcid"] == wcid:
                return linkable.words(e["delay"], e["when"], e.get("interval"))
        return ""

    def _gen_named(self):
        """The generator being built or linked to, as "31000430 Gate Guards"; else ""."""
        b = self.building
        if b is not None and b.mode == GENERATOR:
            name = self.new_gen.name if self.new_gen is not None else self.name_of(b.generator)
            return f"{b.generator} {name}".rstrip()
        if self.link_pending and self.to_place is not None:
            return f"{self.to_place} {self.name_of(self.to_place)}".rstrip()
        if b is not None and b.link_parent is not None and b.index_of(b.link_parent) is not None:
            w = b.items[b.index_of(b.link_parent)].value("weenie_Class_Id")
            return f"{w} {self.name_of(w)}".rstrip()
        return ""

    def next_click(self):
        """The last line of "How a weenie is placed": what the next click on the map does."""
        why = self.why_locked()
        if why:
            return f"The next click places nothing: {why[:1].lower() + why[1:]}."
        if self.way_waiting:
            if self.way == WAY_SCATTER:
                return ("The next click places nothing, but opens a scatter generator clicked on the "
                        f"map; or press \"{DROP_SCATTER}\" for a new one.")
            return "The next click places nothing: choose the generator above first."
        b = self.building
        gen = self._gen_named()
        if self.spot_button.isChecked():
            new = self.new_gen is not None
            return (f"The next click stands the {'new ' if new else ''}generator "
                    f"{self.new_gen.name if new else gen}. No weenie is placed yet.")
        if self.link_pending:
            return f"The next click stands the linkable generator {gen}. No weenie is placed yet."
        if self.to_place is None:
            return "The next click places nothing: choose a weenie in the list below first."
        what = f"{self.to_place} {self.name_of(self.to_place)}".rstrip()
        if self.tool != PLACE:
            return (f"The next click picks a thing to move: press Place (or choose the weenie "
                    f"again) to place {what}.")
        if b is not None and b.mode == GENERATOR:
            if self.scatter_way:
                if self._scatter_has(self.to_place):
                    return (f"The next click adds nothing: {what} is in the table already - set "
                            f"how many there.")
                return (f"The next click adds {what} to {gen}'s table, scattered: it appears "
                        f"anywhere in the yellow square, not where you click.")
            if self.relative_new.isChecked():
                return f"The next click adds {what} to {gen}, relative to it."
            return f"The next click adds {what} to {gen} at that spot."
        if b is not None and b.link_parent is not None:
            return f"The next click places {what}, linked to {gen} (0x{b.link_parent:08X})."
        return f"The next click places {what} as a landblock instance."

    def _steps(self):
        """The numbered steps for the way chosen, the first done once the generator stands."""
        b = self.building
        if self.way == WAY_INSTANCE:
            return ["Choose a weenie in the list below.", "Click the map where it stands."]
        if self.way == WAY_LINK:
            stood = not self.link_pending and b is not None and b.link_parent is not None
            kind = self.parent_kind_of(b.link_parent) if stood else None
            if kind not in (None, "generator"):         # a door, a switch or a pressure plate placed here
                return [f"Choose the {kind} in the list above: it stands already." + STEP_DONE,
                        "Choose a weenie in the list below.",
                        f"Click the map where each one stands: each is linked under the {kind}."]
            return ["Stand the generator: click the map." + (STEP_DONE if stood else ""),
                    "Choose a weenie in the list below.",
                    "Click the map where each one stands: each is linked to the generator."]
        stood = (b is not None and b.mode == GENERATOR and b.anchor is not None
                 and not self.spot_button.isChecked())
        first = "Stand the generator: click the map." + (STEP_DONE if stood else "")
        if self.way == WAY_EXACT:
            return [first, "Choose a weenie in the list below.",
                    "Click the map at each spot one should appear.",
                    "File \u25b8 Save generator."]
        if self.way == WAY_SCATTER:
            return [f"Press \"{DROP_SCATTER}\" and click the map where it stands, or click a "
                    f"scatter generator on the map." + (STEP_DONE if stood else ""),
                    "Set the radius: the yellow square they appear in.",
                    "Choose a weenie in the list below and click the map once: it goes into the "
                    "table (anywhere: it is scattered).",
                    "In the table set how many of each, and its chance; under it, At most alive "
                    "for the whole generator.",
                    "File \u25b8 Save generator."]
        return [first, "Choose a weenie in the list below.",
                "Choose a shape and press \"Add these rows\", or click the map for one row "
                "at a time, as an offset from the generator.",
                "File \u25b8 Save generator."]

    def _grey_lists(self, why):
        """The weenie lists greyed, hovering them saying why, while a generator is to be
        stood or chosen first; lit again after."""
        for top in (self.names_top, self.project_top, self.template_top):
            top.setEnabled(not why)
            for w in [top] + top.findChildren(QListView) + top.findChildren(QLineEdit):
                w.setToolTip(why)

    def _radius_new(self):
        """What a new generator's GeneratorRadius is until one is set: what every new
        generator is written with; a filed generator without one has none."""
        return placealone.NEW_GENERATOR_RADIUS if self.new_gen is not None else None

    def _show_radius(self):
        """The scatter way's Radius: shown under that way alone, the generator's
        GeneratorRadius as set here or as its file has it (0 for none); greyed, its
        hover saying why, while no generator is chosen."""
        b = self.building
        gen = b is not None and b.mode == GENERATOR
        self.radius_row.setVisible(self.way == WAY_SCATTER)
        self.radius_box.blockSignals(True)
        self.radius_box.setEnabled(gen)
        self.radius_box.setToolTip(RADIUS_TIP if gen else NO_RADIUS)
        self.radius_box.setValue((b.radius_now(self._radius_new()) or 0.0) if gen else 0.0)
        self.radius_box.blockSignals(False)

    def _radius_set(self, value):
        """A radius typed or stepped under the scatter way (lit only with a generator
        built; Qt sends no change to the value it holds): one step to undo, the square
        drawn again."""
        b = self.building
        was = b.radius_now(self._radius_new()) or 0.0
        b.set_radius(value)
        self.say(f"GeneratorRadius {value:g} m (was {was:g} m): File \u25b8 Save generator writes it")
        self._edited()
        b.name_step(f"radius changed from {was:g} m to {value:g} m", None, None)

    # ---- the scatter way's button and table ---------------------------
    def _choose_first(self):
        """What a generator way waiting for its generator says: the scatter way has no list."""
        return SCATTER_FIRST if self.way == WAY_SCATTER else CHOOSE_GENERATOR

    def _scatter_built(self):
        b = self.building
        return self.way == WAY_SCATTER and b is not None and b.mode == GENERATOR

    def _scatter_has(self, wcid):
        """Whether the generator built under the scatter way scatters this weenie already."""
        b = self.building
        return (self._scatter_built() and wcid is not None
                and any(it.value("weenie_Class_Id") == wcid and b.where_kind(it) == placeedit.SCATTER
                        for it in b.items))

    def _scatter_counts(self):
        """(alive, first, regen) as set for the generator built: a new one's form, else its
        file's with what was typed and not yet written."""
        if self.new_gen is not None:
            return self.new_gen.alive, self.new_gen.first, self.new_gen.regen
        file_has = self._generator_file_basics() if self.building.source_file else None
        have = dict(file_has or {}, **self.basics_edit)
        return have.get("alive", 0), have.get("first", 0), have.get("regen", 0)

    def _show_scatter_table(self):
        """The scatter way's table: the generator's Scatter rows, its two counts and what
        they come to (`scattertable`), shown once a generator is built under the way."""
        built = self._scatter_built()
        self.scatter_table.setVisible(built)
        if not built:
            return
        b = self.building
        ks = [k for k, it in enumerate(b.items) if b.where_kind(it) == placeedit.SCATTER]
        alive, first, regen = self._scatter_counts()
        new = self.new_gen is not None
        known = new or (b.source_file and self._generator_file_basics() is not None)
        mx = None
        if known:
            mx, init = placealone.counts_for(b.items, alive, first, new)
            said = placealone.counts_said(b.items, mx, init, regen)
        else:
            said = SCATTER_NO_COUNTS
        self.scatter_table.show_rows(b.items, ks, self.name_of, alive, first, new, said, bool(known), mx)

    def drop_scatter(self):
        """"Drop in a scatter generator": a new generator, asked for as every new one is
        (`new_generator`), its rows scattered; the next click stands it."""
        self.new_generator()
        self._show_adding()

    def scatter_generators(self):
        """The WCIDs of the generators read here with a scattered row: those a click on
        the map opens under the scatter way."""
        out = set()
        for r in self.reading.generators + self.folder_rows.generators:
            where = r.value("where_Create", 0) or 0
            if where & placement.SCATTER and not where & placement.SPECIFIC:
                out.add(r.value("object_Id"))
        return out

    def _scatter_pick(self, i):
        """A thing picked on the map under the scatter way: a scatter generator's own
        landblock instance, not the one built, is opened (after the click is done)."""
        if self.way != WAY_SCATTER or not 0 <= i < len(self.things):
            return
        t = self.things[i]
        b = self.building
        if (t.how != placement.FROM_INSTANCE or t.row is None or t.wcid not in self.scatter_generators()
                or (b is not None and b.mode == GENERATOR and b.generator == t.wcid)):
            return
        QTimer.singleShot(0, lambda: self.open_scatter(t))

    def open_scatter(self, t):
        """Work on the scatter generator standing as thing `t`: its rows built, standing
        where `t` stands, its table shown."""
        guid = t.row.value("guid")
        self.gen_wcid = t.wcid
        self._generator_picked()
        b = self.building
        if b is None or b.mode != GENERATOR or b.generator != t.wcid:
            self._show_adding()
            return
        if guid is not None and (b.anchor is None or b.anchor.guid != guid):
            b.anchor = placeedit.Anchor(t.cell, t.origin, t.rotation,
                                        what=f"its landblock instance 0x{guid:08X}", guid=guid)
        self._edited()
        named = f"{t.wcid} {self.name_of(t.wcid)}".rstrip()
        self.say(f"Scatter generator {named}: its weenies are in the table under \"How a weenie is placed\"")
        self._show_adding()

    def _scatter_named(self, k):
        w = self.building.items[k].value("weenie_Class_Id")
        return f"{self.name_of(w) or 'WCID'} ({w})"

    def _scatter_field(self, k, col, n):
        """Starts with (init_Create) or Keeps up to (max_Create) typed in the table: one
        step to undo."""
        b = self.building
        if not self._scatter_built() or not 0 <= k < len(b.items):
            return
        if not placealone.set_field(b, k, col, str(int(n))):
            return
        what = ("starts with" if col == "init_Create" else "keeps up to")
        value = "no limit" if int(n) == -1 else str(int(n))
        b.name_step(f"{self._scatter_named(k)} {what} changed", k, k)
        self.say(f"{self._scatter_named(k)} {what} {value}: File \u25b8 Save generator writes it")
        self._edited()

    def _scatter_cap(self):
        """The generator's MaxGeneratedObjects as the table shows it, None where its counts are unknown."""
        b = self.building
        new = self.new_gen is not None
        if not (new or (b.source_file and self._generator_file_basics() is not None)):
            return None
        alive, first, _regen = self._scatter_counts()
        return placealone.counts_for(b.items, alive, first, new)[0]

    def _scatter_chance(self, k, pct):
        """A chance typed in the table: the row's probability, and the rolled rows after it
        on the ladder (`placealone.set_chance`), one step to undo."""
        b = self.building
        if not self._scatter_built() or not 0 <= k < len(b.items):
            return
        if not placealone.set_chance(b, k, pct):
            return
        b.name_step(f"{self._scatter_named(k)} chance changed", k, k)
        self.say(f"{self._scatter_named(k)}: chance {pct:g}%. "
                 + placealone.row_said(b.items, k, None, self._scatter_cap()) + placealone.over_said(b.items))
        self._edited()

    def _scatter_remove(self, k):
        """Remove in the table: the row taken off the generator, one step to undo."""
        b = self.building
        if not self._scatter_built() or not 0 <= k < len(b.items):
            return
        named = self._scatter_named(k)
        b.delete(k)
        b.name_step(f"removed {named}", k, None)
        if self.sel_item is not None and self.sel_item >= k:
            self.sel_item = None
        self.say(f"Removed {named} from the generator: File \u25b8 Save generator writes it")
        self._edited()

    def _show_how(self):
        """"How a weenie is placed" follows the way and what is built: its line of
        meaning, only the controls the way needs, its steps and the next click."""
        if not hasattr(self, "how") or not hasattr(self, "template_top"):
            return
        self._sync_way()
        way = self.way
        self.how.blockSignals(True)
        self.how.setCurrentIndex(self.how.findData(way))
        self.how.blockSignals(False)
        self.how_said.setText(next(m for w, _t, m in WAYS if w == way))
        b = self.building
        gen_way = way in WAY_ROWS
        built = gen_way and not self.way_waiting      # its saves and tabs once it is chosen
        self.gen_row.setVisible(way in WAY_LISTED)
        self.scatter_drop.setVisible(way == WAY_SCATTER)
        self._show_radius()
        self._show_scatter_table()
        self.gen_save.setVisible(built)
        self.gen_save_as.setVisible(built)
        self.gen_tabs.setVisible(built)
        k = self.gen_tabs.indexOf(self.tpl_tab)
        self.gen_tabs.setTabVisible(k, way == WAY_RELATIVE)
        if way != WAY_RELATIVE and self.gen_tabs.currentIndex() == k:
            self.gen_tabs.setCurrentWidget(self.settings_page)
        said = ""
        if way == WAY_LINK and b is not None and b.mode == INSTANCES:
            parent = b.link_parent
            if parent is not None and b.index_of(parent) is not None:
                w = b.items[b.index_of(parent)].value("weenie_Class_Id")
                n = len(b.children_of(parent))
                back = self._comes_back(w)
                said = ((back[:1].upper() + back[1:] + ". ") if back else "") + \
                    f"{n} thing{'' if n == 1 else 's'} linked to it now."
            elif self.link_pending and self.to_place is not None:
                back = self._comes_back(self.to_place)
                said = (back[:1].upper() + back[1:] + ".") if back else ""
        elif way == WAY_SCATTER and b is not None and b.mode == GENERATOR:
            other = sum(b.where_kind(it) != placeedit.SCATTER for it in b.items)
            said = placealone.scatter_text(self.radius_box.value()) + (
                f" It also has {other} row{'' if other == 1 else 's'} not scattered, not in the table "
                f"(they still take part in its draw)." if other else "")
        elif gen_way and b is not None and b.mode == GENERATOR:
            kinds = [b.where_kind(it) for it in b.items]
            exact = sum(k_ == placeedit.IN_CELL for k_ in kinds)
            rel = sum(k_ == placeedit.RELATIVE for k_ in kinds)
            said = (f"Rows placed so far: {len(kinds)} - {exact} at exact spots, "
                    f"{rel} relative to the generator, {len(kinds) - exact - rel} other.")
        self.way_said.setText(said)
        self.way_said.setVisible(bool(said))
        self.steps_said.setText("\n".join(f"{n}. {t}" for n, t in enumerate(self._steps(), 1)))
        self.next_said.setText(self.next_click())
        self._grey_lists(self._choose_first() if self.way_waiting else
                         STAND_FIRST if self.stand_pending() else "")

    # ---- linkable generators (core/linkable.py) ---------------------------------------
    def linkable_wcids(self):
        """The WCIDs of linkable generators: ACE's own, and any weenie read here whose
        generator table names the placeholder (3666)."""
        out = {e["wcid"] for e in linkable.stock()}
        for r in self.reading.generators + self.folder_rows.generators:
            if r.value("weenie_Class_Id") == linkable.PLACEHOLDER:
                out.add(r.value("object_Id"))
        return out

    def linkable_choices(self, show_all=False):
        """[(what is chosen, a line of words, why it cannot be chosen or "")] to choose a linkable
        generator from: his own first, then, by default, the short list (`core.linkable.short_list`:
        "For creatures", "For items", each by its timer), or with `show_all` every one of ACE's,
        monsters before items and the soonest back first. What is chosen is a WCID, the key of one of
        the toolkit's own (`core.linkable.OWN`, a string), or None for a heading."""
        mine = {}
        for r in self.reading.generators + self.folder_rows.generators:
            if r.value("weenie_Class_Id") == linkable.PLACEHOLDER:
                mine[r.value("object_Id")] = (float(r.value("delay", 0) or 0), r.value("when_Create", 0) or 0)
        stock = {e["wcid"]: e for e in linkable.stock()}
        out = [(w, f"{w} {self.name_of(w)} - {linkable.words(*mine[w])}  (yours)", "")
               for w in sorted(mine) if w not in stock]
        if not show_all:
            group = None
            no_project = newgen.current(self.projects)[2]
            for g, e in linkable.short_list():
                if g != group:
                    group = g
                    out.append((None, g, ""))
                if e.get("own"):
                    have = self.own_generator(e["key"])
                    out.append((e["key"], linkable.short_line(e, have), no_project))
                else:
                    out.append((e["wcid"], linkable.short_line(e), ""))
            return out
        for e in sorted(stock.values(), key=lambda e: (e["when"], e["delay"], e["wcid"])):
            out.append((e["wcid"], f"{e['wcid']} {e['name']} - {linkable.words(e['delay'], e['when'], e.get('interval'))}", ""))
        return out

    def own_generator(self, key):
        """The WCID of the toolkit's own linkable generator `key` already in the current project, or
        None: a weenie of the project's folders with its name, a row naming the placeholder, its delay
        and made again on PickUp."""
        o = linkable.own(key)
        name, _folder, _why = newgen.current(self.projects)
        if o is None or name is None:
            return None
        mine = [os.path.normcase(os.path.abspath(f)) for f in stubs.folders_of(self.projects, name)]
        for r in self.reading.generators + self.folder_rows.generators:
            if r.value("weenie_Class_Id") != linkable.PLACEHOLDER or r.value("when_Create", 0) != linkable.PICKUP \
                    or float(r.value("delay", 0) or 0) != o["delay"]:
                continue
            at = os.path.normcase(os.path.abspath(str(r.path)))
            w = r.value("object_Id")
            if any(at == f or at.startswith(f + os.sep) for f in mine) and self.name_of(w) == o["name"]:
                return w
        return None

    def make_own_generator(self, key):
        """A toolkit's own linkable generator (`core.linkable.OWN`) in the current project: the one
        already there, or a new weenie file in the project's Weenies/Generators folder under its next
        free WCID, after the question a new generator is written after. Its WCID, or None (said)."""
        o = linkable.own(key)
        name, folder, why = newgen.current(self.projects)
        if o is None or name is None:
            self.say(f"Not made: {why or 'no such generator'}")
            return None
        if hasattr(self.projects, "reread"):
            self.projects.reread(name)              # the project's files as they are now
        have = self.own_generator(key)
        if have is not None:
            return have
        wcid, why = newgen.next_wcid(self.projects, name, folder)
        if wcid is None:
            self.say(f"Not made: {why}")
            return None
        sql, filename, class_name = linkable.own_sql(wcid, key, time.strftime("%Y-%m-%d %H:%M:%S"))
        path = os.path.join(folder, filename)
        if os.path.exists(path):
            self.say(f"Not made: {filename} is already in that folder, and a new weenie never replaces a file")
            return None
        problems = newgen.problems(self.projects, wcid, o["name"], path)
        if not self.confirm_new_generator(
                f"Write {filename} ({class_name}) into {folder}? WCID {wcid} is the next free number of "
                f"project {name}. It is the toolkit's own linkable generator: Base ACE's \"Linkable Item "
                f"Generator\" with its timer set to {linkable.span(o['delay'])}, making again each thing "
                f"linked to it after it is picked up."
                + ("\n\n" + "\n".join(problems) if problems else ""), plain=not problems):
            self.say("Not made")
            return None
        try:
            projectfolders.make_folder(folder)
        except OSError as err:
            self.say(f"Not made: {folder} could not be made ({err.strerror or err})")
            return None
        if not self.write_text(path, sql):
            return None
        try:
            got = placement.read_files([path])
            self.folder_facts.update(got.weenies)
            self._take_rows(got.generators)           # held, so the project is seen to have it
        except Exception:                # noqa: BLE001 - the list is a convenience
            pass
        self.say(f"Wrote {native(path)}: {o['name']}, a new linkable generator")
        return wcid

    def _ask_linkable(self, choices_for):
        """Which linkable generator to stand: its WCID, or None. `choices_for(show_all)` gives the rows."""
        dlg = LinkableAsk(self, choices_for)
        return dlg.chosen() if dlg.exec() == QDialog.Accepted else None

    def new_linkable(self):
        """ "How a weenie is placed" \u25b8 A linkable generator \u25b8 "A new one\u2026": choose one, click where it stands
        (a landblock instance), and every weenie placed after is linked to it."""
        if self.mode() != INSTANCES:
            self.back_to_instances()
        b = self.building
        if b is None or b.mode != INSTANCES:
            return self.say("A linkable generator stands among the landblock's instances: "
                            + (self.why_locked() or "open a landblock first"))
        wcid = self.ask_linkable(self.linkable_choices)
        if isinstance(wcid, str):                      # one of the toolkit's own: made in the project first
            wcid = self.make_own_generator(wcid)
            if wcid is None:
                return None
        elif wcid is None:
            return self.say("No linkable generator chosen")
        b.link_parent = None
        self.link_pending, self.place_after_link = True, self.to_place
        self.set_to_place(wcid)
        self._arm_place()
        return self.say(f"Click where {self.name_of(wcid) or wcid} stands: every weenie placed after it "
                        "is linked to it")

    def link_to(self, guid):
        """Weenies placed from now on are linked to the instance with this GUID: a linkable
        generator, a door, a switch or a pressure plate (`core.linkable.PARENTS`); anything
        else is refused, saying why."""
        if self.mode() != INSTANCES:
            self.back_to_instances()
        b = self.building
        if b is None or b.mode != INSTANCES or b.index_of(guid) is None:
            return self.say("That generator is not among the instances being edited")
        k = b.index_of(guid)
        why = self.parent_why_at(k)
        if why:
            return self.say(f"0x{guid:08X} cannot be a link's parent: {why}")
        b.link_parent, self.link_pending = guid, False
        w = b.items[k].value("weenie_Class_Id")
        kind = self.parent_kind_of(guid)
        self._show_adding()
        if kind != "generator":
            return self.say(f"Weenies placed are linked to 0x{guid:08X} {self.name_of(w)}".rstrip()
                            + f": the {kind} makes each of them where it is placed as the landblock "
                            f"loads, and their Activate works it")
        return self.say(f"Weenies placed are linked to 0x{guid:08X} {self.name_of(w)}".rstrip()
                        + ": it makes each of them, where it is placed")

    def parent_kind_at(self, k, can=None):
        """What instance k is as a link's parent (`core.linkable.parent_kind`): "generator",
        "door", "switch", "pressure plate", or None."""
        w = self.building.items[k].value("weenie_Class_Id")
        f = self.facts().get(w)
        gen = w in (self.linkable_wcids() if can is None else can)
        return linkable.parent_kind(f.weenie_type if f is not None else None, gen)

    def parent_why_at(self, k):
        """Why instance k cannot be a link's parent, or ""."""
        w = self.building.items[k].value("weenie_Class_Id")
        f = self.facts().get(w)
        return linkable.parent_why(f.weenie_type if f is not None else None, w in self.linkable_wcids(),
                                   f is not None)

    def parent_kind_of(self, guid):
        """`parent_kind_at` by GUID; None when no instance here has it."""
        b = self.building
        k = b.index_of(guid) if b is not None and guid is not None else None
        return None if k is None else self.parent_kind_at(k)

    def link_words(self, guid):
        """The right click's Link and Unlink rows for a parent with this GUID: a linkable
        generator's own words, else the kind named ("Link to the door chosen"; "parent" when
        what it is is not known here)."""
        kind = self.parent_kind_of(guid) or "parent"
        if kind == "generator":
            return LINK_IT, UNLINK
        return LINK_TO.format(kind=kind), UNLINK_FROM.format(kind=kind)

    def link_picked(self, on=True):
        """The right-click menu: link the thing picked to the generator chosen in
        "How a weenie is placed", or take its link away."""
        b = self.building
        k = self.sel_item
        if b is None or b.mode != INSTANCES or k is None:
            return
        if on and b.link_parent is None:
            return self.say("Choose the linkable generator, or the door, under \"How a weenie is placed\" first")
        done = b.link(k, b.link_parent) if on else b.unlink(k)
        if done:
            self.say(f"0x{b.items[k].value('guid'):08X} is "
                     + (f"linked to 0x{b.link_parent:08X}" if on else "a plain landblock instance again"))
            self._edited(k)

    def back_to_instances(self):
        """The button under the map, and "How a weenie is placed"'s first way: weenies placed are
        landblock instances again (asked first, when a generator's edits are not saved)."""
        self.way_waiting = False                  # no generator way waits on a choice
        if self.mode() != INSTANCES:
            self.mode_box.setCurrentIndex(EDITING_FIRST)
        elif self.building is not None and self.building.link_parent is not None:
            self.building.link_parent = None      # plain instances again, linked to nothing
            self.link_pending = False
            self._show_adding()
        self._fill_add_to()
        self._show_adding()

    def save_generator(self):
        """The templates' own Save: the generator alone - a new one as a new weenie
        file (and its instance, when it stands in the landblock), one read from a file
        back into that file. The page's Save and Save as… are the landblock's."""
        b = self.building
        if b is None or b.mode != GENERATOR:
            self.say("No generator is being built: choose one under \"How a weenie is placed\"")
        elif self._sql_blocks():
            return
        elif self.new_gen is not None:
            self.save_new_generator()
        elif b.source_file:
            self.write_into_weenie()
        else:
            self.say("This generator's weenie file is not known: File \u25b8 Save generator as\u2026 "
                     "writes its rows to a file you choose")

    def save_generator_as(self):
        b = self.building
        if b is None or b.mode != GENERATOR:
            self.say("No generator is being built: choose one under \"How a weenie is placed\"")
            return
        if self._sql_blocks():
            return
        self._save_as()

    def _build_template_page(self):
        return build_template_page(self, "One row each, relative to the generator, of the weenie "
                                         "picked in the Weenies tab")

    # ---- templates --------------------------------------------------------------
    def template_offsets(self):
        kind = self.tpl_kind.currentText()
        n, size = self.tpl_count.value(), self.tpl_size.value()
        if kind == "Ring":
            facing = {"Outward": "outward", "Inward": "inward"}.get(
                self.tpl_facing.currentText(), "north")
            return placeedit.ring(n, size, facing)
        if kind == "Line":
            return placeedit.line(n, size, self.tpl_heading.value())
        return placeedit.grid(n, self.tpl_rows.value(), size, self.tpl_heading.value())

    def _update_template(self):
        b = self.building
        self.ghosts = []
        if b is None or b.mode != GENERATOR:
            note = "Templates add rows to a generator: choose one under \"How a weenie is placed\" first."
        elif b.anchor is None:
            note = "Set the generator's spot first: each row is placed from it."
        else:
            self.ghosts = placeedit.template_poses(b.anchor, self.template_offsets())
            note = (f"{counted(len(self.ghosts), 'row')}, relative to the generator, to "
                    f"move and turn with it. Shown dashed on the map.")
        self.tpl_note.setText(note)
        self.tpl_add.setEnabled(bool(self.ghosts))
        on = (self.pages.currentWidget() is self.names_page and self.tpl_show.isChecked()
              and self.gen_tabs.currentWidget() is self.tpl_tab)
        self.map.ghosts = [(o[0], o[1]) + placement.facing_of(*r)
                           for o, r in self.ghosts] if on else []
        self.map.update()

    def add_template(self):
        b = self.building
        if not self.ghosts or b is None:
            return
        if self.to_place is None:
            self.say("Pick the weenie the rows make first, in the Weenies tab")
            return
        like = b.items[self.sel_item] if self.sel_item is not None else None
        got = b.add_relative(self.to_place, self.ghosts, like)
        self.say(f"Added {counted(len(got), 'row')} of {self.name_of(self.to_place)} "
                 f"({self.to_place}), relative to the generator")
        self._edited(got[-1] if got else None)

    # ---- the weenies to place ------------------------------------------------------
    def _ask_names(self):
        names = dict(getattr(self.lookups, "weenie_names", {}) or {})
        names.update(self.folder_names)
        self._set_names(names)
        self.dungeon_names.found = {}
        if self.weenie_folders():
            self.want_names.emit(self.weenie_folders())
            self.want_dungeon_names.emit(self.weenie_folders())

    def _names_ready(self, names):
        self.folder_names = names
        both = dict(getattr(self.lookups, "weenie_names", {}) or {})
        both.update(names)
        self._set_names(both)

    def _set_names(self, names):
        """The three weenie lists (the Weenies tab, the picker by Place, the Relative placement
        page's) given the same rows, sorted once."""
        rows = name_rows(names)
        for model in (self.name_model, self.picker.model) + ((self.alone.name_model,) if self.alone is not None
                                                              else ()):
            model.set_names(names, rows)

    def _name_picked(self, current, _previous=None):
        self.set_to_place(current.data(Qt.UserRole) if current.isValid() else None)

    def _name_chosen(self, index):
        """A row of the Weenies tab was clicked or entered: it is the weenie to place,
        and Place goes down at once, so the next click on the map places it - or the
        status line says why it cannot."""
        wcid = index.data(Qt.UserRole) if index.isValid() else None
        if wcid is None:
            return
        if self._hold_weenie(wcid):
            return
        self.set_to_place(wcid)
        self._arm_place()

    def _hold_weenie(self, wcid):
        """A weenie chosen while the generator is still to be chosen or stood: kept for
        after, never placed now. True when held."""
        if self.way_waiting:
            self.say(self._choose_first())
            return True
        if self.link_pending:
            self.place_after_link = wcid     # placed once the linkable generator stands
        elif self.spot_button.isChecked():
            self.set_to_place(wcid)          # the click after the stand places it
        else:
            return False
        self.say(STAND_FIRST + f"; {self.name_of(wcid) or wcid} is placed after")
        self._show_how()
        return True
