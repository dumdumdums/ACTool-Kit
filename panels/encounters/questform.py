"""The Quest tab's middle: the quest on one page, top to bottom.

His: "stream line the quest
builder and make it easy to create a new quest from scratch", so the form that was the right pane's
is the middle of the tab, in this order:

1. **One row**: "Quest name", the four kinds as buttons, "Can be done again:" Never / After and the
   hours beside After.
2. **The role cards**, a card a weenie the quest uses, each its role as a small heading, the weenie's
   name and WCID: "NPC, gives the quest" (Open weenie, Change…, New NPC…); for Bring me an item "The item to
   bring" ("Number of Items", Choose… and New…, then under a thin line "Dropped by" with its creatures or "No
   creature" and Choose… and New…, and the pick-up timer's tick); for Kill creatures "Creatures to kill"
   ("Kills", "+ creature" and New…, each creature with × to take it off); for Kill the boss "The boss"
   (Choose… and New…, each boss with ×); "Reward" ("How many", Choose…, New…, No item). New NPC… and New… make
   the weenie the card lacks and it comes back picked (the page's `make_for`, piece B). The names and lists come
   from the page (`show_cards`), which draws the same quest as boxes; what a button does is the page's
   (`act`, `choose`), the same calls its boxes make.
3. **"What happens, in order"**: a row the page fills (`bar_slot`: the heading, "Place in the Landblock
   editor… (n)" and "Show as boxes").
4. **The steps**: numbered cards in the player's words, each the line the NPC says there (or "Says
   nothing") and one small line of what else happens, read from what `npcaction._quest` writes for
   the kind (`STEPS`); the step the game checks first is marked "checked first".
5. **The picked step's editor**: its heading, "The NPC says" with its line and "+ line", "Then" with
   what happens and "+ reward" and "+ animation, title or spell", and the note on %n and %s. A card
   is picked by clicking it; a new quest starts on the step that gives the reward (`start_steps`).
6. **Three folded headings**: "Says when clicked, before anything else", "XP", "Says aloud to everyone
   nearby", each with its value in a word.
   The "XP" heading reads "XP: <value> \u00b7 Luminance: <value>" ("none" for none); opened, it holds the XP boxes
   and a "Luminance" box (`lum_box`: digits, 0 or empty for none, one line saying what ACE does with it), read
   into the description's `quest["luminance"]` (`core/npcaction.py`, "Rewards") like the XP is.
7. **"What it writes:"** the sentence the form has always had.

**"Needs level"**: a
switch (`level_switch`) the page puts on row 3, every kind, off for a new quest; on, `level_row` under row 1 - "Needs
level" "at least" [N] with its "checked first" mark, "Below it <NPC> says" [line] "and nothing else happens." - read
into the description's `level` and `below` (off: None and "", so nothing written changes). Greyed for a quest in
lists (on when its first part has a gate) and for one not in the format, its tip saying why.

**"Every time"**: `again_every` beside Never and After, on Bring me an item only (another kind picked puts Never back), read
into the description's `every`. Picked: "Number of Items" is replaced by "Number of Items: One at a time" (ACE takes one
a hand-in), the steps are STEPS[EVERY] - "Clicks <NPC>" and "Every time" (the thanks line; takes 1, gives the
reward, no timer, no limit) - and the pick-up timer is greyed, as "Every time" is while the timer is ticked, each
saying why. "Needs level" stays lit: with "Every time" it is checked on the click, which marks a player of the level so
they can pick the item up.

**Nothing written changed.** Every box of the old form is here under the same name (`quest_name`,
`kind_btns`, `again_*`, `bring_count`, `took_line`..., `click_lines`, `aloud_*`, `reward_xp`,
`timer_tick`), read by the same `read_into` and filled by the same `fill`: the layout moved, not the
description. `tests/test_quest_tab.py` holds the plan made through these widgets to the plan of the
same description built by hand, kind by kind.

"+ line", "+ reward" and "+ animation, title or spell" are the three groups of the old "+ line",
"+ reward", "+ other" (`npcrows.GROUPS`): `widen` as before, which the page answers by making the
quest lists (a reply with more than one line is a list).

**A quest as lists**: a quest read wide - a stock NPC's, or
one of these whose replies were given rows of their own - is shown as `core.npcrows.QuestParts` in
place of the steps, the editor and the folded headings (rows 4 to 6), the same lists in the same
words as the Actions tab; row 1 is shown greyed, its values as the description has them, since a
quest in lists is named and timed in its lists. Nothing the single fields write changed.

Why the form is built here and not shared: the Actions tab is a part of the NPC Builder's panel,
bound to its state, and a panel may import only `core`; the one thing both share is the description
(`npcaction.blank`'s shape) that `core.npcaction` builds.

`changed` is emitted after every edit made by hand; `fill` puts a description in without emitting it.
"""
from PySide6.QtCore import QEvent, QPoint, QRect, QRegularExpression, QSize, Qt, Signal
from PySide6.QtGui import QFont, QPalette, QRegularExpressionValidator
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QCheckBox, QComboBox, QFrame, QHBoxLayout, QLabel,
                               QLayout, QLineEdit, QListWidget, QListWidgetItem, QPushButton, QSpinBox,
                               QVBoxLayout, QWidget)

from core import npcaction as D
from core.encounter.quests import QUEST_KINDS
from core import npcparts as NP
from core import npcrows as R
from core import theme as TH
from core.roomy import Flow, loose, narrow

ROW_H = 22
STEP_MIN = 170                      # a step's least width: its cards share their row's width equally from here
# the Actions tab's words (panels/npcbuilder/npcaction.py), and "Kill the boss" in their style
KINDS = QUEST_KINDS                 # one list, the New quest window's too (core)
KIND_HELP = {D.BRING: "The player drags the item onto the NPC; it is taken only when there are enough.",
             D.TALK_TO: "Talking to the NPC once is the task: a first-time line, then an already-done line.",
             D.KILL: "Clicking starts the task; kills are counted; clicking again when enough are done rewards.",
             D.BOSS: "Clicking starts the task; the boss's death marks the player who killed it; clicking "
                     "again rewards."}
HINT = "In a line, %n is the NPC's name and %s the player's."
CREATURES_LINE = "Each creature that counts is a box: \"+ Add\" on the NPC's box adds one."
BOSS_LINE = "Each boss is a box: \"+ Add\" on the NPC's box adds one."
TIMER_TIP = ("Quest (33) = <quest name>Pickup on the item, with its own row: a player who picks one up from a "
             "corpse or a generator is marked, and cannot pick up another until the quest can be done again.")

WHY_LISTS = ("The form changed because you added a line: a reply with more than one line is a list. "
             "What the quest wrote before is the same; only your new line is added.")
TIMER_LINE = "The player can pick the item up only as often as the quest allows."
# one more line, shown at once while the tick is on
COPY_LINE = "The quest will use a copy of the item that cannot stack (a new WCID in this project)."

# the drawing's words
NPC_HEAD, ITEM_HEAD, DROPPED_HEAD = "NPC, gives the quest", "The item to bring", "Dropped by"
KILL_HEAD, BOSS_HEAD, REWARD_HEAD = "Creatures to kill", "The boss", "Reward"
COUNT_WORDS, KILLS_WORDS, HOW_MANY = "Number of Items", "Kills", "How many"
NO_CREATURE, NO_ITEM, NO_REWARD, NO_NPC = "No creature", "No item picked.", "No reward item.", "No NPC"
STEPS_HEAD = "What happens, in order"
SAYS_NOTHING, NOTHING_ELSE, CHECKED_FIRST = "Says nothing", "Nothing else happens.", "checked first"
SAYS_WORDS, THEN_WORDS = "The NPC says", "Then"
OTHER_WORDS = "+ animation, title or spell"          # the "other" group (npcrows.GROUPS)
NOT_USED_COUNT = "Not used: only when Number of Items is over 1."
NOT_USED_KILLS = "Not used: only when Kills is over 1."
CLICK_FOLD, XP_FOLD, ALOUD_FOLD = "Says when clicked, before anything else", "XP", "Says aloud to everyone nearby"
# Luminance beside the XP
LUM_TIP = ("Luminance given to the player who did the quest, not shared with a fellowship (AwardLuminance). 0 gives "
           "none.")
LUM_LINE = ("The server's own settings can scale it; a player who cannot earn luminance yet gets nothing, and no "
            "error.")
LISTS_HEAD_TIP = "A quest in lists is named and timed in its lists below."
CHANGE_TIP = "Give this quest, not saved yet, another NPC, picked from the project's creatures and Base ACE"
CHANGE_NO_TIP = ("Change… is for a quest not saved yet: a saved quest stays with its NPC. File \u25b8 New quest… "
                 "starts one for another NPC")
# a quest started empty (+ New ▸ Quest…; the New quest window "skipped all together"; words mine)
CHANGE, CHOOSE = "Change\u2026", "Choose\u2026"
NO_NPC_YET = "No NPC yet"
CHOOSE_TIP = "Choose the NPC that gives the quest, from the project's creatures and Base ACE"
OPEN_NONE_TIP = "No NPC yet: choose one first, then Open weenie opens its weenie"
FIN_NO_NPC_TIP = "Choose the NPC that gives the quest first: the NPC that finishes it is added after."
OPEN_TIP = "Open this weenie in a weenie tab"
NEW_NPC, NEW_WORDS = "New NPC\u2026", "New\u2026"     # a card's way to make the weenie it lacks
NEW_NPC_TIP = ("Make a new NPC for this quest, not saved yet (+ New \u25b8 NPC\u2026); once it is saved it gives the "
               "quest, and this tab is shown again")
NEW_TIPS = {"item": "Make a new item (the New weenie window, items only); once made it is the item to bring",
            "dropper": "Make a new creature (the New weenie window, creatures only); once made it drops the item",
            "creature": "Make a new creature (the New weenie window, creatures only); once made it is added here",
            "reward": "Make a new item (the New weenie window, items only); once made it is the reward item"}
# "Needs level": the switch on row 3, the row under the name row while it is on (`_build_level`)
LEVEL_WORDS, AT_LEAST, NOTHING_ELSE_LOW = "Needs level", "at least", "and nothing else happens."
LEVEL_FIRST = {D.BRING: "checked first, every hand-over"}      # the others: every click
LEVEL_FIRST_CLICK = "checked first, every click"
LEVEL_START = 20                    # the level a switch turned on starts at
LEVEL_TIP = ("Only a player of at least this level gets past the quest's first check (InqIntStat of Level, "
             "PropertyInt 25, against the player); below it the NPC says the line here and nothing else happens.")
LEVEL_BRING_TIP = " On Bring me an item it is checked when the item is handed over, and the item is not taken."
LEVEL_LISTS_TIP = ("A quest in lists keeps its own sets as they are: a level gate is not added or taken off here. "
                   "Its lists show the gate's replies when it has one.")
LEVEL_NONE_TIP = "Nothing of this NPC's quest is written here, so no level gate can be added to it."
TAKE_OFF_TIP = "Take {name} off the quest"
# "A second NPC": the button on the giver's card, the finisher's card
FIN_HEAD, FIN_ADD, FIN_OFF = "NPC, finishes the quest", "+ NPC that finishes it", "Take off"
FIN_ADD_TIP = ("Another NPC finishes the quest: this one starts it, the player comes back to that one, which checks "
               "it and gives the reward. The NPC is found as Change… finds one.")
FIN_CHANGE_TIP = "Another NPC finishes the quest in place of this one"
FIN_OFF_TIP = "Take this NPC off: the NPC that gives the quest finishes it again"
FIN_NEW_TIP = ("Make a new NPC in an NPC tab; once it is saved there it finishes this quest in place of this one "
               "(File \u25b8 New NPC…)")
FIN_BRING_TIP = ("A second NPC is not built for Bring me an item yet: the hand-in would move to it, which is sound in "
                 "ACE (a Refuse set is the NPC's own) but not made here yet.")
FIN_LISTS_TIP = ("A quest in lists keeps its own sets as they are: a second NPC is not added here. It is for a quest on "
                 "the simple form.")
FIN_NONE_TIP = "Nothing of this NPC's quest is written here, so no second NPC can be added to it."
GO_SEE_HOLDER = "What the NPC that finishes it says to a player who has not started"
# "Every time":
# the third answer to "Can be done again", on Bring me an item only (`_every_on`)
EVERY_WORDS, ONE_AT_A_TIME = "Every time", "One at a time"
EVERY = "bringevery"                # STEPS' key for a Bring me an item with "Every time" picked
EVERY_TIP = ("Every time the player hands the item over, one is taken and the reward given: no wait and no limit. "
             "The NPC is set to accept gifts (AllowGive), and ACE takes one at a time from a stack.")
EVERY_NO_TIMER_TIP = ("Not with the pick-up timer: the timer copies the quest's wait, and an \"Every time\" quest has "
                      "none. Untick \"The item carries a pick-up timer\" first.")
TIMER_NO_EVERY_TIP = ("Not with \"Every time\": the timer copies the quest's wait, and an \"Every time\" quest has "
                      "none, so a player could pick the item up once only.")
ONE_TIP = "ACE takes one item a hand-in, however many are handed over: each one handed in is rewarded."
LEVEL_EVERY_TIP = (" With \"Every time\" it is checked when the player clicks the NPC: a player of the level is marked "
                   "<Quest>Accepted, and only a marked player can pick the item up (its QuestRestriction). The "
                   "hand-over itself is not checked, so no item is lost to it.")

# The steps, as `npcaction._quest` writes each kind: (the description's field, or "click" for the click
# lines; the card's words; the editor's heading; checked first). A group's words come before the step
# whose key is the group's first: (kind, key) -> words. {npc}, {item} and {n} are filled in.
STEPS = {
    D.BRING: (("click", "Clicks {npc}", "When the player clicks {npc}", False),
              ("again", "Done before", "When the player hands it over and has done the quest before", True),
              ("too_few", "Too few", "When the player hands over too few", False),
              ("took", "Enough", "When the player hands over enough", False)),
    D.TALK_TO: (("first", "First click", "The first time the player clicks {npc}", False),
                ("again", "After it is done", "When the player clicks {npc} after it is done", True)),
    D.KILL: (("start", "First click", "The first time the player clicks {npc}", False),
             ("not_yet", "Not enough kills", "When the player comes back without enough kills", False),
             ("done", "{n} kills", "When the player comes back with {n} kills", False),
             ("again", "After it is done", "When the player clicks {npc} after it is done", True)),
    D.BOSS: (("start", "Boss not killed yet", "When the player clicks {npc} and the boss is not killed yet", False),
             ("done", "Boss killed", "When the player clicks {npc} after killing the boss", False),
             ("again", "After it is done", "When the player clicks {npc} after it is done", True)),
}
# a quest a second NPC finishes (the drawing, "A kill quest finished at another NPC"): the giver's click, then the
# finisher's steps by where the player is; `npcaction._start` and `_finish` write each, kind by kind
FIN = ">"                           # STEPS' key of a kind with a second NPC: kind + FIN
_FIN_START = ("start", "Clicks {npc}", "When the player clicks {npc}", False)
_FIN_GO = ("go_see", "Not started", "When the player clicks {fin} without starting at {npc}", False)
_FIN_AGAIN = ("again", "After it is done", "When the player clicks {fin} or {npc} after it is done", True)
STEPS.update({
    D.TALK_TO + FIN: (_FIN_START, _FIN_GO, ("done", "Started", "When the player comes to {fin} after {npc}", False),
                      _FIN_AGAIN),
    D.KILL + FIN: (_FIN_START, _FIN_GO,
                   ("not_yet", "Not enough kills", "When the player comes to {fin} without enough kills", False),
                   ("done", "{n} kills", "When the player comes to {fin} with {n} kills", False), _FIN_AGAIN),
    D.BOSS + FIN: (_FIN_START, _FIN_GO,
                   ("not_yet", "Boss not killed yet", "When the player comes to {fin} before killing the boss", False),
                   ("done", "Boss killed", "When the player comes to {fin} after killing the boss", False), _FIN_AGAIN),
})
GROUPS_BEFORE = {(D.BRING, "again"): "When the player hands over {item}, the first of these that fits:",
                 (D.KILL, "not_yet"): "When the player clicks {npc} again, by where they are in the quest:"}
GROUPS_BEFORE.update({(k + FIN, "go_see"): "When the player clicks {fin}, by where they are in the quest:"
                      for k in D.FINISHABLE})
STEPS[EVERY] = (("click", "Clicks {npc}", "When the player clicks {npc}", False),
                ("took", "Every time", "Every time the player hands over {item}", False))
REWARD_STEP = {D.BRING: "took", D.TALK_TO: "first", D.KILL: "done", D.BOSS: "done", EVERY: "took"}
REWARD_STEP.update({k + FIN: "done" for k in D.FINISHABLE})


def _label(text, parent):
    lab = loose(QLabel(text, parent))
    lab.setWordWrap(True)
    return lab


def _small(lab, bold=False):
    f = QFont(lab.font())
    if f.pointSizeF() > 0:
        f.setPointSizeF(max(6.0, f.pointSizeF() * 0.9))
    f.setBold(bold)
    lab.setFont(f)
    return lab


def raised(palette):
    """The colour of a card, off the surface it sits on (`palette`'s Window): in a dark theme the theme's own raised
    colour, its Button (Night's `button`, a step brighter than its window: `lighter(118)` was too little to see);
    in a light one a shade darker than the surface (`darker(104)`; Light's Button is its Window, so no role says
    it). """
    w = palette.color(QPalette.Window)
    return palette.color(QPalette.Button) if w.lightness() < 128 else w.darker(104)


def line_colour(palette):
    """The theme's own line colour (`theme.frame_colours`' "edge": a pane's small buttons' border) for the theme
    the surface `palette` is Night's or Light's: the card's border and its divider. (The palette's own `mid` is
    Fusion's light grey in Night, a bright line there.)"""
    dark = palette.color(QPalette.Window).lightness() < 128
    return TH.frame_colours(TH.DARK if dark else TH.LIGHT)["edge"]


class Dim(QLabel):
    """A label in the theme's dimmed text over a background (`on()`, a colour: the card's), 4.5:1 at least where
    the theme's dim allows (`theme.secondary_colour`), kept so when the theme changes under it."""

    def __init__(self, text, parent, on):
        super().__init__(text, parent)
        self._busy, self._on = False, on
        self.dim()

    def dim(self):
        pal = self.palette()
        over = QPalette(pal)
        over.setColor(QPalette.Window, self._on())
        pal.setColor(QPalette.WindowText, TH.secondary_colour(over))
        self.setPalette(pal)

    def changeEvent(self, e):
        if e.type() == QEvent.PaletteChange and not self._busy:
            self._busy = True
            try:
                self.dim()
            finally:
                self._busy = False
        super().changeEvent(e)


class Card(QFrame):
    """A frame drawn as a card: `raised()` over the surface it sits on, a 1 px line in the theme's own line colour (`line_colour`), its
    corners rounded; follows a theme change (its parent's palette is the surface). `picked` thickens the line
    in the theme's highlight (a step card). Its stylesheet is only this frame's, named by its object name."""

    def __init__(self, name, radius, parent=None):
        super().__init__(parent)
        self.setObjectName(name)
        self._name, self._radius, self._busy, self.is_picked = name, radius, False, False
        self.restyle()

    def raised(self):
        return raised((self.parentWidget() or self).palette())

    def restyle(self):
        line = (2, "palette(highlight)") if self.is_picked else (1, self.line())
        self.setStyleSheet("QFrame#%s { background: %s; border: %dpx solid %s; border-radius: %dpx; }"
                           "QFrame#%s QLabel { border: none; }" % (self._name, self.raised().name(), line[0],
                                                                  line[1], self._radius, self._name))

        if getattr(self, "divider", None) is not None:           # the item card's rule over "Dropped by"
            self.divider.setStyleSheet("QFrame#roleLine { background: %s; border: none; }" % self.line())

    def line(self):
        return line_colour((self.parentWidget() or self).palette())

    def changeEvent(self, e):
        if e.type() == QEvent.PaletteChange and not self._busy:
            self._busy = True
            try:
                self.restyle()
            finally:
                self._busy = False
        super().changeEvent(e)


def _named(name, wcid):
    """A weenie on a card: its name and WCID."""
    return f"<b>{_esc(name) or 'WCID'}</b> {wcid}" if wcid else ""


def _esc(text):
    return str(text or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _sentence(parts):
    """["takes 1 Shard", "gives Gem"] -> "Takes 1 Shard, gives Gem."; [] -> "Nothing else happens."."""
    if not parts:
        return NOTHING_ELSE
    text = ", ".join(parts)
    return text[0].upper() + text[1:] + "."



def _height(item, width):
    """An item's height at a width: as its words need there where it wraps."""
    h = item.heightForWidth(width) if item.hasHeightForWidth() else item.sizeHint().height()
    return max(h, item.minimumSize().height())


class Share(QLayout):
    """Its widgets side by side, each as wide as the others: the row's width shared equally. Where the widest least width does not fit that many in the row it wraps
    to as many a line as do fit, every cell the same width, and a line's cells as tall as its tallest."""

    def __init__(self, parent=None, gap=6):
        super().__init__(parent)
        self._items, self._gap = [], gap
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def _shown(self):
        return [i for i in self._items if i.widget() is None or not i.widget().isHidden()]

    def least(self):
        return max((i.minimumSize().width() for i in self._shown()), default=0)

    def cell(self, width):
        """(the width of each cell, how many to a line) in a row `width` wide."""
        n = len(self._shown())
        if not n:
            return 0, 1
        per = max(1, min(n, (width + self._gap) // (self.least() + self._gap)))
        return (width - self._gap * (per - 1)) // per, per

    def heightForWidth(self, width):
        return self._place(QRect(0, 0, width, 0), False)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._place(rect, True)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        shown = self._shown()
        return QSize(self.least(), max((i.minimumSize().height() for i in shown), default=0))

    def _place(self, rect, move):
        shown = self._shown()
        if not shown:
            return 0
        w, per = self.cell(rect.width())
        y = rect.y()
        for at in range(0, len(shown), per):
            line = shown[at:at + per]
            h = max(_height(i, w) for i in line)
            for k, item in enumerate(line):
                if move:
                    item.setGeometry(QRect(rect.x() + k * (w + self._gap), y, w, h))
            y += h + self._gap
        return y - self._gap - rect.y()


class Chain(QLayout):
    """A quest's first step, a "\u203a" and the group of steps after it, in one row: the
    first step as wide as each step of the group, the group a frame (`.share` its cards' layout, `.label` its
    sentence) with its sentence over its cards. Where a step would be narrower than its least the group goes
    under the first step, at the room's full width."""
    ARROW, PAD, TOP, EDGE = 18, 8, 4, 1       # the frame's margin, the space under its sentence, its border

    def __init__(self, parent, first, arrow, group, gap=6):
        super().__init__(parent)
        self.group, self._gap, self._items = group, gap, []
        self.setContentsMargins(0, 0, 0, 0)
        for w in (first, arrow, group):
            self.addWidget(w)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._place(QRect(0, 0, width, 0), False)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._place(rect, True)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        first, _arrow, group = self._items
        return QSize(max(first.minimumSize().width(), group.minimumSize().width()), 0)

    def _place(self, rect, move):
        first, arrow, group = self._items
        share, g, pad = self.group.share, self._gap, self.PAD + self.EDGE
        n = len(share._shown())
        width, least = rect.width(), share.least()
        s = (width - 2 * g - self.ARROW - 2 * pad - (n - 1) * share._gap) // (n + 1) if n else width
        wide = s >= least
        gw = n * s + (n - 1) * share._gap + 2 * pad if wide else width
        if not wide:
            s = share.cell(gw - 2 * pad)[0]
        head = pad + self.group.label.heightForWidth(gw - 2 * pad) + self.group.layout().spacing()
        gh = self.group.layout().totalHeightForWidth(gw)
        fh = _height(first, s)
        x0, y0 = rect.x(), rect.y()
        if wide:
            fh = max(fh, gh - head - pad)
            h = max(gh, head + fh + pad)
            if move:
                first.setGeometry(QRect(x0, y0 + head, s, fh))
                arrow.setGeometry(QRect(x0 + s + g, y0 + head, self.ARROW, fh))
                group.setGeometry(QRect(x0 + s + 2 * g + self.ARROW, y0, gw, h))
            return h
        if move:
            first.setGeometry(QRect(x0, y0, s, fh))
            arrow.setGeometry(QRect(x0, y0, 0, 0))
            group.setGeometry(QRect(x0, y0 + fh + g, gw, gh))
        return fh + g + gh


class Ends(QLayout):
    """A label, words that take what is left of the line, and buttons at its right end. `lead_width` says how wide the
    label's column is, so two such rows line up. Where the words would have less than `BODY` the label is over
    the words and the buttons under them."""
    BODY = 160

    def __init__(self, parent, lead, body, tail, lead_width, gap=6):
        super().__init__(parent)
        self._items, self._gap, self._lead_width, self._tail = [], gap, lead_width, len(tail)
        self.setContentsMargins(0, 0, 0, 0)
        for w in (lead, body, *tail):
            self.addWidget(w)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._place(QRect(0, 0, width, 0), False)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._place(rect, True)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        """The widest of the label, the buttons' least and 40 for the words (they wrap)."""
        lead, _body, *tail = self._items
        return QSize(max([lead.minimumSize().width(), 40] + [i.minimumSize().width() for i in tail
                                                             if not i.widget().isHidden()]), 0)

    def _place(self, rect, move):
        lead, body, *tail = self._items
        tail = [i for i in tail if not i.widget().isHidden()]
        g, x0, y0, width = self._gap, rect.x(), rect.y(), rect.width()
        lw = self._lead_width()
        tw = sum(i.sizeHint().width() for i in tail) + g * max(0, len(tail) - 1)
        if lw + g + self.BODY + (g + tw if tail else 0) <= width:
            bw = width - lw - g - (g + tw if tail else 0)
            h = max([_height(body, bw), _height(lead, lw)] + [i.sizeHint().height() for i in tail])
            if move:
                lead.setGeometry(QRect(x0, y0, lw, _height(lead, lw)))
                body.setGeometry(QRect(x0 + lw + g, y0, bw, _height(body, bw)))
                x = x0 + width - tw
                for i in tail:
                    i.setGeometry(QRect(x, y0, i.sizeHint().width(), i.sizeHint().height()))
                    x += i.sizeHint().width() + g
            return h
        y = y0
        lh = _height(lead, width)
        bh = _height(body, width)
        if move:
            lead.setGeometry(QRect(x0, y, width, lh))
            body.setGeometry(QRect(x0, y + lh + g, width, bh))
        y += lh + g + bh
        x, line, first = x0, 0, True
        for i in tail:
            sz = i.sizeHint()
            if first:
                y, first = y + g, False
            elif x + sz.width() > x0 + width:
                x, y, line = x0, y + line + g, 0
            if move:
                i.setGeometry(QRect(QPoint(x, y), sz))
            x += sz.width() + g
            line = max(line, sz.height())
        return y + line - y0


class LinesEdit(QWidget):
    """Lines to say, as on the Actions tab: type one and press Enter (or Add); pick one
    to remove it or move it; a double click edits a line in place."""
    changed = Signal()

    def __init__(self, placeholder, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(4)
        self.list = QListWidget(self)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setWordWrap(True)
        self.list.setMinimumWidth(80)
        self.list.setFixedHeight(4 * ROW_H + 2 * self.list.frameWidth())
        self.list.setDragDropMode(QAbstractItemView.NoDragDrop)
        self.list.itemChanged.connect(lambda _i: self.changed.emit())
        v.addWidget(self.list)
        self.entry = QLineEdit(self)
        self.entry.setPlaceholderText(placeholder)
        self.entry.returnPressed.connect(self.add)
        v.addWidget(self.entry)
        row = QWidget(self)
        f = Flow(row, gap=4)
        for word, tip, slot in (("Add", "Add the line typed above to the end.", self.add),
                                ("Remove", "Take the line picked off.", self.remove),
                                ("Up", "Move the line picked up one.", lambda: self.move(-1)),
                                ("Down", "Move the line picked down one.", lambda: self.move(1))):
            b = QPushButton(word, row)
            b.setToolTip(tip)
            b.clicked.connect(slot)
            f.addWidget(b)
        v.addWidget(row)

    def lines(self):
        return [self.list.item(i).text() for i in range(self.list.count())]

    def set_lines(self, lines):
        self.list.blockSignals(True)
        self.list.clear()
        for t in lines:
            it = QListWidgetItem(t)
            it.setFlags(it.flags() | Qt.ItemIsEditable)
            self.list.addItem(it)
        self.list.blockSignals(False)

    def add(self):
        text = self.entry.text().strip()
        if not text:
            return False
        self.list.blockSignals(True)
        it = QListWidgetItem(text)
        it.setFlags(it.flags() | Qt.ItemIsEditable)
        self.list.addItem(it)
        self.list.blockSignals(False)
        self.entry.clear()
        self.changed.emit()
        return True

    def remove(self):
        r = self.list.currentRow()
        if r < 0:
            return False
        self.list.takeItem(r)
        self.changed.emit()
        return True

    def move(self, step):
        r, to = self.list.currentRow(), self.list.currentRow() + step
        if r < 0 or not 0 <= to < self.list.count():
            return False
        self.list.blockSignals(True)
        it = self.list.takeItem(r)
        self.list.insertItem(to, it)
        self.list.setCurrentRow(to)
        self.list.blockSignals(False)
        self.changed.emit()
        return True



class StepCard(Card):
    """One step of the quest, in the player's words: its number, its words with "checked first" beside them as a
    small rounded mark where the game asks it first, the line the NPC says there and what else happens. A click
    picks it. As wide as the cards beside it (`Share`, `Chain`), at least `STEP_MIN`."""
    picked = Signal(str)

    def __init__(self, key, parent=None):
        super().__init__("questStep", 4, parent)
        self.key = key
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumWidth(STEP_MIN)
        v = QVBoxLayout(self)
        v.setContentsMargins(6, 4, 6, 6)
        v.setSpacing(2)
        top = QHBoxLayout()
        top.setSpacing(4)
        self.number = _small(QLabel("", self), bold=True)
        self.number.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.title = _label("", self)
        f1 = QFont(self.title.font())
        f1.setBold(True)
        self.title.setFont(f1)
        self.first = _small(QLabel(CHECKED_FIRST, self))
        self.first.setObjectName("questFirst")
        self.first.setStyleSheet("QLabel#questFirst { border: 1px solid palette(mid); border-radius: 8px; "
                                 "padding: 0px 6px; }")
        self.first.setToolTip("The game asks this one first, before the steps beside it.")
        top.addWidget(self.number, 0, Qt.AlignTop)
        top.addWidget(self.title, 1)
        top.addWidget(self.first, 0, Qt.AlignTop)
        self.top = top
        v.addLayout(top)
        self.says = _label("", self)
        fi = QFont(self.says.font())
        fi.setItalic(True)
        self.says.setFont(fi)
        v.addWidget(self.says)
        self.then = _small(_label("", self))
        v.addWidget(self.then)

    def show_step(self, number, title, says, then, first):
        self.number.setText(str(number))
        self.title.setText(title)
        self.first.setVisible(first)
        self.says.setText(says or SAYS_NOTHING)
        self.then.setText(then)
        self.updateGeometry()
        self.setToolTip(f"{number} \u00b7 {title}: {says or SAYS_NOTHING} {then}")

    def sizeHint(self):
        """As tall as its words need at its least width (a `Share` asks `heightForWidth` of the width it gives)."""
        return QSize(STEP_MIN, self.layout().totalHeightForWidth(STEP_MIN))

    def minimumSizeHint(self):
        return QSize(STEP_MIN, 0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self.layout().totalHeightForWidth(width)

    def set_picked(self, on):
        if self.is_picked is bool(on):
            return
        self.is_picked = bool(on)
        self.restyle()

    def click(self):
        self.picked.emit(self.key)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.click()
            e.accept()
            return
        super().mousePressEvent(e)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            self.click()
            return
        super().keyPressEvent(e)


class Fold(QWidget):
    """A heading folded until wanted: "▸ <words>: <its value in a word>", and its body under the row of
    headings while open (`body`)."""

    def __init__(self, words, parent=None):
        super().__init__(parent)
        self.words, self.value = words, ""
        self.head = QPushButton("", self)
        self.head.setCheckable(True)
        self.head.setFlat(True)
        self.head.toggled.connect(self._toggled)
        self.body = QWidget(parent)
        self.body.hide()                   # comes with its layout once open (it has its parent already)
        QVBoxLayout(self.body).setContentsMargins(0, 0, 0, 0)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(self.head)
        self.set_value("")

    def set_value(self, value):
        self.value = value
        self.head.setText(("\u25be " if self.head.isChecked() else "\u25b8 ") + self.words
                          + (f": {value}" if value else ""))
        self.head.setToolTip(("Fold " if self.head.isChecked() else "Open ") + f"\"{self.words}\"")

    def _toggled(self, on):
        self.body.setVisible(on)
        self.set_value(self.value)

    def open(self, on=True):
        self.head.setChecked(on)


class QuestForm(QWidget):
    """The quest on one page (module docstring)."""
    changed = Signal()
    choose = Signal(str)          # "item", "reward" or "no reward": the page opens the search window
    timer = Signal(bool)          # "The item carries a pick-up timer" ticked or not
    widen = Signal(str, str, object)   # "+ line"... in the editor: (its field, the group, the button)
    act = Signal(str, object, object)  # a card's button: ("open"|"remove", a box's key) or ("add"|"new", what) or
    #                                    ("change", None); the button pressed, for where a window opens

    def __init__(self, parent=None):
        super().__init__(parent)
        self.filling = False
        self.kind = D.BRING
        self.mode = "simple"               # "simple", "lists" (a quest read wide) or "none" (not in the format)
        self.step = None                   # the step picked: a key of STEPS[kind]
        self.names_now = {}                # {WCID: name}, as last shown
        self.npc_name = ""
        self.finisher_key, self.finisher_name = None, ""   # the NPC that finishes the quest, as the page shows it
        self._cards_seen = None
        self._quest_now, self._item = None, 0
        self.lacking = []                  # what a quest started empty still needs, the page's (`QuestPage.lacking`)
        v = QVBoxLayout(self)
        v.setSpacing(6)
        v.setContentsMargins(4, 4, 4, 4)
        self.lay = v

        self._build_head()                 # row 1
        v.addWidget(self.head_row)
        v.addWidget(self.again_row)
        self.quest_name_said = _label("", self)
        v.addWidget(self.quest_name_said)
        self._build_level()                # under row 1 while "Needs level" is on
        v.addWidget(self.level_row)
        self._build_click()                # the click lines' editor: step 1 of a Bring, else a folded heading
        self._build_cards()                # row 2
        v.addWidget(self.cards_row)
        self.bar_slot = QVBoxLayout()      # row 3: the page puts its row here
        self.bar_slot.setContentsMargins(0, 0, 0, 0)
        v.addLayout(self.bar_slot)
        for card in (self.bring_form, self.kill_form, self.boss_form, self.reward_card):
            card.has_any = False
        self._build_steps()                # rows 4 and 5
        v.addWidget(self.quest_box)
        self.parts = R.QuestParts(self, kill_words=lambda counter, kind: BOSS_LINE if kind == NP.BOSS
                                  else CREATURES_LINE)
        self.parts.changed.connect(self._edited)
        self.parts.hide()
        self.why_lists = _label("", self)          # said when "+ line" changed the layout (`widened`)
        self.why_lists.hide()
        v.addWidget(self.why_lists)
        v.addWidget(self.parts)
        self.odd_slot = QVBoxLayout()      # a quest not in the format: the page's two lines and two ways go here
        self.odd_slot.setContentsMargins(0, 0, 0, 0)
        v.addLayout(self.odd_slot)
        self._build_folds()                # row 6
        v.addWidget(self.folds)
        self.quest_missing = _label("", self)
        self.quest_missing.setStyleSheet("color: #b05000;")
        v.addWidget(self.quest_missing)
        self.said = _label("", self)       # row 7: "What it writes: ..."
        v.addWidget(self.said)
        v.addStretch(1)
        self._show_kind()

    # ---- building ------------------------------------------------------------------
    def _build_head(self):
        row = self.head_row = QWidget(self)
        f = Flow(row, gap=4)
        f.addWidget(QLabel("Quest name", row))
        self.quest_name = QLineEdit(row)
        self.quest_name.setPlaceholderText("One word, e.g. FindTheCrystal")
        self.quest_name.setToolTip("What the server remembers each player by. Spaces and marks are taken out "
                                   "and each word starts with a capital.")
        self.quest_name.setMinimumWidth(120)
        self.quest_name.textChanged.connect(self._edited)
        f.addWidget(self.quest_name)
        self.kind_group = QButtonGroup(row)
        self.kind_btns = {}
        for key, word in KINDS:
            btn = QPushButton(word, row)
            btn.setCheckable(True)
            btn.setToolTip(KIND_HELP[key])
            btn.clicked.connect(lambda _c=False, k=key: self.set_kind(k))
            self.kind_group.addButton(btn)
            self.kind_btns[key] = btn
            f.addWidget(btn)
        self.kind_btns[D.BRING].setChecked(True)
        again = self.again_row = QWidget(self)      # a line of its own: the label and Never,
        ag = Flow(again, gap=4)            # After and the hours it takes, then Every time; narrow, it wraps between them
        head = QWidget(again)
        hl = QHBoxLayout(head)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(4)
        self.again_label = QLabel("Can be done again:", head)
        hl.addWidget(self.again_label)
        self.again_group = QButtonGroup(row)
        self.again_never = QPushButton("Never", head)
        self.again_after = QPushButton("After", head)
        after = QWidget(again)
        al = QHBoxLayout(after)
        al.setContentsMargins(0, 0, 0, 0)
        al.setSpacing(4)
        for btn, lay in ((self.again_never, hl), (self.again_after, al)):
            btn.setCheckable(True)
            btn.clicked.connect(self._edited)
            self.again_group.addButton(btn)
            lay.addWidget(btn)
        ag.addWidget(head)
        ag.addWidget(after)
        self.again_never.setChecked(True)
        self.again_hours = QSpinBox(after)
        self.again_hours.setRange(1, 8760)
        self.again_hours.setValue(20)
        self.again_hours.setSuffix(" hours")
        self.again_hours.valueChanged.connect(self._edited)
        al.addWidget(self.again_hours)
        self.again_every = QPushButton(EVERY_WORDS, again)       # Bring me an item only (`_show_kind`)
        self.again_every.setCheckable(True)
        self.again_every.setToolTip(EVERY_TIP)
        self.again_every.clicked.connect(self._edited)
        self.again_group.addButton(self.again_every)
        ag.addWidget(self.again_every)
        for w in (self.again_after, self.again_hours):
            w.setToolTip(R.AGAIN_HOURS_LINE + " " + R.AGAIN_HOURS_TIP)

    def _build_level(self):
        """"Needs level": the switch (`level_switch`, put on row 3 by the page) and the row it shows under the name
        row - "Needs level" "at least" [N] "checked first, every click", "Below it <NPC> says" [line] "and nothing
        else happens.". Off for a new quest."""
        self.level_switch = QCheckBox(LEVEL_WORDS, self)
        self.level_switch.setToolTip(LEVEL_TIP)
        self.level_switch.toggled.connect(self._level_toggled)
        row = self.level_row = QWidget(self)
        f = Flow(row, gap=4)
        head = QLabel(f"<b>{LEVEL_WORDS}</b>", row)
        f.addWidget(head)
        f.addWidget(QLabel(AT_LEAST, row))
        self.level_spin = QSpinBox(row)
        self.level_spin.setRange(0, 2147483647)     # 0 shows the refusal; no top: ACE reads none (docstring)
        self.level_spin.setValue(LEVEL_START)
        self.level_spin.setMaximumWidth(90)
        self.level_spin.setToolTip(LEVEL_TIP)
        self.level_spin.valueChanged.connect(self._edited)
        f.addWidget(self.level_spin)
        self.level_first = _small(QLabel(LEVEL_FIRST_CLICK, row))
        self.level_first.setObjectName("questFirst")
        self.level_first.setStyleSheet("QLabel#questFirst { border: 1px solid palette(mid); border-radius: 8px; "
                                       "padding: 0px 6px; }")
        f.addWidget(self.level_first)
        self.level_who = QLabel("", row)
        f.addWidget(self.level_who)
        self.level_line = QLineEdit(row)
        self.level_line.setPlaceholderText("What the NPC says to the player")
        self.level_line.setMinimumWidth(160)
        self.level_line.textChanged.connect(self._edited)
        f.add_filling(self.level_line)
        f.addWidget(QLabel(NOTHING_ELSE_LOW, row))
        row.hide()

    def _level_toggled(self, on):
        self._show_level()
        self._edited()

    def _show_level(self):
        """The level row and the switch as the mode allows: shown while on for a quest on the single fields; the
        switch greyed with why for a quest in lists or not in the format."""
        simple = self.mode == "simple"
        self.level_switch.setEnabled(simple)
        every = self._every_on()
        tip = LEVEL_TIP + (LEVEL_EVERY_TIP if every else LEVEL_BRING_TIP if self.kind == D.BRING else "")
        self.level_switch.setToolTip(tip if simple else LEVEL_LISTS_TIP if self.mode == "lists" else LEVEL_NONE_TIP)
        self.level_row.setVisible(simple and self.level_switch.isChecked())
        self.level_first.setText(LEVEL_FIRST_CLICK if every else LEVEL_FIRST.get(self.kind, LEVEL_FIRST_CLICK))
        self.level_who.setText(f"Below it {self.npc_name or 'the NPC'} says")
        self.level_line.setToolTip(tip)

    def _card(self, title, tip=""):
        """A role's card: on the theme's own surface like the step cards beside it (its line the theme's, no fill
        of its own), its small heading the theme's dimmed text over the weenie's name."""
        card = Card("roleCard", 6, self)
        card.setMinimumWidth(150)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(8, 6, 8, 8)
        lay.setSpacing(3)
        head = _small(Dim(title, card, card.raised))
        if tip:
            head.setToolTip(tip)
        lay.addWidget(head)
        card.head = head
        return card

    def _buttons(self, parent, *made):
        """A row of buttons in a card: (words, tip, slot) each; the buttons in order."""
        row = QWidget(parent)
        f = Flow(row, gap=4)
        out = []
        for words, tip, slot in made:
            b = QPushButton(words, row)
            b.setToolTip(tip)
            b.clicked.connect(lambda _c=False, s=slot, b_=b: s(b_))
            f.addWidget(b)
            out.append(b)
        parent.layout().addWidget(row)
        return out

    def _count(self, parent, words, low, high, value, tip=""):
        row = QWidget(parent)
        f = Flow(row, gap=4)
        f.addWidget(QLabel(words, row))
        s = QSpinBox(row)
        s.setRange(low, high)
        s.setValue(value)
        if tip:
            s.setToolTip(tip)
        s.valueChanged.connect(self._edited)
        f.addWidget(s)
        parent.layout().addWidget(row)
        return s

    def _list_box(self, parent):
        box = QWidget(parent)
        QVBoxLayout(box).setContentsMargins(0, 0, 0, 0)
        box.layout().setSpacing(1)
        parent.layout().addWidget(box)
        return box

    def _build_cards(self):
        row = self.cards_row = QWidget(self)
        f = Share(row, gap=6)

        card = self.npc_card = self._card(NPC_HEAD)
        self.npc_said = _label(NO_NPC, card)
        card.layout().addWidget(self.npc_said)
        self.npc_key = None
        self.npc_open, self.npc_change, self.npc_new = self._buttons(
            card, ("Open weenie", OPEN_TIP, lambda b: self.act.emit("open", self.npc_key, b)),
            (CHANGE, CHANGE_TIP, lambda b: self.act.emit("change", None, b)),
            (NEW_NPC, NEW_NPC_TIP, lambda b: self.act.emit("new", "npc", b)))
        self.finisher_add, = self._buttons(card, (FIN_ADD, FIN_ADD_TIP, lambda b: self.act.emit("add", "finisher", b)))
        f.addWidget(card)

        card = self.finisher_card = self._card(FIN_HEAD)          # "A second NPC": shown while one finishes it
        self.finisher_said = _label(NO_NPC, card)
        card.layout().addWidget(self.finisher_said)
        self.finisher_open, self.finisher_change, self.finisher_new, self.finisher_off = self._buttons(
            card, ("Open weenie", OPEN_TIP, lambda b: self.act.emit("open", self.finisher_key, b)),
            ("Change…", FIN_CHANGE_TIP, lambda b: self.act.emit("add", "finisher", b)),
            (NEW_NPC, FIN_NEW_TIP, lambda b: self.act.emit("new", "finisher", b)),
            (FIN_OFF, FIN_OFF_TIP, lambda b: self.act.emit("remove", self.finisher_key, b)))
        card.hide()
        f.addWidget(card)

        card = self.bring_form = self._card(ITEM_HEAD, R.OTHER_ITEM)
        self.bring_said = _label(NO_ITEM, card)
        card.layout().addWidget(self.bring_said)
        self.bring_count = self._count(card, COUNT_WORDS, 1, 1000, 1, "How many the player must have; all are "
                                       "taken together.")
        self.one_at_a_time = _label(f"{COUNT_WORDS}: {ONE_AT_A_TIME}", card)    # in its place with "Every time"
        self.one_at_a_time.setToolTip(ONE_TIP)
        self.one_at_a_time.hide()
        card.layout().addWidget(self.one_at_a_time)
        self.bring_choose, self.bring_new = self._buttons(
            card, ("Choose…", "Find the item by name or WCID, in the project and Base ACE.",
                   lambda b: self.choose.emit("item")),
            (NEW_WORDS, NEW_TIPS["item"], lambda b: self.act.emit("new", "item", b)))
        line = QFrame(card)                  # one pixel, the card's own line, not a sunken rule
        line.setObjectName("roleLine")
        line.setFixedHeight(1)
        card.divider = self.divider = line
        card.restyle()
        card.layout().addWidget(line)
        card.layout().addWidget(_small(QLabel(DROPPED_HEAD, card), bold=True))
        self.droppers_box = self._list_box(card)
        self.droppers_none = _label(NO_CREATURE, card)
        card.layout().addWidget(self.droppers_none)
        self.dropper_choose, self.dropper_new = self._buttons(
            card, ("Choose…", "Find a creature that drops the item on its death, by name or WCID.",
                   lambda b: self.act.emit("add", "dropper", b)),
            (NEW_WORDS, NEW_TIPS["dropper"], lambda b: self.act.emit("new", "dropper", b)))
        self.timer_tick = QCheckBox("The item carries a pick-up timer", card)
        self.timer_tick.toggled.connect(self._timer)       # its tooltip is _show_kind's, set at the end of __init__
        card.layout().addWidget(self.timer_tick)
        self.copy_line = _label(COPY_LINE, card)
        self.copy_line.setVisible(False)              # shown with the tick: it has its parent already
        self.timer_tick.toggled.connect(self.copy_line.setVisible)
        card.layout().addWidget(self.copy_line)
        f.addWidget(card)

        card = self.kill_form = self._card(KILL_HEAD)
        self.kill_box = self._list_box(card)
        self.kill_none = _label(NO_CREATURE, card)
        card.layout().addWidget(self.kill_none)
        self.kill_count = self._count(card, KILLS_WORDS, 1, 100000, 10, "How many kills of these creatures, "
                                      "together, the player needs.")
        self.kill_add, self.kill_new = self._buttons(
            card, ("+ creature", "Add a creature that counts as a kill, by name or WCID.",
                   lambda b: self.act.emit("add", "creature", b)),
            (NEW_WORDS, NEW_TIPS["creature"], lambda b: self.act.emit("new", "creature", b)))
        f.addWidget(card)

        card = self.boss_form = self._card(BOSS_HEAD)
        self.boss_box = self._list_box(card)
        self.boss_none = _label(NO_CREATURE, card)
        card.layout().addWidget(self.boss_none)
        self.boss_add, self.boss_new = self._buttons(
            card, ("Choose…", "Add a boss whose death marks its killer, by name or WCID.",
                   lambda b: self.act.emit("add", "creature", b)),
            (NEW_WORDS, NEW_TIPS["creature"], lambda b: self.act.emit("new", "creature", b)))
        f.addWidget(card)

        card = self.reward_card = self._card(REWARD_HEAD)
        self.reward_said = _label(NO_REWARD, card)
        card.layout().addWidget(self.reward_said)
        self.reward_count = self._count(card, HOW_MANY, 1, 1000, 1)
        self.reward_choose, self.reward_new, self.reward_clear = self._buttons(
            card, ("Choose…", "Find the reward item by name or WCID, in the project and Base ACE.",
                   lambda b: self.choose.emit("reward")),
            (NEW_WORDS, NEW_TIPS["reward"], lambda b: self.act.emit("new", "reward", b)),
            ("No item", "Give no item.", lambda b: self.choose.emit("no reward")))
        f.addWidget(card)
        for card in (self.npc_card, self.finisher_card, self.bring_form, self.kill_form, self.boss_form,
                     self.reward_card):
            card.layout().addStretch(1)         # a card as tall as its row keeps its words at the top

    def _build_click(self):
        """Says to the player who clicks it: the lines, their order, turning and a gesture."""
        box = self.click_box = QWidget(self)
        box.hide()                         # comes with whichever layout takes it (`_place_click`)
        b = QVBoxLayout(box)
        b.setContentsMargins(0, 0, 0, 0)
        b.addWidget(_label("Only that player sees it.", box))
        self.click_lines = LinesEdit("Type a line, then press Enter", box)
        self.click_lines.changed.connect(self._edited)
        b.addWidget(self.click_lines)
        row = QWidget(box)
        f = Flow(row, gap=4)
        self.order_group = QButtonGroup(box)
        self.in_order = QPushButton("One after another", row)
        self.in_order.setToolTip("Every line, in order, each click.")
        self.at_random = QPushButton("At random", row)
        self.at_random.setToolTip("One line each click, picked at random, each as often as the others.")
        for btn in (self.in_order, self.at_random):
            btn.setCheckable(True)
            btn.clicked.connect(self._edited)
            self.order_group.addButton(btn)
            f.addWidget(btn)
        self.in_order.setChecked(True)
        b.addWidget(row)
        row = QWidget(box)
        f = Flow(row, gap=4)
        self.turns = QCheckBox("Turns to the player", row)
        self.turns.setChecked(True)
        self.turns.toggled.connect(self._edited)
        f.addWidget(self.turns)
        f.addWidget(QLabel("Gesture", row))
        self.gesture = narrow(QComboBox(row), 8)
        for word, motion in D.GESTURES:
            self.gesture.addItem(word, motion)
        self.gesture.setToolTip("A motion it makes before speaking.")
        self.gesture.currentIndexChanged.connect(self._edited)
        f.addWidget(self.gesture)
        b.addWidget(row)
        self.click_note = _label("", box)
        b.addWidget(self.click_note)

    def _line(self, parent, tip=""):
        e = QLineEdit(parent)
        e.setToolTip(tip or R.SAYS_TIP)
        e.setPlaceholderText(R.SAYS)
        e.textChanged.connect(self._edited)
        e.hide()                           # shown when its step is picked
        parent.layout().addWidget(e)
        return e

    def _build_steps(self):
        box = self.quest_box = QWidget(self)
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(4)
        self.cards = {}                    # kind -> {key: StepCard}
        self.kind_steps = {}               # kind -> the widget holding its cards
        self.group_lines = {}              # (kind, key) -> the group's line
        for kind, steps in STEPS.items():
            holder = QWidget(box)
            self.cards[kind] = {}
            at = next((i for i, st in enumerate(steps) if (kind, st[0]) in GROUPS_BEFORE), None)
            if at is None:                       # the cards share the row's width equally
                f = Share(holder, gap=6)
                home = holder
            else:                                # the first step, "\u203a", the group with its sentence (`Chain`)
                group = QFrame(holder)
                group.setObjectName("stepGroup")
                group.setStyleSheet("QFrame#stepGroup { border: 1px dashed palette(mid); border-radius: 6px; }"
                                    " QFrame#stepGroup QLabel { border: none; }")
                gv = QVBoxLayout(group)
                gv.setContentsMargins(Chain.PAD, Chain.PAD, Chain.PAD, Chain.PAD)
                gv.setSpacing(Chain.TOP)
                group.label = _small(_label("", group))
                gv.addWidget(group.label)
                self.group_lines[(kind, steps[at][0])] = group.label
                home = QWidget(group)
                group.share = f = Share(home, gap=6)
                gv.addWidget(home)
            for i, (key, _title, _head, _first) in enumerate(steps):
                alone = at is not None and i < at
                card = StepCard(key, holder if alone or at is None else home)
                card.picked.connect(self.pick_step)
                if not alone:
                    f.addWidget(card)
                self.cards[kind][key] = card
            if at is not None:
                arrow = QLabel("\u203a", holder)
                arrow.setAlignment(Qt.AlignCenter)
                arrow.setStyleSheet("font-size: 20px;")
                Chain(holder, self.cards[kind][steps[0][0]], arrow, group)
            holder.hide()
            v.addWidget(holder)
            self.kind_steps[kind] = holder

        ed = self.editor = QFrame(box)
        ed.setFrameShape(QFrame.StyledPanel)
        ev = QVBoxLayout(ed)
        ev.setContentsMargins(8, 6, 8, 8)
        ev.setSpacing(4)
        self.editor_head = _label("", ed)
        fb = QFont(self.editor_head.font())
        fb.setBold(True)
        self.editor_head.setFont(fb)
        ev.addWidget(self.editor_head)
        # "The NPC says", the line box and "+ line" on one row, the box taking the width (`Ends`)
        row = QWidget(ed)
        says_label = QLabel(SAYS_WORDS, row)
        says = self.says_box = QWidget(row)
        QVBoxLayout(says).setContentsMargins(0, 0, 0, 0)
        self.add_line_btn = QPushButton(R.GROUP_WORDS["line"], row)
        self.add_line_btn.setToolTip(R.GROUP_TIPS["line"] + " Its replies then become lists you can add to.")
        self.add_line_btn.clicked.connect(lambda _c=False: self._widen("line", self.add_line_btn))
        then_label = QLabel(f"<b>{THEN_WORDS}</b>", ed)
        self.then_label = then_label
        lead = lambda: max(says_label.sizeHint().width(), then_label.sizeHint().width())      # noqa: E731
        Ends(row, says_label, says, (self.add_line_btn,), lead)
        ev.addWidget(row)
        self.took_line = self._line(says)
        self.too_few_line = self._line(says)
        self.first_line = self._line(says)
        self.start_line = self._line(says)
        self.not_yet_line = self._line(says)
        self.done_line = self._line(says)
        self.boss_start_line = self._line(says)
        self.boss_done_line = self._line(says)
        self.again_line = self._line(says)
        self.go_see_line = self._line(says)
        self.go_see_line.setPlaceholderText(GO_SEE_HOLDER)
        self.not_used = _label("", ed)
        ev.addWidget(self.not_used)
        row = QWidget(ed)
        self.then_words = _label("", row)
        self.add_reward_btn = QPushButton(R.GROUP_WORDS["reward"], row)
        self.add_reward_btn.setToolTip(R.GROUP_TIPS["reward"] + " Its replies then become lists you can add to.")
        self.add_reward_btn.clicked.connect(lambda _c=False: self._widen("reward", self.add_reward_btn))
        self.add_other_btn = QPushButton(OTHER_WORDS, row)
        self.add_other_btn.setToolTip(R.GROUP_TIPS["other"] + " Its replies then become lists you can add to.")
        self.add_other_btn.clicked.connect(lambda _c=False: self._widen("other", self.add_other_btn))
        then_label.setParent(row)
        Ends(row, then_label, self.then_words, (self.add_reward_btn, self.add_other_btn), lead)
        ev.addWidget(row)
        ev.addWidget(_small(_label(HINT, ed)))
        v.addWidget(ed)

    def _build_folds(self):
        box = self.folds = QWidget(self)
        v = QVBoxLayout(box)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(2)
        heads = QWidget(box)
        f = Flow(heads, gap=8)
        v.addWidget(heads)
        self.click_fold = Fold(CLICK_FOLD, box)
        self.xp_fold = Fold(XP_FOLD, box)
        self.aloud_fold = Fold(ALOUD_FOLD, box)
        for fold in (self.click_fold, self.xp_fold, self.aloud_fold):
            f.addWidget(fold)
            v.addWidget(fold.body)
        self.reward_xp = R.XpReward(self.xp_fold.body)      # the only place XP is set
        self.reward_xp.changed.connect(self._edited)
        self.xp_fold.body.layout().addWidget(self.reward_xp)
        row = QWidget(self.xp_fold.body)
        f = Flow(row, gap=4)
        f.addWidget(QLabel("Luminance", row))
        self.lum_box = QLineEdit(row)
        self.lum_box.setValidator(QRegularExpressionValidator(QRegularExpression(r"\d{0,18}"), self.lum_box))
        self.lum_box.setPlaceholderText("0 = none")
        self.lum_box.setMaximumWidth(140)
        self.lum_box.setToolTip(LUM_TIP)
        self.lum_box.textEdited.connect(self._edited)
        f.addWidget(self.lum_box)
        self.xp_fold.body.layout().addWidget(row)
        self.lum_line = _small(_label(LUM_LINE, self.xp_fold.body))
        self.lum_line.setToolTip(LUM_TIP)
        self.xp_fold.body.layout().addWidget(self.lum_line)

        body = self.aloud_fold.body
        self.aloud_box = body
        b = body.layout()
        self.aloud_on = QCheckBox("Turn on", body)
        self.aloud_on.setToolTip("Tick to have it speak now and then to every player near it, without being "
                                 "clicked.")
        self.aloud_on.toggled.connect(self._edited)
        b.addWidget(self.aloud_on)
        b.addWidget(_label("Every player close by sees it, as speech. " + HINT, body))
        self.aloud_lines = LinesEdit("Type a line, then press Enter", body)
        self.aloud_lines.changed.connect(self._edited)
        b.addWidget(self.aloud_lines)
        row = QWidget(body)
        f = Flow(row, gap=4)
        f.addWidget(QLabel("About every", row))
        self.aloud_every = QSpinBox(row)
        self.aloud_every.setRange(5, 86400)
        self.aloud_every.setValue(60)
        self.aloud_every.setSuffix(" seconds")
        self.aloud_every.setToolTip("On average: each line is picked at random, so it is never exact.")
        self.aloud_every.valueChanged.connect(self._edited)
        f.addWidget(self.aloud_every)
        b.addWidget(row)

    # ---- in and out ---------------------------------------------------------------
    def set_kind(self, kind):
        self.kind = kind
        self.kind_btns[kind].setChecked(True)
        if kind != D.BRING and self.again_every.isChecked():
            self.again_never.setChecked(True)        # "Every time" is a Bring me an item's alone
        self.step = REWARD_STEP.get(kind)
        self._show_kind()
        self._edited()

    def _timer(self, on):
        if not self.filling:
            self.timer.emit(bool(on))

    def _edited(self, *_a):
        if not self.filling:
            self.changed.emit()

    def _widen(self, group, button):
        reply = self._reply()
        if reply:
            self.widen.emit(reply, group, button)

    def fill(self, does, names=None, item_timer=False, base_quests=()):
        """Put a description in (no `changed`). `names` {WCID: name} for the item and
        reward lines; `base_quests` Base ACE's quest names, folded, for the clash line."""
        names = names or {}
        if self._lists(does, names, base_quests):
            return self.show_words(does, names, base_quests)
        self.filling = True
        try:
            d, q = does, does["quest"]
            self.click_lines.set_lines(d["click"]["lines"])
            (self.at_random if d["click"].get("random") else self.in_order).setChecked(True)
            self.turns.setChecked(bool(d["click"].get("turn", True)))
            at = self.gesture.findData(int(d["click"].get("gesture") or 0))
            self.gesture.setCurrentIndex(max(at, 0))
            self.aloud_on.setChecked(bool(d["aloud"].get("on")))
            self.aloud_lines.set_lines(d["aloud"].get("lines") or [])
            self.aloud_every.setValue(int(d["aloud"].get("every") or 60))
            self.kind = q.get("kind") or D.BRING
            self.kind_btns.get(self.kind, self.kind_btns[D.BRING]).setChecked(True)
            if self.quest_name.text() != q.get("name", ""):
                self.quest_name.setText(q.get("name", ""))
            hours = int(q.get("hours") or 0)
            (self.again_every if D.every_of(q) else self.again_after if hours > 0 else self.again_never).setChecked(True)
            if hours > 0:
                self.again_hours.setValue(hours)
            self.bring_count.setValue(max(1, int(q.get("count") or 1)))
            self.timer_tick.setChecked(bool(item_timer))
            for e, k in ((self.took_line, "took"), (self.too_few_line, "too_few"), (self.first_line, "first"),
                         (self.not_yet_line, "not_yet"), (self.again_line, "again"), (self.go_see_line, "go_see")):
                if e.text() != (q.get(k) or ""):
                    e.setText(q.get(k) or "")
            for e, k in ((self.start_line, "start"), (self.done_line, "done"),
                         (self.boss_start_line, "start"), (self.boss_done_line, "done")):
                if e.text() != (q.get(k) or ""):
                    e.setText(q.get(k) or "")
            self.kill_count.setValue(max(1, int(q.get("kills") or 1)))
            self.reward_count.setValue(max(1, int(q.get("reward_count") or 1)))
            self.reward_xp.set_values(q)
            want = str(int(q.get("luminance") or 0)) if int(q.get("luminance") or 0) else ""
            if self.lum_box.text() != want:
                self.lum_box.setText(want)
            level = D.level_of(q)
            self.level_switch.setChecked(level is not None)
            self.level_spin.setValue(LEVEL_START if level is None else max(0, level))
            if self.level_line.text() != (q.get("below") or ""):
                self.level_line.setText(q.get("below") or "")
        finally:
            self.filling = False
        self.show_words(does, names, base_quests)

    def read_into(self, does):
        """Every box into the description `does`, in place (its quest's item, reward and
        mode are the page's). A quest as lists is edited in `parts`, not in these boxes."""
        if does.get("wide"):
            return does
        d, q = does, does["quest"]
        d["click"].update(lines=self.click_lines.lines(), random=self.at_random.isChecked(),
                          turn=self.turns.isChecked(), gesture=int(self.gesture.currentData() or 0))
        d["aloud"].update(on=self.aloud_on.isChecked(), lines=self.aloud_lines.lines(),
                          every=self.aloud_every.value())
        boss = self.kind == D.BOSS
        q.update(kind=self.kind, name=self.quest_name.text(),
                 hours=self.again_hours.value() if self.again_after.isChecked() else 0,
                 count=self.bring_count.value(), took=self.took_line.text(), too_few=self.too_few_line.text(),
                 first=self.first_line.text(), kills=self.kill_count.value(), every=self._every_on(),
                 start=(self.boss_start_line if boss else self.start_line).text(),
                 not_yet=self.not_yet_line.text(),
                 done=(self.boss_done_line if boss else self.done_line).text(), again=self.again_line.text(),
                 go_see=self.go_see_line.text(),
                 reward_count=self.reward_count.value(), **self.reward_xp.values(),
                 luminance=self._luminance())
        on = self.level_switch.isChecked()          # "Needs level": off writes what it wrote before, byte for byte
        q.update(level=self.level_spin.value() if on else None, below=self.level_line.text() if on else "")
        return does

    # ---- the steps ------------------------------------------------------------------
    def _line_of(self, key):
        """The box of a step's line: a QLineEdit, or None for the click lines."""
        boss = self.kind == D.BOSS
        return {"took": self.took_line, "too_few": self.too_few_line, "first": self.first_line,
                "start": self.boss_start_line if boss else self.start_line, "not_yet": self.not_yet_line,
                "done": self.boss_done_line if boss else self.done_line, "again": self.again_line,
                "go_see": self.go_see_line}.get(key)

    def _reply(self):
        """The picked step's reply, a field of the description ("took", "again"...), or None (the clicks)."""
        return self.step if self.step and self.step != "click" else None

    def steps_key(self):
        """The key of STEPS shown: the kind + FIN while a second NPC finishes it ("A second NPC"), else `_steps_kind`."""
        return self.kind + FIN if self.finisher_key is not None and self.kind in D.FINISHABLE else self._steps_kind()

    def _every_on(self):
        """"Every time" picked, on a Bring me an item."""
        return self.kind == D.BRING and self.again_every.isChecked()

    def _steps_kind(self):
        """STEPS' key for the quest shown: its kind, or EVERY for a Bring me an item with "Every time"."""
        return EVERY if self._every_on() else self.kind

    def start_steps(self):
        """A quest opened or started: the step that gives the reward picked."""
        self.step = REWARD_STEP.get(self._steps_kind())
        self._show_steps()

    def pick_step(self, key):
        """A step's card clicked: its editor under the steps."""
        if key not in {k for k, *_r in STEPS.get(self.steps_key(), ())}:
            return False
        self.step = key
        self._show_steps()
        line = self._line_of(key)
        if line is not None and line.isEnabled():
            line.setFocus()
        return True

    def _words(self, text):
        n = self.kill_count.value()
        item = self.names_now.get(self._item, "") or (f"WCID {self._item}" if self._item else "the item")
        return text.format(npc=self.npc_name or "the NPC", item=item, n=n,
                           fin=self.finisher_name or "the NPC that finishes it")

    def _then(self, key):
        """What else happens at a step, besides the line: [phrases], or a "Not used: ..." line."""
        k = self.kind
        reward = D._reward_words(self._quest_now, self.names_now) if self._quest_now else ""
        gives = [f"gives {reward}"] if reward else []
        if self.steps_key() == k + FIN:            # a second NPC finishes it (`npcaction._start`, `_finish`)
            if key == "start":
                return (["starts the count at 0"] if k == D.KILL else []) + ["marks it started, every click until it "
                                                                              "is done"]
            if key == "done":
                return gives + ["marks the quest done"] + (["clears the count"] if k == D.KILL else
                                                           ["clears the boss mark"] if k == D.BOSS else []) \
                    + ["clears the start"]
            if key == "not_yet" and k == D.KILL:
                return [f"{self.npc_name or 'the NPC'} says it too, once started"]
        if k == D.BRING and self._every_on():
            item = self.names_now.get(self._item, "") or (f"WCID {self._item}" if self._item else "the item")
            if key == "took":
                return [f"takes 1 {item}"] + gives + ["no timer, no limit"]
            if key == "click" and self.level_switch.isChecked():
                return [f"a player of level {self.level_spin.value()} or more is marked, so they can pick up "
                        f"{item}; below it the NPC says the level's line"]
            return []
        if k == D.BRING:
            if key == "took":
                n = self.bring_count.value()
                item = self.names_now.get(self._item, "") or (f"WCID {self._item}" if self._item else "the item")
                return [f"takes {n} {item}"] + gives + ["marks the quest done"]
            if key == "too_few":
                return NOT_USED_COUNT if self.bring_count.value() <= 1 else ["the item is not taken"]
            if key == "again":
                return ["the item is not taken"]
            return []
        if key == "first" or (key == "done" and k in (D.KILL, D.BOSS)):
            return gives + ["marks the quest done"] + (["clears the count"] if k == D.KILL else
                                                        ["clears the boss mark"] if k == D.BOSS else [])
        if key == "start" and k == D.KILL:
            return ["starts the count at 0"]
        if key == "not_yet" and self.kill_count.value() <= 1:
            return NOT_USED_KILLS
        return []

    def _show_steps(self):
        kind = self.steps_key()
        steps = STEPS.get(kind, ())
        keys = [k for k, *_r in steps]
        if self.step not in keys:                  # a second NPC's steps have no "first": the done step there
            self.step = REWARD_STEP.get(kind)
        for k, holder in self.kind_steps.items():
            holder.setVisible(k == kind)
        for (gk, key), lab in self.group_lines.items():
            if gk == kind:
                lab.setText(self._words(GROUPS_BEFORE[(gk, key)]))
        picked = None
        for i, (key, title, head, first) in enumerate(steps, 1):
            card = self.cards[kind][key]
            then = self._then(key)
            if key == "click":
                lines = self.click_lines.lines()
                says = lines[0] + (f" (and {len(lines) - 1} more)" if len(lines) > 1 else "") if lines else ""
            else:
                says = self._line_of(key).text().strip()
            card.show_step(i, self._words(title), says, then if isinstance(then, str) else _sentence(then), first)
            card.set_picked(key == self.step)
            if key == self.step:
                picked = (i, head, then)
        # the editor: the picked step's line and what else happens
        for e in (self.took_line, self.too_few_line, self.first_line, self.start_line, self.not_yet_line,
                  self.done_line, self.boss_start_line, self.boss_done_line, self.again_line, self.go_see_line):
            e.setVisible(e is self._line_of(self.step))
        self._place_click()
        if picked is None:
            return
        i, head, then = picked
        self.editor_head.setText(f"{i} \u00b7 {self._words(head)}")
        unused = isinstance(then, str)
        self.not_used.setText(then if unused else "")
        self.not_used.setVisible(unused)
        line = self._line_of(self.step)
        if line is not None:
            line.setEnabled(not unused)
        joined = " \u00b7 ".join(then) if not unused and then else ""
        self.then_words.setText(joined[:1].upper() + joined[1:] if joined else
                                ("Nothing else." if not unused else ""))
        reply = self._reply() is not None and not unused
        for b in (self.add_line_btn, self.add_reward_btn, self.add_other_btn):
            b.setVisible(reply)

    def _place_click(self):
        """The click lines: step 1's editor on a Bring (the click is a step of its own there), else the folded
        "Says when clicked, before anything else" (said before the quest is checked)."""
        bring = self.kind == D.BRING
        home = self.says_box if bring else self.click_fold.body
        if self.click_box.parentWidget() is not home:
            home.layout().addWidget(self.click_box)
        self.click_box.setVisible(not bring or self.step == "click")
        self.click_fold.setVisible(not bring)

    def _show_kind(self):
        kind = self.kind
        for k, card in ((D.BRING, self.bring_form), (D.KILL, self.kill_form), (D.BOSS, self.boss_form)):
            card.setVisible(k == kind if self.mode == "simple" else card.has_any)
        self.reward_card.setVisible(self.mode == "simple" or self.reward_card.has_any)
        self.again_hours.setEnabled(self.again_after.isChecked() and self.mode == "simple")
        # "Every time": a Bring me an item's alone; one at a time; not with the pick-up timer, either way round
        bring, every = kind == D.BRING, self._every_on()
        self.again_every.setVisible(bring)
        self.again_every.setEnabled(not self.timer_tick.isChecked() or every)
        self.again_every.setToolTip(EVERY_TIP if self.again_every.isEnabled() else EVERY_NO_TIMER_TIP)
        self.bring_count.parentWidget().setVisible(not every)
        self.one_at_a_time.setVisible(every)
        simple = self.mode == "simple"
        self.timer_tick.setEnabled(simple and (not every or self.timer_tick.isChecked()))
        self.timer_tick.setToolTip(TIMER_NO_EVERY_TIP if every else TIMER_LINE + "\n" + TIMER_TIP)
        self.click_note.setText("After these lines it checks the quest." if kind != D.BRING else "")
        self.click_note.setVisible(bool(self.click_note.text()))
        for w in (self.aloud_lines, self.aloud_every.parentWidget()):
            w.setEnabled(self.aloud_on.isChecked())
        self._show_level()
        self._show_steps()

    def _luminance(self):
        """The Luminance box's amount, 0 for none."""
        t = self.lum_box.text()
        return int(t) if t.isdigit() else 0

    def _folded_words(self):
        lines = self.click_lines.lines()
        self.click_fold.set_value(f"{len(lines)} line{'s' if len(lines) != 1 else ''}" if lines else "nothing")
        x = self.reward_xp.values()
        bits = []
        if int(x.get("xp") or 0) > 0:
            bits.append(f"{int(x['xp']):,} XP")
        if float(x.get("level_xp") or 0) > 0:
            bits.append(f"{D.percent_text(x['level_xp'])}% of a level")
        lum = self._luminance()
        self.xp_fold.set_value((" and ".join(bits) or "none") + " \u00b7 Luminance: " + (f"{lum:,}" if lum else "none"))
        on = self.aloud_on.isChecked()
        n = len(self.aloud_lines.lines())
        self.aloud_fold.set_value(f"on, {n} line{'s' if n != 1 else ''}" if on else "off")

    def show_words(self, does, names=None, base_quests=()):
        """The lines worked out from the description: written as, the clash with Base
        ACE, what is missing, the steps, the folded headings' values, what it writes."""
        names = names or {}
        self.names_now = names
        if self._lists(does, names, base_quests):
            r = D.build(does, names)
            words = " ".join(t if t.endswith(".") else t + "." for t in r.said)
            self.said.setText(("What it writes: " + words) if words else "")
            self.said.setToolTip(self.said.text())
            return
        q = does["quest"]
        self._quest_now = q
        self._item = int(q.get("item") or 0)
        name = D.quest_name(q.get("name"))
        said = []
        typed = self.quest_name.text()            # the description keeps the cleaned name; say what it became
        if name and name != typed.strip():
            said.append(f"Written as {name}.")
        clash = [n for n in ([name, D.counter_name(name)] if self.kind == D.KILL else
                             [name, D.boss_flag_name(name)] if self.kind == D.BOSS else [name])
                 if n and n.casefold() in base_quests]
        if clash:
            said.append(f"Base ACE already has a quest named {clash[0]}: importing this file would replace it. "
                        "Pick another name.")
        self.quest_name_said.setText(" ".join(said))
        self.quest_name_said.setVisible(bool(said))
        self._show_kind()
        self._folded_words()
        r = D.build(does, names)
        self.quest_missing.setText(" ".join((self.lacking or r.missing)[:1]))
        self.quest_missing.setVisible(bool(self.quest_missing.text()))
        words = " ".join(t if t.endswith(".") else t + "." for t in r.said)
        self.said.setText(("What it writes: " + words) if words else "")
        self.said.setToolTip(self.said.text())

    # ---- the cards ------------------------------------------------------------------
    def show_cards(self, mode, npc=None, item=None, reward=None, creatures=(), droppers=(), bosses=(),
                   changeable=False, name="", finisher=None):
        """The role cards from the page's boxes: `mode` "simple", "lists" or "none" (not in the format, or no
        quest); `npc`, `item`, `reward` (key, name, WCID) or None; `creatures`, `droppers` and `bosses` lists of
        them; `changeable` whether Change… can give the quest another NPC; `name` the quest's, for row 1 of one
        not in the format (nothing else of row 1 is known for it)."""
        self.mode = mode
        if mode == "none":                 # rows 4 to 7 are not there for it: the page's lines and ways are
            for w in (self.quest_box, self.folds, self.parts, self.why_lists, self.quest_missing,
                      self.quest_name_said):
                w.setVisible(False)
            self._head_none(name)
        self.said.setVisible(mode != "none")
        simple, editable = mode == "simple", mode in ("simple", "lists")
        self.npc_key = npc[0] if npc else None
        self.npc_name = npc[1] if npc else ""
        none = simple and not (npc and npc[2])    # a quest started empty, no NPC chosen yet
        self.npc_said.setText(_named(npc[1], npc[2]) if npc and npc[2] else NO_NPC_YET if none else NO_NPC)
        self.npc_open.setEnabled(bool(npc and npc[2]))
        self.npc_open.setToolTip(OPEN_NONE_TIP if none else OPEN_TIP)
        self.npc_change.setText(CHOOSE if none else CHANGE)
        self.npc_change.setEnabled(bool(changeable))
        self.npc_change.setToolTip(CHOOSE_TIP if none and changeable else CHANGE_TIP if changeable else CHANGE_NO_TIP)
        self._show_finisher(mode, finisher, none)
        self.bring_said.setText(_named(item[1], item[2]) if item else NO_ITEM)
        self.reward_said.setText(_named(reward[1], reward[2]) if reward else NO_REWARD)
        self.reward_said.setToolTip(f"Reward item: {reward[1]} ({reward[2]})" if reward else NO_REWARD)
        seen = (mode, tuple(creatures), tuple(droppers), tuple(bosses))
        if seen != self._cards_seen:
            self._cards_seen = seen
            self._rows(self.droppers_box, droppers, editable)
            self._rows(self.kill_box, creatures, editable)
            self._rows(self.boss_box, bosses, editable)
        self.droppers_none.setVisible(not droppers)
        self.kill_none.setVisible(not creatures)
        self.boss_none.setVisible(not bosses)
        self.bring_form.has_any = bool(item or droppers)
        self.kill_form.has_any = bool(creatures)
        self.boss_form.has_any = bool(bosses)
        self.reward_card.has_any = bool(reward)
        # what each control changes: a quest in lists takes the boxes' weenies, not the single fields' numbers
        for w in (self.bring_choose, self.dropper_choose, self.kill_add, self.boss_add, self.reward_choose):
            w.setEnabled(editable)
        for w in (self.bring_count, self.kill_count, self.reward_count, self.timer_tick, self.reward_clear,
                  self.head_row):
            w.setEnabled(simple)
        self.head_row.setToolTip("" if simple else LISTS_HEAD_TIP if mode == "lists" else "")
        self._show_kind()

    def _show_finisher(self, mode, finisher, no_npc=False):
        """"A second NPC": the giver's "+ NPC that finishes it", lit on the simple form of a kind it is built for
        (greyed with why otherwise, and while `no_npc`, no NPC gives it yet), and the finisher's card while one
        finishes it: `finisher` (key, name, WCID)."""
        self.finisher_key = finisher[0] if finisher else None
        self.finisher_name = finisher[1] if finisher else ""
        why = FIN_NO_NPC_TIP if no_npc else "" if mode == "simple" and self.kind in D.FINISHABLE else \
            FIN_LISTS_TIP if mode == "lists" else FIN_NONE_TIP if mode != "simple" else FIN_BRING_TIP
        self.finisher_add.setEnabled(not why and not finisher)
        self.finisher_add.setToolTip(why or (FIN_ADD_TIP if not finisher else "A second NPC finishes it: Change… "
                                                                             "on its card picks another."))
        self.finisher_add.setVisible(not finisher)
        self.finisher_card.setVisible(bool(finisher))
        self.finisher_said.setText(_named(finisher[1], finisher[2]) if finisher and finisher[2] else NO_NPC)
        self.finisher_open.setEnabled(bool(finisher and finisher[2]))
        for b in (self.finisher_change, self.finisher_off):
            b.setEnabled(bool(finisher) and mode == "simple")

    def _rows(self, box, rows, editable):
        lay = box.layout()
        while lay.count():
            it = lay.takeAt(0)
            if it.widget() is not None:
                it.widget().deleteLater()
        for key, name, wcid in rows:
            row = QWidget(box)
            f = Flow(row, gap=4)
            lab = loose(QLabel(_named(name, wcid), row))
            lab.setWordWrap(True)
            f.addWidget(lab)
            x = QPushButton("\u00d7", row)
            x.setToolTip(TAKE_OFF_TIP.format(name=name or f"WCID {wcid}"))
            x.setEnabled(editable)
            x.setFixedWidth(max(24, x.fontMetrics().horizontalAdvance("\u00d7") + 14))
            x.clicked.connect(lambda _c=False, k=key, b=x: self.act.emit("remove", k, b))
            f.addWidget(x)
            row.key, row.take_off = key, x
            lay.addWidget(row)

    def card_rows(self, box):
        """The rows of a card's list (a test's and the page's): [(key, the × button)]."""
        lay = box.layout()
        out = []
        for i in range(lay.count()):
            w = lay.itemAt(i).widget()
            if w is not None and hasattr(w, "key"):
                out.append((w.key, w.take_off))
        return out

    def widened(self):
        """After "+ line", "+ reward" or "+ other" made the quest lists: one line, above
        the lists, saying why the form changed."""
        self.why_lists.setText(WHY_LISTS)
        self.why_lists.setVisible(True)

    def _lists(self, does, names, base_quests):
        """A quest as lists shown in `parts`, the steps, the editor and the folded headings hidden: True;
        a quest on the single fields: they are shown again, False."""
        wide = bool(does.get("wide"))
        if not wide:
            self.why_lists.setVisible(False)
        for w in (self.quest_box, self.folds):
            w.setVisible(not wide)
        self.parts.setVisible(wide)
        if wide:
            self.parts.fill(does, names, base_quests)
            self._head_from(does)
        return wide

    def _head_none(self, name):
        """Row 1 of a quest not in the format: its name alone, no kind or timer picked (greyed: `show_cards`)."""
        self.filling = True
        try:
            if self.quest_name.text() != (name or ""):
                self.quest_name.setText(name or "")
            for group in (self.kind_group, self.again_group):
                group.setExclusive(False)
                for b in group.buttons():
                    b.setChecked(False)
                group.setExclusive(True)
            self.level_switch.setChecked(False)
        finally:
            self.filling = False

    def _head_from(self, does):
        """Row 1 of a quest in lists, as the description has it, for reading (greyed: `show_cards`)."""
        q = does.get("quest") or {}
        self.filling = True
        try:
            k = q.get("kind")
            if k in self.kind_btns:
                self.kind_btns[k].setChecked(True)
                self.kind = k
            if self.quest_name.text() != (q.get("name") or ""):
                self.quest_name.setText(q.get("name") or "")
            hours = int(q.get("hours") or 0)
            parts = (does.get("wide") or {}).get("parts") or []
            every = bool(parts) and parts[0].get("kind") == NP.GIVE_ALWAYS      # a hand-in every time, as read
            (self.again_every if every else self.again_after if hours > 0 else self.again_never).setChecked(True)
            if hours > 0:
                self.again_hours.setValue(hours)
            self.level_switch.setChecked(bool(parts) and (bool(parts[0].get("gated"))
                                                          or parts[0].get("kind") == NP.KILL_COUNT_GATED))
        finally:
            self.filling = False
