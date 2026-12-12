"""The panel's side pages: the landblock's name, and the Project and Template weenies
lists (`view.py`'s docstring says how the editor works). The SQL you type into is the landblock
tab's SQL view (`lbtab.py`); the old SQL tab went with the whole panel (step 14).

A part of `PlacementPanel` (its methods, unchanged), split out of `view.py` with no
change in behaviour.
"""
import json
import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QInputDialog, QLabel, QLineEdit, QListView, QSplitter, QVBoxLayout, QWidget

from core import decallink, settings, projects as projects_mod, templateproject

from .common import K, NO_PROJECT_WEENIES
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
        self._say_landblock()

    def _dungeon_names_ready(self, found):
        self.dungeon_names.found = found
        decallink.set_found(found)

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
        # "How a weenie is placed" the top third, the weenies the lower two thirds: made here,
        # put over the lists by the tab's right pane (`tabside.set_how`)
        self._build_template_box()
        self.names_split = QSplitter(Qt.Vertical)
        self.names_split.addWidget(top)
        self.names_split.setChildrenCollapsible(False)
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
        """A weenie list on the right was shown: the project's weenies are listed when theirs is.
        "How a weenie is placed" stands over the lists (`tabside.py`, `set_how`)."""
        page = self.pages.currentWidget()
        if page is self.project_page:
            self.fill_project_weenies()
        elif page is self.template_tab_page:
            self.fill_template_weenies()

    # the landblock tab's SQL view follows what is built and holds a save while its typing does not
    # read (`lbtab.py`); a generator's heading has no SQL of its own (its weenie tab's)
    def sql_follow(self, force=False):
        return False

    def _sql_blocks(self):
        return False
