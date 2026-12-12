"""A part's textures in the Appearance editor: its surfaces read out, the
Textures tab filled and its facts, a texture swapped onto a part and put
back. A mixin of `ModelsPanel` (view.py), moved from it as it was.
"""
from core.dat import slots, texfacts
from . import textures as textures_mod
from .common import THUMB


class Surfaces:
    """A part's textures and texture swaps."""

    # ---- a texture -------------------------------------------------------------
    def worn_label(self, key):
        part, _sid, old, shown = key
        body = self.scene.body if self.scene is not None else None
        return (f"{slots.slot_name(part, body)}\n0x{shown:08X}"
                + (" swapped" if shown != old else ""))

    def _fill_surfaces(self):
        """Pick a surface of the picked part: the one picked before if it has
        it, else its first textured one."""
        entry = self._part_entry()
        # the picked part's own textured surfaces only; an empty model shows none
        mine = ([(sid, old, shown) for sid, old, shown in entry[2] if old]
                if entry and entry[1] not in self.names.empty else [])
        textured = [(sid, old) for sid, old, _shown in mine]
        if self.surface not in textured:
            self.surface = textured[0] if textured else None
        self.texpane.quiet = True     # refilling and marking is not a pick
        self.part_worn.set_ids([(self.part, sid, old, shown) for sid, old, shown in mine])
        row = -1
        if self.surface is not None:
            want = (self.part,) + self.surface
            row = next((r for r, k in enumerate(self.part_worn.shown) if k[:3] == want), -1)
        self.texpane.show_picked(row)
        self.texpane.quiet = False
        self._show_part()
        self._fill_textures()
        self._texture_readout(mine)

    def _texture_readout(self, mine):
        """Tell the Colours tab which texture is picked, as worn: the palette it
        is drawn through and the colours it uses (Worker.build)."""
        scene = self.scene
        shown = next((sh for sid, old, sh in mine if (sid, old) == self.surface), None)
        got = (scene.texture_uses.get((self.part, shown))
               if scene is not None and (scene.wear is not None or scene.colours is not None) and shown
               else None)
        self.wear.show_texture(None if got is None else
                               (f"{slots.slot_name(self.part, scene.body)}'s texture 0x{shown:08X}",
                                got[0], got[1], scene.drawn_for.get((self.part, shown), 0)))

    def _show_part(self):
        """The picked part's picture and name, at the top of the textures."""
        entry = self._part_entry()
        if entry is None:
            self.texpane.show_part(None, "No part picked")
            return
        worn = self.parts.pictures.get(entry[0])
        self.texpane.show_part(worn.pixmap(THUMB, THUMB) if worn is not None else self.thumbs.get(entry[1]),
                               f"{slots.slot_name(entry[0], self.scene.body)}: {self.label_of(entry[1])}")

    def _worn_picked(self, key):
        """A texture of the picked part's picked: its surface, and every
        texture to try on it, in the Textures tab."""
        part, sid, old, _shown = key
        self.surface = (sid, old)
        self.select_part(part)
        self.open_textures()

    def open_textures(self):
        self.tabs.setCurrentWidget(self.texpane)

    def texture_ids(self):
        """SurfaceTextures to try on the selected surface."""
        if self.surface is None:
            return []
        old = self.surface[1]
        size = self.textures.get(old, (0, 0, 0))[1:]
        want = self.texpane.find.text().strip().lower()
        used = self.texpane.used.currentIndex()
        colour = self.texpane.wanted
        hexpart = want[2:] if want.startswith("0x") else want
        by_id = len(hexpart) >= 4 and all(c in "0123456789abcdef" for c in hexpart)
        need = (used != textures_mod.ANY or by_id, colour is not None)
        if need != (False, False) and not self.facts_ready(*need):
            return []
        uses = self.facts["uses"] if self.facts else {}
        setups, worn = uses.get("setups", {}), uses.get("wearables", {})
        mine = self.base_users()
        out = []
        for tid, (_pic, w, h) in self.textures.items():
            if self.texpane.same_size.isChecked() and (w, h) != size:
                continue
            users = setups.get(tid, []) + worn.get(tid, [])
            if used == textures_mod.THIS_BASE and not mine & set(users):
                continue
            if used == textures_mod.A_SETUP and not setups.get(tid):
                continue
            if used == textures_mod.A_WEARABLE and not worn.get(tid):
                continue
            if used == textures_mod.NOTHING and users:
                continue
            if want and not (self.matches(tid, want)
                             or by_id and any(hexpart in f"{u:08x}" for u in users)):
                continue
            out.append(tid)
        if colour is not None:
            near = {tid: texfacts.closeness(colour, self.facts["colours"].get(tid)) for tid in out}
            out = sorted((tid for tid in out if near[tid] is not None), key=lambda t: (near[t], t))
        return out

    def base_users(self):
        """The Setup and wearable ids that make the base: what "Used on this
        base" keeps the textures of."""
        if self.target is None:
            return set()
        if self.target[0] == "setup":
            return {self.target[1]}
        if self.target[0] == "wear" and self.scene is not None and self.scene.wear:
            return {self.scene.wear.get("setup"), self.scene.wear.get("cloth")} - {None, 0}
        return set()

    def facts_ready(self, uses, colours):
        """Whether what a search needs is known; if not, ask the worker and say
        so. Asked again while it reads, it answers from what it has kept."""
        if self.facts is not None and (not colours or self.facts["colours"] is not None):
            return True
        self.want_facts.emit(bool(colours))
        self.texpane.note.setText("Reading every texture's colours, once for this dat..." if colours
                                  else "Reading who uses each texture, once for this dat...")
        return False

    def _facts(self, facts):
        self.facts = facts
        self.texpane.note.setText("")
        self._fill_textures()

    def _facts_progress(self, done, total):
        self.texpane.note.setText(f"Reading every texture's colours, once for this dat: {done:,} of {total:,}"
                                  if done < total else "")

    def shown_texture(self):
        if self.surface is None:
            return None
        return self.textures_over.get((self.part, self.surface[1]), self.surface[1])

    def _fill_textures(self, *_a):
        # the same textures as before (the other pincer, say): the grid stays where it was
        # scrolled, so the texture just used is still in view
        ids = self.texture_ids()
        same = list(ids) == self.tex_ids.all
        if not same:
            self.tex_ids.set_ids(ids)
        if self.part is None:
            self.texpane.what.setText("Pick a part first: a search lists textures for the part picked"
                                      if self.texpane.find.text().strip() else "Pick a part on the base")
        elif self.surface is None:
            self.texpane.what.setText("This part has no texture to swap: only solid colours")
        else:
            part = slots.slot_name(self.part, self.scene.body if self.scene else None)
            self.texpane.what.setText(f"Textures for the base's {part}, surface "
                                     f"0x{self.surface[0]:08X} (now 0x{self.shown_texture():08X}): "
                                     f"{self.tex_ids.rowCount():,} shown")
        self.texpane.show_current(self.shown_texture(), scroll=not same)

    def _texture_chosen(self, tid):
        if self.surface is None or tid == self.shown_texture():
            return
        self.swap_texture(self.part, self.surface[1], tid)

    def swap_texture(self, part, old, new):
        if new == old:
            self.textures_over.pop((part, old), None)
        else:
            self.textures_over[(part, old)] = new
        self._made_here()
        self._ask()

    def reset_texture(self):
        if self.surface is not None:
            if self.textures_over.pop((self.part, self.surface[1]), None) is not None:
                self._ask()

    def reset_all(self):
        if self.models_over or self.textures_over:
            self.models_over, self.textures_over = {}, {}
            self._ask()
