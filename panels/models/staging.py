"""The Appearance editor's clothing mod and templates: the mod's folder and its
tick box, the Templates tab filled from the mod's json folder, a template saved
straight into it (live on the server at once), opened, used on the open weenie
or made a new weenie. A mixin of `ModelsPanel` (view.py), moved from it as it was.
"""
import os
from core import pathsay, places, projectfolders, prompts, safewrite, settings, templateproject
from core.dat import modjson, slots, tailor
from .common import ALL_SETUPS, ALL_WEARABLES, K, mod_file_ids, NOTHING_CHANGED, PROJECT

LEFT_TITLE = "Save: some bodies left out"
LEFT_SHOWN = 12                      # lines in the question; the whole list under Show Details
LEFT_FIX = "Put it on them too"      # the question's button: each new texture where the old one sits on them
LEFT_BY_HAND = ("pick the body in Body: and swap it there by hand - a swap made on another body goes to "
                "every body by the same rule")
ONE_BODY_TIP = ("Ticked: the models and textures you swap go on the body shown alone. Unticked: a model "
                "swapped in goes on that part of every body the look has, with any texture swapped on it; "
                "a texture swapped on a body's own model goes to every body using that same texture there, "
                "and Save lists the bodies left out before it writes. Kept with the look, in its file")
ONE_BODY_GREY = "Only an item worn on a body has other bodies: a creature's look is its own Setup's"
from .templates import filed


DELETE_KEY = "appearance.deletetemplate"
DELETE_TITLE = "Delete templates"
DELETE_LIVE_TITLE = "Delete from the server's clothing mod folder"
# one switch for the question and the warning: the tick says so
DELETE_TICK = ("Don't ask this again, nor warn about the server's clothing mod folder "
               "(Help \u25b8 Confirmation prompts turns it back on)")
DELETE_UNSAVED = ("Not deleted: {name} is open in the editor with changes not saved: save them as a "
                  "template, or Discard all, first")
SHOWN_NAMES = 10


def _name_of(t):
    return t.note.name or os.path.basename(t.path)


def _listed(names):
    """The names, one a line, the rest counted."""
    lines = [f"  {n}" for n in names[:SHOWN_NAMES]]
    if len(names) > SHOWN_NAMES:
        lines.append(f"  ... and {len(names) - SHOWN_NAMES} more")
    return "\n".join(lines)


def delete_words(names):
    """The question before templates outside the mod's folder are deleted: the name, or the count and the names."""
    if len(names) == 1:
        return f"Delete the template \"{names[0]}\"? Its file is deleted for good: it does not go to the bin."
    return (f"Delete these {len(names)} templates?\n{_listed(names)}\n"
            "Their files are deleted for good: they do not go to the bin.")


def delete_live_words(names, live, mod):
    """The question with the warning in it, where a template of the mod's folder is among them."""
    which = f"\"{live[0]}\" is" if len(live) == 1 else f"{len(live)} of them are"
    head = (f"Delete the template \"{names[0]}\"?" if len(names) == 1 else
            f"Delete these {len(names)} templates?\n{_listed(names)}")
    return (f"{head}\n\nWarning: {which} in the server's clothing mod folder ({mod}). The mod reads that folder, "
            "so the look goes off your server at once. The files are deleted for good: they do not go to the bin.")


class Staging:
    """The clothing mod's folder and the templates saved into it."""

    # ---- the clothing mod --------------------------------------------------------
    def mod_in_use(self):
        return self.mod_folder if self.use_mod.isChecked() and self.mod_folder else ""

    def set_mod_folder(self, path):
        """Set the mod's folder (the Folders menu's place). Returns whether it was taken."""
        self.places.set(places.MOD, path)          # heard by _place_changed
        return True

    def templates_dir(self):
        """The folder templates are saved into and listed from: the mod's json folder, where
        the server reads them, or "" with no mod folder set."""
        return modjson.json_dir(self.mod_folder) if self.mod_folder else ""

    def _mod_folder(self, path):
        self.mod_folder = path
        self._say_where()
        if self.index is not None:
            self.want_templates_folder.emit(self.templates_dir())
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
            self._ask(quiet=True)         # not his: a line said since ("Saved …") stays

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
            return " (a template's ClothingBase)"
        if cid in self.mod["new"]:
            return " (a new ClothingBase, from the clothing mod's JSON)"
        if cid in self.mod["ids"]:
            return " (the clothing mod's JSON merged over the dat's)"
        return ""

    # ---- templates ---------------------------------------------------------------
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
        """Copy a template's file into the templates folder's clothing mods
        folder, where every look kept as a template is listed under
        "Templates folder". One already there under that name is replaced only on a
        yes. The file in the mod's folder stays. Says what it did."""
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

    def _template_rows(self, staged):
        """"Your templates" (the mod's json folder), the open project's clothing mods folder under
        "Project: <name>", then the Documents templates folder's looks. The shipped ones are not listed."""
        name, where = projectfolders.for_current(getattr(self, "projects", None), projectfolders.CLOTHING)
        self.templates.set_project(name)
        shared = tailor.listing(where, shipped=tailor.IN_PROJECT) if where else []
        docs = templateproject.folder(getattr(self, "projects", None), projectfolders.CLOTHING)
        kept = tailor.listing(docs, shipped=tailor.PROJECT) if docs else []
        return staged + shared + kept

    def delete_templates(self, picked):
        """Delete the templates picked, for good. Refused, whole, while the one open in
        the editor has changes not saved. Asked first, naming them: through `core.prompts`
        (turned off in Help, it goes ahead). Where one is in the mod's folder - live on the
        server - the question carries a warning, the same
        question with the same tick, so turned off there is no warning either. Says what it did. Returns the paths deleted."""
        picked = [t for t in picked if t.path]
        if not picked:
            self._say_template("Nothing to delete: pick a template first")
            return []
        mod = self.templates_dir()
        live = [t for t in picked if not t.shipped]
        open_one = self.editing[1] if self.editing is not None else None
        for t in live:
            if open_one is not None and t.note.cloth == open_one and self.unsaved_work():
                self._say_template(DELETE_UNSAVED.format(name=_name_of(t)))
                return []
        names = [_name_of(t) for t in picked]
        if live:
            yes = prompts.ask(DELETE_KEY, self, DELETE_LIVE_TITLE,
                              delete_live_words(names, [_name_of(t) for t in live], mod), tick=DELETE_TICK)
        else:
            yes = prompts.ask(DELETE_KEY, self, DELETE_TITLE, delete_words(names), tick=DELETE_TICK)
        if not yes:
            self._say_template("Not deleted: nothing was changed")
            return []
        gone, left = [], []
        for t in picked:
            try:
                os.remove(t.path)
                gone.append(t)
            except FileNotFoundError:
                gone.append(t)                 # already not there: the list is made again below
            except OSError as exc:
                left.append(f"{os.path.basename(t.path)} ({exc.strerror or exc})")
        if any(t in live and self.editing is not None and t.note.cloth == self.editing[1] for t in gone):
            self.editing = None                # what a save would have gone over is not there now
        self._fill_templates()
        if live and self.index is not None and self.mod_in_use():
            self.want_mod.emit(self.mod_in_use())     # who wears what: read again without them
        said = (f"Deleted {names[0]}" if len(gone) == 1 else f"Deleted {len(gone)} templates") if gone else ""
        if left:
            said = (said + ". " if said else "") + "Not deleted: " + "; ".join(left)
        self.status.setText(self._say_template(said))
        return [t.path for t in gone]

    def _fill_templates(self):
        """The templates in the mod's folder (live on the server), then the open project's and the
        templates folder's; and the next free id offered for a new one."""
        self._save_rows()
        staged = self.templates_staged = tailor.listing(self.templates_dir()) if self.mod_folder else []
        self.templates.fill(self._template_rows(staged))
        self.templates.folder_label.setText(
            "Saved into the mod's json folder: live on the server at once" if self.mod_folder
            else "No mod folder: " + places.hint(places.MOD))
        self.templates.folder_label.setToolTip(self.templates_dir())
        used = set(self.index["clothing"]) if self.index is not None else set()
        used |= {t.note.cloth for t in staged}
        used |= mod_file_ids(self.mod_folder)
        # A save goes over the template being worked on: the one open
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
        self._one_body_shown()        # the tick follows the look shown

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

    def _save_rows(self):
        """Grey the saves while no mod folder is set, their tip saying why."""
        on = bool(self.mod_folder)
        why = ("Set the mod's folder first: Folders \u25b8 Clothing mod folder. A look you save is written "
               "into it, live on the server at once")
        for row, tip in ((self.templates.save, "Save what is shown - the item or Setup with its colours and "
                          "swaps - as a ClothingBase of its own, under the Name and ClothingBase above, "
                          "into the mod's folder: live on the server at once"),
                         (self.save_b, "Save what is shown as a template, under a name you give and the next "
                          "free ClothingBase id, into the mod's folder: live on the server at once - the "
                          "Templates tab's Save template, from here")):
            row.setEnabled(on)
            row.setToolTip(tip if on else why)

    def _is_open_look(self, cid):
        """Whether the file for this ClothingBase id is the look open in the editor: the template
        being worked on or last saved from what is shown (`mine`, `editing`), or the one made for
        the weenie whose look is shown, or being applied to (`_own_cid`)."""
        if self.mine is not None and self.mine.note.cloth == cid:
            return True
        if self.editing is not None and self.editing[0] == self._shown() and self.editing[1] == cid:
            return True
        own = self._own_cid() if self.source and (self.applying or self._shown() == self.source.get("shown")) else 0
        return bool(own) and own == cid

    def save_template(self, name, cid_text):
        """Save what is shown as a template straight into the mod's json folder, live on the
        server: an item on a body with its pieces, added colours and swaps, or a Setup coloured as
        a creature. Asked first only over a file that is not the look open in the editor. Made and
        written on the worker's thread. Returns what it said when it did not ask for anything."""
        def no(why):
            self.templates.said.setText(why)
            self.status.setText(why)
            return why
        if not self.mod_folder:
            return no("Not saved: set the mod's folder first: Folders \u25b8 Clothing mod folder")
        if not os.path.isdir(self.mod_folder):
            return no(f"Not saved: the mod's folder is not there: {self.mod_folder}")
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
        why = tailor.check_id(cid, set(self.index.get("dat_clothing") or ()))
        if why:                      # the worker says the same; asked here too, so no question comes before it
            return no(f"Not saved: {why}")
        file = os.path.join(self.templates_dir(), modjson.file_name(cid))
        if os.path.isfile(file) and not self._is_open_look(cid):
            there = tailor.read_template(file)
            was = f"\"{there.note.name}\"" if there is not None and not there.problem else "a file of the mod's"
            if not self.confirm(
                    "Save over a look on the server", f"0x{cid:08X} is already {was} in the mod's folder "
                    f"({os.path.basename(file)}), live on the server.\n\nSave \"{name}\" over it?"):
                return no("Not saved")
        opened = self.opened[1] if self.opened is not None and self.opened[0] == self._shown() else None
        req = {"mod": self.mod_folder, "cid": cid, "name": name, "opened": opened,
               "models": dict(self.models_over),
               "textures": dict(self.textures_over), "own_parts": list(self.scene.part_ids)}
        if self.target[0] == "wear":
            if not self.target[1].get("cloth"):
                return no("The body wears nothing to save: pick a wearable")
            req["wear"] = dict(self.target[1])
            req["one_body"] = self.one_body.isChecked()
            req["swaps_on"] = self.swaps_on
        else:
            req["creature"] = dict(self.colours or self.wear.request())
        self.templates.said.setText("Saving…")
        self.save_shown.append(self._shown())      # the answer comes later, perhaps after another Setup is shown
        self.want_save.emit(req)
        return ""

    def _template_saved(self, got):
        if got.get("left"):
            # swaps on every body left some out: asked before anything is written; with
            # what each wears there instead, and a button that puts the new texture there too
            facts = got.get("facts") or []
            fixes = {k: v for f in facts for k, v in f["fix"].items()}
            text, whole = self.left_words(facts)
            said = self.confirm_left(LEFT_TITLE, text, whole, LEFT_FIX if fixes else "")
            if said == "fix" and fixes and (not self.save_shown or self.save_shown[0] == self._shown()):
                # one more swap each, an Undo step, drawn on those bodies; then the save goes on
                self.textures_over.update(fixes)
                self._ask()
                self.templates.said.setText("Saving…")
                self.want_save.emit(dict(got["req"], textures=dict(self.textures_over)))
                return
            if said is True:
                self.templates.said.setText("Saving…")
                self.want_save.emit(dict(got["req"], left_ok=got["left"]))
                return
            got = {"problem": "Cancelled: nothing was written"}
            self._template_saved(got)
            return
        applying, self.applying = self.applying, False
        asked = self.save_shown.pop(0) if self.save_shown else self._shown()
        if got.get("problem"):
            self.templates.said.setText(f"Not saved: {got['problem']}")
            self.status.setText(self.templates.said.text())
            return
        self.editing = (asked, got["cid"])    # saved again, it goes over this one: what was shown when it was asked
        self.look_kept = self._look_key()
        self._fill_templates()
        self.templates.pick(got["path"])
        self.templates.said.setText(
            f"Saved \"{got['name']}\" as 0x{got['cid']:08X} in {pathsay.said(got['path'])} (listed under "
            "Your templates) - in the mod's folder: live on the server")
        self.status.setText(self.templates.said.text())
        t = next(t for t in self.templates_staged if t.note.cloth == got["cid"])
        if applying:
            self._give(t, got["path"])

    def body_words(self, setup):
        """(a Setup in words, how many bodies it is): as the Body drop-down names the bodies that are
        it (several share one: Aluvian, Gharu'ndim and Sho males); the item's own model, as it lies on
        the ground, when it is the Setup of the weenie worn; else by id, as no body."""
        names = [n for n, s_ in self.wear.bodies if s_ == setup]
        if names:
            return ", ".join(names), len(names)
        if setup == self.worn_setup:
            return f"the item itself as it lies on the ground (its Setup 0x{setup:08X})", 0
        return f"Setup 0x{setup:08X} (not a body: a model of its own)", 0

    def left_lines(self, facts, short=False):
        """The swaps some bodies do not get (`tailor.fill_ins`), in words: a line a swap, the part named
        by its slot, then the bodies grouped by what they wear there instead, those with no model there
        apart, and those where it cannot be told where the texture sits. `short`: the line under the
        parts, for the one body shown."""
        body = self.scene.body if self.scene is not None else None
        swaps = {}
        for f in facts:
            swaps.setdefault((f["part"], f["old"], f["new"]), []).append(f)
        lines = []
        for (part, old, new), fs in sorted(swaps.items()):
            slot = slots.slot_name(part, body)
            lines.append(f"{slot[:1].upper()}{slot[1:]}, texture 0x{old:08X} swapped for 0x{new:08X}:")
            groups = {}
            for f in fs:
                key = ((2, 0) if f["model"] is None else (0, f["instead"]) if f["instead"]
                       else (3, 0) if f["instead"] == 0 else (1, 0))
                groups.setdefault(key, []).append(f)
            for (kind, tex), group in sorted(groups.items()):
                named = [self.body_words(f["body"]) for f in group]
                who = "; ".join(n for n, _c in named)
                count = sum(c or 1 for _n, c in named)
                fixed = all(f["fix"] for f in group)
                if kind == 0:
                    many = "ies wear" if count != 1 else "y wears"
                    lines.append(("  this body wears" if short else f"  {count} bod{many}")
                                 + f" 0x{tex:08X} there instead" + ("" if short else f": {who}"))
                elif kind == 3:
                    lines.append(f"  {'this body' if short else who}: its model there shows a plain colour, no "
                                 "texture to swap")
                elif kind == 1:
                    lines.append(f"  {'this body' if short else who}: its model there is not shaped like the one "
                                 f"swapped, so where the texture sits cannot be told - {LEFT_BY_HAND}")
                else:
                    on = sorted({p for f in group for p, _o, _b in f["fix"]})
                    lines.append(f"  {'this body' if short else who}: no model on this part"
                                 + (f"; it shows 0x{old:08X} on its "
                                    + ", ".join(slots.slot_name(p, None) for p in on) if fixed and on else ""))
        return lines

    def left_words(self, facts):
        """(the question, the whole list or "" when the question holds all of it) for the swaps a save
        does not give every body (`tailor.fill_ins`): each part by its slot, each body as Body: names
        it, what they wear there instead, and whether "Put it on them too" can match them."""
        lines = self.left_lines(facts)
        shown = lines[:LEFT_SHOWN] + ([f"...and {len(lines) - LEFT_SHOWN} more lines (Show Details)"]
                                      if len(lines) > LEFT_SHOWN else [])
        swaps = len({(f["part"], f["old"]) for f in facts})
        fixes = [f for f in facts if f["fix"]]
        text = (f"Swaps go on every body, but {swaps} texture swap{'s' if swaps != 1 else ''} on a body's own "
                f"model {'do' if swaps != 1 else 'does'} not reach every body: they wear another texture on "
                "that part, or have no model there.\n\n" + "\n".join(shown) + "\n\n")
        if fixes:
            text += (f"\"{LEFT_FIX}\" puts each new texture where the old one sits on "
                     + ("those bodies" if len(fixes) == len(facts) else "those it can match")
                     + " too - one more swap each, which Undo takes back - and saves. ")
        text += ("Save leaves them as they are. Cancel writes nothing. (\"This body only\" puts the swaps on the "
                 "body shown alone.)")
        return text, ("\n".join(lines) if len(lines) > LEFT_SHOWN else "")

    def _one_body_ticked(self, on):
        """The tick changed by hand: kept with the look shown (the item worn), saved in its note."""
        shown = self._shown()
        if shown is not None and shown[0] == "wear":
            self.one_body_for[shown] = bool(on)
            if self.swaps_on is not None:
                self._ask()               # the other bodies are drawn with or without the swaps

    def _one_body_shown(self):
        """The tick as the look shown has it: the item worn's, its default unticked (every body);
        greyed with its reason for anything but an item on a body."""
        shown = self._shown()
        wear = shown is not None and shown[0] == "wear" and bool(shown[1])
        self.one_body.blockSignals(True)
        self.one_body.setChecked(self.one_body_for.get(shown, False) if wear else False)
        self.one_body.blockSignals(False)
        self.one_body.setEnabled(wear)
        self.one_body.setToolTip(ONE_BODY_TIP if wear else ONE_BODY_GREY)

    def quick_save(self):
        """Save what is shown as a template without going to the Templates tab. It always asks
        first: a name and the ClothingBase id, filled in from the template being worked
        on, or from the weenie's own file for a look sent from a weenie (`_own_cid`); the name
        kept, it saves under that id, over that file; changed, under the next free id. Backed out
        of, nothing is saved. A further question only over a file that is not the look open
        (`save_template`)."""
        self._fill_templates()            # which template, and which id, for what is shown now
        own = self._own_cid() if self.source and self._shown() == self.source.get("shown") else 0
        mine = self.mine
        if own:
            name, cid = self.source["name"], own
        elif mine is not None:
            name, cid = mine.note.name, mine.note.cloth
        else:
            name, cid = self.templates.name.text().strip(), self.free_id
        got = self.ask_save(name, cid, self.free_id)
        if got is None:
            self.status.setText("Not saved")
            return "Not saved"
        name, cid_text = got
        self.templates.name.setText(name)
        self.templates.cid.setText(cid_text)
        return self.save_template(name, cid_text)

    def open_template(self, t):
        """Show a template in the workshop: a wearable on a body in its
        PaletteTemplate and Shade, a creature's Setup with its colours and
        swaps, anything else as its Setup."""
        n = t.note
        self.source = None            # a template is not the weenie's look any more
        self._apply_text()
        if n.kind == "wearable" and n.cloth and t.cloth is not None:
            # the tick a look file was saved with; a file with no such line was saved when swaps went to
            # one body. A template holding no ClothingBase of its own (the dat's item) has no swaps to say of
            self.one_body_for[("wear", n.cloth)] = True if n.one_body is None else bool(n.one_body)
        said = self.show_note(n, t.cloth)
        shown = ("wear", n.cloth) if n.kind == "wearable" else ("setup", n.setup)
        # saved from here, the template keeps its kind and its other rows
        # (tailor.carried); picking anything else forgets it
        self.opened = (shown, n)
        if not t.shipped and t.cloth is not None:
            # a template of the mod's folder: saved again from here, it goes over itself
            self.editing = (shown, n.cloth)
        self.templates.said.setText(said)
        self._fill_templates()
        # The boxes follow what is open now, from the template itself and not
        # from what the workshop shows: it shows the new look only once the
        # worker has answered, and until then asks for the old one's template.
        # A template of the mod's folder with a ClothingBase of its own is saved over itself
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

    def _dress_creature(self, n, effect, groups, held=()):
        """The Setup shown, with a creature template's swaps and colours on it; `held`, the
        ClothingBase's ranges ACE sends only once the weenie has a Shade (WearPane.load_creature)."""
        self.models_over = {part: model for part, model, _s in effect}
        self.textures_over = {(part, old): new for part, _m, swaps in effect for old, new in swaps}
        self.colours = self.wear.load_creature(groups, n.shade, n.base, held)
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
        # ClothingBase's ranges (WorldObject_Networking.cs:942): they are held,
        # and come in at a Shade picked, as Save then gives the weenie one
        ranged = n.template is not None or n.shade is not None
        self._dress_creature(n, got["effect"], got["groups"] if ranged else [],
                             [] if ranged else got["groups"])

    def use_template(self, t):
        """Put a template's look on the weenie open in the Weenie panel - its ClothingBase file
        first put in the mod's folder, so the server has what the weenie is given."""
        handoff = self.services.get("handoff")
        missing = self.no_weenie_to_take(handoff, warn=True)
        if missing:
            said = missing
        else:
            on_server, wrote, said = self._to_server(t)
            if not said:
                said = handoff.send_look({"name": t.note.name, "rows": t.note.properties(),
                                          "on_server": on_server})
                if wrote:
                    said += f"; saved to the server too: {wrote}"
        self.templates.said.setText(said)
        return said

    def _to_server(self, t):
        """Make sure a template's own ClothingBase file is in the mod's folder (live on the server),
        for a weenie that is about to be given it. Returns (what the Weenie panel is told - True
        when the server has it, None when the template has no file of its own -, the file name
        written or "", and why it must stop or ""). Writes nothing when the same look is there;
        asks first only over a file that is another look (as a save does), and a "no" stops."""
        if t.cloth is None:
            return None, "", ""
        if not self.mod_folder or not os.path.isdir(self.mod_folder):
            return None, "", (NOTHING_CHANGED + ": its ClothingBase must be on the server first. "
                              "Set the mod's folder first: Folders \u25b8 Clothing mod folder. A look "
                              "you save is written into it, live on the server at once")
        cid = t.cloth.clothing_id
        name = modjson.file_name(cid)
        file = os.path.join(self.templates_dir(), name)
        if os.path.isfile(file):
            there = tailor.read_template(file)
            if (there is not None and not there.problem and there.cloth is not None
                    and tailor.dump(there.cloth) == tailor.dump(t.cloth)):
                return True, "", ""
            was = f"\"{there.note.name}\"" if there is not None and not there.problem else "a file of the mod's"
            if not self.confirm(
                    "Save over a look on the server", f"0x{cid:08X} is already {was} in the mod's folder "
                    f"({name}), live on the server.\n\nSave \"{t.note.name}\" over it?"):
                return None, "", NOTHING_CHANGED + ": not saved over the look on the server"
        try:
            tailor.save_live(self.mod_folder, t.cloth, t.note)
        except (tailor.TailorError, modjson.ModJsonError, OSError) as exc:
            return None, "", NOTHING_CHANGED + f": not saved to the server: {exc}"
        self._fill_templates()
        if self.index is not None:
            self.want_templates_folder.emit(self.templates_dir())
        return True, name, ""

    def new_weenie(self, t):
        """A new weenie with a template's look, made in the Weenie panel: a copy
        of the weenie the template came from, or of the one open there."""
        handoff = self.services.get("handoff")
        if handoff is None:
            said = "No Weenie panel to make it in"
        else:
            wrote, said = self._to_server(t)[1:]
            if not said:
                said = handoff.send_new_weenie({"name": t.note.name, "rows": t.note.properties(),
                                                "wcid": t.note.wcid})
                if wrote:
                    said += f"; saved to the server too: {wrote}"
        self.templates.said.setText(said)
        return said
