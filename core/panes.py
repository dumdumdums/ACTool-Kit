"""The window's panes and open tabs, as data. No Qt here.

The frame: an icon bar, a left pane (Content: the Explorer under EXPLORER), the
middle with one tab per open panel, a right pane titled "Inspector" and a bottom dock,
both shared by every panel. The bottom dock holds Problems, SQL Preview and Activity for
the tab shown (`core/dock.py`; step 2, piece 2), its strip naming them. This module is the part of
that a panel may know about, so it lives in `core` and not in `shell`: a panel that
offers a part names the pane it goes in by its id here, and never imports the shell.

- `PANES`: the pane registry, one `PaneSpec` a pane: its id, the name the View menu and
  a right click on any heading list it by, the words on its heading, the edge it starts
  on, whether it can be closed (the bottom dock folds and is never closed), whether it
  starts folded to its strip, its size unfolded (the Explorer `EXPLORER_WIDTH`) and what
  it says while nothing is in it.
- `Part`: how a panel offers a part of itself (`PanelSpec.parts`, a tuple of them): to a
  shared pane by its id, or to the middle (`MIDDLE`) as a tab of one thing, a weenie a
  tab. Only the Projects tab opens whole (`shell/window.py`, `WHOLE_PANELS`, since step 14
  took out the old Panels list). A part for the Content
  pane is built as the window starts, so its `entry` must be in `core` (`parts_of` says
  so otherwise): the shell imports no panel's code at startup. A tab part's `entry` is the
  panel's own code, imported the first time a tab of it is opened, as a panel's is; the
  right pane's parts are made by that tab (`side()`), so they name no `entry`. A part for
  `TOOL` is a tab of its own, one only (Dereth Surface; step 5 of the rebuild, piece 4): the
  window lists it by its title as a row of the Explorer, straight after the panel's Content
  part, and of Tools, naming nothing of the panel's code until it is opened. A part for
  `TOOL_PANE` is a tool that works on the project's folder (Test levers; step 6, piece 4): a
  heading of the Projects tab's right pane, a row of Tools, made once that pane is open
  or a way in asks (`shell/toolpanes.py`); the panel offering it is never imported by the Projects panel. A `TOOL` part's tab
  may say `own_panes` (the Appearance editor's): the window lends it the left pane for its `left()`
  part, opens the right pane on its `side()` and folds the dock while it is shown (`shell/frame.py`).
- `PaneState`: what the window remembers of each pane: folded, closed, pinned and its
  size unfolded, read from and kept as one plain dict in the settings.
- `OpenTabs`: the open tabs, one per open panel, in the order they stand in the bar (opened
  last on the right until one is dragged, "B"), the history that back and
  forward walk, as a browser's do, and the order the tabs were shown in (`recent`), which
  decides what closing the tab shown shows: the tab shown last, not its neighbour. A tab
  closed leaves the history and `recent`.
- `SavedView`: a layout kept by name (View ▸ Saved views, step 3; his "go", Dec 2): each
  pane's state and edge, the window's size, and the whole panels popped out with each
  window's place and size; no tabs. `read_views` reads each kept entry by itself, so a bad
  or older one loses none of the rest, and keeps what it cannot read to be written back;
  "Default" (`DEFAULT_VIEW`) is the toolkit's own and never kept. The shell applies them
  (`shell/views.py`).
"""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class PaneSpec:
    id: str
    name: str             # in the View menu and a heading's right click
    heading: str          # the words on its heading ("" for none yet)
    edge: str             # "left", "right" or "bottom"
    closable: bool = True
    folded: bool = False  # at the start and after "Reset to the default view"
    size: int = 240       # its width (left, right) or height (bottom) unfolded, by default
    empty: str = ""       # what it says while nothing is in it: on its strip and in it unfolded


CONTENT, INSPECTOR, DOCK = "content", "inspector", "dock"
# the Explorer's width at the start and after "Reset to the default view"
EXPLORER_WIDTH = 260
MIDDLE = "middle"           # not a pane: a part offered as a tab of one thing (a weenie)
# not a pane either: headings one panel offers on another's tab of one thing (the NPC Builder's on a
# saved NPC's weenie tab, `core/npcsaved.py`), lent through the shell, so neither imports the other
HEADINGS = "headings"
# not a pane either: a tab of its own that holds no file, one only, opened from its row in the Explorer
# and in Tools (the Landblock editor's Dereth Surface, step 5 of the rebuild, piece 4)
TOOL = "tool"
# not a pane either: a tool that works on the project's folder, shown in the Projects tab's right pane
# as a heading of its own, always there on that tab (Encounters' Test levers, step 6 of the rebuild, piece 4; the window's part, `shell/toolpanes.py`)
TOOL_PANE = "tool pane"
PANES = (
    PaneSpec(CONTENT, "Explorer", "EXPLORER", "left", size=EXPLORER_WIDTH),
    PaneSpec(INSPECTOR, "Inspector", "Inspector", "right", folded=True, size=280,
             empty="Inspector: empty until a panel uses it"),
    PaneSpec(DOCK, "Bottom dock", "", "bottom", closable=False, folded=True, size=180),
)
BY_ID = {p.id: p for p in PANES}


@dataclass(frozen=True)
class Part:
    """A part of a panel: the pane's id (`PANES`, or `MIDDLE` for a tab of one thing),
    its title there, and the dotted path to what makes its widget, as a panel's own
    `entry` is."""
    pane: str
    title: str
    entry: str = ""


def parts_of(spec):
    """The parts a panel offers, each checked: a part naming a pane that is not in
    `PANES` (nor `MIDDLE`), or a Content part whose `entry` is not in `core`, raises
    ValueError naming the panel. () for a panel that opens whole."""
    parts = tuple(getattr(spec, "parts", ()) or ())
    for part in parts:
        if not isinstance(part, Part) or (part.pane not in BY_ID and part.pane not in (MIDDLE, HEADINGS, TOOL, TOOL_PANE)):
            raise ValueError(f"{spec.title} offers a part for a pane there is not: {part!r}")
        if part.pane == CONTENT and not part.entry.startswith("core."):
            raise ValueError(f"{spec.title} offers an Explorer part from outside core, which the "
                             f"window would import as it starts: {part!r}")
    return parts


def tools_of(spec):
    """The `TOOL` parts a panel offers, in its order: each a tab of its own."""
    return tuple(p for p in parts_of(spec) if p.pane == TOOL)


def tool_panes_of(spec):
    """The `TOOL_PANE` parts a panel offers, in its order: each a heading of the right pane."""
    return tuple(p for p in parts_of(spec) if p.pane == TOOL_PANE)


def part_of(spec, pane, title=None):
    """The first part the panel offers for this pane (or `MIDDLE`), or None; with `title`, the one of
    that title (Encounters offers two middle parts, "Scripted fight" and "Quest")."""
    return next((p for p in parts_of(spec) if p.pane == pane and (title is None or p.title == title)), None)


def all_of(spec, pane):
    """Every part the panel offers for this pane, in its order (Encounters' two Explorer folders)."""
    return tuple(p for p in parts_of(spec) if p.pane == pane)


def load_part(part):
    """Import what makes a part's widget (its `entry`, as `PanelSpec.load` does)."""
    import importlib
    mod_name, _, attr = part.entry.partition(":")
    return getattr(importlib.import_module(mod_name), attr or "build")


@dataclass
class PaneState:
    folded: bool = False
    closed: bool = False
    pinned: bool = True       # a pane starts pinned where it is
    size: int = 0

    @classmethod
    def default(cls, pane):
        return cls(folded=pane.folded, closed=False, pinned=True, size=pane.size)


def default_states():
    return {p.id: PaneState.default(p) for p in PANES}


def read_states(value):
    """The states kept in the settings (a dict of dicts), each pane not in it, or
    unreadable, as it starts. The bottom dock is never closed, whatever was kept."""
    out = default_states()
    if not isinstance(value, dict):
        return out
    for pid, kept in value.items():
        if pid not in out or not isinstance(kept, dict):
            continue
        st = out[pid]
        for name in ("folded", "closed", "pinned"):
            if name in kept:
                setattr(st, name, str(kept[name]).lower() in ("1", "true", "yes"))
        try:
            size = int(kept.get("size", st.size))
        except (TypeError, ValueError):
            size = st.size
        if size > 0:
            st.size = size
        if not BY_ID[pid].closable:
            st.closed = False
    return out


def kept_states(states):
    """The states as the plain dict the settings keep."""
    return {pid: {"folded": st.folded, "closed": st.closed, "pinned": st.pinned, "size": int(st.size)}
            for pid, st in states.items()}


@dataclass
class OpenTabs:
    """The open tabs and the history back and forward walk."""
    ids: list = field(default_factory=list)       # open, in the order opened
    history: list = field(default_factory=list)   # the tabs shown, oldest first
    at: int = -1                                  # where in the history the tab shown is
    recent: list = field(default_factory=list)    # the tabs by when each was last shown, latest last

    def open(self, pid):
        """Open a tab for this panel; whether it was not open already."""
        if pid in self.ids:
            return False
        self.ids.append(pid)
        return True

    def visit(self, pid):
        """The tab shown is now this one: as a browser does, what was ahead is let go."""
        if 0 <= self.at < len(self.history) and self.history[self.at] == pid:
            return
        del self.history[self.at + 1:]
        self.history.append(pid)
        self.at = len(self.history) - 1

    def shown(self, pid):
        """This tab is the one shown now (back and forward included): the latest in `recent`."""
        if pid in self.recent:
            self.recent.remove(pid)
        self.recent.append(pid)

    def last_shown(self, skip=()):
        """The tab shown most recently before the one shown now, among those open and not
        in `skip`; None when there is none. Called with the closed tab already gone."""
        return next((t for t in reversed(self.recent) if t in self.ids and t not in skip), None)

    def reorder(self, ids):
        """The tabs dragged to this order (the same tabs); whether it changed anything."""
        if sorted(ids) != sorted(self.ids) or list(ids) == self.ids:
            return False
        self.ids[:] = ids
        return True

    def current(self):
        return self.history[self.at] if 0 <= self.at < len(self.history) else None

    def close(self, pid):
        """Close its tab: it leaves the history too, two of one tab side by side
        becoming one. Whether it was open."""
        if pid not in self.ids:
            return False
        self.ids.remove(pid)
        if pid in self.recent:
            self.recent.remove(pid)
        kept, at = [], -1
        for i, h in enumerate(self.history):
            if h != pid and not (kept and kept[-1] == h):
                kept.append(h)
            if i <= self.at and kept:
                at = len(kept) - 1
        self.history, self.at = kept, at
        return True

    def can_back(self):
        return self.at > 0

    def can_forward(self):
        return 0 <= self.at < len(self.history) - 1

    def back(self):
        """The tab before, now the one shown; None at the start."""
        if not self.can_back():
            return None
        self.at -= 1
        return self.history[self.at]

    def forward(self):
        if not self.can_forward():
            return None
        self.at += 1
        return self.history[self.at]


# ---- saved views (step 3 of the rebuild, his "go", Dec 2) ------------------------------------
# A view is a layout kept by name with his settings, the same for every project: each pane's
# state and edge, the window's size, and which whole panels are popped out with each window's
# place and size. No tabs. "Default" is the toolkit's own (what "Reset to the default view"
# does) and is never kept, gone over, renamed or deleted.
DEFAULT_VIEW = "Default"
EDGES = ("left", "right", "bottom")
VIEW_NAME_MAX = 60                  # a name fits a menu row
VIEWS_VERSION = 1


@dataclass
class SavedView:
    name: str
    panes: dict = field(default_factory=default_states)     # pane id -> PaneState
    edges: dict = field(default_factory=dict)               # pane id -> "left", "right" or "bottom"
    size: tuple = None                                      # the window's (width, height), or None
    maximized: bool = False
    popped: dict = field(default_factory=dict)              # panel id -> its window's geometry, base64


def is_default(name):
    return str(name or "").strip().casefold() == DEFAULT_VIEW.casefold()


def find_view(views, name):
    """The view of that name (any case), or None."""
    key = str(name or "").strip().casefold()
    return next((v for v in views if v.name.casefold() == key), None)


def view_name_problem(name, views, old=None):
    """Why `name` cannot be a view's name, or None. One in use by another view is refused only
    when renaming (`old` the view renamed): Save this view as… asks before going over it."""
    name = str(name or "").strip()
    if not name:
        return "Type a name for the view"
    if is_default(name):
        return f"{DEFAULT_VIEW} is the toolkit's own view: its name cannot be taken or gone over"
    if len(name) > VIEW_NAME_MAX:
        return f"A name of at most {VIEW_NAME_MAX} characters"
    if old is not None:
        other = find_view(views, name)
        if other is not None and other.name.casefold() != str(old).casefold():
            return f"A view named {other.name} is saved already"
    return None


def sorted_views(views):
    """His views by name, as View ▸ Saved views lists them after Default."""
    return sorted(views, key=lambda v: (v.name.casefold(), v.name))


def _flag(value):
    return str(value).lower() in ("1", "true", "yes")


def read_view(entry):
    """One kept view, or None when it cannot be read (no name, not a dict, or "Default"). A
    field missing or unreadable is as the view would start: an older entry still reads."""
    if not isinstance(entry, dict):
        return None
    name = entry.get("name")
    if not isinstance(name, str) or view_name_problem(name, ()) is not None:
        return None
    view = SavedView(name.strip(), panes=read_states(entry.get("panes")))
    edges = entry.get("edges")
    if isinstance(edges, dict):
        view.edges = {pid: e for pid, e in edges.items() if pid in BY_ID and e in EDGES}
    size = entry.get("size")
    try:
        w, h = (int(size[0]), int(size[1]))
        view.size = (w, h) if w > 0 and h > 0 else None
    except (TypeError, ValueError, IndexError, KeyError):
        view.size = None
    view.maximized = _flag(entry.get("maximized", False))
    popped = entry.get("popped")
    if isinstance(popped, dict):
        view.popped = {str(pid): geo for pid, geo in popped.items()
                       if isinstance(geo, str) and ":" not in str(pid)}
    return view


def read_views(value):
    """The views kept in the settings (a JSON string or its dict) as (views, unread): each
    entry read by itself, so one bad entry loses none of the others, and the entries that
    could not be read kept as they were (`kept_views` writes them back) - a newer toolkit's
    entry is not lost to an older one. A name twice: the first kept."""
    if isinstance(value, str):
        import json
        try:
            value = json.loads(value)
        except ValueError:
            value = None
    entries = value.get("views") if isinstance(value, dict) else None
    views, unread = [], []
    if not isinstance(entries, list):
        return views, unread
    for entry in entries:
        view = read_view(entry)
        if view is None or find_view(views, view.name) is not None:
            unread.append(entry)
        else:
            views.append(view)
    return views, unread


def kept_view(view):
    out = {"name": view.name, "panes": kept_states(view.panes),
           "edges": {pid: e for pid, e in view.edges.items() if e in EDGES},
           "maximized": bool(view.maximized), "popped": dict(view.popped)}
    if view.size:
        out["size"] = [int(view.size[0]), int(view.size[1])]
    return out


def kept_views(views, unread=()):
    """The views as the JSON string the settings keep, the unread entries after them."""
    import json
    return json.dumps({"version": VIEWS_VERSION,
                       "views": [kept_view(v) for v in sorted_views(views)] + list(unread)})
