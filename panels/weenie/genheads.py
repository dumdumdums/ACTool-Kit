"""A generator weenie's tab: the Relative placement generator beside the weenie's own headings
(step 5 of the window's rebuild, piece 3; his "go", Dec 2, and his "A with the rule", Nov 30, the
canvas boards "Generator-A" and "Generator-bar"; `core/projects.py`'s kinds say what a generator is).

A weenie tab whose weenie is a generator (its kind is Generators: his Template label, or generator
rows on a weenie that is not a creature, or on an unattackable one, `weenie_kind`) asks the shell's
maker (`gen_maker`, lent by `Frame.open_item`: this panel imports nothing of the Landblock
editor's) for the heading, once, when the weenie is first shown. What comes back - a "companion" -
is the Landblock editor's `GenHeading` (`panels/placement/gentab.py`), and this module is all the
weenie tab knows of it:

* its page, a heading of the tab's bar called "Relative placement generator", just after the
  Generator tab (its rows' own table). "Lay out spawns" on the tab's foot,
  shown on a generator alone, shows it; so does Tools ▸ Relative placement generator (`gen_show`).
* its right pane: while the heading is shown, the companion's - Weenies, To place, Not on the map,
  Inspector, as a landblock tab's - in place of the weenie's Inspector.
* one weenie: an edit on the heading reaches the weenie through `gen_put` - the weenie with its
  generator rows (and, scattered, its GeneratorRadius) as laid out, every tab filled from it, one
  step of the tab's Undo with the heading's words; an edit anywhere else (the Generator tab, the
  SQL tab, Undo and Redo) reaches the heading through `gen_follow`, which lays the rows out again.
* one Save: the tab's. The heading writes no file and offers no File row; Edit offers its
  Duplicate and Delete of the row picked under a small heading of its own.

**A new generator with no file** (Tools ▸ Relative placement generator with no generator's tab
shown; the one exception to the New weenie window, decided): the toolkit's generator template
(`core.placealone.new_generator_weenie`, `docs/Generators.md`), named "New Generator", under the
current project's next free WCID of its Generators band, held for this tab (`Projects.hold`) until
it is saved, the tab titled with its name and Modified at once. Save writes it into the project's
Weenies/Generators folder (`_save_fresh`), the number taken again at that moment, never over a file.
"""
import os

from PySide6.QtWidgets import QPushButton

from core import newgen, placealone
from core import projectfolders as PF
from core.fileact import FileRow
from core.pathsay import said as path_said
from core.projects import GENERATORS
from core.weenie.identity import filename_for
from core.weenie.sqlread import parse

HEADING = "Relative placement generator"
LAY_OUT = "Lay out spawns"
LAY_OUT_TIP = "Show this generator's spawns laid out around it: the Relative placement generator heading"
NOT_SHOWN = "The Relative placement generator could not be shown: {why}"
NO_HEADING = "Not a generator: {title} makes nothing, so it has no Relative placement generator heading"
SHOWN = "{title}: its spawns are laid out on the Relative placement generator heading"
# a new generator with no file (Tools ▸ Relative placement generator, nothing to show it on)
FRESH_NO_PROJECT = ("No generator made: a new one takes its WCID and its folder from the current project "
                    "({why}). Pick one with the Project picker")
FRESH_NO_WCID = "No generator made: {why}"
FRESH_TIP = "Write the new generator into project {name}'s Generators folder as {file}"
FRESH_TAKEN = "WCID {old} was taken since this generator was begun, so it is saved as {new}"
FRESH_THERE = "Not saved: {file} is already there, and a new generator never replaces a file"
HOLD = "weenie.newgenerator:{tab}"     # `Projects.hold`: the number of a new generator not yet saved


def is_generator(weenie, writer):
    """Whether a weenie is a generator, as the project's folders tell its kind (`weenie_kind`)."""
    if weenie is None:
        return False
    try:
        return PF.kind_of_sql(writer.write(weenie), weenie.type) == GENERATORS
    except Exception:                     # noqa: BLE001 - a weenie the writer will not write is no generator here
        return False


class GenHeadings:
    """Mixed into `WeenieTab`."""
    gen_maker = None          # (host) -> companion or None: lent by the shell
    gen = None                # the companion, once made
    lay_out = None            # "Lay out spawns", on the tab's foot
    _gen_putting = False
    _gen_wanted = False       # shown by Tools or Lay out spawns before the weenie was read
    fresh = False             # a new generator in no file yet
    _fresh_wcid = None

    def gen_foot(self):
        """"Lay out spawns" on the tab's foot, before its status line (Edit appearance and Edit Icon
        are at the Inspector's foot): put there once the weenie is a generator."""
        if self.lay_out is not None:
            return
        self.lay_out = QPushButton(LAY_OUT, self)
        self.lay_out.setToolTip(LAY_OUT_TIP)
        self.lay_out.clicked.connect(lambda _c=False: self.gen_show())
        self.foot.insertWidget(self.foot.indexOf(self.status), self.lay_out)
        self.lay_out.show()

    # ---- made, once the weenie is shown --------------------------------------------------
    def gen_check(self):
        """The weenie shown is a generator and has no heading yet: ask for it (cheap: the
        companion builds the Landblock editor's page the first time the heading is shown).
        Whether it was made."""
        if self.gen is not None or self.gen_maker is None or self.weenie is None or self.closed:
            return False
        if not (self.fresh or is_generator(self.weenie, self.writer)):    # a new one has no rows yet
            return False
        try:
            comp = self.gen_maker(self)
        except Exception as exc:              # noqa: BLE001 - a broken heading, not a broken tab
            self.status.setText(NOT_SHOWN.format(why=f"{type(exc).__name__}: {exc}"))
            return False
        if comp is None:
            return False
        self.gen = comp
        at = self.tabs.indexOf(self.gentab)
        self.tabs.insertTab(at + 1 if at >= 0 else self.tabs.count(), comp.page, HEADING)
        self.tabs.currentChanged.connect(lambda _i: self._gen_side())
        self.gen_foot()
        if self._gen_wanted:
            self._gen_wanted = False
            self.gen_show()
        self._gen_side()
        return True

    def gen_shown(self):
        """Whether the heading is the one shown."""
        return self.gen is not None and self.tabs.currentWidget() is self.gen.page

    def gen_show(self):
        """Lay out spawns, and Tools ▸ Relative placement generator on this tab: the heading
        shown. What it did, in words."""
        title = self.tab_title()
        if self.gen is None:
            if self.weenie is None:
                self._gen_wanted = True
                return SHOWN.format(title=title)
            if not self.gen_check():
                said = NO_HEADING.format(title=title)
                self.status.setText(said)
                return said
        self.tabs.setCurrentWidget(self.gen.page)
        self._gen_side()
        return SHOWN.format(title=title)

    def _gen_side(self):
        """The heading shown: built if it is not yet, and its right pane in place of the weenie's Inspector."""
        if self.gen is None:
            return
        on = self.gen_shown()
        if on and not self.gen.ensure():
            return
        part = self.gen.side_part()
        if self._side is not None and part is not None:
            if not self._side.isAncestorOf(part):
                self.side_add(part)
            part.setVisible(on)
            w = getattr(self, "own_side", None)       # the Inspector with References (references.py)
            if w is not None:
                w.setVisible(not on and not getattr(self.npc, "look_ok", False) and not self.icon_shown())
        fm = self.services.get("filemenu")
        if fm is not None and hasattr(fm, "changed"):
            fm.changed(self.tab_id)              # Edit's rows follow the heading shown

    # ---- one weenie ----------------------------------------------------------------------
    def gen_put(self, weenie, words, key=None):
        """The heading changed the generator's rows: `weenie` is the tab's weenie now, every
        tab filled from it, one step of Undo called `words` (a burst `key`)."""
        if self.weenie is None or self.closed:
            return False
        weenie.newline = self.weenie.newline
        self._gen_putting = True
        try:
            self.weenie = weenie
            self._sync_header()
            self._fill_identity()
            self._fill_tabs()
            self.sqltab.reset()
            self.next_step(words, key)
            self._touch()
        finally:
            self._gen_putting = False
        return True

    def gen_follow(self):
        """The weenie was changed elsewhere in the tab (or read again, or Undo): the heading reads it."""
        if self.gen is None or self._gen_putting or self.weenie is None:
            return
        self.gen.follow(self.weenie)

    def gen_edit_rows(self):
        """Edit's rows of the heading while it is shown: Duplicate and Delete of the row picked."""
        if not self.gen_shown() or self.gen.panel is None:
            return []
        head = getattr(self, "_gen_head_row", None)
        if head is None:
            head = self._gen_head_row = FileRow(HEADING, self, tip="", enabled=False, layout=True, heading=True)
        return [None, head] + list(self.gen.edit_rows())

    def gen_let_go(self):
        self._fresh_release()
        if self.gen is not None:
            self.gen.let_go()

    # ---- a new generator, in no file yet ---------------------------------------------------
    def gen_fresh(self):
        """Make a new generator from the toolkit's template, in no file yet: "" once it is shown
        here, else why not."""
        projects = self.projects
        name, folder, why = newgen.current(projects)
        if not name or not folder:
            return FRESH_NO_PROJECT.format(why=(why or "none is picked").rstrip("."))
        wcid, why = newgen.next_wcid(projects, name, folder, by=self._fresh_key())
        if wcid is None:
            return FRESH_NO_WCID.format(why=why or "no free WCID")
        sql = placealone.new_generator_weenie(wcid, newgen.DEFAULT_NAME, (), self.lookups)[0]
        w = parse(sql)
        w.newline = os.linesep if os.linesep in ("\n", "\r\n") else "\n"
        self.weenie, self.path, self.stock = w, None, None
        self._saved_wcid, self._saved_name, self._source = w.class_id, w.name or "", None
        self.fresh, self._fresh_wcid = True, wcid
        if hasattr(projects, "hold"):
            projects.hold(self._fresh_key(), self._fresh_held)
        self._sync_header()
        self._fill_identity()
        self._fill_tabs()
        self.scripttab.reset()
        self.sqltab.reset()
        self.dirty = True
        self.save.setEnabled(True)
        self.save.setToolTip(FRESH_TIP.format(name=name, file=filename_for(w.class_id, w.name)))
        self.history_start()
        self._gen_wanted = True               # the heading shown as soon as the shell lends its maker
        return ""

    def _fresh_key(self):
        return HOLD.format(tab=self.tab_id)

    def _fresh_held(self):
        """The number this new generator will be saved under: no other panel offers it."""
        return {self.weenie.class_id} if self.fresh and self.weenie is not None else ()

    def _fresh_release(self):
        if self.projects is not None and hasattr(self.projects, "release"):
            self.projects.release(self._fresh_key())

    def _save_fresh(self):
        """Save on a new generator: into the current project's Weenies/Generators folder under
        its next free WCID (or the one typed into the WCID box), never over a file; the WCID
        question asked as every new weenie's is (`wcid_gate`)."""
        if not self.commit_header():
            return False
        projects = self.projects
        name, folder, why = newgen.current(projects)
        if not name or not folder:
            return self._fresh_refused(FRESH_NO_PROJECT.format(why=(why or "none is picked").rstrip(".")))
        if hasattr(projects, "reread"):
            projects.reread(name)                 # the next free number from the files on disk now
        wcid, taken = self.weenie.class_id, ""
        if wcid == self._fresh_wcid:              # the number given, not one typed: taken again now
            free, why = newgen.next_wcid(projects, name, folder, by=self._fresh_key())
            if free is None:
                return self._fresh_refused(FRESH_NO_WCID.format(why=why or "no free WCID"))
            if free != wcid:
                taken, wcid = FRESH_TAKEN.format(old=wcid, new=free), free
        target = os.path.join(folder, filename_for(wcid, self.weenie.name))
        if os.path.exists(target):
            return self._fresh_refused(FRESH_THERE.format(file=path_said(target)))
        made = PF.make_for_dialog(folder)
        try:
            ok = self._save_as(target, new_id=wcid)
        finally:
            PF.unmake(made)
        if ok:
            self.fresh, self._fresh_wcid = False, None
            self._fresh_release()
            self._first = self.path
            self._say_source()
            if taken:
                self.status.setText(taken + ". " + self.status.text())
        return ok

    def _fresh_refused(self, said):
        self.status.setText(said)
        fm = self.services.get("filemenu")
        if fm is not None:
            fm.say(self.tab_id, said)
        return False
