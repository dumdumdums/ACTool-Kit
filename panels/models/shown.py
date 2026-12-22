"""The base and the donor shown in the Appearance editor: a Setup or model asked
for and its Scene shown, the pose and high-res toggle, the parts listed and
picked, a model swapped onto a part, and a donor's part taken.
A mixin of `ModelsPanel` (view.py), moved from it as it was.

**Swaps by hand and the body**: a swap made by hand stays when another body is picked; only another item drops
them. They are kept as made on one body (`swaps_on`, the body shown when the last was
made) and every other body is drawn as Save writes it for that body - the worker puts
them through `tailor.every_body`, the rule Save uses, with "This body only" (core.dat.scenes,
`Builder.carried`). A line under the parts (`body_note`) says when the body shown does not
get one of them, and what it wears there instead.

**A worn item as the donor**: a weenie's Setup is its model on the
ground, shared by many (every Tattoo's is 0x020000D1). A weenie row whose ClothingBase
dresses a body is shown worn instead, on the base's body when it has a look for it, else the
first it fits, the parts it puts on marked; its ground Setup is under "All Setups (by id)".
The donor shown is dropped the moment another is asked for, so nothing is taken from one
no longer shown, and one that cannot be drawn says so and offers no parts.

**A player for size**: "Show a player for size" over the view stands the human
male player body (`PLAYER_SETUP`, Base ACE's 1 Clay's Setup) beside the model, drawn by the view
(core.view3d `set_beside`: to its side, on the same ground, facing the same way, the camera taking
both in). Its Scene is built on the worker as any Setup's, bare and in its rest pose, once per dat
(`show_player`), and kept; ticking it again only hands the view what is kept. It is a reference only:
nothing of it is in the swaps, a template, a ClothingBase, a weenie or the unsaved look, and it is
never picked. With no dat, or a dat without that Setup, the box is greyed and its tip says why.

**Translucency**: the box
"Translucency:" draws the base model with it as it is typed or stepped (core.view3d `set_translucency`),
0 solid to 1 not drawn, as ACE sends PropertyFloat 76. The player body, the donor and the particles are
not faded. What it starts at and where it is written is the weenie's (`weenielook.py`, `apptab.py`).
"""
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QImage, QPixmap
from core.counting import counted
from core import settings
from core.dat import slots
from core.dat.scenes import Scene
from core.weenie import appearance as looks
from .common import (BASE, DONOR, FX_KINDS, K, NEEDS_DAT, NO_EDITS, PLAYER, PLAYER_NO_DAT, PLAYER_NOT_IN_DAT,
                     PLAYER_SETUP, PLAYER_TIP, THUMB)


class Shown:
    """The base and donor shown, their parts, and model swaps."""

    def show_target(self, kind, oid):
        """Make a Setup or a model the base, with no swaps."""
        self.stop_playing()
        self.shown_row = None
        self.opened = None             # set again by open_template, after this
        self.look_file, self.read_again = None, ""
        self.target = (kind, oid)
        self.models_over, self.textures_over = {}, {}
        self.swaps_on = None
        self.placement = 0
        self.part = self.surface = self.hand_pick = None
        self.wear.edit_setup(oid if kind == "setup" else 0)
        self.colours = self.wear.request() if kind == "setup" else None
        self.dressed, self.asis = 0, NO_EDITS
        self._body_box_shown()
        self._ask(new_target=True)
        self._fill_templates()        # which template a save would go over follows what is shown
        self._table_button()

    def _ask(self, new_target=False, quiet=False):
        """Ask the worker for what is shown. `quiet` for a redraw nobody asked for (the mod
        read again after a save into its folder): its scene's line does not write over a line
        said since the last scene's, so "Saved …" stays (it was wiped some 20 ms after it was
        written)."""
        if self.target is None:
            return
        if new_target:
            self.stop_picked()            # another model: nothing plays until a row is picked
        self.number += 1
        self.quiet_number = self.number if quiet else -1
        self.worker.newest[BASE] = self.number
        req = {"view": BASE, "number": self.number, "models": dict(self.models_over),
               "textures": dict(self.textures_over), "placement": self.placement,
               "highres": self.high.isChecked(), "new": new_target or self.unframed}
        self.unframed = req["new"]    # asked again before it is answered, it is still new
        if self.effects_box.isChecked():
            # read again only for another Setup or pose, or after they were dropped
            req["effects"] = None if req["new"] else self.fx_key
        req[self.target[0]] = self.target[1]
        if self.target[0] == "wear":
            if not (self.models_over or self.textures_over):
                self.swaps_on = None
            elif self.swaps_on is None:
                self.swaps_on = self.target[1].get("body")
            req["swaps_on"], req["one_body"] = self.swaps_on, self.one_body.isChecked()
        if self.target[0] == "setup" and self.colours and self.colours["creature"] == self.target[1]:
            req["colours"] = self.colours
        self.want.emit(req)

    def _scene(self, scene):
        if scene.view == DONOR:
            self._donor_scene(scene)
            return
        if scene.view == PLAYER:
            self._player_scene(scene)
            return
        if scene.number != self.number:
            return
        self.scene = scene
        self._view_words()
        self.unframed = False
        self.view.set_scene(scene, keep_camera=not scene.request.get("new"))
        if self.keep_framing is not None:      # a reload: the camera stays where it was
            shown, framing = self.keep_framing
            self.keep_framing = None
            if shown == self._shown():
                self.view.set_framing(framing)
        # each part worn drawn on its own in its colours, for the body diagram
        self.parts.pictures = {part: QIcon(QPixmap.fromImage(self.thumbnailer.render(ps)))
                               for part, ps in scene.part_scenes.items()}
        self.worn_icons = {key: QIcon(QPixmap.fromImage(
            QImage(rgba, w, h, 4 * w, QImage.Format_RGBA8888).copy().scaled(
                THUMB, THUMB, Qt.KeepAspectRatio, Qt.SmoothTransformation)))
            for key, (w, h, rgba) in scene.worn_rgba.items()}
        self._filling = True
        self.pose.clear()
        for p in scene.placements or [0]:
            self.pose.addItem(str(p), p)
        self.pose.setCurrentIndex(max(0, self.pose.findData(self.placement)))
        # the drop-down is for choosing: with one pose or none it shows only "0" and does nothing
        several = len(scene.placements or []) > 1
        self.pose.setVisible(several)
        self.pose_label.setVisible(several)
        self._filling = False
        covers = scene.wear["covers"] if scene.wear is not None else []
        if covers and self.part not in covers:
            self.part = covers[0]   # the wearable's own part, its textures shown at once
        self._fill_parts()
        self._fill_changes()
        self._body_note()
        self._take_text()
        if scene.colours is not None:
            self.wear.show(scene.colours)
        if scene.wear is not None:
            self.wear.show(scene.wear)
            cloth = scene.wear["cloth"]
            said = (f"{scene.wear['body']} (0x{scene.wear['setup']:08X})"
                    + (f" wearing {self.label_of(cloth)}" if cloth else "")
                    + f": {counted(len(scene.parts), 'part')}, "
                      f"{sum(len(p[3]) for p in scene.parts):,} triangles")
        else:
            kind, oid = self.target
            said = (f"{'Setup' if kind == 'setup' else 'Model'} 0x{oid:08X}: "
                    f"{counted(len(scene.parts), 'part')}, {sum(len(p[3]) for p in scene.parts):,} triangles")
        self._take_effects(scene)
        g = self.fx_data if self.fx_key is not None and self.fx_key == scene.effects_key else None
        if not scene.batches and scene.wear is None:
            script = scene.default_script
            if g is not None and g.made:
                said += f"; it shows only its effects (its default effect script, 0x{script:08X})"
            else:
                said += "; nothing to see: none of its surfaces shows, they are all fully see-through"
                if script and not self.effects_box.isChecked():
                    said += (f". Its effects (default effect script 0x{script:08X}) are turned off: "
                             "tick Effects to see them")
                elif script and g is not None and script not in g.scripts:
                    said += f". It names a default effect script (0x{script:08X}) this dat does not have"
                elif script and g is not None:
                    said += f". Its default effect script (0x{script:08X}) makes nothing to draw"
        if g is not None and g.said:
            said += "; " + g.said
        if scene.missing:
            said += "; not in this dat: " + ", ".join(
                f"part {i} (0x{g:08X})" for i, g in scene.missing)
        if self.read_again:
            said, self.read_again = f"{self.read_again}: {said}", ""
        held = scene.number == self.quiet_number and self.status.text() != self.scene_said
        self.scene_said = said
        if not held:
            self.status.setText(said)
        if self.mode.currentData() == FX_KINDS:
            if self.table_in_use()[0] != self.fx_listed:
                self._mode()              # another model, another effect table: its kinds
            else:
                self._say_library(self.mode, self.lib_note, self.lib_note_box)

    def _wear(self, req):
        """Dress a body: it becomes the base, framed afresh when it is another body. The swaps
        made by hand stay on another body (drawn there as Save gives them to it); another item, or
        no item before, starts with none. A Setup's colours colour it as it is."""
        if "creature" in req:
            self.colours = req
            self._ask()
            return
        new = self.target is None or self.target[0] != "wear" or self.target[1]["body"] != req["body"]
        if self.target is None or self.target[0] != "wear" or self.target[1]["cloth"] != req["cloth"]:
            # swaps made by hand edit one item
            self.models_over, self.textures_over = {}, {}
            self.swaps_on = None
            self.part = self.hand_pick = None
        elif new:
            self.hand_pick = None
        was = self._shown()
        self.target = ("wear", req)
        self._body_box_shown()
        self._ask(new_target=new)
        if self._shown() != was:
            self._fill_templates()    # another item: another template, or none, to save over
        else:
            self._one_body_shown()    # the worn item is the pane's already: the tick follows it here

    def _high(self, on):
        settings.save_value(K + "highres", bool(on))
        self._ask()
        self._ask_donor()
        if self.player_scene is not None:
            self.player_scene = None          # read again in the pictures now asked for
            self.show_player()

    # ---- a player for size -----------------------------------
    def _player_state(self):
        """Grey "Show a player for size" with why when there is no dat or no player body in it;
        a dat read drops the body kept from the one before, and shows this one's if ticked."""
        index = self.index
        if index is None:
            why = PLAYER_NO_DAT
        elif PLAYER_SETUP not in index["setups"]:
            why = PLAYER_NOT_IN_DAT
        else:
            why = ""
        self.player_box.setEnabled(not why)
        self.player_box.setToolTip(why or PLAYER_TIP)
        self.player_scene = None
        self.view.set_beside(None)
        self.show_player()

    def _player_toggled(self, on):
        settings.save_value(K + "playersize", bool(on))
        self.show_player()

    def show_player(self):
        """The player body beside the model when the box is ticked (and may be), else nothing.
        Its Scene is asked of the worker once per dat and kept."""
        if not (self.player_box.isChecked() and self.player_box.isEnabled()):
            self.view.set_beside(None)
            return
        if self.player_scene is not None:
            self.view.set_beside(self.player_scene)
            return
        self.player_number += 1
        self.want.emit({"view": PLAYER, "number": self.player_number, "setup": PLAYER_SETUP,
                        "highres": self.high.isChecked(), "dat": self.dat_path})

    def _player_failed(self, number, why):
        """The player body would not draw from this dat: the box greyed, its tip saying why."""
        if number != self.player_number:
            return
        self.player_box.setEnabled(False)
        self.player_box.setToolTip(f"{PLAYER_NOT_IN_DAT} ({why})")
        self.view.set_beside(None)

    def _player_scene(self, scene):
        if scene.number != self.player_number or scene.request.get("dat") != self.dat_path:
            return                            # overtaken, or of a dat no longer read
        self.player_scene = scene
        if self.player_box.isChecked() and self.player_box.isEnabled():
            self.view.set_beside(scene)

    # ---- Translucency -------------------------------------------------
    def _translucency_changed(self, value):
        """The base model drawn at the Translucency typed or stepped. Nothing else is told: File and
        the window ask `unsaved_work` (`weenielook.py`) each time they are opened."""
        self.view.set_translucency(value)

    def _pose(self, *_a):
        if self._filling or self.pose.currentData() is None:
            return
        self.placement = self.pose.currentData()
        self.stop_playing()               # its moves were from the pose it replaced
        self._ask(new_target=True)

    def _fill_parts(self):
        self.parts.set_parts([(index, self.label_of(gfx), index in self.models_over, gfx,
                               gfx in self.names.empty)
                              for index, gfx, _surfs, _tris in self.scene.parts],
                             self.scene.body, self.scene.where,
                             {i: g in self.names.empty for i, g in enumerate(self.scene.part_ids)})
        # with no part picked too: the strip under the view and the texture readout
        # empty with it, instead of keeping the last model's part
        if self.part is not None:
            self.select_part(self.part)
        else:                             # nothing picked: only the display empties, a hand pick is not touched here
            self.view.set_selected(None)
            self.parts.select(None)
            self._fill_surfaces()
            self._take_text()

    def _fill_changes(self):
        body = self.scene.body

        def name(i):
            return slots.slot_name(i, body)
        lines = [f"{name(i)}: model 0x{self.scene.part_ids[i] if i < len(self.scene.part_ids) else 0:08X}"
                 f" -> 0x{g:08X}" for i, g in sorted(self.models_over.items())]
        lines += [f"{name(k[0])}: texture 0x{k[1]:08X} -> 0x{new:08X}"
                  + (f" (on {self.body_words(k[2])[0]} alone)" if len(k) == 3 else "")
                  for k, new in sorted(self.textures_over.items())]
        self.changes.setText("Swapped (a preview; nothing is saved):\n" + "\n".join(lines)
                             if lines else "")

    def _body_note(self):
        """The line under the parts while the body shown is not the one the swaps were made on:
        that it is drawn as Save gives it the swaps, and each one it does not get (`left_lines`)."""
        w = self.scene.wear if self.scene is not None else None
        words = ""
        if w is not None and w.get("swaps_from"):
            if w.get("one_body"):
                words = (f"\"This body only\" is ticked: the swaps are on {w['swaps_from']} alone, so this body "
                         "is drawn without them.")
            else:
                words = f"Swaps made on {w['swaps_from']}: this body is drawn as Save gives them to it."
                left = self.left_lines(w.get("left_here") or [], short=True)
                if left:
                    words += " Not on this body:\n" + "\n".join(left)
        self.body_note.setText(words)
        self.body_note.setVisible(bool(words))

    def _made_here(self):
        """A swap made by hand: the body shown is the one the rule spreads them from."""
        if self.target is not None and self.target[0] == "wear":
            self.swaps_on = self.target[1].get("body")

    def pick_part(self, index):
        """A base part clicked by hand, in the view or on the body: every donor
        part taken goes there, whatever its own slot, so parts can be tried in
        it one after another - until another base part is picked, or this one
        is clicked again, when donor parts go to their own slots again."""
        held = index is not None and index == self.hand_pick == self.part
        self.hand_pick = None if held else index
        self.select_part(index)

    def select_part(self, index):
        """Pick a base part, by index; None picks nothing. Any other part
        picked lets a hand pick go."""
        if index != self.hand_pick:
            self.hand_pick = None
        self.part = index
        self.view.set_selected(index)
        self.parts.select(index)
        self._fill_surfaces()
        self._take_text()

    def _part_entry(self):
        if self.scene is None or self.part is None:
            return None
        return next((p for p in self.scene.parts if p[0] == self.part), None)

    def swap_model(self, part, gfx):
        own = self.scene.part_ids[part] if self.scene and part < len(self.scene.part_ids) else None
        if gfx == own:
            self.models_over.pop(part, None)
        else:
            self.models_over[part] = gfx
        self._made_here()
        self._ask()

    def reset_part(self):
        """Put the picked part back as the base has it: its own model and its
        own textures. Every other part's swaps stay."""
        if self.part is None:
            return
        kept = {k: v for k, v in self.textures_over.items() if k[0] != self.part}
        if self.models_over.pop(self.part, None) is not None or kept != self.textures_over:
            self.textures_over = kept
            self._ask()

    # ---- the donor -------------------------------------------------------------
    def _picked_donor(self, current, _previous=None):
        if current.isValid():
            oid = current.data(Qt.UserRole)
            row = self.rows.get(oid)
            worn = self.donor_worn(row) if row is not None else None
            if worn is not None:
                self.show_donor("wear", worn)                  # a worn item: as it is worn, on a body
            elif row is not None:
                self.show_donor("setup", row[looks.SETUP])     # anything else gives its Setup
            elif self.index is None:
                self.status.setText(NEEDS_DAT)         # an effect Setup listed with no dat to draw it
            else:
                self.show_donor("setup" if oid >> 24 == 0x02 else "gfx", oid)

    def donor_worn(self, row):
        """A weenie row as the donor worn: {"body", "cloth", "template", "shade"} when its ClothingBase
        dresses a body (as "Edit appearance" decides it) - on the base's body when the item has a look
        for it, else the first it fits - or None, when it is shown as its Setup."""
        req = looks.wear_request(row)
        cloth = req.get("cloth")
        if not cloth or not (req.get("worn", True) or not req.get("setup")) or cloth not in self.wear.fits:
            return None
        fits = [i for i, (_n, setup) in enumerate(self.wear.bodies) if self.wear.fits_body(cloth, setup)]
        if not fits:
            return None
        base = self.target[1].get("body") if self.target is not None and self.target[0] == "wear" else None
        if base is None:
            base = max(0, self.wear.body.currentIndex())
        return {"body": base if base in fits else fits[0], "cloth": cloth, "template": req.get("template"),
                "shade": req.get("shade") or 0.0}

    def show_donor(self, kind, oid):
        """Show a Setup, a model or a worn item ("wear") to take parts from. The donor shown before
        goes at once: nothing is taken from a donor no longer shown."""
        self.donor = (kind, oid)
        self.donor_part = None
        self.donor_scene = None
        self.donor_view.set_scene(Scene({"number": 0, "view": DONOR}), keep_camera=True)
        self.donor_parts.set_parts([], None)
        self.donor_said.setText("")
        self.donor_said.hide()
        self._ask_donor(new_target=True)
        self._take_text()

    def _donor_failed(self, number, why):
        """The donor asked for cannot be drawn: say so; it offers no parts."""
        if number != self.donor_number:
            return
        self.donor_said.setText(f"This donor cannot be drawn: {why}")
        self.donor_said.show()

    def _ask_donor(self, new_target=False):
        if self.donor is None:
            return
        self.donor_number += 1
        self.worker.newest[DONOR] = self.donor_number
        req = {"view": DONOR, "number": self.donor_number,
               "highres": self.high.isChecked(), "new": new_target}
        req[self.donor[0]] = self.donor[1]
        self.want.emit(req)

    def _donor_scene(self, scene):
        if scene.number != self.donor_number:
            return
        self.donor_scene = scene
        self.donor_view.set_scene(scene, keep_camera=not scene.request.get("new"))
        w = scene.wear
        if w is not None:
            self.donor_said.setText(f"Shown worn by {w['body']} (0x{w['setup']:08X}), as ACE dresses a body with "
                                    "it: the parts it puts on are marked")
        self.donor_said.setVisible(w is not None)
        self._fill_donor_parts()
        if len(scene.parts) == 1:
            self.select_donor_part(scene.parts[0][0])
        self._take_text()

    def _fill_donor_parts(self):
        covers = set(self.donor_scene.wear["covers"]) if self.donor_scene.wear is not None else set()
        self.donor_parts.set_parts([(index, self.label_of(gfx), index in covers, gfx, gfx in self.names.empty)
                                    for index, gfx, _surfs, _tris in self.donor_scene.parts],
                                   self.donor_scene.body, self.donor_scene.where)
        self.donor_parts.select(self.donor_part)

    def select_donor_part(self, index):
        """Pick a donor part: it goes on the base straight away, where
        take_target says, as a texture does when it is chosen - unless
        "Clicking a part puts it on the base" is off, when it is only picked
        and "Put it on the base" takes it."""
        self.donor_part = index
        self.donor_view.set_selected(index)
        self.donor_parts.select(index)
        if self.auto_take.isChecked():
            self.take_part()
        self._take_text()

    def _take_clicked(self):
        self.take_part()
        self._take_text()

    def take_target(self):
        """The base part a donor part would go to, or None: the base part
        clicked by hand, if one was - an empty slot filled from any donor part;
        else the base's part in the same body slot when both are bodies (a
        drudge's left hand onto a human's left hand); the same index between
        two player skeletons, for their attachments; else the part picked on
        the base."""
        if self.scene is None or self.donor_scene is None or self.donor_part is None:
            return None
        if self.hand_pick is not None:
            return self.hand_pick
        base, donor = self.scene.body, self.donor_scene.body
        if base and donor and self.donor_part in donor:
            slot = donor[self.donor_part]
            return next(i for i, s in base.items() if s == slot)
        if (self.scene.player_shaped and self.donor_scene.player_shaped
                and self.donor_part < len(self.scene.part_ids)):
            return self.donor_part
        return self.part

    def _take_text(self):
        target = self.take_target()
        if self.donor_part is None:
            self.where.setText("Click a donor part to put it on the base")
        elif target is None:
            self.where.setText("Pick a part on the base, then click the donor's part")
        else:
            frm = slots.slot_name(self.donor_part, self.donor_scene.body)
            to = slots.slot_name(target, self.scene.body)
            verb = "goes" if self.auto_take.isChecked() else "would go"
            self.where.setText(f"The donor's {frm} {verb} on the base's {to}"
                               + (" (held: click it again to put parts in their own slots)"
                                  if self.hand_pick is not None else ""))

    def take_part(self):
        """Put the donor's picked part on the base: its model, with its own
        textures (any texture swap on that base part is dropped)."""
        target = self.take_target()
        if target is None or self.donor_part is None:
            return
        # the model drawn there: a worn item's own, not the body's under it
        gfx = next((g for i, g, _s, _t in self.donor_scene.parts if i == self.donor_part),
                   self.donor_scene.part_ids[self.donor_part])
        self.textures_over = {k: v for k, v in self.textures_over.items() if k[0] != target}
        self.part = target
        self.swap_model(target, gfx)
