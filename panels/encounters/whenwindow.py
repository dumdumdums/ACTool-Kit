""""What it does, and when…" from the Build page's canvas: a creature box's own menu (a right click)
opens the very list a Scripted fight's "In order" shows under a wave or the boss (`fightwhen.WhenList`), in a window
of its own beside the canvas.

**The same list, the same writes.** The window lends the list what "In order" lends it (`WhenOrder`, standing for
`fightorder.FightOrder`): the creature as the draft has it, else its file (`fightwhen.read_weenie`); the wave reports
no list shows (`FightOrder.machinery` itself); the builder's `_edit` for every step, so each change is one step of the
draft, Undo takes it back and Files to write lists it. The occasions, the rows, their words and the functions that
write them are `core/encounter/fightwhens.py`'s, unchanged: the same answers write the same bytes as on "In order".
Nothing is recorded beside them: a when is the creature's own emote set (`fightwhens`, read every time), so a saved
encounter or a fight file carries it with the weenie and `Draft.made_by` gains nothing.

**What needs a fight**: a "once" mark and a new row's name take the encounter's own stem, the
fight's name when the tree is a fight (its record's name, as "In order" takes it) and else the tree's top weenie's
name in CamelCase (`<Stem>Mark<N>`, `<Stem>Signal<N>`); "one of these, by chance" on "When it attacks" is not offered
(its unseen controller hangs under a fight's holder); the Hot Spot row is offered only where the tree is a fight that
can take it, as on "In order" (`fighthotspots.fits`), else greyed with why (`NO_FIGHT_NOTE`). The boss's "Creatures
that keep coming" stays on "In order".

**Which boxes** (`refusal`): a creature box (`canvas.CREATURE`) of the project's own; a Base ACE creature (its
WeenieType read from where the copy would come from, `stock_type`, a parse of one file on a right click) after the
builder's own copy question (`Builder._stock_choice`), when a generator of the project's own makes it by a row, the
copy then put in that row (`copies.copy_in_place`); any other box has the entry greyed with why. A weenie that is not
a creature is greyed, not offered a shorter list: ACE runs a creature's occasions from its hits,
attacks and death (`fightwhens`'s docstring), and which of them a non-creature runs is for another piece.

Under the list, what ACE will not warn of for this creature (`fightwhens.problems`, `sends_problems` against the
tree's waves, `deletes_problems` where a wave's report sits in its death set) and each when with no row yet.
"""
from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QVBoxLayout, QWidget

from core import baseace
from core.encounter import canvas as cv
from core.encounter import copies as cp
from core.encounter import fightchance as FC
from core.encounter import fighthotspots as HS
from core.encounter import fightwhens as FW
from core.encounter import links as lk
from core.encounter import model as EM
from core.roomy import button_row, scrolling
from core.windowfit import centre_on

from .fightorder import FightOrder
from .fightwhen import WhenList, WhenState, read_weenie
from .popups import panel_of

MENU = "What it does, and when\u2026"
MENU_TIP = "What this creature does on each occasion: when it appears, is hit, attacks, dies... (its emotes)"
TITLE = "What it does, and when \u00b7 {name}"
CLOSE = "Close"
PROBLEMS = "Problems"
NOT_CREATURE = "Only a creature has this list: ACE runs its occasions from a creature's hits, attacks and death."
STOCK_NOTE = "A Base ACE creature: a copy for the project is made first, as \"+ Add\" asks"
STOCK_NO = ("A Base ACE creature nothing of the project's makes by a generator row: add it again under a generator, "
            "\"Make a copy for this project\", to give it whens.")
NO_BOX = "Pick a creature's box first."
_ = HS                                              # the Hot Spot note is the core's (`fighthotspot.menu_item`)


class _Tab:
    """What the list asks of "its tab": the builder, its panel's names and folder, the records."""

    def __init__(self, builder):
        self.builder = builder

    @property
    def enc(self):
        return self.builder.panel.enc

    @property
    def read_only(self):
        return self.builder.read_only()

    def name_of(self, wcid):
        return self.builder.panel.name_of(wcid)

    def made_records(self):
        """A Scripted fight tab's own (its fight files laid over), else the draft's, else the project's kept ones."""
        own = getattr(self.builder.panel, "made_records", None)
        if own is not None:
            return own()
        if self.builder.draft is not None:
            return self.builder.draft.made_by
        project = self.builder.project_name()
        return lk.load_made(project) if project else {}

    def order_act(self, name, wcid, parent=None, row=None):
        b = self.builder
        if not b.pick(wcid, parent, row):
            return False
        b._pressed(name, b.canvas.picked_key)
        return True


class WhenOrder:
    """What "In order" lends a `WhenList`, for the canvas (module docstring)."""
    in_fight = False
    machinery = FightOrder.machinery                 # the same reports held back, read the same way

    def __init__(self, builder, window):
        self.tab = _Tab(builder)
        self.window = window
        self.when_state = WhenState()

    def weenie_of(self, wcid):
        return read_weenie(self.tab.builder.draft, self.tab.enc, wcid)

    def chance_of(self, wcid):
        return None

    def chance_ctx(self, wcid, boss=False):
        """The encounter's own stem: the fight's name (its record) when the tree is a fight, else its top weenie's."""
        root = self.tab.builder.root
        rec = self.tab.made_records().get(root) or {}
        name = (rec.get("values") or {}).get("name") or self.tab.name_of(root) or str(root)
        return FC.Ctx(name, None, f"{FC.camel(name)}Reset", self.tab.name_of(wcid) or str(wcid), boss)

    def refresh_picked(self):
        self.window.refresh()
        return True


def refusal(builder, box):
    """(why the entry is greyed, or "", a note under it): `box` a canvas Box (module docstring)."""
    if box is None or box.wcid is None:
        return NO_BOX, ""
    if own(builder, box.wcid):
        return ("", "") if box.kind == cv.CREATURE else (NOT_CREATURE, "")
    up = box.parent
    if box.link != cv.SPAWN or up is None or up.wcid is None or not own(builder, up.wcid):
        return (STOCK_NO if stock_type(builder, box.wcid) in EM.CREATURE_TYPES else NOT_CREATURE), ""
    if stock_type(builder, box.wcid) not in EM.CREATURE_TYPES:
        return NOT_CREATURE, ""
    return "", STOCK_NOTE


def stock_type(builder, wcid):
    """The WeenieType of a weenie not the project's, read from where the copy question would copy it
    (`copies.source`: a folder read, the base ACE folder, else the built-in library), or None."""
    p = builder.panel
    folders = p.baseace.sources(baseace.WEENIES) if getattr(p, "baseace", None) is not None else []
    path = cp.source(p.enc, wcid, folders, getattr(builder, "stock_files", None))
    if path is None:
        return None
    try:
        return cp.read_source(path)[0].type
    except (ValueError, OSError):
        return None


def own(builder, wcid):
    """Whether the weenie is the project's own: the draft's, or a file of the folders read (not Base ACE's library)."""
    d = builder.draft
    if d is not None and wcid in d.weenies:
        return True
    enc = builder.panel.enc
    p = enc.part(wcid) if enc is not None else None
    return p is not None and bool(p.path) and not baseace.is_library(p.path)


class WhensWindow(QDialog):
    """The list for one creature, refreshed after every step and every change of the page (`Builder.refresh`)."""

    def __init__(self, builder, wcid, parent=None):
        super().__init__(parent)
        self.builder, self.wcid = builder, wcid
        self.order = WhenOrder(builder, self)
        self.setWindowTitle(TITLE.format(name=builder.panel.label(wcid)))
        col = QVBoxLayout(self)
        self.body = QWidget()
        self.body_lay = QVBoxLayout(self.body)
        self.body_lay.setContentsMargins(8, 4, 8, 4)
        col.addWidget(scrolling(self.body), 1)
        self.close_button = QPushButton(CLOSE)
        self.close_button.clicked.connect(self.close)
        col.addLayout(button_row(self.close_button))
        self.list = None
        self.problems = None
        self.refresh()
        self.resize(720, 620)

    def refresh(self):
        """The list drawn again from the creature as it is now; the old one let go after its slot returns."""
        for old in (self.list, self.problems):
            if old is not None:
                self.body_lay.removeWidget(old)
                old.hide()
                old.deleteLater()
        w = self.order.weenie_of(self.wcid)
        if w is None or w.type not in EM.CREATURE_TYPES:
            self.list = QLabel(NOT_CREATURE if w is not None else NO_BOX)
            self.problems = None
            self.body_lay.addWidget(self.list)
            return
        self.list = WhenList(self.order, self.wcid, parent=self.body)
        self.body_lay.addWidget(self.list)
        said = self.problem_words()
        self.problems = QLabel(f"<b>{PROBLEMS}</b><br>" + "<br>".join(said)) if said else None
        if self.problems is not None:
            self.problems.setWordWrap(True)
            self.body_lay.addWidget(self.problems)
        self.body_lay.addStretch(0)

    def problem_words(self):
        """[words] of what ACE will not warn of for this creature (module docstring)."""
        w = self.order.weenie_of(self.wcid)
        if w is None:
            return []
        name = self.builder.panel.name_of(self.wcid) or str(self.wcid)
        mach = self.order.machinery()
        keys = FW.key_signals(self.order.tab.made_records())
        return (FW.problems(w, name, mach) + FW.sends_problems(w, name, keys, mach)
                + FW.deletes_problems(w, name, mach)
                + [FW.EMPTY.format(name=name, head=p.head()) for p in self.order.when_state.pending.get(self.wcid, ())])


def open_window(builder, wcid):
    """The window for `wcid`, shown beside the canvas; the one open before, for another creature, is closed."""
    old = getattr(builder, "whens_window", None)
    if old is not None:
        old.close()
    win = WhensWindow(builder, wcid, builder)
    builder.whens_window = win
    centre_on(win, panel_of(builder))
    win.show()
    return win
