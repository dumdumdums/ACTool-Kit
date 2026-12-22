"""The frame's words, tips, keys and owners: the constants of `shell/frame.py` and the mixins it takes
in, kept here so that each of those modules imports them without importing `frame.py` (which imports
them all). `shell/frame.py` imports back each one a suite or another module reaches as
`shell.frame.X`, so those names are unchanged.
"""
from core import panes as P

# the tools that are panels today, in the Tools menu
TOOL_PANELS = ("models", "icons", "batch")
ICONS = ("Home", "Plan", "Content", "Library", "Search", "GitHub")
NO_GITHUB_TIP = "GitHub for projects is not available in this window"   # no `github` service (a suite's)
GITHUB_ICON_TIP = ("GitHub: keep a project on GitHub, and Base ACE updates, in this pane; click again to fold "
                   "it")
CONTENT_TIP = "Content: show the pane with today's panels, each opening as a tab; click again to fold it"
# the Library (step 13, piece 1; his "go", Dec 4): the same left pane, read-only things to look at and copy
LIBRARY_TIP = "Library: Base ACE, icons and models to look at and copy, read-only; click again to fold it"
LIBRARY_HEADING = "LIBRARY"
# the Search pane (step 13, "go" Dec 4 and 5): the same left pane
SEARCH_TIP = "Search: find weenies by name or WCID, or by property; click again to fold it"
SEARCH_HEADING, SEARCH_BY_PROPERTY = "SEARCH", "By property"     # core/searchpane.py's, not imported at start
PROPSEARCH_TOOL = "Property search"
PROPSEARCH_TIP = ("Property search: find the weenies of the current project that have, or lack, a property, "
                  "or whose value for it is a given number, name or text (the Search pane's By property)")
LIB_OPENED = "Opened Base ACE's {what}, read-only: Make project copy to edit it."
LIB_NO_COPY = "Make project copy is not offered on {path}"
LIB_UNKNOWN = "The Library has nothing called {path}"
LIB_FILE_OPENED = "Opened {name} from {whose}, read-only: Make project copy to edit a copy of it."
LIB_GONE = "{file} is no longer there: the Library lists it as it was when its folder was read."
LIB_FIGHT_OPENED = "Opened {name} from {whose}, read-only."
LIB_TEMPLATE_OPENED = "Opened the template {name} from Templates: nothing is written until you save."
# the one preview tab of the Library and the Explorer: its tip, and
# why a kind is not previewed
PREVIEW_TIP = ("Preview: the next item clicked in the Library or the Explorer is shown here in its place. "
               "Double-click this tab, or the item where you clicked it, to keep it open")
PREVIEW_NOT = "{path} opens on a double click: one click does not preview it"
# the icon bar's buttons and the pane each shows. Library shows its own
# content in the same left pane (step 13); Search and GitHub, greyed today, will too: a click on another
# button switches what it shows, a click on the lit one folds it (`Frame.icon_clicked`)
ICON_PANES = {"Content": P.CONTENT, "Library": P.CONTENT, "Search": P.CONTENT, "GitHub": P.CONTENT}
# the icon bar's buttons that open a tab in the middle and leave the left pane as it is ("Home and Plan",
# piece 2, "q1 a"): Plan opens the current project's plan, the panel of this id opened whole
# (`shell/window.py`, `WHOLE_PANELS`). Above Content; Home first, above Plan (piece 7), opening the
# Home tab the same way
ICON_TABS = {"Home": "home", "Plan": "plan"}
PLAN_TIP = "Plan: lay out the weenies the current project needs, in a tab"
NO_PLAN_TIP = "Plan is not installed in this window"
HOME_TIP = "Home: start a project, plan it, and see at a glance where it is, in a tab"
NO_HOME_TIP = "Home is not installed in this window"
ICON_TAB_TIPS = {"Home": (HOME_TIP, NO_HOME_TIP), "Plan": (PLAN_TIP, NO_PLAN_TIP)}
NEW_TIP = ("New: a weenie, an NPC, a quest, a quest row, an event, a scripted fight, a pattern of hot spots, a "
           "treasure table; the others come in later steps of the new window. Ctrl+N opens the same "
           "list as a tab, New")
NEW_WEENIE = "Weenie\u2026"
NEW_WEENIE_TIP = "A new weenie: start from a template or a Base ACE weenie"
# the rows of + New that come later, greyed, each tip naming the build's step that brings it (the
# coordinator prompt's order) and where the job is done today
NEW_LATER = (
    ("Recipe\u2026", ""),           # lit since step 9, piece 1 (`NEW_RECIPE`): kept here for its place
    ("Event\u2026", ""),            # lit since step 7, piece 2 (`NEW_EVENT`): kept here for its place
    ("Treasure table\u2026", ""),   # lit since step 8, piece 2 (`NEW_TREASURE`): kept here for its place
)
# under a line, as the design has it: Folder… (greyed) then nothing: New project… is the Project menu's
NEW_FOLDER = ("Folder\u2026", "Folder\u2026 comes in a later step of the new window; today Project \u25b8 "
                               "Project folders \u25b8 New Folder for current project\u2026 makes one")
NOT_MADE = "No weenie made."
# + New ▸ Scripted fight… (step 6, piece 1 and Dec 2): an empty box or a saved encounter, then a tab;
# and a third answer, From its parts: a form in the new tab (`fightform.py`)
NEW_FIGHT, FIGHT_OWNER = "Scripted fight\u2026", "encounters"
NEW_FIGHT_TIP = ("A new scripted fight: an empty box to build from, a saved encounter made again, a form of its "
                 "parts, or a fight file copied under a new name, in a tab of its own")
FIGHT_EMPTY, FIGHT_SAVED, FIGHT_PARTS = "empty", "saved", "parts"
# a fourth answer
FIGHT_FILE, FIGHT_FILE_WORDS = "fightfile", "From a fight file\u2026"
FIGHT_ASK = "Start the new scripted fight from:"
FIGHT_EMPTY_WORDS, FIGHT_SAVED_WORDS, FIGHT_PARTS_WORDS = "An empty box", "A saved encounter\u2026", "From its parts"
FIGHT_NOT_MADE = "No scripted fight started."
# + New ▸ Quest… (step 6, piece 3, of the New quest window: "skipped all together"): an empty Quest tab
# at once, Encounters' middle part "Quest", its NPC, kind and name picked on its cards
NEW_QUEST, QUEST_OWNER, QUEST_PART = "Quest\u2026", "encounters", "Quest"
NEW_QUEST_TIP = "A new quest in a Quest tab: pick its NPC, kind and name on its cards"
NO_QUEST_TIP = "Quest\u2026 needs Encounters, which is not here"
QUEST_NO_PROJECT = "Pick a project first: a quest is written into the current project's folders."
# a Quest tab's New… on a role card (`Frame.new_weenie_for`): the New weenie window's line, by role and kinds
FOR_ROLE = {"item": "the item to bring", "reward": "the reward item", "creature": "a creature for the quest",
            "dropper": "a creature that drops the item"}
FOR_KINDS = {("Items",): " Only items are listed.", ("Creatures",): " Only creatures are listed."}
FOR_NOTE = "Making {role} for {quest}: once made it is picked there.{kinds}"
FOR_NOT_MADE = "No weenie was made, so nothing was picked for the quest."
FOR_NOT_OPENED = "The weenie was not made, so nothing was picked for the quest: {why}"
# + New ▸ Quest row… (step 7, piece 1): a name only (`core.questrows.ask_name`), then a Quest row
# tab, the Quests/Events SQL Editor's middle part "Quest row"
NEW_ROW, ROW_OWNER, ROW_PART = "Quest row\u2026", "questevent", "Quest row"
NEW_ROW_TIP = "A new quest row: its name, then a Quest row tab (its cooldown and how many solves)"
NO_ROW_TIP = "Quest row\u2026 needs the Quests/Events SQL Editor, which is not here"
ROW_NOT_MADE = "No quest row started."
# + New ▸ Event… (step 7, piece 2): the same, an Event tab, the panel's middle part "Event"
NEW_EVENT, EVENT_PART = "Event\u2026", "Event"
NEW_EVENT_TIP = "A new event: its name, then an Event tab (its state and its start and end times)"
NO_EVENT_TIP = "Event\u2026 needs the Quests/Events SQL Editor, which is not here"
EVENT_NOT_MADE = "No event started."
# + New ▸ Treasure table… (step 8, piece 2 and Dec 3): the New treasure table window
# (`core/treasurenew.py`), then a Treasure table tab, the Treasure tables panel's middle part
NEW_TREASURE, TREASURE_OWNER, TREASURE_PART = "Treasure table\u2026", "treasure", "Treasure table"
NEW_TREASURE_TIP = "A new treasure table: a wielded table or a death row, empty or a copy, then a Treasure table tab"
NO_TREASURE_TIP = "Treasure table\u2026 needs the Treasure table tab, which cannot open in this window"
TREASURE_NOT_MADE = "No treasure table started."
# + New ▸ Recipe… (step 9, piece 1 and Dec 4): the New recipe window (`core/recipe/recipenew.py`),
# then a Recipe tab, the Recipes panel's middle part
NEW_RECIPE, RECIPE_OWNER, RECIPE_PART = "Recipe\u2026", "recipes", "Recipe"
NEW_RECIPE_TIP = "A new recipe: empty or a copy, its three items and its id, then a Recipe tab"
NO_RECIPE_TIP = "Recipe\u2026 needs the Recipe tab, which cannot open in this window"
RECIPE_NOT_MADE = "No recipe started."
# "Use on the open weenie" of a Treasure table tab, through the hand-off (`core.handoff.send_use_on_weenies`; step 8, piece 3)
USE_OWNERS = ("weenie", "npcs")       # the panels whose tabs are weenies: a weenie's tab, a saved NPC's, a new NPC's
USE_NONE = "No weenie tab is open to put it on"
USE_READ_ONLY = "{who} is open read-only: nothing was set. File \u25b8 Save weenie as\u2026 makes a copy to change"
USE_ONE = "{what} is already set on {who}"
USE_MANY = "Put {what} on {n} weenie{s} ({names}) - not saved, one Undo step a tab"
USE_HAD = "; {n} already had it"
USE_HAS = "has {type} now"
USE_SHOWN = 3                         # names said before "+N more"
# a weenie tab's "Edit appearance" opens the Appearance editor's tab (`core.handoff.accept_wear_tab`), and its
# Save puts the look on that weenie tab (`look_to`), or on it opened again (`look_reopen`; step 10, piece 3)
WEAR_KEPT = "Not shown: the look in the Appearance editor is not saved, so it was left as it was"
WEAR_NOT_SAVED = "Not everything was saved, so the Appearance editor keeps the look it shows:\n\n"
LOOK_TO_GONE = "That weenie's tab is closed: nothing was set"
DID_TABLE, SETUP_DID = "weenie_properties_d_i_d", 1
# a quest or event file handed over (`core.handoff.send_open_quest` / `send_open_event`; step 7, piece 4): a Quest
# tab's or a Scripted fight tab's Files to write, Events and signals' double click
ROW_SENT = "Opened {file} as {what}."
WEENIE_OWNER = "weenie"           # the panel a weenie tab is of: a tab's "Open weenie" opens one (`weenie_opener`)
# step 14, piece 1: the hand-offs that opened the whole Weenie panel, the Landblock editor or
# Encounters go to the tabs (`weenie_sent`, `new_weenie_look`, `weenie_tab_call`, `to_place_sent`, `open_encounter`)
WEENIE_SENT = "Opened {file} as a weenie tab."
WEENIE_NOT_FOUND = "No weenie {wcid} in {where} or in Base ACE: nothing opened"
NEW_LOOK_MADE = "A new weenie with the look of \"{what}\": {who}"
LANDBLOCK_OWNER = "placement"     # the panel a landblock tab is of: To place takes what an encounter needs standing
FIGHT_PART = "Scripted fight"     # the Encounters middle part whose tab "Load the open encounter" reads
# + New ▸ NPC… (step 4, piece 1 and Dec 2): the New NPC window, then a tab "New NPC: <name>"
NEW_NPC, NPC_OWNER = "NPC\u2026", "npcs"
NEW_NPC_TIP = "A new NPC: its name, race and male or female, then its own tab"
NPC_NOT_MADE = "No NPC made."
NO_NPC_TAB = "A new NPC's tab could not be opened"
NPC_STARTED = "a new NPC's tab is open for {what}"
# + New ▸ EmoteScript file…
NEW_ES = "EmoteScript file\u2026"
NEW_ES_TIP = "A new EmoteScript file in the current project's ES folder, opened as a tab"
NEW_ES_NO_PROJECT = "EmoteScript file\u2026 needs a current project: pick one with the Project picker"
NEW_ES_NO_FOLDER = "EmoteScript file\u2026 needs a project with a folder: Project \u25b8 Project folders \u25b8 Assign to current project\u2026"
ES_NOT_MADE = "No EmoteScript file made."
ES_MADE = "Made {file} in {folder}{made}."
ES_MADE_FOLDER = ", a new ES folder"
ES_NOT_WRITTEN = "{file} was not made: {why}"
# + New ▸ AoE hot spots… (step 6), after
# Encounter…: the Encounters panel's tab of its own (`core.panes.TOOL`), by its id and title
NEW_AOE, AOE_OWNER, AOE_TITLE, NEW_AOE_AFTER = "AoE hot spots\u2026", "encounters", "AoE hot spots", NEW_FIGHT
NEW_AOE_TIP = "A new pattern of hot spots: the AoE hot spots tab, open on a new pattern"
NO_AOE_TIP = "AoE hot spots\u2026 needs Encounters, which is not here"
NO_AOE_TAB = "The AoE hot spots tab could not be opened"
NEW_TAB = "new"                      # the New tab's id (Ctrl+N, `shell/newtab.py`)
NEW_TAB_NO_POP = "The New tab stays in this window: it cannot be popped out"
RENAME_REFUSED = ("Not renamed: {file} has changes not saved in {where}: save them, or Edit \u25b8 Discard "
                  "changes\u2026, there first.")
NOT_RENAMED = "Not renamed: {why}."
REFS_CHANGED = "; {n} reference{s} to {old} changed to {new} in {files}"
REFS_LEFT = "; left as they were, or in part: {left}"
MORE_TIP = "More: nothing in the Explorer to act on"
HISTORY = "History on GitHub…"      # the Project panel's own words for a weenie's history
NOT_OPENED = "{file} could not be opened as a tab: {why}"
# File ▸ Open a file… (step 14, his item 4): the window's own row on every tab, Ctrl+O (`open_a_file`,
# `core/openfile.py`)
OPEN_A_FILE = "Open a file…"
OPEN_A_FILE_TIP = ("Open a weenie, landblock, recipe, treasure table, quest row, event or EmoteScript file "
                   "from anywhere: the file is read to tell which, and opens as that kind of tab")
OPENED_AS = "Opened {file} as {kind} tab."
OPEN_NO_PANEL = "{file} is {kind}, but nothing here opens it: nothing opened."
# a panel that failed to load, in the dock's Problems on every tab (step 14, his item 27)
PANEL_FAILED = "{name} failed to load: {why}"
PANEL_FAILED_PLACE = "Panels"
# last time's unsaved weenie edits, one line at start (step 14, his item 12; `core/weenie/drafts.py`)
DRAFTS_LINE = "{n} weenie{s} {have} unsaved edits from last time."
DRAFTS_OPEN, DRAFTS_LATER = "Open them", "Not now"
DRAFTS_OPENED = "Opened {n} weenie{s} with unsaved edits from last time: each tab offers its edits back."
DRAFTS_GONE = " Not opened, the file gone (its edits are kept): {files}."
OUTLINE_OWNER = "weenie"          # the panel whose tab of one thing shows a weenie's emotes on Outline
# Tools ▸ Relative placement generator (step 5, piece 3): a heading the Landblock editor lends a generator's
# weenie tab (`panels/placement/gentab.py`, `panels/weenie/genheads.py`)
GEN_OWNER = "placement"
GEN_TOOL = "Relative placement generator"
GEN_TOOL_TIP = ("Lay a generator's spawns out around it: on the generator's tab shown, its Relative placement "
                "generator heading; with none shown, a new generator from the toolkit's template, as a tab of its own")
GEN_NOT_MADE = "No generator made."
# Tools ▸ Icon Editor on a weenie tab, and its Edit Icon (step 11, piece 1): a heading the Icon Editor lends
# every weenie tab (`panels/icons/ontab.py`, `panels/weenie/iconheads.py`)
ICON_OWNER = "icons"
NO_ICON_TAB = "The Icon Editor could not be opened"
# Tools ▸ Batch maker, and a weenie's right click in the Explorer (step 12, piece 1): a heading the Batch maker
# lends every weenie tab (`panels/batch/ontab.py`, `panels/weenie/batchheads.py`)
BATCH_OWNER = "batch"
BATCH_TIP = "The Batch maker on the weenie tab shown: copies of that weenie, each with its own WCID"
BATCH_NO_TAB_TIP = "Greyed: no weenie tab is shown. Open a weenie, or right-click one in the Explorer: Batch maker…"
NO_BATCH_TAB = "The Batch maker shows on a weenie's tab: open a weenie first"
TOOL_TIP = "Open {title} as a tab of its own, or show it when it is open"
NO_PROJECT = "No project"
SOURCE = "Source:"
BACK, FORWARD = "←", "→"
BACK_KEYS, FORWARD_KEYS = "Alt+Left", "Alt+Right"     # and the mouse's back and forward buttons
BACK_TIP = f"Back: the tab shown before ({BACK_KEYS}, or the mouse's back button)"
FORWARD_TIP = f"Forward: the tab shown after ({FORWARD_KEYS}, or the mouse's forward button)"
TAB_WCID = "{title} \u00b7 {wcid}"      # a tab's title and the WCID it works on
INSPECTOR_BUTTON = "Inspector"      # the top bar's button for the right pane: a glyph, this is its accessible name
INSPECTOR_TIP_FOLD = "Inspector: fold it"
INSPECTOR_TIP_OPEN = "Inspector: show it"
INSPECTOR_TIP_ALONE = "Inspector: this tab uses the whole middle."
INSPECTOR_TIP_NONE = "Inspector: this tab has nothing for it."
MODIFIED = "Modified"
MODIFIED_ON = "●"             # nothing is drawn there while nothing is unsaved
SAVE = "Save"
EXPORT_BUTTON = "Export\u2026"       # the top bar's button where the panel's Save row is an export (the Project tab; friction 23, Dec 19)
# a tab's own question; the window's keeps "Save all / Discard all"
TAB_SAVE, TAB_DISCARD, CANCEL = "Save", "Discard", "Cancel"
DOT = " ●"                      # after a tab's title while its panel holds unsaved work
RESET_VIEW = "Reset to the default view"
RESET_VIEW_TIP = "Put every pane back where it starts: Explorer open, Inspector and the bottom dock folded, all pinned"
DOCK_FIXED = "The bottom dock folds to its strip and is never closed"
DOCK_PAUSE = 300                      # ms after a tab's last edit before its problems are asked again
EMPTY = "Nothing is open. Pick something under Explorer, or from Tools."
CLOSE_TAB_TIP = "Close this tab"
TAB_NOT_CLOSED = "Not closed"
STATE_KEY, PANES_KEY = "window.state", "window.panes"
# the middle heading's pop-out: the panel shown in a window of its own
POP_OUT = "▢"
POP_OUT_TIP = "Pop out: this tab in a window of its own, with its File and Edit menus and Save"
POPPED_TAB_TIP = "{title} is in a window of its own: click to bring it to the front"
POPPED_HERE = "{title} is in a window of its own. Its tab brings it to the front; Put back there, or closing that window, brings it back here."
POPOUT_KEY = "window.popout."         # + the panel's id: a popped-out window's place and size
