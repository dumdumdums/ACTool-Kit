"""The Appearance editor's libraries: the names read for the dat's ids, the
thumbnails asked for and drawn, the Library and Donor model drop-downs and
their lists, the project's rows, and a row picked in Library.
A mixin of `ModelsPanel` (view.py), moved from it as it was.
"""
import os
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QImage, QPixmap
from PySide6.QtWidgets import QComboBox

import shiboken6

from core import places, settings
from core.dat import effectlib, graphicsizes
from core.roomy import narrow
from core.weenie import appearance as looks
from .common import (ALL_MODELS, ALL_SETUPS, ALL_WEARABLES, ANIMATED, BASE_KEY, CREATURES, EFFECT_LIBRARIES, EFFECT_SETUPS,
                     NEEDS_DAT, NO_EFFECT_SETUPS,
                     FX_EMITTERS, FX_KINDS, FX_SCRIPTS, GEAR, is_effect, K, KIND_KEY,
                     LIBRARY_WORDS, NO_EMITTERS, NO_SCRIPTS, NO_TABLE, NO_TABLE_ALONE, OBJECTS, PICK_PROJECT,
                     PROJECT, PROJECT_KEY, project_words, THUMB, THUMB_ROLE, WCID_MASK, WEENIE_LIBRARIES)


class Libraries:
    """The libraries listed, their names and their pictures."""

    # ---- names -----------------------------------------------------------------
    def set_weenie_folder(self, path):
        """Name from this folder's weenies (the Folders menu's place)."""
        self.places.set(places.WEENIES, path)      # heard by _place_changed

    def _weenie_folder(self, path):
        self.weenie_folder = path
        self._say_where()
        if self.index is not None:
            self.want_names.emit(path)

    def _naming(self, done, total):
        self.status.setText(f"Reading weenies for names: {done:,} of {total:,}")

    def _named(self, names):
        self.names = names
        self.wear.wearable = names.wearable
        if self.mode.currentData() == ALL_WEARABLES or self.mode.currentData() == EFFECT_SETUPS:
            self._mode()            # only what can be worn; the effect Setups' order follows the names
        if self.donor_mode.currentData() == EFFECT_SETUPS:
            self._donor_mode()
        self.ids.filter(self.find.text())
        self.donor_ids.filter(self.donor_find.text())
        if self.scene is not None:
            self._fill_parts()
        if self.donor_scene is not None:
            self._fill_donor_parts()
        ix = self.index or {"setups": [], "gfx": []}
        named = sum(1 for s in ix["setups"] if names.label(s))
        if names.shipped:
            said = f"Names from the library that ships with the toolkit ({names.weenies:,} weenies): "
        elif names.weenies:
            said = f"Names from {names.weenies:,} weenies in {self.weenie_folder}: "
        else:
            said = "No names: no weenie folder and no library: "
        said += (f"{named:,} of {len(ix['setups']):,} Setups named, "
                 f"{len(names.empty):,} empty models")
        self.status.setText(said)
        self._say_where()

    # ---- thumbnails ------------------------------------------------------------
    def icon_of(self, oid):
        """A thumbnail already made, or a blank: never made here."""
        return self.icons.get(oid, self.blank)

    def icons_get(self, oid):
        """A thumbnail already made, or None."""
        return self.icons.get(oid)

    @staticmethod
    def _visible(view):
        """Ids of the rows a list or grid shows right now."""
        model = view.model()
        if not view.isVisible() or model is None or not model.rowCount():
            return []
        rect = view.viewport().rect()
        first = view.indexAt(rect.topLeft())
        out = []
        for r in range(first.row() if first.isValid() else 0, model.rowCount()):
            index = model.index(r, 0)
            if not view.visualRect(index).intersects(rect):
                if out:
                    break
                continue
            out.append(model.data(index, THUMB_ROLE))
        return out

    def want_visible(self):
        """Ask the worker for the thumbnails of rows on screen it has not made."""
        if self.index is None:
            return
        want = []
        # the picked part's own surfaces are among every part's, which scrolls
        # to them; its model is among the parts'
        shown = [oid for view in (self.list, self.donor_list,
                                  self.texpane.this_part, self.texpane.grid)
                 for oid in self._visible(view)]
        shown += self.templates.thumbs_shown()
        for parts in (self.parts, self.donor_parts):
            if parts.isVisible():
                shown += parts.models()
        for oid in shown:
            if oid is not None and oid not in self.thumbs and oid not in self.asked:
                want.append(oid)
                self.asked.add(oid)
        if want:
            self.want_thumbs.emit(want[:60])
            for oid in want[60:]:
                self.asked.discard(oid)

    def _thumb_ready(self, oid, got):
        self.asked.discard(oid)
        img, fresh = None, True
        if got[0] == "png":
            img, fresh = QImage.fromData(got[1]), False
        elif got[0] == "jpeg":
            img = QImage.fromData(got[1])
        elif got[0] == "rgba":
            _k, w, h, rgba = got
            img = QImage(rgba, w, h, 4 * w, QImage.Format_RGBA8888).copy()
        elif got[0] == "scene":
            img = self.thumbnailer.render(got[1])
        if img is None or img.isNull():
            img = QImage(THUMB, THUMB, QImage.Format_RGBA8888)
            img.fill(Qt.transparent)
        else:
            img = img.scaled(THUMB, THUMB, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            if fresh and self.thumb_dir:
                try:
                    os.makedirs(self.thumb_dir, exist_ok=True)
                    img.save(os.path.join(self.thumb_dir, f"{oid:08X}.png"))
                except OSError:
                    pass
        self.thumbs[oid] = QPixmap.fromImage(img)
        self.icons[oid] = QIcon(self.thumbs[oid])
        for model in (self.ids, self.donor_ids, self.part_worn, self.tex_ids):
            model.changed(oid)
        self.parts.refresh(oid)
        self.donor_parts.refresh(oid)
        self.templates.refresh(oid)
        entry = self._part_entry()
        if entry is not None and entry[1] == oid:
            self._show_part()

    def label_of(self, oid):
        row = self.rows.get(oid)
        if row is not None:
            return f"{row[looks.WCID]}  {row[looks.NAME]}"
        if oid >> 32 == KIND_KEY >> 32:
            n = len(self.fx_index().tables.get(self.fx_listed, {}).get(oid & WCID_MASK) or ())
            return f"{effectlib.kind_words(oid & WCID_MASK)}  ·  {n} version{'s' if n != 1 else ''}"
        if oid >> 24 == 0x33:
            return f"0x{oid:08X}  {self.fx_index().script_uses(oid)}"
        if oid >> 24 == 0x32:
            return f"0x{oid:08X}  {self.fx_index().emitter_uses(oid)}"
        name = self.names.label(oid)
        return f"0x{oid:08X}  {name}" if name else f"0x{oid:08X}"

    def thumb_of(self, key):
        """The id whose picture a row shows: a weenie's ClothingBase's when it is
        worn (its icon, as the wearables have), else its Setup's; an id its own."""
        row = self.rows.get(key)
        if row is None:
            return None if is_effect(key) else key       # an effect has no picture
        if row[looks.CLOTH] and (row[looks.LOCATIONS] & looks.COVERS or not row[looks.SETUP]):
            return row[looks.CLOTH]
        return row[looks.SETUP]

    def texture_label(self, tid):
        _pic, w, h = self.textures.get(tid, (0, 0, 0))
        name = self.names.label(tid)
        return f"0x{tid:08X}  {w}x{h}" + (f"\n{name}" if name else "")

    def matches(self, oid, text):
        """A search: a weenie row by its WCID or name; an id by the hex digits of
        the id, or any name that uses it."""
        found = self.searched.get(oid)
        if found is not None:
            return text in found
        if is_effect(oid):
            return text in self.label_of(oid).lower()
        hexpart = text[2:] if text.startswith("0x") else text
        return hexpart in f"{oid:08x}" or text in self.names.search_text(oid)

    def _failed(self, why):
        self.status.setText(why)

    def _view_trouble(self, said):
        """The view could not draw an effect's particles (said once, until it ends)."""
        self.status.setText(said)

    def _gl_ready(self, ok, said):
        if not ok:
            self.status.setText(f"The 3D view cannot draw here: {said}")

    # ---- the libraries ---------------------------------------------------------
    def _library_choice(self, libraries, key):
        """A drop-down of libraries, the one last picked chosen."""
        combo = narrow(QComboBox(), 12)
        for lib in libraries:
            combo.addItem(self._project_words() if lib == PROJECT else LIBRARY_WORDS[lib], lib)
        at = combo.findData(settings.load_value(K + key, libraries[0]))
        combo.setCurrentIndex(max(at, 0))
        combo.currentIndexChanged.connect(lambda _i, c=combo, k=key: settings.save_value(K + k, c.currentData()))
        return combo

    def _project_words(self):
        return project_words(self.projects.current() if self.projects is not None else None)

    def _project_folders(self):
        project = self.projects.current_project() if self.projects is not None else None
        return (project.name, list(project.folders)) if project is not None else (None, [])

    def library_ids(self, lib, donor=False):
        """The keys a library lists now, asking for its rows when they are not
        read; a donor list leaves out what has no Setup to take parts from."""
        ix = self.index or {}
        if lib == ALL_SETUPS:
            return ix.get("setups", [])
        if lib == ALL_WEARABLES:
            return self.wear.wearables()
        if lib == ALL_MODELS:
            return ix.get("gfx", [])
        if lib == ANIMATED:
            return [sid for sid, _anim in ix.get("animated", [])]
        if lib == EFFECT_SETUPS:
            return self.effect_setups()
        if lib == FX_KINDS:
            if BASE_KEY not in self.shelf_asked:      # base ACE's weenies, to count who uses each table
                self.shelf_asked[BASE_KEY] = True
                self.want_shelf.emit({"library": "base"})
            self.fx_listed = self.table_in_use()[0]
            return [KIND_KEY | k for k in sorted(self.fx_index().tables.get(self.fx_listed, {}))]
        if lib == FX_SCRIPTS:
            return list(self.fx_index().script_ids)
        if lib == FX_EMITTERS:
            return list(self.fx_index().emitter_ids)
        if lib == PROJECT:
            name, folders = self._project_folders()
            if name is None:
                return []
            if self.shelf_asked.get(PROJECT) != name:
                self._drop_project_rows()
                self.shelf_asked[PROJECT] = name
                self.library_keys[PROJECT] = None
                self.want_shelf.emit({"library": "project", "name": name, "folders": folders})
        elif BASE_KEY not in self.shelf_asked:
            self.shelf_asked[BASE_KEY] = True
            self.want_shelf.emit({"library": "base"})
        keys = self.library_keys.get(lib) or []
        return [k for k in keys if self.rows[k][looks.SETUP]] if donor else keys

    def effect_rows(self):
        """The shipped library's rows of Setups that show an effect only: {Setup: its row}. Read on
        screen when asked: about 280 short rows of a table already loaded."""
        return {s: r for s, r in graphicsizes.load().rows.items() if r.shows == graphicsizes.EFFECT}

    def effect_name(self, sid):
        """A Setup's name for the effect list: the names read for the dat, else the library's own."""
        row = self.effect_rows().get(sid)
        return self.names.label(sid) or (row.name if row is not None else "")

    def effect_setups(self):
        """The Setups of "Effect Setups": named ones by name then id, unnamed after them by id."""
        names = {s: self.effect_name(s) for s in self.effect_rows()}
        return sorted(names, key=lambda s: (not names[s], names[s].lower(), s))

    def effect_setup_label(self, sid):
        """A row of "Effect Setups": the id and name as the other lists show them; with no name, the
        id and the effect's reach in metres as the library holds it; "moving only" when its effect is
        laid down only while something moves."""
        row = self.effect_rows().get(sid)
        name = self.effect_name(sid)
        text = f"0x{sid:08X}  {name}"
        if not name:
            reach = None if row is None else row.effect_reach
            text = f"0x{sid:08X}  " + (f"{reach:.1f} m" if reach is not None else "no size")
        if row is not None and row.moving:
            text += "  (moving only)"
        return text

    def _list_labels(self):
        """Each list words its rows for the library it shows."""
        self.ids.label = (self.effect_setup_label if self.mode.currentData() == EFFECT_SETUPS else self.label_of)
        self.donor_ids.label = (self.effect_setup_label if self.donor_mode.currentData() == EFFECT_SETUPS
                                else self.label_of)

    def library_note(self, lib):
        """What a library says over its list, or "" when its list says it all."""
        if lib == PROJECT:
            name, _folders = self._project_folders()
            if name is None:
                return PICK_PROJECT
            if self.library_keys.get(PROJECT) is None:
                return f"Reading the weenies of the project {name}…"
            if not self.library_keys[PROJECT]:
                return (f"The project {name} has no weenie with a Setup or a ClothingBase in its folders "
                        "(set in the Project panel).")
            return ""
        if lib in (CREATURES, GEAR, OBJECTS):
            if lib not in self.library_keys:
                return ("Reading Base ACE's weenies… (the first time takes a few seconds)"
                        if BASE_KEY in self.shelf_asked else "")
            return self.library_said.get("base", "")
        if lib == ANIMATED and self.index is not None and not self.index.get("animated"):
            return "No Setup in this dat has a default animation."
        if lib == EFFECT_SETUPS:
            if not self.effect_rows():
                return NO_EFFECT_SETUPS
            return NEEDS_DAT if self.index is None else ""
        if lib in EFFECT_LIBRARIES and self.index is not None:
            eix = self.fx_index()
            table, where = self.table_in_use()
            if lib == FX_KINDS and not table:
                return NO_TABLE_ALONE if self.target is None else NO_TABLE
            if lib == FX_KINDS and table not in eix.tables:
                return (f"Effect table 0x{table:08X} ({where}) is not in this dat. Pick one under "
                        "\"Effect table\" to try its effect kinds on this model.")
            if lib == FX_SCRIPTS and not eix.script_ids:
                return NO_SCRIPTS
            if lib == FX_EMITTERS and not eix.emitter_ids:
                return NO_EMITTERS
        return ""

    def _say_library(self, combo, note, box):
        text = self.library_note(combo.currentData())
        note.setText(text)
        note.setToolTip(text)
        box.setVisible(bool(text))
        self._fit_note()

    def _fit_note(self):
        """The library note's box is as tall as its sentence needs at the box's own
        width, nothing cut and no box beside it overlapped (desktop review, C3: the
        no-effect-table sentence is five lines on Windows and the box held four)."""
        box, note = self.lib_note_box, self.lib_note
        if not shiboken6.isValid(box):         # a tab closed a moment after it opened: this was queued
            return
        width = box.viewport().width()
        if width < 60:
            width = max(60, box.width() or 250)
        need = max(note.heightForWidth(width), note.fontMetrics().lineSpacing())
        if box.height() != need + 6:
            box.setFixedHeight(need + 6)

    def _shelf_ready(self, got):
        """A library's rows have been read: key them, and show them where listed."""
        rows = got["rows"]
        if got["library"] == "project":
            if got.get("name") != self.shelf_asked.get(PROJECT):
                return                    # another project was chosen meanwhile
            self._drop_project_rows()
            self.project_files = got.get("files") or {}
            self.library_keys[PROJECT] = self._keep_rows(rows, PROJECT_KEY)
        else:
            keys = self._keep_rows(rows, BASE_KEY)
            for lib in (CREATURES, GEAR, OBJECTS):
                self.library_keys[lib] = [k for k in keys if self.rows[k][looks.LIBRARY] == lib]
            self.library_said["base"] = got.get("said", "")
            self._fill_fx_tables()            # how many weenies name each effect table
        if self.mode.currentData() in WEENIE_LIBRARIES:
            self._mode()
        if self.donor_mode.currentData() in WEENIE_LIBRARIES:
            self._donor_mode()

    def _drop_project_rows(self):
        """Let go of the rows of the project listed before."""
        self.project_files = {}
        for k in self.library_keys.get(PROJECT) or ():
            self.rows.pop(k, None)
            self.searched.pop(k, None)
        self.library_keys[PROJECT] = None

    def _keep_rows(self, rows, high):
        keys = []
        for row in rows:
            key = high | row[looks.WCID]
            self.rows[key] = row
            self.searched[key] = f"{row[looks.WCID]} {row[looks.NAME]}".lower()
            keys.append(key)
        return keys

    def _mode_picked(self, *_a):
        """Another library picked: its search starts empty."""
        self.find.clear()
        self._mode()

    def _donor_mode_picked(self, *_a):
        self.donor_find.clear()
        self._donor_mode()

    def _mode(self, *_a):
        lib = self.mode.currentData()
        # an effect is a line of text: no picture space, a line and a half tall
        self.ids.set_plain(QSize(10, round(self.list.fontMetrics().lineSpacing() * 1.5))
                           if lib in EFFECT_LIBRARIES else None)
        self.fx_tools.setVisible(lib in EFFECT_LIBRARIES)
        for w in (self.fx_kind_box, self.fx_strength_label, self.fx_strength):
            w.setVisible(lib == FX_KINDS)
        if lib not in EFFECT_LIBRARIES and self.picked_what is not None:
            self.stop_picked()            # its Stop button is gone with the list
        self._say_library(self.mode, self.lib_note, self.lib_note_box)
        self._list_labels()
        if self.index is None and lib != EFFECT_SETUPS:       # the effect Setups come from the shipped library
            return
        self._body_box_shown()
        self.ids.set_ids(self.library_ids(lib))
        self.ids.filter(self.find.text())
        self._say_library(self.mode, self.lib_note, self.lib_note_box)

    @staticmethod
    def _starred(other, oid):
        """A star changed in one of the Base and Donor lists: the other shows it too."""
        if other.only_favourites:
            other.filter(other.text)
        else:
            other.changed_label(oid)

    def _donor_mode(self, *_a):
        self._say_library(self.donor_mode, self.donor_note, self.donor_note_box)
        self._list_labels()
        if self.index is None and self.donor_mode.currentData() != EFFECT_SETUPS:
            return
        self.donor_ids.set_ids(self.library_ids(self.donor_mode.currentData(), donor=True))
        self.donor_ids.filter(self.donor_find.text())
        self._say_library(self.donor_mode, self.donor_note, self.donor_note_box)

    # ---- the base --------------------------------------------------------------
    def _body_box_shown(self):
        """Body and Skin shade: shown while "All wearables" is listed, and whenever what is shown is an
        item worn, whichever list it came from.
        An item from elsewhere cannot be put on a body it has no look for: greyed in the drop-down.
        "All wearables" lists by body, so there every body stays open."""
        listing = self.mode.currentData() == ALL_WEARABLES
        worn = self.target is not None and self.target[0] == "wear" and bool(self.target[1].get("cloth"))
        self.wear.body_box.setVisible(listing or worn)
        self.wear.grey_bodies(None if listing or not worn else self.target[1]["cloth"])

    def _wear_body(self):
        """Another body: the wearables listed are the ones with a look for it."""
        if self.mode.currentData() == ALL_WEARABLES:
            self._mode()

    def _picked_id(self, current, _previous=None):
        if self.mode.currentData() in EFFECT_LIBRARIES:
            # an effect, played on the model shown: the model stays
            if current.isValid():
                self.play_effect(current.data(Qt.UserRole))
            else:
                self.stop_picked()
            return
        if current.isValid():
            oid = current.data(Qt.UserRole)
            row = self.rows.get(oid)
            if row is not None:
                # a weenie, as "Edit appearance" shows it - and never as the
                # weenie "Apply" goes back to (no "wcid")
                self.wear_item(looks.wear_request(row))
                self.shown_row = row          # its effect table is the one in use
                mine = oid >> 32 == PROJECT_KEY >> 32          # the project's weenie, else Base ACE's
                self._set_look_file("project" if mine else "base",
                                    self.project_files.get(row[looks.WCID]) if mine else None,
                                    f"{row[looks.WCID]} {row[looks.NAME]}".strip(), row[looks.WCID])
                self._table_button()
            elif oid >> 24 == 0x10:
                self.wear_item({"cloth": oid})
            elif self.index is None:
                self.status.setText(NEEDS_DAT)         # an effect Setup listed with no dat to draw it
            else:
                self.show_target("setup" if oid >> 24 == 0x02 else "gfx", oid)
                if self.mode.currentData() == ANIMATED:
                    self.play(oid)
