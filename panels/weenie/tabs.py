"""The tabs: filled from the weenie, a value edited, a property added or removed,
the SQL tab's typing taken, the Look tab followed, the icon rows' pictures and the
composer, "Edit appearance".

A part of `WeeniePanel` (its methods, unchanged), split out of `view.py` with no
change in behaviour (`view.py`'s docstring says how the panel works).
"""
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QTableWidgetItem, QWidget

from core.propmeta import PROPERTY_OWNERS
from core.search import resolve_combo
from core.weenie.comments import property_comment
from core.weenie import deathwords
from core.weenie.csfmt import enum_get_name
from core.weenie.identity import trim_name
from core.dat import iconlayers
from core.dat.modelnames import COVERS
from core.weenie.model import TABLE_ORDER
from core.weenie.sqlread import say_place
from core.iconpics import ICON_TYPES

from .rowtab import HANDLED as ROW_TABLES
from .sqltab import FROM_WEENIE
from .common import (CLOTHING_BASE, DID_TABLE, EDIT_ICON, EDIT_LOOK, ROW_BUTTON_GAP, STRING_TABLE,
                     _as_number, _coerce, _name, _show_value, default_for)


# the tooltip of a data id's value: plain words, the number is shown as the file writes it
DID_TIP = ("A data id: the number of an item in the client's data file. Its top byte says the "
           "kind: 0x02 is a Setup (a model's parts), 0x01 a model.")


class Tabs:
    def _describe(self, table, ty, v):
        owner = PROPERTY_OWNERS[table]
        if table == DID_TABLE and enum_get_name(owner, ty) == "DeathTreasureType":
            # what that treasure type rolls, in words (core/weenie/deathwords.py). Only
            # what the row shows: the comment the writer puts in the file is its own.
            return deathwords.sentence(v)
        try:
            d = property_comment(owner, ty, v, self.lookups)
        except Exception:
            d = None
        if not isinstance(d, str):
            d = enum_get_name(owner, ty) or ""
        return d

    def _tip_sentence(self, table, row, ty, text):
        """A DeathTreasureType row's sentence as the tooltip of its value and its
        description, where a narrow column may cut it short."""
        if table != DID_TABLE or enum_get_name(PROPERTY_OWNERS[table], ty) != "DeathTreasureType":
            return
        for col in (1, 2):
            item = self.tables[table].item(row, col)
            if item is not None:
                item.setToolTip(text)

    def appearance(self):
        """What the Appearance editor needs to show the open weenie as ACE draws it:
        its Setup (DID 1), PaletteBase (DID 6), ClothingBase (DID 7),
        PhysicsEffectTable (DID 22, "effects", the table the editor plays effect
        kinds from), PaletteTemplate (int 3) and Shade (float 12) - an object is dressed in
        its own ClothingBase where that has a look for its Setup
        (WorldObject_Networking.cs:906-976) - and "worn": whether it is
        something ACE dresses a body with, by its ValidLocations (int 9;
        Creature_Networking.cs:157). None if it has neither a Setup nor a
        ClothingBase."""
        if self.weenie is None:
            return None

        def value(table, ty):     # a row being edited may not have its value yet
            return next((r.get("value") for r in self.weenie.rows(table) if r.get("type") == ty), None)
        cloth, setup = value("weenie_properties_d_i_d", 7), value("weenie_properties_d_i_d", 1)
        if not cloth and not setup:
            return None
        return {"cloth": cloth or 0, "setup": setup or 0,
                "base": value("weenie_properties_d_i_d", 6) or 0,
                "template": value("weenie_properties_int", 3),
                "shade": value("weenie_properties_float", 12),
                "worn": bool((value("weenie_properties_int", 9) or 0) & COVERS),
                "effects": value("weenie_properties_d_i_d", 22) or 0,
                "wcid": self.weenie.class_id,
                "name": f"{self.weenie.class_id} {self.weenie.name}".strip()}

    def open_wcid(self):
        """The WCID of the weenie open here, or None: what a look sent back
        from the Appearance editor is for."""
        return self.weenie.class_id if self.weenie is not None else None

    def weenie_state(self):
        """What is open here, for a panel about to put a look on it (the handoff's
        `fetch_weenie_state`): None with nothing open, else {"wcid", "name",
        "read_only", "whose", "effects"} ("effects": its PhysicsEffectTable, DID 22,
        as it stands now, or 0) - read-only while one of ACE's own, a PCAP weenie or a
        template is open as such (`stock`), which `apply_look` refuses."""
        if self.weenie is None:
            return None
        name = f"{self.weenie.class_id} {self.weenie.name or ''}".strip()
        table = next((r.get("value") for r in self.weenie.rows("weenie_properties_d_i_d")
                      if r.get("type") == 22), 0) or 0
        if self.stock is not None:
            return {"wcid": self.weenie.class_id, "name": name, "read_only": True, "whose": self._whose(),
                    "effects": table}
        return {"wcid": self.weenie.class_id, "name": name, "read_only": False, "whose": "", "effects": table}

    def edit_appearance(self):
        req = self.appearance()
        if req is None:
            said = "This weenie has neither a Setup (DID 1) nor a ClothingBase (DID 7) to show"
        elif self.handoff is None:
            said = "No Appearance editor to show it in"
        else:
            said = self.handoff.send_wear(req)
        self.status.setText(said)
        return said

    def _fill_tabs(self):
        """Every tab from the open weenie but Emotes.

        The Emotes tab is written by `scripttab.reset()` when a weenie opens or a
        draft comes back, and by nothing else: no other edit here touches the
        emotes, and its checks read only the script (`ScriptTab.recheck`).
        Writing a script and reading it back is most of what opening a large
        weenie costs - Vincadi's 2,266 lines - so it is done once per open, and
        not again on every property added, renamed or removed.
        """
        self.on_body.setEnabled(self.appearance() is not None)
        self.edit_icon.setEnabled(self.weenie is not None and self.handoff is not None)
        self._follow_look()
        self._loading = True
        try:
            for table, t in self.tables.items():
                rows = self.rows_for(table)
                t.setRowCount(len(rows))
                for i, r in enumerate(rows):
                    ty, v = r.get("type"), r.get("value")
                    t.setItem(i, 0, QTableWidgetItem(str(ty)))
                    t.setItem(i, 1, QTableWidgetItem(_show_value(table, ty, v)))
                    if table == DID_TABLE and isinstance(v, int) and not isinstance(v, bool):
                        t.item(i, 1).setToolTip(DID_TIP)
                    self._show_picture(table, i, ty, v)
                    nm = QTableWidgetItem(self._describe(table, ty, v))
                    nm.setFlags(nm.flags() & ~Qt.ItemIsEditable)
                    t.setItem(i, 2, nm)
                    self._tip_sentence(table, i, ty, nm.text())
            extra = [] if self.weenie is None else [(tb, len(self.weenie.rows(tb))) for tb in TABLE_ORDER
                     if tb not in self.tables
                     and tb not in ("weenie_properties_generator",
                                    "weenie_properties_emote")
                     and tb not in ROW_TABLES
                     and self.weenie.rows(tb)]
            self.other.setRowCount(len(extra))
            for i, (tb, n) in enumerate(extra):
                self.other.setItem(i, 0, QTableWidgetItem(tb))
                self.other.setItem(i, 1, QTableWidgetItem(str(n)))
        finally:
            self._loading = False
        self._place_composer_button()
        self.gentab.refresh()
        for tab in self.rowtabs.values():
            tab.refresh()

    # ---- editing -------------------------------------------------------------
    def _edited(self, item):
        if self._loading or self.weenie is None:
            return
        table = next((tb for tb, t in self.tables.items()
                      if t is item.tableWidget()), None)
        if table is None:
            return
        rows = self.rows_for(table)
        if item.row() >= len(rows):
            return
        r = rows[item.row()]
        if item.column() == 1:
            typed = item.text()
            if table == STRING_TABLE and r.get("type") == 1:    # the Name: no padding
                typed = trim_name(typed)
            r["value"] = _coerce(typed, r.get("value"), table)
        elif item.column() == 0:
            new = _as_number(item.text())
            if isinstance(new, int):
                r["type"] = new
        self._refresh_row(table, item.row())
        self._touch()

    def _refresh_row(self, table, row):
        t = self.tables[table]
        rows = self.rows_for(table)
        if row >= len(rows):
            return
        r = rows[row]
        self._loading = True
        try:
            t.item(row, 1).setText(
                _show_value(table, r.get("type"), r.get("value")))
            t.item(row, 2).setText(self._describe(table, r.get("type"), r.get("value")))
            self._tip_sentence(table, row, r.get("type"), t.item(row, 2).text())
            self._show_picture(table, row, r.get("type"), r.get("value"))
        finally:
            self._loading = False
        if table == DID_TABLE:
            self._place_composer_button()

    def refresh_emotes(self):
        """Note that the emote sets were replaced wholesale.

        Deliberately does not re-render the script: the text just applied is the
        author's, and replacing it with the canonical rendering would throw away
        their layout the moment they pressed the button.
        """
        pass    # the Other tables list does not count emotes

    def _touch(self):
        if self._refused():
            return
        self.dirty = True
        self.save.setEnabled(True)
        self._reload_said()
        self.status.setText("Edited - not saved")
        if self.drafts is not None:
            self._draft_timer.start()
        self._follow_look()
        if not self._sql_applying:
            self.sqltab.changed_elsewhere()     # its text is written again when next looked at

    # ---- the SQL tab's typing (sqltab.py) -------------------------------------
    def sql_applied(self, weenie):
        """The SQL tab's text read as a weenie: it is the open weenie now, and
        every other tab is filled from it. The file's line ends are kept."""
        if self.weenie is None or self.stock is not None:
            return False
        made = self._prepared[1] if self._prepared is not None and self._prepared[0] is weenie else None
        weenie.newline = self.weenie.newline
        self.weenie = weenie
        self._sql_applying = True
        try:
            self._sync_header()
            self._fill_identity()
            self._fill_tabs()
            self.scripttab.reset(made)
            self._touch()
        finally:
            self._sql_applying = False
        return True

    def sql_unread(self):
        """Text typed on the SQL tab does not read: it is on no weenie, but it is
        work, so leaving asks about it and Save says why it will not write."""
        self.dirty = True
        self.save.setEnabled(True)
        self._reload_said()

    def _sql_blocks(self):
        """True, and said, while the SQL tab holds text that does not read: Save
        would otherwise write the weenie without it and seem to have saved it."""
        why = self.sqltab.flush()
        if why is None:
            return False
        where = say_place(None, getattr(why, "line", None), getattr(why, "col", None))
        where = f" ({where[:-2]})" if where else ""
        self.status.setText(f"Not saved: the SQL tab's text does not read as a weenie{where}. "
                            f"Fix it there, or press \"{FROM_WEENIE}\" on that tab to drop what was typed")
        return True

    def _follow_look(self):
        """The Look tab follows the weenie: its Setup, ClothingBase,
        PaletteTemplate, Shade, PaletteBase and DefaultScale (float 39), as
        edited - the view itself waits for the edits to stop and redraws only
        when one of those changed (core/look3d.py)."""
        look = self.appearance()
        if look is None and self.weenie is not None:
            look = {}                 # open, with nothing to draw: the view says so
        elif look is not None:
            look["scale"] = next((r.get("value") for r in self.weenie.rows("weenie_properties_float")
                                  if r.get("type") == 39), None)
        self.look_to_models.setEnabled(bool(look))
        self.look.set_look(look)

    def add_property(self, table):
        """Add the property chosen in that tab's dropdown."""
        if self.weenie is None:
            self.status.setText("Open a weenie first")
            return False
        box = self.adders[table]
        ty, note = resolve_combo(box, _as_number)
        if not isinstance(ty, int):
            self.status.setText(note or "Pick a property to add")
            return False
        rows = self.weenie.tables.setdefault(table, [])
        if any(r.get("type") == ty for r in rows):
            self.status.setText(f"{_name(table, ty)} is already set")
            return False
        rows.append({"object_Id": self.weenie.class_id, "type": ty,
                     "value": default_for(table)})
        rows.sort(key=lambda r: r.get("type", 0))
        self._fill_tabs()
        self._touch()
        new_row = next(i for i, r in enumerate(rows) if r.get("type") == ty)
        self.tables[table].selectRow(new_row)
        self.status.setText(f"Added {_name(table, ty)} - not saved")
        return True

    # ---- the icon rows' pictures, and the composer ----------------------------
    def _show_picture(self, table, row, ty, value):
        """An icon row's picture beside its value: there now, or asked for."""
        if table != DID_TABLE or ty not in ICON_TYPES:
            return
        item = self.tables[table].item(row, 1)
        if item is None:
            return
        icon = self.pictures.icon(value) if isinstance(value, int) and value > 0 else None
        item.setIcon(icon if icon is not None else QIcon())
        item.setToolTip(self.pictures.tooltip(value) if icon is None and isinstance(value, int) else "")

    def _picture_arrived(self, oid):
        if self.weenie is None:
            return
        rows = self.rows_for(DID_TABLE)
        self._loading = True
        try:
            for i, r in enumerate(rows):
                if r.get("type") in ICON_TYPES and r.get("value") == oid:
                    self._show_picture(DID_TABLE, i, r.get("type"), oid)
        finally:
            self._loading = False

    def _place_composer_button(self):
        """The Icon composer button, on the Icon (DID 8) row beside its picture,
        and on no other: placed again whenever that table is filled or a row
        of it changes. The cell's own text shows through on the left."""
        t = self.tables[DID_TABLE]
        for i in range(t.rowCount()):
            if t.cellWidget(i, 2) is not None:
                t.removeCellWidget(i, 2)
        self.to_composer = None
        self._place_models_button()
        at = next((i for i, r in enumerate(self.rows_for(DID_TABLE))
                   if r.get("type") == ICON_TYPES[0] and r.get("value")), None)
        if at is None:
            return
        b = QPushButton(EDIT_ICON)
        b.setToolTip("Open the Icon Editor with this weenie's icon layers in it")
        b.clicked.connect(lambda _c=False: self.open_composer())
        t.setCellWidget(at, 2, self._beside_text(t, at, b))
        self.to_composer = b

    @staticmethod
    def _beside_text(table, row, button):
        """A row's button, in the cell of its description (column 2): straight after
        the words, not across the table from them."""
        item = table.item(row, 2)
        words = table.fontMetrics().horizontalAdvance(item.text() if item is not None else "")
        holder = QWidget()
        h = QHBoxLayout(holder)
        h.setContentsMargins(words + ROW_BUTTON_GAP, 0, 4, 0)
        h.addWidget(button)
        h.addStretch(1)
        return holder

    def _place_models_button(self):
        """"Open in the Appearance editor" on the ClothingBase (DID 7) row, while it has a
        value: the look in the Appearance editor, as "Edit appearance" opens it
        (the handoff's wear exchange). Its cell was cleared with the others."""
        self.cloth_to_models = None
        t = self.tables[DID_TABLE]
        row = next((i for i, r in enumerate(self.rows_for(DID_TABLE))
                   if r.get("type") == CLOTHING_BASE and r.get("value")), None)
        if row is None:
            return
        b = QPushButton(EDIT_LOOK)
        b.setToolTip("Show this ClothingBase as this weenie wears it in the Appearance editor")
        b.clicked.connect(lambda _c=False: self.edit_appearance())
        t.setCellWidget(row, 2, self._beside_text(t, row, b))
        self.cloth_to_models = b

    def open_composer(self):
        """The icon viewer's composer, with this weenie's layers in it."""
        said = self.handoff.send_compose() if self.handoff is not None else \
            "This window has no icon viewer to open"
        self.status.setText(said)
        return said

    def icon_layers(self):
        """The open weenie's icon layers, {layer key: value}, for the icon
        viewer's composer - or a sentence saying why there are none."""
        if self.weenie is None:
            return "Open a weenie first"
        return {layer.key: self.weenie.props(layer.table)[layer.type]
                for layer in iconlayers.LAYERS
                if self.weenie.props(layer.table).get(layer.type)}

    def apply_icon_layers(self, chosen):
        """Put the composer's layers on the open weenie. Says what it did.

        Only the layers chosen are written; one the composer left empty is not
        taken off the weenie, but is named, so the result in game is no
        surprise. Not saved - the same as any other edit here.
        """
        if self._open_job is not None:
            return self._reading_said()
        if self.weenie is None:
            self.status.setText("Open a weenie first")
            return "Open a weenie first"
        if self.stock is not None:
            return self._read_only_said()
        done = []
        for table, ty, value in iconlayers.rows(chosen):
            rows = self.weenie.tables.setdefault(table, [])
            row = next((r for r in rows if r.get("type") == ty), None)
            if row is None:
                rows.append({"object_Id": self.weenie.class_id, "type": ty,
                             "value": value})
                rows.sort(key=lambda r: r.get("type", 0))
            elif row.get("value") == value:
                continue
            else:
                row["value"] = value
            done.append(next(l.title for l in iconlayers.LAYERS
                             if l.table == table and l.type == ty))
        kept, empty = [], []
        for layer in iconlayers.LAYERS:
            if chosen.get(layer.key):
                continue
            if self.weenie.props(layer.table).get(layer.type):
                kept.append(layer.title)
            else:
                empty.append(layer.title)
        who = f"{self.weenie.class_id} {self.weenie.name}".strip()
        if done:
            self._fill_tabs()
            self._touch()
            words = (f"{', '.join(done[:-1])} and {done[-1]}" if len(done) > 1 else done[0])
            said = (f"{words} set on {who}. Not saved yet: File \u25b8 Save weenie, on the "
                    f"Weenies panel.")
        else:
            said = f"{who} already has those layers."
        if kept:
            said += f" Left as they were: {', '.join(kept)}."
        if empty:
            said += f" Left empty: {', '.join(empty)}."
        self.status.setText(said)
        return said

    def _set_property(self, table, ty, value, weenie=None):
        """One property of a weenie - the open one, unless another is given -
        set to a value, its row added when the weenie has none. Returns whether
        anything changed."""
        weenie = weenie or self.weenie
        held = weenie.tables.setdefault(table, [])
        have = next((r for r in held if r.get("type") == ty), None)
        if have is not None and have.get("value") == value:
            return False
        if have is not None:
            have["value"] = value
        else:
            held.append({"object_Id": weenie.class_id, "type": ty, "value": value})
            held.sort(key=lambda r: r.get("type", 0))
        return True

    def remove_selected(self, table):
        if self.weenie is None:
            return False
        t = self.tables[table]
        picked = sorted({i.row() for i in t.selectedItems()}, reverse=True)
        if not picked:
            self.status.setText("Select a row to remove")
            return False
        rows = self.rows_for(table)
        for r in picked:
            if r < len(rows):
                rows.pop(r)
        self._fill_tabs()
        self._touch()
        self.status.setText(f"Removed {len(picked)} row(s) - not saved")
        return True
