""""Place in the Landblock editor…": the Complex Encounter and Quest builder pages' way to
the Landblock editor's "To place" tab, its count of what is still to place, the line after a write saying how many
must be placed and how many are, and each Complex Encounter box's third line.

What the encounter or quest needs standing is `core.toplace`'s (`from_encounter`,
`from_quest`), worked out from what the page already holds; what stands is read from the
project's landblock files on a thread (`core.placedreader`), again whenever a folder of
the project is told of a save (`Projects.watch_scans`, as the Landblock editor's own
saves tell it). The hand-off carries plain data to the other panel
(`core.handoff.send_to_place`); this panel imports nothing of it.
"""
import os

from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QSizePolicy, QWidget

from core import handoff as handoff_mod
from core import dungeonnames, toplace
from core.landblock import landblockfiles
from core.placedreader import PlacedReader

BUTTON = "Place in the Landblock editor…"
LINE_BUTTON = "Place them in the Landblock editor"
NOT_INSTALLED = "The Landblock editor is not installed"
TIP = ("Put what must stand in the world on the Landblock editor's To place list: each ticks itself there "
       "once it is placed on a landblock")
MADE = "made by its generator"
DROPPED = "made when the creature above dies"


class PlaceLink:
    """`page` gives `group_now()` -> (toplace.Group or None, why not), `project_now()` ->
    a core.projects.Project or None; its `panel` has `projects`, `handoff` and `said`."""

    def __init__(self, page):
        self.page = page
        self.placed = {}
        self.read_once = False
        self.reader = PlacedReader()
        self.reader.done.connect(self._arrived)
        self.button = QPushButton(BUTTON)
        self.button.setToolTip(TIP)
        self.button.clicked.connect(lambda *_a: self.send())
        # the line after a write: how many must be placed, how many are, and the way there
        self.line = QWidget()
        h = QHBoxLayout(self.line)
        h.setContentsMargins(0, 0, 0, 0)
        self.line_label = QLabel("")
        self.line_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)   # cut, whole on hover
        self.line_button = QPushButton(LINE_BUTTON)
        self.line_button.setToolTip(TIP)
        self.line_button.clicked.connect(lambda *_a: self.send())
        h.addWidget(self.line_label, 1)
        h.addWidget(self.line_button)
        self.line.hide()
        self.line_head = ""             # "Wrote 9 file(s)." while the line is shown
        self.waiting = False            # work was written for a place: go on when the files are read again
        projects = getattr(page.panel, "projects", None)
        if projects is not None and hasattr(projects, "watch_scans"):
            projects.watch_scans(self._scan_kept)
        self._project = None

    # ---- what stands --------------------------------------------------------------------
    def read(self):
        project = self.page.project_now()
        self._project = project.name if project is not None else None
        folder = landblockfiles.folder_of(project) if project is not None else None
        self.reader.read(folder, self._project or "")

    def _scan_kept(self, scan):
        project = self.page.project_now()
        if project is not None and any(os.path.normcase(os.path.abspath(scan.folder)) ==
                                       os.path.normcase(os.path.abspath(f)) for f in project.folders):
            self.read()

    def _arrived(self, token, got):
        if token != self.reader.latest() or getattr(self.page.panel, "closed", False):
            return                      # a Quest tab closed, its widgets gone before Python frees it
        self.placed = got if isinstance(got, dict) else {}
        self.read_once = True
        self.page.place_known()

    def finish(self):
        self.reader.finish()

    # ---- the button, the line, the boxes ------------------------------------------------
    def state(self):
        """(group or None, [State] or None, why the button is greyed or "")."""
        project = self.page.project_now()
        if (project.name if project is not None else None) != self._project:
            self.read()                 # the current project changed: its files
        group, why = self.page.group_now()
        h = getattr(self.page.panel, "handoff", None)
        if project is None:
            why = "Pick a project in the Project menu first: what is placed is read from its landblock files"
        elif h is None or (hasattr(h, "installed") and h.installed(handoff_mod.PLACEMENT) is False):
            why = NOT_INSTALLED
        elif group is not None and not group.rows and not why:
            why = "Nothing in it needs placing: everything is made by a generator or a death"
        states = toplace.status([group], self.placed)[0] if group is not None else None
        return group, states, why

    def update(self):
        group, states, why = self.state()
        left = sum(1 for s in states if not s.done) if states is not None and self.read_once else None
        self.button.setText(BUTTON + (f" ({left})" if left else ""))
        self.button.setEnabled(not why and group is not None)
        self.button.setToolTip(f"{why}." if why else TIP + (
            f". {left} still to place" if left else (". Every one is placed" if left == 0 else "")) + (
            ". Not written yet: it asks to write it first" if self.page.unsaved_now() else ""))
        self.line_button.setEnabled(self.button.isEnabled())
        self.line_button.setToolTip(self.button.toolTip())
        if self.line_head and group is not None and states is not None:
            n = len(group.rows)
            done = sum(1 for s in states if s.done)
            kinds = {}
            for r in group.rows:
                kinds[r.kind] = kinds.get(r.kind, 0) + 1
            what = ", ".join(f"{k} {_plural(kind, k)}" for kind, k in kinds.items())
            text = (f"{self.line_head} {n} {'thing' if n == 1 else 'things'} must be placed in the world before "
                    f"it works ({what}): {done} {'is' if done == 1 else 'are'} placed, {n - done} "
                    f"{'is' if n - done == 1 else 'are'} not." if n else
                    f"{self.line_head} Nothing in it needs placing in the world.")
            if not self.read_once:
                text = f"{self.line_head} {n} must be placed in the world ({what}); reading what is placed…"
            self.line_label.setText(text)
            self.line_label.setToolTip(text)
            self.line.show()
        elif not self.line_head:
            self.line.hide()

    def after_write(self, head):
        """A write: the line says how many must be placed and how many are."""
        self.line_head = head
        self.read()
        self.update()

    def send(self):
        """The button: with work not written, ask to write it first and place once the files
        are read again (what is handed over is what is on disk, never a draft's stale rows)."""
        group, _states, why = self.state()
        if why or group is None:
            self.waiting = False
            return self.page.say(why or "There is nothing shown to place.")
        unsaved = self.page.unsaved_now()
        if unsaved:
            if not self.page.panel.ask_place_save(unsaved, self.page.SAVE_WORDS):
                self.waiting = False
                return self.page.say("Not placed: nothing was written.")
            if not self.page.save_for_place():
                self.waiting = False
                return None             # the page said why it was not written
            self.waiting = True
            if not self.page.reading_now():
                return self.go()
            return None                 # the page calls `go` when the files are read again
        return self.go()

    def go(self):
        """Hand the encounter or quest shown, as the files have it, to the Landblock editor."""
        self.waiting = False
        group, _states, why = self.state()
        if why or group is None or self.page.unsaved_now():
            return self.page.say(why or "There is nothing shown to place.")
        project = self.page.project_now()
        h = self.page.panel.handoff
        req = {"project": project.name if project is not None else "", "group": group.blob()}
        lb = self.page.landblock_now() if hasattr(self.page, "landblock_now") else None
        if lb is not None:
            req["landblock"] = int(lb)  # a Scripted fight's Where (`core/encounter/fightstarts.py`)
        said = h.send_to_place(req)
        self.page.say(said)
        return said

    def words_of(self, group, states):
        """{WCID: the third line} for the boxes on the list: placed and where, or not yet."""
        out = {}
        for r, s in zip(group.rows if group else (), states or ()):
            if r.wcid in out:
                continue
            if s.done:
                lbs = []
                for sp in s.spots:
                    if sp.landblock not in lbs:
                        lbs.append(sp.landblock)
                out[r.wcid] = "✓ placed on " + " and ".join(_lb_label(lb) for lb in lbs[:2]) + \
                    ("" if all(sp.saved for sp in s.spots) else ", not saved")
            else:
                out[r.wcid] = "not placed yet"
        return out


_NAMES = None


def _lb_label(lb):
    """"0x01F8 Mite Maze", the landblock's id with its shipped name where one is known."""
    global _NAMES
    if _NAMES is None:
        _NAMES = dungeonnames.Names()
    return _NAMES.label(lb)


def _plural(kind, n):
    if n == 1:
        return kind
    return {toplace.NPC: "NPCs"}.get(kind, kind + "s")
