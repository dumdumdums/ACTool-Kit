"""The Relative placement generator as a heading of a generator weenie's tab (step 5 of the
window's rebuild, piece 3; his "go", Dec 2; his "A with the rule", Nov 30, and the canvas boards
"Generator-A" and "Generator-bar"). The weenie tab's side is `panels/weenie/genheads.py`; the shell
lends this module's `build` to it (`Frame._gen_headings`, the part `core.panes.HEADINGS` of
`meta.py`), so neither panel imports the other.

**Today's page, not a new one.** The heading is the Landblock editor's own "Relative placement
generator" page (`alone.py`, `GeneratorAlone`) made by a `PlacementPanel` of its own (`GenPanel`,
made with the tab's id and never shown, as a landblock tab makes one): the way of making rows, Add
weenie…, Click to place, Radius, Heading, Height offset, Snap, "Offsets turn with the generator",
the ring, line and grid templates with "Add these rows", Duplicate, Delete and Remove; the rows it
does not lay out are listed and written back as they were read. The page's own "Open a generator…",
"Open as the generator", "New generator", the generator's drop-down (its Name, project, WCID and a new
generator's basics: the weenie tab has them), and Save generator, Save generator as… and Show SQL went
with the whole panel (step 14; his "drop", Dec 5): the tab's Save writes the weenie, the dock's SQL
Preview shows it.

**The weenie is the generator.** The page is laid out from the tab's weenie (`follow`: the weenie
written by the tab's own writer and read by the placement reader, as a file would be) whenever its
generator rows, its GeneratorRadius, its WCID or its Name change, and from nothing else; an edit on
the page is put on the weenie at once (`put`: the weenie with the page's rows - and, scattered, its
radius - one step of the tab's Undo, its words the page's). So the tab's Undo and Redo, Save,
Modified, Problems and SQL Preview cover the heading's edits with no history of its own: the page's
Undo and Redo are the tab's.

**Its right pane** is a landblock tab's: **Weenies** - "Add
weenie…" and "Click to place" over the page's own list of weenies; **To place** - the project's list,
its Place arming Click to place for that weenie; **Not on the map** - the rows the page lists but does
not lay out (kept here as a heading: a landblock tab's go to its Problems, but this tab's Problems are
the weenie's); **Inspector** - the row picked and its fields (the page's "Row picked"), shown at a click
unless the tick at the Inspector's foot (the landblock tab's own, one setting) is off. The headings are
underlined words, as a landblock tab's (`tabside.WordPages`).

**Where the work happens**: the `GenPanel` is made the first time the heading is shown, not when the
tab opens (`ensure`); it reads names and footprints on its own worker, as a landblock tab does, stopped
when the tab closes. A layout is a few dozen rows, on the window's thread, after each change.
"""
import copy
import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QListWidget, QListWidgetItem, QScrollArea, QToolButton, QVBoxLayout,
                               QWidget)

from core.counting import counted
from core import placealone, placeedit, placement, settings
from core.roomy import Flow

from .alone import GeneratorAlone
from .lbtab import FOLLOW, FOLLOW_KEY, FOLLOW_TIP
from .tabside import INSPECTOR, NOT_ON_MAP, TO_PLACE, WEENIES, TabSide
from .view import CLOSE_WAIT_MS, PlacementPanel

ADD_TIP = ("Find a weenie by WCID or name and add a row of it: placed where you next click on the grid "
           "(Esc cancels), or, scattered, at once")
GEN_ID = "{tab}:generator"          # the hidden panel's own tab id
STEP = "Spawns: {words}"            # a step of the tab's Undo made on the heading
WHICH = "Generator {wcid} {name}: {n}{reach}"
WHICH_FAR = ". Outdoors, a row past the landblock's edge or on a slope too steep to walk is not made"
TO_PLACE_ARMED = "Click the grid to place {wcid} {name} as a row of this generator; Esc to stop"
TO_PLACE_SCATTER = "{wcid} {name}: scattered rows are added with Add weenie…"
TO_PLACE_SHOWN = ("{wcid} stands on landblock 0x{lb:04X}: open that landblock's tab from Explorer ▸ "
                  "Landblocks to see it there")
NOT_ON_MAP_EMPTY = "Every row is laid out on the grid."
# its headings: a landblock tab's, with Not on the map kept (its Problems are the weenie tab's) and no Traps
GEN_HEADINGS = (WEENIES, TO_PLACE, NOT_ON_MAP, INSPECTOR)
GENERATOR_TABLE = "weenie_properties_generator"


def take_out(page, tabs=None):
    """A page taken out of the scroll area a page row put it in (and its tab out of `tabs`), to be
    put elsewhere. Only reparented, the old scroll area keeps it as its widget and goes on resizing
    it to its own hidden size while the new one resizes it to the room shown: the two did so for ever
    (a crash once a pane beside it was unfolded)."""
    if tabs is not None and tabs.indexOf(page) >= 0:
        tabs.removeTab(tabs.indexOf(page))
    view = page.parentWidget()
    area = view.parentWidget() if view is not None else None
    if isinstance(area, QScrollArea) and area.widget() is page:
        area.takeWidget()
    return page


class GenPage(GeneratorAlone):
    """The page on a generator's tab: its edits put on the tab's weenie (module docstring)."""
    owner = None                  # the GenHeading, once the page is made
    _loading = False              # laid out from the weenie: no edit
    _words = None                 # what the next edit is called
    _burst = None                 # and the burst it joins (a heading typed step by step)
    off_map = None                # Not on the map's list

    # ---- the edits, each named -----------------------------------------------------------
    def _named(self, words, burst=None):
        self._words, self._burst = words, burst

    def _clicked_at(self, x, y):
        wcid = self.adding if self.adding is not None else self.to_place
        self._named(f"placed {self.name_of(wcid) or wcid}")
        super()._clicked_at(x, y)

    def _moved(self, i, x, y):
        self._named("moved a spawn")
        super()._moved(i, x, y)

    def _turned(self, i, delta):
        self._named("turned a spawn", ("turn", i))
        super()._turned(i, delta)

    def _heading_set(self, value):
        self._named("heading", ("heading", self.sel))
        super()._heading_set(value)

    def _height_set(self, value):
        self._named("height offset", ("height", self.sel))
        super()._height_set(value)

    def _field_set(self, col):
        self._named(f"row {self.sel + 1 if self.sel is not None else ''} {col}".replace("  ", " "))
        super()._field_set(col)

    def delete_picked(self):
        self._named("removed a row")
        super().delete_picked()

    def duplicate_picked(self):
        self._named("duplicated a spawn")
        super().duplicate_picked()

    def add_weenie(self):
        self._named("added a scattered row")
        super().add_weenie()

    def add_template(self):
        self._named(f"{self.tpl_kind.currentText().lower()} of rows")
        super().add_template()

    def _mode_picked(self):
        self._named("rows made " + ("scattered" if self.mode() == placealone.SCATTER_MODE
                                    else "each at a spot of its own"))
        super()._mode_picked()

    def _radius_set(self, value):
        super()._radius_set(value)
        if self.mode() == placealone.SCATTER_MODE and not self._loading and self.owner is not None:
            self.owner.put(STEP.format(words="radius changed"), "radius")

    def _changed(self, select=None, edited=False):
        super()._changed(select, edited)
        words, key = self._words, self._burst
        self._words = self._burst = None
        if edited and not self._loading and self.owner is not None:
            self.owner.put(STEP.format(words=words or "the rows"), key)

    # ---- the tab's Undo and Redo, not the page's ----------------------------------------
    def undo(self):
        if self.owner is not None:
            self.owner.host.undo()

    def redo(self):
        if self.owner is not None:
            self.owner.host.redo()

    # ---- what the page shows -----------------------------------------------------------
    def _picked(self, i):
        self.sel = self.thing_row[i] if 0 <= i < len(self.thing_row) else None
        self._fill_rows()
        self._update_state()
        if self.sel is not None and self.owner is not None:
            self.owner.inspect()

    def refresh(self):
        super().refresh()
        if self.off_map is None or self.b is None:
            return
        self.off_map.clear()
        n = 0
        for k, it in enumerate(self.b.items):
            if placealone.not_drawn(self.b, it) and self.b.where_kind(it) != placeedit.SCATTER:
                item = QListWidgetItem(self.row_text(k))
                item.setToolTip(item.text())
                item.setData(Qt.UserRole, k)
                self.off_map.addItem(item)
                n += 1
        if not n:
            self.off_map.addItem(QListWidgetItem(NOT_ON_MAP_EMPTY))
        if self.owner is not None and self.owner.side is not None:
            side = self.owner.side
            i = side.indexOf(self.off_map)
            if i >= 0:
                side.setTabText(i, f"{NOT_ON_MAP} ({n})" if n else NOT_ON_MAP)

    def which_text(self):
        """The line over the grid, short, its whole in the tip."""
        b = self.b
        far = placealone.reach(b)
        over = placealone.counts_note(self.opened, b.generator_rows()) if self.opened else ""
        return (WHICH.format(wcid=b.generator, name=self.name_of(b.generator), n=counted(len(b.items), "row"),
                             reach=f", the farthest {far:.1f} m out" if far > 0 else "")
                + (f". More than its max: {over}" if over else ""))

    def _update_state(self):
        super()._update_state()
        if self.b is not None and placealone.reach(self.b) > 0:
            self.which.setToolTip(self.which.text() + WHICH_FAR)

    def edit_rows(self):
        return [(self.dup_row, "duplicate"), (self.delete_row, "delete")]

    # ---- laid out from the weenie ---------------------------------------------------------
    def load_weenie(self, weenie, text, path):
        """The tab's weenie laid out: its generator rows read from its SQL (`text`, the tab's own
        writer's) as from a file; the row picked kept where it still is."""
        got = placement.read_sql(text, path or None)
        wcid = weenie.class_id
        facts = got.weenies.get(wcid) or placement.Facts(wcid)
        facts.path = path or None
        rows = [r for r in got.generators if r.value("object_Id") == wcid]
        keep = self.sel
        self._loading = True
        try:
            self.is_new, self.source, self.loaded = False, path or None, len(rows)
            self.adding = None
            self.opened = weenie
            self.b = placealone.alone(wcid, rows, facts, self.turned.isChecked(), self.facing.value())
            self.radius.blockSignals(True)
            self.radius.setValue(facts.radius if facts.radius is not None else placealone.DEFAULT_RADIUS)
            self.radius.blockSignals(False)
            if rows:
                self._set_mode(placealone.mode_of(self.b))
            self.sel = keep if keep is not None and keep < len(self.b.items) else None
            self.dirty = False
            self._changed()
        finally:
            self._loading = False
            self._words = self._burst = None


class GenPanel(PlacementPanel):
    """The Landblock editor made for a generator's heading: never shown, its page and its To place
    taken into the tab (module docstring)."""
    alone_class = GenPage

    def __init__(self, services, tab_id, owner):
        self.gen_owner = None
        super().__init__(services, tab_id=tab_id)
        self.gen_owner = owner
        take_out(self.alone)                           # the page goes into the weenie tab's bar
        self.landblock_side = self.pages              # kept: the hidden landblock page's lists use it

    def say(self, text):
        """The page's words (and To place's) on the weenie tab's line; the hidden landblock page's own
        (Base ACE's landblocks read, the dats) stay on its own line, never shown."""
        super().say(text)
        owner = getattr(self, "gen_owner", None)
        if owner is not None and sys._getframe(1).f_locals.get("self") is not self:
            owner.said(text)


class GenHeading:
    """What the weenie tab knows of the heading (`panels/weenie/genheads.py`): its page, its right
    pane, `follow`, `ensure`, `edit_rows` and `let_go`."""

    def __init__(self, services, host):
        self.services, self.host = services, host
        self.panel = None                 # the GenPanel, made the first time the heading is shown
        self.page = QWidget()             # the heading's page in the tab's bar
        QVBoxLayout(self.page).setContentsMargins(0, 0, 0, 0)
        self.side_box = QWidget()         # the right pane's part, in place of Preview while shown
        QVBoxLayout(self.side_box).setContentsMargins(0, 0, 0, 0)
        self.side_box.hide()
        self.side = None
        self.follow_box = None
        self._sig = None                  # what the page was last laid out from (`_signature`)

    def side_part(self):
        return self.side_box

    def ensure(self):
        """The page made, once. Whether it is there."""
        if self.panel is not None:
            return True
        self.panel = panel = GenPanel(self.services, GEN_ID.format(tab=self.host.tab_id), self)
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(panel.shutdown)     # its worker stopped if the window closes first
        page = panel.alone
        page.owner = self
        take_out(page.names_page, page.pages)
        take_out(page.row_page, page.pages)
        self.page.layout().addWidget(page)
        split = page.layout().itemAt(0).widget()          # the grid beside Rows and Templates
        split.setSizes([700, 300])                         # mine: the grid the larger, its pane on the right
        self.side = side = TabSide(headings=GEN_HEADINGS)
        # the page's one list straight under "Add weenie…", in place of the landblock's three lists'
        # own row of pages: one scroll area inside another resized each other for ever here
        side.inner.hide()
        side.weenies.addWidget(page.names_page)
        how = QWidget()
        flow = Flow(how)
        add = QToolButton()
        add.setText("Add weenie…")
        add.setToolTip(ADD_TIP)
        add.clicked.connect(lambda *_a: page.add_weenie())
        place = QToolButton()
        place.setDefaultAction(page.place_button)
        flow.addWidget(add)
        flow.addWidget(place)
        self.add_button, self.place_tool = add, place
        side.set_how(how)
        side.weenies.setSizes([how.sizeHint().height(), 0, 1000])     # the buttons, (the lists' row), the list
        to_place = take_out(panel.to_place_page)          # out of the hidden landblock's own pane
        to_place.place = self.place_listed          # Place arms Click to place here
        to_place.show = self.show_listed
        side.addTab(to_place, TO_PLACE)
        page.off_map = QListWidget()
        page.off_map.setToolTip("The generator's rows not laid out on the grid - in a cell of their own, in its "
                                "inventory or shop - kept as they were read")
        page.off_map.itemClicked.connect(self._off_map_clicked)
        side.addTab(page.off_map, NOT_ON_MAP)
        self.follow_box = QCheckBox(FOLLOW)
        self.follow_box.setToolTip(FOLLOW_TIP)
        self.follow_box.setChecked(settings.load_value(FOLLOW_KEY, True, bool))
        self.follow_box.toggled.connect(lambda on: settings.save_value(FOLLOW_KEY, bool(on)))
        side.addTab(page.row_page, INSPECTOR)
        panel.pages = side                          # To place's count and the page's lists find it
        lay = self.side_box.layout()
        lay.addWidget(side, 1)
        lay.addWidget(self.follow_box)              # at the pane's foot, shown under Inspector alone
        side.outer.currentChanged.connect(lambda *_a: self.follow_box.setVisible(side.heading_shown() == INSPECTOR))
        self.follow_box.setVisible(side.heading_shown() == INSPECTOR)
        to_place.refresh()
        self.follow(self.host.weenie, force=True)
        page.fit()
        return True

    # ---- the right pane ----------------------------------------------------------------
    def inspect(self):
        """A row picked on the grid: the Inspector shown, unless the tick says not."""
        if self.side is not None and (self.follow_box is None or self.follow_box.isChecked()):
            self.side.show_heading(INSPECTOR)

    def _off_map_clicked(self, item):
        k = item.data(Qt.UserRole)
        page = self.panel.alone
        if isinstance(k, int) and page.b is not None and 0 <= k < len(page.b.items):
            page.rows.setCurrentRow(k)

    def place_listed(self, wcid):
        """To place's Place: Click to place goes down for that weenie, a row of this generator."""
        page = self.panel.alone
        name = page.name_of(wcid) or ""
        if page.mode() == placealone.SCATTER_MODE:
            self.said(TO_PLACE_SCATTER.format(wcid=wcid, name=name).replace("  ", " "))
            return False
        page.to_place = wcid
        page.place_button.setChecked(True)
        self.said(TO_PLACE_ARMED.format(wcid=wcid, name=name).replace("  ", " "))
        return True

    def show_listed(self, wcid, spots):
        if not spots:
            return False
        self.said(TO_PLACE_SHOWN.format(wcid=wcid, lb=spots[0].landblock))
        return False

    def said(self, text):
        status = getattr(self.host, "status", None)
        if status is not None and text:
            status.setText(text)

    # ---- one weenie --------------------------------------------------------------------
    def _signature(self, weenie):
        """What the layout is made from: the WCID, the Name, the generator rows as written and the
        GeneratorRadius. Another edit to the weenie leaves the page as it is."""
        rows = weenie.tables.get(GENERATOR_TABLE) or []
        written = [sorted((k, str(v)) for k, v in r.items() if k != "_comment") for r in rows]
        return weenie.class_id, weenie.name, written, placealone.radius_of(weenie)

    def follow(self, weenie, force=False):
        """The tab's weenie, laid out again where what the layout is made from changed."""
        if self.panel is None or weenie is None:
            return False
        sig = self._signature(weenie)
        if not force and sig == self._sig:
            return False
        self._sig = sig
        self.panel.alone.load_weenie(weenie, self.host.writer.write(weenie), self.host.path or "")
        return True

    def put(self, words, key=None):
        """An edit on the page: the tab's weenie with the page's rows (and, scattered, its radius),
        one step of the tab's Undo."""
        host, page = self.host, self.panel.alone
        if host.weenie is None:
            return False
        w = copy.deepcopy(host.weenie)
        rows = page.b.generator_rows()
        if rows:
            w.tables[GENERATOR_TABLE] = rows
        else:
            w.tables.pop(GENERATOR_TABLE, None)
        radius = page._radius_to_write()
        was = placealone.radius_of(w)
        if radius is not None and (was is None or abs(was - radius) > 1e-9):
            w = placealone.with_radius(w, radius)
        self._sig = self._signature(w)
        return host.gen_put(w, words, key)

    def edit_rows(self):
        return self.panel.alone.edit_rows() if self.panel is not None else []

    def let_go(self):
        """The tab closed: the hidden panel's worker stopped."""
        if self.panel is None:
            return
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance()
        try:
            app.aboutToQuit.disconnect(self.panel.shutdown)
        except (RuntimeError, TypeError, AttributeError):
            pass
        self.panel.shutdown(CLOSE_WAIT_MS)


def build(services, host):
    """The shell's maker (`Frame._gen_headings`): the heading over a generator's weenie tab."""
    return GenHeading(services, host)
