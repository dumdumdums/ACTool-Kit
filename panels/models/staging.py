"""The Appearance editor's clothing mod and templates: the mod's folder and its
tick box, the staging folder, the Templates tab filled, a template saved,
opened, used on the open weenie, made a new weenie, or put on the server.
A mixin of `ModelsPanel` (view.py), moved from it as it was.
"""
import os
from core import pathsay, places, projectfolders, safewrite, settings, templateproject
from core.dat import modjson, tailor
from .common import ALL_SETUPS, ALL_WEARABLES, K, mod_file_ids, PROJECT, shown_state
from .templates import filed


class Staging:
    """The clothing mod's folder and the templates staged for it."""

    # ---- the clothing mod --------------------------------------------------------
    def mod_in_use(self):
        return self.mod_folder if self.use_mod.isChecked() and self.mod_folder else ""

    def set_mod_folder(self, path):
        """Set the mod's folder (the Folders menu's place), asking first when it
        is where templates are staged. Returns whether it was taken."""
        text = self.places.question(places.MOD, path)
        if text is not None and not self.confirm("The staging folder is the mod's", text):
            return False
        self.places.set(places.MOD, path)          # heard by _place_changed
        return True

    def _mod_folder(self, path):
        self.mod_folder = path
        self._say_where()
        if not self.use_mod.isChecked():
            self.use_mod.setChecked(True)     # asks for it
        elif self.index is not None:
            self.want_mod.emit(self.mod_in_use())
        self._fill_templates()

    def _use_mod(self, on):
        settings.save_value(K + "usemod", bool(on))
        self._say_where()
        if self.index is not None:
            self.want_mod.emit(self.mod_in_use())

    def _mod_read(self, got):
        """The mod read again: who wears what changes, and so may the item shown."""
        if self.index is None:
            return
        self.index["clothing"] = got["clothing"]
        self.wear.set_fits(got["clothing"])
        self.facts = None             # who uses a texture
        self._show_mod(got)
        self._fill_templates()
        if self.mode.currentData() == ALL_WEARABLES:
            self._mode()
        if self.target is not None and self.target[0] == "wear":
            self._ask()

    def _show_mod(self, got):
        self.mod = got
        self.wear.from_mod = set(got["ids"])
        self.wear.from_mod |= set(got.get("staged", ()))    # templates, worn by a weenie or not
        if not got["folder"]:
            self.mod_tip = ""
            self._say_where()
            return
        tip = [got["said"], f"Read from {modjson.json_dir(got['folder'])}"]
        if got["new"]:
            tip.append("New ClothingBases: " + ", ".join(f"0x{c:08X}" for c in got["new"][:20])
                       + (" …" if len(got["new"]) > 20 else ""))
        for name, why, does in got["problems"][:30]:
            tip.append(f"{name or 'the folder'}: {why} - {does}")
        if len(got["problems"]) > 30:
            tip.append(f"… and {len(got['problems']) - 30} more")
        self.mod_tip = "\n".join(tip)
        self._say_where()

    def from_mod(self, cid):
        """How the mod changes a ClothingBase, said for the status line, or ""."""
        if cid in self.mod.get("staged", ()):
            return " (a template's ClothingBase: on the server only once it is put there)"
        if cid in self.mod["new"]:
            return " (a new ClothingBase, from the clothing mod's JSON)"
        if cid in self.mod["ids"]:
            return " (the clothing mod's JSON merged over the dat's)"
        return ""

    # ---- templates ---------------------------------------------------------------
    def set_staging_folder(self, path):
        """Save templates into this folder from now on (the Folders menu's place).
        One that is where the mod reads is taken only if he says so. Returns
        whether it was taken."""
        text = self.places.question(places.STAGING, path)
        if text is not None and not self.confirm("The staging folder is the mod's", text):
            return False
        self.places.set(places.STAGING, path)      # heard by _place_changed
        return True

    def _staging_folder(self, path):
        self.staging = path
        self._fill_templates()
        if self.index is not None:
            self.want_staging.emit(path)

    def _projects_changed(self, _what):
        self._fill_templates()
        # the project library names the current project, and lists its weenies:
        # another project, or its folders changed, is read again
        for combo in (self.mode, self.donor_mode):
            combo.setItemText(combo.findData(PROJECT), self._project_words())
        self.shelf_asked.pop(PROJECT, None)
        if self.mode.currentData() == PROJECT:
            self._mode()
        if self.donor_mode.currentData() == PROJECT:
            self._donor_mode()

    def copy_to_project(self, t):
        """Copy a staged template's file into the templates folder's clothing mods
        folder, where every look kept as a template is listed under
        "Templates folder". One already there under that name is replaced only on a
        yes. The staged file stays. Says what it did."""
        name = os.path.basename(t.path)
        try:
            with open(t.path, encoding="utf-8-sig") as f:
                text = f.read()
            where = templateproject.folder(self.projects, projectfolders.CLOTHING)
            there = os.path.join(where, name) if where else None
            if there and os.path.exists(there):
                if not self.confirm("Replace the template", f"{name} is already in the templates folder. "
                                                            "Replace it?"):
                    return self._say_template("Not copied: the file in the templates folder was left")
                safewrite.write_text(there, text)
                path, tpl = there, self.projects.template()
            else:
                path, tpl = templateproject.save_file(self.projects, projectfolders.CLOTHING, name, text,
                                                      "Not copied to the templates folder")
        except (OSError, UnicodeDecodeError, templateproject.TemplateError) as exc:
            return self._say_template(str(exc) if isinstance(exc, templateproject.TemplateError)
                                      else f"Not copied to the templates folder: {exc}")
        self._fill_templates()
        return self._say_template(f"Copied {t.note.name or name} into the templates folder: {pathsay.said(path)}")

    def _say_template(self, said):
        self.templates.said.setText(said)
        return said

    def _fill_templates(self):
        """The staged templates, each with how it stands against the server's,
        then the shipped ones; and the next free id offered for a new one."""
        staged = self.templates_staged = tailor.listing(self.staging)
        projects = getattr(self, "projects", None)
        where = templateproject.folder(projects, projectfolders.CLOTHING)
        shared = tailor.listing(where, shipped=tailor.PROJECT) if where else []
        self.templates.fill(staged + shared + tailor.shipped(),
                            {t.path: shown_state(tailor.state(self.staging, self.mod_folder, t.note.cloth))
                             for t in staged if t.cloth is not None})
        live = tailor.same_folder(self.staging, self.mod_folder)
        name = os.path.basename(os.path.normpath(self.staging)) if self.staging else ""
        carried = getattr(self.places, "staging_said", "")      # the old default's files, copied once
        self.templates.staging_label.setText(
            ("Saved into: " + name if name else "No staging folder: " + places.hint(places.STAGING))
            + ("  -  the mod's own folder: a Save is live" if live else "")
            + (("  -  " + carried) if carried else ""))
        self.templates.staging_label.setToolTip(self.staging + ("\n" + carried if carried else ""))
        used = set(self.index["clothing"]) if self.index is not None else set()
        used |= {t.note.cloth for t in staged}
        used |= mod_file_ids(self.mod_folder)
        # A save goes over the staged template being worked on: the one open
        # in the workshop, or the one last saved from what is shown - a
        # creature's Setup, or an item still worn under its first id.
        shown = self._shown()
        mine = next((t for t in staged if shown == ("wear", t.note.cloth)), None)
        if mine is None and self.editing is not None and self.editing[0] == shown:
            mine = next((t for t in staged if t.note.cloth == self.editing[1]), None)
        self.free_id, said = self.next_cloth_id(used)
        self.templates.cid_from.setText(said)
        self.mine = mine
        offer = mine.note.cloth if mine is not None else self.free_id
        self.templates.cid.setText(f"0x{offer:08X}" if offer else "")
        if mine is not None and mine.path != self.named_for:
            self.templates.name.setText(mine.note.name)
        self.named_for = mine.path if mine is not None else None

    def next_cloth_id(self, used):
        """(the ClothingBase id offered for a new template, where it came from in words):
        the current project's ClothingBase range when it has one, else one past the highest id in use."""
        projects = getattr(self, "projects", None)
        name = projects.current() if projects is not None else None
        why = "no project is current"
        if name:
            try:
                used = set(used) | {h[0] for h in projects.clothing_held()}
                c, r = projects.next_clothing_id(name, used)
            except Exception as err:           # a project list that cannot answer: the old rule, said
                c, r, why = None, None, str(err)
            else:
                if c is not None:
                    return c, (f"Next free in {name}'s ClothingBase range 0x{r.first:08X} to 0x{r.last:08X}")
                why = (f"{name}'s ClothingBase ranges are full" if projects.registry.get(name).clothing_ranges
                       else f"{name} has no ClothingBase range")
        try:
            return tailor.next_id(used), f"One past the highest ClothingBase id in use ({why})"
        except tailor.TailorError:
            return 0, f"No ClothingBase id is left for the mod to add ({why})"

    def _shown(self):
        """What the workshop shows, as a template is saved from it: ("wear",
        the ClothingBase worn), ("setup", the Setup), or None."""
        if self.target is None:
            return None
        if self.target[0] == "wear":
            return ("wear", self.wear.cloth())
        return (self.target[0], self.target[1])

    def save_template(self, name, cid_text, ask_over=True):
        """Save what is shown as a template in the staging folder: an item on
        a body with its pieces, added colours and swaps, or a Setup coloured as
        a creature. Made and written on the worker's thread. Returns what it
        said when it did not ask for anything."""
        def no(why):
            self.templates.said.setText(why)
            self.status.setText(why)
            return why
        if self.index is None or self.target is None or self.scene is None:
            return no("Nothing is shown to save: pick a wearable or a Setup first")
        if self.target[0] == "gfx":
            return no("A model on its own cannot be a template: pick a Setup or a wearable")
        if not name:
            return no("Give the template a name")
        try:
            cid = int(cid_text, 16)
        except ValueError:
            return no(f"{cid_text or 'Nothing'} is not a ClothingBase id in hex")
        there = next((t for t in tailor.listing(self.staging) if t.note.cloth == cid), None)
        # Over a file already there it asks; Apply to weenie goes over the ClothingBase made for that weenie
        # without, as it always did
        if there is not None and (there.note.name != name or (ask_over and not self.applying)) and not self.confirm(
                "Save over a template", f"0x{cid:08X} is already \"{there.note.name}\" in the staging "
                f"folder ({os.path.basename(there.path)}).\n\nSave "
                + (f"\"{name}\" over it?" if there.note.name != name else "what is shown over it?")):
            return no("Not saved")
        opened = self.opened[1] if self.opened is not None and self.opened[0] == self._shown() else None
        req = {"folder": self.staging, "cid": cid, "name": name, "opened": opened,
               "models": dict(self.models_over),
               "textures": dict(self.textures_over), "own_parts": list(self.scene.part_ids)}
        if self.target[0] == "wear":
            if not self.target[1].get("cloth"):
                return no("The body wears nothing to save: pick a wearable")
            req["wear"] = dict(self.target[1])
        else:
            req["creature"] = dict(self.colours or self.wear.request())
        self.templates.said.setText("Saving…")
        self.want_save.emit(req)
        return ""

    def _template_saved(self, got):
        applying, self.applying = self.applying, False
        if got.get("problem"):
            self.templates.said.setText(f"Not saved: {got['problem']}")
            self.status.setText(self.templates.said.text())
            return
        self.editing = (self._shown(), got["cid"])    # saved again, it goes over this one
        self.look_kept = self._look_key()
        self._fill_templates()
        self.templates.pick(got["path"])
        live = tailor.same_folder(self.staging, self.mod_folder)
        self.templates.said.setText(
            f"Saved \"{got['name']}\" as 0x{got['cid']:08X} in {pathsay.said(got['path'])} (listed under "
            "Your templates)"
            + (" - in the mod's folder: live on the server" if live else
               " - not on the server until you put it there"))
        self.status.setText(self.templates.said.text())
        t = next(t for t in self.templates_staged if t.note.cloth == got["cid"])
        if applying:
            self._give(t, got["path"])
        elif tailor.state(self.staging, self.mod_folder, got["cid"]) == "differs from the server's":
            # saved over a template the server has: its copy there is now old,
            # and he is asked whether to put this one there instead
            said = self.templates.said.text() + "; on the server: " + self._offer_server(t)
            self.templates.said.setText(said)
            self.status.setText(said)

    def quick_save(self):
        """Save what is shown as a template without going to the Templates
        tab. A look sent from a weenie whose own ClothingBase is staged already
        (made by "Apply to weenie") goes over that file with no question: the
        JSON alone, the weenie left as it is. Otherwise a name is asked for,
        starting from the template being worked on: kept, the save goes over
        that template; changed, it makes a new one under the next free id."""
        self._fill_templates()            # which template, and which id, for what is shown now
        own = self._own_cid() if self.source and self._shown() == self.source.get("shown") else 0
        if own:
            self.templates.name.setText(self.source["name"])
            self.templates.cid.setText(f"0x{own:08X}")
            return self.save_template(self.source["name"], self.templates.cid.text(), ask_over=False)
        mine = self.mine
        name = self.ask_name(mine.note.name if mine is not None else self.templates.name.text().strip())
        if name is None:
            self.status.setText("Not saved")
            return "Not saved"
        cid = mine.note.cloth if mine is not None and name == mine.note.name else self.free_id
        self.templates.name.setText(name)
        self.templates.cid.setText(f"0x{cid:08X}" if cid else "")
        return self.save_template(name, self.templates.cid.text())

    def open_template(self, t):
        """Show a template in the workshop: a wearable on a body in its
        PaletteTemplate and Shade, a creature's Setup with its colours and
        swaps, anything else as its Setup."""
        n = t.note
        self.source = None            # a template is not the weenie's look any more
        self._apply_text()
        said = self.show_note(n, t.cloth)
        shown = ("wear", n.cloth) if n.kind == "wearable" else ("setup", n.setup)
        # saved from here, the template keeps its kind and its other rows
        # (tailor.carried); picking anything else forgets it
        self.opened = (shown, n)
        if not t.shipped and t.cloth is not None:
            # a staged template: saved again from here, it goes over itself
            self.editing = (shown, n.cloth)
        self.templates.said.setText(said)
        self._fill_templates()
        # The boxes follow what is open now, from the template itself and not
        # from what the workshop shows: it shows the new look only once the
        # worker has answered, and until then asks for the old one's template.
        # A staged template with a ClothingBase of its own is saved over itself
        # (its name and id); any other - shipped, shared, or with no id - is
        # saved as a new template under the next free id, named as it is here
        # (a shipped name without its folders).
        own = not t.shipped and t.cloth is not None and bool(t.path)
        self.templates.name.setText(n.name or "" if own else (filed(t)[1] or n.name or ""))
        self.templates.cid.setText(f"0x{n.cloth:08X}" if own else
                                   (f"0x{self.free_id:08X}" if self.free_id else ""))
        self.named_for = t.path if own else None
        self._set_look_file("template", t.path, n.name or os.path.basename(t.path), shipped=t.shipped)
        return said

    def show_note(self, n, cloth=None):
        """Show what a note names - a template's, or a weenie's own look: a
        wearable on a body, else its Setup, dressed in `cloth` (a creature
        template's own ClothingBase, read already) or in the ClothingBase it
        names, which the worker has. Says what it did."""
        if n.kind == "wearable" and n.cloth:
            return self.wear_item({"cloth": n.cloth, "template": n.template, "shade": n.shade,
                                   "name": f'"{n.name}"'})
        if not n.setup:
            return f"\"{n.name}\" has nothing to show here: no ClothingBase for a body and no Setup"
        if self.index is not None and n.setup not in self.index["setups"]:
            return f"\"{n.name}\": its Setup 0x{n.setup:08X} is not in this dat"
        if self.mode.currentData() == ALL_WEARABLES:
            # the wearables' list has no Setups: a Setup shown lists them (a
            # weenie picked from a library leaves its library listed)
            self.mode.setCurrentIndex(self.mode.findData(ALL_SETUPS))
        self.show_target("setup", n.setup)
        self.awaited = None
        if n.kind == "creature" and cloth is not None:
            self._dress_creature(n, cloth.effects.get(n.setup, []),
                                 next(iter(cloth.subpalettes.values()), []))
        elif n.cloth:
            # the dat's own ClothingBase, on a creature or on an item's own
            # model - ACE dresses any object the same way: the worker has it
            self.awaited = n
            self.want_look.emit({"cloth": n.cloth, "setup": n.setup, "template": n.template})
        return f"\"{n.name}\" shown: Setup 0x{n.setup:08X}"

    def _dress_creature(self, n, effect, groups):
        """The Setup shown, with a creature template's swaps and colours on it."""
        self.models_over = {part: model for part, model, _s in effect}
        self.textures_over = {(part, old): new for part, _m, swaps in effect for old, new in swaps}
        self.colours = self.wear.load_creature(groups, n.shade, n.base)
        self.dressed, self.asis = n.cloth, self._edits()    # dressed so, nothing is changed yet
        self._ask(new_target=True)

    def _look(self, got):
        """A creature's ClothingBase has come from the worker: dress the Setup
        with it, if that template is still the one shown."""
        n, self.awaited = self.awaited, None
        if (n is None or got.get("cloth") != n.cloth or got.get("setup") != n.setup
                or self.target != ("setup", n.setup)):
            return
        if got.get("effect") is None:
            self.templates.said.setText(
                f"\"{n.name}\" shown bare: ClothingBase 0x{n.cloth:08X} has no look for its Setup "
                f"0x{n.setup:08X}, so ACE applies none of it")
            self.status.setText(self.templates.said.text())
            return
        # with neither a PaletteTemplate nor a Shade, ACE sends none of the
        # ClothingBase's ranges (WorldObject_Networking.cs:940)
        ranged = n.template is not None or n.shade is not None
        self._dress_creature(n, got["effect"], got["groups"] if ranged else [])

    def use_template(self, t):
        """Put a template's look on the weenie open in the Weenie panel."""
        handoff = self.services.get("handoff")
        missing = self.no_weenie_to_take(handoff, warn=True)
        if missing:
            said = missing
        else:
            warning = put = None
            on_server = None                  # nothing known: no ClothingBase of the mod's to put
            if t.cloth is not None and not t.shipped:
                on_server = self._server_fact(t)
                if on_server is not True:
                    warning = (f". Its ClothingBase 0x{t.note.cloth:08X} is not on the server as staged: "
                               "put it there before the weenie is used")
                    if not self.mod_folder or not os.path.isdir(self.mod_folder):
                        on_server = None      # no mod folder set: no question, nothing known
                        warning += " (set the mod's folder first: Folders ▸ Clothing mod folder)"
                    else:
                        # asked first, with Put on server's own question, then the look
                        # goes to the weenie knowing the answer; a no keeps the warning
                        put, declined = self._put_on_server(t)
                        if self.put_cancelled:     # the question closed: the weenie is left as it is
                            said = "Cancelled: the weenie is unchanged"
                            self.templates.said.setText(said)
                            return said
                        on_server = self._server_fact(t)
                        if not declined:
                            warning = None
            said = handoff.send_look({"name": t.note.name, "rows": t.note.properties(),
                                      "on_server": on_server})
            if warning:
                said += warning
            elif put:
                said += ". " + put
        self.templates.said.setText(said)
        return said

    def _server_fact(self, t):
        """What the Weenie panel is told of a template's ClothingBase: True when the
        staged file is on the server as staged, "differs" when the server has an
        older copy of it, False when it is not there, None when nothing can be
        said (no mod folder set, so no question was or could be asked)."""
        if not self.mod_folder or not os.path.isdir(self.mod_folder):
            return None
        return {"on the server": True, "differs from the server's": "differs"}.get(
            tailor.state(self.staging, self.mod_folder, t.note.cloth), False)

    def new_weenie(self, t):
        """A new weenie with a template's look, made in the Weenie panel: a copy
        of the weenie the template came from, or of the one open there."""
        handoff = self.services.get("handoff")
        if handoff is None:
            said = "No Weenie panel to make it in"
        else:
            said = handoff.send_new_weenie({"name": t.note.name, "rows": t.note.properties(),
                                            "wcid": t.note.wcid})
        self.templates.said.setText(said)
        return said

    def publish_template(self, t):
        """Copy one staged template into the mod's folder, where it is live at
        once - after he has seen the file and where it goes, and agreed."""
        said, _ = self._put_on_server(t)
        self.templates.said.setText(said)
        self._fill_templates()
        return said

    def _put_on_server(self, t):
        """The one path that writes to the mod's folder: (what to say, whether
        he said no). Asks first; "Put on server" and "Use on the open weenie"
        both come here."""
        cid, name = t.note.cloth, modjson.file_name(t.note.cloth)
        self.put_cancelled = False
        if not self.mod_folder or not os.path.isdir(self.mod_folder):
            return "Set the mod's folder first: Folders ▸ Clothing mod folder", False
        where = modjson.json_dir(self.mod_folder)
        was = tailor.state(self.staging, self.mod_folder, cid)
        # What a weenie then shows, for the line on taking it back: the dat's
        # own ClothingBase of that id when the dat has one that the mod did not
        # add, else none.
        dats = (self.index is not None and cid in self.index["clothing"]
                and cid not in (self.mod.get("new") or ()))
        shows = ("the game's own ClothingBase of that id" if dats else
                 "no look from it, as the client dat has no ClothingBase of that id"
                 if self.index is not None else
                 "the game's own ClothingBase of that id if the client dat has one, otherwise no look from it")
        # Read from the mod's source, not tried in game (CustomClothingBase-main):
        # JsonFileWatcher.cs:13-22 hooks only Changed, so a deleted file raises
        # nothing and the cache is kept until @clear-clothing-cache
        # (PatchClass.cs:166-170, 339-358) or another json there changes; a json
        # is used only while its file exists (PatchClass.cs:26, GetReaderForFile).
        undo = (f"To take it back: delete {name} from that folder, then type @clear-clothing-cache "
                f"in game (the server does not notice a deleted file by itself); a weenie using it then shows {shows}.")
        text = (f"Copy {name} (\"{t.note.name}\", ClothingBase 0x{cid:08X}) into\n{where}\n\n"
                + ("That folder is not there yet: it is made, as the mod reads only its json folder.\n\n"
                   if not os.path.isdir(where) else "")
                + ("It replaces the file the server has now. " if was == "differs from the server's" else "")
                + "The server reads it at once.\n" + undo + "\n\nPut it on the server?")
        if was == "on the server":
            return f"{name} is already on the server as staged", False
        self.cancelled_ask = False
        if not self.confirm("Put on server", text):
            # the window closed (X, Escape) is neither: the caller that goes on to apply
            # a look reads `put_cancelled` and stops
            self.put_cancelled = self.cancelled_ask
            return ("Cancelled: the question was closed, nothing was put on the server"
                    if self.put_cancelled else "Not put on the server"), True
        try:
            said = f"{name} put on the server: {tailor.publish(self.staging, self.mod_folder, cid)}"
        except (tailor.TailorError, OSError) as exc:
            said = f"Not put on the server: {exc}"
        if self.index is not None:
            self.want_mod.emit(self.mod_in_use())
        return said, False
