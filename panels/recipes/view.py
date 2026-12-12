"""The recipe editor's form: every part of a recipe, changed in the fields, with the SQL it writes.

What a recipe is and what every field does is in `core/recipe/` (the model, the
reader and writer that reproduce ACE's own files byte for byte, the meaning of each
field read from ACE's source, and the checks). This is the form over that.

Step 14 took out the whole panel this file once built (its Library and Templates
pages, its own top bar and its own Open, New and Save): what is left is the half a
Recipe tab is made of. `RecipeTab` (`recipetab.py`) subclasses `RecipePanel` and does
not run its `__init__`: it builds the pieces itself and the form below is drawn on
them.

**Where the work happens.** A recipe file is a few kilobytes (the largest in ACE-World
is 9068, with 0.4 MB of cook book): it is read on the GUI thread and the preview is
written on it, a hundred milliseconds after the last edit rather than on each key. The
one bulk job is reading the folder the file is in, to see whether a pair or an id is
used twice there (the 2,766 retail recipes take 0.8s in the container): it runs on a
`QThread` (`_Scan`), and its answer is a dictionary lookup per check (`SetIndex`). The
facts of the cook book's weenies are read on another (`_Facts`). The tab stops both
when it closes (`RecipeTab.let_go`). Nothing computes while drawing.

**What changes a file.** Only the tab's File rows (Save recipe, Ctrl+S; Save recipe
as\u2026, Ctrl+Shift+S): a name he chooses, with a default named the way ACE-World names
recipe files, and refused if it holds an underscore. Opening, editing and checking
write nothing. A problem found is shown and never fixed. A save into the base ACE
folder is refused, whatever the recipe came from (`_write`, the tab's).

**Templates**. "Save as template\u2026" writes a copy of the recipe open,
as it is now, into the templates folder's `recipes` folder
(`core/templateproject.py`) under its own id (a template has no ranges), and the
recipe open is not changed.

**Editing keeps what it was not told to change.** An editor writes its own field when
the person types in it. A message he did not touch stays null or empty as the file had
it; a number is not clamped (`widgets.NumEdit`); a column ACE's server never reads is
shown, editable, and kept.
"""
import os

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (QCheckBox, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                               QPushButton, QVBoxLayout, QWidget)

from core import baseace, gcwindow, projectfolders, prompts, settings, templateproject
from core.recipe import meaning, rules, usable
from core.recipe.offer import next_id as offered_id
from core.recipe.files import default_file_name, read_folder
from core.recipe.model import ModGroup, Recipe
from core.recipe.sqlread import RecipeError, SqlParseError, parse_file
from core.recipe.sqlwrite import write
from core.roomy import Flow

from .groups import GroupBox
from .rows import RequirementTable
from core.recipe.recipewidgets import NumEdit, PickCombo, WcidEdit

K = "panel.recipes."
AS_TEMPLATE = "Save as template…"
SAVE, SAVE_AS = "Save recipe", "Save recipe as\u2026"      # File's rows
TEMPLATE_PROMPT = "recipes.template"          # core/prompts.py: the save confirmation that can be turned off
COOK_TAB = "Cook Book (source \u2192 target pairs)"
MODS_TAB = "Modifications"
# The Recipes panel's labels follow ACEForge's recipe screen: its names for the fields, with the SQL column beside each. ACEForge is MIT
# licensed, (c) 2025 ACEForge Contributors; see README.md, "Credits".
CREDIT = "Field names after ACEForge's recipe editor (MIT licence, \u00a9 2025 ACEForge Contributors)"
REFRESH_MS = 100


def ask(parent, title, text):
    return QMessageBox.question(parent, title, text, QMessageBox.Yes | QMessageBox.No,
                                QMessageBox.No) == QMessageBox.Yes


class _Scan(QThread):
    """Reads the recipes in a folder, off the GUI thread."""
    done = Signal(object, object, str)

    def __init__(self, folder, parent=None):
        super().__init__(parent)
        gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
        self.folder = folder

    def run(self):
        found, skipped = read_folder(self.folder, stop=self.isInterruptionRequested)
        if not self.isInterruptionRequested():
            self.done.emit(found, skipped, self.folder)


class _Facts(QThread):
    """Reads the facts of the cook book's weenies that decide whether a crafting item can
    be used on the item it is paired with (`core/recipe/usable.py`): from the current
    project's weenie folder where it has the file, else from the Base ACE library. Off
    the window's thread, since a cook book can name thousands."""
    done = Signal(object)

    def __init__(self, wcids, folder, parent=None):
        super().__init__(parent)
        gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
        self.wcids, self.folder = sorted(wcids), folder

    def run(self):
        try:
            files = usable.project_files(self.folder) if self.folder else {}
            got = {}
            usable.read_facts(self.wcids, files, baseace.library(), got)
        except Exception:                 # no facts: the checks that need them stay quiet
            got = {}
        if not self.isInterruptionRequested():
            self.done.emit(got)


class RecipePanel(QWidget):

    # ---- dialogs (replaced by a test) ----------------------------------------------


    # ---- the recipe tab -----------------------------------------------------------
    def _page(self):
        page = QWidget()
        return page, QVBoxLayout(page)

    def _about(self, text):
        """A section's plain-words explanation, wrapped: plain text, as easy to read
        as the fields, with a little air under it before the first field."""
        label = QLabel(text)
        label.setWordWrap(True)
        label.setContentsMargins(0, 0, 0, 6)
        return label

    def _section(self, title, layout=None):
        """(a group box titled in bold, the layout to fill): the headings are what the
        eye finds first on a long page, and the fields under them stay plain."""
        box = QGroupBox(title)
        heading = box.font()
        heading.setBold(True)
        box.setFont(heading)
        inner = QWidget()
        plain = inner.font()
        plain.setBold(False)
        inner.setFont(plain)
        holder = QVBoxLayout(box)
        holder.setContentsMargins(0, 0, 0, 0)
        holder.addWidget(inner)
        lay = layout(inner) if layout is not None else self._form()
        if layout is None:
            inner.setLayout(lay)
        return box, lay

    def _retired_toggled(self, on):
        settings.save_value(K + "retired skills", bool(on))
        box = self.fields["skill"]
        box.choices = meaning.skill_choices(bool(on))
        keep = box.value()
        box._fill()
        box.set_value(keep if keep is not None else 0)

    def _ignored_toggled(self, on):
        settings.save_value(K + "show ignored", bool(on))
        self.ignored_box.setVisible(bool(on))

    def _form(self):
        f = QFormLayout()
        f.setRowWrapPolicy(QFormLayout.WrapLongRows)
        return f

    def _editor(self, attr, kind, tip):
        if kind == "skill":
            w = PickCombo(meaning.skill_choices(self.retired_skills.isChecked()), letters=14,
                          others={v: f"{n}  (retired or unused)" for v, n in meaning.skill_choices()})
            w.picked.connect(lambda v: self._set(attr, v))
        elif kind == "tinker":
            w = PickCombo([(v, f"{v}  {label}") for v, label in meaning.TINKER_CHOICES], letters=22)
            w.picked.connect(lambda v: self._set(attr, v))
        elif kind == "wcid":
            w = WcidEdit(self.name_index)
            w.changed.connect(lambda v: self._set(attr, v))
        elif kind == "int":
            w = NumEdit("uint", width=10)
            w.changed.connect(lambda v: self._set(attr, v))
        elif kind == "float":
            w = NumEdit("float", width=10)
            w.changed.connect(lambda v: self._set(attr, float(v)))
        else:
            w = QLineEdit()
            w.textEdited.connect(lambda t: self._set(attr, t or None))
        w.setToolTip(tip)
        self.fields[attr] = w
        return w

    def _build_recipe_tab(self):
        page, lay = self._page()
        self.recipe_note = QLabel("")
        self.recipe_note.setWordWrap(True)
        lay.addWidget(self.recipe_note)
        self.start_button = QPushButton("Start a recipe with this id")
        self.start_button.clicked.connect(self.start_recipe)
        lay.addWidget(self.start_button)

        self.recipe_box = QWidget()
        rl = QVBoxLayout(self.recipe_box)
        rl.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.recipe_box)

        self.how_label = self._about(meaning.HOW_IT_WORKS)
        rl.addWidget(self.how_label)
        self.pair_label = QLabel("")
        self.pair_label.setWordWrap(True)
        self.pair_button = QPushButton("Set the Cook Book pairs...")
        self.pair_button.setToolTip("Go to the \"Cook Book\" page: the crafting item and the items "
                                    "it is used on")
        self.pair_button.clicked.connect(lambda _c=False: self.tabs.setCurrentWidget(self.cook_tab))
        rl.addWidget(self.pair_label)
        bar = QWidget()
        Flow(bar).addWidget(self.pair_button)
        rl.addWidget(bar)
        self.retired_skills = QCheckBox("List the retired and unused skills too")
        self.retired_skills.setToolTip(
            "Off: the skill list holds the skills a player can have now (ACE's ValidSkills). "
            "On: also the ones ACE marks Retired or Unimplemented (Axe, Sword, Gearcraft...). "
            "A recipe that already uses one shows it either way.")
        self.retired_skills.setChecked(bool(settings.load_value(K + "retired skills", False, bool)))
        self.retired_skills.toggled.connect(self._retired_toggled)
        self.show_ignored = QCheckBox("Show the columns the server ignores")
        self.show_ignored.setToolTip(meaning.IGNORED_ABOUT)
        self.show_ignored.setChecked(bool(settings.load_value(K + "show ignored", False, bool)))
        self.show_ignored.toggled.connect(self._ignored_toggled)

        head = self._form()
        self.id_edit = NumEdit("uint", width=10)
        self.id_edit.setToolTip("The recipe's id: its row's key. The file starts with a "
                                "DELETE of this id, so importing it replaces that recipe.")
        self.id_edit.changed.connect(self._set_id)
        head.addRow("Recipe ID  (id)", self.id_edit)
        rl.addLayout(head)

        for title, about, fields in meaning.SECTIONS:
            box, form = self._section(title)
            form.addRow(self._about(about))
            for attr, label, kind, tip in fields:
                form.addRow(label, self._editor(attr, kind, tip))
            rl.addWidget(box)
            if fields[0][0] == "skill":
                form.addRow("", self.retired_skills)
                self.chance_skill = NumEdit("uint", width=6)
                self.chance_skill.show_value(200)
                self.chance_skill.changed.connect(lambda _v: self._chance())
                # The answer has a line of its own, two lines tall whatever it says:
                # beside the number it wrapped differently for each answer, and the
                # page jumped as he typed.
                self.chance_label = QLabel("")
                self.chance_label.setWordWrap(True)
                self.chance_label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
                self.chance_label.setFixedHeight(2 * self.chance_label.fontMetrics().lineSpacing() + 4)
                bold = self.chance_label.font()
                bold.setBold(True)
                self.chance_label.setFont(bold)
                row = QWidget()
                fl = Flow(row)
                fl.addWidget(QLabel("for a player whose skill is"))
                fl.addWidget(self.chance_skill)
                form.addRow("Try the chance", row)
                form.addRow("", self.chance_label)

        box, bl = self._section(meaning.DESTROY_TITLE, QVBoxLayout)
        bl.addWidget(self._about(meaning.DESTROY_ABOUT))
        for title, stem, who, when in meaning.DESTROYS:
            sub = QGroupBox(title)
            form = self._form()
            sub.setLayout(form)
            # the two numbers share a line (they wrap apart in a narrow window): four
            # blocks of three rows each made the page a third longer than it need be
            numbers = QWidget()
            nl = Flow(numbers)
            for part, label, kind in meaning.DESTROY_LABELS:
                tip = meaning.DESTROY_HELP[part].format(who=who, when=when)
                editor = self._editor(f"{stem}_{part}", kind, tip)
                if kind == "text":
                    form.addRow(numbers)
                    form.addRow(label, editor)
                else:
                    pair = QWidget()
                    pl = QHBoxLayout(pair)
                    pl.setContentsMargins(0, 0, 12, 0)
                    pl.addWidget(QLabel(label))
                    pl.addWidget(editor)
                    nl.addWidget(pair)
            bl.addWidget(sub)
        rl.addWidget(box)

        bar = QWidget()
        Flow(bar).addWidget(self.show_ignored)
        rl.addWidget(bar)
        box, form = self._section(meaning.IGNORED_TITLE)
        self.ignored_box = box
        form.addRow(self._about(meaning.IGNORED_ABOUT))
        for attr, label, kind, tip in meaning.IGNORED:
            form.addRow(label, self._editor(attr, kind, tip))
        form.addRow("Last modified", self._editor(
            "last_modified", "text",
            "The database's own record of when the row changed, written as ACE writes it "
            "(yyyy-MM-dd HH:mm:ss). ACE's recipe code does not read it."))
        if not self.show_ignored.isChecked():   # hidden only: shown, it comes with its layout, not as a window
            box.hide()
        rl.addWidget(box)
        self.credit = QLabel(CREDIT)
        self.credit.setEnabled(False)          # dimmed: a credit, not a control
        self.credit.setWordWrap(True)
        lay.addWidget(self.credit)
        lay.addStretch(1)
        self.tabs.addTab(page, "Recipe")

    def _build_requirements_tab(self):
        page, lay = self._page()
        intro = QLabel("Requirements are checked before anything else, one object at a "
                       "time. " + meaning.REQUIREMENT_RULE)
        intro.setWordWrap(True)
        lay.addWidget(intro)
        self.req_tables = {}
        for index, title in ((0, "The target item (the one it is used on)"),
                             (1, "The source item (the one that is used)"),
                             (2, "The player"), (None, "Other objects (never checked)")):
            t = RequirementTable(self, index, title)
            self.req_tables[index] = t
            lay.addWidget(t)
        lay.addStretch(1)
        self.tabs.addTab(page, "Requirements")

    def _build_groups_tab(self):
        page, lay = self._page()
        intro = QLabel("A modification group (ACE's recipe_mod) is a set of changes made after the craft, when it "
                       "succeeds or when it fails. Groups run in this order.")
        intro.setWordWrap(True)
        lay.addWidget(intro)
        bar = QWidget()
        flow = Flow(bar)
        self.add_group_button = QPushButton("+ Add Modification group")
        self.add_group_button.clicked.connect(self.add_group)
        flow.addWidget(self.add_group_button)
        lay.addWidget(bar)
        self.group_holder = QVBoxLayout()
        lay.addLayout(self.group_holder)
        lay.addStretch(1)
        self.group_boxes = []
        self.tabs.addTab(page, MODS_TAB)

    # ---- loading ---------------------------------------------------------------------


    def project_name(self):
        """The current project's name (the Project menu's), or None."""
        return self.projects.current() if self.projects is not None else None


    def next_id(self):
        """The id offered for a new recipe, as text (`core/recipe/offer.py`, which the New recipe
        window asks too): the current project's next free recipe id when it has recipe id ranges
        with room, else one past the highest of the folder read and of the stock recipes; "" when
        neither is in hand. `id_note` says, in one line, whose range it came from or why not."""
        text, self.id_note = offered_id(self.services.get("projects"), self.project_name(),
                                            [f.recipe_id for f in self._scanned or ()], self.library.lib)
        return text


    # ---- the templates (core/templateproject.py) ------------------------------------


    def _confirm_template(self, text):
        """The question before a copy is saved as a template: one that can be turned
        off (`core/prompts.py`), since the copy is a new file and never replaces one."""
        swap = prompts.swapped(self, "confirm", self._confirm_own)
        return prompts.ask(TEMPLATE_PROMPT, self, AS_TEMPLATE, text,
                           instead=None if swap is None else (lambda: swap(AS_TEMPLATE, text)))

    def save_as_template(self):
        """Write a copy of the recipe open, as it is now, into the templates folder's
        recipes folder. The recipe open, its file and its unsaved state stay as they
        are. Says what it did."""
        if self.rf is None or self.rf.recipe is None:
            said = "Open or start a recipe first"
            self.status.setText(said)
            return said
        self.flush()
        new = self.rf.recipe.id
        if not self._confirm_template(f"Save a copy of this recipe into your templates folder, "
                                         f"as recipe {new}?\n\nThe recipe open is not changed."):
            said = "Not saved as a template"
            self.status.setText(said)
            return said
        name, text = default_file_name(self.rf, self.names), self.sql()
        try:
            path, tpl = templateproject.save_file(self.projects, projectfolders.RECIPES, name, text)
        except templateproject.TemplateError as e:
            self.status.setText(str(e))
            return str(e)
        self.templates.refresh()
        said = (f"Saved as template recipe {new} in {tpl}: {os.path.basename(path)}. "
                "The recipe open is unchanged.")
        self.status.setText(said)
        return said

    def _in_base(self, path):
        """The base ACE folder a path lies in, or None."""
        base = self.services.get("baseace")
        full = os.path.normcase(os.path.abspath(path))
        for folder in (base.folders if base is not None else ()):
            root = os.path.normcase(os.path.abspath(folder))
            if full == root or full.startswith(root.rstrip("/\\") + os.sep):
                return folder
        return None


    def start_recipe(self):
        if self.rf is None or self.rf.recipe is not None:
            return
        self.rf.recipe = Recipe(id=self.rf.deleted_id)
        self.rf.deleted_id = None
        self._load_all()
        self.changed()

    def _load_all(self):
        rf = self.rf
        recipe = rf.recipe
        self.tabs.setEnabled(True)
        has = recipe is not None
        self.recipe_box.setVisible(has)
        self.start_button.setVisible(not has)
        self.recipe_note.setText(
            "" if has else f"This file only deletes recipe {rf.deleted_id}: ACE-World "
            "marks a removed recipe this way, and there is nothing else in it to edit.")
        for i in range(1, self.tabs.count() - 1):
            self.tabs.setTabEnabled(i, has)
        self.tabs.setTabEnabled(self.tabs.indexOf(self.preview), True)
        self._loading = True
        try:
            if has:
                self.id_edit.show_value(recipe.id)
                for attr, w in self.fields.items():
                    v = getattr(recipe, attr)
                    if isinstance(w, PickCombo):
                        w.set_value(v)
                    elif isinstance(w, (WcidEdit, NumEdit)):
                        w.show_value(v)
                    else:
                        w.setText("" if v is None else str(v))
                self._chance()
                for t in self.req_tables.values():
                    t.load(recipe)
                self._rebuild_groups()
            self.cook_tab.load(rf)
        finally:
            self._loading = False
        self._update_buttons()

    def _rebuild_groups(self):
        for box in self.group_boxes:
            self.group_holder.removeWidget(box)
            box.setParent(None)
            box.deleteLater()
        self.group_boxes = []
        for n, g in enumerate(self.rf.recipe.groups, 1):
            box = GroupBox(self, g, n)
            self.group_holder.addWidget(box)
            self.group_boxes.append(box)

    # ---- editing ------------------------------------------------------------------------
    def _set(self, attr, value):
        if self._loading or self.rf is None or self.rf.recipe is None:
            return
        setattr(self.rf.recipe, attr, value)
        if attr in ("skill", "difficulty", "salvage_type"):
            self._chance()
        self.changed()

    def _set_id(self, value):
        if self._loading or self.rf is None or self.rf.recipe is None:
            return
        self.rf.recipe.id = value
        self.changed()

    def _chance(self):
        r = self.rf.recipe if self.rf is not None else None
        if r is None:
            return
        skill = self.chance_skill.value() or 0
        if r.salvage_type > 0:
            text = ("A tinkering recipe: the chance comes from the material and "
                    "workmanship, not from the difficulty.")
        elif not meaning.has_roll(r):
            text = "There is no roll: this recipe always succeeds."
        else:
            text = (f"{meaning.success_chance(skill, r.difficulty) * 100:.1f}% "
                    "(and the player must be Trained in the skill)")
        self.chance_label.setText(text)

    def add_group(self):
        if self.rf is None or self.rf.recipe is None:
            return
        self.rf.recipe.groups.append(ModGroup())
        self._rebuild_groups()
        self.changed()

    def remove_group(self, group):
        groups = self.rf.recipe.groups
        if group in groups:
            groups.remove(group)
            self._rebuild_groups()
            self.changed()


    def flush(self):
        """Do the pending refresh now."""
        if self._timer.isActive():
            self._timer.stop()
            self._refresh()

    # ---- preview and problems --------------------------------------------------------------
    def sql(self):
        """The exact text Save would write."""
        return write(self.rf, self.lk) if self.rf is not None else ""


    def _facts_known(self):
        """The facts read so far of this cook book's weenies; the ones not yet read are
        asked for on a thread, and the checks run again when they arrive."""
        if self.rf is None or self.rf.recipe is None:
            return {}
        want = {w for c in self.rf.cook for w in (c.source, c.target) if w}
        missing = want - self._facts.keys()
        if missing and (self._facts_thread is None or not self._facts_thread.isRunning()):
            _name, folder = projectfolders.for_current(self.projects, projectfolders.WEENIES)
            self._facts_thread = _Facts(missing, folder, self)
            self._facts_thread.done.connect(self._facts_in)
            self._facts_thread.start()
        return {w: self._facts[w] for w in want if self._facts.get(w) is not None}

    def _facts_in(self, got):
        if self.sender() is not self._facts_thread:
            return
        for w in self._facts_thread.wcids:
            self._facts[w] = got.get(w)
        self._facts_thread.wait()
        self._facts_thread = None
        self._refresh()


    def library_arrived(self):
        """The stock recipes have been read: the checks that compare with them run again."""
        if self.rf is not None:
            self._refresh()

    def _set_index(self):
        """The other recipes of the folder, as a lookup, leaving this file out."""
        if not self._scanned:
            return ()
        key = (id(self._scanned), self.path)
        if self._index is None or self._index[0] != key:
            self._index = (key, rules.SetIndex(self._scanned, skip_path=self.path))
        return self._index[1]


    # ---- the folder ------------------------------------------------------------------------
    def scan(self, folder):
        """Read the recipes beside the open file, on a thread, for the checks that need
        the whole set."""
        if self._scan is not None:
            self._scan.requestInterruption()
            self._scan.wait()
        self._scanned = None
        self._scanned_folder = folder
        self._scan = _Scan(folder, self)
        self._scan.done.connect(self._scanned_in)
        self._scan.start()


    # ---- saving ----------------------------------------------------------------------------


    def _stop_scan(self):
        """Stop the folder read before a file is swapped in: on Windows a file another
        handle has open cannot be replaced, and the read opens each file in turn.
        The folder being read, or None when no read was running."""
        if self._scan is None or not self._scan.isRunning():
            return None
        self._scan.requestInterruption()
        self._scan.wait()
        return self._scanned_folder


    # ---- the window closing: asked by the shell with every panel's work -------------------


    def _rescan_saved(self, path):
        """Put the file just written into the folder's set, so the checks see it."""
        if self._scanned is None or os.path.normcase(os.path.abspath(os.path.dirname(path))) \
                != os.path.normcase(os.path.abspath(self._scanned_folder)):
            return
        try:
            fresh = parse_file(path)
        except (RecipeError, SqlParseError, OSError, UnicodeDecodeError, KeyError):
            return
        here = os.path.normcase(os.path.abspath(path))
        self._scanned = [f for f in self._scanned if os.path.normcase(os.path.abspath(f.path)) != here] + [fresh]
        self._index = None


