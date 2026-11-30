"""The identity over the tabs: the WCID, Name, class name and type boxes, the
header line, and the list row of the file open.

A part of `WeeniePanel` (its methods, unchanged), split out of `view.py` with no
change in behaviour (`view.py`'s docstring says how the panel works).
"""
import os

from PySide6.QtWidgets import QComboBox, QGridLayout, QLabel, QLineEdit, QWidget

from core import settings
from core.projects import norm, ranges_text
from core.propmeta import enum_choices
from core.search import attach_search, resolve_combo
from core.weenie.csfmt import enum_get_name
from core.weenie.identity import clean_class_name, retarget_class_name, suggest_class_name, trim_name
from core.weenie.namelib import NameLibrary

from .common import _as_number, _html


class Header:
    # ---- identity ------------------------------------------------------------
    def _build_identity(self):
        """WCID, name, class name and type - the four things that identify a weenie.

        Edits land on `editingFinished` rather than on every keystroke: a WCID is
        re-keyed across every child row, and doing that per character would re-key to
        each half-typed number on the way.
        """
        self.e_wcid = QLineEdit()
        self.e_wcid.setMaximumWidth(110)
        self.e_wcid.setPlaceholderText("WCID")
        self.e_wcid.editingFinished.connect(self.apply_wcid)

        self.e_name = QLineEdit()
        self.e_name.setPlaceholderText("Name shown in game")
        self.e_name.editingFinished.connect(self.apply_name)

        self.e_class = QLineEdit()
        self.e_class.setPlaceholderText("class_Name, e.g. 12820153-MagicUrsuin")
        self.e_class.editingFinished.connect(self.apply_class_name)

        # A box typed in but not yet left has not been applied: it is applied before any
        # save (`commit_header`), and Save is on from the first typed letter
        self._typed = False
        for e in (self.e_wcid, self.e_name, self.e_class):
            e.textEdited.connect(self._header_typed)

        self.e_class.setToolTip("Made from the WCID and the name by itself (WCID-Name); type here to "
                                "give it another, which is then kept")

        self.e_type = QComboBox()
        for value, label in enum_choices("WeenieType"):
            self.e_type.addItem(label, value)
        attach_search(self.e_type, "Type to search weenie types")
        self.e_type.currentIndexChanged.connect(lambda *_a: self.apply_type())

        box = QWidget()
        g = QGridLayout(box)
        g.setContentsMargins(0, 2, 0, 2)
        g.addWidget(QLabel("WCID"), 0, 0)
        g.addWidget(self.e_wcid, 0, 1)
        g.addWidget(QLabel("Name"), 0, 2)
        g.addWidget(self.e_name, 0, 3)
        g.addWidget(QLabel("Class name"), 1, 0)
        g.addWidget(self.e_class, 1, 1, 1, 3)
        g.addWidget(QLabel("Type"), 0, 4)
        g.addWidget(self.e_type, 0, 5)
        g.setColumnStretch(3, 1)
        self._ident_fields = (self.e_wcid, self.e_name, self.e_class, self.e_type)
        for w in self._ident_fields:
            w.setEnabled(False)
        return box

    def _fill_identity(self):
        self._loading = True
        try:
            w = self.weenie
            self.e_wcid.setText("" if w is None else str(w.class_id))
            self.e_name.setText("" if w is None else (w.name or ""))
            self.e_class.setText("" if w is None else (w.class_name or ""))
            hit = -1 if w is None else self.e_type.findData(w.type)
            if hit >= 0:
                self.e_type.setCurrentIndex(hit)
            elif w is not None:
                # A type ACE does not declare. Show it rather than snapping to
                # whatever happens to be first in the list.
                self.e_type.setEditText(str(w.type))
            for f in self._ident_fields:
                f.setEnabled(w is not None)
            if self.stock is not None:
                self.e_type.setEnabled(False)       # ACE's own: read-only (`_set_editable`)
        finally:
            self._loading = False

    def _sync_header(self):
        w = self.weenie
        if hasattr(self, "as_template"):
            self._show_template_button()      # every open, close and save passes here
        if hasattr(self, "discard_row"):
            self._reload_said()
        if w is None:
            self.header.setText("No weenie open")
            return
        wt = enum_get_name("WeenieType", w.type) or w.type
        project = self.project_note()
        self.header.setText(
            f"<b>{w.class_id}</b> &nbsp; {w.name}"
            f" &nbsp;&nbsp; <i>{w.class_name}</i> &nbsp;&nbsp; type {wt}"
            + (f"<br>{_html(project)}" if project else ""))

    def project_note(self):
        """Which project the open file's folder belongs to, and where its WCID lies
        among that project's ranges, the ranges themselves named: the one it is
        inside, or all of them when it is outside ("" when the folder belongs to
        no project, or there is no registry). Said from names alone."""
        if self.projects is None or self.weenie is None or not self.path:
            return ""
        project, _folder = self.projects.project_of(self.path)
        if project is None:
            return ""
        # with no current project the header says the file's project is not it (his
        # review, Nov 21: "Project ScratchThree: WCID inside its range…" stood after
        # Project ▸ No project)
        hasnt = hasattr(self.projects, "current_project") and self._current_project() is None
        who = f"Project {project.name}" + (" (not current)" if hasnt else "")
        if not project.ranges:
            return f"Project {project.name} ({'not current; ' if hasnt else ''}no WCID ranges set)"
        inside = project.range_of(self.weenie.class_id)
        if inside is not None:
            return f"{who}: WCID inside its range {inside.text()}"
        return f"{who}: WCID outside its ranges ({ranges_text(project)})"

    def _header_typed(self, _text=""):
        if self.weenie is None or self._loading or getattr(self, "stock", None) is not None or not self.path:
            return
        self._typed = True
        self.save.setEnabled(True)

    def commit_header(self):
        """Apply what is typed in the WCID, name and class boxes and not yet applied
        (they apply when focus leaves them, and Ctrl+S does not move focus). False
        when one is refused, its reason in the status line: the save then stops."""
        if not self._typed:
            return True
        self._typed = False
        ok = True
        for apply in (self.apply_wcid, self.apply_name, self.apply_class_name):
            ok = apply() is not False and ok
        if ok and not self.dirty:
            self.save.setEnabled(False)       # typed, then put back as it was: nothing to save
        return ok

    def apply_wcid(self):
        """Renumber the weenie, re-keying every child row and the class name - in
        memory only. Nothing is written and the file list keeps saying what the
        file on disk holds: Save then asks whether this is a new weenie beside the
        file or the file renumbered (`save_current`)."""
        if self.weenie is None or self._loading:
            return False
        n = _as_number(self.e_wcid.text())
        if not isinstance(n, int) or n <= 0:
            self.status.setText("A WCID has to be a positive whole number")
            self.e_wcid.setText(str(self.weenie.class_id))
            return False
        if n == self.weenie.class_id:
            return True
        old = self.weenie.retarget(n)
        notes = [f"WCID {old} → {n}"]
        moved = retarget_class_name(self.weenie.class_name, n)
        if moved and moved != self.weenie.class_name:
            self.weenie.class_name = moved
            self._loading = True
            try:
                self.e_class.setText(moved)
            finally:
                self._loading = False
            notes.append(f"class name → {moved}")
        # The DELETE at the top of the file follows the new id, so loading this file
        # no longer clears the old weenie. Said once, here, rather than discovered.
        if n != self._saved_wcid:
            notes.append(f"not saved: File \u25b8 Save weenie asks whether this is a new weenie {n} beside "
                         f"the file, or the file renumbered")
        self._fill_tabs()
        self._sync_header()
        self._touch()
        self.status.setText(" · ".join(notes))
        return True

    def apply_name(self):
        """Set the in-game name: string property 1, added if the weenie lacks it."""
        if self.weenie is None or self._loading:
            return False
        text = trim_name(self.e_name.text())          # typed or pasted: no padding
        if text != self.e_name.text():
            self.e_name.setText(text)
        if text == (self.weenie.name or ""):
            return True
        had = any(r.get("type") == 1
                  for r in self.rows_for("weenie_properties_string"))
        # his: the class name is made by itself, WCID-Name, and follows the
        # name for as long as it is the one that was made - one he typed is kept
        w = self.weenie
        made = not w.class_name or w.class_name == suggest_class_name(w.class_name, w.class_id, w.name or "")
        self.weenie.set_name(text)
        followed = ""
        if made:
            w.class_name = suggest_class_name(w.class_name, w.class_id, text)
            self._loading = True
            try:
                self.e_class.setText(w.class_name)
            finally:
                self._loading = False
            followed = f" · class name → {w.class_name}"
        self._fill_tabs()
        self._sync_header()
        self._touch()
        self.status.setText(f"Name → {text!r}"
                            + ("" if had else " (added string property 1)")
                            + followed + " - not saved")
        return True

    def apply_class_name(self):
        """Set class_Name, with no spaces and no underscores."""
        if self.weenie is None or self._loading:
            return False
        # a typed class name is always CamelCase (his); one left as it is, such as
        # ACE's own lower-case name, is not a typed one and is not touched
        if self.e_class.text() == (self.weenie.class_name or ""):
            return True
        cleaned, changed = clean_class_name(self.e_class.text())
        if cleaned == (self.weenie.class_name or "") and not changed:
            return True
        self.weenie.class_name = cleaned
        if changed:
            self._loading = True
            try:
                self.e_class.setText(cleaned)
            finally:
                self._loading = False
        self._sync_header()
        self._touch()
        self.status.setText(
            f"Class name → {cleaned}"
            + (" (a class name takes no spaces or underscores)" if changed else "")
            + " - not saved")
        return True

    def class_name_from_name(self):
        """Rebuild class_Name from the WCID and the name, in this file's own style."""
        if self.weenie is None:
            return False
        suggested = suggest_class_name(self.weenie.class_name,
                                       self.weenie.class_id, self.weenie.name)
        if suggested == (self.weenie.class_name or ""):
            return True
        self.weenie.class_name = suggested
        self._loading = True
        try:
            self.e_class.setText(suggested)
        finally:
            self._loading = False
        self._sync_header()
        self._touch()
        self.status.setText(f"Class name → {suggested} - not saved")
        return True

    def apply_type(self):
        if self.weenie is None or self._loading:
            return False
        data, _note = resolve_combo(self.e_type, _as_number)
        if not isinstance(data, int) or data == self.weenie.type:
            return False
        self.weenie.type = data
        self._sync_header()
        self._touch()
        self.status.setText(
            f"Type → {enum_get_name('WeenieType', data) or data} - not saved")
        return True

    def _update_file_row(self):
        """The list's row for the open file says what the file now holds: done
        when it is written, never for an unsaved edit (a WCID typed and thrown
        away left the list showing a number no file had)."""
        if not (self.weenie and self.path):
            return
        self._put_row(self.path, self.weenie.class_id, self.weenie.name or "")

    def _key(self, path):
        """One file's key however its path is spelled - case and separators on
        Windows (a save dialog gives forward slashes, a folder walk backslashes),
        `.` and `..`: `core.projects.norm`, kept per path."""
        k = self._norms.get(path)
        if k is None:
            k = self._norms[path] = norm(path)
        return k

    def _put_row(self, path, wcid, name, drop=()):
        """List `path` once, as (path, wcid, name), in place of any row for the
        same file under any spelling, and of the rows for the files in `drop` (a
        file renumbered away); the list is refilled keeping the open weenie picked."""
        gone = {self._key(p) for p in (path, *drop) if p}
        self._rows = [r for r in self._rows if self._key(r[0]) not in gone]
        if path:
            self._rows.append((path, wcid, name))
        self._rows.sort(key=lambda r: (r[1], r[2]))
        keep = self.files.blockSignals(True)
        try:
            self._apply_filter(self.filter.text())
        finally:
            self.files.blockSignals(keep)
        # the line over the list follows: a weenie made into an empty list left
        # "Nothing listed yet: …" over its one row
        self._say_listed()

    def name_library(self):
        """Every weenie name the program knows, built once and kept.

        ACE's own data, the open folder, and any folder the user has added. The
        open folder is passed as a callable rather than copied in, so renaming a
        weenie shows up here without anything having to be told.
        """
        lib = getattr(self, "_namelib", None)
        if lib is None:
            lib = NameLibrary(
                self.lookups,
                path=os.path.join(settings.cache_dir("names"), "library.json"),
                folder_names=self.names_by_wcid,
                cache_root=settings.cache_dir("folder-index"))
            self._namelib = lib
        return lib

    def names_by_wcid(self):
        """{wcid: name} for the folder that is open, for showing what a row spawns
        (the Generator tab's Name column). Kept against the rows' version, which
        every change moves on - a rename leaves their count the same."""
        cached = getattr(self, "_names_cache", None)
        stamp = self._rows_ver
        if cached is None or cached[0] != stamp:
            cached = (stamp, {r[1]: r[2] for r in self._rows if r[2]})
            self._names_cache = cached
        return cached[1]

    # ---- model access --------------------------------------------------------
    def rows_for(self, table):
        return self.weenie.rows(table) if self.weenie else []
