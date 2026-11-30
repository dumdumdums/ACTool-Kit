"""The look a weenie or a file gave the Appearance editor: shown from the Weenie
panel's "Edit appearance" (`wear_item`), File's rows, File > Reload from disk,
the unsaved look at closing, "Apply to <weenie>", "Use this table on the
weenie", and the server offered the weenie's own ClothingBase.
A mixin of `ModelsPanel` (view.py), moved from it as it was.
"""
import os
from core import handoff as handoff_names, pathsay
from core.dat import tailor
from core.fileact import changed, may_reload
from core.weenie import appearance as looks
from .common import NO_EDITS, NOTHING_CHANGED


class WeenieLook:
    """A weenie's look: shown, read again, and applied back to it."""

    def wear_item(self, req):
        """Show a look - from this panel's list, from a template, or from the
        Weenie panel's "Edit appearance" through the handoff (a weenie's
        ClothingBase, PaletteTemplate and Shade, with its Setup and "wcid"):
        an item on a body, or, for a weenie that is not worn or has no look
        for any body, its own Setup dressed. A weenie's look is remembered as
        the one "Apply to weenie" goes back to. Before the dat is read it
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
        if req.get("wcid"):
            self.source = dict(req, name=who)
        setup = req.get("setup")
        body = None
        if req.get("cloth") and (req.get("worn", True) or not setup):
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

    def file_rows(self):
        """File's rows for this panel (core/filemenu.py): Save as template… (Ctrl+S), or
        on the Templates tab its Save template (Ctrl+S, the Name and ClothingBase there)
        and Put template on server; then "Apply to <weenie>" for a look opened from one."""
        if self.tabs.currentWidget() is self.templates:
            rows = [(self.templates.save, "save"), self.templates.publish]
        else:
            rows = [(self.save_b, "save")]
        self._reload_said()
        return rows + [None, self.apply_b, (self.reload_row, "reload")]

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
        if look["kind"] == "template" and look["shipped"] is True:
            return None, f"The template {look['name']} ships with the toolkit: there is no file of yours to read again"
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
        src = self.source
        self.apply_b.setVisible(src is not None)
        self.apply_b.setText(f"Apply to {src['name']}" if src is not None else "Apply to weenie")
        changed(self.services, "models")
        self._view_words()

    def _view_words(self):
        """The line over the 3D view: "Editing the look of <weenie>" for a look sent from the
        Weenie panel; before anything is shown, what to do first; else nothing."""
        src = self.source
        words = (f"Editing the look of {src['name']}" if src is not None else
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
        return over + ([tuple(e) for e in (self.colours or {}).get("extra") or ()], {})

    # ---- the window closing (core/unsaved.py): a look changed and not saved as a template ----
    def _look_key(self):
        return (self._shown(), repr(self._edits()))

    def unsaved_work(self):
        """The look shown, when it holds swaps, added colours or splits beyond its own
        ClothingBase and has not been saved as a template since."""
        if self.target is None or self._edits() == self.asis or self._look_key() == self.look_kept:
            return []
        who = self.source["name"] if self.source is not None else "the model shown"
        return [f"the look of {who}, changed in the Appearance editor, not saved as a template"]

    def save_unsaved(self):
        """Save all cannot: a template takes a name and an id, and is made on the panel's
        worker (`save_template`). Says so; the window stays open for it."""
        if not self.unsaved_work():
            return []
        return ["the look changed in the Appearance editor is not saved: save it as a template there "
                "(Save, or Apply to the weenie), or Discard all"]

    def discard_unsaved(self):
        self.look_kept = self._look_key()

    def apply_to_weenie(self):
        """Put what is shown on the weenie it was opened from. Unchanged but
        for the item, colouring or Shade picked, it sets those properties and
        makes nothing. Changed - a swap, an added range, a split - it is first
        saved as a template under the weenie's name (over the one made for it
        before, never over one of another name), then given to the weenie, offered to the server, and the
        Weenie panel shown. Says what it did, when it did not start a save."""
        def no(why):
            self.status.setText(why)
            return why
        src, handoff = self.source, self.services.get("handoff")
        if src is None:
            return no("Nothing here came from a weenie: use \"Edit appearance\" in the Weenie panel")
        missing = self.no_weenie_to_take(handoff, warn=True)
        if missing:
            return no(missing)
        if self.target is None or self.scene is None or self.target[0] == "gfx":
            return no("Nothing is shown to apply: pick a wearable or a Setup first")
        if handoff.fetch_weenie() != src["wcid"]:
            return no(f"{src['name']} is not the weenie open in the Weenie panel any more: open it "
                      "there first")
        wearing = self.target[0] == "wear"
        if wearing and not self.target[1].get("cloth"):
            return no("The body wears nothing to apply: pick a wearable")
        if not wearing and src.get("setup") and self.target[1] != src["setup"]:
            return no(f"This is Setup 0x{self.target[1]:08X}, not {src['name']}'s 0x{src['setup']:08X}: "
                      "a weenie given another Setup needs its MotionTable and the rest too - use a "
                      "template's \"New weenie…\" for that")
        if self._edits() != self.asis:
            # A change makes a ClothingBase for this weenie alone: a new id,
            # or the one made for it before - by this button, or staged under
            # the weenie's name and worn by it already. Never a template that
            # other weenies may wear.
            self._fill_templates()
            cid = self._own_cid() or self.free_id
            self.applying = True
            said = self.save_template(src["name"], f"0x{cid:08X}" if cid else "")
            if said:
                self.applying = False
            return said
        # nothing a ClothingBase would hold has changed: the properties alone.
        # A Shade the weenie lacks is only given when one was picked.
        req = self.target[1] if wearing else (self.colours or {})
        shade = req.get("shade")
        if src.get("shade") is None and not shade:
            shade = None
        if wearing:
            note = tailor.Note(src["name"], "wearable", req["cloth"], req.get("template"), shade)
        else:
            note = tailor.Note(src["name"], "item", self.dressed, None, shade, setup=self.target[1],
                               base=req.get("base") if src.get("base") else 0)
        said = handoff.send_look({"name": src["name"], "source": "the Appearance editor", "rows": note.properties()})
        handoff.open_panel(handoff_names.WEENIE)
        return no(said)

    def _table_button(self):
        """"Use this table on the weenie" is off, and says why, while no effect table is in use."""
        tid, where = self.table_in_use() if self.index is not None else (0, "")
        self.fx_use.setEnabled(bool(tid))
        self.fx_use.setToolTip(
            (f"Set PhysicsEffectTable (DID 22) on the weenie this look belongs to to 0x{tid:08X} ({where}). "
             "Not saved: Save in the Weenie panel keeps it. The server tells the client of a "
             "PhysicsEffectTable only when it is not 0")
            if tid else "No effect table is in use: pick one under \"Effect table\" first")

    def use_table_on_weenie(self):
        """Set PhysicsEffectTable (PropertyDataId 22, `weenie_properties_d_i_d` type 22) on the
        weenie this look belongs to to the table in use (`table_in_use`), unsaved, through the
        handoff "Apply to weenie" uses; nothing else on it is touched. Refused, with the reason,
        where "Apply" is: the look came from no weenie, another weenie is open, or the one open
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
            return no("Nothing here came from a weenie: use \"Edit appearance\" in the Weenie panel")
        missing = self.no_weenie_to_take(handoff, warn=True)
        if missing:
            return no(missing)
        if handoff.fetch_weenie() != src["wcid"]:
            return no(f"{src['name']} is not the weenie open in the Weenie panel any more: open it "
                      "there first")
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
                  "saved yet: Save in the Weenie panel keeps it")

    def no_weenie_to_take(self, handoff, warn=False):
        """Why the Weenie panel cannot take a look now, or "": nothing open there,
        or what is open is read-only (ACE's own, a PCAP weenie, a template opened
        as one). With `warn`, the warning window says so first - every time: it
        is never turned off (his) and is not one of core.prompts' questions."""
        state = handoff.fetch_weenie_state() if handoff is not None else None
        if state is None:
            why = ("No weenie is open in the Weenie panel, so there is nothing to put this look on.\n\n"
                   "Open one of your own weenies there first - or make one with \"Edit New\" - "
                   "then try again.")
        elif state.get("read_only"):
            why = (f"{state.get('whose') or state['name']} ({state['name']}) is open read-only in the Weenie "
                   "panel: it cannot be changed.\n\nMake a copy of your own first with \"Edit New\" or "
                   "\"Save as…\" there, then try again.")
        else:
            return ""
        said = NOTHING_CHANGED + ": " + why.split("\n\n")[0]
        if warn:
            self.warn(NOTHING_CHANGED + ". " + why)
        return said

    def _own_cid(self):
        """The staged ClothingBase made for the weenie whose look is shown, or
        0: a staged template under the weenie's name that is the one "Apply to
        weenie" made for it this time it was sent, or the one it wears already
        (sent again after a save, or on another day). Never a template of
        another name, which other weenies may wear - nor one that took the
        made id after that file was removed."""
        src = self.source
        if src is None:
            return 0
        return next((t.note.cloth for t in self.templates_staged if t.note.name == src["name"]
                     and t.note.cloth in (src.get("made"), src.get("cloth"))), 0)

    def _offer_server(self, t):
        """Offer one staged template to the server (`publish_template`: one
        file, after a question) and say in a few words how it then stands:
        put there, updated, not updated (differs), not put there."""
        if not self.mod_folder or not os.path.isdir(self.mod_folder):
            return ("no mod folder - it is staged, not on the server: set Folders ▸ Clothing mod folder "
                    "and put it there before the weenie is used")
        cid = t.note.cloth
        was = tailor.state(self.staging, self.mod_folder, cid)
        said = self.publish_template(t)
        now = tailor.state(self.staging, self.mod_folder, cid)
        if now == "on the server":
            return {"not on the server": "put there", "differs from the server's": "updated"}.get(
                was, "already the same")
        if now == "differs from the server's":
            return "not updated (differs)"
        if said.startswith("Not put on the server: "):
            return "not put there - " + said[len("Not put on the server: "):]
        return "not put there"

    def _give(self, t, path):
        """A look saved for "Apply to weenie": offer the file to the server first, give the
        weenie its properties together with how the file then stands there, show
        the Weenie panel, and say what was written where."""
        handoff = self.services.get("handoff")
        if self.source is not None:
            self.source["made"] = t.note.cloth
        # the question first (No: the look is still applied and is not on the server; closed,
        # by X or Escape: nothing is applied), then the look goes to the weenie with how it stands
        self.put_cancelled = False
        offered = self._offer_server(t)
        if self.put_cancelled:
            # the question was closed (X, Escape): the whole Apply is cancelled, the weenie is
            # left as it was; the ClothingBase file stays staged
            said = (f"Cancelled: {self.source['name'] if self.source is not None else t.note.name} was not "
                    f"changed. The look is saved as 0x{t.note.cloth:08X} in {pathsay.said(self.staging)}; "
                    "Apply again to give it to the weenie")
            self.templates.said.setText(said)
            self.status.setText(said)
            return
        got = handoff.send_look({"name": t.note.name, "rows": t.note.properties(),
                                 "written": {"cloth": t.note.cloth, "folder": self.staging},
                                 "on_server": self._server_fact(t)})
        weenie = self.source["name"] if self.source is not None else t.note.name
        given = (f"{weenie} given ClothingBase 0x{t.note.cloth:08X}"
                 + (" - not saved" if "not saved" in got else ""))
        if not ("not saved" in got or "already has the look" in got or "already points at it" in got):
            given += f" ({got})"          # the Weenie panel did not take it: say why
        said = (f"Saved 0x{t.note.cloth:08X}  {os.path.basename(path)} in {pathsay.said(self.staging)}; {given}; "
                f"on the server: {offered}")
        self.templates.said.setText(said)
        self.status.setText(said)
        handoff.open_panel(handoff_names.WEENIE)
