"""What moves in the Appearance editor's view: a Setup's default animation, its
own particle effects, and an effect picked in the effect libraries, with the
timers that step them, the effect table and Strength, and what the status
line says of them. A mixin of `ModelsPanel` (view.py), moved from it as it was.
"""
from PySide6.QtCore import QEvent, Qt, QTimer
from core import settings
from core.dat import effectlib, particles
from core.weenie import appearance as looks
from .common import (CANNOT_NAME, CREATURES, EFFECT_LIBRARIES, FX_KINDS, GEAR, K, KIND_KEY, MORE, NO_EFFECTS,
                     OBJECTS, OWN_TABLE, PLAY_RATE, WCID_MASK)
from .worker import begin as begin_effect


class Playing:
    """Animations and particle effects played in the view."""

    # ---- playing a Setup's default animation -------------------------------------
    def play(self, sid):
        """Ask for a Setup's default animation, to play in the view once it comes."""
        anim = dict((self.index or {}).get("animated", [])).get(sid)
        if not anim:
            return
        self.play_number += 1
        self.want_animation.emit({"setup": sid, "anim": anim, "placement": self.placement,
                                  "number": self.play_number})

    def _animation(self, got):
        if got["number"] != self.play_number or self.target != ("setup", got["setup"]):
            return                        # something else was shown meanwhile
        if not got["frames"]:
            self.status.setText(got.get("said") or f"Setup 0x{got['setup']:08X}'s animation has no frames")
            return
        rest = self.view.framing()        # the Setup at rest, as the scene framed it
        if got.get("radius"):
            self.view.frame(got["centre"], got["radius"])
        self.playing = {"setup": got["setup"], "anim": got["anim"], "frames": got["frames"], "at": 0,
                        "rest": rest, "set": self.view.framing(), "poses": got.get("poses") or [],
                        "hooks": got.get("hooks") or {}}
        if got.get("effects") and self.effects_box.isChecked():
            ems, scs, kit = got["effects"]
            self.view.set_particle_models(kit)
            if self.fx is None:
                self.fx = particles.Effects(ems, scs, got["parts"], got["default"])
                self.fx_timer.start()
            else:
                self.fx.add(ems, scs)
        self._step()
        self.play_timer.start()
        self.status.setText(f"Setup 0x{got['setup']:08X} playing its default animation 0x{got['anim']:08X}: "
                            f"{len(got['frames']):,} frames, {PLAY_RATE} a second, over and over")

    def _step(self):
        p = self.playing
        if p is None:
            self.play_timer.stop()
            return
        k = p["at"] % len(p["frames"])
        frame = p["frames"][k]
        p["at"] += 1
        self.view.set_motion(dict(enumerate(frame)))
        if self.picked is not None and k < len(p["poses"]):
            self.picked.frames = p["poses"][k]       # an effect picked follows the parts too
        if self.fx is not None:
            if k < len(p["poses"]):
                self.fx.frames = p["poses"][k]       # emitters on a part follow it
            for h in p["hooks"].get(k, ()):
                self.fx.hook(h)

    def stop_playing(self):
        """Stop an animation playing, or one asked for and not yet come."""
        self.play_number += 1
        self.play_timer.stop()
        if self.playing is not None or self.view.motion is not None:
            was, self.playing = self.playing, None
            self.view.set_motion(None)
            if self.picked is not None:
                self.picked.frames = list(self.picked_data.frames)   # back on the parts at rest
            if self.fx is not None:
                if self.fx_data is not None:
                    self.fx.frames = self.fx_data.frames     # back on the parts at rest
                else:
                    self.stop_effects(forget=False)          # only the animation made them
            if was is not None and self.view.framing() == was["set"]:
                self.view.frame(was["rest"][0], was["rest"][1])   # not moved by hand: back on the Setup at rest

    def hideEvent(self, event):
        self.stop_playing()
        self.stop_picked()
        self.stop_effects()
        super().hideEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        if self.target is not None and self.effects_box.isChecked() and self.fx_key is None:
            self._ask()                   # its effects, read again from the start

    # ---- a Setup's particle effects ------------------------------------------------
    def _take_effects(self, scene):
        """Start, keep or stop the effects for a Scene just shown."""
        if scene.effects_key is None:
            # a model, or effects turned off: asked without them (`_ask`), and
            # turning them off asks again, so an answer asked with them is dropped
            self.stop_effects()
            return
        if scene.effects is None and scene.effects_key == self.fx_key:
            return                        # the same Setup and pose: they run on
        self.stop_effects()
        self.fx_key, self.fx_data = scene.effects_key, scene.effects
        g = self.fx_data
        if g is None:
            return                        # no default script
        self.view.set_particle_models(g.kit, replace=True)
        if self.picked_data is not None:
            self.view.set_particle_models(self.picked_data.kit)     # an effect picked goes on
        self.fx = particles.Effects(g.emitters, g.scripts, g.parts, g.default)
        self.fx.start(g.default, g.frames)
        self._draw_fx()
        self.fx_timer.start()

    def _draw_fx(self):
        """Hand the view every live particle: the model's own effects', then the
        effect picked's."""
        got = (self.fx.drawn() if self.fx is not None else []) + \
              (self.picked.drawn() if self.picked is not None else [])
        if got or self.view.particles:
            self.view.set_particles(got)

    def _fx_step(self):
        if self.fx is None and self.picked is None:
            self.fx_timer.stop()
            return
        for fx in (self.fx, self.picked):
            if fx is not None:
                fx.step(1.0 / PLAY_RATE)
        self._draw_fx()

    def stop_effects(self, forget=True):
        """Stop the model's own effects, and their timer unless an effect picked
        plays on; `forget` drops what was read too, so the next ask reads them
        again."""
        self.fx = None
        if self.picked is None:
            self.fx_timer.stop()
        self._draw_fx()
        if forget:
            self.fx_key = self.fx_data = None

    def _effects_toggled(self, on):
        settings.save_value(K + "effects", bool(on))
        if on:
            self._ask()
        else:
            self.stop_effects()
            self._ask()                   # the status line says they are off

    # ---- the effect libraries ----------------------------------------------------
    def fx_index(self):
        """What the dat's effect files are and who uses them (core.dat.effectlib)."""
        return (self.index or {}).get("effects") or NO_EFFECTS

    def shown_setup(self):
        """The Setup the model shown is drawn with, or 0 (a model alone, or nothing)."""
        if self.target is None:
            return 0
        if self.target[0] == "setup":
            return self.target[1]
        if self.target[0] == "wear":
            if self.scene is not None and self.scene.wear is not None:
                return self.scene.wear["setup"]
            bodies = (self.index or {}).get("bodies") or []
            at = self.target[1].get("body", 0)
            return bodies[at][1] if 0 <= at < len(bodies) else 0
        return 0

    def table_in_use(self):
        """(the effect table an effect kind is looked up in, where it comes from in
        words): picked by hand; else the PhysicsEffectTable of the weenie the model
        came from; else its Setup's own default table; else (0, "")."""
        by_hand = self.fx_table.currentData()
        if by_hand:
            return by_hand, "picked under Effect table"
        row = self.shown_row
        if row is not None and len(row) > looks.EFFECT_TABLE and row[looks.EFFECT_TABLE]:
            return row[looks.EFFECT_TABLE], f"the PhysicsEffectTable of {row[looks.WCID]} {row[looks.NAME]}"
        src = self.source
        if row is None and src is not None and src.get("effects") and self._shown() == src.get("shown"):
            # the weenie "Edit appearance" came from: its own table (kept up to date by
            # "Use this table on the weenie")
            return src["effects"], f"the PhysicsEffectTable of {src['name']}"
        setup = self.shown_setup()
        table = self.fx_index().setup_table.get(setup)
        if table:
            return table, f"Setup 0x{setup:08X}'s own default table"
        return 0, ""

    def eventFilter(self, obj, event):
        """The effect table's text, when it is not being typed in, reads from its
        start (the id first): a line edit left with its cursor at the end shows
        only the tail of a long entry."""
        if obj is self.fx_table.lineEdit() and event.type() in (QEvent.Show, QEvent.Resize, QEvent.FocusOut):
            QTimer.singleShot(0, self._table_from_start)
        if obj is self.lib_note_box.viewport() and event.type() == QEvent.Resize:
            QTimer.singleShot(0, self._fit_note)
        return super().eventFilter(obj, event)

    def _table_from_start(self, *_a):
        edit = self.fx_table.lineEdit()
        if not edit.hasFocus():
            edit.setCursorPosition(0)

    def _table_fits(self):
        """The effect table's pop-up list is as wide as its longest entry needs, but
        for the screen's width."""
        view = self.fx_table.view()
        fm = view.fontMetrics()
        need = max((fm.horizontalAdvance(self.fx_table.itemText(i)) for i in range(self.fx_table.count())),
                   default=0) + 2 * view.frameWidth() + view.verticalScrollBar().sizeHint().width() + 24
        screen = self.screen()
        most = screen.availableGeometry().width() if screen is not None else need
        view.setMinimumWidth(min(need, most))

    def _fill_fx_tables(self):
        """Every effect table in the dat in the drop-down, each with how many of
        base ACE's weenies name it; the one picked stays picked."""
        if self.index is None:
            return
        counts = {}
        for lib in (CREATURES, GEAR, OBJECTS):
            for k in self.library_keys.get(lib) or ():
                t = self.rows[k][looks.EFFECT_TABLE] if len(self.rows[k]) > looks.EFFECT_TABLE else 0
                if t:
                    counts[t] = counts.get(t, 0) + 1
        read = any(lib in self.library_keys for lib in (CREATURES, GEAR, OBJECTS))
        keep = self.fx_table.currentData() or 0
        self.fx_table.blockSignals(True)
        self.fx_table.clear()
        self.fx_table.addItem(OWN_TABLE, 0)
        for tid in self.fx_index().table_ids:
            n = counts.get(tid, 0)
            words = (f"{n:,} weenie{'s' if n != 1 else ''} in Base ACE" if read else "")
            self.fx_table.addItem(f"0x{tid:08X}" + (f"  ({words})" if words else ""), tid)
        self.fx_table.setCurrentIndex(max(0, self.fx_table.findData(keep)))
        self.fx_table.blockSignals(False)
        self._table_fits()
        self._table_from_start()
        self._table_button()

    def _fx_table_changed(self, *_a):
        self._table_button()
        self._table_from_start()
        QTimer.singleShot(0, self._table_from_start)
        if self.mode.currentData() == FX_KINDS:
            self.stop_picked()
            self._mode()
            tid, where = self.table_in_use()
            self.status.setText(f"Effect table 0x{tid:08X} ({where}): "
                                f"{len(self.fx_index().tables.get(tid, {}))} effect kinds" if tid
                                else self.library_note(FX_KINDS))

    def _fx_strength_changed(self, *_a):
        """A new strength: a kind playing is chosen again and played again."""
        w = self.picked_what
        if w is not None and w.get("kind") is not None:
            self.play_effect(w["key"])

    def _clicked_row(self, index):
        """A row clicked: in the effect libraries, the effect picked again plays from
        its start (a new row is played by `_picked_id` already)."""
        if self.mode.currentData() not in EFFECT_LIBRARIES or not index.isValid():
            return
        key = index.data(Qt.UserRole)
        if key == self.fx_pending or (self.picked is not None and self.picked_what is not None
                                      and self.picked_what["key"] == key and self.picked.now == 0.0):
            return                        # just picked: it starts from its start already
        self.play_effect(key)

    def play_effect(self, key):
        """Ask for an effect - a kind, an effect script or an emitter - to play on the
        model shown."""
        what = {"key": key, "script": 0, "emitter": 0, "kind": None}
        if key >> 32 == KIND_KEY >> 32:
            kind = key & WCID_MASK
            table, where = self.table_in_use()
            versions = self.fx_index().tables.get(table, {}).get(kind) or []
            got = effectlib.choose(versions, self.fx_strength.value())
            if got is None:
                self.stop_picked()
                self.status.setText(f"{effectlib.kind_words(kind)} has no version in effect table "
                                    f"0x{table:08X}: nothing plays")
                return
            what.update(kind=kind, table=table, where=where, choice=got, versions=len(versions),
                        versions_list=versions,
                        strength=self.fx_strength.value(), script=got[2])
        elif key >> 24 == 0x33:
            what["script"] = key
        elif key >> 24 == 0x32:
            what["emitter"] = key
        else:
            return
        self.fx_number += 1
        self.fx_pending = key
        self.picked_what = what
        self.want_effect.emit({"number": self.fx_number, "script": what["script"], "emitter": what["emitter"],
                               "setup": self.shown_setup(),
                               "model": self.target is not None and self.target[0] == "gfx",
                               "placement": self.placement})

    def _effect_ready(self, got):
        if got["number"] != self.fx_number or self.picked_what is None:
            return                        # stopped, or something else asked for meanwhile
        self.fx_pending = None
        g = got["data"]
        if g is None:
            return
        self.picked = None
        self.picked_data = g
        self.view.set_particle_models(g.kit)
        fx = particles.Effects(g.emitters, g.scripts, g.parts, 0)
        fx.frames = list(g.frames)
        p = self.playing
        if p is not None and p["poses"]:
            fx.frames = p["poses"][(p["at"] - 1) % len(p["poses"])]     # where the animation has them now
        begin_effect(fx, got)
        self.picked = fx
        alone = self.target is None
        if alone and g.sphere is not None:
            self.view.frame(*g.sphere)
        self._draw_fx()
        self.fx_timer.start()
        self.status.setText(self.effect_words(self.picked_what, g, alone))

    def effect_words(self, w, g, alone):
        """What the status line says of an effect picked, in plain words: what is
        playing and where it came from, which fits its two lines; what content
        writes to play it and which strengths reach which version are the second
        and third sentences, in the line's tooltip. The tooltip is set here."""
        longer = ""                       # the whole list of strengths, for the tooltip
        on = ("nothing is shown, so it plays alone at the origin, framed on what it draws" if alone
              else "the model shown")
        if w["kind"] is not None:
            i, mod, sid = w["choice"]
            s = w["strength"]
            # ACEmulator/ACE @ aadedb3: DeveloperCommands.cs:3031-3043 (HandlePScript
            # sends GameMessageScript with no strength, so /pscript plays at 1) and
            # EmoteManager.cs:1089 (PhysScript passes emote.Extent as the strength)
            short, longer = effectlib.strength_words(w["versions_list"])
            lowest = min(m for m, _sid in w["versions_list"])
            below = (f" {s:.2f} is below the lowest version's strength ({lowest:g}), so the lowest version "
                     "plays." if effectlib.f32(s) < lowest else "")
            said = (f"Playing {effectlib.kind_words(w['kind'])} at strength {s:.2f} on {on}: version "
                    f"{i + 1} of {w['versions']} - effect script 0x{sid:08X}, made for strength {mod:g} - from "
                    f"effect table 0x{w['table']:08X} ({w['where']}).{below}{MORE}To play it in game, content writes a "
                    f"PhysScript emote with this kind ({w['kind']}) and strength {s:.2f} as its extent, or "
                    f"gives the object PhysicsScript {w['kind']} (DID 30) with PhysicsScriptIntensity {s:.2f} "
                    f"to show it always; the object needs this effect table as its PhysicsEffectTable "
                    f"(DID 22). {short} In game, /pscript {w['kind']} always plays at strength 1, "
                    f"while an emote's extent sets the strength. The game plays the smallest version "
                    f"whose strength is at or above the one asked (seen in game); above the largest, the largest "
                    f"plays (not yet tried in game)")
        elif w["script"]:
            said = (f"Playing effect script 0x{w['script']:08X} on {on} "
                    f"({self.fx_index().script_uses(w['script'])}).{MORE}{CANNOT_NAME}")
        else:
            said = (f"Playing emitter 0x{w['emitter']:08X} alone, tied to the whole object, on {on} "
                    f"({self.fx_index().emitter_uses(w['emitter'])}).{MORE}{CANNOT_NAME}")
        tail = ""
        if not g.made:
            tail += "; it makes nothing to draw"
        if g.said:
            tail += "; " + g.said
        shown, _m, more = said.partition(MORE)
        self.status.setToolTip((shown + " " + more + tail if more else shown + tail)
                               + ("\n" + longer if longer and longer not in more else ""))
        return shown + tail

    def stop_picked(self, say=False):
        """End the effect picked in the effect libraries, and one asked for and not
        yet come; the model's own effects go on."""
        self.fx_number += 1
        was = self.picked_what
        self.status.setToolTip("")
        self.fx_pending = self.picked_what = None
        self.picked = self.picked_data = None
        if self.fx is None:
            self.fx_timer.stop()
        self._draw_fx()
        if say:
            self.status.setText("Effect stopped" if was is not None else "No effect picked here is playing")
