"""The Encounters panel's Quest builder page: a project's quests as boxes joined by
lines, what the NPC says on the right, and what saving would write.

The rules are all
`core/encounter/quests.py` (its docstring, "The calls, for the tab") and
`core/npcaction.py`; this page draws them and writes what `plan` gives, on a yes.

* **Left: the project's quests** - the current project's (the Project menu's), read on
  the panel's reader thread (`view._Reader.read_quests`, `quests.read_project` over
  the project's folders and its quests folder), again after a save and when the
  project changes. One row a quest: its name, its kind in plain words and its NPC.
  "New quest…" asks for the NPC (the Add window's weenie list on its own, the
  project's weenies and Base ACE's), the kind and the name. "New NPC…"
  has the NPC Builder make one for the quest through the hand-off and takes it back
  when it is saved there (`new_npc`, `npc_made`); greyed when that panel is not
  installed.
* **Middle: the quest as boxes**, on the Complex Encounter page's own canvas
  (`canvas.Canvas`, given which buttons each box carries): the NPC on top, under it
  the item to bring (and under that each creature that drops it), each creature to
  kill or boss, and the reward, each joined to the NPC by a line and saying how it
  is tied in ("handed in", "counts as a kill"...: `quests.links_of`). Edit opens the
  weenie in the Weenie panel; "Emotes" on the NPC's box opens its weenie's tab on its
  Emotes tab's Outline (the hand-off, `send_outline`), every emote shown as it is - with
  the quest's emotes for it not yet in its file it asks to save first, Yes saving and
  then opening the file written, No handing the NPC as the save would write it to a weenie
  tab as an unsaved draft (the hand-off's Outline with text), nothing written; "Save the
  quest" then asks before writing over that tab's unsaved NPC; Remove takes that link away (`quests.without`); "+ Add"
  sits on the NPC's box (a creature, an item, a reward) and the item's (a creature
  that drops it), each picked in the same search window. A quest not in the
  builder's format is drawn from its names and links, faint, with its reasons on
  one line and two ways to give it a quest from here: "Add this quest to its
  emotes" (`quests.plan(add=True)`: its own sets all stay, the quest's go after
  them; greyed, with one line listing the clashes, when no kind of quest can be
  added - `quests.addable` - and a kind that would clash greyed in the kind menu)
  and "Replace its quest with one from here…", which asks first. "New quest…" on an
  NPC like it offers the same two ways in a menu, Add greyed with its first clash
  when the quest picked would clash. A quest added whose name or item then clashes
  says so under "What will be written", and Replace stays offered beside it. A vendor
  (weenie type Vendor, `quests.is_vendor`) is refused at "New quest…"'s first step and
  never offered either way. On an NPC that already gives a quest read
  in the wide format, "New quest…" greys the kinds it could never save ("Cannot be
  saved: …", `quests.kinds_kept`), as Add greys the kinds that clash.
* **The middle shown first: the quest on one page** - the name, kind and timer row, a card a weenie with the boxes' own buttons
  (`_card_pressed`; New NPC… and New… make the weenie a card lacks and take it back picked, `make_for`,
  piece B), "What happens, in order" (`bar`: Place, and "Show as boxes", which swaps it for
  the boxes above and back, `show_as_boxes`), the steps, the picked step's editor, the folded headings
  and what it writes, every edit put into the graph at once.
* **Right: "What will be written"** (a Quest tab's dock) and "Its emotes now": from `quests.plan` on every change, each file (new,
  changed, copied from Base ACE, quest rows, "already there, left as it is"), the
  warnings and the problems of this quest in plain lines, and the SQL of the file
  picked, coloured. A plan that is refused says why and greys "Save the quest".
* **"Save the quest"** asks once with every file; checks no file changed on disk
  since the plan was made (it stops and says which); stops the page's reader and
  waits for it; writes each file the safe way (`core.safewrite`), a new file only
  where none is; and on a failed write puts back what this save had written.
  Then the project is read again and the quest shown as written.

An unsaved quest is listed with the panel's other unsaved work when the window
closes. Every question goes through the panel's `ask_yes` and `ask_text` or this
page's `ask_menu` and `ask_weenie`, so a test can replace them.
"""
import copy
import os
import types

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QSplitter, QVBoxLayout, QWidget)

from core.counting import counted
from core.fileact import DISCARD, RELOAD, FileRow
from core import baseace, emotefiles, folderwalk, handoff as HO, projectfolders, prompts, sqlcolour, weenielist
from core import projects as PROJ
from core import npcaction as D
from core import questevent as qe
from core import safewrite
from core import scriptedit
from core import templateproject
from core.templatelist import TemplateList
from core.encounter import canvas as cv
from core.encounter import links as lk
from core.encounter import quests as Q
from core.encounter import questtemplates as QT
from core.encounter import stubs
from core.roomy import Flow, Pages, Stack, loose
from core.weenie import sqlread
from core.weenie.emotescript import render
from core.weenie.index import names_said

from . import popups, savewords
from .canvas import NPC, REWARD, Canvas
from core.encounter.questblanks import run_blanks
from .placelink import PlaceLink
from .questform import FIN_BRING_TIP, FIN_LISTS_TIP, FIN_NEW_TIP, KINDS, NEW_NPC_TIP as CARD_NPC_TIP, NEW_TIPS, STEPS_HEAD, \
    QuestForm

EMOTES = "Emotes (weenie tab, Outline)"     # the NPC's box: its weenie's tab, its emotes on Outline
SAVE_PROMPT = "encounters.quest"          # core/prompts.py
# the NPC's Emotes with its emotes only in this quest: save first, then open
EMOTES_SAVE_ASK = ("The emotes {npc} gets from the quest {quest} are only here so far: its file does not have them "
                   "until the quest is saved, so the weenie tab would not show them.\n\nSave the quest first, then "
                   "open {npc}'s emotes in the weenie tab? Saving writes {n}:\n\n{files}\n\n"
                   "No writes nothing: {npc} opens in a weenie tab as an unsaved draft, as the quest would write it, "
                   "and that tab's Save writes {file}.")
EMOTES_HANDED = "Nothing written: {npc} handed to a weenie tab unsaved, as the quest would write it. The weenie tab says: {said}"
EMOTES_STALE = ("Not opened: {file} has changed on disk since the quest was worked out, so the quest's NPC would not "
                "be what the file holds. File \u25b8 Reload from disk (F5) works from the file as it is now.")
EMOTES_MADE = ("Not opened: {file} is there now, made since the quest was worked out. File \u25b8 Reload from disk "
               "(F5) works from the files as they are now.")
# "Save the quest" with the NPC's file open unsaved in a weenie tab (item 33's No, or any edit there)
SAVE_OVER_TAB = ("{file} is also open with changes not saved, in the weenie tab \"{tab}\" (the emotes handed over "
                 "from here, and anything changed there since).\n\nSaving the quest writes {file} as the quest "
                 "has it; what that tab has not saved is not in it, and that tab's Save afterwards would write "
                 "over the quest's. Save the quest anyway?")
AS_BOXES, AS_STEPS = "Show as boxes", "Show as steps"     # the middle's two ways
AS_BOXES_TIP = "Show the quest as boxes joined by lines, as the Scripted fight tab draws a fight"
AS_STEPS_TIP = "Show the quest as its steps in order again, with the picked step's editor"
ROLE_WORDS = {"npc": "NPC: gives the quest", "item": "item to bring", "creature": "creature to kill",
              "boss": "boss: its death marks the killer", "dropper": "creature that drops the item",
              "reward": "reward item", "part": "part of another of its quests",
              "finisher": "NPC: finishes the quest"}
NO_QUEST = "Pick a quest on the left, or make one with File \u25b8 New quest…"
EMOTES_TAB = "Its emotes now"
EMOTES_LINE = "What this NPC does now, as its file has it. Nothing here is changed until you save."
# with changes not saved: what Save will make
EMOTES_PLANNED = ("Not saved yet: its emotes as they will be once you use File \u25b8 Save the quest. Its file still has "
                  "{n} emote set{s} until then.")
SETS_LISTED = 12            # sets the replace question lists before "…and N more"
IMPORT_LINE = "The server reads a new quest only after {cmds} in game, or a restart."
ADD_WORDS = "Add this quest to its emotes"
NEW_NPC_TIP = ("Make an NPC for this quest in an NPC tab. When you save it there it comes back here as the "
               "quest's NPC; what you have done on this quest is kept meanwhile")
NO_NPC_BUILDER = "The NPC tab is not installed, so an NPC cannot be made from here."
# the cards' New NPC… and New…
NEW_NPC_SAVED = ("New NPC\u2026 is for a quest not saved yet: a saved quest stays with its NPC. File \u25b8 New NPC\u2026 "
                 "makes an NPC for a new quest")
NEW_NOT_FORMAT = "This quest is not in the builder's format: nothing of it is changed here."
NEW_NO_WINDOW = "The window cannot open the New weenie window from here."
MADE_KINDS = {"item": ("Items",), "reward": ("Items",), "creature": ("Creatures",), "dropper": ("Creatures",)}
MADE_AS = {"item": "the item to bring", "reward": "the reward item", "creature": "a creature of the quest",
           "dropper": "a creature that drops the item"}
MADE_NONE = "No weenie was made: the quest is as it was."
MADE_ELSEWHERE = ("{label} is made, but the quest shown is not the one that asked for it: pick it with Choose\u2026 "
                  "if it is wanted.")
MADE_PICKED = ("{label} is made and picked as {role}. Nothing of the quest is written until File \u25b8 Save the "
               "quest.")
MADE_CREATURE = "{label} is a creature, not an item, so it cannot be {role}: the quest is as it was."
NPC_CLOSED = "The new NPC's tab was closed without saving it: no NPC was made, the quest is as you left it."
REPLACE_WORDS = "Replace its quest with one from here…"
ACCEPT_WORDS = (" This NPC takes every item handed to it (AiAcceptEverything): a quest with a hand-in on it will "
                "show as lists, not steps.")
KIND_KEPT = "Cannot be saved: "    # under a kind the NPC's quest, read as it stands, keeps out (Q.kinds_kept)
WAY_WIDTH = 120             # the least width of each of the two ways' buttons (the row cuts them short)
AS_TEMPLATE = "Save as template…"
SAVE_QUEST = "Save the quest"                    # File's row
AS_TEMPLATE_TIP = ("Keep the quest shown as a template: its kind, replies, lines, timers and numbers, with the NPC, "
                   "creatures and items left as blanks to fill when it is used. Kept in your templates folder")
# a quest started empty (+ New ▸ Quest…, of the New quest window: "skipped all together"): what it
# still lacks, said on Save's tip, the status line, the form's orange line and Problems (`lacking`; words mine)
NEED_NPC = "Choose the NPC that gives the quest."
NEED_NAME = "Give the quest a name."
EMPTY_STARTED = ("A new quest: choose its NPC on the card \"NPC, gives the quest\", pick its kind and give it a "
                 "name. Nothing is written until File \u25b8 Save the quest.")
NPC_NOT_CHOSEN = "No NPC was chosen: the quest is as it was."
CANNOT_ADD = "\"" + ADD_WORDS + "\" cannot be used: {why} \"" + REPLACE_WORDS + "\" is the other way."


class QuestPage(QWidget):
    def __init__(self, panel, rows_model, table):
        super().__init__()
        self.panel = panel
        self.reading = None             # the project as read (core.encounter.quests.Reading)
        self.reading_wait = False       # a read is on its way: `reading` is the project as it was
        self.graph = None               # the quest shown, as edited
        self._lists_why = None          # the quest whose form was made lists by "+ line" (said once, above them)
        self.replace = False            # its NPC's quest part, not in the format, is to be replaced
        self.adding = False             # the quest is added beside its NPC's own emotes (`quests.plan(add=True)`)
        self.dirty = False
        self.plan = None
        self.saved_plan = None          # the plan the last save wrote
        self.said = ""
        self.keys = {}                  # a box's key -> (role, wcid, Link or None)
        self.search_window = None         # the search window, while it is open
        self.token = 0                  # the read asked for last; an older one's result is dropped
        self.wanted = None              # the NPC whose quest is shown when the read comes back
        self.stale = False              # a folder of the project changed since it was read (`folder_told`)
        self.project = None             # the project read
        self.read_wait = 5.0            # seconds a save waits for a read under way to let go of its files
        self.ask_menu = lambda items, pos: popups.run_menu(self, items, pos)
        self.ask_weenie = self._run_picker
        self.ask_blanks = self._run_blanks     # a quest template's blanks: (name, picks) or None
        self.saved_words = ""           # what the last save said, kept until the read after it is shown
        self.fresh = None               # the graph "New quest…" made, while it has never been saved
        self.started_empty = False      # `fresh` began as an empty quest (`start_empty`): Discard goes back to one
        self._empty_read = None         # its description as started (`_as_started`)
        self.npc_asked = None           # {"quest", "project"}: "New NPC…" pressed, its NPC not back yet
        self.made_role = self.made_graph = None     # a card's New… while its weenie is made (`make_for`)
        self.pinned = None              # a Quest tab's project: it stays on it whatever the Project picker says
        self.from_form = False          # the change being shown came from the form (a Quest tab's Undo groups them)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 4, 0, 0)
        self._build_bar(outer)

        self.split = QSplitter(Qt.Horizontal)
        self.split.setChildrenCollapsible(False)
        self._build_templates(panel)
        self._build_form(panel)
        self._build_boxes(panel)
        self._build_form_pages(panel, rows_model, table)
        self.split.setStretchFactor(0, 3)
        self.split.setStretchFactor(1, 2)
        outer.addWidget(self.split, 1)
        if panel.projects is not None:
            panel.projects.listen(self._project_changed)
        self._show()

    def _build_bar(self, outer):
        """Row 3 of the middle, "What happens, in order" with "Place in the Landblock editor… (n)", Fit (the boxes
        alone) and "Show as boxes" at its right (`bar`, put by `_place_middle`); File's and Edit's rows; and the
        placed line over the middle."""
        bar = QWidget()
        flow = Flow(bar)
        self.steps_head = QLabel(f"<b>{STEPS_HEAD}</b>")
        flow.addWidget(self.steps_head)
        self.level_slot = QWidget()             # the form's "Needs level" switch, put here by `_build_form`
        QHBoxLayout(self.level_slot).setContentsMargins(0, 0, 0, 0)
        flow.addWidget(self.level_slot)
        self.buttons = {}
        # New quest…, New NPC… and Reload from disk are rows of File, Discard changes… one of
        # Edit, while this page is shown
        for key, label, tip, slot, section in (
                ("new", "New quest…", "Start a quest: pick the NPC who gives it, its kind and its name",
                 self.new_quest, "new"),
                ("npc", "New NPC…", NEW_NPC_TIP, self.new_npc, "new"),
                ("again", RELOAD, "Read the project's quests again from its folders", self.read, "open"),
                ("discard", DISCARD, "Forget the changes made to this quest since it was opened",
                 lambda: self.discard(), None)):
            self.buttons[key] = FileRow(label, self, slot, tip=tip, section=section)
        b = QPushButton("Fit")
        b.setToolTip("Show all the boxes")
        b.clicked.connect(lambda _=False: self.canvas.fit())
        flow.addWidget(b)
        self.buttons["fit"] = b
        # Save the quest and Save as template… are rows of File while this page is shown
        self.buttons["save"] = FileRow(SAVE_QUEST, self, self.save,
                                       tip="Write every file listed under \"What will be written\", after asking")
        self.buttons["template"] = FileRow(AS_TEMPLATE, self, self.save_template, tip=AS_TEMPLATE_TIP)
        # what must stand in the world, to the Landblock editor's To place
        self.place = PlaceLink(self)
        flow.addWidget(self.place.button)
        flow.removeWidget(b)                     # Place in the Landblock editor…, then Fit
        flow.addWidget(b)
        self.as_boxes = False                    # the middle shows the boxes (`show_as_boxes`)
        self.as_button = QPushButton(AS_BOXES)
        self.as_button.setToolTip(AS_BOXES_TIP)
        self.as_button.clicked.connect(lambda _=False: self.show_as_boxes(not self.as_boxes))
        flow.addWidget(self.as_button)
        self.bar = bar
        outer.addWidget(self.place.line)         # after a save: how many must be placed, how many are

    def _build_templates(self, panel):
        """The quest templates, with Rename… and Remove…: a Quest tab's small window."""
        # the quest templates: a Quest tab's small window "Quest templates…" (`questtab.py`)
        tpl = QWidget()
        tl = QVBoxLayout(tpl)
        tl.setContentsMargins(0, 0, 0, 0)
        self.templates = TemplateList(panel.projects, templateproject.QUEST_FOLDER, ext=QT.EXT, noun="quest",
                                      edit=False)
        self.templates.use.connect(lambda path: self.use_template(path))
        tl.addWidget(self.templates, 1)
        manage = QWidget()
        mf = Flow(manage)
        self.template_buttons = {}
        for key, label, tip, slot in (("rename", "Rename…", "Give the picked template another name",
                                       self.rename_template),
                                      ("remove", "Remove…", "Delete the picked template's file, after asking. "
                                       "Quests made from it are not changed", self.remove_template)):
            b = QPushButton(label)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, s=slot: s())
            mf.addWidget(b)
            self.template_buttons[key] = b
        tl.addWidget(manage)
        # a right click on a template: Rename… and Remove…, after the list's own rows (core/rightclick.py)
        self.templates.more = lambda: [None, self.template_buttons["rename"], self.template_buttons["remove"]]
        self.templates.list.itemSelectionChanged.connect(self._template_picked)
        self.templates_page = tpl
        self._template_picked()

    def _build_form(self, panel):
        """The quest on one page (`questform.py`): the middle shown first."""
        self.form = QuestForm()
        self.form.changed.connect(self._form_changed)
        self.form.choose.connect(self._form_choose)
        self.form.timer.connect(self._form_timer)
        self.form.widen.connect(lambda reply, group, button: self.widen_with(reply, group, button))
        self.form.act.connect(self._card_pressed)
        self.form.parts.ask_wcid = self._ask_item
        self.level_slot.layout().addWidget(self.form.level_switch)     # row 3: "Needs level"
        self.form.parts.spell_name = lambda sid: (getattr(panel.lookups, "spell_names", None) or {}).get(sid, "")

    def _build_boxes(self, panel):
        """The middle: the quest on one page, or ("Show as boxes") the boxes with the two lines under them
        and the two ways to give an NPC a quest; row 3 and, for a quest not in the format, those lines and
        ways go with whichever is shown (`_place_middle`)."""
        mid = QWidget()
        ml = QVBoxLayout(mid)
        ml.setContentsMargins(0, 0, 0, 0)
        self.boxes_lay = ml
        self.canvas = Canvas(getattr(panel.builder, "pictures", None), buttons_of=self._buttons_of,
                             labels={"signal": EMOTES, "counts": ""})    # no "How many…" column button here
        self.canvas.setMinimumSize(120, 120)
        self.canvas.pressed.connect(self._pressed)
        self.canvas.show_tree(None, NO_QUEST, live=False)
        ml.addWidget(self.canvas, 1)
        self.odd_line = loose(QLabel(""))
        self.odd_line.setWordWrap(True)
        self.odd_line.setFixedHeight(36)
        self.odd_line.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        ml.addWidget(self.odd_line)
        self.add_line = loose(QLabel(""))
        self.add_line.setWordWrap(True)
        self.add_line.setFixedHeight(36)
        self.add_line.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        ml.addWidget(self.add_line)
        ways = QWidget()
        wf = Flow(ways)
        self.add_button = QPushButton(ADD_WORDS)
        self.add_button.setToolTip("Give this NPC a quest from here and keep every emote it has; nothing is "
                                   "written until Save")
        self.add_button.clicked.connect(lambda _=False: self.add_quest())
        wf.addWidget(self.add_button)
        self.replace_button = QPushButton(REPLACE_WORDS)
        self.replace_button.setToolTip("Take this NPC's dialogue and quest off and write a quest in the builder's "
                                       "format instead; asks first, and nothing is written until Save")
        self.replace_button.clicked.connect(lambda _=False: self.replace_quest())
        wf.addWidget(self.replace_button)
        for b in (self.add_button, self.replace_button):     # cut short in a narrow window, not widening it
            b.setMinimumWidth(WAY_WIDTH)
            b.setToolTip(f"{b.text()}: {b.toolTip()}")
        self.ways = ways
        ml.addWidget(ways)
        self.boxes_page = mid
        self.middle = Stack()                    # each page scrolls (`core.roomy.Stack`)
        self.middle.setMinimumSize(120, 120)
        self.middle.addWidget(self.form)
        self.middle.addWidget(mid)
        self._place_middle()
        self.split.addWidget(self.middle)

    def _build_form_pages(self, panel, rows_model, table):
        """The right: what will be written (the dock's on a Quest tab) and the emotes."""
        self.right = Pages()
        self.right.setMinimumWidth(80)
        files = QWidget()
        fl = QVBoxLayout(files)
        self.files_model = rows_model(["File", "What"])
        self.files = table(self.files_model, whole=(0,))     # File as wide as its names need
        self.files.setMinimumHeight(66)
        self.files.clicked.connect(lambda idx: self.show_file(idx.row()))
        fl.addWidget(self.files)
        self.notes = loose(QLabel(""))
        self.notes.setWordWrap(True)
        self.notes.setTextInteractionFlags(Qt.TextSelectableByMouse)
        fl.addWidget(self.notes)
        self.sql = QPlainTextEdit()
        self.sql.setReadOnly(True)
        self.sql.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.sql.setMinimumHeight(80)
        sqlcolour.attach(self.sql)
        fl.addWidget(self.sql, 1)
        self.files_page = files
        self.right.addTab(files, "What will be written")
        emotes = QWidget()
        el = QVBoxLayout(emotes)
        self.emotes_line = loose(QLabel(""))
        self.emotes_line.setWordWrap(True)
        self.emotes_line.setTextInteractionFlags(Qt.TextSelectableByMouse)
        el.addWidget(self.emotes_line)
        self.emotes_box = QPlainTextEdit()
        self.emotes_box.setReadOnly(True)
        self.emotes_box.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.emotes_box.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        self.emotes_box.setMinimumHeight(80)
        el.addWidget(self.emotes_box, 1)
        self.emotes_page = emotes
        self._emotes_seen = None        # (what the box was made from, its text, its line)
        self.findings = []              # the notes under "What will be written" as (level, words) (`_fill_files`)
        self.right.addTab(emotes, EMOTES_TAB)
        self.right.currentChanged.connect(lambda _i: self._fill_emotes())
        self.split.addWidget(self.right)

    # ---- the middle: the quest on one page, or as boxes ---------------------------------------
    def _place_middle(self):
        """Row 3, and for a quest not in the format its two lines and two ways, where the middle shows them: under
        the role cards on the page (`form.bar_slot`, `form.odd_slot`), or over and under the boxes."""
        f = self.form
        if self.as_boxes:
            self.boxes_lay.insertWidget(0, self.bar)
            for w in (self.odd_line, self.add_line, self.ways):
                self.boxes_lay.addWidget(w)
        else:
            f.bar_slot.addWidget(self.bar)
            for w in (self.odd_line, self.add_line, self.ways):
                f.odd_slot.addWidget(w)
        self.steps_head.setVisible(not self.as_boxes)
        self.level_slot.setVisible(not self.as_boxes)      # its row is the page's
        self.buttons["fit"].setVisible(self.as_boxes)
        self.as_button.setText(AS_STEPS if self.as_boxes else AS_BOXES)
        self.as_button.setToolTip(AS_STEPS_TIP if self.as_boxes else AS_BOXES_TIP)
        self.middle.setCurrentWidget(self.boxes_page if self.as_boxes else f)

    def show_as_boxes(self, on=True):
        """"Show as boxes": the middle swapped for the boxes (Complex Encounter's canvas, as before), and
        "Show as steps" back. Nothing of either is lost: both are drawn from the same quest."""
        self.as_boxes = bool(on)
        self._place_middle()
        if self.as_boxes:
            self.canvas.fit_soon = True
            self.canvas.fit()
        return self.as_boxes

    def _card_pressed(self, what, arg, button):
        """A role card's button: the same calls the boxes make."""
        pos = button.mapToGlobal(QPoint(0, button.height())) if button is not None else None
        if what == "open":
            return self.edit(arg)
        if what == "remove":
            return self.remove(arg)
        if what == "change":
            return self.change_npc(pos)
        if what == "add" and arg == "finisher":       # "A second NPC"
            return self.add_finisher(pos)
        if what == "new" and arg == "finisher":
            return self.new_finisher()
        if what == "new":
            return self.make_for(arg)
        if what == "add":
            g = self.graph
            if g is None or not g.editable:
                return self.say("This quest is not in the builder's format: nothing of it is changed here.")
            return self.add_weenie(arg, pos)
        return None

    def add_finisher(self, pos=None):
        """"+ NPC that finishes it" on the giver's card, or Change… on the finisher's ("A second NPC"): another NPC,
        found as Change… finds the giver, finishes the quest; the return steps move to it. Only a quest on the
        simple form of Talk to me, Kill creatures or Kill the boss."""
        g = self.graph
        if g is None or not g.editable or g.does.get("wide"):
            return self.say(FIN_LISTS_TIP)
        if g.kind not in D.FINISHABLE:
            return self.say(FIN_BRING_TIP)
        got = self.ask_weenie("npc", "The NPC that finishes the quest", pos if pos is not None else
                              self.mapToGlobal(QPoint(0, 0)))
        if got is None:
            return self.say("No NPC was added: the quest stays as it was.")
        if got[0] != "wcid":
            return self.say("The NPC that finishes it must be a weenie of the project or Base ACE: make the NPC "
                            "first (\"New NPC…\" makes one in an NPC tab).")
        return self._set_finisher(g, int(got[1]))

    def _set_finisher(self, g, wcid):
        """NPC `wcid` made the quest's second NPC (picked or made), or refused, said."""
        if wcid == g.npc:
            return self.say(Q.SAME_NPC)
        q = g.does["quest"]
        if wcid == g.finisher:
            return self.say(f"{self.reading.label(wcid)} already finishes the quest.")
        if Q.is_vendor(self._npc_weenie(wcid)[0]):        # refused at the pick, in Problems' words (friction 9)
            return self.say(Q.shop_words(self.reading.label(wcid)))
        if not g.finisher:                       # mine: the lines a second NPC needs, from what is typed already
            if g.kind == D.TALK_TO and not str(q.get("done") or "").strip():
                q["done"] = q.get("first") or ""
            if not str(q.get("go_see") or "").strip():
                giver = self.reading.facts.get(g.npc)
                q["go_see"] = f"Go and see {giver.name if giver else self.reading.label(g.npc)} first."
        q["finisher"] = wcid
        self._edited(f"{self.reading.label(wcid)} finishes the quest: the player comes back to it. Nothing is "
                     f"written until File \u25b8 Save the quest.", fill=True)
        return wcid

    def npc_changeable(self):
        """Whether Change… can give the quest shown another NPC: a new quest never saved, as "New NPC…"'s answer
        takes one (`npc_made`), and one started empty with no NPC yet, changed or not (Choose…, `start_empty`)."""
        g = self.graph
        return g is not None and g is self.fresh and (self.dirty or not g.npc) and g.editable

    def change_npc(self, pos=None):
        """Change… on the NPC's card: another NPC found as "New quest…" finds one, given the quest in place of its
        own (`_take_npc`, as "New NPC…"'s answer is); only for a quest never saved."""
        g = self.graph
        if not self.npc_changeable():
            return self.say("The quest keeps its NPC: Change… is for a quest not saved yet. File \u25b8 New quest… "
                            "gives another NPC a quest.")
        got = self.ask_weenie("npc", "The NPC who gives the quest", pos if pos is not None else
                              self.mapToGlobal(QPoint(0, 0)))
        if got is None:
            return self.say("The quest keeps its NPC." if g.npc else NPC_NOT_CHOSEN)
        if got[0] != "wcid":
            return self.say("The quest's NPC must be a weenie of the project or Base ACE: make the NPC first "
                            "(\"New NPC…\" makes one in an NPC tab).")
        wcid = int(got[1])
        if wcid == g.npc:
            return self.say(f"{self.reading.label(wcid)} already gives the quest.")
        if not g.npc:
            return self.choose_npc(wcid, pos)
        return self._take_npc(g, wcid, self.reading.label(wcid))

    # ---- a quest started empty -----------------
    def start_empty(self):
        """+ New ▸ Quest…: an empty quest - no NPC, no name, Bring me an item, as the New quest window started - shown
        unchanged, so a tab closed untouched asks nothing; its NPC is chosen on its card (`choose_npc`), its kind and
        name on row 1. The graph, or None (said why)."""
        if self.project is None or self.reading is None:
            return self.say(self.gate()[1] or "Wait for the project's quests to be read.")
        g = Q.new_quest(None, D.BRING, "")
        self.graph, self.replace, self.adding, self.dirty = g, False, False, False
        self.fresh, self.started_empty = g, True
        self._show(fill=True)
        self._empty_read = copy.deepcopy(g.does)
        self.form.start_steps()
        self.canvas.fit_soon = True
        self.canvas.fit()
        self.say(EMPTY_STARTED)
        return g

    def lacking(self):
        """What the quest shown still needs before anything is written, in words, NPC first: only a quest started empty
        (or a template's copy with its NPC left for later) lacks either."""
        g = self.graph
        if g is None or not g.editable:
            return []
        return ([] if g.npc else [NEED_NPC]) + ([] if D.quest_name(g.name) else [NEED_NAME])

    def choose_npc(self, wcid, pos=None, label=None):
        """The NPC of a quest started empty, chosen on its card (Choose… or New NPC…): checked as the New quest window's
        NPC was (not found, not a creature, a vendor, a kind its quest keeps out), and how the quest joins an NPC that
        already gives a quest or has other emotes asked as it was (`_npc_way`); Cancel leaves the card as it was. A
        quest still as it started (its kind and name aside) is made exactly as the window's answer made it; one with
        changes keeps them, the NPC's own click and aloud lines taken as "New NPC…"'s answer takes them. The
        NPC, or None."""
        g = self.graph
        pos = pos if pos is not None else self.mapToGlobal(QPoint(0, 0))
        label = label or self.reading.label(wcid)
        self.form.read_into(g.does)
        name = g.name = D.quest_name(g.does["quest"]["name"])
        kind = g.kind
        first = self._npc_first(wcid)
        if first is None:
            return None
        w, dsc = first
        kept = Q.kinds_kept(dsc.does)
        if kept.get(kind):
            return self.say(f"{label} cannot be given a quest of this kind: {kept[kind][0]} The quest is as it was.")
        way = self._npc_way(w, dsc, wcid, kind, name, pos, no=NPC_NOT_CHOSEN)
        if way is None:
            return None
        replace, add = way
        if self._as_started(g):
            new = Q.new_quest(wcid, kind, name, does=dsc.does if dsc.does is not None else None)
        else:
            d = copy.deepcopy(g.does)
            own = dsc.does
            if own is not None and (own["click"].get("lines") or own["aloud"].get("lines")):
                d["click"], d["aloud"] = copy.deepcopy(own["click"]), copy.deepcopy(own["aloud"])
            new = Q.QuestGraph(name=name, npc=wcid, does=d, creatures=list(g.creatures), droppers=list(g.droppers),
                               item_timer=g.item_timer)
        self.graph, self.replace, self.adding, self.dirty = new, replace, add, True
        self.fresh = new
        self._show(fill=True)
        self.canvas.fit_soon = True
        self.canvas.fit()
        self.say(f"{label} gives the quest" + (", added beside its own emotes" if add else "")
                 + ". Nothing is written until File \u25b8 Save the quest.")
        return wcid

    def _as_started(self, g):
        """Whether quest `g`, started empty, is still as it started but for its kind and name: its description the empty
        one (`_empty_read`; the form's boxes read it back unchanged), and no weenie picked."""
        if g.creatures or g.droppers or g.item_timer:
            return False
        d = copy.deepcopy(g.does)
        d["quest"].update(kind=D.BRING, name="")
        return d == self._empty_read

    def _cards(self, g):
        """The role cards from the boxes just drawn (`keys`): names and WCIDs, and which controls work."""
        self._cards_of(g)
        self._light_new()

    # ---- the cards' New NPC… and New… ---------------------------------
    def new_blocked(self, role):
        """Why a card's New NPC… (`role` "npc") or New… ("item", "reward", "creature", "dropper") cannot be used
        now, in plain words, or "". New NPC… is lit as Change… is (a quest never saved); New… as Choose… is."""
        if role == "npc":
            return self.new_npc_blocked() if self.npc_changeable() else NEW_NPC_SAVED
        g = self.graph
        if g is None or not g.editable:
            return NEW_NOT_FORMAT
        if self.panel.handoff is None:
            return NEW_NO_WINDOW
        if self.project is None:
            return self.gate()[1] or "Pick a project first."
        return ""

    def _light_new(self):
        f = self.form
        for b, role in ((f.npc_new, "npc"), (f.bring_new, "item"), (f.dropper_new, "dropper"),
                        (f.kill_new, "creature"), (f.boss_new, "creature"), (f.reward_new, "reward")):
            why = self.new_blocked(role)
            b.setEnabled(not why)
            b.setToolTip(why or (CARD_NPC_TIP if role == "npc" else NEW_TIPS[role]))
        why = self.finisher_blocked() or self.new_npc_blocked()      # "A second NPC": its card's New NPC…
        f.finisher_new.setEnabled(not why)
        f.finisher_new.setToolTip(why or FIN_NEW_TIP)

    def finisher_blocked(self):
        """Why the quest shown cannot be given a second NPC now, in plain words, or "" ("A second NPC")."""
        g = self.graph
        if g is None or not g.editable or g.does.get("wide"):
            return FIN_LISTS_TIP
        return FIN_BRING_TIP if g.kind not in D.FINISHABLE else ""

    def new_finisher(self):
        """New NPC… on the "NPC, finishes the quest" card: File \u25b8 New NPC… (`new_npc`), its answer (`npc_made`)
        given this quest as its second NPC in place of the one it has (`_set_finisher`)."""
        why = self.finisher_blocked() or self.new_npc_blocked()
        if why:
            return self.say(why)
        g = self.graph
        said = self.new_npc()
        self.finisher_asked = g                     # after `new_npc`: its answer is this quest's second NPC
        self.say(f"The NPC tab: {said}. Save it there and it comes back here as the NPC that finishes {g.name}.")
        return said

    def _finisher_made(self, g, made):
        """New NPC…'s answer for a second NPC: put in the quest it was made for, or said why not."""
        if made.get("cancelled"):
            return self.say("No NPC was made in the NPC tab: the quest is as you left it.") or self.said
        wcid = int(made["wcid"])
        label = f"{made.get('name') or 'the NPC'} ({wcid})"
        if g is not self.graph or g is None or not g.editable:
            return self.say(f"{label} is saved in the project; the quest it was made for is no longer shown, so "
                            f"nothing was changed.") or self.said
        self._set_finisher(g, wcid)
        return self.said

    def make_for(self, role):
        """A card's New NPC… or New…: the weenie the card lacks made and, once written, put in the quest in that
        role, this tab shown again. New NPC… is File ▸ New NPC… (`new_npc`, its answer `npc_made` taking the NPC
        as Change… does); New… is the window's New weenie window listing the kind the role takes (`MADE_KINDS`),
        through the hand-off (`send_new_weenie_for`), answered at once to `npc_made`. What it did, in words."""
        why = self.new_blocked(role)
        if why:
            return self.say(why)
        if role == "npc":
            return self.new_npc()
        g = self.graph
        self.made_role, self.made_graph = role, g
        try:
            return self.panel.handoff.send_new_weenie_for(
                {"role": role, "kinds": MADE_KINDS[role], "quest": g.name or "", "project": self.project.name},
                self.npc_made, shows=getattr(self.panel, "tab_id", None))
        finally:
            self.made_role = self.made_graph = None

    def _weenie_made(self, role, made):
        """New…'s answer: the weenie made put in the quest as `role` (as Choose… puts one), or refused - not a
        creature for a creature's role, with the plan's own words, or a creature for an item's - the quest as it
        was. What it did, in words."""
        if made.get("cancelled"):
            return self.say(MADE_NONE) or self.said
        g, wcid = self.graph, int(made["wcid"])
        label = f"{made.get('name') or 'the weenie'} ({wcid})"
        if g is None or g is not self.made_graph or not g.editable or self.reading is None:
            return self.say(MADE_ELSEWHERE.format(label=label)) or self.said
        w, why = self._npc_weenie(wcid)
        if w is None:
            return self.say(why) or self.said
        creature = w.type in Q.CREATURE_TYPES
        if role in ("creature", "dropper") and not creature:
            what = ("drop the item" if role == "dropper" else "mark its killer" if g.kind == D.BOSS
                    else "count as a kill")
            return self.say(f"{label} is not a creature, so it cannot {what}: the quest is as it was.") or self.said
        if role in ("item", "reward") and creature:
            return self.say(MADE_CREATURE.format(label=label, role=MADE_AS[role])) or self.said
        self._put_weenie(role, wcid, MADE_PICKED.format(label=label, role=MADE_AS[role]))
        return self.said

    def _cards_of(self, g):
        f = self.form
        if g is None:
            return f.show_cards("none")
        r = self.reading

        def named(key):
            _role, wcid, _ln = self.keys[key]
            fa = r.facts.get(wcid) if (r is not None and wcid) else None
            return key, (fa.name if fa else (r.base_name(wcid) if r is not None and wcid else "")), wcid

        by = {}
        for key, (role, _wcid, _ln) in self.keys.items():
            by.setdefault(role, []).append(named(key))
        mode = "none" if not g.editable else "lists" if (g.does or {}).get("wide") else "simple"
        boss = g.editable and g.kind == D.BOSS
        creatures = by.get("creature", [])
        return f.show_cards(mode, npc=(by.get("npc") or [None])[0], finisher=(by.get("finisher") or [None])[0],
                            item=(by.get("item") or [None])[0],
                            reward=(by.get("reward") or [None])[0], creatures=[] if boss else creatures,
                            droppers=by.get("dropper", []), bosses=creatures + by.get("boss", []) if boss
                            else by.get("boss", []), changeable=self.npc_changeable(), name=g.name or "")

    # ---- the project ------------------------------------------------------------------
    def gate(self):
        """(project, "") when quests can be read and written in the current project, else
        (None, the one plain line saying what to set)."""
        g = (stubs.current_gate(self.panel.projects) if self.pinned is None
             else stubs.gate_of(self.panel.projects, self.pinned))
        if not g.ok:
            return None, g.message
        return self.panel.projects.registry.get(g.ready[0]), ""

    def _folders(self):
        return list(self.project.folders) if self.project is not None else []

    def quests_folder(self):
        return projectfolders.folder_for(self.project, projectfolders.QUESTS) if self.project is not None else None

    def script_folder(self):
        """The project's emote script folder (kind ES), where what a replace removes is kept."""
        return projectfolders.folder_for(self.project, projectfolders.ES) if self.project is not None else None

    def _script_names(self):
        return scriptedit.names({k: f.name for k, f in self.reading.facts.items()}, self.panel.lookups)

    def _project_changed(self, _what):
        if getattr(self.panel, "closed", False):
            return None                     # a Quest tab closed, its widgets gone before Python frees it
        project, _why = self.gate()
        if self.dirty and (project is None or self.project is None or project.name != self.project.name):
            return self.say(f"The quest shown belongs to \"{self.project.name}\" and is not saved: save it or "
                            f"discard its changes to work in another project.")
        if self.isVisible():
            self.read()
        elif not self.dirty:
            self.stale = True               # shown later, it reads the new project's quests then

    def showEvent(self, event):
        super().showEvent(event)
        if (self.reading is None or self.stale) and not self.dirty:
            self.read()
        self._fill_emotes()                 # its file may have been changed in another panel meanwhile

    def folder_told(self, scan):
        """A folder of the project's was told of a save or read again elsewhere
        (`Projects.wrote`, through the panel): the project's quests are read again now
        when the page is shown, else when it is next shown - never over a quest with
        changes, which is read again once saved or discarded."""
        if self.project is None or not any(_overlaps(scan.folder, f) for f in self._folders()):
            return
        self.stale = True
        self.catch_up()

    def catch_up(self):
        """Read the project again if a folder of it changed since, and the page is shown and
        holds no unsaved quest."""
        if self.stale and not self.dirty and self.isVisible():
            self.read()

    def read(self):
        """Read the current project's quests on the panel's reader thread. False when
        there is nothing to read, said why."""
        project, why = self.gate()
        if project is None:
            self.project, self.reading, self.reading_wait = None, None, False
            self.say(why)
            self._show()
            return False
        if self.dirty and self.project is not None and project.name != self.project.name:
            self.say(f"The quest shown belongs to \"{self.project.name}\" and is not saved: save it or discard "
                     f"its changes first.")
            return False
        self.project = project
        if self.wanted is None and self.graph is not None:
            self.wanted = self.graph.npc
        self.token += 1
        self.reading_wait = True
        self.stale = False
        qf = self.quests_folder()
        self.panel.read_quests(self.token, self._folders(), [qf] if qf else [])
        self.say(f"Reading the quests of project \"{project.name}\"…")
        self._enable()
        return True

    def read_done(self, token, reading):
        if token != self.token:
            return                      # an older read's: a newer one is on its way
        self.reading = reading
        self.reading_wait = False
        qs = reading.quests
        qf = os.path.normcase(os.path.abspath(self.quests_folder() or "\0"))
        unread = [(p, why) for p, why in reading.unread
                  if not os.path.normcase(os.path.abspath(p or "\0")).startswith(qf + os.sep)]
        # the quests folder's own files are its quest rows, read as such: not said as passed over
        others = [(p, w) for p, w in reading.others
                  if not os.path.normcase(os.path.abspath(p or "\0")).startswith(qf + os.sep)]
        mine = sum(1 for g in qs if g.editable)
        odd = len(qs) - mine
        words = ((f"No quests yet in {self.project.name}" if not mine else
                  f"{mine} quest{'' if mine == 1 else 's'} in {self.project.name}")
                 + (f", and {odd} more that the builder cannot edit." if odd else ".")
                 + (f" {counted(len(unread), 'file')} could not be read{names_said(unread)}." if unread else "")
                 + (f" {counted(len(reading.landblocks), 'landblock file')}, read by the Landblock editor"
                    f"{names_said(reading.landblocks)}." if reading.landblocks else "")
                 + (f" {counted(len(reading.events), 'event file')}, read by Quests/Events SQL Editor"
                    f"{names_said(reading.events)}." if reading.events else "")
                 + (f" {counted(len(others), 'file')} of recipes, treasure tables or other tables passed over, "
                    f"not weenies{names_said([p for p, _w in others])}." if others else ""))
        wanted, self.wanted = self.wanted, None
        if not self.dirty:
            g = reading.graph_of(wanted) if wanted is not None else None
            if g is not None:
                self.open_graph(g)
            else:
                self.graph = None
                self._show()
        else:
            self._show()
        self.say((self.saved_words + " " + words) if self.saved_words else words)
        self.saved_words = ""
        if self.place.waiting:
            self.place.go()             # saved for "Place in the Landblock editor…": the files are read again

    def say(self, text):
        """Say it: on a Quest tab, on the window's status bar (`tell_line`); kept as the last words said."""
        self.said = text
        self.panel.said = text
        tell = getattr(self.panel, "tell_line", None)       # a Quest tab: the window's status bar
        if tell is not None:
            tell(text)

    # ---- the quest shown ---------------------------------------------------------------
    def open_graph(self, g):
        self.graph = copy.deepcopy(g)
        self.replace = self.adding = False
        self.dirty = False
        self._show(fill=True)
        self.form.start_steps()
        self.canvas.fit_soon = True
        self.canvas.fit()

    def _names(self):
        r = self.reading
        out = {}
        if self.graph is not None and r is not None:
            for w, _k in Q.boxes_of(self.graph):
                out[w] = r.name_of(w)
        return out

    def _show(self, fill=False):
        """Everything shown from the graph: the boxes, the form, the plan."""
        g = self.graph
        self._sync_stubs()
        if g is not self._lists_why:
            self.form.why_lists.setVisible(False)
        if g is None:
            self.plan = None
            self.canvas.grey = False
            self.canvas.show_tree(None, NO_QUEST if self.project is not None else
                                  (self.gate()[1] or NO_QUEST), live=False)
            self.odd_line.setText("")
            self.odd_line.hide()
            self._show_ways(False, "")
            self.form.setEnabled(False)
            self._cards(None)
            self._fill_files()
            self._fill_emotes()
            self._enable()
            return
        self.plan = self._plan()
        editable = g.editable
        names = _Names(self.reading, self._names())
        self.form.lacking = self.lacking()
        if fill and editable:
            self.form.fill(g.does, names, g.item_timer, set(self.reading.base_quests) if self.reading else ())
        elif editable:
            self.form.show_words(g.does, names, set(self.reading.base_quests) if self.reading else ())
        self.form.parts.set_why(g.why if editable and g.fmt == Q.PART else "")
        self.form.setEnabled(True)           # Open weenie on the NPC's card works for any quest (`show_cards`)
        self.canvas.grey = not editable
        self.canvas.show_tree(self._tree(g))
        self._cards(g)
        self.odd_line.setVisible(not editable)
        self.odd_line.setText(("Not in the builder's format, so drawn and not changed here: " + " ".join(g.reasons))
                              if not editable else "")
        self.odd_line.setToolTip(self.odd_line.text())
        self._ways(g, editable)
        self._fill_files()
        self._fill_emotes()
        self._enable()

    def _ways(self, g, editable):
        """The two ways to give an NPC not in the format a quest from here. Add is greyed,
        with the clashes on one line, when no kind of quest can be added beside its
        emotes; for a quest being added whose name or item clashes, the plan's refusal is
        on the line and Replace is offered beside it."""
        if not g.npc:
            return self._show_ways(False, "")
        if not editable:
            w, _why = self._npc_weenie(g.npc)
            if Q.is_vendor(w):                  # a vendor: no quest at all, so neither way
                return self._show_ways(True, Q.shop_words(self.reading.label(g.npc)), add=False, replace=False)
            can = Q.addable(w, self.reading.label, self.reading.label(g.npc)) if w is not None else {}
            if w is not None and all(can.values()):
                why = list(dict.fromkeys(t for kind in can for t in can[kind]))
                self.add_button.setEnabled(False)
                return self._show_ways(True, CANNOT_ADD.format(why=" ".join(why)))
            self.add_button.setEnabled(w is not None)
            return self._show_ways(True, "")
        if self.adding and self.plan is not None and self.plan.clashes:
            return self._show_ways(True, CANNOT_ADD.format(why=" ".join(self.plan.clashes)), add=False)
        return self._show_ways(False, "")

    def _show_ways(self, on, line, add=True, replace=True):
        self.ways.setVisible(on)
        self.add_button.setVisible(on and add)
        self.replace_button.setVisible(on and replace)
        self.add_line.setText(line)
        self.add_line.setToolTip(line)
        self.add_line.setVisible(bool(line))

    def file_rows(self):
        """File's rows while this page is shown (core/filemenu.py): New quest… and
        New NPC…; Reload from disk (F5), the project's quests read again; Save the quest
        (Ctrl+S) and Save as template…; a greyed Save the quest says why."""
        b = self.buttons["save"]
        if b.isEnabled():
            b.setToolTip("Write every file listed under \"What will be written\", after asking")
        else:
            b.setToolTip("Nothing to save: open or start a quest and change it first" if not self.dirty else
                         "Not saved as it is: the list under \"What will be written\" says why")
        return [(self.buttons["new"], "new"), self.buttons["npc"], (self.buttons["again"], "reload"),
                (b, "save"), self.buttons["template"]]

    def edit_rows(self):
        """Edit's rows while this page is shown: Discard changes…."""
        d = self.buttons["discard"]
        d.setToolTip("Forget the changes made to this quest since it was opened" if d.isEnabled()
                     else "No changes to forget")
        return [d]

    def _enable(self):
        has = self.project is not None
        self.buttons["new"].setEnabled(has)
        why = self.new_npc_blocked()
        self.buttons["npc"].setEnabled(not why)
        self.buttons["npc"].setToolTip(f"New NPC…: {why}" if why else f"New NPC…: {NEW_NPC_TIP}")
        self.buttons["again"].setEnabled(has)
        self.buttons["fit"].setEnabled(self.graph is not None)
        why = self.template_blocked()
        self.buttons["template"].setEnabled(not why)
        self.buttons["template"].setToolTip(f"{AS_TEMPLATE}: {why}" if why else f"{AS_TEMPLATE}: {AS_TEMPLATE_TIP}")
        self.place.update()
        self.buttons["discard"].setEnabled(self.dirty)
        ok = bool(self.dirty and self.plan is not None and not self.plan.refused
                  and any(c.what != Q.SKIP for c in self.plan.changes))
        self.buttons["save"].setEnabled(ok)
        told = getattr(self.panel, "quest_changed", None)   # a Quest tab: its title, dock, Undo and Save
        if told is not None:
            told()

    def _plan(self):
        g, r = self.graph, self.reading
        if g is None or r is None or g.does is None:
            return Q.Plan(refused=["This quest is not in the builder's format: nothing of it is written."]) \
                if g is not None and g.does is None else None
        lacks = self.lacking()
        if lacks:                           # a quest started empty: nothing worked out until it has an NPC and a name
            return Q.Plan(refused=lacks)
        project = self.project
        try:
            return Q.plan(g, r, next_free=lambda kind, taken: self.panel.projects.next_free(project.name,
                                                                                             taken=taken, kind=kind),
                          folder_of=lambda kind: projectfolders.folder_for(project, projectfolders.WEENIES, kind),
                          quests_folder=self.quests_folder(), lookups=self.panel.lookups, replace=self.replace,
                          script_folder=self.script_folder(), script_names=self._script_names,
                          script_spells=getattr(self.panel.lookups, "spell_names", None) or {},
                          add=self.adding, lib=r._lib if r._lib is not None else baseace.library())
        except Exception as err:            # noqa: BLE001 - a plan that cannot be made is a refusal, said
            return Q.Plan(refused=[f"The quest cannot be worked out: {err}"])

    # ---- the boxes -------------------------------------------------------------------------
    def _tree(self, g):
        r = self.reading
        tree = cv.Tree()
        self.keys = {}
        copies = self.plan.copies if self.plan is not None and not self.plan.refused else {}
        changed = {c.wcid for c in (self.plan.changes if self.plan is not None else ()) if c.what == Q.CHANGE}
        must = set(copies)

        def add(key, wcid, kind, role, parent, how="", link=None):
            if key in tree.by_key:
                return tree.by_key[key]
            f = r.facts.get(wcid) if (r is not None and wcid) else None
            name = f.name if f else (r.name_of(wcid) if r is not None and wcid else "")
            words = ROLE_WORDS[role]
            if wcid and f is None and r is not None and r.is_stub(wcid):
                words += ": a blank placeholder of the project, not a weenie file yet"
            elif wcid and f is None:
                words += (": Base ACE's, copied into the project when saved" if wcid in must
                          else ": Base ACE's" if name else ": not in the project or Base ACE")
            marks = ("new",) if wcid in copies else ("changed",) if wcid in changed else ()
            b = cv.Box(key=key, wcid=wcid, parent=parent, link=cv.ROOT if parent is None else cv.SPAWN,
                       name=name or (g.name if role == "npc" and not wcid else ""), kind=kind, words=words, how=how,
                       marks=marks, depth=0 if parent is None else parent.depth + 1,
                       icon=(f.icon if f is not None else cv.base_icon(wcid) if name else None))
            if parent is None:
                tree.root = b
            else:
                parent.children.append(b)
            tree.boxes.append(b)
            tree.by_key[key] = b
            if wcid:
                tree.first.setdefault(wcid, b)
            self.keys[key] = (role, wcid, link)
            return b

        root = add(("npc", g.npc or 0), g.npc, NPC if g.npc else cv.UNKNOWN, "npc", None,
                   "" if g.npc else "no NPC in the project gives it")
        if g.editable:
            links = Q.links_of(g)
            item = Q.item_of(g)
            end = root                          # "A second NPC": what it checks and gives hangs from its box
            if g.finisher:
                end = add(("finisher", g.finisher), g.finisher, NPC, "finisher", root, "finishes the quest",
                          next(ln for ln in links if ln.kind == Q.FINISH))
            if item:
                timer = any(ln.kind == Q.TIMER for ln in links)
                it = add(("item", item), item, cv.ITEM, "item", root,
                         "handed in" + ("; carries its pick-up timer" if timer else ""),
                         next(ln for ln in links if ln.kind == Q.HANDIN))
                for ln in links:
                    if ln.kind == Q.DROP:
                        add(("dropper", ln.src), ln.src, cv.CREATURE, "dropper", it, ln.words, ln)
            for ln in links:
                if ln.kind in (Q.KILLS, Q.MARK):
                    add(("creature", ln.src), ln.src, cv.CREATURE, "boss" if ln.kind == Q.MARK else "creature",
                        end, ln.words, ln)
                elif ln.kind == Q.GIVES:
                    add(("reward", ln.dst), ln.dst, REWARD, "reward", end, ln.words, ln)
            others = Q.other_parts(g, r)          # an NPC with several quests: each drawn, the first's editable
            if others:
                for b in tree.boxes[1:]:
                    b.how = f"quest 1: {b.how}"
                root.words = f"NPC: gives {len(others) + 1} quests"
            for k, qname, part_links in others:
                for ln in part_links:
                    wcid = ln.dst if ln.kind == Q.GIVES else ln.src
                    kind = {Q.HANDIN: cv.ITEM, Q.GIVES: REWARD}.get(ln.kind, cv.CREATURE)
                    add(("part", k, ln.kind, wcid), wcid, kind, "part", root, f"quest {k + 1} ({qname}): {ln.words}",
                        ln)
        else:
            items = {}
            for ln in g.stored:
                if ln.kind in (Q.HANDIN, Q.TIMER) and ln.src:
                    items[ln.src] = add(("item", ln.src), ln.src, cv.ITEM, "item", root, ln.words, ln)
            for ln in g.stored:
                if ln.kind == Q.GIVES and ln.dst:
                    add(("reward", ln.dst), ln.dst, REWARD, "reward", root, ln.words, ln)
                elif ln.kind in (Q.KILLS, Q.MARK) and ln.src and ln.src != g.npc:
                    add((ln.kind, ln.src), ln.src, cv.CREATURE, "creature", root,
                        ln.words + (f" ({ln.quest})" if ln.quest else ""), ln)
                elif ln.kind == Q.DROP and ln.src:
                    add(("dropper", ln.src, ln.dst), ln.src, cv.CREATURE, "dropper", items.get(ln.dst, root),
                        ln.words, ln)
        return tree

    def box_menu(self, key):
        """A right click on a box: the box's own buttons, as the canvas draws them and in their
        words (Open weenie, Emotes (weenie tab, Outline), Remove, + Add), run as pressing them."""
        box = self.canvas.box(key)
        if box is None:
            return None
        have = self._buttons_of(box)
        said = self.canvas.labels
        items = [lk.Item(said[n], n) for n in ("edit", "signal", "remove", "add") if n in have]
        if not items:
            return None
        name = self.ask_menu(items, self.canvas.anchor(key))
        return self._pressed(name, key) if name else None

    def _buttons_of(self, box):
        role = self.keys.get(box.key, ("",))[0]
        emotes = ("signal",) if role == "npc" and box.wcid else ()     # "Emotes": the advanced emote editor
        if self.graph is None or not self.graph.editable:
            return ("edit",) + emotes if box.wcid else ()
        if role == "part":                       # another quest of the NPC: changed on the form's tab of its own
            return ("edit",) if box.wcid else ()
        return ("edit",) + emotes + ("remove", "add") if role in ("npc", "item") else ("edit", "remove")

    def _pressed(self, name, key):
        if key is not None and key != self.canvas.picked_key:
            self.canvas.pick(key)
        if name == "edit":
            return self.edit(key)
        if name == "remove":
            return self.remove(key)
        if name == "add":
            return self.add(key)
        if name == "signal":
            return self.emotes(key)
        if name == "context":
            return self.box_menu(key)
        return None

    def emotes(self, key):
        """"Emotes" on the NPC's box: the NPC's weenie tab opened on its Emotes tab's Outline
        (the hand-off's `send_outline`; step 2 of the window's rebuild, piece 3), its file as
        it is on disk, or one of ACE's own by its WCID (saved into the project, same WCID). With the quest's
        emotes for it not yet in its file, it asks to save first (`_emotes_unsaved`; his item 33, Dec 7)."""
        role, wcid, _ln = self.keys.get(key, (None, None, None))
        if not wcid:
            return self.say("This box has no weenie to open.")
        p = self.panel
        if p.handoff is None:
            return self.say("A weenie's tab cannot be opened from here.")
        if role == "npc" and self.npc_unsaved() is not None:
            return self._emotes_unsaved()
        f = self.reading.facts.get(wcid) if self.reading is not None else None
        req = {"wcid": wcid, "path": f.path} if f is not None else {"wcid": wcid, "base": True}
        said = p.handoff.send_outline(req)
        self.say(f"The weenie tab says: {said}" + (" This quest's changes to it are not saved yet: the weenie tab "
                                                    "has the file as it is on disk." if self.dirty and
                                                    f is not None else ""))
        return said

    def npc_unsaved(self, plan=None):
        """The plan's change to the NPC's own file when the quest has emotes for it not on disk (a new file, or
        one Save changes), else None: what its weenie tab would not show."""
        p = self.plan if plan is None else plan
        if not self.dirty and plan is None or p is None or p.refused or p.graph is None or not p.graph.npc:
            return None
        return next((c for c in p.changes if c.wcid == p.graph.npc and c.what != Q.SKIP and not c.script), None)

    def _emotes_unsaved(self):
        """Emotes on the NPC whose emotes are only in this quest: asks to save first, naming every file the save
        writes. Yes saves the quest and its NPC, then opens the NPC's file, as written, on Outline. No writes
        nothing and hands the NPC, as the save would write it, to a weenie tab as an unsaved draft
        (`_hand_unsaved`)."""
        p, g = self.plan, self.graph
        label = self.reading.label(g.npc) if self.reading is not None else str(g.npc)
        todo = [c for c in p.changes if c.what != Q.SKIP]
        files = "\n".join(("new" if c.what == Q.NEW else "changed") + f": {c.path}" for c in todo)
        npc = self.npc_unsaved()
        if not self.panel.ask_yes(EMOTES_SAVE_ASK.format(npc=label, quest=g.name, n=counted(len(todo), "file"),
                                                         files=files,
                                                         file=npc.path)):
            return self._hand_unsaved(npc, label)
        if not self.save(confirmed=True):
            return None                     # the save said why
        c = self.npc_unsaved(self.saved_plan)
        said = self.panel.handoff.send_outline({"wcid": c.wcid, "path": c.path})
        self.say(f"{self.saved_words} The weenie tab says: {said}")
        return said

    def _hand_unsaved(self, c, label):
        """Item 33's No: the NPC's file as the save would write it (`c`, the plan's change to it) handed to a
        weenie tab as an unsaved draft, its Save writing `c.path`; nothing written here. Refused, and said,
        when the file is not what the quest was worked out from (changed, or made since)."""
        if c.what == Q.NEW and os.path.exists(c.path):
            return self.say(EMOTES_MADE.format(file=c.path))
        if c.what != Q.NEW:
            try:
                with open(c.path, "rb") as fh:
                    now = fh.read().decode("utf-8-sig")
            except (OSError, UnicodeDecodeError):
                now = None
            if now != c.before:
                return self.say(EMOTES_STALE.format(file=c.path))
        said = self.panel.handoff.send_outline({"wcid": c.wcid, "path": c.path, "text": c.text})
        self.say(EMOTES_HANDED.format(npc=label, said=said))
        return said

    def _over_tab(self, todo):
        """"Save the quest" with its NPC's file open unsaved in a weenie tab (item 33): asked first. True to go on."""
        npc = self.npc_unsaved(self.plan)
        unsaved = getattr(self.panel, "unsaved", None)
        if npc is None or unsaved is None or npc not in todo:
            return True
        tab = unsaved.holds(npc.path)
        return tab is None or self.panel.ask_yes(SAVE_OVER_TAB.format(file=npc.path, tab=tab))

    def edit(self, key):
        """Open the box's weenie in the Weenie panel (the hand-off); the NPC's box opens the NPC's
        weenie tab on its Actions heading (step 4 of the window's rebuild, piece 2; the hand-off's
        `send_npc_actions`), its file as it is on disk, or one of ACE's own by its WCID."""
        role, wcid, _ln = self.keys.get(key, (None, None, None))
        if not wcid:
            return self.say("This box has no weenie to open.")
        p = self.panel
        if role == "npc" and p.handoff is not None:
            f = self.reading.facts.get(wcid) if self.reading is not None else None
            req = {"wcid": wcid, "path": f.path} if f is not None else {"wcid": wcid, "base": True}
            said = p.handoff.send_npc_actions(req)
            self.say(f"The weenie tab says: {said}" + (" This quest's changes to it are not saved yet: the weenie "
                                                        "tab has the file as it is on disk." if self.dirty and
                                                        f is not None else ""))
            return said
        f = self.reading.facts.get(wcid) if self.reading is not None else None
        opener = getattr(p, "weenie_opener", None)          # a Quest tab: a weenie tab, the frame's (`questtab.py`)
        if opener is not None:
            name = os.path.basename(f.path) if f is not None else self.reading.label(wcid)
            tid = opener(f.path, None) if f is not None else opener("", wcid)
            return self.say((f"Opened {name} as a tab." if tid else f"{name} could not be opened as a tab.")
                            + (" This quest's changes to it are not saved yet: the file is as it is on disk."
                               if tid and f is not None and self.dirty else ""))
        if p.handoff is None:
            return self.say("A weenie tab cannot be opened from here.")
        if f is not None:
            said = p.handoff.send_open_file(f.path)
            self.say(f"The weenie's tab says: {said or 'opened ' + os.path.basename(f.path)}."
                     + (" This quest's changes to it are not saved yet: the file is as it is on disk."
                        if self.dirty else ""))
            return said
        said = p.handoff.send_open_weenie(wcid)
        copied = self.plan is not None and wcid in self.plan.copies
        self.say(f"The weenie's tab says: {said}." + (" It is a Base ACE weenie, shown to read: saving the quest "
                                                       "copies it into the project, and the copy is the one to edit."
                                                       if copied else ""))
        return said

    def remove(self, key):
        """Take the box's link away (`quests.without`): what it wrote comes off when saved."""
        role, wcid, ln = self.keys.get(key, (None, None, None))
        if self.graph is None or not self.graph.editable:
            return self.say("This quest is not in the builder's format: nothing of it is changed here.")
        if role == "npc":
            return self.say("The NPC gives the quest, so it stays: change what it says on the right, or pick "
                            "another quest.")
        if role == "finisher":
            self.graph = Q.without(self.graph, ln)
            return self._edited(f"{self.reading.label(wcid)} no longer finishes the quest: the quest is back to one "
                                f"NPC, {self.reading.label(self.graph.npc)}. Nothing is written until File \u25b8 "
                                f"Save the quest.", fill=True) or True
        try:
            g = Q.without(self.graph, ln)
        except ValueError as err:
            return self.say(str(err))
        self.graph = g
        self._edited(f"{self.reading.label(wcid)} is no longer part of the quest. Nothing is written until "
                     f"File \u25b8 Save the quest.")
        return True

    def add(self, key):
        """"+ Add" on the NPC (a creature, the item, the reward) or the item (a creature
        that drops it): what, then which weenie, in the search window."""
        role, _wcid, _ln = self.keys.get(key, (None, None, None))
        g = self.graph
        if g is None or not g.editable:
            return self.say("This quest is not in the builder's format: nothing of it is changed here.")
        pos = self.canvas.anchor(key, "add")
        if role == "item":
            options = [lk.Item("A creature that drops it on death", "dropper")]
        else:
            options = []
            if g.kind == D.KILL:
                options.append(lk.Item("A creature that counts as a kill", "creature"))
            elif g.kind == D.BOSS:
                options.append(lk.Item("A boss whose death marks its killer", "creature"))
            elif g.kind == D.BRING:
                options.append(lk.Item("Another item to bring (in place of this one)" if Q.item_of(g)
                                       else "The item to bring", "item"))
            options.append(lk.Item("Another reward item (in place of this one)" if Q.reward_of(g)
                                   else "A reward item", "reward"))
        what = options[0].key if len(options) == 1 else self.ask_menu(options, pos)
        if what is None:
            return self.say("Nothing was added.")
        return self.add_weenie(what, pos)

    def add_weenie(self, what, pos=None):
        """Find the weenie and put it in the quest: `what` "creature", "dropper", "item" or
        "reward"."""
        pos = pos if pos is not None else self.canvas.anchor(self.canvas.picked_key, "add")
        search = "creature" if what in ("creature", "dropper") else "item"
        title = {"creature": "A creature for the quest", "dropper": "A creature that drops the item",
                 "item": "The item to bring", "reward": "The reward item"}[what]
        got = self.ask_weenie(search, title, pos)
        if got is None:
            return self.say("Nothing was added.")
        if got[0] != "wcid":
            return self.say("A quest's box takes a weenie of the project or Base ACE: make the weenie first "
                            "(no placeholder is made here).")
        return self._put_weenie(what, int(got[1]))

    def _put_weenie(self, what, wcid, words=None):
        """A weenie picked (Choose…, + Add) or made (New…) put in the quest as `what`; its WCID, or None (said)."""
        g = self.graph
        if what == "creature":
            if wcid in g.creatures:
                return self.say(f"{self.reading.label(wcid)} is already part of the quest.")
            g.creatures.append(wcid)
        elif what == "dropper":
            if wcid in g.droppers:
                return self.say(f"{self.reading.label(wcid)} already drops the item.")
            g.droppers.append(wcid)
        elif what == "item":
            g.does["quest"]["item"] = wcid
        else:
            g.does["quest"]["reward"] = wcid
        self._edited(words or f"{self.reading.label(wcid)} added. Nothing is written until File \u25b8 Save the quest.",
                     fill=True)
        return wcid

    # ---- the form ------------------------------------------------------------------------
    def _form_changed(self):
        g = self.graph
        if g is None or not g.editable:
            return
        self.form.read_into(g.does)
        self.from_form = True
        try:
            if g.does.get("wide"):                        # names read from an NPC stay as written until edited
                g.name = g.does["quest"]["name"]          # (`npcaction.rename_part` makes an edited one safe)
                return self._edited()
            name = D.quest_name(g.does["quest"]["name"])
            g.does["quest"]["name"] = g.name = name       # one name: the graph's is the description's
            self._edited()
        finally:
            self.from_form = False

    def widen_with(self, reply, group, button=None, kind=None):
        """"+ line", "+ reward" or "+ other" under one of a new quest's replies: the quest made
        lists (`npcaction.widen`, writing just what it wrote) and a row of the kind asked put in
        that reply (`reply` a field of the form: "took", "first", "again"...). The row, or
        None (said why)."""
        g = self.graph
        if g is None or not g.editable:
            return None
        if kind is None:
            kind = self.form.parts.ask_kind(group, button)
        if not kind:
            return None
        self.form.read_into(g.does)
        d = D.widen(g.does, self._names())
        if d is g.does:
            missing = D.build(g.does, self._names()).missing
            return self.say("Finish the quest first: " + (missing[0] if missing else "it is not complete yet."))
        g.does = d
        self._edited(fill=True)
        self.form.widened()
        self._lists_why = g                 # the line stays while this quest is the one shown
        role = D.TEXT_ROLES[d["wide"]["parts"][0]["kind"]].get(reply)
        got = self.form.parts.add_to_role(role, kind) if role else None
        if got is None:
            self.say("This quest has no such reply: add the row to one of its lists.")
        return got

    def _ask_item(self, title):
        """The search window for an item a row gives or the item handed in: a WCID, or None."""
        got = self.ask_weenie("item", title, self.form.mapToGlobal(QPoint(0, 0)))
        return int(got[1]) if got is not None and got[0] == "wcid" else None

    def _form_choose(self, what):
        if self.graph is None or not self.graph.editable:
            return None
        if what == "no reward":
            self.graph.does["quest"]["reward"] = 0
            return self._edited("No reward item.", fill=True)
        button = self.form.bring_choose if what == "item" else self.form.reward_choose
        return self.add_weenie(what, button.mapToGlobal(QPoint(0, button.height())))

    def _form_timer(self, on):
        if self.graph is not None and self.graph.editable:
            self.graph.item_timer = bool(on)
            self._edited()

    def _edited(self, words=None, fill=False):
        self.dirty = True
        self._show(fill=fill)
        if words:
            self.say(words)

    # ---- what will be written ------------------------------------------------------------
    def _fill_files(self):
        p, g = self.plan, self.graph
        rows, notes = [], []
        found = self.findings = []          # (level, words) of the notes: a Quest tab's Problems
        if p is not None:
            for c in p.changes:
                name = os.path.basename(c.path)
                if c.what == Q.SKIP:
                    what = "already there, left as it is"
                elif c.script:
                    what = "new: the emotes taken out, kept as a script"
                elif c.wcid is None:
                    what = "new quest file"
                elif c.copy_of:
                    whose = "the project's own" if c.copy_of in self.reading.facts else "Base ACE's"
                    what = f"new: a copy of {whose} {self.reading.label(c.copy_of)} as WCID {c.wcid}"
                elif c.what == Q.NEW:
                    what = "new"
                else:
                    what = "changed"
                rows.append((name, what))
            copies = emotefiles.would_write([(c.path, c.text) for c in p.changes
                                            if c.wcid is not None and c.what != Q.SKIP])
            if copies and not p.refused:
                rows.append((savewords.copy_row_words(copies), "EmoteScript copies, written beside the weenies"))
            if p.refused:
                notes.append("<b>Not saved as it is:</b> " + " ".join(_esc(t) for t in p.refused))
                found.append(("error", "Not saved as it is: " + " ".join(p.refused)))
            elif p.kept:
                notes.append(_esc(Q.KEPT_LINE))
                found.append(("note", Q.KEPT_LINE))
            notes += [_esc(t) for t in p.warnings]
            found += [("warning", t) for t in p.warnings]
        if g is not None and self.reading is not None and g.editable and p is not None and not p.refused:
            mine = {g.name.casefold()} | {q.name.casefold() for q in Q.rows_of(g)}
            boxes = {w for w, _k in Q.boxes_of(g)}
            for pr in Q.problems(self.reading, [g]):
                # another quest's hand-in from nowhere is its own finding, not this quest's, even when
                # it is the same item (three quests handing in one Apple said it three times)
                if pr.quest.casefold() in mine or (set(pr.wcids) & boxes
                                                   and pr.kind not in (Q.ROWS_DIFFER, Q.NO_SOURCE)):
                    notes.append(_esc(pr.words))
                    found.append(("warning", pr.words))
            new_rows = [c for c in p.changes if c.wcid is None and c.what == Q.NEW and not c.script]
            if new_rows:
                names = [qe.read_quest(c.text).name for c in new_rows]
                notes.append(_esc(IMPORT_LINE.format(cmds=" and ".join(f"/import-sql quest {n}" for n in names))))
                found.append(("note", IMPORT_LINE.format(cmds=" and ".join(f"/import-sql quest {n}" for n in names))))
        if g is not None and p is not None and not p.refused and not any(c.what != Q.SKIP for c in p.changes):
            notes.insert(0, "Nothing to write: the files already say this.")
            found.insert(0, ("note", "Nothing to write: the files already say this."))
        self.files_model.set_rows(rows, list(range(len(rows))))
        self.notes.setText("<br>".join(notes))
        self.notes.setVisible(bool(notes))
        self.show_file(0 if rows else -1)

    def _emotes_showing(self):
        return self.right.currentWidget() is self.emotes_page and self.isVisible()

    def _npc_change(self, g):
        """The plan's change to the quest's NPC file (its copy, for one of Base ACE's), or None."""
        p = self.plan
        if p is None or p.refused or not self.dirty:
            return None
        return next((c for c in p.changes if not c.script and c.what != Q.SKIP and c.text
                     and (c.wcid == g.npc or (c.copy_of is not None and c.copy_of == g.npc))), None)

    def _npc_stamp(self, wcid):
        """What says the NPC's file is the same as last read: its path, time and size (one
        of Base ACE's: the library file's), or None."""
        row = self._own_rows("npc").get(wcid)
        f = self.reading.facts.get(wcid)
        path = row.path if row is not None and row.path else (f.path if f is not None else None)
        try:
            if path:
                st = os.stat(path)
                return path, st.st_mtime_ns, st.st_size
        except OSError:
            return path, None, None
        return "base", wcid

    def _fill_emotes(self):
        """"Its emotes now": filled whenever the tab is shown - picked, the page
        shown again, a quest picked or edited while it shows - and never while hidden. The
        NPC's file is read again whenever its time or size changed (a save in another
        panel, the advanced emote editor's included), else kept; with changes not saved, the
        box shows the NPC's emotes as Save will write them, the line saying so."""
        g, r = self.graph, self.reading
        if g is None or not g.npc or r is None:
            self._emotes_seen = None
            return self._set_emotes("No quest is picked, so there are no emotes to show.", "")
        if not self._emotes_showing():
            return None                     # filled when shown: nothing parsed for a hidden tab
        names = scriptedit.names({k: f.name for k, f in r.facts.items()}, self.panel.lookups)
        spells = getattr(self.panel.lookups, "spell_names", None) or {}
        key = (id(r), g.npc, self._npc_stamp(g.npc))
        if self._emotes_seen is None or self._emotes_seen[0] != key:
            w, why = self._npc_weenie(g.npc)
            if w is None:
                text, line = "", why
            elif not w.emotes:
                text, line = "", f"{r.label(g.npc)} has no emotes."
            else:
                text = render(w.emotes, names=names, spells=spells)
                line = EMOTES_LINE + ("" if g.npc in r.facts else " This one is Base ACE's own, not yet copied "
                                                                    "into the project.")
            self._emotes_seen = (key, text, line, len(w.emotes) if w is not None else 0)
        _k, text, line, n = self._emotes_seen
        c = self._npc_change(g)
        if c is not None:
            try:
                after = sqlread.parse(c.text).emotes
                text = render(after, names=names, spells=spells) if after else ""
                line = EMOTES_PLANNED.format(n=n, s="" if n == 1 else "s")
            except (sqlread.SqlParseError, ValueError) as err:
                line = f"Its emotes after Save cannot be shown: {getattr(err, 'said', None) or err}"
        self._set_emotes(line, text)

    def _set_emotes(self, line, text):
        self.emotes_line.setText(line)
        self.emotes_line.setToolTip(line)
        if text != self.emotes_box.toPlainText():
            self.emotes_box.setPlainText(text)

    def show_file(self, row):
        p = self.plan
        if p is None or not 0 <= row < len(p.changes):
            self.sql.setPlainText("")
            return
        c = p.changes[row]
        text = c.text if c.what != Q.SKIP else \
            f"-- {os.path.basename(c.path)} is already in the project's quests folder: it is left as it is, not written.\n"
        light = sqlcolour.of(self.sql)
        if light is not None:               # a script is not SQL: plain
            light.setDocument(None if c.script else self.sql.document())
        if text != self.sql.toPlainText():
            self.sql.setPlainText(text)
        self.files.selectRow(row)

    # ---- new and replaced quests -------------------------------------------------------------
    def _ask_kind(self, pos, clash=None, lead="Cannot be added: "):
        """The kind of quest; `clash` {kind: [why]} greys the kinds that cannot be added (or,
        with `lead` KIND_KEPT, saved), the first reason under each."""
        clash = clash or {}
        return self.ask_menu([lk.Item(word, key, enabled=not clash.get(key),
                                      note=(lead + clash[key][0]) if clash.get(key) else "")
                              for key, word in KINDS], pos)

    def new_quest(self, npc=None, kind=None, name=None):
        """"New quest…": the NPC (the project's or Base ACE's), the kind, the name. With
        `npc` (one "New NPC…" made) the NPC is not asked; with `kind` and `name` too (the New quest
        window's answer, a Quest tab) neither are they, and how it joins the NPC's quest is asked after."""
        if self.project is None or self.reading is None:
            return self.say(self.gate()[1] or "Wait for the project's quests to be read.")
        if self.dirty and not self.panel.ask_yes(f"The quest {self.graph.name} is not saved. Leave it and lose "
                                                 f"its changes?"):
            return None
        pos = self.mapToGlobal(QPoint(0, 0))     # File ▸ New quest… has no button to open under
        if npc is None:
            got = self.ask_weenie("npc", "The NPC who gives the quest", pos)
            if got is None:
                return self.say("No quest was started.")
            if got[0] != "wcid":
                return self.say("The quest's NPC must be a weenie of the project or Base ACE: make the NPC first "
                                "(\"New NPC…\" makes one in an NPC tab).")
            npc = int(got[1])
        first = self._npc_first(npc)
        if first is None:
            return None
        w, dsc = first
        kept = Q.kinds_kept(dsc.does)
        if kind is not None and kept.get(kind):
            return self.say(f"No quest was started: {self.reading.label(npc)} cannot be given a quest of this "
                            f"kind. {kept[kind][0]}")
        kind = kind if kind is not None else self._ask_kind(pos, kept, KIND_KEPT)
        if kind is None or kept.get(kind):
            return self.say("No quest was started.")
        name = name if name is not None else self.panel.ask_text("Quest name (one word, e.g. FindTheCrystal)", "")
        if not name or not D.quest_name(name):
            return self.say("No quest was started: it needs a name.")
        way = self._npc_way(w, dsc, npc, kind, name, pos)
        if way is None:
            return None
        replace, add = way
        g = Q.new_quest(npc, kind, name, does=dsc.does if dsc.does is not None else None)
        self.graph, self.replace, self.adding, self.dirty = g, replace, add, True
        self.fresh = g
        self._show(fill=True)
        self.form.start_steps()
        self.canvas.fit_soon = True
        self.canvas.fit()
        self.say(f"A new quest, {g.name}, given by {self.reading.label(npc)}"
                 + (", added beside its own emotes" if add else "") + ". Nothing is written until "
                 f"File \u25b8 Save the quest.")
        return g

    def _npc_first(self, npc):
        """A quest's NPC, before its kind is known: (its weenie, `Q.described`) or None,
        said why - not found, not a creature, a vendor."""
        w, why = self._npc_weenie(npc)
        if w is None:
            return self.say(why)
        if w.type not in Q.CREATURE_TYPES:
            return self.say(f"{self.reading.label(npc)} is not a creature, so it cannot give a quest.")
        if Q.is_vendor(w):
            return self.say(Q.shop_words(self.reading.label(npc)))
        return w, Q.described(w, {k: q for k, (q, _p) in self.reading.rows.items()})

    def _npc_way(self, w, dsc, npc, kind, name, pos, no="No quest was started."):
        """A quest's NPC, its kind and name known: (replace, add) - its emotes not in the
        format are added beside or replaced (asked), its quest replaced (asked) - or None,
        said why (`no` for a question answered no)."""
        replace = add = False
        if dsc.does is None:
            way = self._ask_way(w, npc, kind, name, pos)
            if way is None:
                return self.say(no)
            if way == "replace" and not self.panel.ask_yes(
                    f"{self.reading.label(npc)} already has dialogue or a quest the builder does not write: "
                    f"{'; '.join(r.rstrip('. ') for r in dsc.reasons)}. Replace them with this quest? "
                    f"{self._removed_words(w, npc)} Nothing is "
                    f"written until \"Save the quest\"."):
                return self.say(no)
            replace, add = way == "replace", way == "add"
        elif dsc.does["mode"] == D.QUEST:
            old = dsc.does["quest"]["name"]
            if not self.panel.ask_yes(f"{self.reading.label(npc)} already gives the quest {old}. Replace it with "
                                      f"this one? Its rows on other weenies come off when saved."):
                return self.say(no)
        if dsc.does is not None and dsc.does["mode"] == D.SHOP:
            return self.say(Q.shop_words(self.reading.label(npc)))
        return replace, add

    # ---- "New NPC…" --------------------------------------------------------------
    def new_npc_blocked(self):
        """Why "New NPC…" cannot be used now, in plain words, or ""."""
        h = self.panel.handoff
        if h is None or h.installed(HO.NPCS) is False:
            return NO_NPC_BUILDER
        if self.project is None:
            return self.gate()[1] or "Pick a project first."
        return ""

    def new_npc(self):
        """"New NPC…": a new NPC's tab (the shell's) with a blank NPC made for the quest shown (or a
        new one); this page keeps everything as it is meanwhile, and takes the NPC back
        when it is saved there (`npc_made`), this page's tab (or the Encounters panel) shown again."""
        why = self.new_npc_blocked()
        if why:
            return self.say(why)
        g = self.graph
        quest = g.name if g is not None and g.editable else ""
        shows = getattr(self.panel, "tab_id", None)     # the Quest tab that asked
        self.panel.handoff.accept_npc_made(self.npc_made, shows=shows)   # the NPC comes back to this page
        self.npc_asked = {"quest": quest, "project": self.project.name}
        said = self.panel.handoff.send_new_npc(self.npc_asked)
        self.say(f"The NPC tab: {said}. Save it there and it comes back here"
                 + (f" as the NPC of {quest}." if quest else " for a new quest."))
        return said

    def npc_made(self, made):
        """The NPC Builder's answer to "New NPC…" (`core.handoff.send_npc_made`): the page
        shown; a quest "New quest…" made and never saved takes the NPC in place of the one
        it had, everything on the form kept (the NPC's own lines, when it has some, in
        place of the form's click and aloud lines); with none shown, or a quest shown with
        no changes, "New quest…" starts with it (its kind and name asked); a quest with
        changes of its own keeps its NPC and the line says how to give the new one a quest.
        Cancelled, or its tab closed unsaved: the line says so and nothing changes. The one answer of the
        hand-off's "made for a quest": a card's New… is answered here too (`made_role`, `_weenie_made`). What it
        did, in words."""
        if self.panel.pages.currentWidget() is not self:
            self.panel.pages.setCurrentWidget(self)
        if getattr(self, "made_role", None):
            return self._weenie_made(self.made_role, made)
        fin_for, self.finisher_asked = getattr(self, "finisher_asked", None), None
        if fin_for is not None:                    # the card "NPC, finishes the quest"'s New NPC… ("A second NPC")
            self.npc_asked = None
            return self._finisher_made(fin_for, made)
        asked, self.npc_asked = self.npc_asked, None
        if made.get("cancelled"):
            return self.say(NPC_CLOSED if made.get("closed") else
                            "No NPC was made in the NPC tab: the quest is as you left it.") or self.said
        wcid = int(made["wcid"])
        if self.project is None or self.reading is None:
            return self.say(f"The NPC {made.get('name') or wcid} was saved, but no project's quests are read here: "
                            f"{self.gate()[1] or 'read them first'}.") or self.said
        label = f"{made.get('name') or 'the NPC'} ({wcid})"
        g = self.graph
        if g is not None and g is self.fresh and g.editable and not g.npc:    # a quest started empty: its NPC now
            self.choose_npc(wcid, label=label)
            return self.said
        if g is not None and g is self.fresh and self.dirty and g.editable:
            return self._take_npc(g, wcid, label)
        if g is None or not self.dirty:
            self.new_quest(npc=wcid)
            return self.said
        return self.say(f"{label} is saved in the project. The quest {g.name} has changes of its own and keeps its "
                        f"NPC: save or discard them, then press \"New quest…\" and pick {label}.") or self.said

    def _take_npc(self, g, wcid, label):
        """A new quest, never saved, given the NPC "New NPC…" made, in place of its own."""
        w, why = self._npc_weenie(wcid)
        if w is None:
            return self.say(why) or self.said
        if w.type not in Q.CREATURE_TYPES:
            return self.say(f"{label} is not a creature, so it cannot give a quest: the quest keeps its NPC.") \
                or self.said
        if Q.is_vendor(w):
            return self.say(Q.shop_words(label)) or self.said
        dsc = Q.described(w, {k: q for k, (q, _p) in self.reading.rows.items()})
        if dsc.does is None or dsc.does["mode"] in (D.QUEST, D.SHOP):
            return self.say(f"{label} already has a quest or emotes of its own, so the quest {g.name} keeps its "
                            f"NPC: press \"New quest…\" and pick {label} to give it a quest.") or self.said
        self.form.read_into(g.does)
        d = copy.deepcopy(g.does)
        own = dsc.does
        if own["click"].get("lines") or own["aloud"].get("lines"):
            d["click"], d["aloud"] = copy.deepcopy(own["click"]), copy.deepcopy(own["aloud"])
        old = g.npc
        g.npc, g.does = wcid, d
        self.replace = self.adding = False
        self._show(fill=True)
        self.canvas.fit_soon = True
        self.canvas.fit()
        return self.say(f"The quest {g.name} is now given by {label}, in place of {self.reading.label(old)}, "
                        f"which is left as it is. Nothing is written until \"Save the quest\".") or self.said

    def _ask_way(self, w, npc, kind, name, pos):
        """"New quest…" on an NPC with emotes the builder does not write: add the quest
        beside them, or replace its quest part. "add", "replace" or None. Add is greyed,
        its first clash under it, when this quest would clash with its sets."""
        g = Q.new_quest(npc, kind, name)
        if kind == D.BRING:
            g.does["quest"]["item"] = -1           # the item is picked later: only what clashes whatever it is
        why = Q.clashes(w, g.does, False, self.reading.label, self.reading.label(npc))
        more = f" (and {len(why) - 1} more)" if len(why) > 1 else ""
        return self.ask_menu([
            lk.Item(ADD_WORDS, "add", enabled=not why,
                    note=("Cannot: " + why[0] + more) if why else "Every emote it has is kept; the quest's are added "
                                                                  "after them."),
            lk.Item(REPLACE_WORDS, "replace", note="Its click, hand-in and quest sets are taken off first; asks "
                                                   "which.")], pos)

    def add_quest(self):
        """"Add this quest to its emotes", on a quest not in the format: the kind (those
        that would clash greyed) and the name; nothing is asked about what goes, since
        nothing does."""
        g = self.graph
        if g is None or g.editable or not g.npc:
            return None
        w, why = self._npc_weenie(g.npc)
        if w is None:
            return self.say(why)
        label = self.reading.label(g.npc)
        can = Q.addable(w, self.reading.label, label)
        if all(can.values()):
            return self.say("Nothing was added: " + " ".join(dict.fromkeys(t for k in can for t in can[k])))
        kind = self._ask_kind(self.add_button.mapToGlobal(QPoint(0, self.add_button.height())), can)
        if kind is None or can.get(kind):
            return self.say("Nothing was added.")
        name = self.panel.ask_text("Quest name (one word, e.g. FindTheCrystal)", "")
        if not name or not D.quest_name(name):
            return self.say("Nothing was added: the quest needs a name.")
        self.graph = Q.new_quest(g.npc, kind, name)
        self.adding, self.replace, self.dirty = True, False, True
        self._show(fill=True)
        self.say(f"The quest {self.graph.name} is to be added to {label}'s emotes; every emote it has is kept. "
                 f"Nothing is written until \"Save the quest\".")
        return self.graph

    # ---- quest templates (core/encounter/questtemplates.py) -------------------------
    def template_blocked(self):
        """Why "Save as template…" cannot be used now, in plain words, or ""."""
        g = self.graph
        if g is None:
            return "Pick a quest first."
        if not g.editable:
            return ("This quest is not in the builder's format: it is drawn and left alone here, so it cannot be "
                    "kept as a template.")
        if g.does.get("mode") != D.QUEST:
            return "The NPC gives no quest yet: there is no quest to keep."
        return ""

    def save_template(self):
        """"Save as template…": the quest shown, as it is now (unsaved changes too), kept in
        your templates folder's quest templates under a name he gives. What it did, said."""
        why = self.template_blocked()
        if why:
            return self.say("Not saved as a template: " + why)
        projects = self.panel.projects
        g = self.graph
        name = self.panel.ask_text("Save the quest shown as a template. Its name:", g.name)
        if not name or not name.strip():
            return self.say("Nothing was saved.")
        try:
            t = QT.make(g, name, self.reading.label, project=self.project.name if self.project else "",
                        rows=self._all_rows())
            path, tpl = templateproject.save_file(projects, templateproject.QUEST_FOLDER, QT.file_name(name),
                                                  QT.to_text(t))
        except (QT.TemplateRefused, templateproject.TemplateError) as err:
            return self.say(f"Not saved as a template: {err}" if isinstance(err, QT.TemplateRefused) else str(err))
        blanks = [b.label for b in t.blanks]        # the list follows the scan `save_file` tells
        return self.say(f"Saved as the template \"{t.name}\" in {tpl}: {os.path.basename(path)}. It keeps "
                        f"the quest's kind, replies, lines, timers and numbers; {', '.join(blanks)} are blanks to "
                        f"fill when it is used. The quest itself is unchanged.")

    def _all_rows(self):
        """{folded name: Quest} of the project's quest rows and Base ACE's, for a template of a
        quest in lists (`questtemplates.make`'s `rows`); Base ACE's read once a run."""
        if getattr(self, "_base_rows", None) is None:
            lib = self.reading._lib if self.reading is not None and self.reading._lib is not None \
                else baseace.library()
            try:
                self._base_rows = Q.base_quest_rows(lib) if lib is not None else {}
            except Exception:                   # noqa: BLE001 - no library: the project's rows alone
                self._base_rows = {}
        out = dict(self._base_rows)
        out.update({k: q for k, (q, _p) in (self.reading.rows.items() if self.reading is not None else ())})
        return out

    def _template_picked(self):
        on = self.templates.picked() is not None
        for b in self.template_buttons.values():
            b.setEnabled(on)

    def use_template(self, path):
        """"Use a copy" on a quest template: its blanks asked in one form, then a NEW quest
        shown on the canvas, unsaved. The quest, or None (said why)."""
        if self.project is None or self.reading is None:
            return self.say(self.gate()[1] or "Wait for the project's quests to be read.")
        try:
            t = QT.load(path)
        except ValueError as err:
            return self.say(str(err))
        if self.dirty and not self.panel.ask_yes(f"The quest {self.graph.name} is not saved. Leave it and lose "
                                                 f"its changes?"):
            return None
        got = self.ask_blanks(t)
        if got is None:
            return self.say("No quest was started.")
        name, picks = got
        npc = int(picks.get(QT.NPC_KEY) or 0)
        first = self._npc_first(npc) if npc else self.say("No quest was started: pick its NPC.")
        if first is None:
            return None
        w, dsc = first
        kept = Q.kinds_kept(dsc.does)
        if kept.get(t.kind):
            return self.say(f"No quest was started: {self.reading.label(npc)} cannot be given a quest of this "
                            f"template's kind. {kept[t.kind][0]}")
        pos = self.templates.mapToGlobal(QPoint(0, 0))
        way = self._npc_way(w, dsc, npc, t.kind, name, pos)
        if way is None:
            return None
        try:
            g = QT.fill(t, name, picks)
        except ValueError as err:
            return self.say(f"No quest was started: {err}")
        used = QT.taken(g, self.reading, skip=npc)
        if used:
            return self.say(f"No quest was started: the quest name{'s' if len(used) != 1 else ''} "
                            f"{', '.join(used)} {'are' if len(used) != 1 else 'is'} already used in the project or "
                            f"Base ACE. Give it another name.")
        self.graph, (self.replace, self.adding), self.dirty = g, way, True
        self.fresh = g
        self._show(fill=True)
        self.form.start_steps()
        self.canvas.fit_soon = True
        self.canvas.fit()
        later = [b.label for b in t.blanks if not int(picks.get(b.key) or 0)]
        foot = QT.mention_words(t)
        self.say(f"A new quest, {g.name}, from the template \"{t.name}\", given by {self.reading.label(npc)}. "
                 + (f"Left for later: {', '.join(later)}. " if later else "")
                 + (foot + " " if foot else "") + "Nothing is written until \"Save the quest\".")
        return g

    def check_blanks(self, t, name, picks):
        """What stops the form's quest, in words: a name already used (`questtemplates.taken`)."""
        try:
            g = QT.fill(t, name, picks)
        except ValueError as err:
            return [str(err)]
        used = QT.taken(g, self.reading, skip=int(picks.get(QT.NPC_KEY) or 0) or None) if self.reading else []
        return [f"Already used in the project or Base ACE: {', '.join(used)}. Give the quest another name."] \
            if used else []

    def _choose_blank(self, b):
        got = self.ask_weenie(b.pick, f"For {b.label}", self.templates.mapToGlobal(QPoint(0, 0)))
        if got is None or got[0] != "wcid":
            return None
        return int(got[1]), self.reading.label(int(got[1]))

    def _run_blanks(self, t):
        return run_blanks(self, t, self._choose_blank, lambda name, picks: self.check_blanks(t, name, picks),
                          popups.panel_of(self))

    def rename_template(self):
        path = self.templates.picked()
        if not path:
            return self.say("Pick a template first.")
        old = os.path.splitext(os.path.basename(path))[0]
        new = self.panel.ask_text("The template's new name:", old)
        if not new or not new.strip() or new.strip() == old:
            return self.say("The template keeps its name.")
        try:
            moved = QT.rename(path, new)
        except FileExistsError:
            return self.say(f"Not renamed: there is already a template named \"{new.strip()}\".")
        except (OSError, ValueError) as err:
            return self.say(f"Not renamed: {err}")
        self.templates.refresh()
        self.templates.pick(os.path.splitext(os.path.basename(moved))[0])
        return self.say(f"The template \"{old}\" is now \"{new.strip()}\".")

    def remove_template(self):
        path = self.templates.picked()
        if not path:
            return self.say("Pick a template first.")
        name = os.path.splitext(os.path.basename(path))[0]
        if not self.panel.ask_yes(f"Remove the quest template \"{name}\"? Its file is deleted; quests made from "
                                  f"it are not changed."):
            return self.say("The template is kept.")
        try:
            QT.remove(path)
        except OSError as err:
            return self.say(f"Not removed: {err.strerror or err}")
        self.templates.refresh()
        return self.say(f"The quest template \"{name}\" is removed.")

    def _npc_weenie(self, wcid):
        """(the NPC parsed, "") from the project or Base ACE, or (None, why). The project's
        file is found where the search window found it (`_own_rows`): a weenie it lists
        can be used, whatever this page's own reading holds (a weenie New… has just made too)."""
        row = self._own_rows("npc").get(wcid)
        f = self.reading.facts.get(wcid)
        try:
            if row is not None and row.path and os.path.isfile(row.path):
                w = sqlread.parse_file(row.path)
                if f is None or PROJ.norm(f.path) != PROJ.norm(row.path):
                    # written since this page read the project (or a second file under its number):
                    # taken into the reading, so the quest's plan edits this file
                    self.reading.facts[wcid] = Q.facts_of(w, row.path,
                                                          {k: q for k, (q, _p) in self.reading.rows.items()})
                return w, ""
            if f is not None:
                return sqlread.parse_file(f.path), ""
            lib = self.reading._lib if self.reading._lib is not None else baseace.library()
            raw = lib.data("weenies", wcid) if lib is not None else None
            if raw is None:
                return None, f"WCID {wcid} is neither in the project nor in Base ACE."
            return sqlread.parse(raw.decode("utf-8-sig").replace("\r\n", "\n")), ""
        except (OSError, UnicodeDecodeError, sqlread.SqlParseError, ValueError) as err:
            return None, f"{self.reading.label(wcid)} cannot be read: {getattr(err, 'said', None) or err}"

    def _removed_words(self, w, npc):
        """What the replace question says goes (`_sets_words`), and, when the NPC has AiAcceptEverything on
        (read as `Q.clashes` reads it), one sentence on how the toolkit will read a hand-in quest on it. Words
        only: Replace changes nothing else."""
        text = self._sets_words(w, npc)
        if any(r.get("type") == Q.AI_ACCEPT_EVERYTHING and r.get("value") for r in w.rows("weenie_properties_bool")):
            text += ACCEPT_WORDS
        return text

    def _sets_words(self, w, npc):
        """What the replace question says goes: one line a set `Q.removed_sets` takes away."""
        gone = Q.removed_sets(w)
        if not gone:
            return "It has no such sets to remove."
        label = self.reading.label
        lines = [set_line(es, lambda n: label(n)) for es in gone[:SETS_LISTED]]
        if len(gone) > SETS_LISTED:
            lines.append(f"…and {len(gone) - SETS_LISTED} more.")
        folder = self.script_folder()
        if folder:
            name, _moved = Q.kept_script_name(npc, w.name, folder)
            kept = f"They are kept in {name}, in the project's emote scripts.\n"
        else:
            kept = "The project has no emote scripts folder, so they are not kept.\n"
        return (f"These emote sets are removed:\n" + "\n".join("  " + t for t in lines)
                + f"\n{kept}Its other emotes are kept; the tab \"{EMOTES_TAB}\" shows them whole.\n")

    def replace_quest(self):
        """"Replace its quest with one from here…", on a quest not in the format - or on a
        quest being added that clashes with its emotes, which keeps what the form holds."""
        g = self.graph
        if g is not None and g.editable and self.adding and g.npc:
            return self._replace_added()
        if g is None or g.editable or not g.npc:
            return None
        w, why = self._npc_weenie(g.npc)
        if w is None:
            return self.say(why)
        label = self.reading.label(g.npc)
        if Q.is_vendor(w):
            return self.say("Nothing was replaced: " + Q.shop_words(label))
        if not self.panel.ask_yes(f"Replace {label}'s dialogue and quest with a quest from here? "
                                  f"{self._removed_words(w, g.npc)} The quests it touches now ({', '.join(g.names)}) and "
                                  f"their files are left as they are. Nothing is written until \"Save the quest\"."):
            return self.say("Nothing was replaced.")
        kind = self._ask_kind(self.replace_button.mapToGlobal(QPoint(0, self.replace_button.height())))
        if kind is None:
            return self.say("Nothing was replaced.")
        name = self.panel.ask_text("Quest name (one word, e.g. FindTheCrystal)", D.quest_name(g.name))
        if not name or not D.quest_name(name):
            return self.say("Nothing was replaced: the quest needs a name.")
        self.graph = Q.new_quest(g.npc, kind, name)
        self.replace = self.dirty = True
        self.adding = False
        self._show(fill=True)
        self.say(f"{label}'s quest is to be replaced by {self.graph.name}. Nothing is written until "
                 f"File \u25b8 Save the quest.")
        return self.graph

    def _replace_added(self):
        """Replace, for a quest being added: the same question, then the quest as the form
        holds it written in place of the NPC's quest part."""
        w, why = self._npc_weenie(self.graph.npc)
        if w is None:
            return self.say(why)
        label = self.reading.label(self.graph.npc)
        if not self.panel.ask_yes(f"Replace {label}'s dialogue and quest with {self.graph.name}? "
                                  f"{self._removed_words(w, self.graph.npc)} Nothing is written until \"Save the quest\"."):
            return self.say("Nothing was replaced.")
        self.adding, self.replace = False, True
        self._edited(f"{label}'s quest is to be replaced by {self.graph.name}. Nothing is written until "
                     f"File \u25b8 Save the quest.")
        return self.graph

    # ---- saving ------------------------------------------------------------------------------
    @staticmethod
    def kinds_written(todo):
        """[(n, one, many)] for `savewords.counts`: the quest's files by kind."""
        def n(test):
            return sum(1 for c in todo if test(c))
        return [(n(lambda c: c.wcid is not None and c.what == Q.NEW), "new weenie", "new weenies"),
                (n(lambda c: c.wcid is not None and c.what != Q.NEW), "changed weenie", "changed weenies"),
                (n(lambda c: c.wcid is None and not c.script), "quest row file", "quest row files"),
                (n(lambda c: c.script), "kept script", "kept scripts")]

    def save(self, confirmed=False):
        """"Save the quest" (module docstring). True when every file was written. `confirmed`: Place asked
        already, naming the files, so the question is not asked again."""
        p = self.plan
        if self.graph is None or p is None:
            self.say("There is no quest to save.")
            return False
        if p.refused:
            self.say("Not saved: " + " ".join(p.refused))
            return False
        # the copies' numbers worked out again from the files on disk, at the moment of Save: a
        # number another panel wrote since is passed by, and the question says so
        shown = dict(p.copies)
        if shown and self.panel.reread(self.project.name):
            fresh = self._plan()
            if fresh is None or fresh.refused:
                self.say("Not saved: " + " ".join(fresh.refused if fresh is not None
                                                  else ["the quest cannot be worked out."]))
                return False
            if fresh.copies != shown:
                # each file still checked against what it held when the quest was worked out
                was = {c.path: c.before for c in p.changes}
                for c in fresh.changes:
                    if c.path in was:
                        c.before = was[c.path]
                p = self.plan = fresh
        moved = [f"{self.reading.label(src)}: WCID {shown[src]} is already used by a file written since, so the "
                 f"copy takes {new}, the next free." for src, new in p.copies.items()
                 if src in shown and shown[src] != new]
        todo = [c for c in p.changes if c.what != Q.SKIP]
        if not todo:
            self.say("Nothing to write: the files already say this.")
            return False
        lines = [("new" if c.what == Q.NEW else "changed") + f": {c.path}" for c in todo]
        lines += [f"left as it is: {c.path}" for c in p.changes if c.what == Q.SKIP]
        copies = emotefiles.would_write([(c.path, c.text) for c in todo if c.wcid is not None])
        head = ("\n".join(moved) + "\n\n" if moved else "") + \
            f"Save the quest {self.graph.name}: write {savewords.these(len(todo))}: " + \
            savewords.counts(self.kinds_written(todo), copies) + "?"
        extra = savewords.copy_row_words(copies) if copies else None
        only_new = all(c.what == Q.NEW for c in todo) and not moved
        if not confirmed and not savewords.ask(self.panel, head, lines, SAVE_PROMPT if only_new else None,
                                               title=SAVE_QUEST, extra=extra):
            self.say("Nothing was written.")
            return False
        if not self._over_tab(todo):
            self.say("Nothing was written.")
            return False
        # nothing changed on disk since the plan read it, and no new file's name taken since
        for c in todo:
            if c.what == Q.NEW:
                if os.path.exists(c.path):
                    self.say(f"Not saved: {c.path} is there now, made since the quest was worked out. Nothing "
                             f"was written.")
                    return False
                continue
            try:
                with open(c.path, "rb") as fh:
                    now = fh.read().decode("utf-8-sig")
            except (OSError, UnicodeDecodeError) as err:
                self.say(f"Not saved: {c.path} cannot be read now ({getattr(err, 'strerror', None) or err}). "
                         f"Nothing was written.")
                return False
            if now != c.before:
                self.say(f"Not saved: {c.path} has changed on disk since the quest was worked out. Nothing was "
                         f"written; File \u25b8 Reload from disk (F5) works from the file as it is now.")
                return False
        if not self.panel.stop_quest_read(self.read_wait):
            self.say("Not saved: the project's files are still being read. Try again in a moment.")
            return False
        done, made = [], []                  # (path, the bytes it had or None), folders made
        try:
            for c in todo:
                folder = os.path.dirname(c.path)
                if folder and not os.path.isdir(folder):
                    made += projectfolders.make_for_dialog(folder)
                if c.what == Q.NEW:
                    safewrite.write_text(c.path, c.text, "utf-8", newline="", exclusive=True)
                    done.append((c.path, None))
                else:
                    with open(c.path, "rb") as fh:
                        raw = fh.read()
                    bom = raw.startswith(b"\xef\xbb\xbf")
                    safewrite.write_text(c.path, c.text, "utf-8-sig" if bom else "utf-8", newline="")
                    done.append((c.path, raw))
        except OSError as err:
            back = self._take_back(done, made)
            self.say(f"Not saved: {getattr(err, 'filename', None) or c.path} could not be written "
                     f"({err.strerror or err}). " + ("What this save had written is taken back." if not back else
                                                     "Not all of it could be taken back: " + "; ".join(back)))
            return False
        self.panel.tell_saved([path for path, _r in done], "quests")     # the one door every save goes through
        self.saved_plan = p                  # what was written (Emotes opens the NPC's file from it)
        npc = p.graph.npc
        names = [os.path.basename(path) for path, _r in done]
        self.dirty, self.replace, self.adding = False, False, False
        self.wanted = npc
        try:
            where = os.path.commonpath([os.path.dirname(path) for path, _r in done])
        except ValueError:                   # two drives (Windows): the first file's folder
            where = os.path.dirname(done[0][0])
        self.saved_words = (f"Saved the quest {p.graph.name}: {counted(len(done), 'file')} written "
                            f"({', '.join(names)}) under {where}.")       # what and where (the rules of saving)
        es_said = emotefiles.said(emotefiles.sync_files([path for path, _r in done],
                                                        bin=safewrite.trash))
        if es_said:
            self.saved_words += " " + es_said + "."
        self.read()
        self.say(self.saved_words)
        self.place.after_write(self.saved_words)
        return True

    def _take_back(self, done, made):
        """Put back what a failed save wrote: a changed file's old bytes, a new file
        removed, the folders it made. [what could not be put back]."""
        failed = []
        for path, raw in reversed(done):
            try:
                if raw is None:
                    os.remove(path)
                else:
                    safewrite.write_bytes(path, raw)
            except OSError as err:
                failed.append(f"{os.path.basename(path)} ({err.strerror or err})")
        projectfolders.unmake(made)
        return failed

    # ---- what must stand in the world (`placelink.py`) ------------------------------------
    def project_now(self):
        return self.project

    def group_now(self):
        """(the toplace.Group of the quest shown, or None; why it cannot be placed yet, or "")."""
        if self.graph is None or not self.graph.npc:
            return None, "No quest with an NPC is shown"
        if self.reading is None or self.reading_wait:
            return None, "The project's quests are still being read"
        from core import toplace
        group = toplace.from_quest(self.graph, self.reading, names=self.panel.stock)
        return group, ""

    SAVE_WORDS = "Save the quest and place"

    def unsaved_now(self):
        if not self.dirty or self.graph is None:
            return ""
        return (f"The quest {self.graph.name or '(no name)'} has changes not saved, and only what is saved can be "
                f"placed. Save the quest, then place it?"
                + ("\n\n" + "\n".join(f"{'new' if c.what == Q.NEW else 'changed'}: {c.path}"
                                        for c in self.plan.changes if c.what != Q.SKIP)
                   if self.plan is not None and not self.plan.refused else ""))

    def save_for_place(self):
        return bool(self.save(confirmed=True))

    def reading_now(self):
        return self.reading_wait

    def place_known(self):
        self.place.update()

    # ---- unsaved work ------------------------------------------------------------------------
    def unsaved_work(self):
        if not self.dirty or self.graph is None:
            return []
        return [f"the quest {self.graph.name or '(no name)'} on the Quest tab"
                + (f" (project {self.project.name})" if self.project is not None else "")]

    def discard(self, ask=True):
        """Forget the changes: the quest as the project has it, or none for a new one."""
        if not self.dirty:
            return False
        if ask and not self.panel.ask_yes(f"Forget the changes to the quest {self.graph.name}?"):
            return False
        empty = self.started_empty and self.graph is self.fresh
        old = self.reading.graph_of(self.graph.npc) if self.reading is not None and self.graph is not None \
            and not empty else None
        self.dirty = self.replace = self.adding = False
        if empty:                           # a quest started empty: an empty one again
            self.graph = None
            self._show()
            self.start_empty()
        elif old is not None:
            self.open_graph(old)
        else:
            self.graph = None
            self._show()
        self.say("The changes are forgotten; nothing was written.")
        return True

    # ---- the search window ------------------------------------------------------------------
    def _own_rows(self, kind=None):
        """{WCID: row} of the project's weenies: what the search window lists (`_shim`) and
        what a pick is read from (`_npc_weenie`) - one source, so a weenie listed can be
        used. The Project panel's survey first, which every save in any
        panel tells (`Projects.wrote`), then this page's reading for what the survey has
        not. Two files under one WCID (a duplicate, a problem on the Project panel): the
        one of the kind the search starts in (`weenielist.DEFAULT`) is kept, so an NPC
        written under a generator's number is still found among the NPCs; else the first."""
        want = weenielist.DEFAULT.get(kind)
        parts = {}
        if self.project is not None and self.panel.projects is not None:
            try:
                for it in self.panel.projects.survey.listed(self.project.name):
                    f = getattr(it, "found", it)
                    had = parts.get(f.wcid)
                    if had is not None and not (want and PROJ.weenie_kind(had.type, had.facts) != want
                                                and PROJ.weenie_kind(f.type, f.facts) == want):
                        continue
                    parts[f.wcid] = types.SimpleNamespace(path=f.path, name=f.name, class_name=f.class_name,
                                                          type=f.type, facts=f.facts)
            except Exception:              # noqa: BLE001 - a project not scanned lists nothing of its own
                parts = {}
        for w, f in (self.reading.facts.items() if self.reading is not None else ()):
            parts.setdefault(w, types.SimpleNamespace(path=f.path, name=f.name, class_name="", type=f.wtype,
                                                      facts=0))
        return parts

    def _shim(self, kind=None):
        """The weenie list's own rows (`_own_rows`), as the search window reads a folder
        reader's (`weenielist.folder_rows`)."""
        return types.SimpleNamespace(parts=self._own_rows(kind))

    def _sync_stubs(self):
        """The project's blank placeholders, by WCID and name, into the reading: a quest may use one (the
        chooser lists it), its card shows its name and a save says what is left to do."""
        if self.reading is not None:
            self.reading.stubs = {w: r.name or r.class_name or "" for w, r in self._own_rows().items()
                                  if folderwalk.is_placeholder(r.path) and w not in self.reading.facts}

    def _planned_kinds(self):
        """{WCID: library} of the Plan's rows' Kinds (Items, Creatures, NPCs...): a blank placeholder is found
        in the library it was planned as."""
        try:
            plan = self.panel.projects.plan(self.project.name)
            return {r.wcid: r.kind for r in plan.weenies if r.kind}
        except Exception:                  # noqa: BLE001 - no plan or none readable: found where it is, as before
            return {}

    def _run_picker(self, kind, title, pos):
        """The Add window's weenie list on its own (`popups.run_picker`): Base ACE's rows
        asked of the reader's thread first, if it has not read them yet."""
        self.panel.need_weenies()
        got = popups.run_picker(self, self._shim(kind), kind, title, pos, folders=self._folders(),
                                base=self.panel.weenies, keep=self._keep_window,
                                counted=kind != "npc",      # the quest giver: one NPC, no "How many"
                                make=False,                 # a box takes a weenie that is there
                                planned=self._planned_kinds())
        self._sync_stubs()
        return got

    def _keep_window(self, window):
        self.search_window = window

    def weenies_arrived(self, rows):
        if self.search_window is not None:
            self.search_window.set_base(rows)


def _overlaps(a, b):
    """Whether one of two folders is the other or lies inside it."""
    a, b = PROJ.norm(a).rstrip(os.sep), PROJ.norm(b).rstrip(os.sep)
    return a == b or a.startswith(b + os.sep) or b.startswith(a + os.sep)


def set_line(es, label_of):
    """One short plain line for an emote set (`core.encounter.quests.set_line`)."""
    return Q.set_line(es, label_of)


def _esc(text):
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class _Names:
    """WCID -> name for the form's lists: the graph's boxes first, then any weenie of the
    project or Base ACE (a row may give an item no box shows)."""

    def __init__(self, reading, known):
        self.reading, self.known = reading, known

    def get(self, wcid, default=None):
        if wcid in self.known:
            return self.known[wcid]
        r = self.reading
        if r is None or not wcid:
            return default
        f = r.facts.get(wcid)
        return (f.name if f else r.base_name(wcid)) or default
