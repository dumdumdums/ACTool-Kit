"""The NPC Builder's "Advanced" tab: the advanced emote editor's screen. Any weenie's
emotes - an NPC's, a marker's, a chest's, a portal's - as one indented outline, every
part of it editable, saved back with nothing else altered (`core/emotetree.py`,
`core/emotewords.py`, whose docstrings have the ACE lines behind every word).

The
layout he picked from a mock-up:

* **A header line**: the weenie's name and WCID, how many triggers and sets; for one of
  Base ACE's, a small note "Base ACE: saves into your project, same WCID".
* **Over the outline**: "+ trigger", "+ line", "+ reward", "+ test", "+ other", "Up",
  "Down", "Remove" - each "+" a menu of the kinds it adds, in plain words, ACE's name in
  each one's tooltip.
* **The outline**, one indented list (a tree view drawn as an outline): each trigger in
  bold; chance-picked replies with their odds; each test's branches indented under it
  ("If done, and not ready to be done again", "If done 5 to 99,999 times"...); a set
  reached from two places shown at both, marked shared; the sets nothing reaches
  gathered at the foot ("Never reached: N sets"); each row tagged by its kind with a
  small coloured tag: lines purple, rewards and other actions green, tests and quest
  marks grey.
* **Under the outline, the picked row's boxes**: its kind (a drop-down of the kinds that
  fit), its words or values in plain words (an item by name with "Choose…", a spell by
  name with "Choose…", a quest name, amounts), "Wait before it" in seconds.
* "Save its emotes" shows what will be written first, as the panel's other saves do
  (`confirm`); Edit ▸ "Undo" steps back through the core's trees (every edit is a new
  Tree); opening another weenie lets this one go, asking first when there are changes
  ("Stop editing" is gone).

**Where the work happens.** All on the window thread: a weenie is opened when asked
(the largest of Base ACE's, 9149 Master Yado, 685 KB, in 46-74ms, its outline in
16-18ms), and the outline is worked out again after each edit and drawn. The
outline's rows are made at once except where a set is shown a second time: there its
row is folded, and its rows are made only when it is opened (`_adv_lazy`), so a
weenie that shares its sets widely draws each set once. A value typed into a box is
applied a moment after the typing stops (`PAUSE_MS`) and redraws only its own row;
a burst of typing in one box is one step of Undo.

Words on screen are for someone who has never seen ACE's SQL: ACE's names are in
tooltips, never on a row. Every question goes through an attribute a test replaces:
`confirm` (the panel's), `adv_ask_keep`, `adv_ask_text`, `adv_ask_kind`,
`adv_ask_trigger`, `adv_ask_wcid`, `adv_ask_spell` and `adv_chooser`.
"""
import dataclasses
import html
import os

from PySide6.QtCore import QEvent, QFile, QObject, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QIcon, QIntValidator, QPainter, QPixmap, QRegularExpressionValidator
from PySide6.QtCore import QRegularExpression
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
                               QHeaderView, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu,
                               QMessageBox, QPushButton, QSplitter, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
                               QWidget)

from core.fileact import FileRow
from core import emotefiles
from core import emotetree as T
from core import emotewords as W
from core import rightclick
from core import settings
from core import weenielist as wl
from core.enums._generated import ENUMS
from core.roomy import Flow, loose, narrow, scrolling

ADVANCED_TAB = "Advanced"
OPEN_WEENIE = "Open a weenie…"
SAVE_EMOTES = "Save its emotes"
STOP_EMOTES = "Stop editing"
UNDO = "Undo"
BASE_NOTE = "Base ACE: saves into your project, same WCID"
NOTHING_OPEN = ("This tab edits the emotes of a weenie opened with File \u25b8 " + OPEN_WEENIE + " (Ctrl+O), not of the "
                "NPC shown on the other tabs (the Actions tab writes that one's). No weenie is open, so there is "
                "nothing to edit here yet.")
NOTHING_YET = "Nothing yet: \"+ line\", \"+ reward\", \"+ test\" or \"+ other\" adds the first."
SHOWN_ABOVE = "the same set as shown in full above"
LOOPS = "goes back round to a set above, so it is not shown again here"
PICK_FIRST = "Pick a row in the outline first: what is added goes after the row picked, or into the reply picked."
PAUSE_MS = 300
K = "panel.npcs.adv."
GREY = "#808080"

# ---- the kinds, in words, ACE's name in each tooltip -------------------------------------------
LINE, REWARD, ACTION, TEST, QUEST = "line", "reward", "action", "test", "quest"
TAG_COLOURS = {LINE: "#7a3fb0", REWARD: "#2e8b57", ACTION: "#2e8b57", TEST: "#707070", QUEST: "#707070"}
KIND_WORDS = {
    # lines
    "Tell": "To the player", "Say": "Said aloud", "DirectBroadcast": "A system message to the player",
    "TextDirect": "A direct text to the player", "LocalBroadcast": "A system message to everyone near",
    "WorldBroadcast": "A message to every player in the world", "FellowBroadcast":
        "A system message to the player's fellowship", "TellFellow": "To the player's fellowship",
    "PopUp": "A pop-up window to the player", "AdminSpam": "On the admin channel",
    "Act": "A line shown to everyone near",
    # rewards
    "Give": "Gives an item", "AwardXP": "XP, shared with the fellowship", "AwardNoShareXP": "XP, that player alone",
    "AwardLevelProportionalXP": "XP by level", "AwardLuminance": "Luminance", "AwardSkillXP": "Skill XP",
    "AwardLevelProportionalSkillXP": "Skill XP by rank", "AwardSkillPoints": "Skill ranks",
    "AwardTrainingCredits": "Skill credits", "CreateTreasure": "A random item (treasure)",
    "AddCharacterTitle": "A title", "TeachSpell": "Teaches a spell", "AddContract": "A contract",
    "Enlightenment": "Enlightenment",
    # tests
    "InqQuest": "Checks a quest", "InqMyQuest": "Checks a quest of its own",
    "InqFellowQuest": "Checks the fellowship's quest", "InqQuestSolves": "Checks how many times a quest is done",
    "InqMyQuestSolves": "Checks how many times a quest of its own is done",
    "InqQuestBitsOn": "Checks a quest's bits are on", "InqQuestBitsOff": "Checks a quest's bits are off",
    "InqMyQuestBitsOn": "Checks bits of a quest of its own are on",
    "InqMyQuestBitsOff": "Checks bits of a quest of its own are off",
    "UpdateQuest": "Marks a quest done if it can be, and tests that",
    "UpdateMyQuest": "Marks a quest of its own done if it can be, and tests that",
    "UpdateFellowQuest": "Marks the fellowship's quest done if it can be, and tests that",
    "InqOwnsItems": "Checks the player has items", "InqPackSpace": "Checks the player's pack has room",
    "InqContractsFull": "Checks the player's contract list is full", "InqYesNo": "Asks the player yes or no",
    "InqEvent": "Checks an event is running", "InqFellowNum": "Checks the fellowship's size",
    "InqNumCharacterTitles": "Checks how many titles the player has",
    "InqIntStat": "Checks a number property", "InqInt64Stat": "Checks a large number property",
    "InqFloatStat": "Checks a decimal property", "InqBoolStat": "Checks a yes-or-no property",
    "InqStringStat": "Checks a text property", "InqAttributeStat": "Checks an attribute",
    "InqRawAttributeStat": "Checks an attribute (its base)", "InqSecondaryAttributeStat": "Checks a vital",
    "InqRawSecondaryAttributeStat": "Checks a vital (its base)", "InqSkillStat": "Checks a skill",
    "InqRawSkillStat": "Checks a skill (its base)", "InqSkillTrained": "Checks a skill is trained",
    "InqSkillSpecialized": "Checks a skill is specialized", "Goto": "Goes on to a set",
    # quest marks
    "StampQuest": "Marks a quest done", "StampMyQuest": "Marks a quest of its own done",
    "StampFellowQuest": "Marks the fellowship's quest done", "EraseQuest": "Clears a quest",
    "EraseMyQuest": "Clears a quest of its own", "IncrementQuest": "Counts a quest up",
    "DecrementQuest": "Counts a quest down", "IncrementMyQuest": "Counts a quest of its own up",
    "DecrementMyQuest": "Counts a quest of its own down", "SetQuestCompletions": "Sets a quest's count",
    "SetMyQuestCompletions": "Sets the count of a quest of its own", "SetQuestBitsOn": "Turns a quest's bits on",
    "SetQuestBitsOff": "Turns a quest's bits off", "SetMyQuestBitsOn": "Turns bits of a quest of its own on",
    "SetMyQuestBitsOff": "Turns bits of a quest of its own off",
    # moves and animations
    "Motion": "An animation", "ForceMotion": "An animation on the player", "TurnToTarget": "Turns to the player",
    "Turn": "Turns to a heading", "Move": "Walks to a place near home", "MoveHome": "Walks back home",
    "MoveToPos": "Walks to a place", "ResetHomePosition": "Makes where it stands its home",
    "PhysScript": "Plays an effect", "Sound": "Plays a sound",
    # spells
    "CastSpell": "Casts a spell", "CastSpellInstant": "Casts a spell at once",
    "PetCastSpellOnOwner": "A pet casts a spell on its owner",
    # on the player
    "TeleportTarget": "Sends the player somewhere", "SetSanctuaryPosition": "Binds the player's lifestone",
    "TakeItems": "Takes items from the player", "SpendLuminance": "Takes luminance from the player",
    "InflictVitaePenalty": "Gives the player vitae", "RemoveVitaePenalty": "Takes the player's vitae away",
    "SetIntStat": "Sets a number property", "SetInt64Stat": "Sets a large number property",
    "SetFloatStat": "Sets a decimal property", "SetBoolStat": "Sets a yes-or-no property",
    "IncrementIntStat": "Raises a number property", "DecrementIntStat": "Lowers a number property",
    "UntrainSkill": "Untrains a skill", "RemoveContract": "Takes a contract away",
    "StartBarber": "Opens the barber window", "LockFellow": "Locks the player's fellowship",
    # itself and the world
    "Activate": "Activates what it is linked to", "Generate": "Tells its generator to make",
    "LocalSignal": "Sends a signal", "StartEvent": "Starts an event", "StopEvent": "Stops an event",
    "DeleteSelf": "Removes itself", "KillSelf": "Kills itself", "OpenMe": "Opens itself",
    "CloseMe": "Closes itself", "BLog": "Writes to the server's log",
}
LINES = ("Tell", "Say", "DirectBroadcast", "LocalBroadcast", "TextDirect", "TellFellow", "FellowBroadcast",
         "WorldBroadcast", "PopUp", "Act", "AdminSpam")
REWARDS = ("Give", "AwardXP", "AwardNoShareXP", "AwardLevelProportionalXP", "AwardLuminance", "AwardSkillXP",
           "AwardLevelProportionalSkillXP", "AwardSkillPoints", "AwardTrainingCredits", "CreateTreasure",
           "AddCharacterTitle", "TeachSpell", "AddContract", "Enlightenment")
QUEST_MARKS = ("StampQuest", "StampMyQuest", "StampFellowQuest", "EraseQuest", "EraseMyQuest", "IncrementQuest",
               "DecrementQuest", "IncrementMyQuest", "DecrementMyQuest", "SetQuestCompletions",
               "SetMyQuestCompletions", "SetQuestBitsOn", "SetQuestBitsOff", "SetMyQuestBitsOn", "SetMyQuestBitsOff")
TEST_GROUPS = (
    ("Quests", ("InqQuest", "InqQuestSolves", "InqQuestBitsOn", "InqQuestBitsOff", "UpdateQuest", "InqMyQuest",
                "InqMyQuestSolves", "InqMyQuestBitsOn", "InqMyQuestBitsOff", "UpdateMyQuest", "InqFellowQuest",
                "UpdateFellowQuest")),
    ("The player's items and answers", ("InqOwnsItems", "InqPackSpace", "InqYesNo", "InqContractsFull",
                                        "InqNumCharacterTitles", "InqFellowNum")),
    ("The player's properties and skills", ("InqIntStat", "InqInt64Stat", "InqFloatStat", "InqBoolStat",
                                            "InqStringStat", "InqAttributeStat", "InqRawAttributeStat",
                                            "InqSecondaryAttributeStat", "InqRawSecondaryAttributeStat",
                                            "InqSkillStat", "InqRawSkillStat", "InqSkillTrained",
                                            "InqSkillSpecialized")),
    ("Events and sets", ("InqEvent", "Goto")),
)
OTHER_GROUPS = (
    ("Quest marks", QUEST_MARKS),
    ("Moves and animations", ("Motion", "ForceMotion", "TurnToTarget", "Turn", "Move", "MoveHome", "MoveToPos",
                              "ResetHomePosition", "PhysScript", "Sound")),
    ("Spells", ("CastSpell", "CastSpellInstant", "PetCastSpellOnOwner")),
    ("On the player", ("TeleportTarget", "SetSanctuaryPosition", "TakeItems", "SpendLuminance",
                       "InflictVitaePenalty", "RemoveVitaePenalty", "SetIntStat", "SetInt64Stat", "SetFloatStat",
                       "SetBoolStat", "IncrementIntStat", "DecrementIntStat", "UntrainSkill", "RemoveContract",
                       "StartBarber", "LockFellow")),
    ("Itself and the world", ("Activate", "Generate", "LocalSignal", "StartEvent", "StopEvent", "DeleteSelf",
                              "KillSelf", "OpenMe", "CloseMe", "BLog")),
)
MENUS = {"line": ((None, LINES),), "reward": ((None, REWARDS),), "test": TEST_GROUPS, "other": OTHER_GROUPS}
ADD_WORDS = {"trigger": "+ trigger", "line": "+ line", "reward": "+ reward", "test": "+ test", "other": "+ other"}
ADD_TIPS = {"trigger": "Add something that starts a chain: being clicked, given an item, hearing words, dying...",
            "line": "Add a line it says: to the player, aloud, a system message...",
            "reward": "Add a reward: an item, XP, luminance, a title...",
            "test": "Add a test: its branches, \"if\" and \"if not\", come with it, empty.",
            "other": "Add anything else: quest marks, animations, spells, what it does to the player or itself."}
# the triggers ACE runs on an event, in the order offered (EmoteCategory names; `core.emotewords.ROOT_LINES`)
TRIGGERS = ("Use", "Give", "Refuse", "HearChat", "ReceiveTalkDirect", "ReceiveLocalSignal", "Vendor", "HeartBeat",
            "Generation", "Death", "KillTaunt", "Taunt", "WoundedTaunt", "NewEnemy", "Scream", "Homesick",
            "ReceiveCritical", "ResistSpell", "Portal", "Activation", "PickUp", "Drop", "Wield", "UnWield")
VENDOR_KINDS = ((1, "When its shop is opened"), (2, "When its shop is closed"),
                (3, "When a player sells it something"), (4, "When a player buys something from it"),
                (5, "With every shop line"))
PHRASED = {"HearChat": ("Words it hears", "The words a player near it says (empty: anything)"),
           "ReceiveTalkDirect": ("Words of the tell", "The words of a tell sent to it (empty: any tell)"),
           "ReceiveLocalSignal": ("Signal", "The name of the signal it hears")}
TESTS = frozenset(T.BRANCHES)
# the columns shown as a drop-down of a named list, and the list
ENUM_COLS = {"motion": "MotionCommand", "p_Script": "PlayScript", "sound": "Sound",
             "destination_Type": "DestinationType", "palette": "PaletteTemplate"}
BOOL_COLS = frozenset(("display", "try_To_Bond"))
FLOAT_COLS = frozenset(("extent", "shade", "percent", "min_Dbl", "max_Dbl", "origin_X", "origin_Y", "origin_Z",
                        "angles_W", "angles_X", "angles_Y", "angles_Z", "min_Health", "max_Health", "probability"))
NULLABLE = frozenset(("min", "max", "min_64", "max_64", "min_Dbl", "max_Dbl"))
# ACE's own name of each column, for its tooltip (the weenie_properties_emote_action table's)
ACE_COLUMN = {c: c for c in T.ACTION_COLUMNS}
# a Say's two tooltips, in plain words with ACE's name last (the Actions tab's way)
SAY_KIND_TIP = "Speech every player within the distance below hears. (Say)"
SAY_EXTENT_TIP = "Speech every player within this distance hears. (Say, extent)"
# the by-level rewards' Percent, shown as a percent
PERCENT_TIP = {
    "AwardLevelProportionalXP": "Percent of the XP the player needs from their level to the next: 100 is a whole "
                                "level, 10 a tenth. Written as ACE reads it, 1 for 100 %. (percent)",
    "AwardLevelProportionalSkillXP": "Percent of the skill XP the skill needs to its next rank: 100 is a whole "
                                     "rank. Written as ACE reads it, 1 for 100 %. (percent)"}


def tag_of(name):
    """A type's tag: LINE, REWARD, TEST, QUEST or ACTION."""
    if name in LINES:
        return LINE
    if name in REWARDS:
        return REWARD
    if name in TESTS:
        return TEST
    if name in QUEST_MARKS:
        return QUEST
    return ACTION


def fits(name):
    """The kinds a step of type `name` may be changed to: those of its own menu, a test's
    only those with the same branches (so no branch set is left behind)."""
    if name in TESTS:
        same = T.BRANCHES[name]
        return [t for _g, ts in TEST_GROUPS for t in ts if T.BRANCHES[t] == same]
    for groups in (MENUS["line"], MENUS["reward"], OTHER_GROUPS):
        for _g, ts in groups:
            if name in ts:
                return list(ts)
    return [name]                                     # a kind ACE does nothing for, read from a file: itself


def kind_words(name):
    return KIND_WORDS.get(name, name)


class _OnResize(QObject):
    """Calls `fn` when `widget` is resized: the boxes pane is fitted again to the height there is."""

    def __init__(self, widget, fn):
        super().__init__(widget)
        self.fn = fn
        widget.installEventFilter(self)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Resize:
            self.fn()
        return False


class _Lookup:
    """Names looked up in several maps in turn, without copying them together."""

    def __init__(self, *maps):
        self.maps = [m for m in maps if m]

    def get(self, key, default=None):
        for m in self.maps:
            v = m.get(key)
            if v:
                return v
        return default

    def __bool__(self):
        return bool(self.maps)


def _label(text, parent):
    lab = loose(QLabel(text, parent))
    lab.setWordWrap(True)
    return lab


def _quoted(text):
    return W.quoted(text)


class AdvancedTab:
    """The Advanced tab, mixed into the panel: `self.adv_tree` is the core's Tree open
    here (or None), `self.adv_undo` the trees before it."""

    def _advanced_state(self):
        self.adv_tree = None
        self.adv_undo = []
        self.adv_outline = None
        self.adv_last_key = None          # the box a burst of typing is in: one Undo step for the burst
        self.adv_pending = None           # (key, apply) typed and not yet applied
        self.adv_meta = {}                # item number -> (role, path)
        self.adv_by_role = {}             # role -> [items]
        self.adv_items = {}               # item number -> item
        self.adv_lazy = {}                # item number -> (Choice, path): a set shown again, its rows made when opened
        self.adv_shown = set()
        self.adv_folded = set()           # paths he folded
        self.adv_opened = set()           # paths of sets shown again that he opened
        self.adv_filling = False
        self.adv_role = None              # the role the boxes are for
        self.adv_fields = {}              # column -> its box (for tests)
        self.adv_n = 0
        self._adv_tags = {}
        # the questions: a test puts its own in their place
        self.adv_ask_keep = self._adv_keep_dialog
        self.adv_ask_text = self._adv_text_dialog
        self.adv_ask_kind = self._adv_kind_menu
        self.adv_ask_trigger = self._adv_trigger_menu
        self.adv_ask_wcid = lambda title: self._choose_item(title)
        self.adv_ask_spell = self._adv_spell_dialog
        self.adv_chooser = self._adv_choose_weenie
        self.adv_timer = QTimer()
        self.adv_timer.setSingleShot(True)
        self.adv_timer.setInterval(PAUSE_MS)
        self.adv_timer.timeout.connect(self._adv_flush)

    # ---- the tab ---------------------------------------------------------------------
    def _advanced_tab(self):
        page = QWidget()
        self.adv_page = page
        v = QVBoxLayout(page)
        v.setSpacing(6)
        # Open a weenie… is a row of File and Undo one of Edit while this tab is shown; "Stop editing" is gone ("get rid of them entirely"): opening another asks first
        self.adv_open_btn = FileRow(OPEN_WEENIE, page, lambda: self.adv_open(),
                                    tip="Pick one of the current project's weenies, or one of Base ACE's, to edit its "
                                    "emotes here. Base ACE's are saved into the project under the same WCID.")
        self.adv_undo_btn = FileRow(UNDO, page, lambda: self.adv_undo_last(),
                                    tip="Take back the last change made here.")
        # "Save its emotes" is a row of File while this tab is shown
        self.adv_save_btn = FileRow(SAVE_EMOTES, page, lambda: self.save_emotes(),
                                    tip="Write its emotes: says what will be written and asks first.")
        self.adv_head = _label(NOTHING_OPEN, page)
        self.adv_head.setTextFormat(Qt.RichText)
        v.addWidget(self.adv_head)
        self.adv_note = _label("", page)
        small = QFont(self.adv_note.font())
        small.setPointSizeF(max(6.0, small.pointSizeF() * 0.9))
        self.adv_note.setFont(small)
        self.adv_note.setStyleSheet("color: #b05000;")
        self.adv_note.hide()
        v.addWidget(self.adv_note)
        self.adv_said = _label("", page)
        v.addWidget(self.adv_said)
        row = QWidget(page)
        f = Flow(row, gap=3)
        self.adv_btns = {}
        for g in ("trigger", "line", "reward", "test", "other"):
            b = QPushButton(ADD_WORDS[g], row)
            b.setToolTip(ADD_TIPS[g])
            b.clicked.connect(lambda _c=False, g_=g: self.adv_add(g_))
            f.addWidget(b)
            self.adv_btns[g] = b
        for key, words, tip, slot in (("up", "Up", "Move the row picked up one, in its set.", lambda: self.adv_move(-1)),
                                      ("down", "Down", "Move the row picked down one, in its set.",
                                       lambda: self.adv_move(1)),
                                      ("remove", "Remove", "Take the row picked away: a row, a reply, a trigger. "
                                       "Asks about sets only it leads to.", lambda: self.adv_remove())):
            b = QPushButton(words, row)
            b.setToolTip(tip)
            b.clicked.connect(lambda _c=False, s=slot: s())
            f.addWidget(b)
            self.adv_btns[key] = b
        v.addWidget(row)
        self.adv_split = QSplitter(Qt.Vertical, page)
        self.adv_view = QTreeWidget(self.adv_split)
        self.adv_view.setHeaderHidden(True)
        self.adv_view.setColumnCount(1)
        self.adv_view.setUniformRowHeights(True)
        self.adv_view.setTextElideMode(Qt.ElideRight)
        self.adv_view.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.adv_view.setSelectionMode(QAbstractItemView.SingleSelection)
        self.adv_view.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.adv_view.header().setStretchLastSection(True)
        self.adv_view.setMinimumWidth(80)
        self.adv_view.setMinimumHeight(self.adv_view.fontMetrics().height() * 4)
        self.adv_view.setIndentation(16)
        self.adv_view.currentItemChanged.connect(self._adv_picked)
        rightclick.attach(self.adv_view, self._adv_right_rows)
        self.adv_view.itemExpanded.connect(self._adv_expanded)
        self.adv_view.itemCollapsed.connect(self._adv_collapsed)
        self.adv_boxes = QWidget()
        self.adv_box_lay = QVBoxLayout(self.adv_boxes)
        self.adv_box_lay.setContentsMargins(2, 2, 2, 2)
        self.adv_box_lay.setSpacing(4)
        self.adv_box_lay.addStretch(1)
        self.adv_box_area = scrolling(self.adv_boxes)
        self.adv_box_area.setMinimumHeight(self.adv_view.fontMetrics().height() * 3)
        self.adv_split.addWidget(self.adv_view)
        self.adv_split.addWidget(self.adv_box_area)
        self.adv_split.setStretchFactor(0, 1)         # the outline takes the height there is (about 290 pixels
        self.adv_split.setStretchFactor(1, 0)         # with space left under it); the boxes keep their own size
        self.adv_split.setChildrenCollapsible(False)
        self.adv_split.setSizes([360, 200])
        # the boxes pane is as tall as the picked row's boxes need, the outline the rest, until
        # he drags the bar himself (or has: the saved state is kept as it was)
        self.adv_dragged = bool(settings.restore_splitter(self.adv_split, K + "split"))
        self._adv_fitting = False
        self.adv_split.splitterMoved.connect(self._adv_bar_moved)
        self._adv_resized = _OnResize(self.adv_split, lambda: QTimer.singleShot(0, self._adv_fit_split))
        v.addWidget(self.adv_split, 1)
        self.tabs.addTab(page, ADVANCED_TAB)
        self.tabs.currentChanged.connect(self._adv_tab_shown)
        self._adv_state()

    def _adv_right_rows(self, hit):
        """The emote outline's right click (core/rightclick.py): Undo (Edit's row), on a row
        Up, Down and Remove, then the five "+" buttons - every one of the tab's own, in
        their own words; the "+" ones need no row, so empty space offers them too."""
        b = self.adv_btns
        rows = rightclick.from_rows(self.edit_rows, self.adv_undo_btn) + [None]
        if hit is not None:
            rows += [b["up"], b["down"], b["remove"], None]
        return rows + [b[g] for g in ("trigger", "line", "reward", "test", "other")]

    def _adv_bar_moved(self, *_a):
        if not self._adv_fitting:
            self.adv_dragged = True
        settings.keep_splitter(self.adv_split, K + "split")

    def _adv_fit_split(self):
        """The boxes pane as tall as the picked row's boxes need (never over half, never under
        its least), the outline taking all the rest: it was left about 290 pixels high with
        empty space under it. Left alone once he has dragged the bar."""
        if self.adv_dragged:
            return
        sizes = self.adv_split.sizes()
        total = sum(sizes)
        if total <= 0:
            return
        lay = self.adv_box_lay
        lay.activate()
        need = lay.totalHeightForWidth(max(self.adv_box_area.viewport().width(), 1)) if lay.hasHeightForWidth() \
            else lay.sizeHint().height()
        want = max(self.adv_box_area.minimumHeight(), min(need + 8, total // 2))
        if abs(sizes[1] - want) > 3:
            self._adv_fitting = True
            try:
                self.adv_split.setSizes([total - want, want])
            finally:
                self._adv_fitting = False

    def _adv_tab_shown(self, _i):
        """The tab shown: its least width measured again once it is drawn (a page never shown
        measures a few pixels narrower than it is, and the tabs are sized from it)."""
        if self.tabs.currentWidget() is self.adv_page:
            QTimer.singleShot(0, self._fit_tabs)
            QTimer.singleShot(0, self._adv_fit_split)

    # ---- opening ---------------------------------------------------------------------
    def _adv_project_names(self):
        """{WCID: name} of the current project's weenies, read from the project scan now (the one
        every panel shares), so a weenie any panel wrote a moment ago is named at once: `action_names`
        is made only when the Actions tab's shelf is, and misses what is written after."""
        project = self.projects.current_project() if self.projects is not None else None
        if project is None:
            return {}
        try:
            return {f.wcid: (f.name or f.class_name or "")
                    for f in (getattr(i, "found", i) for i in self.projects.survey.listed(project.name))}
        except Exception:                  # noqa: BLE001 - a project not read yet names nothing of its own
            return {}

    def _adv_names(self):
        """The names the words use: the project's and Base ACE's weenies (`action_names`, from the
        worker), then the shipped index; the shipped spell names; Base ACE's quests."""
        from core import baseace
        lk = self.lookups
        try:
            lib = baseace.library()
        except Exception:                  # noqa: BLE001 - no library: quests are not named, nothing else changes
            lib = None
        return W.Names(weenies=_Lookup(self._adv_project_names(), self.action_names,
                                       getattr(lk, "weenie_names", None) or {}),
                       spells=getattr(lk, "spell_names", None) or {}, lib=lib)

    def emotes_sent(self, req):
        """What the hand-off sends (`core.handoff.send_emotes`): a weenie to open here,
        {"wcid", "path"} or {"wcid", "base": True}. What it did, in words."""
        return self.open_emotes(path=req.get("path"), wcid=req.get("wcid"), base=bool(req.get("base")))

    def open_emotes(self, path=None, wcid=None, base=False):
        """Open a weenie's emotes here and show the tab: a file by `path`, or one of Base
        ACE's by `wcid` (`base`). What it did, in words."""
        from core import baseace
        from core.projects import norm
        self.tabs.setCurrentWidget(self.adv_page)
        t = self.adv_tree
        if t is not None and ((path and t.path and norm(t.path) == norm(path)) or
                              (not path and t.base and wcid is not None and int(wcid) == t.wcid)):
            return self._adv_say(f"{t.label} is open here already.")
        if not self._adv_may_leave():
            return self._adv_say(f"Not opened: {t.label}'s changes are kept, not saved.")
        editing = getattr(self, "editing", None)
        if path and editing is not None and getattr(editing, "path", None) and norm(editing.path) == norm(path):
            return self._adv_say(f"{editing.label} is open on the Actions tab: \"Stop editing\" there first, so one file "
                                 f"is not changed in two places.")
        names = self._adv_names()
        try:
            if path:
                new = T.open_file(path, self.lookups, names)
            elif base and wcid is not None:
                new = T.open_base(baseace.library(), int(wcid), self.lookups, names)
            else:
                return self._adv_say("Nothing to open: no file and no WCID.")
        except T.Refused as err:
            return self._adv_say(f"Not opened: {err}")
        self.adv_tree, self.adv_undo, self.adv_last_key, self.adv_pending = new, [], None, None
        self.adv_folded, self.adv_opened = set(), set()
        self.adv_role = None
        self._adv_fill()
        self._adv_state()
        if new.base:
            said = f"Opened {new.label}'s emotes from Base ACE" + (" (its PCAP supplement)" if new.pcap else "") + "."
        else:
            said = f"Opened {new.label}'s emotes: {new.path}."
        if not new.weenie.emotes:
            said += " It has no emotes yet: \"+ trigger\" adds the first."
        if new.note:
            said += (f" Its file does not come back unchanged through the toolkit ({new.note}): saved, it is "
                     f"rewritten in the toolkit's format.")
        return self._adv_say(said)

    def adv_open(self, wcid=None):
        """"Open a weenie…": one of the project's weenies or one of Base ACE's. What it did."""
        rows = self._adv_rows()
        if wcid is None:
            project = self.projects.current_project() if self.projects is not None else None
            note = ("Pick a weenie to edit its emotes: " + (f"project {project.name}'s first, then " if project else "")
                    + "Base ACE's. Base ACE's are saved into the current project under the same WCID.")
            wcid = self.adv_chooser(OPEN_WEENIE, rows, note)
        if wcid is None:
            return self._adv_say("Nothing was opened.")
        row = next((r for r in rows if r[0] == int(wcid)), None)
        if row is None:
            return self.open_emotes(wcid=int(wcid), base=True)
        if row[3] == wl.PROJECT:
            return self.open_emotes(path=row[4])
        return self.open_emotes(wcid=row[0], base=True)

    def _adv_rows(self):
        """[(wcid, name, "", source, path)]: the current project's weenies, then Base ACE's."""
        own = []
        project = self.projects.current_project() if self.projects is not None else None
        if project is not None:
            try:
                for i in self.projects.survey.listed(project.name):
                    f = getattr(i, "found", i)
                    own.append((f.wcid, f.name or f.class_name or "", "", wl.PROJECT, f.path))
            except Exception:              # noqa: BLE001 - a project not read yet lists nothing of its own
                own = []
        own.sort()
        have = {r[0] for r in own}
        return own + [(r[0], r[1], "", wl.BASE, "") for r in self.action_base if r[0] not in have]

    def _adv_choose_weenie(self, title, rows, note):
        """The window to pick a weenie from: a WCID, or None."""
        dlg = QDialog(self)
        dlg.setWindowTitle(title)
        v = QVBoxLayout(dlg)
        v.addWidget(_label(note, dlg))
        from .npcaction import ItemPick
        pick = ItemPick(12, dlg)
        pick.set_shelf(wl.Shelf([r[:4] for r in rows if r[3] == wl.PROJECT],
                                [r[:4] for r in rows if r[3] != wl.PROJECT]))
        got = []
        pick.taken.connect(lambda w: (got.append(w), dlg.accept()))
        v.addWidget(pick)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel, dlg)
        bb.accepted.connect(lambda: (got.append(pick.current()), dlg.accept()) if pick.current() else None)
        bb.rejected.connect(dlg.reject)
        v.addWidget(bb)
        dlg.resize(520, 440)
        if dlg.exec() != QDialog.Accepted or not got or got[0] is None:
            return None
        return int(got[0])

    def _adv_may_leave(self):
        """True when nothing would be lost by letting the open weenie go (asked when there
        are changes not saved)."""
        self._adv_flush()
        t = self.adv_tree
        if t is None or not t.changed:
            return True
        return bool(self.confirm(STOP_EMOTES, f"Forget the changes to {t.label}'s emotes? Nothing of them has been "
                                              f"written."))

    def stop_emotes(self, ask=True):
        """"Stop editing": the weenie let go. False when he says no."""
        if self.adv_tree is None:
            return True
        if ask and not self._adv_may_leave():
            return False
        label = self.adv_tree.label
        self.adv_tree, self.adv_undo, self.adv_pending, self.adv_last_key = None, [], None, None
        self.adv_role = None
        self._adv_fill()
        self._adv_state()
        self._adv_say(f"Stopped editing {label}'s emotes.")
        return True

    # ---- the outline --------------------------------------------------------------------
    def _adv_tag_size(self):
        """The tags' size in the outline's font, measured once a drawing; the view's icons
        made that size."""
        fm = self.adv_view.fontMetrics()
        size = QSize(max(fm.horizontalAdvance(x) for x in TAG_COLOURS) + 10, fm.height())
        if self.adv_view.iconSize() != size:
            self.adv_view.setIconSize(size)
        self._adv_wh = size
        return size

    def _adv_tag(self, tag):
        size = getattr(self, "_adv_wh", None) or self._adv_tag_size()
        w, h = size.width(), size.height()
        key = (tag, w, h)
        icon = self._adv_tags.get(key)
        if icon is None:
            pm = QPixmap(w, h)
            pm.fill(Qt.transparent)
            p = QPainter(pm)
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(TAG_COLOURS[tag]))
            p.drawRoundedRect(QRectF(0.5, 1, w - 1, h - 2), 4, 4)
            p.setPen(QColor("#ffffff"))
            p.setFont(self.adv_view.font())
            p.drawText(QRectF(0, 0, w, h), Qt.AlignCenter, tag)
            p.end()
            icon = QIcon(pm)
            self._adv_tags[key] = icon
        return icon

    def _adv_item(self, parent, words, role, path, tag=None, bold=False, grey=False, tip=""):
        it = QTreeWidgetItem(parent)
        it.setText(0, words)
        it.setToolTip(0, tip or words)
        self.adv_n += 1
        it.setData(0, Qt.UserRole, self.adv_n)
        self.adv_meta[self.adv_n] = (role, path)
        self.adv_items[self.adv_n] = it
        self.adv_by_role.setdefault(role, []).append(it)
        if tag is not None:
            it.setIcon(0, self._adv_tag(tag))
            it.setData(0, Qt.UserRole + 1, tag)
        if bold:
            font = QFont(self.adv_view.font())
            font.setBold(True)
            it.setFont(0, font)
        if grey:
            it.setForeground(0, QColor(GREY))
        return it

    def adv_meta_of(self, item):
        """(role, path) of an outline row."""
        return self.adv_meta.get(item.data(0, Qt.UserRole), (None, None)) if item is not None else (None, None)

    def _adv_fill(self, pick=None, keep_boxes=False):
        """Draw the open weenie's outline again (module docstring), keeping what was
        folded, opened and picked; `pick` a role to pick instead."""
        view = self.adv_view
        old = self.adv_meta_of(view.currentItem())
        self.adv_filling = True
        view.blockSignals(True)
        try:
            view.clear()
            self.adv_meta, self.adv_by_role, self.adv_lazy, self.adv_items = {}, {}, {}, {}
            t = self.adv_tree
            self.adv_outline = None
            if t is None:
                return
            o = T.outline(t)
            self.adv_outline = o
            self._adv_tag_size()
            shown = set()
            self.adv_shown = shown
            for tr in o.triggers:
                self._adv_trigger(tr, shown)
            reached = set(shown)
            never = [sid for sid in t.sids if sid not in reached]
            if o.apart:
                n = len(never)
                head = self._adv_item(view, f"Never reached: {n} set{'s' if n != 1 else ''}", ("apart_head",),
                                      (("a",),), bold=True,
                                      tip=f"{n} set{'s' if n != 1 else ''} nothing reaches: ACE never runs "
                                          f"{'them' if n != 1 else 'it'}. Each says why.")
                for a in o.apart:
                    self._adv_choice(head, a.choice, (("a",),), shown, apart=a.reason)
            view.expandAll()
            for n, (c, p) in list(self.adv_lazy.items()):
                it = self._adv_by_number(n)
                if it is None:
                    continue
                if p in self.adv_opened:
                    self._adv_fill_lazy(it)
                else:
                    it.setExpanded(False)
            for n, (role, p) in self.adv_meta.items():
                if p in self.adv_folded:
                    it = self._adv_by_number(n)
                    if it is not None:
                        it.setExpanded(False)
        finally:
            view.blockSignals(False)
            self.adv_filling = False
        target = None
        if pick is not None:
            target = self._adv_first(pick)
        if target is None and old[1] is not None:
            target = next((self._adv_by_number(n) for n, (r, p) in self.adv_meta.items() if p == old[1]), None)
            if target is None and old[0] is not None:
                target = self._adv_first(old[0])
        if target is not None:
            view.blockSignals(True)
            view.setCurrentItem(target)
            view.scrollToItem(target)
            view.blockSignals(False)
            role = self.adv_meta_of(target)[0]
            if keep_boxes and _box_key(role) == _box_key(self.adv_role):
                self.adv_role = role               # the same boxes, kept as they are being typed in
                self._adv_box_words(role)
            else:
                self._adv_show_boxes(role)
        else:
            self._adv_show_boxes(None)

    def _adv_by_number(self, n):
        return self.adv_items.get(n)

    def _adv_first(self, role):
        """The first row of a role; for a trigger asked by the id of a set in it, its row."""
        if role is None:
            return None
        if role[0] == "trigger_of":
            for r, items in self.adv_by_role.items():
                if r[0] == "trigger" and role[1] in r[2]:
                    return items[0]
            return None
        items = self.adv_by_role.get(role)
        return items[0] if items else None

    def adv_rows(self):
        """Every row of the outline, top to bottom: (depth, role, text, tag, bold, grey, folded)."""
        out = []

        def walk(it, depth):
            role, _p = self.adv_meta_of(it)
            if role is None:                           # the stand-in row of a set shown again, not opened yet
                return
            out.append((depth, role, it.text(0), it.data(0, Qt.UserRole + 1), it.font(0).bold(),
                        it.foreground(0).color().name() == QColor(GREY).name(), not it.isExpanded()
                        and it.childCount() > 0))
            for k in range(it.childCount()):
                walk(it.child(k), depth + 1)
        for k in range(self.adv_view.topLevelItemCount()):
            walk(self.adv_view.topLevelItem(k), 0)
        return out

    def _adv_trigger(self, tr, shown):
        sids = tuple(c.sid for c in tr.choices) + tuple(c.sid for b in tr.branches for c in b.choices)
        path = (("t", tr.key),)
        tip = tr.words + (f"\n{tr.note}" if tr.note else "") + f"\nACE: the {tr.name} sets" + (
            f" ({tr.where})" if tr.where else "")
        it = self._adv_item(self.adv_view, tr.words, ("trigger", tr.key, sids), path, bold=True, tip=tip)
        if tr.branches:                                # the weenie's own quest
            for b in tr.branches:
                role = ("ownbranch", tr.key, b.category, tuple(c.sid for c in b.choices))
                self._adv_branch(it, b, path, role, shown)
            return it
        self._adv_choices(it, tr.choices, tr.nothing_words, path, shown)
        return it

    def _adv_choices(self, parent, choices, nothing, path, shown):
        if len(choices) == 1 and choices[0].words == "Always" and not choices[0].shared and not choices[0].loop \
                and choices[0].sid not in shown:
            shown.add(choices[0].sid)
            self._adv_steps(parent, choices[0], path, shown)
        else:
            for c in choices:
                self._adv_choice(parent, c, path, shown)
        if nothing:
            self._adv_item(parent, nothing, ("nothing",), path + (("n",),), grey=True,
                           tip=nothing + ": the roll is above every set's probability (EmoteManager.cs:1546-1552).")

    def _adv_choice(self, parent, c, path, shown, apart=None):
        bits = []
        if apart is not None:
            f = c.fields
            q = f.get("quest")
            bits.append(f"A {W.category_name(f.get('category'))} set" + (f" for {_quoted(q)}" if q is not None else ""))
            bits.append(apart)
        else:
            bits.append(c.words)
        if c.shared:
            bits.append(f"shared: reached from {c.places} places")
        if c.loop:
            bits.append(LOOPS)
        again = c.sid in shown and not c.loop
        if again:
            bits.append(SHOWN_ABOVE)
        words = " - ".join(bits)
        p = path + (("c", c.sid),)
        role = ("apart", c.sid) if apart is not None else ("choice", c.sid)
        tip = words + f"\nACE: {W.category_name(c.fields.get('category'))}, probability {c.probability}"
        it = self._adv_item(parent, words, role, p, grey=c.dead or c.loop or apart is not None, tip=tip)
        if c.loop:
            return it
        if again:
            QTreeWidgetItem(it).setText(0, "…")
            self.adv_lazy[it.data(0, Qt.UserRole)] = (c, p)
            return it
        shown.add(c.sid)
        self._adv_steps(it, c, p, shown)
        return it

    def _adv_steps(self, parent, c, path, shown):
        if not c.steps:
            self._adv_item(parent, NOTHING_YET, ("empty", c.sid), path + (("e", c.sid),), grey=True)
            return
        for s in c.steps:
            p = path + (("s", s.sid, s.index),)
            line = W.LINES.get(s.name)
            tip = s.words + f"\nACE: {s.name}" + (f" (EmoteManager.cs:{line})" if line else "") + (
                f"\n{s.idle}" if s.idle else "")
            it = self._adv_item(parent, s.words, ("step", s.sid, s.index), p, tag=tag_of(s.name), grey=bool(s.idle),
                                tip=tip)
            for b in s.branches:
                role = ("branch", s.sid, s.index, b.category, tuple(x.sid for x in b.choices))
                self._adv_branch(it, b, p, role, shown)

    def _adv_branch(self, parent, b, path, role, shown):
        p = path + (("b", b.category),)
        words = b.words + (" - nothing: no set for it" if b.empty else "")
        tip = words + f"\nACE: the {b.name} sets" + (f" named {_quoted(b.key)}" if b.key is not None else
                                                    " (every one: the test asks no name)")
        it = self._adv_item(parent, words, role, p, grey=b.empty, tip=tip)
        if not b.empty:
            self._adv_choices(it, b.choices, b.nothing_words, p, shown)
        return it

    def _adv_fill_lazy(self, it):
        n = it.data(0, Qt.UserRole)
        got = self.adv_lazy.pop(n, None)
        if got is None:
            return
        c, p = got
        while it.childCount():
            it.removeChild(it.child(0))
        shown = set(self.adv_shown) - {c.sid}
        self._adv_steps(it, c, p, shown)
        it.setExpanded(True)

    def _adv_expanded(self, it):
        if self.adv_filling:
            return
        role, p = self.adv_meta_of(it)
        self.adv_folded.discard(p)
        if it.data(0, Qt.UserRole) in self.adv_lazy:
            self.adv_opened.add(p)
            self.adv_view.blockSignals(True)
            try:
                self._adv_fill_lazy(it)
            finally:
                self.adv_view.blockSignals(False)

    def _adv_collapsed(self, it):
        if self.adv_filling:
            return
        role, p = self.adv_meta_of(it)
        if p in self.adv_opened:
            self.adv_opened.discard(p)
        else:
            self.adv_folded.add(p)

    # ---- the header, the buttons -------------------------------------------------------------
    def _adv_say(self, text):
        self.adv_said.setText(text)
        self.adv_said.setToolTip(text)
        return text

    def _adv_state(self):
        """The header, the note and which buttons can be used."""
        t = self.adv_tree
        if t is None:
            self.adv_head.setText(html.escape(NOTHING_OPEN))
            self.adv_head.setToolTip("")
            self.adv_note.hide()
        else:
            o = self.adv_outline
            n_tr = len(o.triggers) if o is not None else 0
            n_sets = len(t.weenie.emotes)
            changed = " - changed, not saved" if t.changed else ""
            self.adv_head.setText(f"<b>{html.escape(t.label)}</b> - {n_tr} trigger{'s' if n_tr != 1 else ''}, "
                                  f"{n_sets} set{'s' if n_sets != 1 else ''}{changed}")
            self.adv_head.setToolTip(t.path or ("Base ACE's own, read-only there" +
                                                (" (from its PCAP supplement)" if t.pcap else "")))
            if t.base:
                self.adv_note.setText(BASE_NOTE + (" (from its PCAP supplement)" if t.pcap else ""))
                self.adv_note.setToolTip("Base ACE itself is never changed: saving writes a file of the same WCID "
                                         "into the current project, which replaces Base ACE's on your server once "
                                         "imported.")
            self.adv_note.setVisible(bool(t.base))
        on = t is not None
        self.adv_save_btn.setEnabled(on and (t.changed or t.base))
        self.adv_undo_btn.setEnabled(on and bool(self.adv_undo))
        for g in ("trigger", "line", "reward", "test", "other"):
            self.adv_btns[g].setEnabled(on)
        role = self.adv_role
        step = role is not None and role[0] == "step"
        if step and t is not None and role[1] in t.sids:
            n = len(t.actions(role[1]))
            self.adv_btns["up"].setEnabled(role[2] > 0)
            self.adv_btns["down"].setEnabled(role[2] < n - 1)
        else:
            self.adv_btns["up"].setEnabled(False)
            self.adv_btns["down"].setEnabled(False)
        self.adv_btns["remove"].setEnabled(on and role is not None and role[0] in (
            "step", "choice", "apart", "trigger", "branch", "ownbranch", "empty"))

    # ---- editing ----------------------------------------------------------------------
    def _adv_apply(self, make, pick=None, key=None, inplace=None):
        """Make one edit (`make(tree, branches)` returns the new Tree, `branches` None or
        the answer to an `Ask`), keep the old tree for Undo, and draw it. A refusal is
        said in words and changes nothing. The new Tree, or None."""
        self._adv_flush()
        t = self.adv_tree
        if t is None:
            self._adv_say("Nothing is open: File \u25b8 " + OPEN_WEENIE + " first.")
            return None
        try:
            try:
                new = make(t, None)
            except T.Ask as q:
                answer = self.adv_ask_keep(q.question)
                if answer not in (T.KEEP, T.DROP):
                    self._adv_say("Nothing was changed.")
                    return None
                new = make(t, answer)
        except T.Refused as err:
            self._adv_say(str(err))
            return None
        if new.weenie is t.weenie:
            self._adv_say(new.said or "Nothing changed.")
            return new
        if key is None or key != self.adv_last_key:
            self.adv_undo.append(t)
        self.adv_last_key = key
        self.adv_tree = new
        if inplace is not None:
            self._adv_redraw_step(*inplace)
        else:
            self._adv_fill(pick=pick(new) if callable(pick) else pick, keep_boxes=key is not None)
        self._adv_state()
        self._adv_say(new.said)
        return new

    def _adv_redraw_step(self, sid, index):
        """One step's rows drawn again where it stands (a value that changes only its own words)."""
        t = self.adv_tree
        a = t.actions(sid)[index]
        words = W.action_words(a, t.names, t.set(sid).fields)
        for it in self.adv_by_role.get(("step", sid, index), ()):
            tip = it.toolTip(0).split("\n", 1)
            it.setText(0, words)
            it.setToolTip(0, words + ("\n" + tip[1] if len(tip) > 1 else ""))
        self._adv_box_words(self.adv_role)

    def adv_undo_last(self):
        """"Undo": the tree before the last change."""
        self._adv_flush()
        if not self.adv_undo:
            return self._adv_say("Nothing to take back.")
        gone = self.adv_tree
        self.adv_tree = self.adv_undo.pop()
        self.adv_last_key = None
        self._adv_fill()
        self._adv_show_boxes(self.adv_role)
        self._adv_state()
        return self._adv_say(f"Taken back: {gone.said}" if gone is not None and gone.said else "Taken back.")

    def _adv_target(self):
        """Where an added row goes: (set id, place, or None for last), or ("branch", set id of
        the test, its place, the branch's category) for a branch with no set yet. Refused
        in words where the row picked leaves it open."""
        role = self.adv_role
        if role is None:
            raise T.Refused(PICK_FIRST)
        kind = role[0]
        if kind == "step":
            return role[1], role[2] + 1
        if kind in ("choice", "apart", "empty"):
            return role[1], None
        if kind == "trigger":
            if len(role[2]) == 1:
                return role[2][0], None
            raise T.Refused(f"This trigger has {len(role[2])} replies picked by chance: pick the one to add to.")
        if kind == "branch":
            if len(role[4]) == 1:
                return role[4][0], None
            if not role[4]:
                return ("branch", role[1], role[2], role[3])
            raise T.Refused(f"This branch has {len(role[4])} replies picked by chance: pick the one to add to.")
        if kind == "ownbranch":
            if len(role[3]) == 1:
                return role[3][0], None
            if not role[3]:
                raise T.Refused("This branch of its own quest has no set yet: one is made in the Weenie panel's "
                                "Script tab, or the Quest builder.")
            raise T.Refused(f"This branch has {len(role[3])} replies picked by chance: pick the one to add to.")
        raise T.Refused(PICK_FIRST)

    def adv_add(self, group, kind=None):
        """"+ trigger", "+ line", "+ reward", "+ test", "+ other": the kind asked (a menu),
        then added after the row picked or into the reply picked. The new Tree, or None."""
        self._adv_flush()
        if self.adv_tree is None:
            return self._adv_say("Nothing is open: File \u25b8 " + OPEN_WEENIE + " first.") and None
        if group == "trigger":
            return self.adv_add_trigger(kind)
        try:
            where = self._adv_target()
        except T.Refused as err:
            self._adv_say(str(err))
            return None
        if kind is None:
            kind = self.adv_ask_kind(group, self.adv_btns[group])
        if kind is None:
            return None
        test = kind in TESTS
        if where[0] == "branch":
            _b, sid, index, cat = where

            def make(t, _br):
                t1 = T.add_branch_set(t, sid, index, cat)
                made = t1.last
                t2 = (T.add_test if test else T.add_action)(t1, made, None, kind)
                return dataclasses.replace(t2, last=made, said=t1.said.split(" (")[0] + "; " + t2.said)
            return self._adv_apply(make, pick=lambda new: ("step", new.last, 0))
        sid, at = where

        def make(t, _br):
            return (T.add_test if test else T.add_action)(t, sid, at, kind)
        n = len(self.adv_tree.actions(sid))
        place = n if at is None else at
        return self._adv_apply(make, pick=("step", sid, place))

    def adv_add_trigger(self, category=None):
        """"+ trigger": what starts the chain, with what it needs (an item, words, a shop
        line), empty until a row is added."""
        if category is None:
            category = self.adv_ask_trigger(self.adv_btns["trigger"])
        if category is None:
            return None
        vendor = None
        if isinstance(category, tuple):
            category, vendor = category
        kw = {}
        if category in ("Give", "Refuse"):
            wcid = self.adv_ask_wcid("The item it is " + ("given" if category == "Give" else "offered"))
            if wcid is None:
                self._adv_say("No trigger was added: no item was picked.")
                return None
            kw["wcid"] = int(wcid)
        elif category in PHRASED:
            label, tip = PHRASED[category]
            text = self.adv_ask_text(ADD_WORDS["trigger"], tip)
            if text is None:
                self._adv_say("No trigger was added.")
                return None
            kw["quest"] = text.strip() or None
        elif category == "Vendor":
            kw["vendor_type"] = int(vendor or 1)
        elif category == "WoundedTaunt":
            kw.update(min_health=0.0, max_health=0.5)

        def make(t, _br):
            return T.add_trigger(t, category, **kw)
        return self._adv_apply(make, pick=lambda new: ("trigger_of", new.last))

    def adv_move(self, step):
        """"Up" and "Down": the step picked moved in its set."""
        self._adv_flush()
        role = self.adv_role
        if role is None or role[0] != "step":
            return self._adv_say("Pick a row to move: a reply, a branch or a trigger stays where it is.") and None
        sid, index = role[1], role[2]
        to = index + step
        if to < 0 or to >= len(self.adv_tree.actions(sid)):
            return None
        return self._adv_apply(lambda t, _b: T.move_action(t, sid, index, sid, to), pick=("step", sid, to))

    def adv_remove(self):
        """"Remove": the row picked taken away - a step, a reply, a trigger. Sets only it
        leads to are asked about (keep or take away too)."""
        self._adv_flush()
        role = self.adv_role
        t = self.adv_tree
        if t is None or role is None:
            return self._adv_say(PICK_FIRST) and None
        kind = role[0]
        if kind == "step":
            sid, index = role[1], role[2]
            n = len(t.actions(sid))
            after = ("step", sid, min(index, n - 2)) if n > 1 else None
            return self._adv_apply(lambda t_, b: T.remove_action(t_, sid, index, branches=b),
                                   pick=after or ("empty", sid))
        if kind in ("choice", "apart", "empty"):
            return self._adv_apply(lambda t_, b: T.remove_set(t_, role[1], branches=b))
        if kind == "trigger":
            return self._adv_apply(lambda t_, b: T.remove_trigger(t_, role[1], branches=b))
        sids = role[4] if kind == "branch" else role[3] if kind == "ownbranch" else ()
        if kind in ("branch", "ownbranch") and len(sids) == 1:
            return self._adv_apply(lambda t_, b: T.remove_set(t_, sids[0], branches=b))
        if kind in ("branch", "ownbranch") and sids:
            return self._adv_say(f"This branch has {len(sids)} replies picked by chance: pick the one to take "
                                 f"away.") and None
        return self._adv_say("Nothing here to take away.") and None

    # ---- the boxes under the outline --------------------------------------------------------
    def _adv_picked(self, cur, _prev=None):
        role, path = self.adv_meta_of(cur)
        if self.adv_pending is not None:
            self._adv_flush()                          # may draw the outline again: the row picked found anew
            it = next((self.adv_items[n] for n, (r, p) in self.adv_meta.items() if p == path), None)
            if it is not None and it is not self.adv_view.currentItem():
                self.adv_view.blockSignals(True)
                self.adv_view.setCurrentItem(it)
                self.adv_view.blockSignals(False)
            role = self.adv_meta_of(it)[0] if it is not None else None
        self.adv_last_key = None
        self._adv_show_boxes(role)
        self._adv_state()

    def _adv_clear_boxes(self):
        lay = self.adv_box_lay
        while lay.count():
            item = lay.takeAt(0)
            w = item.widget() if item is not None else None
            if w is not None:
                w.hide()
                w.deleteLater()

    def _adv_box_words(self, role):
        """The picked row's whole words, over its boxes."""
        lab = getattr(self, "adv_row_words", None)
        if lab is None:
            return
        items = self.adv_by_role.get(role) if role is not None else None
        text = items[0].text(0) if items else ""
        lab.setText(text)
        lab.setToolTip(text)

    def _adv_show_boxes(self, role):
        """The picked row's boxes (module docstring)."""
        self.adv_timer.stop()
        self.adv_pending = None
        self.adv_role = role
        self.adv_fields = {}
        self._adv_clear_boxes()
        lay = self.adv_box_lay
        box = self.adv_boxes
        t = self.adv_tree
        if t is None or role is None:
            self.adv_row_words = None
            if t is not None:
                lay.addWidget(_label("Pick a row of the outline: its boxes open here.", box))
            lay.addStretch(1)
            QTimer.singleShot(0, self._adv_fit_split)
            return
        self.adv_row_words = _label("", box)
        bold = QFont(self.adv_row_words.font())
        bold.setBold(True)
        self.adv_row_words.setFont(bold)
        lay.addWidget(self.adv_row_words)
        self._adv_box_words(role)
        why = ""
        items = self.adv_by_role.get(role)
        if items:
            tip = items[0].toolTip(0).split("\n")
            why = "\n".join(x for x in tip[1:] if not x.startswith("ACE:"))
        if why:
            lab = _label(why, box)
            lab.setStyleSheet(f"color: {GREY};")
            lay.addWidget(lab)
        kind = role[0]
        try:
            if kind == "step":
                self._adv_step_boxes(role[1], role[2])
            elif kind in ("choice", "apart"):
                self._adv_set_boxes(role[1], apart=kind == "apart")
            elif kind == "trigger":
                self._adv_trigger_boxes(role)
            elif kind == "branch":
                self._adv_branch_boxes(role)
            elif kind == "ownbranch":
                lay.addWidget(_label("Its own quest is its Quest property, set in the Weenie panel: this branch runs "
                                     "when it is picked up, opened or passed through.", box))
            elif kind == "empty":
                lay.addWidget(_label(NOTHING_YET, box))
        except T.Refused as err:                         # a set taken away meanwhile
            lay.addWidget(_label(str(err), box))
        lay.addStretch(1)
        QTimer.singleShot(0, self._adv_fit_split)

    def _adv_row(self, label, widget, tip=""):
        """A labelled box on a row of its own, wrapping."""
        r = QWidget(self.adv_boxes)
        f = Flow(r, gap=4)
        lab = QLabel(label, r)
        if tip:
            lab.setToolTip(tip)
            widget.setToolTip(tip)
        f.addWidget(lab)
        widget.setParent(r)
        f.addWidget(widget)
        self.adv_box_lay.addWidget(r)
        return r

    def _adv_text(self, value, width=None):
        e = QLineEdit()
        e.setText("" if value is None else str(value))
        if width:
            e.setMaximumWidth(width)
        e.setMinimumWidth(60)
        return e

    def _adv_typed(self, key, apply):
        """A box typed into: applied when the typing stops (`PAUSE_MS`), or when the box
        is left."""
        self.adv_pending = (key, apply)
        self.adv_timer.start()

    def _adv_flush(self):
        """Apply what was typed and not yet applied."""
        got = self.adv_pending
        if got is None:
            return None
        self.adv_pending = None
        self.adv_timer.stop()
        return got[1]()

    def _adv_hook(self, edit, key, apply):
        """A line box applied as typed: `apply(text)` after the pause, and when left."""
        edit.textEdited.connect(lambda text: self._adv_typed(key, lambda: apply(text)))
        edit.editingFinished.connect(lambda: self._adv_flush())

    def _adv_step_boxes(self, sid, index):
        t = self.adv_tree
        a = t.actions(sid)[index]
        name = W.type_name(a.get("type"))
        kinds = fits(name)
        combo = narrow(QComboBox())
        for k in kinds:
            combo.addItem(kind_words(k), k)
            combo.setItemData(combo.count() - 1, SAY_KIND_TIP if k == "Say" else f"ACE: {k}", Qt.ToolTipRole)
        combo.setCurrentIndex(kinds.index(name) if name in kinds else 0)
        combo.activated.connect(lambda i, c=combo: self._adv_set_kind(sid, index, c.itemData(i)))
        self._adv_row("Kind", combo, SAY_KIND_TIP if name == "Say" else f"ACE: {name}. The kinds that fit here.")
        self.adv_fields["type"] = combo
        for col, value, _words in W.values(a, t.names):
            self._adv_value_box(sid, index, a, name, col, value)

    def _adv_set_kind(self, sid, index, kind):
        a = self.adv_tree.actions(sid)[index]
        if W.type_name(a.get("type")) == kind:
            return None
        return self._adv_apply(lambda t, _b: T.set_value(t, sid, index, "type", kind), pick=("step", sid, index))

    def _adv_value(self, sid, index, col, value, test):
        """One value of a step: a test's name through `rename_branch` (its branch sets and
        every test asking it follow), anything else `set_value`."""
        key = ("v", sid, index, col)
        if test and col == "message":
            return self._adv_apply(lambda t, _b: T.rename_branch(t, sid, index, value), key=key,
                                   pick=("step", sid, index))
        inplace = None if test else (sid, index)
        return self._adv_apply(lambda t, _b: T.set_shown(t, sid, index, col, value), key=key, inplace=inplace,
                               pick=("step", sid, index))

    def _adv_value_box(self, sid, index, a, name, col, value):
        test = name in TESTS
        label = "Wait before it" if col == "delay" else W.column_words(col, name)
        pair = W.FOLDS.get(name, {}).get(col)
        tip = (SAY_EXTENT_TIP if (name == "Say" and col == "extent") else
               f"ACE: {col}, else {pair} (the same value, one box: written where the row holds it)" if pair else
               f"ACE: {ACE_COLUMN.get(col, col)}")
        if col == "percent" and name in W.PERCENT_SHOWN:
            tip = PERCENT_TIP.get(name, tip)
        if col == "delay":
            spin = QDoubleSpinBox()
            spin.setRange(0, 1000000)
            spin.setDecimals(3)
            spin.setSuffix(" s")
            spin.setValue(float(value or 0))
            spin.valueChanged.connect(lambda x: self._adv_typed(("v", sid, index, col),
                                                               lambda: self._adv_value(sid, index, col,
                                                                                       _seconds(x, value), test)))
            spin.editingFinished.connect(lambda: self._adv_flush())
            self._adv_row(label, spin, tip + ". Seconds it waits before this row, after the one above.")
            self.adv_fields[col] = spin
            return
        if col in ("message", "test_String"):
            e = self._adv_text(value)
            self._adv_hook(e, ("v", sid, index, col), lambda text: self._adv_value(sid, index, col, text, test))
            r = QWidget(self.adv_boxes)
            v = QVBoxLayout(r)
            v.setContentsMargins(0, 0, 0, 0)
            v.setSpacing(2)
            lab = QLabel(label, r)
            lab.setToolTip(tip)
            v.addWidget(lab)
            e.setParent(r)
            e.setToolTip(tip + (". In a line, %n is its name and %s the player's." if name in LINES else ""))
            v.addWidget(e)
            self.adv_box_lay.addWidget(r)
            self.adv_fields[col] = e
            return
        if col in ("weenie_Class_Id", "spell_Id"):
            e = self._adv_text(value, 120)
            e.setValidator(QIntValidator(0, 2147483647, e))
            said = loose(QLabel(W.value_words(col, value, a, self.adv_tree.names)))
            self._adv_hook(e, ("v", sid, index, col),
                           lambda text: self._adv_value(sid, index, col, int(text), test) if text.isdigit() else None)
            choose = QPushButton("Choose…")
            choose.setToolTip("Find the item by name or WCID, in the project and Base ACE." if col == "weenie_Class_Id"
                              else "Find the spell by name or number.")
            choose.clicked.connect(lambda: self._adv_choose(sid, index, col, test))
            r = self._adv_row("Item" if col == "weenie_Class_Id" else "Spell", e, tip)
            r.layout().addWidget(choose)
            said.setParent(r)
            r.layout().addWidget(said)
            self.adv_fields[col] = e
            self.adv_fields[col + ":choose"] = choose
            self.adv_fields[col + ":said"] = said
            return
        enum = (ENUM_COLS.get(col) or (W.stat_enum(name) if col == "stat" else None)
                or ("CharacterTitle" if (col, name) == ("amount", "AddCharacterTitle") else None))
        if enum:
            combo = narrow(QComboBox())
            members = sorted(ENUMS.get(enum, {}).items(), key=lambda kv: kv[0].casefold())
            if col == "palette":
                combo.addItem("Its own colours", 0)
            for n_, v_ in members:
                if col == "palette" and v_ == 0:
                    continue
                combo.addItem(n_, v_)
            at = combo.findData(value)
            if at < 0:
                combo.addItem(f"{_num(value)} (as written)", value)
                at = combo.count() - 1
            combo.setCurrentIndex(at)
            combo.activated.connect(lambda i, c=combo: self._adv_value(sid, index, col, c.itemData(i), test))
            self._adv_row(label, combo, tip)
            self.adv_fields[col] = combo
            return
        if col in BOOL_COLS:
            box = QCheckBox(label)
            box.setChecked(bool(value))
            box.setToolTip(tip)
            box.toggled.connect(lambda on: self._adv_value(sid, index, col, bool(on), test))
            r = QWidget(self.adv_boxes)
            Flow(r, gap=4).addWidget(box)
            box.setParent(r)
            self.adv_box_lay.addWidget(r)
            self.adv_fields[col] = box
            return
        pct = col == "percent" and name in W.PERCENT_SHOWN       # a fraction shown as a percent
        e = self._adv_text(_hex(value) if col == "obj_Cell_Id" else _pct(value) if pct else
                           _num(value) if value is not None else "", 140)
        if col == "obj_Cell_Id":
            e.setValidator(QRegularExpressionValidator(QRegularExpression(r"(0[xX])?[0-9A-Fa-f]{0,8}"), e))
        elif col in FLOAT_COLS:
            e.setValidator(QRegularExpressionValidator(QRegularExpression(r"-?\d{0,12}(\.\d{0,8})?"), e))
        else:
            e.setValidator(QRegularExpressionValidator(QRegularExpression(r"-?\d{0,19}"), e))

        def apply(text, col=col):
            got = _parse(col, text, value)
            if pct and got is not _NO and got is not None:
                got = _fraction(got)
            if got is _NO:
                return None
            return self._adv_value(sid, index, col, got, test)
        self._adv_hook(e, ("v", sid, index, col), apply)
        self._adv_row(label, e, tip + (". Empty: no limit." if col in NULLABLE else ""))
        self.adv_fields[col] = e

    def _adv_choose(self, sid, index, col, test):
        got = (self.adv_ask_wcid("The item") if col == "weenie_Class_Id" else self.adv_ask_spell("The spell"))
        if got is None:
            return None
        new = self._adv_value(sid, index, col, int(got), test)
        if new is not None:
            self._adv_show_boxes(self.adv_role)
        return new

    def _adv_set_boxes(self, sid, apart=False):
        t = self.adv_tree
        es = t.set(sid)
        f = es.fields
        if apart:
            combo = narrow(QComboBox())
            for n_, v_ in sorted(W.CATEGORIES.items(), key=lambda kv: kv[1]):
                if v_ == 0:
                    continue
                combo.addItem(W.CATEGORY_WORDS.get(n_, n_), v_)
                combo.setItemData(combo.count() - 1, f"ACE: {n_}", Qt.ToolTipRole)
            combo.setCurrentIndex(max(0, combo.findData(f.get("category"))))
            combo.activated.connect(lambda i, c=combo: self._adv_set_field([sid], "category", c.itemData(i),
                                                                          pick=("apart", sid)))
            self._adv_row("Kind", combo, f"ACE: category {W.category_name(f.get('category'))}")
            self.adv_fields["category"] = combo
            e = self._adv_text(f.get("quest"))
            self._adv_hook(e, ("f", sid, "quest"), lambda text: self._adv_set_field(
                [sid], "quest", text or None, key=("f", sid, "quest"), pick=None))
            self._adv_row("Name it answers to", e, "ACE: quest. A test finds this set by this name, whole.")
            self.adv_fields["quest"] = e
        e = self._adv_text(_num(f.get("probability")), 100)
        e.setValidator(QRegularExpressionValidator(QRegularExpression(r"-?\d{0,6}(\.\d{0,8})?"), e))

        def apply(text):
            try:
                p = float(text)
            except ValueError:
                return None
            return self._adv_set_field([sid], "probability", p, key=("f", sid, "probability"))
        self._adv_hook(e, ("f", sid, "probability"), apply)
        self._adv_row("How likely (probability)", e, "ACE: probability. The sets of one trigger or branch are picked "
                                                     "by one roll: each wins with its probability less the next "
                                                     "lower one's.")
        self.adv_fields["probability"] = e
        if not apart:
            alt = QPushButton("Add a reply picked by chance")
            alt.setToolTip("A new reply beside this one: it takes half this one's chance, and no other's changes. "
                           "Empty until a row is added.")
            alt.clicked.connect(lambda: self._adv_apply(lambda t_, _b: T.add_alternative(t_, sid),
                                                        pick=lambda new: ("choice", new.last)))
            r = QWidget(self.adv_boxes)
            Flow(r, gap=4).addWidget(alt)
            alt.setParent(r)
            self.adv_box_lay.addWidget(r)
            self.adv_fields["alternative"] = alt

    def _adv_set_field(self, sids, col, value, key=None, pick=None):
        """One of a set's own columns on every set given (a trigger's sets together)."""
        def make(t, _b):
            for s in sids:
                t = T.set_field(t, s, col, value)
            return t
        return self._adv_apply(make, key=key, pick=pick if pick is not None else
                               (lambda new: ("trigger_of", sids[0]) if self.adv_role and
                                self.adv_role[0] == "trigger" else self.adv_role))

    def _adv_trigger_boxes(self, role):
        key, sids = role[1], role[2]
        if not sids:
            return
        t = self.adv_tree
        if key and key[0] == "quest":
            self.adv_box_lay.addWidget(_label("Its own quest is its Quest property, set in the Weenie panel.",
                                              self.adv_boxes))
            return
        f = t.set(sids[0]).fields
        cat = W.category_name(f.get("category"))
        combo = narrow(QComboBox())
        for c in TRIGGERS:
            combo.addItem(W.CATEGORY_WORDS.get(c, c), W.CATEGORIES[c])
            combo.setItemData(combo.count() - 1, f"ACE: {c}", Qt.ToolTipRole)
        combo.setCurrentIndex(max(0, combo.findData(f.get("category"))))
        combo.activated.connect(lambda i, c=combo: self._adv_set_field(list(sids), "category", c.itemData(i)))
        self._adv_row("Kind", combo, f"ACE: {cat}")
        self.adv_fields["category"] = combo
        if cat in ("Give", "Refuse"):
            e = self._adv_text(f.get("weenie_Class_Id"), 120)
            e.setValidator(QIntValidator(1, 2147483647, e))
            self._adv_hook(e, ("t", sids, "wcid"), lambda text: self._adv_set_field(
                list(sids), "weenie_Class_Id", int(text), key=("t", sids, "wcid")) if text.isdigit() else None)
            choose = QPushButton("Choose…")
            choose.clicked.connect(lambda: self._adv_trigger_item(sids))
            r = self._adv_row("Item", e, "ACE: weenie_Class_Id. The item handed over.")
            r.layout().addWidget(choose)
            said = loose(QLabel(W.item(t.names, f.get("weenie_Class_Id"))))
            said.setParent(r)
            r.layout().addWidget(said)
            self.adv_fields["weenie_Class_Id"] = e
        elif cat in PHRASED:
            label, tip = PHRASED[cat]
            e = self._adv_text(f.get("quest"))
            self._adv_hook(e, ("t", sids, "quest"), lambda text: self._adv_set_field(
                list(sids), "quest", text or None, key=("t", sids, "quest")))
            self._adv_row(label, e, "ACE: quest. " + tip)
            self.adv_fields["quest"] = e
        elif cat == "Vendor":
            vc = narrow(QComboBox())
            for v_, words in VENDOR_KINDS:
                vc.addItem(words, v_)
            at = vc.findData(f.get("vendor_Type"))
            if at < 0:
                vc.addItem(f"{_num(f.get('vendor_Type'))} (as written)", f.get("vendor_Type"))
                at = vc.count() - 1
            vc.setCurrentIndex(at)
            vc.activated.connect(lambda i, c=vc: self._adv_set_field(list(sids), "vendor_Type", c.itemData(i)))
            self._adv_row("Shop line", vc, "ACE: vendor_Type")
            self.adv_fields["vendor_Type"] = vc
        elif cat == "HeartBeat":
            for col, enum, label in (("style", "MotionStance", "Stance"), ("substyle", "MotionCommand", "Motion")):
                c = narrow(QComboBox())
                c.addItem("Any", None)
                for n_, v_ in sorted(ENUMS[enum].items(), key=lambda kv: kv[0].casefold()):
                    c.addItem(n_, v_)
                at = c.findData(f.get(col))
                if at < 0:
                    c.addItem(f"{_num(f.get(col))} (as written)", f.get(col))
                    at = c.count() - 1
                c.setCurrentIndex(at)
                c.activated.connect(lambda i, c_=c, col_=col: self._adv_set_field(list(sids), col_, c_.itemData(i)))
                self._adv_row(label, c, f"ACE: {col}. Any: every heartbeat.")
                self.adv_fields[col] = c
        elif cat == "WoundedTaunt":
            for col, label in (("min_Health", "Health from"), ("max_Health", "to")):
                e = self._adv_text(_num(f.get(col)), 100)
                e.setValidator(QRegularExpressionValidator(QRegularExpression(r"\d{0,1}(\.\d{0,6})?"), e))
                self._adv_hook(e, ("t", sids, col), lambda text, col_=col: self._adv_set_field(
                    list(sids), col_, float(text), key=("t", sids, col_)) if text not in ("", ".") else None)
                self._adv_row(label, e, f"ACE: {col}. Its health left, as a share: 1 is whole.")
                self.adv_fields[col] = e

    def _adv_trigger_item(self, sids):
        got = self.adv_ask_wcid("The item")
        if got is None:
            return None
        new = self._adv_set_field(list(sids), "weenie_Class_Id", int(got))
        if new is not None:
            self._adv_show_boxes(self.adv_role)
        return new

    def _adv_branch_boxes(self, role):
        _b, sid, index, cat, sids = role
        t = self.adv_tree
        a = t.actions(sid)[index]
        if a.get("message") is not None:
            e = self._adv_text(a.get("message"))
            self._adv_hook(e, ("v", sid, index, "message"), lambda text: self._adv_value(sid, index, "message", text,
                                                                                         True) if text else None)
            self._adv_row("Name it asks", e, "ACE: message. Changed here, its branch sets and every test asking "
                                             "the same name follow.")
            self.adv_fields["message"] = e
        if not sids:
            make = QPushButton("Make a set for this branch")
            make.setToolTip("An empty set for this branch: \"+ line\" and the others fill it.")
            make.clicked.connect(lambda: self._adv_apply(lambda t_, _b2: T.add_branch_set(t_, sid, index, cat),
                                                         pick=lambda new: ("empty", new.last)))
            r = QWidget(self.adv_boxes)
            Flow(r, gap=4).addWidget(make)
            make.setParent(r)
            self.adv_box_lay.addWidget(r)
            self.adv_fields["make"] = make

    # ---- the questions --------------------------------------------------------------------
    def _adv_keep_dialog(self, question):
        box = QMessageBox(self)
        box.setWindowTitle("Remove")
        box.setText(question)
        keep = box.addButton("Keep them", QMessageBox.AcceptRole)
        drop = box.addButton("Take them away too", QMessageBox.DestructiveRole)
        box.addButton(QMessageBox.Cancel)
        box.exec()
        got = box.clickedButton()
        return T.KEEP if got is keep else T.DROP if got is drop else None

    def _adv_text_dialog(self, title, label):
        text, ok = QInputDialog.getText(self, title, label)
        return text if ok else None

    def _adv_kind_menu(self, group, button):
        m = QMenu(button)
        m.setToolTipsVisible(True)
        for title, kinds in MENUS[group]:
            sub = m.addMenu(title) if title else m
            sub.setToolTipsVisible(True)
            for k in kinds:
                act = sub.addAction(kind_words(k))
                act.setData(k)
                act.setToolTip(f"ACE: {k}")
        got = m.exec(button.mapToGlobal(button.rect().bottomLeft()))
        return got.data() if got is not None else None

    def _adv_trigger_menu(self, button):
        m = QMenu(button)
        m.setToolTipsVisible(True)
        for c in TRIGGERS:
            if c == "Vendor":
                sub = m.addMenu(W.CATEGORY_WORDS["Vendor"])
                for v_, words in VENDOR_KINDS:
                    act = sub.addAction(words)
                    act.setData(("Vendor", v_))
                    act.setToolTip(f"ACE: Vendor, vendor_Type {v_}")
                continue
            act = m.addAction(W.CATEGORY_WORDS.get(c, c))
            act.setData(c)
            act.setToolTip(f"ACE: {c}")
        got = m.exec(button.mapToGlobal(button.rect().bottomLeft()))
        return got.data() if got is not None else None

    def _adv_spell_dialog(self, title):
        """A window to find a spell by name or number: its number, or None."""
        spells = getattr(self.lookups, "spell_names", None) or {}
        dlg = QDialog(self)
        dlg.setWindowTitle(title)
        v = QVBoxLayout(dlg)
        find = QLineEdit(dlg)
        find.setPlaceholderText("Find by name or number")
        v.addWidget(find)
        lst = QListWidget(dlg)
        lst.setUniformItemSizes(True)
        v.addWidget(lst)
        rows = sorted(spells.items())

        def fill(text=""):
            lst.clear()
            text = text.strip().casefold()
            n = 0
            for sid, name in rows:
                if not text or (text.isdigit() and str(sid).startswith(text)) or text in str(name).casefold():
                    it = QListWidgetItem(f"{name} ({sid})")
                    it.setData(Qt.UserRole, sid)
                    lst.addItem(it)
                    n += 1
                    if n >= 500:
                        break
        find.textChanged.connect(fill)
        fill()
        got = []
        lst.itemDoubleClicked.connect(lambda it: (got.append(it.data(Qt.UserRole)), dlg.accept()))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel, dlg)
        bb.accepted.connect(lambda: (got.append(lst.currentItem().data(Qt.UserRole)), dlg.accept())
                            if lst.currentItem() else None)
        bb.rejected.connect(dlg.reject)
        v.addWidget(bb)
        dlg.resize(420, 440)
        if dlg.exec() != QDialog.Accepted or not got:
            return None
        return int(got[0])

    # ---- saving ------------------------------------------------------------------------
    def emotes_plan(self):
        """core.emotetree.plan of the weenie open here, into the current project."""
        project = self.projects.current_project() if self.projects is not None else None
        return T.plan(self.adv_tree, project, self.projects, self.lookups)

    def save_emotes(self):
        """"Save its emotes": what will be written said first and asked (the panel's
        `confirm`, never a question that can be turned off), the file checked unchanged on
        disk, written safely. The path written, or None."""
        from core import projectfolders, safewrite
        self._adv_flush()
        t = self.adv_tree
        if t is None:
            return self._adv_say("Nothing is open to save.") and None
        p = self.emotes_plan()
        if p.refused:
            return self._adv_say("Not saved: " + " ".join(p.refused)) and None
        if p.what == T.SAME:
            return self._adv_say(" ".join(p.said) or "Nothing to save.") and None
        what = {T.NEW: "A new file", T.CHANGE: "Written over" if t.base else "Changed"}[p.what]
        parts = [f"{what}: {p.path}"]
        if p.replaces:
            parts.append(p.replaces)
        parts += p.warnings
        parts += p.said
        if p.problems:
            parts.append("Before writing, answer these:\n" + "\n".join(p.problems))
        if not self.confirm(SAVE_EMOTES, f"Save {t.label}'s emotes?\n\n" + "\n\n".join(parts)):
            return self._adv_say("Not saved: nothing was written.") and None
        if not t.base and T.changed_on_disk(t):
            said = f"Not saved: {t.path} has changed on disk since it was opened. Nothing was written."
            if self.confirm(SAVE_EMOTES, said + "\n\nOpen it again, as it is now? The changes made here are "
                                                "forgotten."):
                path = t.path
                self.adv_tree = None
                self.open_emotes(path=path)
                return self._adv_say(said + " It is open again, as it is now.") and None
            return self._adv_say(said) and None
        if p.what == T.NEW and os.path.exists(p.path):
            return self._adv_say(f"Not saved: {p.path} is there now. Nothing was written.") and None
        made = []
        try:
            if p.folder and not os.path.isdir(p.folder):
                made = projectfolders.make_for_dialog(p.folder)
            safewrite.write_text(p.path, p.text, "utf-8-sig" if p.bom else "utf-8", newline="")
        except OSError as err:
            projectfolders.unmake(made)
            return self._adv_say(f"Not saved: {getattr(err, 'filename', None) or p.path} could not be written "
                                 f"({err.strerror or err}). Nothing was written.") and None
        names = t.names
        try:
            self.adv_tree = T.open_file(p.path, self.lookups, names)
        except T.Refused as err:
            self.adv_tree = None
            self._adv_fill()
            self._adv_state()
            return self._adv_say(f"Saved {p.path}, but it could not be read back: {err}") and p.path
        self.adv_undo, self.adv_last_key = [], None
        self._adv_fill()
        self._adv_state()
        if self.projects is not None:
            self.projects.wrote(p.path)            # the one door every save goes through
        said = f"Saved {t.label}'s emotes: {p.path}."
        es_said = emotefiles.said(emotefiles.sync_files([p.path], bin=lambda q: QFile.moveToTrash(q)))
        if es_said:
            said += " " + es_said + "."
        if t.base:
            said += " " + p.replaces
        handoff = getattr(self, "handoff", None)
        shown = handoff.fetch_weenie_file() if handoff is not None else None
        if shown:
            from core.projects import norm
            if norm(shown) == norm(p.path):
                said += (" The Weenie panel has this file open as it was before: open it again there before saving "
                         "it from there.")
        return self._adv_say(said) and p.path

    # ---- unsaved work (core/unsaved.py) ----------------------------------------------------
    def adv_unsaved(self):
        self._adv_flush()
        t = self.adv_tree
        if t is None or not t.changed:
            return []
        return [f"{t.label}'s emotes, open on the Advanced tab, not saved"]

    def adv_save_unsaved(self):
        t = self.adv_tree
        if t is None or not t.changed:
            return []
        got = self.save_emotes()
        return [] if got else [self.adv_said.text() or f"{t.label}'s emotes were not saved"]

    def adv_discard(self):
        if self.adv_tree is not None:
            self.stop_emotes(ask=False)


_NO = object()


def _box_key(role):
    """What a row's boxes are for, whatever its words: a trigger by its sets (a WCID or
    words typed change its key), a branch by its test and category."""
    if role is None:
        return None
    if role[0] == "trigger":
        return ("trigger", role[2])
    if role[0] == "branch":
        return role[:4]
    return role


def _seconds(x, old):
    """A wait from its box: a whole number stays one where the file had one."""
    x = float(x)
    return int(x) if isinstance(old, int) and not isinstance(old, bool) and x.is_integer() else x


def _num(v):
    if v is None:
        return ""
    if isinstance(v, float):
        return f"{v:g}" if abs(v) < 1e15 else repr(v)
    return str(v)


def _pct(v):
    """A fraction as the percent its box shows (0.15 is "15")."""
    if v is None:
        return ""
    return f"{float(v) * 100:.10g}"


def _fraction(x):
    """A percent typed, as the fraction ACE reads (15 is 0.15)."""
    return round(float(x) / 100, 12)


def _hex(v):
    try:
        return f"0x{int(v):08X}"
    except (TypeError, ValueError):
        return ""


def _parse(col, text, old):
    """What was typed in a value's box, as the column holds it; `_NO` when it does not
    read (it is left as it was)."""
    text = (text or "").strip()
    if not text:
        return None if (col in NULLABLE or old is None) else _NO
    try:
        if col == "obj_Cell_Id":
            return int(text, 16)
        if col in FLOAT_COLS:
            return float(text)
        return int(text)
    except ValueError:
        return _NO
