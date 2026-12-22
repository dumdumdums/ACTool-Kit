"""The tabs: filled from the weenie, a value edited, a property added or removed,
the SQL tab's typing taken, the Look tab followed, and the
composer, "Edit appearance".

A part of `WeeniePanel` (its methods, unchanged), split out of `view.py` with no
change in behaviour (`view.py`'s docstring says how the panel works).
"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QTableWidgetItem

from core.counting import counted
from core import choices, propcheck
from core.handoff import NO_ICONS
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

from .rowtab import HANDLED as ROW_TABLES
from .sqltab import FROM_WEENIE
from .common import (DID_TABLE, STRING_TABLE, commit_open,
                     _as_number, _name, _show_value, default_for)


# the tooltip of a data id's value: plain words, the number is shown as the file writes it
DID_TIP = ("A data id: the number of an item in the client's data file. Its top byte says the "
           "kind: 0x02 is a Setup (a model's parts), 0x01 a model.")


def treasure_line(text):
    """One line for a treasure breakdown: "WieldedTreasureType - 2 sets, 3 items". The
    sets are its "# Set: N" lines and the items its "N% chance of <item>" lines, as the
    breakdown already lists them (the "chance of nothing" lines are not items)."""
    lines = [ln.strip() for ln in text.split("\n")]
    sets = sum(1 for ln in lines if ln.startswith("# Set:"))
    items = sum(1 for ln in lines if "% chance of " in ln
                and "% chance of nothing from this" not in ln)
    return (f"{lines[0]} {sets} {'set' if sets == 1 else 'sets'}, "
            f"{items} {'item' if items == 1 else 'items'}")


def treasure_tip(text):
    """The whole breakdown for the tooltip: the 35-space indent of each line taken
    off, the shape kept."""
    lines = [ln.rstrip() for ln in text.split("\n")]
    rest = [ln for ln in lines[1:] if ln]
    pad = min((len(ln) - len(ln.lstrip()) for ln in rest), default=0)
    return "\n".join([lines[0].rstrip()] + [ln[pad:] for ln in rest])


class Tabs:
    # what "Add to weenie" (the Icon Editor's) says it did; a weenie tab says it its own way
    ICON_SET_WORDS = "{words} set on {who}. Not saved yet: File \u25b8 Save weenie, on the weenie's tab."

    def _describe(self, table, ty, v):
        return self._describe_pair(table, ty, v)[0]

    def _describe_pair(self, table, ty, v):
        """(the Description cell's one line, the whole text for its tooltip or None).
        A text of several lines (ACE's breakdown of a Wielded, Inventory or Shop
        treasure table, core/weenie/treasure.py) does not fit a Data ID row, which is
        36 px high: the cell says how many sets and items it holds, the tooltip has it
        whole, indent taken off. The writer's comment in the file is its own and
        unchanged."""
        d = self._describe_text(table, ty, v)
        if "\n" not in d:
            return d, None
        return treasure_line(d), treasure_tip(d)

    def _describe_text(self, table, ty, v):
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
        return choices.own_words(owner, ty, v, d, enum_get_name(owner, ty) or "")

    def redescribe(self):
        """Say the Description of every row of the fifteen properties again, after the window
        of choices closed: a value of his own may have been added or removed there. Only the
        cell's words; nothing in the weenie changes."""
        if self.weenie is None:
            return
        self._loading = True
        try:
            for table, t in self.tables.items():
                owner = PROPERTY_OWNERS.get(table)
                for i, r in enumerate(self.rows_for(table)):
                    item = t.item(i, 2)
                    if item is None or choices.spec_for(owner, r.get("type")) is None:
                        continue
                    shown, tip = self._describe_pair(table, r.get("type"), r.get("value"))
                    item.setText(shown)
                    self._tip_sentence(table, i, r.get("type"), shown, tip)
        finally:
            self._loading = False

    def _tip_sentence(self, table, row, ty, text, tip=None):
        """A DeathTreasureType row's sentence as the tooltip of its value and its
        description, where a narrow column may cut it short; or `tip`, the whole of a
        description that was cut to one line (`_describe_pair`)."""
        if tip is not None:
            text = tip
        elif table != DID_TABLE or enum_get_name(PROPERTY_OWNERS[table], ty) != "DeathTreasureType":
            return
        for col in (1, 2):
            item = self.tables[table].item(row, col)
            if item is not None:
                item.setToolTip(text)

    def appearance(self):
        """What the Appearance editor needs to show the open weenie as ACE draws it:
        its Setup (DID 1), PaletteBase (DID 6), ClothingBase (DID 7),
        PhysicsEffectTable (DID 22, "effects", the table the editor plays effect
        kinds from), PaletteTemplate (int 3), Shade (float 12), Translucency (float 76,
        None when unset: the Appearance editor draws and edits it) - an object is dressed in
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
                "translucency": value("weenie_properties_float", 76),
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

    def value_of(self, table, ty):
        """What the open weenie holds for one property (the value in its `table` row of type `ty`), or 0:
        "Use on the open weenie" says which weenies already point at a table (`core.usewindow`)."""
        if self.weenie is None:
            return 0
        return next((r.get("value") for r in self.weenie.rows(table) if r.get("type") == ty), 0) or 0

    def claim_round_trip(self):
        """The Appearance editor's Save comes back to the
        weenie tab (`weenietab.py`) whose Edit appearance or Edit Icon was pressed last."""
        h = self.handoff
        if h is None:
            return False
        h.accept_look(self.apply_look)
        h.provide_weenie(self.open_wcid)
        h.provide_weenie_state(self.weenie_state)
        h.provide_weenie_file(self.open_path)      # its file follows the same weenie (step 14)
        return True

    def edit_appearance(self):
        self.claim_round_trip()
        req = self.appearance()
        if req is None:
            said = "This weenie has neither a Setup (DID 1) nor a ClothingBase (DID 7) to show"
        elif self.handoff is None:
            said = "No Appearance editor to show it in"
        else:
            if getattr(self, "tab_id", None):     # a weenie tab: the Appearance editor's tab goes back to it
                req["tab"] = self.tab_id
            if self.path:                         # and its Save opens it again, closed since, as
                req["path"] = self.path           # a tab: the whole panel's too (step 14)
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
                    shown, tip = self._describe_pair(table, ty, v)
                    nm = QTableWidgetItem(shown)
                    nm.setFlags(nm.flags() & ~Qt.ItemIsEditable)
                    t.setItem(i, 2, nm)
                    self._tip_sentence(table, i, ty, nm.text(), tip)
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
            got, refused, warned = propcheck.check_value(table, r.get("type"), typed)
        elif item.column() == 0:
            others = [o.get("type") for i, o in enumerate(rows) if i != item.row()]
            got, refused, warned = propcheck.check_type(table, item.text(), others)
        else:
            return
        if refused:
            # not kept: the cell goes back to what is stored, and says why (a tester's
            # note 20: text typed in the Type column stayed on screen though nothing was
            # kept, and a bad value was put back with no word)
            self._refresh_row(table, item.row())
            self.status.setText(f"Not changed: {refused}")
            return
        if got == r.get("type" if item.column() == 0 else "value"):
            self._refresh_row(table, item.row())
            if warned:
                self.status.setText(warned)
            return
        r["type" if item.column() == 0 else "value"] = got
        self._refresh_row(table, item.row())
        self._touch()
        if warned:
            self.status.setText(warned)

    def _refresh_row(self, table, row):
        t = self.tables[table]
        rows = self.rows_for(table)
        if row >= len(rows):
            return
        r = rows[row]
        self._loading = True
        try:
            t.item(row, 0).setText(str(r.get("type")))
            t.item(row, 1).setText(
                _show_value(table, r.get("type"), r.get("value")))
            shown, tip = self._describe_pair(table, r.get("type"), r.get("value"))
            t.item(row, 2).setText(shown)
            self._tip_sentence(table, row, r.get("type"), shown, tip)
        finally:
            self._loading = False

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
        commit_open(*self.tables.values())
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

    # ---- the composer ---------------------------------------------------------
    def open_composer(self):
        """Edit Icon with no Icon Editor lent to the tab (`weenietab.py` shows its heading when there is
        one): NO_ICONS - the whole Icon Editor is gone (step 14)."""
        self.claim_round_trip()
        said = NO_ICONS
        self.status.setText(said)
        return said

    def icon_layers(self):
        """The open weenie's icon layers, {layer key: value}, for the icon
        viewer's composer - or a sentence saying why there are none."""
        if self.weenie is None:
            return "Open a weenie first"
        got = {layer.key: self.weenie.props(layer.table)[layer.type]
               for layer in iconlayers.LAYERS
               if self.weenie.props(layer.table).get(layer.type)}
        # its ItemType (int 1), so the composer draws the type's background where the
        # weenie has no underlay; not a layer, and never written back
        kind = self.weenie.props("weenie_properties_int").get(1)
        if kind:
            got["item_type"] = kind
        return got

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
            said = self.ICON_SET_WORDS.format(words=words, who=who)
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
        commit_open(*self.tables.values())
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
        self.status.setText(f"Removed {counted(len(picked), 'row')} - not saved")
        return True
