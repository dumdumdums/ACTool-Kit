"""The NPC Builder's "Saved looks", with Roll under the 3D view. What a look holds, where it is kept and
how it is put back is core/npclooks.py's.

On screen: a row "Saved looks", a drop-down of the names and "Save
look…" (a button beside the list, not File's: saving a look writes no NPC file). Picking a
name in the drop-down puts that look back (a click, as the Creator's Load); a right click
on the drop-down offers "Put back", "Rename…" and "Delete…" for the name it shows. Save
look… asks a name; a name already kept, letter case aside, asks before it is replaced.
Delete asks first. A line under the row says what was done, what could not be put back,
or that the file is damaged and left alone.

Putting a look back is one step for "Undo roll" (Edit ▸ Undo roll, Ctrl+Z): the state it
keeps is the roll's own (roll.py's `look_state`, which now holds the race and sex too), so
Undo puts back the look that was there, race and all, and is greyed again by any change
after, as after a roll. A look of another race picks that race as a click on it would
(its stats list filled again, the class name typed let go) - the name stays. The look's
clothes replace those worn (a look saved before clothes were held leaves them as they are);
a worn item Base ACE lacks is left out and named, and a split that cannot be with the
clothes is left out and said.

This is a mixin of the panel (view.NpcBuilder), as roll.py is.
"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QInputDialog, QLabel, QMenu, QMessageBox, QPushButton, QWidget

from core import npclooks
from core.roomy import Flow, loose, narrow

SAVE_LOOK = "Save look…"
NONE_YET = "(none saved yet)"
# a look is put back as saved, with no question (GK1, Nov 28): both, if it holds both
LOOK_BOTH = " It holds split colours and clothes: kept as saved, but in game the clothes hide the split."
ASK_NAME = "A name for this look:"
SAVE_TIP = ("Keep everything the Look tab picks under a name, to put back later: race, sex, body, head, face, "
            "colours, split colours, plating, size and the clothes worn. Not the name, stats or what it does.")


class SavedLooks:
    def _looks_state(self):
        self.looks = npclooks.Store()
        # the questions (a test puts its own answers here)
        self.ask_look_name = lambda title, text: (lambda got: got[0] if got[1] else None)(
            QInputDialog.getText(self, title, ASK_NAME, text=text))
        self.ask_look_yes = lambda title, text: QMessageBox.question(
            self, title, text, QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes
        self._look_undo_name = None    # the look the Undo state was kept for, when it was a look put back

    def _looks_row(self, box, lay):
        """The row inside the Roll block's frame: "Saved looks", the drop-down, Save look…,
        and its line."""
        row = QWidget(box)
        f = Flow(row, gap=6)
        f.addWidget(QLabel("<b>Saved looks</b>", row))
        self.looks_list = narrow(QComboBox(row), 10)
        self.looks_list.setToolTip("Pick a saved look to put it back. Right click for Put back, Rename… and "
                                   "Delete….")
        self.looks_list.activated.connect(self._look_picked)
        self.looks_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.looks_list.customContextMenuRequested.connect(
            lambda pos: self.looks_menu().exec(self.looks_list.mapToGlobal(pos)))
        f.add_shrinking(self.looks_list)
        self.save_look_btn = QPushButton(SAVE_LOOK, row)
        self.save_look_btn.setToolTip(SAVE_TIP)
        self.save_look_btn.clicked.connect(lambda _c=False: self.save_look())
        f.addWidget(self.save_look_btn)
        lay.addWidget(row)
        self.looks_said = loose(QLabel("", box))
        self.looks_said.setWordWrap(True)
        self.looks_said.hide()
        lay.addWidget(self.looks_said)
        self._looks_fill()
        if self.looks.damaged:
            self._looks_say(self.looks.damaged)

    def _looks_say(self, line):
        self.looks_said.setText(line)
        self.looks_said.setToolTip(line)
        self.looks_said.setVisible(bool(line))

    def _looks_fill(self, shown=None):
        """The drop-down's names, `shown` (or the one it showed) shown."""
        shown = shown if shown is not None else self.looks_list.currentData()
        was, self.filling = self.filling, True
        try:
            self.looks_list.clear()
            names = self.looks.names()
            if not names:
                self.looks_list.addItem(NONE_YET, None)
            for n in names:
                self.looks_list.addItem(n, n)
            k = self.looks_list.findData(shown) if shown else -1
            self.looks_list.setCurrentIndex(max(k, 0))
        finally:
            self.filling = was
        self._looks_refresh()

    def _looks_refresh(self):
        ready = self.face is not None and self.cat is not None and self.editing is None
        self.looks_list.setEnabled(ready and bool(self.looks.looks))
        self.save_look_btn.setEnabled(ready and not self.looks.damaged)
        self.save_look_btn.setToolTip(self.looks.damaged or SAVE_TIP)

    def _look_picked(self, k):
        if self.filling:
            return
        name = self.looks_list.itemData(k)
        if name:
            self.put_back_look(name)

    def looks_menu(self):
        """The right click's menu, for the name the drop-down shows."""
        menu = QMenu(self.looks_list)
        name = self.looks_list.currentData()
        on = bool(name) and self.looks_list.isEnabled()
        for words, slot in (("Put back", self.put_back_look), ("Rename…", self.rename_look),
                            ("Delete…", self.delete_look)):
            a = menu.addAction(f"{words} “{name}”" if name else words)
            a.setEnabled(on and (words == "Put back" or not self.looks.damaged))
            a.triggered.connect(lambda _c=False, slot=slot, name=name: slot(name))
        return menu

    # ---- saving, renaming, deleting ---------------------------------------------------
    def save_look(self):
        if self.face is None or self.race is None or self.editing is not None or self.looks.damaged:
            return False
        name = npclooks.clean(self.ask_look_name("Save look", self.looks_list.currentData() or ""))
        if not name:
            return False
        old = self.looks.find(name)
        if old is not None and not self.ask_look_yes(
                "Save look", f"A look named “{old}” is kept already. Replace it with this one?"):
            self._looks_say(f"Not saved: “{old}” is kept as it was.")
            return False
        look = npclooks.capture(self.race["id"], self.sex["id"], self.face, self.plate, self.split, self.split_shade,
                                self.clothes.rows)
        try:
            self.looks.put(name, look)
        except (OSError, ValueError) as e:
            self._looks_say(f"Not saved: {e}")
            return False
        self._looks_fill(name)
        self._looks_say(f"Saved this look as “{name}”." if old is None else
                        f"Saved this look as “{name}”, in place of the one kept before.")
        return True

    def rename_look(self, name):
        if name not in self.looks.looks or self.looks.damaged:
            return False
        new = npclooks.clean(self.ask_look_name("Rename look", name))
        if not new or new == name:
            return False
        other = self.looks.find(new)
        if other is not None and other != name and not self.ask_look_yes(
                "Rename look", f"A look named “{other}” is kept already. Replace it with “{name}”?"):
            return False
        try:
            self.looks.rename(name, new)
        except (OSError, ValueError) as e:
            self._looks_say(f"Not renamed: {e}")
            return False
        self._looks_fill(new)
        self._looks_say(f"Renamed “{name}” to “{new}”.")
        return True

    def delete_look(self, name):
        if name not in self.looks.looks or self.looks.damaged:
            return False
        if not self.ask_look_yes("Delete look", f"Delete the saved look “{name}”? It cannot be put back "
                                 "afterwards."):
            return False
        try:
            self.looks.delete(name)
        except (OSError, ValueError) as e:
            self._looks_say(f"Not deleted: {e}")
            return False
        self._looks_fill("")
        self._looks_say(f"Deleted “{name}”.")
        return True

    # ---- putting one back --------------------------------------------------------------
    def put_back_look(self, name):
        """The look kept under `name` put on, as far as the dat open allows: one step for
        Undo roll. Returns whether anything was put back."""
        look = self.looks.looks.get(name)
        if look is None or self.cat is None or self.face is None or self.editing is not None:
            return False
        got, missed = npclooks.restore(look, self.cat, names=self.names, palettes=self.palette_ids,
                                       textures=self.texture_ids,
                                       wearables=None if self.clothes.items is None else set(self.clothes.items))
        if got is None:
            self._looks_say(f"“{name}” not put back: {missed[0]}")
            return False
        before = self.look_state()
        self._roll_undo = self._roll_after = None
        self._roll_say("")
        self._put_state(dict(got, worn=self.clothes.rows if got["worn"] is None else got["worn"],
                             split_picked={p: len(v) - 1 for p, v in got["split"].items()},
                             split_shade=got["shade"]))
        self._refresh_all()           # one refresh: one look for the view, one step of unsaved work
        self._roll_undo, self._roll_after = before, self.look_state()
        self._look_undo_name = name
        self._roll_refresh()
        self._looks_fill(name)
        line = f"Put back “{name}”."
        if missed:
            line += " Not as saved, as the dat open lacks it: " + "; ".join(missed) + "."
        if self.split and self.wears():
            line += LOOK_BOTH
        self._looks_say(line)
        return True
