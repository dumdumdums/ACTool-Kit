"""The frame around the panels (step 1 of the window's rebuild, his question 91 of
the design notes and the drawing "Frame-first"): the top bar, the
icon bar, the open tabs, the shared panes and the View and Tools menus. `MainWindow`
(`shell/window.py`) takes it in as a mixin; the menus File, Edit, Folders, Project and
Help, the status bar's two lines and closing stay there, working as before from the
panel shown.

- **The top bar**, a toolbar along the top: the Project picker (the `projects` service's
  projects and "No project", the current one ticked, as the Project menu lists them),
  "Source:" in plain words (what the panel shown says through `filemenu.set_source`;
  hidden while it says nothing, which every panel does today), back and forward (the
  tabs shown, as a browser's, `core.panes.OpenTabs`; Alt+Left, Alt+Right and the mouse's
  buttons, `MouseNav`; the tabs are dragged to another order), one tab per open panel (× closes
  it, asking first about that panel's unsaved work; the tabs overflow to Qt's arrow
  buttons, never a scroll bar), the Modified marker (lit while the panel shown holds
  unsaved work), the Inspector button (a glyph, left of Modified: lit while the right pane is open, a
  click folds it, or shows it open when folded or closed; greyed with a reason while the tab shown hides
  the pane; `inspector_clicked`, Dec 18) and Save, which runs what Ctrl+S runs (`run_key("save")`): greyed only
  when the panel shown has no Save at all, its tip saying why; lit when the panel's
  Save is greyed, its tip and a click saying what is missing.
- **The icon bar** down the left: Home, Plan, Content, Library, Search and GitHub. Home ("Home and Plan",
  piece 7) opens the Home tab and Plan (piece 2) the current project's plan, each as a tab in the middle
  (`ICON_TABS`, the panels `home` and `plan` opened whole), leaving the left pane as it is; each is lit exactly while its tab is the one in front, the left pane's button lit as before. Content is a toggle: it folds its pane when lit and shows it open when folded or closed
  (`icon_clicked`). The Content pane: the Explorer's tree (`core/explorer.py`, each top
  folder a panel's Content part, built from `core` as the window starts), alone since step 14 took
  out the old Panels list (the Projects tab opens from Project ▸ Projects tab…). Library
  (step 13, piece 1) switches the same pane to the Library (`core/librarypane.py`, made the first
  time it is shown; `library_sent` opens what it hands over, and one click shows an item in the one
  preview tab, `shell/framepreview.py`). GitHub (step 13) shows the GitHub
  pane in the same left pane (`core/githubpane.py`), Content switching back; Search (step 13)
  the Search pane (`core/searchpane.py`, made the first time it is shown, `_search_pane`: By name or
  WCID, By property), whose property search's results go to the bottom dock's "Search results";
  Tools ▸ Property search shows it on By property (`property_search`); the Content pane's
  "+ New" holds the new things (`new_rows`) and "More" the Explorer's view commands.
- **+ New** (step 2, piece 4, his "go", Dec 2): Weenie… opens the New weenie window
  (`new_weenie`, `core/weenie/newweenie.py`) over whatever is open, the tab behind it left as
  it was; once he presses Create, the weenie is made and opened as a tab (`open_item` with
  `new`). New project… is the Project menu's, not + New's. NPC… (step 4, piece 1) opens the New
  NPC window (`core/npcnew.py`) and its answer as a new NPC's tab (`new_npc`), the NPC Builder's
  middle part; saved, that tab becomes the weenie's tab in its place (`_npc_saved`), and the
  Quest builder's New NPC… opens one too (`new_npc_sent`). Scripted fight… (step 6, piece 1) asks
  for an empty box or a saved encounter (`new_fight`) and opens a new Scripted fight tab, Encounters'
  middle part; a tab that has `weenie_opener` is lent a way to open a weenie as a weenie tab
  (`_open_weenie_tab`, its "Open weenie"). AoE hot spots… (step 6, after Scripted fight…) opens the
  Encounters panel's tab of its own, or shows it, on a new pattern at once (`new_aoe`; the tab keeps a
  pattern not written and says so). Quest… (step 6, piece 3, after Recipe…) opens an empty Quest tab at once
  (`new_quest`, of the New quest window: "skipped all together"), Encounters' second middle
  part ("Quest", `open_item`'s `part`; a tab remembers which part it is, `_tab_part`, so each is found as
  its own), its NPC, kind and name picked on its cards; a tab that has `quest_maker` is lent it (its File
  ▸ New quest…). Quest row… (step 7, piece 1, after Quest…) asks the row's name in a small window
  (`new_row`, `core/questrows.py`) and opens a new Quest row tab, the Quests/Events SQL Editor's middle
  part; a tab that has `es_opener` is lent `open_es` (its Used by's `.es` files). Event… (piece 2) the same,
  an Event tab. Treasure table… (step 8, piece 2, after AoE hot spots…) opens the New treasure table window
  (`new_treasure`, `core/treasurenew.py`) and its answer as a Treasure table tab, the Treasure tables panel's
  middle part; a tab that says `no_side` (a death row's) hides the right pane alone while it is shown, as
  `middle_alone` does without folding the dock. Recipe… (step 9, piece 1, before Quest…) opens the New recipe window
  (`new_recipe`, `core/recipe/recipenew.py`) and its answer as a Recipe tab, the Recipes panel's middle part. Folder… is
  shown greyed, its tip saying it comes in a later step and where the job is done today. The same rows are File ▸ New ▸ on a weenie tab. The
  Explorer's Duplicate opens the same window starting from that weenie, and Rename… opens the
  Rename… window (`rename_weenie`): refused while anything holds the weenie's changes unsaved,
  it renames the file, changes the references he left ticked, and the weenie's open tab reads
  its new file.
- **The New tab**: Ctrl+N, on every
  panel, opens a tab titled "New", or shows it when it is open (`open_new_tab`,
  `shell/newtab.py`). It lists + New's own rows (`new_rows`, so the list is made once);
  Weenie… shows the New weenie window's choices inside the tab (the same widget,
  `core.weenie.newweenie.NewWeenieForm`), and Create turns the New tab into the new weenie's
  tab (`_new_tab_made`: the weenie opened and shown, the New tab closed); Cancel closes it.
  It is a tab of one thing under `NEW_TAB`, holding no unsaved work, so closing it asks
  nothing; it is never popped out.
- **EmoteScript files** (step 2, piece 6, his list, Dec 2): Explorer ▸ EmoteScript files is the
  window's own part (`core/esfiles.py`, `es_folder`), after the panels' parts: the loose `.es`
  files of the current project's ES folder. A double click opens one as a tab of one thing,
  "es:<n>" (`open_es`, `core/estab.py`): the weenie Script view's box, the dock's Problems
  and Undo as a weenie tab's, its own words in SQL Preview (`sql_none`). + New ▸ EmoteScript
  file… (after Treasure table…; his "a") asks a name in a small window and writes an empty
  file into the ES folder, made when missing (`new_es_file`); greyed with no current
  project or one with no folder, its tip saying why (`_light_new_es`).
- **Outdoor spawns and Spells** (step 13): the window's own parts (`core/server/serverfolders.py`), before
  EmoteScript files; a file, or Base ACE's by `base`, opens as a read-only tab "spawns:<n>" or
  "spells:<n>" (`open_server`, `core/server/servertabs.py`). A tab that says `side_folded` (a Spell tab) has
  the right pane folded while it is shown, unfolded with the next tab only if this folded it.
- **Tabs of one thing** (step 2, a weenie a tab): a panel's `MIDDLE` part opens one file as
  a tab, `<panel id>:<n>` (`open_item`, from a double click in the Explorer or a tab's File ▸
  Open a file…); the file's tab is found by asking each (`holds`), titled by asking it
  (`tab_title`), its `side()` shown in the right pane, and its × lets it go and takes its
  page out of the middle (`_let_go_part`), where a panel's tab stays built.
- **The old panels' last homes** (step 14, his items 4, 10, 12 and 27): File ▸ Open a file… is the
  window's own row on every tab, Ctrl+O, the file read to tell which tab it opens as (`open_a_file`,
  `core/openfile.py`, `core.filemenu.with_open`); one line on the status bar at start while weenies have
  unsaved edits kept from last time, Open them opening each as its weenie tab (`offer_drafts`); a panel
  that failed to load a warning in the dock's Problems on every tab (`panel_failed`, `window_problems`).
- **The shared panes** (`core/panes.py`, `core/sharedpanes.py`): the Content pane on
  the left, "Inspector" on the right and the bottom dock, the last two folded at the start. Each has a pushpin, a fold button and a plain × beside its
  heading, but the bottom dock, which folds and is never closed. A closed pane comes
  back from View or from a right click on any pane's heading, both the same ticked
  list (the same actions); opening a panel never brings a closed pane back.
- **The middle heading**: the title of the tab shown, bold and centred in a filled bar over a line, as every
  pane's (`core.sharedpanes.Heading`), ▢ and ×. ▢ pops the panel out into a
  window of its own (`pop_out`, `shell/popout.py`): its tab stays here,
  greyed, its tip saying so; a click on it, or `show_panel` for it, brings that window to
  the front and the tab shown here stays; its × asks as any tab's does and closes that
  window. Here File, Edit, Save, Modified and the lines follow the tab shown, never a panel
  popped out (`current_pid`). Put back, or closing that window, gives the panel back to
  its tab, shown, nothing asked (`put_back`); closing the main window puts every one back
  after its one question (`put_back_all`). A popped-out window's place and size are kept
  under `POPOUT_KEY` + the panel's id, and the panels popped out when he quit come back
  popped out at the next start (`shell/views.py`, `pop_back_kept`).
- **The bottom dock** (step 2, piece 2; `core/dock.py`): Problems, SQL Preview
  and Activity, its strip naming them. It follows the tab shown (`_follow_dock`, checked in
  `show_frame`, which runs whenever File is made again): a tab that offers them answers
  `problems()` (`core.problems.Problem`s), `sql_preview()` (what its Save writes) and
  `go_to_problem(where)` (each only if it has them: a new NPC's tab offers `sql_preview()` alone), and says through its `dock_changed` signal that they may have
  changed; the frame asks again `DOCK_PAUSE` ms after the last such word, and asks for the
  SQL only while the dock is open on SQL Preview. A tab with files waiting to be written (a
  landblock tab with a trap standing) answers `files_offered()`, cheaply, and the dock's "Files
  to write" heading is shown only while it is true; the list itself (`files_to_write()`) is
  asked for only while the dock is open on that heading. A tab may offer headings of its own
  (`dock_pages()`, step 6: AoE hot spots' Timeline), shown after SQL Preview while it is
  the tab shown (`core.dock.Dock.offer_pages`). A tab offering none, or a whole panel (but the Projects tab, which offers `problems()`),
  shows a plain line. The count ("0 issues · 3 notes", "b": not on the status
  bar) is the dock's own (`core/dock.py`): at the right of the folded strip, just left of its
  ▴, and on the open dock's heading row, while the tab shown offers problems; a click on it
  opens the dock on Problems. The status bar hides again while both its lines are empty.
  Activity keeps every line `say` shows, with its time, for the session, a popped-out panel's lines too. **The dock never opens by itself** (his):
  only `open_dock`, from a click on its strip, its heading or the count, unfolds it - and, mine, a
  property search run in the Search pane, whose results it opens on under "Search results" (step 13).
- **View**: the ticked list of panes, then Tool panes (a ticked row each, `shell/toolpanes.py`; step
  6, piece 4), Saved views ▸ and "Save this view as…" (`shell/views.py`), "Reset to the default view"
  and the theme choice.
- **Tools**: the tools that are panels today (Appearance editor, Icon Editor, Batch
  maker), then Property search (the Search pane on By property, `property_search`; step 13), each opening its tab of its own where it has one (the Icon Editor's on a weenie tab shown
  is that tab's heading, `icon_tool`; the Batch maker is only a weenie tab's heading, `batch_tool`, the
  row greyed with a tip while no weenie tab is shown, `_tools_follow`); then Relative placement generator; under a line each
  panel's tab of its own (`core.panes.TOOL`), then each tool pane (`core.panes.TOOL_PANE`).
- **A tab of its own** (step 5 of the rebuild, piece 4: Dereth Surface, his "let's pull dereth
  surface out from under landblocks"): a panel's `TOOL` part is a row of the Explorer, straight
  after that panel's Content part, and a row of Tools, both from its title alone, so nothing of the
  panel is imported until one is used (`open_tool`). Either opens its one tab, "<panel id>:<n>",
  or shows it when it is open; its widget is made as a tab of one thing's is, given the services,
  its tab id and a way to open a file of the panel as a tab (`open_item`). A tab that says
  `middle_alone` hides the right pane while it is shown, without closing it (the pane's state and
  View's tick stay as they were, and it is back with the next tab), and folds the bottom dock as it
  is shown (`_give_room`); one that says `save_words` gives them as greyed Save's tip. The unsaved
  work it registers as it is made is its own, for its × and Modified, as a tab of one thing's (step 6).
  A tab that says `own_panes` (the Appearance editor's, step 10, piece 1) shows its `left()` part in the
  left pane under its `left_heading`, the right pane open on its `side()` and the dock folded while it is
  shown, every pane's state left his, and each put back as it was by another tab (`_lend_panes`); its
  "Back to my view" is `back_from`. Popped out, its panes travel with it: its `left()` and
  `side()` go to its window beside it and the main window's panes go back to what they were
  (`_panes_out`); Put back brings them back (`_panes_back`). Tools' row for a tool panel that offers a `TOOL` part of its own
  title opens that tab (`_own_tool`), listed once. A weenie tab's "Edit appearance" comes here
  (`wear_sent`, step 10 piece 3): the Appearance editor's tab is opened or shown on the look, after its
  own close question when it holds a look not saved (`_settle_tab`, which a tab's × asks too); its
  Save puts the look on the weenie tab it came from (`weenie_tabs`, `look_to`), or on that weenie opened
  again as a tab when its tab was closed since and he says so (`look_reopen`), the tab shown kept shown.

What a panel offers its tab is what it offers File: a panel is built and kept the first
time it is opened, as before; closing its tab lets its unsaved work go or saves it, and
keeps the panel built, so opening it again shows it as it was left.
Size and layout come back as they were left: the window's geometry, `saveState` of the
panes and each pane's folded, closed and pinned (`core.panes.PaneState`).

**How it looks** is the drawing "Frame-first" in the Night purple: the
window's background is the gap colour, and the middle and every pane are cards on it
(`core.sharedpanes.Card`, `Pane`), `GAP` apart and from the edge (`_fit_gaps`, and the
separators `GAP` wide, `_Gaps`); the menu bar `MENU_H` high, the top bar `TOP_H`, the status
bar `MENU_H` while shown; the shown tab padded 9 by 14, its top corners rounded and the
tab line under it; Save a filled, rounded button in the accent colour, the largest on the
top bar; the icon bar's buttons `ICON_W` by `ICON_H`, the one shown filled; × a plain glyph
everywhere. The style sheets are set on the frame's own widgets (`_restyle`), never on the
window or a card, so nothing reaches a panel inside; every colour is the theme's
(`core.theme.frame_colours`), painted again when the theme changes.

**Where each part is** (split by the code review, 3.2, every method moved unchanged): this file makes
the frame and holds the panes, the View and Tools menus, the Project picker, the tabs and the top bar;
`Frame` takes in the rest as mixins, each module's docstring saying what it holds:
`framepopped.py` (a panel popped out), `frameitems.py` (tabs of one thing, File ▸ Open a file…, a
panel that failed, a draft's tab), `framedrafts.py` (last time's unsaved edits), `framenew.py` (+ New
and its windows), `frameside.py` (room for a tab: a tool's tab, the panes lent), `frameleft.py` (the
left pane's GitHub, Library and Search), `framedock.py` (the bottom dock), `framehandoff.py` (the
hand-offs to the tabs), `framees.py` (EmoteScript files, Outdoor spawns and Spells) and
`framewords.py` (the words, tips, keys and owners, each reached as `shell.frame.X` as before).
"""
import re

from PySide6.QtCore import QEvent, QObject, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QActionGroup, QColor, QFontMetrics, QKeySequence, QPainter, QShortcut
from PySide6.QtWidgets import (QApplication, QFrame, QHBoxLayout, QLabel, QMenu, QSizePolicy, QSplitter,
                               QStackedWidget, QStyle, QTabBar, QToolBar, QToolButton, QVBoxLayout, QWidget)

from core import dock as D
from core.handoff import MODELS as WEAR_OWNER  # noqa: F401  reached as shell.frame.WEAR_OWNER
from core import filemenu as F
from core import panes as P
from core import settings
from core import theme
from core.explorer import Explorer
from core.sharedpanes import (PIN_SIZE, inspector_icon, BOTTOM_GAP, GAP, HIT, ICON_GLYPH, ICON_HIT, Card, Heading, Pane, Squeeze,
                              SourceBar, button_sheet, glyph_font)

from .toolpanes import TOOL_ROW_TIP, ToolPanes
from .views import SavedViews
from .framewords import (INSPECTOR_BUTTON, TOOL_PANELS, ICONS, NO_GITHUB_TIP, GITHUB_ICON_TIP, CONTENT_TIP, LIBRARY_TIP,
                         SEARCH_TIP, PROPSEARCH_TOOL, PROPSEARCH_TIP, ICON_PANES, ICON_TABS, ICON_TAB_TIPS, HOME_TIP, NO_HOME_TIP, PLAN_TIP, NO_PLAN_TIP, NEW_TIP,
                         WEENIE_OWNER, NEW_TAB, NEW_TAB_NO_POP, MORE_TIP, OUTLINE_OWNER, GEN_OWNER, GEN_TOOL,
                         GEN_TOOL_TIP, GEN_NOT_MADE, ICON_OWNER, NO_ICON_TAB, BATCH_OWNER, BATCH_TIP,
                         BATCH_NO_TAB_TIP, NO_BATCH_TAB, TOOL_TIP, NO_PROJECT, SOURCE, BACK, FORWARD,
                         BACK_KEYS, FORWARD_KEYS, BACK_TIP, FORWARD_TIP, TAB_WCID, MODIFIED, MODIFIED_ON,
                         SAVE, EXPORT_BUTTON, DOT, RESET_VIEW, RESET_VIEW_TIP, DOCK_FIXED,
                         DOCK_PAUSE, EMPTY, CLOSE_TAB_TIP, TAB_NOT_CLOSED, STATE_KEY, PANES_KEY, POP_OUT,
                         POP_OUT_TIP)
from .framewords import (  # noqa: F401  the suites and other modules reach these as shell.frame.X
    SEARCH_HEADING, SEARCH_BY_PROPERTY, LIB_OPENED, LIB_UNKNOWN, LIB_FILE_OPENED, LIB_GONE, LIB_FIGHT_OPENED,
    LIB_TEMPLATE_OPENED, NEW_WEENIE, NOT_MADE, NEW_FIGHT, FIGHT_OWNER, NEW_FIGHT_TIP,
    FIGHT_EMPTY, FIGHT_SAVED, FIGHT_PARTS, FIGHT_FILE, FIGHT_NOT_MADE, NEW_QUEST, QUEST_OWNER, QUEST_PART, NEW_QUEST_TIP,
    QUEST_NO_PROJECT, NEW_ROW, NEW_ROW_TIP, ROW_NOT_MADE, NEW_EVENT,
    EVENT_PART, NEW_EVENT_TIP, EVENT_NOT_MADE, NEW_TREASURE, NEW_TREASURE_TIP, TREASURE_NOT_MADE, NEW_RECIPE,
    RECIPE_OWNER, RECIPE_PART, NEW_RECIPE_TIP, RECIPE_NOT_MADE, ROW_SENT, WEENIE_SENT, WEENIE_NOT_FOUND,
    NEW_LOOK_MADE, NEW_NPC, NEW_NPC_TIP, NPC_NOT_MADE, NPC_STARTED, NEW_ES, NEW_ES_TIP, NEW_ES_NO_PROJECT,
    ES_NOT_MADE, ES_MADE, ES_MADE_FOLDER, NEW_AOE, AOE_OWNER, AOE_TITLE, NEW_AOE_TIP, HISTORY, OPEN_A_FILE,
    OPEN_A_FILE_TIP, OPENED_AS, PANEL_FAILED, PANEL_FAILED_PLACE, TAB_SAVE, TAB_DISCARD, CANCEL,
    POPPED_TAB_TIP, POPPED_HERE, POPOUT_KEY)
from .framedock import FrameDock
from .framedrafts import FrameDrafts
from .framees import FrameEs
from .framehandoff import FrameHandoff
from .frameitems import FrameItems
from .frameleft import FrameLeft
from .framenew import FrameNew
from .framepopped import FramePopped
from .framepreview import FramePreview
from .frameside import FrameSide

# the drawing's sizes ("Frame-first"), in pixels
INSPECTOR_W = 30                  # the top bar's Inspector button: a glyph, about as wide as an icon bar button's glyph
TOP_H, MENU_H = 46, 26                # the top bar; the menu bar and the status bar
ICON_W, ICON_H = 50, 38               # an icon bar button
SAVE_PAD = (7, 18)                    # Save's padding, top and side


def save_sheet(c):
    """Save, filled in the accent colour, bold white words, rounded (the drawing's padding
    7px 18px and radius 6px); greyed, it is plainly greyed. The main window's top bar and a
    popped-out panel's bar take the same."""
    return (f"QToolButton {{ background:{c['accent']}; color:{c['accent_text']}; font-weight:600;"
            f" padding:{SAVE_PAD[0]}px {SAVE_PAD[1]}px; border:0; border-radius:6px; }}"
            f" QToolButton:hover {{ background:{c['tab_line']}; }}"
            f" QToolButton:disabled {{ background:{c['card']}; color:{c['faint']}; border:1px solid {c['border']}; }}")


MODIFIED_PX = 17        # the Modified marker's words, bold (was the window's 12px, plain)
# its colour while something is unsaved: a bright amber on Night, a deep orange on Light
MODIFIED_LIT = {"night": "#ffc247", "light": "#b23c00"}
MODIFIED_WORDS = f"{MODIFIED_ON} {MODIFIED}"
MODIFIED_ROOM = 2       # what a label asks past its words


def modified_sheet(c):
    """The Modified marker: bigger, bold and bright. Both themes: the card's lightness says which."""
    night = QColor(c["card"]).lightness() < 128
    return (f"QLabel {{ color:{MODIFIED_LIT['night' if night else 'light']}; font-size:{MODIFIED_PX}px;"
            f" font-weight:700; }}")


class ModifiedMark(QLabel):
    """"● Modified" while the tab shown has something unsaved, and nothing at all otherwise.
    The room of its words is kept either way, so nothing beside it in the bar moves as it comes and goes."""

    def __init__(self):
        super().__init__()
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)

    def _kept(self, hint):
        words = QFontMetrics(self.font()).horizontalAdvance(MODIFIED_WORDS) + MODIFIED_ROOM
        return QSize(max(hint.width(), words), hint.height())

    def sizeHint(self):
        self.ensurePolished()             # the sheet's size and weight are the font measured
        return self._kept(super().sizeHint())

    def minimumSizeHint(self):
        self.ensurePolished()
        return self._kept(super().minimumSizeHint())


def lines_sheet(c):
    """The status bar along the foot: the gap colour, a line over it, the drawing's 14px in."""
    return (f"QStatusBar {{ background:{c['gap']}; border-top:1px solid {c['border']}; padding:0 8px; }}"
            f" QStatusBar::item {{ border:0; }}")


class _Gaps(theme.PlainButtonsStyle):
    """The main window's own style (no child's): the separators between the docks `GAP` wide
    and drawn as nothing, so the gap colour shows between the cards."""

    def pixelMetric(self, metric, option=None, widget=None):
        if metric == QStyle.PM_DockWidgetSeparatorExtent:
            return GAP
        return super().pixelMetric(metric, option, theme.real_widget(widget))

    def drawPrimitive(self, element, option, painter, widget=None):
        if element == QStyle.PE_IndicatorDockWidgetResizeHandle:
            return
        super().drawPrimitive(element, option, painter, widget)


class MouseNav(QObject):
    """The mouse's back and forward buttons, pressed anywhere in the main window, do what
    the top bar's ← and → do. A popped-out window and a question box are
    windows of their own, so a press in them is not the main window's: nothing happens."""

    def __init__(self, win):
        super().__init__(win)
        self.win = win

    def eventFilter(self, obj, event):
        # PySide can hand a filter a stale wrapper of another kind for an event whose address was
        # once a layout item's (seen in test_models: "'QWidgetItem' object has no attribute 'type'",
        # which aborted the run): that is never a mouse press of ours
        if not isinstance(event, QEvent):
            return False
        if event.type() == QEvent.MouseButtonPress and isinstance(obj, QWidget) and obj.window() is self.win:
            if event.button() == Qt.BackButton:
                self.win.go_back()
                return True
            if event.button() == Qt.ForwardButton:
                self.win.go_forward()
                return True
        return False


class SaveBar:
    """Save and the Modified marker for the panel of one window (`current_pid()`): the
    main window's top bar for the tab shown, and a popped-out panel's slim bar in its own
    window (`shell/popout.py`), working alike."""

    def save_look(self, c):
        """The button's sheet: the accent fill for a Save, the plain look for an Export (not lit as a save)."""
        return button_sheet("plain", c) if self.save_button.text() == EXPORT_BUTTON else save_sheet(c)

    def show_bar(self):
        pid = self.current_pid()
        fm = self.services.get("filemenu")
        row = fm.row(pid, "save") if fm is not None and pid else None
        title = (self.main if hasattr(self, "main") else self).tab_title(pid) if pid else ""
        if row is None:
            entry = (self.main if hasattr(self, "main") else self).part_tabs.get(pid) if pid else None
            own = getattr(entry[1], "save_words", "") if entry is not None else ""
            self.save_button.setEnabled(False)
            self.save_button.setToolTip(own or (f"Nothing to save here: {title} has no Save of its own"
                                                if title else "Nothing to save: nothing is open"))
        else:
            keys = QKeySequence(F.ROLE_KEYS[F.SAVE]).toString(QKeySequence.NativeText)
            self.save_button.setEnabled(True)
            self.save_button.setToolTip(f"{row.words} ({keys})" if row.enabled
                                        else (f"{row.words}: {row.tip}" if row.tip else f"{row.words} cannot be done now"))
        exporting = row is not None and row.words.startswith("Export")   # a Save row that is an export (the Project tab's)
        if (self.save_button.text() == EXPORT_BUTTON) != exporting:
            self.save_button.setText(EXPORT_BUTTON if exporting else SAVE)
            self.save_button.setStyleSheet(self.save_look(theme.frame_colours()))
        what = [w for _t, ws, *_ in self.tab_pending(pid) for w in ws] if pid and not exporting else []
        self.modified.setText(MODIFIED_WORDS if what else "")
        self.modified.setEnabled(bool(what))
        sheet = modified_sheet(theme.frame_colours())
        if self.modified.styleSheet() != sheet:       # painted again only when the theme changed it
            self.modified.setStyleSheet(sheet)
        self.modified.setToolTip("Not saved: " + "; ".join(what) if what else "")
        return pid


class Frame(FramePopped, FramePreview, FrameItems, FrameDrafts, FrameNew, FrameSide, FrameLeft, FrameDock, FrameHandoff,
            FrameEs, SavedViews, SaveBar, ToolPanes):
    """The frame's parts of `MainWindow`; `build_frame` makes them."""

    # ---- making it ----------------------------------------------------------------
    def build_frame(self):
        self.tabs_open = P.OpenTabs()
        self.asking_tab = False           # a tab's question is being asked (`close_tab`): its words
        self.left_shows = "Content"       # the icon bar's button whose content the left pane shows
        self.popped = {}                  # pid -> its own window (shell/popout.py) while popped out
        self._unsaved_marks = {}          # pid -> the unsaved service's numbers given while it was built
        self.part_tabs = {}               # tab id -> (the panel's id, its widget): a tab of one thing (a weenie)
        self._tab_part = {}               # tab id -> the title of the middle part it is (a Quest tab's "Quest")
        self._tool_tabs = {}              # (the panel's id, its TOOL part's title) -> its one tab's id
        self._room_hid = False            # the right pane is hidden for a tab that wants the middle alone
        self._room_folded = False         # the right pane is folded for a tab with nothing for it (a Spell tab)
        self._side_opened = False         # the right pane was opened for a tab that asks it (the Plan's `side_open`)
        self._side_declined = False       # ... and he folded it there: it stays folded when that tab is shown again
        self._lent = None                 # the tab whose own panes are shown (`_lend_panes`), or None
        self._part_count = 0
        self._made_tab = None             # the NPC's tab a quest waits on (`_wait_on`): closed unsaved, it says so
        # (name, why) of each panel or part that failed to load, a warning in Problems (step 14, item 27)
        self.load_failures = [(name.rsplit(".", 1)[-1], err) for name, err in getattr(self, "errors", ())]
        self.setCorner(Qt.BottomLeftCorner, Qt.BottomDockWidgetArea)
        self.setCorner(Qt.BottomRightCorner, Qt.BottomDockWidgetArea)
        # the window's own style, kept by the application until every widget under it is gone
        # (`theme.window_style`): as the window's child, a dialog still open under it at exit crashed in Night
        self._gaps = theme.window_style(self, _Gaps("Fusion"))
        self._build_top_bar()
        self._build_icon_bar()
        self._build_middle()
        self._build_panes()
        self._build_keys()
        theme.listen(self._restyle)

    def _bars_room(self):
        """The tool bars' own spacing and margins, which every style change puts back to the style's:
        after each sheet (`_restyle`), and after the window is given the theme's rules as Qt makes its
        native window (`changeEvent`; `core/theme.py` puts Night's rules on each window, not on the
        application)."""
        self.top_bar.layout().setSpacing(22)          # the drawing's gap between the top bar's parts
        self.top_bar.layout().setContentsMargins(0, 0, 0, 0)
        self.icon_bar.layout().setSpacing(10)
        self.icon_bar.layout().setContentsMargins(GAP, GAP, GAP, GAP)

    def changeEvent(self, event):
        # the window's own StyleChange comes after every child's, the tool bars' included
        if event.type() == QEvent.StyleChange and hasattr(self, "icon_bar"):
            self._bars_room()
        super().changeEvent(event)

    def paintEvent(self, event):
        """The window's own background: the gap colour, between and around the cards."""
        p = QPainter(self)
        p.fillRect(event.rect(), QColor(theme.frame_colours()["gap"]))
        p.end()

    def _restyle(self):
        """The frame's style sheets and colours from the theme, set on the frame's own widgets
        (each sheet names only that widget's kind, and holds no panel)."""
        c = theme.frame_colours()
        for b in getattr(self, "_head_buttons", ()):     # the tool panes' own row (shell/toolpanes.py)
            b.setStyleSheet(D.heading_sheet(c))
        self.menuBar().setStyleSheet(
            f"QMenuBar {{ background:{c['gap']}; padding:0 8px; }}"
            f" QMenuBar::item {{ background:transparent; padding:4px 8px; border-radius:4px; }}"
            f" QMenuBar::item:selected {{ background:{c['lit']}; }}")
        self.top_bar.setStyleSheet(
            f"QToolBar {{ background:{c['gap']}; border:0; border-top:1px solid {c['border']};"
            f" border-bottom:1px solid {c['border']}; padding:0; margin:0; }}"
            f" QToolButton {{ background:transparent; border:0; padding:2px 4px; border-radius:4px; }}"
            f" QToolButton:hover {{ background:{c['lit']}; }}"
            f" QToolButton#inspector {{ padding:2px 4px; border:1px solid {c['edge']}; }}"
            f" QToolButton#inspector:checked {{ background:{c['lit']}; }}"
            f" QToolButton#inspector:disabled {{ color:{c['faint']}; border-color:transparent; }}"
            f" QToolButton#picker {{ padding-right:18px; margin-left:13px; }}"
            f" QToolButton#picker::menu-indicator {{ subcontrol-position:right center; right:4px; }}")
        self.tab_bar.setStyleSheet(
            f"QTabBar {{ background:transparent; }}"
            f" QTabBar::tab {{ background:transparent; padding:9px 14px; margin-right:2px;"
            f" border:1px solid transparent; border-bottom:2px solid transparent;"
            f" border-top-left-radius:7px; border-top-right-radius:7px; }}"
            f" QTabBar::tab:selected {{ background:{c['card']}; border:1px solid {c['border']};"
            f" border-bottom:2px solid {c['tab_line']}; }}"
            f" QTabBar::tab:hover:!selected {{ background:{c['lit']}; }}")
        for i in range(self.tab_bar.count()):
            b = self.tab_bar.tabButton(i, QTabBar.RightSide)
            if b is not None:
                b.setStyleSheet(button_sheet("plain", c))
        self.save_button.setStyleSheet(self.save_look(c))
        self._sync_inspector_button()     # its glyph is drawn in this theme's colours
        self.source_bar.recolour(c["text"])
        self.icon_bar.setStyleSheet(
            f"QToolBar {{ background:{c['gap']}; border:0; padding:0; margin:0; }}"
            f" QToolButton {{ background:transparent; color:{c['text']}; border:0; border-radius:8px; }}"
            f" QToolButton:checked {{ background:{c['lit']}; }}"
            f" QToolButton:hover {{ border:1px solid {c['edge']}; }}"
            f" QToolButton:disabled {{ color:{c['faint']}; }}")
        self._bars_room()
        for w in (self.middle_pop, self.middle_close, self.back_button, self.forward_button):
            w.setStyleSheet(button_sheet("plain", c))
        self.modified.setStyleSheet(modified_sheet(c))
        self.middle_line.setStyleSheet(f"background:{c['head_line']};")
        self.middle_heading.restyle()
        if hasattr(self, "explorer"):     # the Explorer's tree on the card
            self.explorer.tree.setFrameShape(QFrame.NoFrame)
            self.explorer.tree.setStyleSheet(f"QTreeView {{ background:{c['card']}; border:0; }}")
        if hasattr(self, "side_empty"):
            self.side_empty.setStyleSheet(f"color:{c['dim']};")
        if hasattr(self, "dock"):
            self.dock.restyle()
        self.statusBar().setStyleSheet(lines_sheet(c))
        for pane in getattr(self, "panes", {}).values():
            pane.restyle()
        self.middle_card.update()
        self.update()

    def _fit_gaps(self):
        """The gap each card leaves on each side: `GAP` facing the window's edge or the top
        bar, none beside another card (the separator between them is the gap), `BOTTOM_GAP`
        over the status bar."""
        def docked(edge):
            return any(p.isVisible() and not p.isFloating() and self._edge(self.dockWidgetArea(p)) == edge
                       for p in self.panes.values())
        under = 0 if docked("bottom") else BOTTOM_GAP
        for pane in self.panes.values():
            edge = self._edge(self.dockWidgetArea(pane)) or pane.spec.edge
            if edge == "bottom":
                pane.set_outer(0, 0, GAP, BOTTOM_GAP)
            elif edge == "right":
                pane.set_outer(0, GAP, GAP, under)
            else:
                pane.set_outer(0, GAP, 0, under)
        self.middle.layout().setContentsMargins(0, GAP, 0 if docked("right") else GAP, under)

    def _build_top_bar(self):
        bar = self.top_bar = QToolBar("Top bar", self)
        bar.setObjectName("bar.top")
        bar.setMovable(False)
        bar.setFloatable(False)
        bar.setContextMenuPolicy(Qt.PreventContextMenu)
        self.addToolBar(Qt.TopToolBarArea, bar)
        self.project_picker = None
        projects = self.services.get("projects")
        if projects is not None:
            self.project_picker = QToolButton()
            self.project_picker.setObjectName("picker")
            self.project_picker.setPopupMode(QToolButton.InstantPopup)
            self.project_picker.setMenu(QMenu(self.project_picker))
            bar.addWidget(self.project_picker)
            projects.listen(self._picker_changed)
            self.fill_picker()
        fm = self.services.get("filemenu")
        if fm is not None and projects is not None:
            fm.use_projects(projects)         # a project's ranges, for the Source line of a project's tab
        self.source_bar = SourceBar()
        self.source_label = self.source_bar.label
        self._source_action = bar.addWidget(self.source_bar)
        self._source_action.setVisible(False)
        arrows = QWidget()                # back and forward, 14 apart (the drawing's)
        a = QHBoxLayout(arrows)
        a.setContentsMargins(0, 0, 0, 0)
        a.setSpacing(14)
        self.back_button = QToolButton()
        self.back_button.setText(BACK)
        self.back_button.setToolTip(BACK_TIP)
        self.back_button.clicked.connect(lambda _c=False: self.go_back())
        a.addWidget(self.back_button)
        self.forward_button = QToolButton()
        self.forward_button.setText(FORWARD)
        self.forward_button.setToolTip(FORWARD_TIP)
        self.forward_button.clicked.connect(lambda _c=False: self.go_forward())
        a.addWidget(self.forward_button)
        for w in (self.back_button, self.forward_button):
            glyph_font(w)
            w.setMinimumSize(HIT, HIT)
        bar.addWidget(arrows)
        self.tab_bar = QTabBar()
        self.tab_bar.setObjectName("tabs")
        self.tab_bar.setTabsClosable(False)            # each tab's × is a plain glyph of the frame's (`_tab_close`)
        self.tab_bar.setMovable(True)                 # dragged left and right to another order
        self.tab_bar.setUsesScrollButtons(True)       # overflow: < > buttons, never a scroll bar
        self.tab_bar.setExpanding(False)
        self.tab_bar.setElideMode(Qt.ElideNone)
        self.tab_bar.setDocumentMode(True)
        self.tab_bar.setDrawBase(False)               # the top bar's own lower line is the base
        self.tab_bar.setSelectionBehaviorOnRemove(QTabBar.SelectPreviousTab)
        self.tab_bar.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.tab_bar.setMinimumWidth(0)
        self.tab_bar.currentChanged.connect(self._tab_picked)
        self.tab_bar.tabBarClicked.connect(self._tab_clicked)
        self.tab_bar.tabMoved.connect(lambda _a, _b: self.tabs_open.reorder(self.tab_ids()))
        self._build_preview()             # the Library's one preview tab (`shell/framepreview.py`)
        tabs = QWidget()                  # the tabs stand on the top bar's lower line
        t = QVBoxLayout(tabs)
        t.setContentsMargins(0, 0, 0, 0)
        t.addStretch(1)
        t.addWidget(self.tab_bar)
        tabs.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        tabs.setFixedHeight(TOP_H - 2)
        bar.addWidget(tabs)
        self.inspector_button = QToolButton()      # the right pane's own button, always there
        self.inspector_button.setObjectName("inspector")
        self.inspector_button.setAccessibleName(INSPECTOR_BUTTON)
        self.inspector_button.setIconSize(QSize(PIN_SIZE + 2, PIN_SIZE + 2))
        self.inspector_button.setFixedWidth(INSPECTOR_W)
        self.inspector_button.setMinimumHeight(HIT)
        self.inspector_button.setCheckable(True)
        self.inspector_button.clicked.connect(lambda _c=False: self.inspector_clicked())
        bar.addWidget(self.inspector_button)
        self.modified = ModifiedMark()
        bar.addWidget(self.modified)
        self.save_button = QToolButton()
        self.save_button.setObjectName("save")
        self.save_button.setText(SAVE)
        self.save_button.clicked.connect(lambda _c=False: self.save_shown())
        bar.addWidget(self.save_button)
        end = QWidget()                   # room after Save: the bar's one spacing
        end.setFixedWidth(0)
        bar.addWidget(end)
        bar.setFixedHeight(TOP_H)

    def _build_keys(self):
        """Back and forward on Alt+Left and Alt+Right, the main window's own;
        a popped-out window has neither. The mouse's buttons: `MouseNav`."""
        self.back_action = QAction(BACK_TIP, self)
        self.forward_action = QAction(FORWARD_TIP, self)
        for act, keys, run in ((self.back_action, BACK_KEYS, self.go_back),
                               (self.forward_action, FORWARD_KEYS, self.go_forward)):
            act.setShortcut(QKeySequence(keys))
            act.setShortcutContext(Qt.WindowShortcut)
            act.triggered.connect(lambda _c=False, run=run: run())
            self.addAction(act)
        self.mouse_nav = MouseNav(self)
        QApplication.instance().installEventFilter(self.mouse_nav)

    def _build_icon_bar(self):
        bar = self.icon_bar = QToolBar("Icon bar", self)
        bar.setObjectName("bar.icons")
        bar.setMovable(False)
        bar.setFloatable(False)
        bar.setContextMenuPolicy(Qt.PreventContextMenu)
        bar.setOrientation(Qt.Vertical)
        bar.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.addToolBar(Qt.LeftToolBarArea, bar)
        self.icon_actions = {}
        for name in ICONS:
            act = bar.addAction(name)
            bar.widgetForAction(act).setMinimumSize(ICON_W, ICON_H)
            if name in ICON_TABS:                 # Home, Plan: open their tab, lit while it is in front
                on = any(s.id == ICON_TABS[name] for s in self.specs)
                act.setCheckable(True)
                act.setEnabled(on)
                act.setToolTip(ICON_TAB_TIPS[name][0 if on else 1])
                act.triggered.connect(lambda _c=False, n=name: self.icon_clicked(n))
                self.icon_actions[name] = act
                continue
            act.setCheckable(True)                # lit while its content is what the left pane shows
            if name != "GitHub" or self.services.get("github") is not None:
                act.setToolTip({"Content": CONTENT_TIP, "Library": LIBRARY_TIP, "Search": SEARCH_TIP}.get(
                    name, GITHUB_ICON_TIP))
                act.triggered.connect(lambda _c=False, n=name: self.icon_clicked(n))
            else:
                act.setEnabled(False)
                act.setToolTip(NO_GITHUB_TIP)
            self.icon_actions[name] = act

    def _build_middle(self):
        """The middle: a heading naming the tab shown, with × closing it, over the panels."""
        self.middle = QWidget()           # the card, `GAP` from the top bar (`_fit_gaps`)
        outer = QVBoxLayout(self.middle)
        self.middle_card = Card()
        outer.addWidget(self.middle_card)
        lay = QVBoxLayout(self.middle_card)
        lay.setContentsMargins(1, 1, 1, 1)
        lay.setSpacing(0)
        head = self.middle_heading = Heading(line=False)     # its line is `middle_line`, below
        h = QHBoxLayout(head)
        h.setContentsMargins(12, 6, 8, 6)
        h.setSpacing(10)
        self.middle_title = QLabel()
        f = self.middle_title.font()
        f.setBold(True)
        self.middle_title.setFont(f)
        h.addWidget(self.middle_title, 1)
        self.middle_pop = QToolButton()
        self.middle_pop.setText(POP_OUT)
        self.middle_pop.setAutoRaise(True)
        self.middle_pop.setToolTip(POP_OUT_TIP)
        self.middle_pop.clicked.connect(lambda _c=False: self.pop_out(self.current_pid()))
        h.addWidget(self.middle_pop)
        self.middle_close = QToolButton()
        self.middle_close.setText("×")
        self.middle_close.setAutoRaise(True)
        self.middle_close.setToolTip(CLOSE_TAB_TIP)
        self.middle_close.clicked.connect(lambda _c=False: self.close_tab(self.current_pid()))
        h.addWidget(self.middle_close)
        for w in (self.middle_pop, self.middle_close):
            glyph_font(w, ICON_GLYPH)
            w.setMinimumSize(ICON_HIT, ICON_HIT)
        head.style_title(self.middle_title)     # bold and centred in a filled bar, as every pane's
        lay.addWidget(head)
        self.middle_line = QFrame()       # the heading's lower line, the bar's own (`head_line`)
        self.middle_line.setFixedHeight(2)
        lay.addWidget(self.middle_line)
        lay.addWidget(self.stack, 1)
        self.stack.currentChanged.connect(self._front_changed)     # Home and Plan lit while their tab is in front
        self.empty_page = QLabel(EMPTY)
        self.empty_page.setAlignment(Qt.AlignCenter)
        self.empty_page.setWordWrap(True)
        self.stack.addWidget(self.empty_page)

    def _build_panes(self):
        self.panes = {}
        self.pane_actions = {}
        for spec in P.PANES:
            extra = ()
            if spec.id == P.CONTENT:
                self.new_button = Squeeze("+ New ▾", "+")
                self.new_button.setToolTip(NEW_TIP)
                new_menu = QMenu(self.new_button)
                new_menu.setToolTipsVisible(True)
                for act in self.new_rows():
                    new_menu.addAction(act)
                self.new_button.setMenu(new_menu)
                self.new_button.setPopupMode(QToolButton.InstantPopup)
                self.more_button = Squeeze("··· More ▾", "More ▾")      # live once the Explorer has parts: kept readable
                self.more_button.setEnabled(False)
                self.more_button.setToolTip(MORE_TIP)
                extra = (self.new_button, self.more_button)
            pane = Pane(spec, self, extra)
            self.panes[spec.id] = pane
            self.addDockWidget(self._area(spec.edge), pane)
            pane.fold_asked.connect(lambda pid=spec.id: self.fold_pane(pid, True))
            pane.unfold_asked.connect(lambda pid=spec.id: self.fold_pane(pid, False))
            pane.close_asked.connect(lambda pid=spec.id: self.close_pane(pid))
            pane.pin_asked.connect(lambda on, pid=spec.id: self.pin_pane(pid, on))
            pane.menu_asked.connect(lambda at: self.panes_menu().popup(at))
            pane.dockLocationChanged.connect(lambda area, pid=spec.id: self._pane_moved(pid, area))
            act = QAction(pane.row_name(), self)
            pane.heading_changed.connect(lambda a=act, p=pane: a.setText(p.row_name()))
            act.setCheckable(True)
            if not spec.closable:
                act.setEnabled(False)
                act.setToolTip(DOCK_FIXED)
            act.triggered.connect(lambda on, pid=spec.id: self.close_pane(pid) if not on else self.bring_back(pid))
            self.pane_actions[spec.id] = act
        # Explorer ▸ Weenies and the like (step 2, piece 1): the Content pane's alone since step 14
        self.explorer = Explorer()
        self.explorer.open_asked.connect(lambda owner, path: self.explorer_sent(owner, path))
        self.explorer.row_asked.connect(lambda owner, title: self.open_tool(owner, title))
        self.explorer.note_asked.connect(self.explorer_note)
        self.explorer.open_part_asked.connect(lambda owner, part, path: self.explorer_sent(owner, path, part=part))
        self.explorer.line_asked.connect(self._line_sent)
        self.explorer.preview_asked.connect(self.explorer_preview)     # one plain click (shell/framepreview.py)
        self.explorer.menu_rows = self.explorer_rows
        projects = self.services.get("projects")
        if projects is not None and hasattr(projects, "hold_during_scans"):
            projects.hold_during_scans(self.explorer)      # a scan's watchers make the tree once
        self.explorer.hold()                               # the parts added: the tree made once
        try:
            self._build_explorer_parts()
        finally:
            self.explorer.release()
        self.content_split = QSplitter(Qt.Vertical)
        self.content_split.setChildrenCollapsible(False)
        self.content_split.addWidget(self.explorer)
        self.explorer.setVisible(bool(self.explorer.parts))
        # Ctrl+F: the cursor in the filter box of the Explorer or the Library, whichever shows
        self.find_key = QShortcut(QKeySequence(QKeySequence.Find), self, self.find_in_left)
        # the left pane's body: the Explorer, or a part a tab lends it while shown (`_lend_panes`)
        self.left_stack = QStackedWidget()
        self.left_stack.addWidget(self.content_split)
        self._build_github()
        # over it, while a tab lends the left pane its own part: tabs to pick that part or the
        # Explorer, either at any time
        self.left_pick = "lent"           # "lent" (the tab's part) or "explorer", while one is lent
        self.left_tabs = QTabBar()
        self.left_tabs.setExpanding(False)
        self.left_tabs.setDrawBase(True)
        self.left_tabs.setFocusPolicy(Qt.NoFocus)
        self.left_tabs.addTab("Explorer")
        self.left_tabs.addTab("")
        self.left_tabs.currentChanged.connect(self._left_tab_clicked)
        self.left_tabs.hide()
        left_body = QWidget()
        lb = QVBoxLayout(left_body)
        lb.setContentsMargins(0, 0, 0, 0)
        lb.setSpacing(0)
        lb.addWidget(self.left_tabs)
        lb.addWidget(self.left_stack, 1)
        self.panes[P.CONTENT].set_body(left_body)
        if self.explorer.parts:
            more = QMenu(self.more_button)
            more.setToolTipsVisible(True)
            for act in self.explorer.view_actions():
                more.addSeparator() if act is None else more.addAction(act)
            self.more_button.setMenu(more)
            self.more_button.setPopupMode(QToolButton.InstantPopup)
            self.more_button.setEnabled(True)
            self.more_button.setToolTip("More: fold, sort and read again the Explorer's tree")
        # the right pane: what the tab shown offers it (a weenie's Preview), else empty
        self.side_stack = QStackedWidget()
        self.side_empty = QLabel(P.BY_ID[P.INSPECTOR].empty)      # saying so while no tab offers it anything
        self.side_empty.setAlignment(Qt.AlignCenter)
        self.side_empty.setWordWrap(True)
        self.side_stack.addWidget(self.side_empty)
        self.panes[P.INSPECTOR].set_body(self._side_body())     # with the tool panes' room (shell/toolpanes.py)
        # the bottom dock: Problems, SQL Preview and Activity for the tab shown (piece 2)
        self.dock = D.Dock()
        dpane = self.panes[P.DOCK]
        dpane.set_body(self.dock)
        dpane.set_lead(self.dock.heads)
        dpane.set_strip(self.dock.strip_heads)
        self.dock.open_asked.connect(self.open_dock)
        self.dock.heading_shown.connect(lambda _h: self._fill_dock())
        self.dock.goto.connect(self._dock_goto)
        self.dock.file_picked.connect(lambda i: self._dock_file(i, "pick_file"))
        self.dock.file_opened.connect(lambda i: self._dock_file(i, "open_file_row"))
        dpane.set_trail(self.dock.count_head)
        dpane.set_strip_trail(self.dock.count_strip)
        self.dock.show_count()
        self._dock_for = object()         # the tab the dock last showed (none yet)
        self._dock_tab = None             # its widget, when it offers the dock anything
        self._dock_timer = QTimer(self)
        self._dock_timer.setSingleShot(True)
        self._dock_timer.setInterval(DOCK_PAUSE)
        self._dock_timer.timeout.connect(self._fill_dock)
        self.pane_states = P.default_states()
        self._sync_icons()
        self.menuBar().setFixedHeight(max(MENU_H, self.menuBar().sizeHint().height()))
        self.statusBar().setFixedHeight(MENU_H)
        self._restyle()
        self._fit_gaps()

    @staticmethod
    def _area(edge):
        return {"left": Qt.LeftDockWidgetArea, "right": Qt.RightDockWidgetArea,
                "bottom": Qt.BottomDockWidgetArea}.get(edge, Qt.LeftDockWidgetArea)

    @staticmethod
    def _edge(area):
        return {Qt.LeftDockWidgetArea: "left", Qt.RightDockWidgetArea: "right",
                Qt.BottomDockWidgetArea: "bottom", Qt.TopDockWidgetArea: "bottom"}.get(area)

    # ---- the panes ------------------------------------------------------------------
    def restore_view(self):
        """Size and layout as they were left (called once the panes are made)."""
        settings.restore_geometry(self, "window.geometry")
        data = settings.load_bytes(STATE_KEY)
        if data is not None:
            try:
                self.restoreState(data)
            except Exception:
                pass
        raw = settings.load_value(PANES_KEY)
        if isinstance(raw, str):
            try:
                import json
                raw = json.loads(raw)
            except ValueError:
                raw = None
        self.pane_states = P.read_states(raw)
        self.apply_panes()
        self.load_views()                 # View ▸ Saved views (shell/views.py), the one he was on ticked

    def keep_view(self):
        import json
        settings.keep_geometry(self, "window.geometry")
        for pid, pane in self.panes.items():
            # a pane folded or opened only for the tab shown (`_lend_panes`) keeps the size it had
            if not self.pane_states[pid].folded and not pane.folded and pane.isVisible():
                self.pane_states[pid].size = self._pane_size(pane)
        settings.save_bytes(STATE_KEY, self.saveState().data())
        settings.save_value(PANES_KEY, json.dumps(P.kept_states(self.pane_states)))
        self.keep_view_on()

    def showEvent(self, event):
        super().showEvent(event)
        if not getattr(self, "_sized", False):
            # the docks' sizes are only kept once the window is laid out: the first
            # showing puts each unfolded pane at its size
            self._sized = True
            for pid, pane in self.panes.items():
                st = self.pane_states[pid]
                if not st.folded and not st.closed:
                    self._size_pane(pane, st.size)
            # the panels popped out when he quit, popped out again once this window shows
            QTimer.singleShot(0, self.pop_back_kept)
            QTimer.singleShot(0, self._note_sizes)

    def _pane_size(self, pane):
        return pane.height() if pane.edge == "bottom" else pane.width()

    def apply_panes(self):
        """Show every pane as its state says."""
        for pid, pane in self.panes.items():
            st = self.pane_states[pid]
            pane.set_pinned(st.pinned)
            if pane.isFloating() and st.pinned:
                pane.setFloating(False)
            edge = self._edge(self.dockWidgetArea(pane)) or pane.spec.edge
            pane.show_folded(st.folded, edge)
            pane.setVisible(not st.closed and not self._room_hides(pid))
            self.pane_actions[pid].setChecked(not st.closed)
            if not st.folded and not st.closed:
                self._size_pane(pane, st.size)
        self._fit_gaps()
        self._sync_icons()
        lent, self._lent = getattr(self, "_lent", None), None
        if lent is not None:              # a view applied while a tab shows its own panes: lent again
            self._lend_panes(lent)

    def _size_pane(self, pane, size):
        if size and size > 0 and not pane.isFloating():
            self.resizeDocks([pane], [size], Qt.Vertical if pane.edge == "bottom" else Qt.Horizontal)

    def fold_pane(self, pid, folded):
        pane, st = self.panes[pid], self.pane_states[pid]
        if folded and not st.folded and not pane.folded and pane.isVisible():
            st.size = self._pane_size(pane) or st.size
        st.folded = bool(folded)
        pane.show_folded(st.folded)
        self.view_moved()
        if not st.folded:
            self._size_pane(pane, st.size)
        self._fit_gaps()
        self._sync_icons()
        if pid == P.DOCK and not st.folded:
            self._fill_dock()             # SQL Preview is written only while it can be seen
        if pid == P.INSPECTOR and not st.folded:
            self.place_tools(self.current_pid())    # the tool panes are made once it can be seen
        return st.folded

    def close_pane(self, pid):
        """× on a pane (or its row in View unticked): it goes until View or a right click
        on a heading brings it back. The bottom dock is never closed."""
        if not P.BY_ID[pid].closable:
            self.pane_actions[pid].setChecked(True)
            return False
        pane, st = self.panes[pid], self.pane_states[pid]
        if not st.folded and pane.isVisible():
            st.size = self._pane_size(pane) or st.size
        st.closed = True
        pane.hide()
        self.view_moved()
        self.pane_actions[pid].setChecked(False)
        self._fit_gaps()
        self._sync_icons()
        return True

    def bring_back(self, pid):
        """A pane ticked in View or a heading's right click: back at the same edge and size and
        always open, folded when it was closed or not."""
        st = self.pane_states[pid]
        st.closed = False
        st.folded = False
        self.view_moved()
        pane = self.panes[pid]
        pane.show()
        self.pane_actions[pid].setChecked(True)
        pane.show_folded(False)
        self._size_pane(pane, st.size)
        self._fit_gaps()
        self._sync_icons()
        if pid == P.INSPECTOR:
            self.place_tools(self.current_pid())
        return True

    def pin_pane(self, pid, pinned):
        st = self.pane_states[pid]
        st.pinned = bool(pinned)
        self.view_moved()
        pane = self.panes[pid]
        if pinned and pane.isFloating():
            pane.setFloating(False)
        pane.set_pinned(st.pinned)
        self._fit_gaps()
        return st.pinned

    def _pane_moved(self, pid, area):
        edge = self._edge(area)
        self.view_moved()                 # floated too: Qt says so with no area
        if edge:
            self.panes[pid].show_folded(self.pane_states[pid].folded, edge)
        self._fit_gaps()

    def _pane_open(self, pid):
        st = self.pane_states[pid]
        return not st.closed and not st.folded

    def icon_clicked(self, name):
        """An icon bar button, a toggle: its pane showing and unfolded with
        this button's content (the lit one) folds to its strip; folded or closed, it is shown
        open with this content; open with another button's content, it shows this one. Returns
        whether the pane is open afterwards. A button of `ICON_TABS` (Home, Plan) opens its panel's tab in the
        middle and leaves the left pane as it is: whether that tab is shown afterwards."""
        if name in ICON_TABS:
            shown = bool(self.show_panel(ICON_TABS[name])) and self.current_pid() == ICON_TABS[name]
            self._sync_icons()                    # a click on a checkable button toggles it: say what is true
            return shown
        pid = ICON_PANES[name]
        if self._pane_open(pid) and self.left_shows == name:
            self.fold_pane(pid, True)
        else:
            if name != self.left_shows:
                self.left_shows = name
                self._left_shown()
            if self.pane_states[pid].closed:
                self.bring_back(pid)
            elif self.pane_states[pid].folded:
                self.fold_pane(pid, False)
        self._sync_icons()
        return self._pane_open(pid)

    def _front_changed(self, _index):
        """The tab in front changed (not while the window is still being built: no pane states yet)."""
        if getattr(self, "pane_states", None) is not None:
            self._sync_icons()

    def _sync_icons(self):
        """Each icon lit while its content is what its open pane shows; Home and Plan while their tab is the
        one in front (`current_pid`, never a tab popped out). The panels' ids are compared, nothing of a panel imported."""
        self._sync_inspector_button()
        for name, act in getattr(self, "icon_actions", {}).items():
            if name in ICON_TABS:
                act.setChecked(act.isEnabled() and self.current_pid() == ICON_TABS[name])
                continue
            if name not in ICON_PANES:
                continue
            pid = ICON_PANES[name]
            act.setChecked(act.isEnabled() and self.left_shows == name and self._pane_open(pid))

    def panes_menu(self, menu=None):
        """The ticked list of panes, in View and on a right click on any pane's heading:
        the same actions in both."""
        menu = menu if menu is not None else QMenu(self)
        menu.setToolTipsVisible(True)
        for spec in P.PANES:
            menu.addAction(self.pane_actions[spec.id])
        return menu

    def reset_view(self):
        """View ▸ Reset to the default view: every pane at its edge, as it starts."""
        self.pane_states = P.default_states()
        self.left_shows = "Content"
        self._left_shown()
        for spec in P.PANES:
            pane = self.panes[spec.id]
            pane.setFloating(False)
            self.addDockWidget(self._area(spec.edge), pane)
            pane.show_folded(False, spec.edge)
        self.apply_panes()
        self._mark_on(P.DEFAULT_VIEW)     # "Default" in View ▸ Saved views does the same (shell/views.py)
        return True

    # ---- the View and Tools menus ------------------------------------------------------
    def build_view(self, view, theme_mod):
        view.setToolTipsVisible(True)
        view.addSection("Panes")
        self.panes_menu(view)
        view.addSeparator()
        self.build_saved_views(view)      # Saved views ▸ and Save this view as… (step 3, shell/views.py)
        self.reset_view_action = view.addAction(RESET_VIEW)
        self.reset_view_action.setToolTip(RESET_VIEW_TIP)
        self.reset_view_action.triggered.connect(lambda _c=False: self.reset_view())
        view.addSeparator()
        group = QActionGroup(self)
        group.setExclusive(True)
        current = theme_mod.saved()
        self._theme_actions = {}
        for name in theme_mod.THEMES:
            act = view.addAction(theme_mod.LABELS[name])
            act.setCheckable(True)
            act.setChecked(name == current)
            act.triggered.connect(lambda _c=False, n=name: self.set_theme(n))
            group.addAction(act)
            self._theme_actions[name] = act

    def build_tools(self):
        self.tools_menu = self.menuBar().addMenu("&Tools")
        self.tools_menu.setToolTipsVisible(True)
        self.tool_actions = {}
        for pid in TOOL_PANELS:
            spec = next((s for s in self.specs if s.id == pid), None)
            if spec is None:
                continue
            act = self.tools_menu.addAction(spec.title)
            act.setToolTip(spec.blurb or spec.title)
            if pid == ICON_OWNER:                     # on a weenie tab shown its heading, else its tab (step 11)
                act.triggered.connect(lambda _c=False: self.icon_tool())
            elif pid == BATCH_OWNER:                  # a weenie tab's heading, greyed with none shown (step 12)
                act.triggered.connect(lambda _c=False: self.batch_tool())
            elif self._own_tool(spec) is not None:    # its tab of its own, of the panel's own title (step 10)
                act.triggered.connect(lambda _c=False, p=pid, t=spec.title: self.open_tool(p, t))
            self.tool_actions[pid] = act
        act = self.tools_menu.addAction(PROPSEARCH_TOOL)    # the Search pane on By property (step 13)
        act.setToolTip(PROPSEARCH_TIP)
        act.triggered.connect(lambda _c=False: self.property_search())
        self.tool_actions["propsearch"] = act
        if any(s.id == GEN_OWNER for s in self.specs) and any(s.id == OUTLINE_OWNER for s in self.specs):
            act = self.tools_menu.addAction(GEN_TOOL)
            act.setToolTip(GEN_TOOL_TIP)
            act.triggered.connect(lambda _c=False: self.relative_placement())
            self.tool_actions[GEN_OWNER + ":heading"] = act
        lined = False
        for spec in self.specs:           # each panel's tab of its own (`core.panes.TOOL`; piece 4)
            try:
                tools = P.tools_of(spec)
            except ValueError:
                continue
            for part in tools:
                if part is self._own_tool(spec):      # in its panel's row above, not again
                    continue
                if not lined:             # the tabs of their own under a line (step 6, piece 4)
                    self.tools_menu.addSeparator()
                    lined = True
                act = self.tools_menu.addAction(part.title)
                act.setToolTip(TOOL_TIP.format(title=part.title))
                act.triggered.connect(lambda _c=False, o=spec.id, t=part.title: self.open_tool(o, t))
                self.tool_actions[f"{spec.id}:tool:{part.title}"] = act
        for owner, title in self.tool_rows_for_tools():     # each tool pane, after them (step 6, piece 4)
            act = self.tools_menu.addAction(title)
            act.setToolTip(TOOL_ROW_TIP.format(title=title))
            act.triggered.connect(lambda _c=False, o=owner, t=title: self.show_tool_pane(o, t))
            self.tool_actions[f"{owner}:pane:{title}"] = act
        self.tools_menu.aboutToShow.connect(lambda: self._tools_follow())

    def _batch_tab(self, pid=None):
        """The weenie tab shown (or `pid`'s) that can show the Batch maker heading, or None."""
        entry = self.part_tabs.get(self.tabs_open.current() if pid is None else pid)
        w = entry[1] if entry is not None else None
        return w if w is not None and getattr(w, "batch_maker", None) is not None else None

    def _tools_follow(self):
        """Tools' rows as the tab shown has them: Batch maker lit only on a weenie tab (step 12)."""
        act = getattr(self, "tool_actions", {}).get(BATCH_OWNER)
        if act is None:
            return
        on = self._batch_tab() is not None
        act.setEnabled(on)
        act.setToolTip(BATCH_TIP if on else BATCH_NO_TAB_TIP)

    def batch_lent(self):
        """Whether the window has a Batch maker to lend a weenie tab (the Explorer's "Batch maker…")."""
        return self._spec_of(BATCH_OWNER) is not None

    def batch_tool(self, path=None):
        """Tools ▸ Batch maker (on the weenie tab shown), or "Batch maker…" in a weenie's right click (that
        weenie's tab opened or shown): the Batch maker heading on the tab. What it did, in words."""
        if path:
            tid = self.open_item(WEENIE_OWNER, path)
            w = self._batch_tab(tid) if tid is not None else None
        else:
            w = self._batch_tab()
        said = w.batch_show() if w is not None else NO_BATCH_TAB
        self.say(said)
        return said

    @staticmethod
    def _own_tool(spec):
        """A tool panel's tab of its own of the panel's own title (the Appearance editor's, step 10):
        Tools' row for the panel opens it."""
        try:
            return next((p for p in P.tools_of(spec) if p.title == spec.title), None)
        except ValueError:
            return None

    def icon_tool(self):
        """Tools ▸ Icon Editor: on a weenie tab shown, the Icon Editor as a heading of that tab, its
        layers loaded (step 11, piece 1); with none, the Icon Editor's tab of its own, for browsing,
        one at a time: opened, or shown when it is open (piece 2). What it did, in words."""
        pid = self.tabs_open.current()
        entry = self.part_tabs.get(pid)
        w = entry[1] if entry is not None else None
        if w is not None and hasattr(w, "icon_show") and w.icon_maker is not None:
            said = w.icon_show()
            self.say(said)
            return said
        spec = self._spec_of(ICON_OWNER)
        tool = self._own_tool(spec) if spec is not None else None
        if tool is None or self.open_tool(ICON_OWNER, tool.title) is None:
            self.say(NO_ICON_TAB)
            return NO_ICON_TAB
        return ""

    def relative_placement(self):
        """Tools ▸ Relative placement generator: on a generator's weenie tab shown, its heading
        shown; else a new generator from the toolkit's template opened as a tab "New Generator", the
        heading shown at once (the one exception to the New weenie window). What it did, in words."""
        pid = self.tabs_open.current()
        entry = self.part_tabs.get(pid)
        w = entry[1] if entry is not None else None
        if w is not None and hasattr(w, "gen_show") and (w.gen is not None or w.weenie is None or w.gen_check()):
            said = w.gen_show()
            self.say(said)
            return said
        before = self._line.text() if hasattr(self, "_line") else ""
        tid = self.open_item(OUTLINE_OWNER, "", fresh=True)
        if tid is None:
            now = self._line.text() if hasattr(self, "_line") else ""
            return now if now and now != before else GEN_NOT_MADE
        w = self.part_tabs[tid][1]
        said = w.gen_show() if hasattr(w, "gen_show") else ""
        if said:
            self.say(said)
        return said

    # ---- the Project picker -----------------------------------------------------------
    def _picker_changed(self, _what):
        self.fill_picker()
        if hasattr(self, "tab_bar"):
            # its ranges, or the picked project, changed: read once every tab has heard it, so
            # the line shown is the tab's after the change
            if not hasattr(self, "_source_timer"):
                self._source_timer = QTimer(self)
                self._source_timer.setSingleShot(True)
                self._source_timer.timeout.connect(lambda: self._show_source(self.current_pid()))
            self._source_timer.start(0)

    def fill_picker(self):
        projects = self.services.get("projects")
        if self.project_picker is None or projects is None:
            return
        m = self.project_picker.menu()
        m.clear()
        group = QActionGroup(m)
        group.setExclusive(True)
        current = projects.current()
        self.picker_actions = {}
        for p in projects.registry.projects:
            act = m.addAction(p.name.replace("&", "&&"))
            act.setCheckable(True)
            act.setChecked(p.name == current)
            act.setToolTip(f"Every tab saves new things into {p.name}: its folders and its ranges")
            act.triggered.connect(lambda _c=False, n=p.name: projects.set_current(n))
            group.addAction(act)
            self.picker_actions[p.name] = act
        if self.picker_actions:
            m.addSeparator()
        none = m.addAction(NO_PROJECT)
        none.setCheckable(True)
        none.setChecked(current is None)
        none.setToolTip("No tab saves into a project: each asks where")
        none.triggered.connect(lambda _c=False: projects.set_current(None))
        group.addAction(none)
        self.picker_actions[None] = none
        self.project_picker.setText("Project: " + (current.replace("&", "&&") if current else NO_PROJECT))

    # ---- the tabs ---------------------------------------------------------------------
    def _tab_close(self, pid):
        """A tab's ×: a plain glyph in the text colour, no box, closing that tab as `close_tab` does."""
        b = QToolButton(self.tab_bar)     # the bar's own: kept while its tab is
        b.setText("×")
        b.setToolTip(CLOSE_TAB_TIP)
        b.setCursor(Qt.ArrowCursor)
        glyph_font(b, ICON_GLYPH)
        b.setMinimumSize(ICON_HIT, ICON_HIT)
        b.setStyleSheet(button_sheet("plain"))
        b.clicked.connect(lambda _c=False: self.close_tab(pid))
        return b

    def _tab_index(self, pid):
        return next((i for i in range(self.tab_bar.count()) if self.tab_bar.tabData(i) == pid), -1)

    def tab_title(self, pid):
        """A tab's title: its panel's, or what a tab of one thing says it holds."""
        if pid in self.part_tabs:
            w = self.part_tabs[pid][1]
            try:
                return w.tab_title()
            except Exception:
                return pid
        return next((s.title for s in self.specs if s.id == pid), pid)

    def tab_wcid(self, pid):
        """The WCID of the thing a tab works on (its panel's `tab_wcid`, the starting or top-level one
        of a tab on several files), or None: a tab of a landblock, a recipe or a quest row has none."""
        fn = getattr(self.part_tabs[pid][1], "tab_wcid", None) if pid in self.part_tabs else None
        try:
            got = fn() if fn is not None else None
            return int(got) if got else None
        except Exception:   # noqa: BLE001 - a tab that cannot say: shown without it
            return None

    def tab_label(self, pid):
        """What the tab bar and the middle heading say for a tab: its title, and its WCID after it
        unless the title already holds it (a weenie's does)."""
        title = self.tab_title(pid)
        wcid = self.tab_wcid(pid)
        if not wcid or re.search(rf"(?<!\d){wcid}(?!\d)", title):
            return title
        return TAB_WCID.format(title=title, wcid=wcid)

    def show_tab(self, pid, visit=True):
        """Show the built panel's tab, opening it if it is not open. A panel popped out
        is not shown here: its own window comes to the front, and the tab shown stays."""
        if pid in self.popped:
            return self._front(pid)
        if pid != self.current_pid():
            self._line_left(pid)
        title = self.tab_label(pid)
        if self.tabs_open.open(pid):
            self.tab_bar.blockSignals(True)
            i = self.tab_bar.addTab(title)
            self.tab_bar.setTabData(i, pid)
            self.tab_bar.setTabButton(i, QTabBar.RightSide, self._tab_close(pid))
            self.tab_bar.blockSignals(False)
        if visit:
            self.tabs_open.visit(pid)
        self.tabs_open.shown(pid)
        self.tab_bar.blockSignals(True)
        self.tab_bar.setCurrentIndex(self._tab_index(pid))
        self.tab_bar.blockSignals(False)
        self.stack.setCurrentIndex(self._pages[pid])
        self.middle_title.setText(title)
        self.middle_pop.setEnabled(pid != NEW_TAB)
        self.middle_pop.setToolTip(NEW_TAB_NO_POP if pid == NEW_TAB else POP_OUT_TIP)
        self.middle_heading.show()
        self._show_side(pid)
        self._give_room(pid)
        self._nav()
        self.fill_file()

    def _nav(self):
        self.back_button.setEnabled(self.tabs_open.can_back())
        self.forward_button.setEnabled(self.tabs_open.can_forward())

    def _tab_clicked(self, index):
        """A click on a popped-out panel's tab, even the one current in the bar."""
        pid = self.tab_bar.tabData(index) if index >= 0 else None
        if pid in self.popped:
            self._front(pid)

    def _tab_picked(self, index):
        pid = self.tab_bar.tabData(index) if index >= 0 else None
        if pid is not None and pid != self.current_pid():
            self.open_panel(pid)

    def go_back(self):
        pid = self.tabs_open.back()
        if pid is not None:
            self.show_tab(pid, visit=False)
        return pid

    def go_forward(self):
        pid = self.tabs_open.forward()
        if pid is not None:
            self.show_tab(pid, visit=False)
        return pid

    def tab_ids(self):
        """The open tabs' panel ids, left to right, for a test."""
        return [self.tab_bar.tabData(i) for i in range(self.tab_bar.count())]

    def tab_pending(self, pid):
        """The unsaved work of this panel's tab: [(title, [what], save_all, discard)]."""
        unsaved = self.services.get("unsaved")
        marks = self._unsaved_marks.get(pid)
        if unsaved is None or not marks:
            return []
        return unsaved.pending(within=marks)

    def _settle_tab(self, pid, title, not_saved):
        """The tab's own question about its unsaved work (Save, Discard, Cancel, "B"), when
        it holds any: whether it may go on - nothing waiting, discarded, or saved whole."""
        waiting = self.tab_pending(pid)
        if not waiting:
            return True
        unsaved = self.services["unsaved"]
        self.asking_tab = True            # the question says Save, Discard, Cancel: one panel
        try:
            choice = self.ask_unsaved(unsaved.said(waiting))
        finally:
            self.asking_tab = False
        if choice == "discard":
            unsaved.discard_all(waiting)
            return True
        if choice == "save":
            failed = unsaved.save_all(waiting)
            if failed:
                self.tell(title, not_saved + "\n".join(failed))
                return False
            return True
        return False

    def close_tab(self, pid):
        """× on a tab (or over the middle): asked first when its panel holds unsaved work,
        with the question's one-panel words (Save, Discard, Cancel, "B"). The tab
        shown closed, the tab shown last is shown. Whether it closed."""
        if pid is None or pid not in self.tabs_open.ids:
            return False
        if not self._settle_tab(pid, TAB_NOT_CLOSED, "Not everything was saved, so the tab stays open:\n\n"):
            return False
        shown = pid == self.current_pid()
        if pid in self.popped:            # its window closes; the panel goes back to close as a tab
            shown = self.put_back(pid, show=False) and self.stack.currentIndex() == self._pages[pid]
        self.tabs_open.close(pid)
        waited = pid == self._made_tab                     # the NPC a quest waits on, closed unsaved
        if waited:
            self._made_tab = None
        self.tab_bar.blockSignals(True)
        self.tab_bar.removeTab(self._tab_index(pid))
        self.tab_bar.blockSignals(False)
        if pid in self.part_tabs:
            self._let_go_part(pid)
        if shown:
            nxt = self.tabs_open.last_shown(skip=self.popped)     # the tab shown last, not its neighbour
            if nxt is not None:
                self.show_tab(nxt)
            else:
                self.stack.setCurrentWidget(self.empty_page)
                self.middle_heading.hide()
                self.side_stack.setCurrentWidget(self.side_empty)
                self._give_room(None)
                self._nav()
                self.fill_file()
        else:
            self._nav()
        h = self.services.get("handoff")
        if waited and h is not None and h.made_waiting():     # told to the quest that asked, which says so
            h.send_made({"cancelled": True, "closed": True})
        return True

    # ---- the top bar's Save, Modified and Source, and the tabs' dots -------------------
    def save_shown(self):
        """The top bar's Save: what Ctrl+S does for the panel shown."""
        return self.run_key("save")

    def show_frame(self):
        """The top bar as the panel shown has it now, and each tab's dot; the Library's preview tab kept once it
        is more than a look (`shell/framepreview.py`)."""
        self._settle_preview()
        pid = self.show_bar()
        fm = self.services.get("filemenu")
        for i in range(self.tab_bar.count()):
            tp = self.tab_bar.tabData(i)
            self._tab_words(i, tp, self.tab_label(tp) + (DOT if self.tab_pending(tp) else ""))
        if pid in self.part_tabs:
            self.middle_title.setText(self.tab_label(pid))
        self._show_source(pid)
        if pid != self._dock_for:
            self._follow_dock(pid)

    def _show_source(self, pid):
        """The top bar's Source for the tab shown: its words and the "i" for a project's other
        ranges, in a place as wide as the picked project's own line needs, a longer line cut
        at the right to fit (`SourceBar`)."""
        fm = self.services.get("filemenu")
        projects = self.services.get("projects")
        line = fm.source_line(pid) if fm is not None and pid else F.SourceLine("", [])
        cur = projects.current_project() if projects is not None and hasattr(projects, "current_project") else None
        own = F.project_source(cur) if cur is not None else None
        text = f"{SOURCE} {line.words}" if line.words else ""
        bar = self.source_bar
        bar.show_line(text, line.others,
                      bar.need(f"{SOURCE} {own.words}", bool(own.others)) if own is not None else 0,
                      theme.frame_colours()["text"])
        self._source_action.setVisible(bool(text) or bar.floor > 0)
