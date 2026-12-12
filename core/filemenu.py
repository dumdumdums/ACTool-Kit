"""What the File menu offers for the panel shown. No Qt here.


The shell imports no panel's code, so the panels come to it, as they do for the
`unsaved` service (`core/unsaved.py`): the application makes one `FileMenu`
(`app.py`, the `filemenu` service) and each panel that saves, writes or exports
anything offers its rows when it is built, under its own panel id:

    services["filemenu"].offer("weenie", self.file_rows, self.unsaved_work)

- `file_rows()` -> the rows that apply now, in order: each an action (a `QAction`
  the panel keeps and never puts on screen; anything with `text()`, `isEnabled()`,
  `isVisible()`, `toolTip()` and `trigger()` will do), or `(action, role)`, or None
  for a line between rows. The role "save" is the panel's main row, the one
  Ctrl+S runs; "save_as" is its "as…" row, Ctrl+Shift+S. An action not visible
  (`setVisible(False)`) is a row that does not apply on this tab or in this state,
  and is left out. An action disabled is a row that
  applies but has nothing to act on now: shown greyed, its tooltip saying why.
- `unsaved()` -> the same descriptions the `unsaved` service is given ("weenie
  300 Clay (300 Clay.sql)"), for the line along the bottom of the window while
  something is not saved. Optional.

The panel tells the service again when what it offers changes (`changed(pid)`: a
tab switched, a file opened); the shell also asks afresh each time File is opened
and each time a key is pressed, so a row is never stale. The two methods are held
weakly (`weakref.WeakMethod`), as `unsaved` holds its: a panel gone stops offering.
The menu itself, its keys and the line along the bottom are the shell's
(`shell/window.py`, `fill_file`).

Part 2: File is one menu in three sections, New, Open and Save, a line between
each. A row's section is its action's `section` attribute (`core.fileact.FileRow`
takes it), or else follows its role: "new" is New (no key: Ctrl+N is the window's New tab), "open" (Ctrl+O) and
"reload" (F5, "Reload from disk") are Open, everything else Save. Within a section
the panel's own order and lines are kept.

An Edit menu after File is built the same way: a panel offers `edit_rows` beside its
file rows (`offer(pid, rows, unsaved, edit)`), each an action or `(action, role)`;
the roles "undo" (Ctrl+Z), "redo" (Ctrl+Y), "duplicate" (Ctrl+D) and "delete"
(Delete) are the keys the shell binds while the panel shown offers that role, and
only then, so a key a panel binds for itself elsewhere (the Project panel's Delete
on its tables) is never bound twice.

A panel may lay File out itself (a weenie tab does, step 2 piece 3: "File's fixed rows
in this order ... then the weenie's own rows under a small heading"): a row whose action
has `layout` true keeps File in the order the panel gave, with no three sections; one
with `heading` true is a small heading and not a row; one with `submenu` "new" is shown as
the shell's New menu, the same rows as the Explorer's + New (step 2 piece 4: File ▸ New ▸
Weenie…). The role "save_all" marks where the shell puts its own "Save everything not
saved" (it is the shell's, `shell/window.py`); a panel that does not say leaves it last.

The frame (step 1 of the window's rebuild) reads two more things here, for the panel
shown: `source(pid)`, the plain words of "Source:" on the top bar, which a panel sets
with `set_source(pid, words)` ("" says nothing and the top bar shows no Source) or, for
a tab that is a project's, `set_source_project(pid, name)`: every such tab gives the one
line `project_source` words ("Project test Range 29,865,000 - 30,300,379"), read from the project's ranges each time it is asked for so a range
edited shows at once. And
`say(pid, text)`, a line a panel says after a save, shown in the window's status bar
whichever of the panel's own tabs is showing (every `listen_said` function hears
`(pid, text)`). No panel calls either yet: each comes with the step that moves it.
"""
import weakref
from collections import namedtuple

SAVE, SAVE_AS = "save", "save_as"        # the roles Ctrl+S and Ctrl+Shift+S run
NEW, OPEN, RELOAD = "new", "open", "reload"     # File ▸ New's rows (no key), Ctrl+O and F5
UNDO, REDO, DUPLICATE, DELETE = "undo", "redo", "duplicate", "delete"   # Edit's keys
SECTIONS = ("new", "open", "save")               # File's three sections, in order
# the key each role's row shows, in File, in Edit and in a right-click menu (core/rightclick.py);
# the shell binds them (shell/window.py). "new" has none: Ctrl+N opens the window's New tab on
# every panel, so a panel's New rows run from File alone
ROLE_KEYS = {"save": "Ctrl+S", "save_as": "Ctrl+Shift+S", "open": "Ctrl+O",
             "reload": "F5", "undo": "Ctrl+Z", "redo": "Ctrl+Y", "duplicate": "Ctrl+D",
             "delete": "Del"}


def section_of(act, role):
    """The section of File a row goes in: its own `section`, or else its role's."""
    own = getattr(act, "section", None)
    if own in SECTIONS:
        return own
    if role == NEW:
        return "new"
    if role in (OPEN, RELOAD):
        return "open"
    return "save"


def hint(words):
    """A pointer to a row of File, as words on screen write it: "File ▸ Save weenie"
    (as `core.places.hint` writes "Folders ▸ …")."""
    return "File \u25b8 " + words


def with_open(rows, row):
    """File's rows with the window's own Open a file… (`row`, role "open"; step 14, his item 4: one
    Open a file… that opens any kind) in them, once: in place of the tab's own row of the same words
    (a weenie, landblock or EmoteScript tab's, which opened only its own kind, so its place in a
    laid-out File is kept), else first in the Open section, else straight after the New rows File starts with,
    else first; never among the rows under a small heading. Never twice. Another row of the role "open" (a whole panel's "Open a recipe .sql…", "Open
    folder…") stays, in its place, without the key: Ctrl+O is the window's row on every tab."""
    rows = list(rows)
    at = next((i for i, r in enumerate(rows) if r is not None and r.role == OPEN and r.words == row.words), None)
    if at is not None:
        rows[at] = row
        return rows
    for r in rows:
        if r is not None and r.role == OPEN:
            r.role = None                  # its own row, made afresh for every File: no key beside it
    # a laid-out File's rows under a small heading are a part's own (a weenie's, the NPC Builder's): not there
    top = next((i for i, r in enumerate(rows) if r is not None and r.heading), len(rows))
    at = next((i for i, r in enumerate(rows[:top]) if r is not None and r.section == "open"), None)
    if at is None:
        at = 0                             # after the New rows File starts with
        while at < len(rows) and rows[at] is not None and (
                rows[at].role == NEW or rows[at].submenu == "new" or rows[at].section == "new"):
            at += 1
        layout = any(r is not None and r.layout for r in rows)
        if not layout:                     # the three sections: a line before and after it
            rows[at:at] = [None, row, None]
            return _tidy_lines(rows)
    rows[at:at] = [row]
    return rows


def _tidy_lines(rows):
    out = []
    for r in rows:
        if r is None and (not out or out[-1] is None):
            continue
        out.append(r)
    while out and out[-1] is None:
        out.pop()
    return out


class Row:
    """One row of File as the shell shows it: plain values, read when asked."""
    __slots__ = ("words", "enabled", "tip", "role", "action", "section", "layout", "heading", "submenu")

    def __init__(self, words, enabled, tip, role, action):
        self.words, self.enabled, self.tip, self.role, self.action = words, enabled, tip, role, action
        self.section = "save"
        self.layout = False        # the panel laid File out itself: rows kept in the order given
        self.heading = False       # not a row: a small heading over the rows after it
        self.submenu = None        # a menu of the shell's in its place ("new": + New's rows)
    def run(self):
        """Run the row as its button ran: nothing when it is greyed."""
        if self.enabled:
            self.action.trigger()
            return True
        return False

    def __repr__(self):
        return f"Row({self.words!r}, enabled={self.enabled}, role={self.role!r})"


SourceLine = namedtuple("SourceLine", "words others")
CURRENT = "\0current"             # a tab whose project is whichever the picker has (a new, unsaved one)


def project_source(project):
    """The top bar's Source for a project: `SourceLine(words, others)`. `words` is
    "Project <name> Range <low> - <high>" with the project's WCID range that holds the most
    numbers (a tie goes to the lower one), numbers with commas as the weenie tab's own line
    writes them; "Project <name>" alone when it has no WCID range. `others` are its other WCID
    ranges, "low - high" each, the largest first (ties lowest first), for the "i" tip.

    Only the WCID ranges (`Project.ranges`) count: recipe id, treasure type and ClothingBase id
    ranges are number spaces of their own (`core/projects.py`, `SPACE_ATTR`), and a band is a
    named part of a range, not another range."""
    name = getattr(project, "name", str(project))
    ranges = sorted(getattr(project, "ranges", None) or (), key=lambda r: (-(r.last - r.first + 1), r.first))
    if not ranges:
        return SourceLine(f"Project {name}", [])
    return SourceLine(f"Project {name} Range {ranges[0].first:,} - {ranges[0].last:,}",
                      [f"{r.first:,} - {r.last:,}" for r in ranges[1:]])


class FileMenu:
    def __init__(self):
        self._offers = {}              # pid -> (WeakMethod rows, WeakMethod unsaved or None)
        self._listeners = []
        self._sources = {}             # pid -> the words of "Source:" on the top bar
        self._source_projects = {}     # pid -> the name of the project whose line its Source is
        self.projects = None           # the projects service, to read a project's ranges (`use_projects`)
        self._said = []                # who hears what a panel says after a save

    def offer(self, pid, rows, unsaved=None, edit=None):
        """A panel's rows (and, if it holds unsaved work, its descriptions of it, and
        its Edit rows), held weakly under its panel id; the shell is told."""
        self._offers[str(pid)] = (weakref.WeakMethod(rows),
                                  weakref.WeakMethod(unsaved) if unsaved is not None else None,
                                  weakref.WeakMethod(edit) if edit is not None else None)
        self.changed(pid)

    def listen(self, fn):
        self._listeners.append(fn)

    def changed(self, pid=None):
        """What a panel offers has changed: every listener hears which."""
        for fn in list(self._listeners):
            fn(pid)

    def offers(self, pid):
        """Whether a living panel offers rows under this id."""
        got = self._offers.get(str(pid))
        return got is not None and got[0]() is not None

    def rows(self, pid):
        """[Row or None] File holds for the panel now: New, Open and Save, in that
        order, a line between sections; None is a line, never first, last or twice in
        a row. A panel whose rows fail offers nothing."""
        got = self._offers.get(str(pid))
        fn = got[0]() if got else None
        made = self._made(fn)
        if any(r is not None and r.layout for r in made):
            return self._tidy(made)      # the panel's own layout (a weenie tab's), not the three sections
        out = []
        for sec in SECTIONS:
            part = [r for r in made if r is None or r.section == sec]
            if any(r is not None for r in part):
                out.append(None)
                out += part
        return self._tidy(out)

    def edit_rows(self, pid):
        """[Row or None] Edit holds for the panel now, in its own order."""
        got = self._offers.get(str(pid))
        fn = got[2]() if got and got[2] is not None else None
        rows = self._tidy(self._made(fn))
        for r in rows:
            if r is not None:
                r.section = "edit"          # never a save: the shell says nothing after one
        return rows

    @staticmethod
    def _made(fn):
        if fn is None:
            return []
        try:
            given = list(fn() or ())
        except Exception:                # a broken panel must not break the menu
            return []
        out = []
        for item in given:
            if item is None:
                out.append(None)
                continue
            act, role = item if isinstance(item, tuple) else (item, None)
            if not act.isVisible():
                continue
            row = Row(act.text(), act.isEnabled(), act.toolTip(), role, act)
            row.section = section_of(act, role)
            row.layout = bool(getattr(act, "layout", False))
            row.heading = bool(getattr(act, "heading", False))
            row.submenu = getattr(act, "submenu", None)
            out.append(row)
        return out

    @staticmethod
    def _tidy(rows):
        out = []
        for r in rows:
            if r is None:
                if out and out[-1] is not None:
                    out.append(None)
                continue
            out.append(r)
        while out and out[-1] is None:
            out.pop()
        return out

    def row(self, pid, role):
        """The panel's row with this role, in File or Edit, or None."""
        return next((r for r in self.rows(pid) + self.edit_rows(pid) if r is not None and r.role == role), None)

    def run(self, pid, words):
        """Run the row of these words, as clicking it in File does; False when there is
        none or it is greyed."""
        r = next((r for r in self.rows(pid) + self.edit_rows(pid) if r is not None and r.words == words), None)
        return r.run() if r is not None else False

    def unsaved(self, pid):
        """[description] of the panel's unsaved work now; empty when it holds none or
        never said."""
        got = self._offers.get(str(pid))
        fn = got[1]() if got and got[1] is not None else None
        if fn is None:
            return []
        try:
            return [str(w) for w in (fn() or ())]
        except Exception:
            return []

    def use_projects(self, projects):
        """The projects service, whose registry gives a project's ranges."""
        self.projects = projects

    def set_source(self, pid, words):
        """What the panel shown comes from, in plain words, for the top bar ("The client's dats",
        "Base ACE"); "" says nothing. Never a file's path."""
        self._source_projects.pop(str(pid), None)
        self._sources[str(pid)] = str(words or "")
        self.changed(pid)

    def set_source_project(self, pid, name):
        """The panel shown is a project's: its Source is that project's line (`project_source`)
        for the tab's own project, which is not always the picker's. "" says nothing."""
        self._sources.pop(str(pid), None)
        if name:
            self._source_projects[str(pid)] = str(name)
        else:
            self._source_projects.pop(str(pid), None)
        self.changed(pid)

    def set_source_current(self, pid):
        """A new tab with no file yet (a generator, an NPC) is the picked project's: its Source is
        that project's line, whichever project is picked now, and none with No project."""
        self.set_source_project(pid, CURRENT)

    def source_project(self, pid):
        """The name of the project the tab's Source is the line of, or "" (plain words, or none)."""
        name = self._source_projects.get(str(pid), "")
        if name == CURRENT:
            name = (self.projects.current() if self.projects is not None else "") or ""
        return name

    def source_line(self, pid):
        """`SourceLine(words, others)` for the tab now: the project's line from its ranges as
        they are, or the plain words with no other ranges."""
        name = self._source_projects.get(str(pid))
        if name is None:
            return SourceLine(self._sources.get(str(pid), ""), [])
        name = self.source_project(pid)
        if not name:
            return SourceLine("", [])
        registry = getattr(self.projects, "registry", None)
        project = registry.find(name) if registry is not None else None
        return project_source(project) if project is not None else SourceLine(f"Project {name}", [])

    def source(self, pid):
        return self.source_line(pid).words

    def listen_said(self, fn):
        self._said.append(fn)

    def say(self, pid, text):
        """A panel's line after a save (what was written and where): every listener
        hears it, with the panel's id."""
        for fn in list(self._said):
            fn(str(pid), str(text))
