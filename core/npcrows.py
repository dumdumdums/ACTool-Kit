"""What a quest NPC says and does, as lists: the part of the screen the NPC Builder's
Actions tab and Encounters' Quest builder share for a quest in the wide format
(`core.npcaction`, "The wide format"; `core.npcparts`). Qt.

A new quest still starts on the single fields, the
lists appearing branch by branch (`Extras`, the "+ line", "+ reward", "+ other" under a
line). Words on screen are for someone who has never seen ACE's SQL: each row's ACE
name is in its tooltip, never on its line.

**Why one widget in core.** A panel may import only `core`, and both places must show
the same lists in the same words ("One shared format"); so the lists, the
row editor and the per-part settings are this widget, and each screen puts it where its
single fields were, handing it the description, the names of weenies and an item
picker (`ask_wcid`, an attribute a test replaces, as `ask_kind` is for the kind menu).

**What it edits.** The description's own lists, in place: each part's sets
(`d["wide"]["parts"]`) and the sets `widen` carries beside a new quest's part
(`d["wide"]["sets"]`, its click lines or aloud lines: "Beside the quest"); each part's
settings through `core.npcaction` (`rename_part`, `set_part_hours`, `set_part_item`,
`set_part_count`, `set_part_kills`). A change made through the single fields that the
lists do not have yet (the Quest builder's reward box, say) is folded into them whenever
they are shown (`npcaction.settle`; what it cannot change is said under the lists), and
after an edit the single fields are read again from the lists (`npcaction.refresh`), so
`build` writes the lists exactly; then `changed`.

**Rows** (`npcparts.row_kind`): one of the kinds below is edited where it stands (its
text, delay, item and how many, amount...), taken off, or moved up or down; a
*working* row of the quest (a check, a quest mark, TakeItems) is a fixed line, greyed,
never taken off or moved, and nothing is moved across it; a row of any *other* kind
read from a stock NPC is a fixed line too, said in words, kept as written. A row added
goes after the row picked; with none picked in its list, a line after the list's last
line (else first), a reward at the end - XP before the first item given, as the builder
writes them - and anything else at the end; never after a check that ends its set (a
click's quest check stays last). A reply the pattern has and the part has no set for
is listed "Nothing yet", and gets its set with its first row (`npcaction.new_role_set`).
A row's order numbers are made again only when the list's own stop rising
(`npcparts.renumber`, at writing).

**XP is set under Reward only**: "+ reward" offers an item or luminance;
the Reward section (`XpReward`, under the lists and on both screens' single fields)
edits the first fixed XP and the first XP by level of the reply that marks the quest
done (`npcaction.part_reward`, `set_part_reward`), those rows shown in their list as
"(under Reward)", movable but not edited or removed there; XP given in any other reply
is kept where it is and can be moved there ("Move to Reward", `npcaction.move_to_reward`).
Each reply box is the line the NPC says then (`SAYS`), and the three "+" are push
buttons that read as buttons in either theme.

Each kind, read in ACEmulator/ACE @ aadedb3
(`Source/ACE.Server/WorldObjects/Managers/EmoteManager.cs`): Tell, to the player alone
(:1371-1378); DirectBroadcast, a system line to that player (:326-331); LocalBroadcast,
a system line broadcast round the NPC (:848-851); Say, heard nearby (:1117-1130); Give
(the item, how many); AwardXP, shared with the fellowship (:170-184, ShareType.All);
AwardNoShareXP, that player alone (:142-147); AwardLevelProportionalXP, a share of the
XP from the player's level to the next, held between a least and a most where those are
set (:126-133, `Player_Xp.cs:441-455`); AwardLuminance, that player alone (:135-140);
AddCharacterTitle, the title numbered Amount (:96-100); Motion, played by the NPC
(:879), ForceMotion, played on the player (:871-876); CastSpell, with its casting
motions (:193-221), CastSpellInstant, at once (:223-235); TurnToTarget.

**A pair ACE reads as one value is one box**: an XP or luminance row's
amount, and XP by level's At least and At most, show the value ACE reads
(`emotewords.folded`: Amount64 else Amount, Amount64 else HeroXP64, Min64 else Min) and
are written where the row holds it (`emotewords.fold_write`), so a stock row edited
changes in that column alone; a title is picked by name and written to Amount.
"""
from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QColor, QIntValidator, QRegularExpressionValidator
from PySide6.QtCore import QRegularExpression
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QComboBox, QDoubleSpinBox, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QMenu, QPushButton, QSpinBox, QVBoxLayout,
                               QWidget)

from . import emotewords as W
from . import npcaction as D
from . import npcparts as P
from .enums._generated import ENUMS
from .roomy import Flow, loose, narrow

ROW_H = 22
GREY = "#808080"
# each kind of row, in words
LABELS = {"tell": "To the player", "broadcast": "A system message to the player",
          "local": "A system message to everyone near", "say": "Said aloud", "give": "Gives an item",
          "xp": "XP, shared with the fellowship", "xp_alone": "XP, that player alone", "level_xp": "XP by level",
          "luminance": "Luminance", "title": "A title", "motion": "An animation", "force_motion":
          "An animation on the player", "cast": "Casts a spell", "cast_instant": "Casts a spell at once",
          "turn": "Turns to the player"}
TIPS = {"tell": "Only the player it answers sees it.",
        "broadcast": "A line in that player's chat, as the server's own messages are.",
        "local": "A line in the chat of every player near the NPC, as the server's own messages are.",
        "say": "Speech every player within about 20 m of the NPC hears.",
        "give": "An item put in the player's pack (nothing, if the pack is full).",
        "xp": "Experience, shared with the player's fellowship.",
        "xp_alone": "Experience for that player alone, not shared.",
        "level_xp": "A share of the experience between the player's level and the next, held between a least and "
                    "a most where those are set.",
        "luminance": "Luminance for that player alone.",
        "title": "A character title, by its number.",
        "motion": "The NPC plays the animation.", "force_motion": "The player plays the animation.",
        "cast": "The NPC casts the spell, with its casting motions.", "cast_instant": "The NPC casts the spell at once.",
        "turn": "The NPC turns to face the player."}
GROUPS = {"line": ("tell", "broadcast", "local", "say"),
          "reward": ("give", "luminance"),       # XP is set under Reward only
          "other": ("title", "motion", "force_motion", "cast", "turn")}
GROUP_WORDS = {"line": "+ line", "reward": "+ reward", "other": "+ other"}
GROUP_TIPS = {"line": "Add a line it says: to the player, a system message, or aloud.",
              "reward": "Add a reward: an item, or luminance. XP is set under Reward.",
              "other": "Add a title, an animation, a spell, or turning to the player."}
SHORT = {P.TALK_TO: "Talk to me", P.FLAG: "Talks by a quest done elsewhere", P.BRING: "Bring me an item",
         P.GIVE: "Hand in an item", P.GIVE_ALWAYS: "Hand in an item, every time", P.KILL: "Kill creatures",
         P.KILL_ONE: "Kill a creature", P.BOSS: "Kill the boss", P.KILL_COUNT: "Kill task",
         P.KILL_COUNT_GATED: "Kill task behind a gate", P.ACCEPT: "Marks the player, behind a level gate"}
HINT = "In a line, %n is the NPC's name and %s the player's."
FIXED_TIP = "Part of how the quest works: kept where it is, never taken off or moved here."
OTHER_TIP = "A row of a kind not edited here ({name}): kept as written."
NOTHING_YET = "Nothing yet: \"+ line\" or \"+ reward\" adds the first."
SAYS = "What the NPC says to the player"      # each reply box's placeholder
SAYS_TIP = "The line the NPC says to the player at this moment; only that player sees it. " + HINT
REPLIES_HEAD = "<b>What the NPC says</b>"
REPLIES_LINE = ("Each box below is the line the NPC says to the player at that moment. Leave one empty and it "
                "says nothing then. \"+ line\" adds another line, \"+ reward\" an item to give, \"+ other\" "
                "an animation, a title or a spell.")
OTHER_ITEM = ("If the player hands over any other item, the game itself tells them the NPC does not want it: "
              "no line can be written for that.")
XP_HEAD = "<b>XP</b>"
XP_FIXED_TIP = "XP given when the quest is done. 0 gives none."
XP_SHARED_TIP = ("Shared with the fellowship: split between the members of the player's fellowship, when it shares "
                 "XP (AwardXP).")
XP_ALONE_TIP = "Not shared: the player who did the quest gets it all (AwardNoShareXP)."
XP_LEVEL_TIP = ("A share of the XP the player needs to go from their level to the next: 100 % is a whole level, "
                "10 % a tenth. 0 gives none. Never shared with a fellowship (AwardLevelProportionalXP).")
XP_SERVER_LINE = ("The server's own settings can scale this XP, and XP shared with the fellowship also passes "
                  "some up the player's allegiance.")
XP_SERVER_TIP = ("The server multiplies quest XP by its xp_modifier and quest_xp_modifier, and shares an "
                 "AwardXP up the player's allegiance (Player_Xp.cs).")
AGAIN_HOURS_LINE = "The server's own settings can lengthen or shorten this wait, where one is set."
AGAIN_HOURS_TIP = "The server multiplies the time by its quest_mindelta_rate, where that is set."
XP_LEAST_TIP = "The XP by level is raised to this when it comes to less. Empty or 0: no least."
XP_MOST_TIP = "The XP by level is cut to this when it comes to more. Empty or 0: no most."
REWARD_ROW = "This XP is the quest's reward: change it under Reward, below the lists."
REPLY_XP = ("XP given in this reply is kept where it is. New XP is set under Reward; \"Move to Reward\" moves "
            "this there.")
_PI = {v: k for k, v in ENUMS["PropertyInt"].items()}
_TITLES = {v: k for k, v in ENUMS["CharacterTitle"].items()}
_MOTIONS = dict(D.GESTURES[1:])            # the four the builder offers, by words


def _item(names, wcid):
    wcid = int(wcid or 0)
    return f"{names.get(wcid) or 'WCID'} ({wcid})"


def _num(v):
    try:
        return f"{int(v):,}"
    except (TypeError, ValueError):
        return str(v)


def working_text(a, names=None):
    """A working row of the quest (a check, a mark, TakeItems), in words."""
    names = names or {}
    t, m = a.get("type"), str(a.get("message") or "")
    if t == P.INQ:
        return f"Checks the quest {m}"
    if t == P.SOLVES:
        top = a.get("max")
        most = "or more" if top is None or int(top) >= D.EVER else f"to {top}"
        return f"Checks how many times {P.base(m)} is done: {a.get('min')} {most}"
    if t == P.OWNS:
        return f"Checks the player has {a.get('stack_Size') or 1} x {_item(names, a.get('weenie_Class_Id'))}"
    if t == P.INTSTAT:
        return (f"Checks the player's {_PI.get(a.get('stat'), a.get('stat'))}: {a.get('min')} to "
                f"{a.get('max')}")
    if t == P.STAMP:
        return f"Marks the quest {m} done"
    if t == P.ERASE:
        return f"Clears the quest {m}"
    if t == P.SETSOLVES:
        return f"Sets the count {m} to {a.get('amount') or 0}"
    if t == P.TAKE:
        return f"Takes {a.get('stack_Size') or 1} x {_item(names, a.get('weenie_Class_Id'))}"
    return f"{P.TYPE_NAME.get(t, t)} {m}".rstrip()


def row_text(a, names=None, spell_name=None):
    """A row in one line, for its list."""
    names = names or {}
    k = P.row_kind(a)
    d = a.get("delay") or 0
    after = f"  (after {d:g} s)" if d else ""
    if k == P.CONTROL_ROW:
        return "(fixed) " + working_text(a, names)
    if k == P.OTHER:
        return f"(kept) {P.TYPE_NAME.get(a.get('type'), a.get('type'))} {a.get('message') or ''}".rstrip() + after
    if k in P.LINE_KINDS:
        return f"{LABELS[k]}: \"{a.get('message') or ''}\"{after}"
    if k == "give":
        n = a.get("stack_Size")
        return f"{LABELS[k]}: {_item(names, a.get('weenie_Class_Id'))}" + (f" x {n}" if n not in (None, 1) else "") + after
    if k in ("xp", "xp_alone"):
        return f"{LABELS[k]}: {_num(_amount(a))}{after}"
    if k == "luminance":
        return f"{LABELS[k]}: {_num(_amount(a))}{after}"
    if k == "level_xp":
        pct = a.get("percent")
        return f"{LABELS[k]}: {float(pct or 0) * 100:g}% of a level{after}"
    if k == "title":
        return f"{LABELS[k]}: {_title(a.get('amount'))}{after}"
    if k in ("motion", "force_motion"):
        m = int(a.get("motion") or 0)
        word = next((w for w, v in _MOTIONS.items() if v == m), f"0x{m:08X}")
        return f"{LABELS[k]}: {word}{after}"
    if k in ("cast", "cast_instant"):
        sid = int(a.get("spell_Id") or 0)
        nm = spell_name(sid) if spell_name else ""
        return f"{LABELS[k]}: {nm + ' ' if nm else ''}({sid}){after}"
    return LABELS.get(k, k) + after


def _amount(a):
    """An XP or luminance row's amount: the one ACE reads (Amount64, else Amount for XP,
    else HeroXP64 for luminance: `emotewords.FOLDS`)."""
    return W.folded(a, "amount_64") or 0


def _title(v):
    """A title by its name and number ("Adventurer (1)")."""
    v = int(v or 0)
    return f"{_TITLES.get(v, 'not a known title')} ({v})"


def ask_kind_menu(group, widget):
    """The kinds of a group ("line", "reward", "other") in a menu under `widget`: the kind
    picked, or None."""
    m = QMenu(widget)
    for k in GROUPS[group]:
        act = m.addAction(LABELS[k])
        act.setData(k)
        act.setToolTip(f"{TIPS[k]} ({P.TYPE_NAME[P.ROW_KINDS[k]]})")
    m.setToolTipsVisible(True)
    got = m.exec(widget.mapToGlobal(QPoint(0, widget.height())))
    return got.data() if got is not None else None


class Extras(QWidget):
    """"+ line", "+ reward", "+ other" under a line of the single fields: the lists of a
    new quest appear branch by branch. `wanted(group)` when one is pressed; the screen
    asks the kind (`ask_kind_menu`) and makes the quest's lists."""
    wanted = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        f = Flow(self, gap=2)
        self.buttons = {}
        for g in GROUPS:
            b = QPushButton(GROUP_WORDS[g], self)     # a plain button that reads as one, light or night
            b.setToolTip(GROUP_TIPS[g] + " Its replies then become lists you can add to.")
            b.clicked.connect(lambda _c=False, g_=g: self.wanted.emit(g_))
            f.addWidget(b)
            self.buttons[g] = b
        self._tips = {g: b.toolTip() for g, b in self.buttons.items()}

    def hold(self, reason):
        """Grey the three buttons with `reason` on hover (they do nothing yet: the quest
        has no name), or, with "", turn them on again with their own tips. Display only:
        what they do is `wanted`'s."""
        for g, b in self.buttons.items():
            b.setEnabled(not reason)
            b.setToolTip(reason or self._tips[g])


class XpReward(QWidget):
    """The XP of a quest's Reward section: "Fixed XP", an amount, "Shared with the fellowship"
    (AwardXP) or "Not shared" (AwardNoShareXP); and "XP by level", a percent of the XP from
    the player's level to the next, with "At least" and "At most" (AwardLevelProportionalXP,
    never shared). Either or both; with both one line says the player gets both, added
    (`npcaction.both_words`). The Quest builder's form, the Actions tab and the lists of a quest
    read wide each show one. `set_values(q)` with a description's quest dict (no
    `changed`); `values()` the five keys of `npcaction.REWARD_FIELDS` it holds; `changed`
    after an edit by hand. The percent is kept as the fraction it was given until the box
    is edited, so a stock value with more digits than are shown is written back as it was."""
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.filling = False
        self._fraction = 0.0
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(3)
        digits = QRegularExpression(r"\d{0,18}")
        row = QWidget(self)
        f = Flow(row, gap=4)
        f.addWidget(QLabel("Fixed XP", row))
        self.amount = QLineEdit(row)
        self.amount.setValidator(QRegularExpressionValidator(digits, self.amount))
        self.amount.setPlaceholderText("0 = none")
        self.amount.setMaximumWidth(140)
        self.amount.setToolTip(XP_FIXED_TIP)
        self.amount.textEdited.connect(self._edited)
        f.addWidget(self.amount)
        self.share_group = QButtonGroup(row)
        self.shared = QPushButton("Shared with the fellowship", row)
        self.shared.setToolTip(XP_SHARED_TIP)
        self.alone = QPushButton("Not shared", row)
        self.alone.setToolTip(XP_ALONE_TIP)
        for b in (self.shared, self.alone):
            b.setCheckable(True)
            b.clicked.connect(self._edited)
            self.share_group.addButton(b)
            f.addWidget(b)
        self.alone.setChecked(True)
        v.addWidget(row)
        row = QWidget(self)
        f = Flow(row, gap=4)
        f.addWidget(QLabel("XP by level", row))
        self.percent = QDoubleSpinBox(row)
        self.percent.setRange(0, 100000)
        self.percent.setDecimals(3)
        self.percent.setSuffix(" %")
        self.percent.setSpecialValueText("none")
        self.percent.setToolTip(XP_LEVEL_TIP)
        self.percent.valueChanged.connect(self._percent_set)
        f.addWidget(self.percent)
        self.least_label = QLabel("At least", row)
        f.addWidget(self.least_label)
        self.least = QLineEdit(row)
        self.least.setValidator(QRegularExpressionValidator(digits, self.least))
        self.least.setMaximumWidth(140)
        self.least.setToolTip(XP_LEAST_TIP)
        self.least.textEdited.connect(self._edited)
        f.addWidget(self.least)
        self.most_label = QLabel("At most", row)
        f.addWidget(self.most_label)
        self.most = QLineEdit(row)
        self.most.setValidator(QRegularExpressionValidator(digits, self.most))
        self.most.setMaximumWidth(140)
        self.most.setToolTip(XP_MOST_TIP)
        self.most.textEdited.connect(self._edited)
        f.addWidget(self.most)
        v.addWidget(row)
        self.both = loose(QLabel("", self))
        self.both.setWordWrap(True)
        self.both.hide()
        v.addWidget(self.both)
        self.server_line = loose(QLabel(XP_SERVER_LINE, self))
        self.server_line.setToolTip(XP_SERVER_TIP)
        self.server_line.setWordWrap(True)
        v.addWidget(self.server_line)

    def set_values(self, q):
        self.filling = True
        try:
            for box, k in ((self.amount, "xp"), (self.least, "level_least"), (self.most, "level_most")):
                want = str(int(q.get(k) or 0)) if int(q.get(k) or 0) else ""
                if box.text() != want:
                    box.setText(want)
            (self.shared if q.get("xp_shared") else self.alone).setChecked(True)
            self._fraction = float(q.get("level_xp") or 0)
            self.percent.setValue(self._fraction * 100)
        finally:
            self.filling = False
        self._show()

    def values(self):
        num = lambda box: int(box.text()) if box.text().isdigit() else 0      # noqa: E731
        return {"xp": num(self.amount), "xp_shared": self.shared.isChecked(), "level_xp": self._fraction,
                "level_least": num(self.least), "level_most": num(self.most)}

    def _percent_set(self, x):
        if not self.filling:
            self._fraction = round(float(x) / 100, 8)
            self._edited()

    def _edited(self, *_a):
        self._show()
        if not self.filling:
            self.changed.emit()

    def _show(self):
        on = self._fraction > 0
        for w in (self.least_label, self.least, self.most_label, self.most):
            w.setEnabled(on)
        words = D.both_words(self.values())
        self.both.setText(words)
        self.both.setVisible(bool(words))


class _Rows(QListWidget):
    """One set's rows."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setTextElideMode(Qt.ElideRight)
        self.setWordWrap(False)
        self.setUniformItemSizes(True)
        self.setMinimumWidth(60)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setDragDropMode(QAbstractItemView.NoDragDrop)

    def fit(self):
        n = max(1, self.count())
        self.setFixedHeight(n * ROW_H + 2 * self.frameWidth())


class QuestParts(QWidget):
    """A wide description's parts as lists, with their settings (module docstring).
    `fill(d, names, base_quests)` shows `d` (kept by reference and edited in place);
    `changed` after every edit."""
    changed = Signal()

    def __init__(self, parent=None, kill_words=None, copy_counter=None):
        super().__init__(parent)
        self.d = None
        self.at = 0                     # the part shown
        self.names = {}
        self.base_quests = set()
        self.filling = False
        self.lists = []                 # [(key, set dict or None, part index or None, role, _Rows)]
        self.pick = None                # (index into lists, row) picked
        self._shape = None
        self.ask_wcid = lambda title: None              # the screen's item picker: title -> WCID or None
        self.ask_kind = ask_kind_menu                   # (group, button) -> kind or None
        self.spell_name = lambda sid: ""
        self.kill_words = kill_words                    # (counter) -> the line about the creatures that count
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(4)
        self.switch = QWidget(self)
        self.switch_flow = Flow(self.switch, gap=4)
        self.switch_group = QButtonGroup(self)
        self.switch_btns = []
        v.addWidget(self.switch)
        self.kind_line = self._label("")
        v.addWidget(self.kind_line)
        self.why_line = self._label("")             # why the steps readings refused it (`set_why`), nothing when not said
        self.why_line.hide()
        v.addWidget(self.why_line)
        self.name_label = QLabel("Quest name", self)
        v.addWidget(self.name_label)
        self.name_box = QLineEdit(self)
        self.name_box.setToolTip("What the server remembers each player by. A name read from an NPC is kept as "
                                 "written; a name typed here is made one word, each word with a capital.")
        self.name_box.textEdited.connect(self._name_typed)
        v.addWidget(self.name_box)
        self.name_said = self._label("")
        v.addWidget(self.name_said)
        row = QWidget(self)
        f = Flow(row, gap=4)
        f.addWidget(QLabel("Can be done again:", row))
        self.again_group = QButtonGroup(row)
        self.again_never = QPushButton("Never", row)
        self.again_after = QPushButton("After", row)
        for b in (self.again_never, self.again_after):
            b.setCheckable(True)
            b.clicked.connect(self._hours_set)
            self.again_group.addButton(b)
            f.addWidget(b)
        self.again_hours = QSpinBox(row)
        self.again_hours.setRange(1, 8760)
        self.again_hours.setValue(20)
        self.again_hours.setSuffix(" hours")
        self.again_hours.valueChanged.connect(self._hours_set)
        f.addWidget(self.again_hours)
        self.again_row = row
        v.addWidget(row)
        again_line = self._label(AGAIN_HOURS_LINE)
        again_line.setToolTip(AGAIN_HOURS_TIP)
        v.addWidget(again_line)
        self.again_said = self._label("")
        v.addWidget(self.again_said)
        self.item_said = self._label("")
        v.addWidget(self.item_said)
        row = QWidget(self)
        f = Flow(row, gap=4)
        self.item_choose = QPushButton("Choose…", row)
        self.item_choose.setToolTip("Find the item handed in by name or WCID, in the project and Base ACE.")
        self.item_choose.clicked.connect(lambda: self.choose_item())
        f.addWidget(self.item_choose)
        self.count_label = QLabel("How many", row)
        f.addWidget(self.count_label)
        self.count = QSpinBox(row)
        self.count.setRange(1, 1000)
        self.count.setToolTip("How many the player must have; all are taken together.")
        self.count.valueChanged.connect(self._count_set)
        f.addWidget(self.count)
        self.item_row = row
        v.addWidget(row)
        row = QWidget(self)
        f = Flow(row, gap=4)
        f.addWidget(QLabel("How many kills", row))
        self.kills = QSpinBox(row)
        self.kills.setRange(1, 100000)
        self.kills.valueChanged.connect(self._kills_set)
        f.addWidget(self.kills)
        self.kills_row = row
        v.addWidget(row)
        self.kills_said = self._label("")
        v.addWidget(self.kills_said)
        self.counter_row = QWidget(self)
        f = Flow(self.counter_row, gap=4)
        self.copy_counter = QPushButton("Copy", self.counter_row)
        self.copy_counter.setToolTip("Copy the value to paste on each creature, on its weenie tab.")
        self._copy_fn = copy_counter
        if copy_counter is not None:
            self.copy_counter.clicked.connect(lambda: copy_counter(self.counter()))
        f.addWidget(self.copy_counter)
        self.counter_row.hide()
        v.addWidget(self.counter_row)
        v.addWidget(self._label("<b>What it says and does</b>"))
        v.addWidget(self._label("Each reply is a list, run top to bottom. Pick a row to change it. " + HINT))
        self.host = QWidget(self)
        self.host_lay = QVBoxLayout(self.host)
        self.host_lay.setContentsMargins(0, 0, 0, 0)
        self.host_lay.setSpacing(2)
        v.addWidget(self.host)
        self.editor = self._make_editor()
        self.host_lay.addWidget(self.editor)
        v.addWidget(self._label("<b>Reward</b>"))
        self.reward_line = self._label("")
        v.addWidget(self.reward_line)
        self.xp = XpReward(self)
        self.xp.changed.connect(self._xp_set)
        v.addWidget(self.xp)
        self.note = self._label("")
        self.note.setStyleSheet("color: #b05000;")
        v.addWidget(self.note)

    def _label(self, text):
        lab = loose(QLabel(text, self))
        lab.setWordWrap(True)
        return lab

    def set_why(self, text):
        """The line under the quest type saying why the quest is lists; "" hides it."""
        self.why_line.setText(text or "")
        self.why_line.setToolTip(text or "")
        self.why_line.setVisible(bool(text))

    # ---- the editor of the picked row ---------------------------------------------------------
    def _make_editor(self):
        box = QWidget(self.host)
        v = QVBoxLayout(box)
        v.setContentsMargins(12, 0, 0, 6)
        v.setSpacing(3)
        row = QWidget(box)
        f = Flow(row, gap=3)
        self.add_btns = {}
        for g in GROUPS:
            b = QPushButton(GROUP_WORDS[g], row)
            b.setToolTip(GROUP_TIPS[g])
            b.clicked.connect(lambda _c=False, g_=g, b_=b: self._ask_add(g_, b_))
            f.addWidget(b)
            self.add_btns[g] = b
        self.to_reward_btn = QPushButton("Move to Reward", row)
        self.to_reward_btn.clicked.connect(lambda _c=False: self.move_to_reward())
        self.remove_btn = QPushButton("Remove", row)
        self.up_btn = QPushButton("Up", row)
        self.down_btn = QPushButton("Down", row)
        for b, tip, slot in ((self.remove_btn, "Take the row picked off.", self.remove_row),
                             (self.up_btn, "Move the row picked up one.", lambda: self.move_row(-1)),
                             (self.down_btn, "Move the row picked down one.", lambda: self.move_row(1))):
            b.setToolTip(tip)
            b.clicked.connect(lambda _c=False, s=slot: s())
            f.addWidget(b)
        f.addWidget(self.to_reward_btn)
        v.addWidget(row)
        self.row_said = loose(QLabel("", box))
        self.row_said.setWordWrap(True)
        v.addWidget(self.row_said)
        self.fields = {}

        def field(key, label, w):
            r = QWidget(box)
            fl = Flow(r, gap=4)
            fl.addWidget(QLabel(label, r))
            w.setParent(r)
            fl.addWidget(w)
            v.addWidget(r)
            self.fields[key] = r
            return w

        self.text = QLineEdit(box)
        self.text.setPlaceholderText(SAYS)
        self.text.setToolTip("What it says. " + HINT)
        self.text.textEdited.connect(lambda t: self._set("message", t))
        tr = QWidget(box)
        tl = QVBoxLayout(tr)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.addWidget(QLabel("Words", tr))
        self.text.setParent(tr)
        tl.addWidget(self.text)
        v.addWidget(tr)
        self.fields["text"] = tr
        self.delay = field("delay", "Wait before it", QDoubleSpinBox())
        self.delay.setRange(0, 100000)
        self.delay.setDecimals(2)
        self.delay.setSuffix(" s")
        self.delay.setToolTip("Seconds the NPC waits before this row, after the one above.")
        self.delay.valueChanged.connect(lambda x: self._set("delay", float(x)))
        self.wcid = field("wcid", "WCID", QLineEdit())
        self.wcid.setValidator(QIntValidator(1, 2147483647, self.wcid))
        self.wcid.setMaximumWidth(110)
        self.wcid.textEdited.connect(lambda t: self._set("weenie_Class_Id", int(t)) if t.isdigit() else None)
        self.wcid_choose = QPushButton("Choose…", self.fields["wcid"])
        self.wcid_choose.setToolTip("Find the item by name or WCID, in the project and Base ACE.")
        self.wcid_choose.clicked.connect(lambda: self.choose_row_item())
        self.fields["wcid"].layout().addWidget(self.wcid_choose)
        self.stack = field("stack", "How many", QSpinBox())
        self.stack.setRange(1, 2147483647)
        self.stack.valueChanged.connect(lambda x: self._set("stack_Size", int(x)))
        digits = QRegularExpressionValidator(QRegularExpression(r"\d{0,18}"))
        self.amount = field("amount", "Amount", QLineEdit())
        self.amount.setValidator(digits)
        self.amount.setMaximumWidth(140)
        self.amount.textEdited.connect(self._amount_typed)
        self.percent = field("percent", "Percent of a level", QDoubleSpinBox())
        self.percent.setRange(0, 100000)
        self.percent.setDecimals(3)
        self.percent.setSuffix(" %")
        self.percent.setToolTip("100 % is the whole of the experience from the player's level to the next.")
        self.percent.valueChanged.connect(lambda x: self._set("percent", round(float(x) / 100, 8)))
        self.least = field("least", "At least (XP)", QLineEdit())
        self.least.setValidator(QRegularExpressionValidator(QRegularExpression(r"\d{0,18}")))
        self.least.setMaximumWidth(140)
        self.least.textEdited.connect(lambda t: self._set("min_64", int(t) if t else None))
        self.most = field("most", "At most (XP)", QLineEdit())
        self.most.setValidator(QRegularExpressionValidator(QRegularExpression(r"\d{0,18}")))
        self.most.setMaximumWidth(140)
        self.most.textEdited.connect(lambda t: self._set("max_64", int(t) if t else None))
        self.title = field("title", "Title", narrow(QComboBox(), 16))     # Amount is the title (EmoteManager.cs:96-100)
        self.title.setToolTip("The character title the player is given. (AddCharacterTitle, amount)")
        for v_, n_ in sorted(_TITLES.items(), key=lambda kv: kv[1].casefold()):
            if v_:
                self.title.addItem(f"{n_} ({v_})", v_)
        self.title.activated.connect(lambda _i: self._set("amount", int(self.title.currentData())))
        self.motion = field("motion", "Animation", narrow(QComboBox(), 8))
        self.motion.activated.connect(lambda _i: self._set("motion", int(self.motion.currentData())))
        self.spell = field("spell", "Spell number", QSpinBox())
        self.spell.setRange(0, 2147483647)
        self.spell.valueChanged.connect(lambda x: self._set("spell_Id", int(x)))
        self.spell_said = loose(QLabel("", self.fields["spell"]))
        self.fields["spell"].layout().addWidget(self.spell_said)
        return box

    # ---- in ----------------------------------------------------------------------------
    def fill(self, d, names=None, base_quests=None, at=None):
        """Show wide description `d` (kept, and edited in place)."""
        if names is not None:
            self.names = names              # {WCID: name}, or anything with its `get`
        if base_quests is not None:
            self.base_quests = set(base_quests)
        if d is not self.d:
            self.pick = None
        self.d = d
        if d is None or not d.get("wide"):
            return
        if D.unsettled(d):                  # a change made through the single fields (a canvas box): into the lists
            refused = D.settle(d, self.names)
            self.note.setText(("Not changed: " + " ".join(refused)) if refused else "")
            self.note.setVisible(bool(refused))
        parts = d["wide"]["parts"]
        if at is not None:
            self.at = at
        self.at = min(max(self.at, 0), len(parts) - 1)
        shape = self.shape()
        if shape != self._shape:
            self._build()
            self._shape = shape
        self._settings()
        self._texts()
        self._show_pick()

    def shape(self):
        d = self.d
        parts = d["wide"]["parts"]
        part = parts[self.at]
        return (id(d), self.at, len(parts), tuple((id(s), tuple(id(a) for a in s["actions"])) for s in part["sets"]),
                tuple(D.missing_roles(part)),
                tuple((id(s), tuple(id(a) for a in s["actions"])) for s in d["wide"].get("sets") or []))

    def _build(self):
        """Every list made again: the part switcher, then a heading and a list a set."""
        for b in self.switch_btns:
            self.switch_group.removeButton(b)
            self.switch_flow.removeWidget(b)
            b.hide()
            b.deleteLater()
        self.switch_btns = []
        parts = self.d["wide"]["parts"]
        for k, part in enumerate(parts):
            b = QPushButton(f"Quest {k + 1}", self.switch)       # its type is the line under: a short button
            b.setCheckable(True)
            b.setToolTip(f"Quest {k + 1}: {SHORT[part['kind']]} - {part['names'].get('quest', '')}")
            b.clicked.connect(lambda _c=False, k_=k: self.show_part(k_))
            self.switch_group.addButton(b)
            self.switch_flow.addWidget(b)
            self.switch_btns.append(b)
        self.switch.setVisible(len(parts) > 1)
        if self.switch_btns:
            self.switch_btns[self.at].setChecked(True)
        self.host_lay.removeWidget(self.editor)
        while self.host_lay.count():
            it = self.host_lay.takeAt(0)
            if it.widget() is not None:
                it.widget().deleteLater()
        self.lists = []
        part = parts[self.at]
        clicks = [s for s in part["sets"] if s["role"] == "click"]
        for j, s in enumerate(part["sets"]):
            words = P.ROLE_WORDS.get(s["role"], s["role"])
            if s["role"] == "click" and len(clicks) > 1:
                words += f" ({clicks.index(s) + 1} of {len(clicks)}, one picked at random)"
            self._add_list(("part", self.at, j), s, self.at, s["role"], words, _set_tip(s))
        for role in D.missing_roles(part):
            self._add_list(("missing", self.at, role), None, self.at, role, P.ROLE_WORDS.get(role, role),
                           "This reply is not written yet: its first row makes it.")
        plain = self.d["wide"].get("sets") or []
        if plain:
            lab = self._label("<b>Beside the quest</b>")
            lab.setParent(self.host)
            self.host_lay.addWidget(lab)
        for k, s in enumerate(plain):
            self._add_list(("plain", k), s, None, None, _plain_words(s), _set_tip(s))
        self.host_lay.addWidget(self.editor)
        if self.pick is not None and self.pick[0] >= len(self.lists):
            self.pick = None

    def _add_list(self, key, s, at, role, words, tip):
        lab = loose(QLabel(words, self.host))
        lab.setWordWrap(True)
        lab.setToolTip(tip)
        self.host_lay.addWidget(lab)
        rows = _Rows(self.host)
        n = len(self.lists)
        rows.itemClicked.connect(lambda _it, n_=n, r_=rows: self.pick_row(n_, r_.row(_it)))
        rows.currentRowChanged.connect(lambda r, n_=n: self.pick_row(n_, r) if not self.filling and r >= 0 else None)
        self.host_lay.addWidget(rows)
        self.lists.append((key, s, at, role, rows))

    def _texts(self):
        """Every list's lines worked out again (the lists themselves unchanged)."""
        self.filling = True
        try:
            for key, s, _at, _role, rows in self.lists:
                acts = s["actions"] if s is not None else []
                mine = self._reward_rows()
                want = [("(under Reward) " if id(a) in mine else "") + row_text(a, self.names, self.spell_name)
                        for a in acts] if acts else [NOTHING_YET]
                if rows.count() != len(want):
                    rows.clear()
                    for _t in want:
                        rows.addItem(QListWidgetItem(""))
                for r, (t, it) in enumerate(zip(want, (rows.item(i) for i in range(rows.count())))):
                    if it.text() != t:
                        it.setText(t)
                    a = acts[r] if acts else None
                    k = P.row_kind(a) if a is not None else None
                    fixed = a is None or k in (P.CONTROL_ROW, P.OTHER) or id(a) in mine
                    if fixed:
                        it.setForeground(QColor(GREY))
                    else:
                        it.setData(Qt.ForegroundRole, None)
                    it.setToolTip(t + "\n" + (REWARD_ROW if a is not None and id(a) in mine else
                                              FIXED_TIP if k == P.CONTROL_ROW else
                                              OTHER_TIP.format(name=P.TYPE_NAME.get(a.get("type"), a.get("type")))
                                              if k == P.OTHER else
                                              f"{TIPS.get(k, '')} ({P.TYPE_NAME.get(a.get('type'), a.get('type'))})"
                                              if a is not None else NOTHING_YET))
                    if a is None:
                        it.setFlags(it.flags() & ~Qt.ItemIsSelectable)
                rows.fit()
        finally:
            self.filling = False

    def _settings(self):
        d = self.d
        part = d["wide"]["parts"][self.at]
        kind = part["kind"]
        self.filling = True
        try:
            self.kind_line.setText(f"<b>Quest type:</b> {P.PATTERN_WORDS[kind]}. Read as the NPC has it: the type "
                                   f"is fixed here, and its replies are lists.")
            name = part["names"].get("quest", "")
            if self.name_box.text() != name and not self.name_box.hasFocus():
                self.name_box.setText(name)
            said = []
            clash = [n for n in part["names"].values() if n and n.casefold() in self.base_quests]
            if clash:
                said.append(f"Base ACE has a quest named {clash[0]} too: importing a quest file of that name "
                            f"would replace Base ACE's row.")
            self.name_said.setText(" ".join(said))
            self.name_said.setVisible(bool(said))
            hours = D.part_hours(d, self.at)
            row = D.part_row(d, self.at)
            self.again_row.setVisible(hours is not None and hours <= 8760)
            if hours is not None and hours <= 8760:
                (self.again_after if hours else self.again_never).setChecked(True)
                if hours:
                    self.again_hours.setValue(hours)
                self.again_hours.setEnabled(bool(hours) or self.again_after.isChecked())
                self.again_said.setText("")
            elif row is not None:
                self.again_said.setText(f"Its quest row is kept as written: it can be done again "
                                        f"{_delta_words(int(row['min_delta']))}"
                                        + (f", {row['max_solves']} times at most." if int(row["max_solves"]) > 0
                                           else ", with no limit."))
            else:
                self.again_said.setText("It writes no quest row of its own" + (
                    ": it asks a quest done elsewhere." if kind == P.FLAG else "."))
            self.again_said.setVisible(bool(self.again_said.text()))
            item = int(part.get("item") or 0) if part["trigger"] in (D.C_REFUSE, 6) else 0
            self.item_said.setText(f"The item handed in: {_item(self.names, item)}" if item else "")
            self.item_said.setVisible(bool(item))
            self.item_row.setVisible(bool(item))
            n = D.part_count(d, self.at)
            for w in (self.count_label, self.count):
                w.setVisible(n is not None)
            if n is not None:
                self.count.setValue(n)
            kills, can = D.part_kills(d, self.at)
            self.kills_row.setVisible(bool(can))
            if can:
                self.kills.setValue(kills)
            self.kills_said.setText(f"How many kills: {kills}. Its checks are written with that number, so it is "
                                    f"not changed here." if kills is not None and not can else "")
            self.kills_said.setVisible(bool(self.kills_said.text()))
            counter = self.counter()
            words = self.kill_words(counter, part["kind"]) if self.kill_words is not None and counter else ""
            self.kills_said.setText((self.kills_said.text() + " " + words).strip())
            self.kills_said.setToolTip(self.kills_said.text())
            self.kills_said.setVisible(bool(self.kills_said.text()))
            self.counter_row.setVisible(self._copy_fn is not None and bool(counter))
            reward = D.part_reward(d, self.at)
            self.xp.setVisible(reward is not None)
            if reward is not None:
                self.xp.set_values(reward)
                role = P.REWARD_ROLE[kind]
                self.reward_line.setText(f"Given when the quest is done, in \"{P.ROLE_WORDS.get(role, role)}\": "
                                         f"an item given is a row of that reply (\"+ reward\"); XP is set here.")
            else:
                self.reward_line.setText("It gives no reward of its own: its quest is done elsewhere.")
        finally:
            self.filling = False

    def _reward_rows(self):
        """The ids of the rows the Reward section edits, for the part shown."""
        return D.reward_rows(self.d, self.at) if self.d is not None and self.d.get("wide") else set()

    def _xp_set(self):
        if self.filling or self.d is None:
            return False
        ok = D.set_part_reward(self.d, self.at, **self.xp.values())
        self._done()
        return ok

    def move_to_reward(self):
        """"Move to Reward" on XP given in a reply: into the Reward section (`npcaction.move_to_reward`)."""
        a = self.picked()
        if a is None or self.d is None:
            return False
        why = D.move_to_reward(self.d, self.at, a)
        if not why:
            self.pick = None
        self._done(why or "Moved to Reward.")
        return not why

    def counter(self):
        """The kill counter (or boss flag) of the part shown, as written: what each creature
        that counts carries, or what a boss's death marks."""
        if self.d is None or not self.d.get("wide"):
            return ""
        names = self.d["wide"]["parts"][self.at]["names"]
        return names.get("counter") or names.get("flag") or ""

    # ---- picking -----------------------------------------------------------------------------
    def show_part(self, k):
        if self.d is None or not 0 <= k < len(self.d["wide"]["parts"]):
            return False
        self.at = k
        self.pick = None
        self.fill(self.d)
        return True

    def pick_row(self, n, r):
        """Row `r` of list `n` picked (r -1 for the list itself, none of its rows)."""
        if not 0 <= n < len(self.lists):
            return False
        s = self.lists[n][1]
        if s is None or not s["actions"]:
            r = -1
        self.pick = (n, r if r is not None and r < len(s["actions"] if s else []) else -1)
        self._show_pick()
        return True

    def picked(self):
        """The action dict picked, or None."""
        if self.pick is None:
            return None
        n, r = self.pick
        s = self.lists[n][1]
        return s["actions"][r] if s is not None and 0 <= r < len(s["actions"]) else None

    def _show_pick(self):
        """The editor under the picked list, its fields the picked row's."""
        n = self.pick[0] if self.pick is not None else 0
        if not self.lists:
            return
        rows = self.lists[n][4]
        at = self.host_lay.indexOf(rows) + 1
        if self.host_lay.indexOf(self.editor) != at:
            self.host_lay.removeWidget(self.editor)
            self.host_lay.insertWidget(self.host_lay.indexOf(rows) + 1, self.editor)
        self.filling = True
        try:
            for i, (_k, _s, _at, _role, rw) in enumerate(self.lists):
                want = self.pick[1] if self.pick is not None and i == n else -1
                if rw.currentRow() != want:
                    rw.setCurrentRow(want)
            a = self.picked()
            k = P.row_kind(a) if a is not None else None
            movable = k not in (None, P.CONTROL_ROW, P.OTHER)
            under = a is not None and id(a) in self._reward_rows()      # edited under Reward, moved here
            self.remove_btn.setEnabled(movable and not under)
            self.up_btn.setEnabled(movable and self._neighbour(-1) is not None)
            self.down_btn.setEnabled(movable and self._neighbour(1) is not None)
            reply_xp = movable and not under and k in ("xp", "xp_alone", "level_xp")
            self.to_reward_btn.setVisible(reply_xp)
            if reply_xp:
                slot = D.part_reward(self.d, self.at)
                why = ("This quest gives no reward of its own." if slot is None else
                       "Reward already has XP by level: change that, or Remove this one."
                       if k == "level_xp" and slot["level_xp"] else
                       "Reward already has fixed XP: change that, or Remove this one."
                       if k != "level_xp" and slot["xp"] else "")
                self.to_reward_btn.setEnabled(not why)
                self.to_reward_btn.setToolTip(why or "Take this XP out of this reply and make it the quest's "
                                                     "reward, under Reward.")
            show = set()
            if movable and under:
                show.add("delay")
            elif movable:
                show.add("delay")
                if k in P.LINE_KINDS:
                    show.add("text")
                elif k == "give":
                    show |= {"wcid", "stack"}
                elif k in ("xp", "xp_alone", "luminance"):
                    show.add("amount")
                elif k == "level_xp":
                    show |= {"percent", "least", "most"}
                elif k == "title":
                    show.add("title")
                elif k in ("motion", "force_motion"):
                    show.add("motion")
                elif k in ("cast", "cast_instant"):
                    show.add("spell")
            for key, w in self.fields.items():
                w.setVisible(key in show)
            if a is None:
                self.row_said.setText("Pick a row to change it, or add one.")
            elif not movable:
                self.row_said.setText(FIXED_TIP if k == P.CONTROL_ROW else
                                      OTHER_TIP.format(name=P.TYPE_NAME.get(a.get("type"), a.get("type"))))
            elif under:
                self.row_said.setText(f"{LABELS[k]}: {REWARD_ROW}")
            elif reply_xp:
                self.row_said.setText(f"{LABELS[k]}: {TIPS[k]} {REPLY_XP}")
            else:
                self.row_said.setText(f"{LABELS[k]}: {TIPS[k]}")
            self.row_said.setToolTip(f"{P.TYPE_NAME.get(a.get('type'), '')}" if a is not None else "")
            if movable:
                if "text" in show and self.text.text() != (a.get("message") or ""):
                    self.text.setText(a.get("message") or "")
                self.delay.setValue(float(a.get("delay") or 0))
                if "wcid" in show:
                    if self.wcid.text() != str(int(a.get("weenie_Class_Id") or 0)):
                        self.wcid.setText(str(int(a.get("weenie_Class_Id") or 0)))
                    self.stack.setValue(max(1, int(a.get("stack_Size") or 1)))
                if "amount" in show:                    # its label is what it gives
                    self.fields["amount"].findChild(QLabel).setText("Luminance" if k == "luminance" else "XP")
                if "amount" in show and self.amount.text() != str(_amount(a)):
                    self.amount.setText(str(_amount(a)))
                if "percent" in show:
                    self.percent.setValue(float(a.get("percent") or 0) * 100)
                    for box, col in ((self.least, "min_64"), (self.most, "max_64")):
                        v_ = W.folded(a, col)                   # Min64, else Min (EmoteManager.cs:128-129)
                        want = "" if v_ is None else str(v_)
                        if box.text() != want:
                            box.setText(want)
                if "title" in show:
                    v_ = int(a.get("amount") or 0)
                    at = self.title.findData(v_)
                    if at < 0:
                        self.title.addItem(f"{v_} (as written)", v_)
                        at = self.title.count() - 1
                    self.title.setCurrentIndex(at)
                if "motion" in show:
                    self.motion.clear()
                    m = int(a.get("motion") or 0)
                    for word, val in _MOTIONS.items():
                        self.motion.addItem(word, val)
                    if m not in _MOTIONS.values():
                        self.motion.addItem(f"0x{m:08X} (as written)", m)
                    self.motion.setCurrentIndex(self.motion.findData(m))
                if "spell" in show:
                    self.spell.setValue(int(a.get("spell_Id") or 0))
                    self.spell_said.setText(self.spell_name(int(a.get("spell_Id") or 0)) or "")
        finally:
            self.filling = False

    def _neighbour(self, step):
        """The index the picked row would move to, or None: the next row, when it is not a
        fixed one (nothing moves across the quest's working rows)."""
        if self.pick is None:
            return None
        n, r = self.pick
        s = self.lists[n][1]
        to = r + step
        if s is None or not 0 <= to < len(s["actions"]):
            return None
        if P.row_kind(s["actions"][to]) in (P.CONTROL_ROW, P.OTHER):
            return None
        return to

    # ---- edits ---------------------------------------------------------------------------------
    def _done(self, words=""):
        D.refresh(self.d)
        self.note.setText(words)
        self.note.setVisible(bool(words))
        self.fill(self.d)
        self.changed.emit()

    def _set(self, col, value):
        """A column of the picked row changed in its editor."""
        if self.filling:
            return False
        a = self.picked()
        if a is None or P.row_kind(a) in (P.CONTROL_ROW, P.OTHER):
            return False
        if col != "delay" and id(a) in self._reward_rows():     # changed under Reward
            return False
        a.update(W.fold_write(a, col, value))       # a pair ACE reads as one: where it reads it
        self._done()
        return True

    def _amount_typed(self, t):
        a = self.picked()
        if a is None or not t.isdigit():
            return False
        return self._set("amount_64", int(t))

    def _ask_add(self, group, button):
        kind = self.ask_kind(group, button)
        return self.add_row(kind) if kind else None

    def add_row(self, kind, n=None):
        """A row of `kind` (npcparts.ROW_KINDS) added to list `n` (the picked one by
        default), placed as the module docstring says, and picked: the row (an action
        dict), or None."""
        if self.d is None or kind not in P.ROW_KINDS:
            return None
        if n is None:
            n = self.pick[0] if self.pick is not None else 0
        if not 0 <= n < len(self.lists):
            return None
        key, s, at, role, _rows = self.lists[n]
        if s is None:
            s = D.new_role_set(self.d["wide"]["parts"][at], role)
        acts = s["actions"]
        pick = self.pick[1] if self.pick is not None and self.pick[0] == n else -1
        where = _place(acts, kind, pick)
        lines_before = any(P.row_kind(x) in P.LINE_KINDS for x in acts[:where])
        a = P.new_row(kind, delay=1.0 if kind in P.LINE_KINDS and lines_before else 0.0)
        if kind == "say":                   # heard as far as the builder's own aloud lines (stock 80092's)
            a["extent"] = float(D.SAY_EXTENT)
        if kind in ("motion", "force_motion"):      # an animation the server can play: the first offered (Bow)
            a["motion"] = next(iter(_MOTIONS.values()))
        if kind == "give":
            a.update(weenie_Class_Id=0, stack_Size=1)
        acts.insert(where, a)
        self.pick = (n, where)
        self._done()
        self.pick = (self._index_of(s), acts.index(a))
        self._show_pick()
        return a

    def _index_of(self, s):
        return next((i for i, x in enumerate(self.lists) if x[1] is s), 0)

    def remove_row(self):
        a = self.picked()
        if a is None or P.row_kind(a) in (P.CONTROL_ROW, P.OTHER) or id(a) in self._reward_rows():
            return False
        n, r = self.pick
        key, s, at, role, _rows = self.lists[n]
        del s["actions"][r]
        if s["actions"]:
            self.pick = (n, min(r, len(s["actions"]) - 1))
        else:
            self._drop_set(key, s)
            self.pick = None
        self._done()
        return True

    def _drop_set(self, key, s):
        """A set left with no row is not written, as the builder leaves out a branch with
        nothing to do (a reply the pattern needs never empties: its working rows stay)."""
        sets = self.d["wide"]["parts"][key[1]]["sets"] if key[0] == "part" else self.d["wide"].get("sets") or []
        if any(x is s for x in sets):
            sets.remove(s)

    def move_row(self, step):
        to = self._neighbour(step)
        a = self.picked()
        if to is None or a is None or P.row_kind(a) in (P.CONTROL_ROW, P.OTHER):
            return False
        n, r = self.pick
        acts = self.lists[n][1]["actions"]
        acts[r], acts[to] = acts[to], acts[r]
        self.pick = (n, to)
        self._done()
        return True

    def choose_row_item(self):
        a = self.picked()
        if a is None or P.row_kind(a) != "give":
            return None
        got = self.ask_wcid("The item given")
        if not got:
            return None
        self.wcid.setText(str(int(got)))
        self._set("weenie_Class_Id", int(got))
        return int(got)

    # ---- the part's settings -------------------------------------------------------------------
    def _name_typed(self, text):
        if self.filling or self.d is None:
            return False
        why = D.rename_part(self.d, self.at, text, self.names)
        name = self.d["wide"]["parts"][self.at]["names"].get("quest", "")
        said = f"Written as {name}." if not why and text.strip() != name else ""
        self._done(why or "")
        if said:
            self.name_said.setText((said + " " + self.name_said.text()).strip())
            self.name_said.setVisible(True)
        return not why

    def _hours_set(self, *_a):
        if self.filling or self.d is None:
            return False
        hours = self.again_hours.value() if self.again_after.isChecked() else 0
        ok = D.set_part_hours(self.d, self.at, hours)
        self._done()
        return ok

    def _count_set(self, n):
        if self.filling or self.d is None:
            return False
        ok = D.set_part_count(self.d, self.at, n)
        self._done()
        return ok

    def _kills_set(self, n):
        if self.filling or self.d is None:
            return False
        ok = D.set_part_kills(self.d, self.at, n)
        self._done()
        return ok

    def choose_item(self, wcid=None):
        """The item handed in, picked (or `wcid`)."""
        if self.d is None:
            return None
        if wcid is None:
            wcid = self.ask_wcid("The item handed in")
        if not wcid:
            return None
        ok = D.set_part_item(self.d, self.at, int(wcid))
        self._done()
        return int(wcid) if ok else None

    # ---- a new quest's first row (the screens' `Extras`) ------------------------------------
    def add_to_role(self, role, kind):
        """A row added to the shown part's reply `role` (a role the part has, or one it has
        no set for yet): the row, or None when the part has no such reply."""
        n = next((i for i, x in enumerate(self.lists) if x[3] == role and x[2] == self.at), None)
        if n is None:
            return None
        self.pick = (n, -1)
        return self.add_row(kind, n)


def _place(acts, kind, pick):
    """Where a new row goes in a set's list (module docstring)."""
    end = len(acts)
    while end and P.row_kind(acts[end - 1]) == P.CONTROL_ROW and acts[end - 1].get("type") in P.BRANCH_OF:
        end -= 1                      # a check that ends the set stays last
    if 0 <= pick < len(acts):
        return min(pick + 1, end) if pick < end else end
    kinds = [P.row_kind(a) for a in acts]
    if kind in P.LINE_KINDS:
        last = max((i for i, k in enumerate(kinds[:end]) if k in P.LINE_KINDS), default=None)
        if last is not None:
            return last + 1
        first = next((i for i, k in enumerate(kinds[:end]) if k in (P.CONTROL_ROW, "give", "xp", "xp_alone",
                                                                  "level_xp", "luminance")), None)
        return first if first is not None else end
    if kind in ("xp", "xp_alone", "level_xp", "luminance"):
        give = next((i for i, k in enumerate(kinds[:end]) if k == "give"), None)
        return give if give is not None else end
    return end


def _delta_words(seconds):
    if seconds <= 0:
        return "at once"
    for size, word in ((86400, "day"), (3600, "hour"), (60, "minute")):
        if seconds % size == 0:
            n = seconds // size
            return f"after {n} {word}{'s' if n != 1 else ''}"
    return f"after {seconds} seconds"


def _set_tip(s):
    f = s["fields"]
    words = D.CATEGORY_WORDS.get(f.get("category"), f"category {f.get('category')}")
    if f.get("quest"):
        words += f" \"{f['quest']}\""
    if f.get("weenie_Class_Id"):
        words += f", WCID {f['weenie_Class_Id']}"
    return words


def _plain_words(s):
    c = s["fields"].get("category")
    if c == D.C_USE:
        return "When clicked"
    if c == D.C_HEARTBEAT:
        return "Now and then, aloud (picked at random)"
    return D.CATEGORY_WORDS.get(c, f"category {c}")
