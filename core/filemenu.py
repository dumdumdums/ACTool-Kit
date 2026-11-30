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
takes it), or else follows its role: "new" (Ctrl+N) is New, "open" (Ctrl+O) and
"reload" (F5, "Reload from disk") are Open, everything else Save. Within a section
the panel's own order and lines are kept.

An Edit menu after File is built the same way: a panel offers `edit_rows` beside its
file rows (`offer(pid, rows, unsaved, edit)`), each an action or `(action, role)`;
the roles "undo" (Ctrl+Z), "redo" (Ctrl+Y), "duplicate" (Ctrl+D) and "delete"
(Delete) are the keys the shell binds while the panel shown offers that role, and
only then, so a key a panel binds for itself elsewhere (the Project panel's Delete
on its tables) is never bound twice.
"""
import weakref

SAVE, SAVE_AS = "save", "save_as"        # the roles Ctrl+S and Ctrl+Shift+S run
NEW, OPEN, RELOAD = "new", "open", "reload"     # Ctrl+N, Ctrl+O and F5
UNDO, REDO, DUPLICATE, DELETE = "undo", "redo", "duplicate", "delete"   # Edit's keys
SECTIONS = ("new", "open", "save")               # File's three sections, in order
RELOAD_WORDS = "Reload from disk"                # one name for every re-read (his)
DISCARD_WORDS = "Discard changes\u2026"           # one name for every discard (his)
# the key each role's row shows, in File, in Edit and in a right-click menu (core/rightclick.py);
# the shell binds them (shell/window.py)
ROLE_KEYS = {"save": "Ctrl+S", "save_as": "Ctrl+Shift+S", "new": "Ctrl+N", "open": "Ctrl+O",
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


class Row:
    """One row of File as the shell shows it: plain values, read when asked."""
    __slots__ = ("words", "enabled", "tip", "role", "action", "section")

    def __init__(self, words, enabled, tip, role, action):
        self.words, self.enabled, self.tip, self.role, self.action = words, enabled, tip, role, action
        self.section = "save"

    def run(self):
        """Run the row as its button ran: nothing when it is greyed."""
        if self.enabled:
            self.action.trigger()
            return True
        return False

    def __repr__(self):
        return f"Row({self.words!r}, enabled={self.enabled}, role={self.role!r})"


class FileMenu:
    def __init__(self):
        self._offers = {}              # pid -> (WeakMethod rows, WeakMethod unsaved or None)
        self._listeners = []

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
        return self._tidy(self._made(fn))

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
