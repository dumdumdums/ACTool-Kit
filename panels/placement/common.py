"""The Landblock editor's words, sizes and colours, and the small widgets and helpers
every part of it shares (`view.py`'s docstring says how the editor works).

Split out of `view.py` with no change: what more
than one of the editor's modules reads lives here, so each of them imports it from one
place.
"""
import os

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QAction, QColor, QKeySequence, QPainter
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QSizePolicy, QStyle, QStyleOptionComboBox,
                               QToolButton, QVBoxLayout, QWidget)

from core import placeedit, placement, placephysics
from core.fileact import FileRow
from core.roomy import narrow

from .floatview import BOTTOM_LEFT, BOTTOM_RIGHT, TOP_LEFT, TOP_RIGHT


K = "panel.placement."
snap = placeedit.snap
LOOKING, INSTANCES, GENERATOR = None, placeedit.INSTANCES, placeedit.GENERATOR
MODES = ((LOOKING, "Just looking (locked)"), (INSTANCES, "Editing: things placed on the landblock"),
         (GENERATOR, "Editing: one generator's spawns"))


def edit_words(mode, generator=None):
    """What the Edit button says is edited, in words for someone who has never seen
    ACE's SQL: the landblock's
    instances, one generator's spawns (its number once it is chosen), or nothing."""
    if mode is LOOKING:
        return "Just looking: nothing can be changed"
    if mode is INSTANCES:
        return MODES[1][1]
    return f"Editing: generator {generator}'s spawns" if generator is not None \
        else "Editing: a generator's spawns"

EDITING_FIRST = 1                      # the mode a page starts in: the landblock's instances
SELECT, PLACE, ROTATE = "select", "place", "rotate"
NAMES_SHOWN = 2000                     # rows the weenie list shows for one search
ROW = QSize(120, 20)
TEMPLATES_TAB = "Generator Placement Templates"       # his name for them
# beside Place with nothing chosen: no longer a button; a weenie is chosen in the Weenies sections of the left column
NO_WEENIE = "No weenie chosen to place"
NEW_GENERATOR_PROMPT = "generator.new"  # core/prompts.py: before a new generator's file is written
EDIT_TOOLS = "Edit tools"              # the floating window of the editing tools
EDIT_CORNERS = (TOP_LEFT, BOTTOM_LEFT, TOP_RIGHT, BOTTOM_RIGHT)
BASE_TAB, PROJECT_TAB, TEMPLATE_TAB = "Base ACE weenies", "Project weenies", "Template weenies"
NO_PROJECT_WEENIES = "Pick a project in the Project menu to list its weenies here."
GEN_HEADER = "How a weenie is placed"   # the box at the top of the Weenies tab
# the ways a weenie placed can be made, in the "As" drop-down, each with its one line of
# meaning
WAY_INSTANCE, WAY_LINK, WAY_SCATTER, WAY_EXACT, WAY_RELATIVE = (
    "instance", "linkable", "scatter", "exact", "relative")
WAYS = ((WAY_INSTANCE, "A landblock instance",
         "One thing, always there, exactly where you click."),
        (WAY_LINK, "A linkable generator",
         "A generator standing on the landblock; each thing you place is linked to it and "
         "comes back after it dies. Or a door, a switch or a pressure plate placed here: each "
         "thing you place is linked under it, and its Activate works it."),
        (WAY_SCATTER, "A scatter generator",
         "Things appear somewhere inside an area, a different place each time."),
        (WAY_EXACT, "An exact placement generator",
         "A generator whose things appear at the exact spots you click."),
        (WAY_RELATIVE, "A relative placement generator",
         "A generator whose things stand in a shape around it, wherever it is put."))
# ways whose generator is chosen in the list under "As"; the scatter way has its button and the map instead
WAY_LISTED = (WAY_LINK, WAY_EXACT, WAY_RELATIVE)
WAY_ROWS = (WAY_SCATTER, WAY_EXACT, WAY_RELATIVE)      # ways that build one generator's rows
RADIUS_TIP = ("The generator's GeneratorRadius: each scattered thing appears at a random spot "
              "up to this far east or west and north or south of the generator - the yellow "
              "square on the map. File \u25b8 Save generator writes it into the generator's weenie file.")
NO_RADIUS = "Choose the generator first: the radius is the generator's own"
NEW_ONE = "A new one\u2026"           # the linkable way's last row: stand one, then link what is placed
NEW_GENERATOR = "New Generator"       # the exact and relative ways' last row
CHOOSE_ONE, CHOOSE_ROW = "Choose one\u2026", "choose"   # its first row while none is chosen
CHOOSE_GENERATOR = ("Choose the generator under \"How a weenie is placed\" first: one "
                    "listed, or \"A new one\u2026\"")
# the scatter way's own
DROP_SCATTER = "Drop in a scatter generator"
DROP_SCATTER_TIP = ("Make a new scatter generator: name it, then click the map where it stands. "
                    "To work on one already on the landblock, click it on the map")
SCATTER_FIRST = ("Drop in a scatter generator first (the button under \"How a weenie is placed\"), "
                 "or click one on the map")
SCATTER_NO_COUNTS = ("Its weenie file is not known or does not read whole, so its own counts (At most "
                     "alive, Makes as it starts) cannot be read or written here.")
STAND_FIRST = "Stand the generator first: the next click on the map stands it, and places no weenie"
STEP_DONE = "  (done)"
# the Row settings tab: (the row's column, what it is called there)
ROW_FIELDS = (("probability", "Chance (-1: always made)"), ("init_Create", "How many each time"),
              ("max_Create", "Most alive at once"), ("delay", "Seconds before made again"),
              ("when_Create", "Made again when it is"))
ADD_INSTANCES = "Landblock instances (no generator)"  # the generator list's one row under the instance way
BACK_TO_INSTANCES = "Back to placing landblock instances"
GEN_SAVE_ELSEWHERE = ("File \u25b8 Save landblock and Save landblock as\u2026 write the landblock. A generator is "
                      "saved with File \u25b8 Save generator, there while one is built in \"How a weenie is "
                      "placed\" over the weenie list on the right")
LEGEND_ROWS, LEGEND_EM, LEGEND_LEAST = 8, 56, 120    # the floating legend: rows shown, its widest in digit widths
                                   # of its own font (45 cut a linkable generator's name and its count,
                                   #), its least in pixels
LEGEND_COUNT_ROLE = Qt.UserRole + 1  # a Legend row's count: its name is cut, never the count
LEGEND_ICON = 16                   # a Legend row's wire mesh icon: a square this many pixels
LEGEND_SHARE = 0.45                # ... and at most this part of the map's width
LEGEND_SLACK = 12                  # pixels a legend row needs beside its tick and its words
LEGEND_NAME_EM = 6                 # the Legend is never so narrow that a row's name has less than this many digit
                                   # widths beside its WCID and count
                                   # was a Linux figure and cut his words on Windows), cut short past it; least
LAND_CAPTION = "open land"         # written in the open land's square on the map
LAND_TIP = ("Open land: this landblock's own ground, 192 m across - hills, water, roads, "
            "and the trees, rocks and buildings on it. A dungeon landblock has this ground "
            "as well; its floors are drawn over it.")
LAND_ROW = "land"                  # the Legend's row for it: its data, in place of a WCID
LAND_ROW_TEXT = "Open land"        # ... and the View window's tick: one state (`_open_land_changed`)
LAND_BOX_TIP = ("Draw this landblock's open land - its ground, water, roads and trees - under a "
                "dungeon's floor plan. Off, Fit frames the floor plan alone. A landblock with no "
                "dungeon shows its ground whatever this says.")
LAND_NOTE = "{n:,} thing{s} {are} on this landblock's open land: tick Open land in the map's View"
CAPTION_EM = 19                    # a generator's name beside its square, cut past this many digit widths of the map's font
CAPTION_MOST = 60                  # captions drawn at once, the largest squares first
CAPTION_PAD = 3                    # pixels round a caption's words
TITLE_EM = 24                      # the picked thing's title over it, cut past this many digit widths
TITLE_GAP = 4                      # pixels between the title and the thing's top (or its ring)
TITLE_PLATE = QColor(16, 20, 26, 220)   # behind the title: the map's own dark
TITLE_INK = QColor(236, 240, 244)       # the title's words
PICK_PIXELS = 10
LINKED_LISTED = 30                 # a linkable generator's text lists this many of its linked things
TURN_STEP = 5.0                    # degrees a wheel notch turns, with Shift
EVERY_LEVEL = "Every level"
SCATTER_FILL = 12                        # the Scatter box's fill, of 255
LINK_COLOUR = QColor(120, 210, 255)     # the dashed line from a linkable generator to a thing it makes
PUT, RAISE = "put", "raise"
NOT_BUILT = "Pick one of the things being built"
MADE_HERE = ("The server makes it here (a thing that does not fit is moved up to 4 m to find room)."
             )     # the check ran, and found nothing to say; the 4 m is FindPlacementPos's ring search (ACEmulator/ACE @ aadedb3, Physics/Transition.cs:336-424)
NOT_CHECKED_SAID = "Not checked: {why}."     # the check cannot run for it: the status line ends so
CHANGED_MARK = " \u00b7 changed, not saved"  # the header, from the first unsaved change
NO_NAME = "(no name)"                         # a Legend row whose weenie has no name
BASE_SOURCE = "Base ACE"                      # where a weenie's file was found: base ACE's
HEIGHT_LIMIT = 5000.0                   # the Height box's range, metres either way
HEIGHT_TIP = ("The picked thing's height, z in metres, as written in its row: type a "
              "number and press Enter, or step it by %g m (one Undo for each change). "
              "It moves the thing up or down where it stands, keeping its cell, and the "
              "server's check runs again." % placephysics.LIFT)
PUT_TIP = "Move it to where the server's check says it will stand (one Undo)"
RAISE_TIP = "Raise it to where the server's check says it would be made (one Undo)"
COPY_LOC = "Copy /loc"            # the line /teleloc reads, on the clipboard
PUT_LABEL = "Put it where the server will"
RAISE_LABEL = f"Raise it {placephysics.LIFT:g} m"
NO_ROOM_COLOUR = QColor(255, 150, 30)   # the cross on a thing the server cannot make there
# the ring on a thing closer than "Flag closer than" to another: magenta and dotted, so it is
# never taken for a hot spot's red reach (a tester's note 9: "flag closer than ring needs a
# seperate color than hotspot rings"); no other mark on the map is magenta
CLOSE_EDGE = QColor(255, 80, 230)
CLOSE_RING = "with a magenta dotted ring"     # the words for it, in the box's tooltips
CLOSE_WORDS = "Ring two things " + CLOSE_RING
REACH_EDGE = QColor(235, 55, 55)        # a hot spot's reach: a red edge
REACH_FILL = QColor(235, 55, 55, 46)    # ... over a red wash this transparent, of 255
PLATE_ROW = "platereach"                # ... and the same for every pressure plate's
HEAR_ROW = "hearing"                    # ... and for every signal-hearing circle
HEAR_EDGE = QColor(60, 190, 225)        # a weenie's signal-hearing circle: a cyan edge, dashed
HEAR_FILL = QColor(60, 190, 225, 34)    # ... over a wash this transparent, of 255
HEAR_TIP = ("The cyan dashed circles: round each weenie on this landblock that hears local signals "
            "(HearLocalSignals not 0), as far as a signal reaches it - its HearLocalSignalsRadius "
            "(0 when not set) from its edge, so its radius plus its own body's. The sender's own "
            "body adds more and is not drawn. A signal is heard only on the landblock it is sent "
            "on, so a circle stops at this landblock's edge. A drawing only: nothing is saved or "
            "checked by it.")
FIRE_COLOUR = QColor(255, 220, 90)      # a trap's line of fire and its caster
FIRE_ROW = "fireline"                   # the Legend's tick for every trap's line of fire
OFTEN_ROW = "fireoften"                 # ... and for the words of how often it fires
FIRE_TEXT, OFTEN_TEXT = "Line of fire", "How often it fires"
FIRE_TIP = ("The yellow arrows: each trap of the Traps tab's line of fire, along its facing and ending at the first "
            "wall (walls stop a shot). Where no wall is in the way it runs to the landblock's edge. A drawing only: "
            "nothing is saved by it.")
OFTEN_TIP = ("The words beside each trap standing from the Traps tab: how often a hidden caster fires, from the delays "
             "set there. A drawing only: nothing is saved by it.")
REACH_ROW = "reach"                     # the Legend's tick for every hot spot's circle: its data, in place of a WCID
REACH_TIP = ("The red circles: round each hot spot and pressure plate on this landblock, as far as "
             "it touches a player - its Setup's own touch shape, read from your portal dat (or, for "
             "a hot spot, the toolkit's library when no dat has it), and its scale as the server "
             "applies it. A player is touched when his body meets it, so a little further out. A "
             "hot spot never touches a player in the next landblock, so its circle stops at this "
             "landblock's edge. A "
             "drawing only: nothing is saved or checked by it.")
PAST_ROW = "past"                       # the Legend's tick for the cells past the landblock's count
PAST_ROW_TEXT = "Cells past the count"  # ... its words, the number of them after
PAST_EDGE = QColor(225, 160, 70)        # their outline, dashed
PAST_FILL = QColor(225, 160, 70, 40)    # ... over a wash this faint, of 255
PAST_TIP = ("Cells your cell dat holds for this landblock past the number its own header counts. "
            "The landblock's list of cells stops at that number, and the server's choice of the "
            "room a thing stands in looks only there, so they are hidden: on 0x0007 they lie over "
            "the counted rooms like a second dungeon. A thing written with one of their numbers is "
            "still made there, and the Checks tab says so. Tick to draw them faded, with a dashed "
            "outline, in case they are wanted.")
ROAD_COLOUR = QColor(132, 110, 76)      # a road on open land
BUILDING_COLOUR = QColor(236, 214, 168)  # a building's outline on open land
SCENERY_COLOUR = QColor(30, 44, 24)      # a tree or rock on open land
OPEN_LAND = "Open land: {trees}; a thing near the landblock's edge not checked"
INDOORS_NOTE = "The server makes it inside a building, in its room 0x{cell:08X}."


def open_land_said(land):
    """The status line's words for open land: its trees and rocks counted, or that they
    could not be worked out (core/placescenery.py), and the landblock's edge."""
    if land.scenery_why:
        trees = "its trees and rocks could not be worked out, so a thing among them is not checked"
    else:
        n = len(land.scenery)
        trees = ("no trees or rocks" if not n else "1 tree or rock" if n == 1
                 else f"{n:,} trees and rocks")
    return OPEN_LAND.format(trees=trees)
SAVE_TIP = ("Write the whole landblock - Base ACE's rows as edited here and yours - into the "
            "current project's landblocks folder, named as ACE names it (0155.sql), or over "
            "the project's own file for it. With no current project, asks which project first.")
SAVE_AS_TIP = "Write what is built to a file you choose (a landblock's file is named 0155.sql)"
NOT_WRITTEN = "Nothing is written until File \u25b8 Save landblock, Save landblock as\u2026 or Show SQL"
NEW_ROW = "new"          # "How a weenie is placed"'s last row under the exact and relative ways
LINK_ALL = "Show all of Base ACE's"      # the linkable picker's tick: the whole list, not the short one
LINK_LABEL, LINK_NEW = "A linkable generator…", "newlink"   # the linkable way's "A new one…": stand one, then link what is placed
UNLINK, LINK_IT = "Unlink from its generator", "Link to the linkable generator chosen"
# a door, a switch or a pressure plate placed here as a link's parent: the same gesture and words, the kind named in place of "generator"
UNLINK_FROM, LINK_TO = "Unlink from its {kind}", "Link to the {kind} chosen"
LINK_HERE = "Link what is placed to this one"   # the map's right click on a thing: choose it as the parent
LINK_ROW = "link:"                     # a generator list row's data: LINK_ROW and the generator instance's GUID
# File's rows: Ctrl+S, the window's own key, is Save landblock on the Landblock page
SAVE_LANDBLOCK, SAVE_LANDBLOCK_AS = "Save landblock", "Save landblock as\u2026"
SAVE_GENERATOR, SAVE_GENERATOR_AS = "Save generator", "Save generator as\u2026"
# Make project copy: the words every other kind uses, on the View box's header
# and in the Library's right click; one writer, Save landblock's
MAKE_COPY = "Make project copy"
MAKE_COPY_TIP = ("Write this landblock into project {name}'s landblocks folder as {file}, the landblock's own number "
                 "(File \u25b8 Save landblock's writer); a file the project already has for it is asked about first")
MAKE_COPY_NO_PROJECT = "Pick a project in the Project menu first: a project copy is written into its landblocks folder"
INCLUDE_BASE, SAVE_ANYWAY = "include", "anyway"  # what is done with base ACE's left-out rows
SAVE_ALL, ONLY_OWN = "all", "own"   # Save of a new file holding Base ACE's rows: all of them, or the project's alone
SAVE_ALL_WORDS, ONLY_OWN_WORDS = "Save all", "Only the project's own"
OPEN_FILE_LABEL = "Open a landblock file…"
LOOK_BASE, BACK_TO = "Base ACE's original", "Back to {}'s version"



class RowCheck:
    """One generator row of a generator instance placed on the landblock, as the check
    sees it (`_generator_rows`): its check keys, one a copy (`copies`: how many the
    generator makes, None when that is left to chance); `quiet` for a row the Checks
    list says nothing of (Scatter, in the generator's inventory, a placeholder)."""
    __slots__ = ("guid", "gen_wcid", "idx", "row", "keys", "copies", "quiet")

    def __init__(self, guid, gen_wcid, idx, row):
        self.guid, self.gen_wcid, self.idx, self.row = guid, gen_wcid, idx, row
        self.keys, self.copies, self.quiet = [], None, False

class AgainCheck:
    """A Scripted fight's start made by a placed generator's row, its checker made
    again (`_start_again`): the placed generator's GUID and WCID, the start's WCID,
    the check's key, and whether the checker is made `above` the start (`up` m) or
    at it."""
    __slots__ = ("guid", "gen_wcid", "start_wcid", "key", "above", "up")

    def __init__(self, guid, gen_wcid, start_wcid, key, above, up):
        self.guid, self.gen_wcid, self.start_wcid, self.key = guid, gen_wcid, start_wcid, key
        self.above, self.up = above, up


def colour_for(wcid):
    """A colour of its own for each WCID, the same every time."""
    hue = ((wcid or 0) * 0.618033988749895) % 1.0
    return QColor.fromHsvF(hue, 0.65, 0.95)


CENTRE_LEAST = 120      # pixels: the least width of the map and its tool rows
KNOB_REACH = 34         # pixels from a thing picked to its turning handle
KNOB_RADIUS = 5
WIRE_MIN_PIXELS = 16    # a thing smaller than this on screen is drawn as its outline
WIRE_BUDGET = 30000     # more segments than this on screen: outlines for every thing


def em(fm, n):
    """`n` digit widths of a font: a limit that follows this platform's own words, where a
    pixel figure chosen on Linux cut his on Windows, whose words come out half as wide again."""
    return n * fm.horizontalAdvance("0")


def thing_frame(rotation, scale):
    """How a thing maps its Setup's own x, y onto the map: (a, b, c, d), where a
    point (u, v) lands at origin + (a u + c v, b u + d v) - its rotation's effect on
    the object's x and y axes, seen from above, times its scale. The outline's
    corners are placed with the same rotation (`placement.rotate`)."""
    ex = placement.rotate(rotation, (scale, 0.0, 0.0))
    ey = placement.rotate(rotation, (0.0, scale, 0.0))
    return (ex[0], ex[1], ey[0], ey[1])
PICKER_SHOWN = 12       # rows the weenie picker by Place shows
PLACE_LABEL_WIDTH = 110  # pixels: the weenie to place, on the row, cut short past this
PLACE_LABEL_LEAST = 60   # pixels: and as little as this where the row has no more room


# the Landblock page's keys, each shown beside its menu item (`keyed`)
DELETE_KEYS, UNDO_KEYS, REDO_KEYS = QKeySequence.Delete, QKeySequence.Undo, QKeySequence.Redo
DUP_KEYS, ROTATE_KEYS = "Ctrl+D", "Ctrl+R"
RENAME = "Rename\u2026"                # Edit ▸ Rename…, once the list's "Name it…"
SELECT_KEYS, FIT_KEYS, UP_KEYS, DOWN_KEYS = "Esc", "Ctrl+0", "PgUp", "PgDown"


def keyed(text, keys):
    """A menu item's words with its keys beside them, as this platform writes them."""
    seq = QKeySequence(keys)
    return f"{text}\t{seq.toString(QKeySequence.NativeText)}" if not seq.isEmpty() else text


class HoldsCombo(QComboBox):
    """A drop-down cut short like `narrow` - the list itself as wide as ever - but never
    shorter than it takes to show `holds` whole, by the font's own measure and the
    style's own frame and arrow."""

    def __init__(self, holds, letters=8):
        super().__init__()
        narrow(self, letters)
        self._holds = holds

    def holding(self):
        """The width this box needs to show its `holds`."""
        opt = QStyleOptionComboBox()
        self.initStyleOption(opt)
        fm = self.fontMetrics()
        return self.style().sizeFromContents(
            QStyle.CT_ComboBox, opt, QSize(fm.horizontalAdvance(self._holds), fm.height()),
            self).width()

    def sizeHint(self):
        h = super().sizeHint()
        return QSize(max(h.width(), self.holding()), h.height())

    def minimumSizeHint(self):
        h = super().minimumSizeHint()
        return QSize(max(h.width(), self.holding()), h.height())


class CutButton(QToolButton):
    """A button whose words are cut short ("…") to the room it is given, at most
    `widest` pixels and as little as `least`, the whole words kept (`whole`) for
    its tooltip. On the row over the map it gives way rather than wrapping
    (`Flow.add_shrinking`): on Windows the same row's words are about twice
    as wide as here, and a weenie's name at its full 110 pixels, with a "…"
    button of its own beside it, put the row on two lines at 1,100 wide."""

    def __init__(self, text, widest, least, tail="", widest_em=None):
        super().__init__()
        self._whole, self._widest, self._least, self._tail = "", widest, least, tail
        self._em = widest_em        # when given, the cap is this many digit widths of the font, not `widest` pixels
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.set_whole(text)

    def whole(self):
        return self._whole

    def set_widest(self, widest):
        """Ask for at most `widest` pixels (a landblock tab's weenie to place has its row to itself)."""
        self._widest, self._em = widest, None
        self._cut()
        self.updateGeometry()

    def set_whole(self, text):
        self._whole = text
        self._cut()
        self.updateGeometry()

    def _pad(self):
        """What the button adds around its words, on this platform's style."""
        return max(0, super().sizeHint().width()
                   - self.fontMetrics().horizontalAdvance(self.text()))

    def widest(self):
        """The widest this button asks to be: its pixels, or its digit widths of this
        platform's own font plus what its style adds round the words."""
        if self._em is None:
            return self._widest
        return self._em * self.fontMetrics().horizontalAdvance("0") + self._pad()

    def sizeHint(self):
        return QSize(min(self._pad() + self.fontMetrics().horizontalAdvance(self._whole + self._tail),
                         self.widest()), super().sizeHint().height())

    def minimumSizeHint(self):
        return QSize(self._least, super().minimumSizeHint().height())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._cut()

    def _cut(self):
        fm = self.fontMetrics()
        room = min(self.width(), self.widest()) - self._pad()
        if fm.horizontalAdvance(self._whole + self._tail) <= room:
            shown = self._whole + self._tail
        else:
            shown = fm.elidedText(self._whole, Qt.ElideRight,
                                  max(room - fm.horizontalAdvance(self._tail), 1)) + self._tail
        if shown != self.text():
            self.setText(shown)


def native(path):
    """A path as this platform spells it. Qt hands back forward slashes on Windows - a
    file dropped from Explorer, and every file dialog - where a folder walk and
    os.path.join give backslashes, so one file was two spellings: the rows of a file
    dropped on the map kept "C:/.../0155.sql", unlike the same file read any other
    way. Every path taken from Qt goes through here."""
    return os.path.normpath(path) if path else path


def drop_button(text, menu, tip):
    """A drop-down on a row of controls: its words and "\u25be", its menu at a click,
    the menu's items showing their tooltips. Both pages' rows use it."""
    b = QToolButton()
    b.setText(text + " \u25be")
    b.setPopupMode(QToolButton.InstantPopup)
    b.setMenu(menu)
    b.setToolTip(tip)
    menu.setToolTipsVisible(True)
    return b


def action_button(text, item, keys):
    """A small button in the floating view choices that does what a menu item does:
    its words short, the item's tooltip and key in its own."""
    b = QToolButton()
    b.setText(text)
    seq = QKeySequence(keys).toString(QKeySequence.NativeText)
    b.setToolTip(f"{item.toolTip()} ({seq})" if seq else item.toolTip())
    b.clicked.connect(lambda *_a: item.trigger())
    return b


def show_with_parent(w, shown):
    """Show or hide a button that follows a menu item. A widget with no parent yet is
    not made visible: that opens it as a window of its own, a small one on screen for a
    moment (on Windows, where it is seen) until it is put into its row. Shown, it
    comes with its parent; it is only ever hidden here."""
    if shown and w.parentWidget() is None:
        return
    w.setVisible(shown)


def edit_row(parent, words, item, slot):
    """A row of Edit that runs `slot`, as the item and the page's key did: lit,
    greyed and hidden with the item, its tooltip - which says why when greyed - the item's."""
    row = FileRow(words, parent, slot)

    def follow():
        row.setEnabled(item.isEnabled())
        row.setToolTip(item.toolTip())
        row.setVisible(item.isVisible())
    item.changed.connect(follow)
    follow()
    return row


def page_button(text, item):
    """A button always on the page that does what a menu item does (Save and Save
    as…, his "not buried in a drop down"): its words short, enabled and with the
    item's tooltip - which says why, when it is greyed - whenever the item's change."""
    b = QToolButton()
    b.setText(text)

    def follow():
        b.setEnabled(item.isEnabled())
        b.setToolTip(item.toolTip())
        show_with_parent(b, item.isVisible())
    item.changed.connect(follow)
    follow()
    b.clicked.connect(lambda *_a: item.trigger())
    return b


def tool_toggle(text, item):
    """A button always on the row for a tool that is on or off (Move, Place: his "a
    simple way to swap back and forth"): down while the item is ticked, and a click
    does what choosing the item does. `follow()` is called by whoever ticks the item
    with its signals blocked."""
    b = QToolButton()
    b.setText(text)
    b.setCheckable(True)

    def follow():
        on, may, tip = item.isChecked(), item.isEnabled(), item.toolTip()
        b.setChecked(on)
        b.setEnabled(may)
        b.setToolTip(tip)
        show_with_parent(b, item.isVisible())
    b.follow = follow
    item.changed.connect(follow)
    follow()

    def clicked(*_a):
        item.trigger()
        follow()              # a refused Place, or Move pressed while down, stays as it is
    b.clicked.connect(clicked)
    return b


def placement_row(page):
    """The floating panel's first rows: the header, then Move and Place side by side, one of them down - or
    Place alone on a page with no Move. Kept on `page` as placement_head, move_tool
    and place_tool."""
    box = QWidget()
    v = QVBoxLayout(box)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(2)
    page.placement_head = QLabel("Placement")
    font = page.placement_head.font()
    font.setBold(True)
    page.placement_head.setFont(font)
    v.addWidget(page.placement_head)
    row = QHBoxLayout()
    row.setContentsMargins(0, 0, 0, 0)
    if hasattr(page, "select_button"):
        page.move_tool = tool_toggle("Move", page.select_button)
        row.addWidget(page.move_tool)
    page.place_tool = tool_toggle("Place", page.place_button)
    row.addWidget(page.place_tool)
    row.addStretch(1)
    v.addLayout(row)
    return box


class Item(QAction):
    """A menu item that a test (or a caller) can `click()` as it clicked the button the
    item replaced (a disabled QAction does nothing when triggered)."""

    def click(self):
        self.trigger()


def _metres(v):
    """A height as written: up to six places, none trailing."""
    return f"{v:.6f}".rstrip("0").rstrip(".")


class WholeLabel(QLabel):
    """A line of words that goes on to the next line where it does not fit, read whole; its words never set how narrow the page can be. The tooltip holds them too."""

    def __init__(self, text=""):
        super().__init__(text)
        self.setWordWrap(True)
        self.setMinimumWidth(40)

    def setText(self, text):
        self.setToolTip(text)
        super().setText(text)


class ElideLabel(QLabel):
    """A line of words cut short with "…" to the width it has, the whole of it the
    tooltip: its words never set how narrow the page can be."""

    def __init__(self, text=""):
        super().__init__(text)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self.setMinimumWidth(40)

    def setText(self, text):
        super().setText(text)
        self.setToolTip(text)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setPen(self.palette().color(self.foregroundRole()))
        p.drawText(self.rect(), int(Qt.AlignVCenter | Qt.AlignLeft),
                   self.fontMetrics().elidedText(self.text(), Qt.ElideRight, self.width()))


SELECTED_NONE = "Nothing selected"
NO_CELL_DAT = "No floor plans: set Folders \u25b8 Client cell dat"
NO_PORTAL_DAT = "No floor plans: set Folders \u25b8 Client portal dat"
from core.landblock.landblocklist import BASE_ONLY, LAND_ONLY, OWN_ONLY       # noqa: E402,F401  the list's kinds (core/landblock/landblocklist.py)
from core.landblock.landblocklist import FULL_ID as _FULL_ID                  # noqa: E402,F401
