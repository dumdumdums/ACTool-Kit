"""The look a weenie or a file gave the Appearance editor: shown from the Weenie
panel's "Edit appearance" (`wear_item`), File's rows, File > Reload from disk,
the unsaved look at closing, "Use this table on the weenie", and what the tab's
Save puts back on the weenie (`_plain_note`, `_own_cid`; `apptab.py`'s `save_to_weenie`).
A mixin of `ModelsPanel` (view.py), moved from it as it was.
"""
import os

from core import places
from core.dat import modjson, tailor
from core.fileact import changed, may_reload
from core.weenie import appearance as looks
from .common import NO_EDITS, NOTHING_CHANGED, TRANS_DECIMALS


class WeenieLook:
    """A weenie's look: shown, read again, and what goes back to it."""

    def wear_item(self, req):
        """Show a look - from this panel's list, from a template, or from the
        Weenie panel's "Edit appearance" through the handoff (a weenie's
        ClothingBase, PaletteTemplate and Shade, with its Setup and "wcid"):
        an item on a body, or, for a weenie that is not worn or has no look
        for any body, its own Setup dressed. A weenie's look is remembered as
        the one Save goes back to (`source`). Before the dat is read it
        waits for it. Says what it did."""
        if self.index is None:
            self.pending_wear = dict(req)
            return "The Appearance editor shows it once its dat is read"
        self.stop_playing()
        self.shown_row = None
        self.pending_wear = None
        self.opened = None
        self.look_file, self.read_again = None, ""
        req = dict(req)
        file = req.pop("path", None)       # a reload says the file it read; else the Weenie panel's
        handoff = self.services.get("handoff")
        if file is None and req.get("wcid") and handoff is not None and handoff.fetch_weenie() == req["wcid"]:
            file = handoff.fetch_weenie_file()
        who = req.get("name") or self.label_of(req["cloth"])
        self.worn_setup = req.get("setup")       # its model on the ground, named so in Save's question
        if req.get("wcid"):
            self.source = dict(req, name=who)
            # the weenie's own Translucency (float 76), unset read as ACE's 0 (PhysicsGlobals.cs:19)
            self.trans.setValue(float(req.get("translucency") or 0.0))
        setup = req.get("setup")
        body = None
        if req.get("cloth") and (req.get("worn", True) or not setup):
            if req.get("wcid"):
                self._one_body_of_file(req["cloth"])
            body = self.wear.select(req["cloth"], req.get("template"), req.get("shade"))
        if body is not None:
            self.tabs.setCurrentWidget(self.wear)
            self.asis = NO_EDITS
            said = f"{who} shown on {body} in the Appearance editor" + self.from_mod(req["cloth"])
        elif setup:
            said = self.show_note(tailor.Note(who, "creature" if req.get("cloth") else "item",
                                              req.get("cloth") or 0, req.get("template"), req.get("shade"),
                                              setup=setup, base=req.get("base") or 0))
        else:
            said = (f"{who}: its ClothingBase 0x{req['cloth']:08X} has no look for any body in this dat"
                    + self.from_mod(req["cloth"]))
        if req.get("wcid"):
            # what the weenie's look is shown as: Save goes over its own JSON
            # only while this is still what is shown (`_own_cid`)
            self.source["shown"] = ("wear", req["cloth"]) if body is not None else ("setup", setup)
            self._set_look_file("weenie", file, who, req["wcid"])
        self.status.setText(said)
        self._apply_text()
        self._table_button()
        return said

    def _one_body_of_file(self, cid):
        """A weenie's look whose ClothingBase is a look saved here (a file in the mod's folder with the
        toolkit's note): "This body only" as that file was saved, a file with no such line ticked (it
        was saved when swaps went to one body). Any other look keeps what the tick has for it."""
        folder = self.templates_dir()
        t = tailor.read_template(os.path.join(folder, modjson.file_name(cid))) if folder else None
        if t is not None and not t.problem and t.note.kind == "wearable":
            self.one_body_for[("wear", cid)] = True if t.note.one_body is None else bool(t.note.one_body)

    def file_rows(self):
        """File's rows for this panel (core/filemenu.py): Save as template… (Ctrl+S), or
        on the Templates tab its Save template (Ctrl+S, the Name and ClothingBase there); then Reload from disk."""
        if self.tabs.currentWidget() is self.templates:
            rows = [(self.templates.save, "save")]
        else:
            rows = [(self.save_b, "save")]
        self._reload_said()
        return rows + [None, (self.reload_row, "reload")]

    # ---- File ▸ Reload from disk (F5): the look being worked on, read again ----
    def _set_look_file(self, kind, path, name, wcid=None, shipped=False):
        """Remember what the look now shown was read from, for Reload from disk: kind
        "weenie" (sent by "Edit appearance"), "project" (picked from the project's library),
        "base" (one of Base ACE's own) or "template"; `path` None where there is no file."""
        self.look_file = {"kind": kind, "path": path, "name": name, "wcid": wcid, "shipped": shipped,
                          "shown": self._shown()}

    def _reload_what(self):
        """(what to read again, "") or (None, why there is nothing to)."""
        look = self.look_file
        if self.target is None:
            return None, "Nothing is shown: show a look first"
        if look is None or look["shown"] != self._shown():
            return None, ("What is shown has no file to read again: it is a Setup or a model from the dat, "
                          "with nothing on disk behind it")
        if look["kind"] == "base":
            return None, (f"{look['name']} is one of Base ACE's own weenies, from the library that ships with "
                          "the toolkit: there is no file of yours to read again")
        if not look["path"]:
            return None, (f"{look['name']} has no file to read again: it is one of ACE's own, or not saved yet"
                          if look["kind"] == "weenie" else f"{look['name']} has no file to read again")
        return look, ""

    def _reload_said(self):
        """Light or grey Reload from disk, its tip saying why."""
        look, why = self._reload_what()
        self.reload_row.setEnabled(look is not None)
        self.reload_row.setToolTip(
            why if look is None else
            f"Read the look of {look['name']} again from {os.path.basename(look['path'])}, and the clothing "
            "mod's JSON it names: swaps and colours not saved are dropped. The libraries are not read again")

    def reload(self):
        """File ▸ Reload from disk: the look being worked on - the weenie's file, or the
        template's - read again and shown as opening it shows it, asking first when it has
        swaps or colours not saved, and keeping the camera and the tab shown. Says what it
        did; a file gone or unreadable is said and nothing shown changes. False when
        nothing was read."""
        look, _why = self._reload_what()
        if look is None:
            return False
        path, name = look["path"], os.path.basename(look["path"])
        template = req = None
        try:
            if look["kind"] == "template":
                template = tailor.read_template(path, look["shipped"]) if os.path.isfile(path) else None
                why = "the file is not there any more" if not os.path.isfile(path) else \
                    "it carries no template any more" if template is None else template.problem
                if template is not None and not template.problem:
                    why = ""
            else:
                req, why = looks.reread(path, look["wcid"])
        except Exception as exc:   # noqa: BLE001 - say why, never fail
            why = str(exc)
        if why:
            self.status.setText(f"Not read again: {name}: {why}")
            return False
        if self.unsaved_work() and not may_reload(self, f"The look of {look['name']}"):
            return False
        tab, row, shown = self.tabs.currentWidget(), self.shown_row, self._shown()
        framing = self.view.framing()
        self.want_mod.emit(self.mod_in_use())       # the mod's JSON, on the worker, before the look is asked for
        self.models_over, self.textures_over = {}, {}
        self.part = self.hand_pick = None
        if template is not None:
            said = self.open_template(template)
        else:
            said = self.wear_item(dict(req, path=path) if look["kind"] == "weenie" else req)
            if look["kind"] == "project":
                self.shown_row = row
                self._set_look_file("project", path, look["name"], look["wcid"])
                self._table_button()
        self.tabs.setCurrentWidget(tab)
        self.keep_framing = (shown, framing)
        self.read_again = f"Read again from {name}"
        self.status.setText(f"{self.read_again}: {said}")
        return True

    def _apply_text(self):
        """The look's weenie changed: File's rows and the line over the view follow (the tab's Save row
        names it, `apptab.py`)."""
        changed(self.services, self.pid)
        self._view_words()

    def _view_words(self):
        """The line over the 3D view: "Editing the look of <weenie>" for a look sent from the
        Weenie panel; before anything is shown, what to do first (with no dat, only to set one: no model can be drawn); else nothing."""
        src = self.source
        no_dat = not self.dat_path and not self.places.get(places.DAT)
        words = (f"Editing the look of {src['name']}" if src is not None else
                 places.to_begin() if no_dat and self.scene is None else
                 "Pick a model in the library on the left" if self.scene is None else "")
        self.view_line.setText(words)
        self.view_line.setVisible(bool(words))

    def _edits(self):
        """What is shown holds beyond the ClothingBase it is dressed in: (the
        model swaps, the texture swaps, the colour ranges added, the pieces a
        range was split into or given a set of its own)."""
        over = (dict(self.models_over), dict(self.textures_over))
        if self.target is not None and self.target[0] == "wear":
            w = self.target[1]
            return over + ([tuple(e) for e in w.get("extra") or ()],
                           {g: ps for g, ps in (w.get("pieces") or {}).items()
                            if len(ps) > 1 or any(p[2] is not None for p in ps)})
        col = self.colours or {}
        extra, held = [tuple(e) for e in col.get("extra") or ()], [tuple(e) for e in col.get("held") or ()]
        if held and extra[:len(held)] == held:
            extra = extra[len(held):]     # the ClothingBase's own, brought in by a Shade (WearPane._hold)
        return over + (extra, {})

    # ---- the window closing (core/unsaved.py): a look changed and not saved as a template ----
    def _look_key(self):
        return (self._shown(), repr(self._edits()))

    def unsaved_work(self):
        """The look shown, when it holds swaps, added colours or splits beyond its own
        ClothingBase and has not been saved as a template since; and a weenie's Translucency
        changed and not yet put on it (`translucency_edit`)."""
        if self.target is None:
            return []
        who = self.source["name"] if self.source is not None else "the model shown"
        if self._edits() != self.asis and self._look_key() != self.look_kept:
            return [f"the look of {who}, changed in the Appearance editor, not saved as a template"]
        if self.translucency_edit() is not None:
            return [f"the Translucency of {who}, changed in the Appearance editor, not put on it"]
        return []

    def translucency_edit(self):
        """The Translucency (PropertyFloat 76) to put on the weenie the look came from, or None: None
        with no weenie (the box only previews) and while the box shows what the weenie has, unset read
        as 0 - compared at the box's three places, so a weenie's own longer figure is never rewritten
        unless changed."""
        src = self.source
        if src is None:
            return None
        value = round(self.trans.value(), TRANS_DECIMALS)
        if value == round(float(src.get("translucency") or 0.0), TRANS_DECIMALS):
            return None
        return value

    def save_unsaved(self):
        """Save all cannot: a template takes a name and an id, and is made on the panel's
        worker (`save_template`). Says so; the window stays open for it."""
        if not self.unsaved_work():
            return []
        return ["the look changed in the Appearance editor is not saved: save it as a template there "
                "(Save, or Apply to the weenie), or Discard all"]

    def discard_unsaved(self):
        self.look_kept = self._look_key()

    def _plain_note(self, src):
        """The look shown as properties alone, when nothing a ClothingBase would hold has changed:
        the item, colouring or Shade picked. A Shade the weenie lacks is only given when one was
        picked."""
        wearing = self.target[0] == "wear"
        req = self.target[1] if wearing else (self.colours or {})
        shade = req.get("shade")
        if src.get("shade") is None and not shade:
            shade = None
        if wearing:
            return tailor.Note(src["name"], "wearable", req["cloth"], req.get("template"), shade)
        return tailor.Note(src["name"], "item", self.dressed, None, shade, setup=self.target[1],
                           base=req.get("base") if src.get("base") else 0)

    def _table_button(self):
        """"Use this table on the weenie" is off, and says why, while no effect table is in use."""
        tid, where = self.table_in_use() if self.index is not None else (0, "")
        self.fx_use.setEnabled(bool(tid))
        self.fx_use.setToolTip(
            (f"Set PhysicsEffectTable (DID 22) on the weenie this look belongs to to 0x{tid:08X} ({where}). "
             "Not saved: Save on the weenie's tab keeps it. The server tells the client of a "
             "PhysicsEffectTable only when it is not 0")
            if tid else "No effect table is in use: pick one under \"Effect table\" first")

    def use_table_on_weenie(self):
        """Set PhysicsEffectTable (PropertyDataId 22, `weenie_properties_d_i_d` type 22) on the
        weenie this look belongs to to the table in use (`table_in_use`), unsaved, through the
        handoff's `send_look`; nothing else on it is touched. Refused, with the reason: the look came from no weenie, another weenie is open, or the one open
        is read-only or there is none (the "Nothing was changed" window). Says what was set,
        on which weenie, that it is not saved, and what it replaced.

        Why only a table that is not 0: ACE tells the client of an object's effect table only
        when PhysicsTableId is not 0 (`WorldObject_Networking.cs:479-480` sets the PeTable flag,
        `:352-353` writes it; ACEmulator/ACE @ aadedb3), so setting one is how a
        creature is given effects its kinds can play."""
        def no(why):
            self.status.setText(why)
            return why
        tid, where = self.table_in_use()
        if not tid:
            return no("No effect table is in use: pick one under \"Effect table\" first")
        src, handoff = self.source, self.services.get("handoff")
        if src is None:
            return no("Nothing here came from a weenie: use \"Edit appearance\" on a weenie's tab")
        missing = self.no_weenie_to_take(handoff, warn=True)
        if missing:
            return no(missing)
        if handoff.fetch_weenie() != src["wcid"]:
            return no(f"{src['name']} is not open in a weenie tab any more: open it "
                      "first")
        state = handoff.fetch_weenie_state() or {}
        was = state.get("effects") or 0
        if was == tid:
            return no(f"{src['name']} already has PhysicsEffectTable 0x{tid:08X}: nothing was changed")
        got = handoff.send_look({"name": src["name"], "source": "the Appearance editor",
                                  "rows": [("weenie_properties_d_i_d", 22, tid)]})
        if not got.startswith("Set "):
            return no(got)
        src["effects"] = tid
        self._table_button()
        replaced = f"replacing 0x{was:08X}" if was else "it had none"
        return no(f"Set PhysicsEffectTable to 0x{tid:08X} ({where}) on {src['name']} ({replaced}) - not "
                  "saved yet: Save on the weenie's tab keeps it")

    def no_weenie_to_take(self, handoff, warn=False):
        """Why the Weenie panel cannot take a look now, or "": nothing open there,
        or what is open is read-only (ACE's own, a PCAP weenie, a template opened
        as one). With `warn`, the warning window says so first - every time: it
        is never turned off (his) and is not one of core.prompts' questions."""
        state = handoff.fetch_weenie_state() if handoff is not None else None
        if state is None:
            why = ("No weenie is open in a tab, so there is nothing to put this look on.\n\n"
                   "Open one of your own weenies there first - or make one with \"Edit New\" - "
                   "then try again.")
        elif state.get("read_only"):
            why = (f"{state.get('whose') or state['name']} ({state['name']}) is open read-only in its weenie "
                   "tab: it cannot be changed.\n\nMake a copy of your own first with \"Edit New\" or "
                   "\"Save as…\" there, then try again.")
        else:
            return ""
        said = NOTHING_CHANGED + ": " + why.split("\n\n")[0]
        if warn:
            self.warn(NOTHING_CHANGED + ". " + why)
        return said

    def _own_cid(self):
        """The ClothingBase in the mod's folder made for the weenie whose look is shown, or
        0: a template there under the weenie's name that is the one Save
        made for it this time it was sent, or the one it wears already
        (sent again after a save, or on another day). Never a template of
        another name, which other weenies may wear - nor one that took the
        made id after that file was removed."""
        src = self.source
        if src is None:
            return 0
        return next((t.note.cloth for t in self.templates_staged if t.note.name == src["name"]
                     and t.note.cloth in (src.get("made"), src.get("cloth"))), 0)
