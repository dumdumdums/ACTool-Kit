"""The panel's side pages: the landblock's name, the Project and Template weenies
lists and the SQL tab, typed into (`view.py`'s docstring says how the editor works).

A part of `PlacementPanel` (its methods, unchanged), split out of `view.py` with no
change in behaviour.
"""
import json
import os

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListView, QPlainTextEdit,
                               QSplitter, QToolButton, QVBoxLayout, QWidget)

from core import decallink, placement, settings, sqlcolour, projects as projects_mod, templateproject
from core.roomy import Flow

from .common import ElideLabel, INSTANCES, K, NAMES_SPLIT, NO_PROJECT_WEENIES, SQL_HINT, SQL_WAIT
from .pickers import NameModel

NO_TEMPLATES = "No template weenies yet: \"Save as template\" in the Weenie panel adds one."


class SidePages:
    # ---- the landblock's name -----------------------------------------------------
    def _own_names(self):
        try:
            got = json.loads(settings.load_value(K + "names", "{}") or "{}")
            return {int(k, 16): str(v) for k, v in got.items() if v}
        except (TypeError, ValueError, AttributeError):
            return {}

    def ask_name(self, lb, now):
        """The tests replace it."""
        text, ok = QInputDialog.getText(self, "Name this landblock",
                                        f"A name of your own for 0x{lb:04X}:", text=now)
        return text if ok else None

    def name_landblock(self):
        lb = self.landblock
        if lb is None:
            self.say("Pick a landblock to name first")
            return
        got = self.ask_name(lb, self.dungeon_names.own.get(lb, self.dungeon_names.best(lb)))
        if got is None:
            return
        got = got.strip()
        if got:
            self.dungeon_names.own[lb] = got
        else:
            self.dungeon_names.own.pop(lb, None)
        settings.save_value(K + "names", json.dumps(
            {f"{k:04X}": v for k, v in sorted(self.dungeon_names.own.items())}))
        decallink.refresh()               # the Decal plugin's drop-down (core/decallink.py)
        self.lb_model.names_changed()
        self._filter()
        self._say_landblock()

    def _dungeon_names_ready(self, found):
        self.dungeon_names.found = found
        decallink.set_found(found)
        self.lb_model.names_changed()
        self._filter()

    def _build_names_page(self):
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        self.name_search = QLineEdit()
        self.name_search.setPlaceholderText("Find a weenie: WCID or name")
        self.name_model = NameModel()
        self.name_list = QListView()
        self.name_list.setModel(self.name_model)
        self.name_list.setUniformItemSizes(True)
        self.placing_label = QLabel("Nothing picked to place")
        self.placing_label.setWordWrap(True)
        top = self.names_top = QWidget()
        tv = QVBoxLayout(top)
        tv.setContentsMargins(0, 0, 0, 0)
        tv.addWidget(self.name_search)
        tv.addWidget(self.name_list, 1)
        tv.addWidget(self.placing_label)
        # "How a weenie is placed" the top third, the weenies the lower two thirds; the
        # bar between them drags
        self.names_split = QSplitter(Qt.Vertical)
        self.names_split.addWidget(self._build_template_box())
        self.names_split.addWidget(top)
        self.names_split.setChildrenCollapsible(False)
        self.names_split.setSizes(NAMES_SPLIT)
        v.addWidget(self.names_split, 1)
        self.name_search.textChanged.connect(self.name_model.set_filter)
        self.name_list.selectionModel().currentChanged.connect(self._name_picked)
        # choosing a row - a click, or Enter - arms Place; moving through the rows or
        # typing in the search only shows which weenie it would put down
        self.name_list.clicked.connect(self._name_chosen)
        self.name_list.activated.connect(self._name_chosen)
        return page

    def _build_project_page(self):
        """ "Project weenies", beside base ACE's: the current project's
        own weenies, searched and chosen to place as base ACE's are. The generator
        box under the list is the one box, moved to whichever of the two tabs is
        shown (`_page_shown`). Filled when first looked at and whenever one of the
        project's folders is read again."""
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        self.project_search = QLineEdit()
        self.project_search.setPlaceholderText("Find one of the project's weenies: WCID or name")
        self.project_model = NameModel()
        self.project_list = QListView()
        self.project_list.setModel(self.project_model)
        self.project_list.setUniformItemSizes(True)
        self.project_note = QLabel(NO_PROJECT_WEENIES)
        self.project_note.setWordWrap(True)
        top = self.project_top = QWidget()
        tv = QVBoxLayout(top)
        tv.setContentsMargins(0, 0, 0, 0)
        tv.addWidget(self.project_search)
        tv.addWidget(self.project_list, 1)
        tv.addWidget(self.project_note)
        self.project_split = QSplitter(Qt.Vertical)
        self.project_split.addWidget(top)
        self.project_split.setChildrenCollapsible(False)
        v.addWidget(self.project_split, 1)
        self._project_listed = None            # (project, scan revision) the list was filled for
        self.project_search.textChanged.connect(self.project_model.set_filter)
        self.project_list.selectionModel().currentChanged.connect(self._name_picked)
        self.project_list.clicked.connect(self._name_chosen)
        self.project_list.activated.connect(self._name_chosen)
        if self.projects is not None and hasattr(self.projects, "watch_scans"):
            self.projects.watch_scans(self._project_folder_read)
        return page

    def _build_template_weenies_page(self):
        """ "Template weenies": the weenies in the templates folder, beside
        base ACE's and the current project's. A row clicked is copied into the
        current project first (`core.templateproject.copy_weenie`: its folder for
        the kind, its next free WCID), once a template for as long as that copy's
        file is there, and the copy is what is placed - a landblock never names a
        template's WCID. "How a weenie is placed" moves over this list too."""
        page = QWidget()
        v = QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        self.template_search = QLineEdit()
        self.template_search.setPlaceholderText("Find a template: WCID or name")
        self.template_model = NameModel()
        self.template_list = QListView()
        self.template_list.setModel(self.template_model)
        self.template_list.setUniformItemSizes(True)
        self.template_note = QLabel(NO_TEMPLATES)
        self.template_note.setWordWrap(True)
        top = self.template_top = QWidget()
        tv = QVBoxLayout(top)
        tv.setContentsMargins(0, 0, 0, 0)
        tv.addWidget(self.template_search)
        tv.addWidget(self.template_list, 1)
        tv.addWidget(self.template_note)
        self.template_split = QSplitter(Qt.Vertical)
        self.template_split.addWidget(top)
        self.template_split.setChildrenCollapsible(False)
        v.addWidget(self.template_split, 1)
        self.template_paths = {}               # template WCID -> its file
        self.template_copies = {}              # template file -> (the copy's file, its WCID)
        self._templates_listed = None
        self.template_search.textChanged.connect(self.template_model.set_filter)
        self.template_list.clicked.connect(self._template_chosen)
        self.template_list.activated.connect(self._template_chosen)
        return page

    def fill_template_weenies(self):
        """List the weenies in the templates folder. Says what is listed."""
        P = self.projects
        if P is None:
            self._templates_listed = None
            self.template_paths = {}
            self.template_model.set_names({})
            self.template_note.setText(NO_TEMPLATES)
            return NO_TEMPLATES
        items = P.template_items()
        key = tuple(sorted(i.found.path for i in items))
        if key != self._templates_listed:
            self._templates_listed = key
            self.template_paths = {i.found.wcid: i.found.path for i in items}
            self.template_model.set_names({i.found.wcid: i.found.name or "" for i in items})
            n = len(self.template_paths)
            self.template_note.setText(
                f"Templates: {n:,}. Click one: a copy is made in the current project, "
                "then click the floor to place the copy." if n else NO_TEMPLATES)
        return self.template_note.text()

    def _template_chosen(self, index):
        """A template was clicked: its copy in the current project is the weenie to
        place (made now, or the one made before), and Place goes down."""
        wcid = index.data(Qt.UserRole) if index.isValid() else None
        path = self.template_paths.get(wcid)
        if path is None:
            return
        P = self.projects
        had = self.template_copies.get(path)
        if had is not None and os.path.isfile(had[0]):
            placed, said = had[1], f"Placing {had[1]}, the copy of template {wcid} made before. "
        else:
            try:
                copy_path, placed, kind, name = templateproject.copy_weenie(
                    P, path, self._lookups_for_writer(), set(self.facts()))
            except templateproject.TemplateError as err:
                self.say(str(err))
                return
            self.template_copies[path] = (copy_path, placed)
            said = (f"Copied template {wcid} into project {name} as {placed} ({projects_mod.shown(kind)}): "
                    f"{os.path.basename(copy_path)}. ")
            self._ask_names()                # the copy's own file is read for its footprint
        self.set_to_place(placed)
        self._arm_place()
        if said:
            self.say(said + self.said)

    def _project_folder_read(self, _scan):
        if self.pages.currentWidget() is self.template_tab_page:
            self.fill_template_weenies()
        if self.pages.currentWidget() is self.project_page:
            self.fill_project_weenies()

    def fill_project_weenies(self):
        """List the current project's weenies. A folder of the project that nothing
        has read yet is read here, once (the folder index's cache makes a second
        read quick). Says what is listed."""
        P = self.projects
        project = P.current_project() if P is not None else None
        if project is None:
            self._project_listed = None
            self.project_model.set_names({})
            self.project_note.setText(NO_PROJECT_WEENIES)
            return NO_PROJECT_WEENIES
        for folder in project.folders:
            if os.path.isdir(folder) and projects_mod.norm(folder) not in P.scans:
                P.scan(folder)
        key = (project.name, getattr(P, "_scan_revision", 0))
        if key != self._project_listed:
            self._project_listed = key
            names = {i.found.wcid: i.found.name or "" for i in P.survey.listed(project.name)}
            self.project_model.set_names(names)
            n = len(names)
            self.project_note.setText(
                f"{project.name}: {n:,} weenie{'' if n == 1 else 's'}. Click one, then click the floor."
                if n else f"{project.name} has no weenies in its folders yet.")
        return self.project_note.text()

    def _page_shown(self):
        """A tab on the right was shown: "How a weenie is placed" goes over whichever
        weenie list is shown, the project's weenies are listed when theirs is, and
        the SQL tab's text is written when it is the one looked at."""
        page = self.pages.currentWidget()
        splits = {self.names_page: self.names_split, self.project_page: self.project_split,
                  self.template_tab_page: self.template_split}
        if page in splits:
            split = splits[page]
            if self.template_box.parent() is not split:
                sizes = self.template_box.parent().sizes()
                split.insertWidget(0, self.template_box)      # on top, as on the Weenies tab
                self.template_box.show()
                split.setSizes(sizes if len(sizes) == 2 and sum(sizes) else NAMES_SPLIT)
        if page is self.project_page:
            self.fill_project_weenies()
        elif page is self.template_tab_page:
            self.fill_template_weenies()
        elif page is self.sql_page:
            self.sql_follow()

    # ---- the SQL tab: what is picked, and its SQL, typed into ---------------------------
    def _build_sql_page(self):
        """The tab once called "Picked": what is known of the thing picked, over the SQL of that thing's row
        - or, with nothing picked, of everything being built - typed into directly.

        Typing applies itself, as the Weenie panel's SQL tab does: a moment after it
        stops the text is read by the placement reader; where it reads as this row
        (or as this landblock's instances, this generator's rows) the fields that
        differ are set, one step to Undo, and the map follows. Where it does not,
        nothing changes and the line says why. The text is written again from what
        is built whenever that changes elsewhere, except over typing not yet read
        or not readable, which only the button drops."""
        page = QSplitter(Qt.Vertical)
        page.setChildrenCollapsible(False)
        picked = QWidget()
        pv = QVBoxLayout(picked)
        pv.setContentsMargins(0, 0, 0, 0)
        server_row = QWidget()
        sr = Flow(server_row)
        sr.addWidget(self.put_button)
        sr.addWidget(self.raise_button)
        pv.addWidget(server_row)
        pv.addWidget(self.info, 1)
        page.addWidget(picked)
        low = QWidget()
        v = QVBoxLayout(low)
        v.setContentsMargins(0, 2, 0, 0)
        bar = QHBoxLayout()
        self.sql_of = ElideLabel("")
        self.sql_rewrite = QToolButton()
        self.sql_rewrite.setText("Rewrite")
        self.sql_rewrite.setToolTip("Throw away what is typed here and write the SQL again from "
                                    "what is on the map")
        bar.addWidget(self.sql_of, 1)
        bar.addWidget(self.sql_rewrite)
        v.addLayout(bar)
        self.sql_edit = QPlainTextEdit()
        self.sql_edit.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        self.sql_edit.setLineWrapMode(QPlainTextEdit.NoWrap)
        sqlcolour.attach(self.sql_edit)
        self.sql_edit.setPlaceholderText("The SQL of the thing picked, or of the whole landblock")
        v.addWidget(self.sql_edit, 1)
        self.sql_said = ElideLabel("")
        v.addWidget(self.sql_said)
        page.addWidget(low)
        page.setSizes([1000, 2000])
        self._sql_applying = False
        self.sql_for = None                    # what the text is the SQL of: (kind, item index)
        self.sql_unread = False                # typed, and not yet read
        self.sql_broken = None                 # why what is typed was not taken, or None
        self._sql_setting = False
        self.sql_timer = QTimer(self)
        self.sql_timer.setSingleShot(True)
        self.sql_timer.setInterval(SQL_WAIT)
        self.sql_timer.timeout.connect(self.sql_read_now)
        self.sql_edit.textChanged.connect(self._sql_typed)
        self.sql_rewrite.clicked.connect(lambda *_a: self.sql_follow(force=True))
        return page

    def _sql_subject(self):
        """(kind, index, title, text, why read-only or "") for what the SQL tab shows."""
        b = self.building
        if b is None or self.landblock is None:
            return (None, None, "", "", "Nothing is being edited: open a landblock, and choose what "
                    "to edit in the Edit menu, to see its SQL")
        # (locked, nothing is built at all, and the line above has said so)
        lock = "Base ACE's original: read-only" if self.looking_base else ""
        if self.new_gen is not None:
            return ("new", None, f"New generator {self.new_gen.wcid}: its weenie file, as it will be saved",
                    self.sql_text(), "A new generator's file is typed into in the Weenie panel, once saved")
        names = getattr(self.lookups, "weenie_names", {}) or {}
        k = self.sel_item
        if k is not None and 0 <= k < len(b.items):
            it = b.items[k]
            wcid = it.value("weenie_Class_Id")
            what = "landblock instance" if b.mode == INSTANCES else f"row {k + 1} of generator {b.generator}"
            return ("row", k, f"{wcid} {self.name_of(wcid)}".strip() + f": its {what}",
                    b.row_sql(k, names, self._lookups_for_writer()), lock)
        return ("all", None, self._sql_title(), self.sql_text(), lock)

    def _sql_blocks(self):
        """True, and said, while the SQL tab holds typing that was not taken: a save
        would otherwise write what is built without it and seem to have saved it."""
        if self.sql_unread:
            self.sql_read_now()
        if not self.sql_broken:
            return False
        self.say(f"Not saved: the SQL tab's text was not taken ({self.sql_broken}). Fix it there, "
                 "or press Rewrite on that tab to drop what was typed")
        return True

    def sql_follow(self, force=False):
        """Write the SQL tab's text from what is built - when the tab is looked at,
        and never over typing that has not been read or was refused, unless forced."""
        if not force and self.pages.currentWidget() is not self.sql_page:
            return False
        if self.sql_unread and not force:
            self.sql_read_now()                # typed a moment ago: read before anything replaces it
        kind, k, title, text, lock = self._sql_subject()
        if (self.sql_unread or self.sql_broken) and not force and self.sql_for == (kind, k):
            return False
        self.sql_timer.stop()
        self.sql_unread, self.sql_broken, self.sql_for = False, None, (kind, k)
        self.sql_of.setText(title)
        self.sql_edit.setReadOnly(bool(lock) or kind is None)
        self.sql_rewrite.setEnabled(not lock and kind is not None)
        if self.sql_edit.toPlainText() != text:
            self._sql_setting = True
            try:
                self.sql_edit.setPlainText(text)
            finally:
                self._sql_setting = False
        self.sql_said.setText(lock or SQL_HINT)
        return True

    def _sql_typed(self):
        if self._sql_setting or self.sql_edit.isReadOnly():
            return
        self.sql_unread = True
        self.sql_timer.start()

    def sql_read_now(self):
        """Read what is typed on the SQL tab; where it is this row, or all of what is
        built, it is taken (one Undo) and the map follows. Returns True when taken."""
        self.sql_timer.stop()
        b = self.building
        if not self.sql_unread or b is None or self.sql_for is None:
            return False
        self.sql_unread = False
        kind, k = self.sql_for
        got = placement.read_sql(self.sql_edit.toPlainText())
        if got.problems:
            why = got.problems[0]
        elif kind == "row" and (k is None or k >= len(b.items)):
            why = "the thing this was the SQL of is gone"
        else:
            changed, why = b.take_row(k, got) if kind == "row" else b.take_all(got)
            if why is None:
                self.sql_broken = None
                if changed:
                    if kind == "all":
                        self.sel_item = None
                    self._sql_applying = True
                    try:
                        self._edited()         # the thing picked stays picked: it may be another by now
                    finally:
                        self._sql_applying = False
                    self._did("changed in the SQL tab", "Taken from the SQL tab - on the map, not saved")
                    self.sql_said.setText("Taken - on the map, not saved")
                else:
                    self.sql_said.setText(SQL_HINT)
                return changed
        self.sql_broken = why
        self.sql_said.setText(f"Not taken - {why}")
        self.sql_said.setToolTip(str(why))
        return False
