"""The Landblock editor: a dungeon landblock's floor plan, read from the client's
cell dat, with what landblock instances and generator rows place on it.

**What is left of the whole panel** (step 14, piece 10; his "go", Dec 7): `PlacementPanel` is
what a landblock tab (`lbtab.py`) and a generator's heading (`gentab.py`) are made of, always
with a tab id. Its left landblock list and its "Buildings too" tick (Library ▸ Base ACE ▸
Landblocks lists them, `core/landblock/landblocklist.py`), its SQL tab (the tab's own Map | SQL switch),
its row of pages with the Relative placement generator and Dereth Surface pages (a
generator's heading and a tab of its own), its Mode drop-down and generator box (the tab's
lock row; a generator is opened from the map), its own File rows and unsaved registration and
its To place hand-off (the tab's, the shell's `accept_to_place_tab`) went with it. Where a
paragraph below speaks of them, it says how they were.

**Editing is on from the start**.
The mode box starts on "Editing landblock instances" (EDITING_FIRST) and remembers
what is chosen; "Just looking (locked)" and "Editing one generator's rows" stay
choices. What is edited is a `core.placeedit.Building`, made as soon as a landblock
is shown - with or without its floor plan - and drawn first in `things` (the rest
after it, dimmed, only to be seen around), edited by clicks, drags, the wheel and the
tools, each edit one step of its undo, and written out by it. A file is written only
by File ▸ Save landblock (into the current project, below), "Save landblock as…" (where the user chooses) or
"Save generator" (a generator's rows into its own weenie file) after a yes; the page says
so beside the tools. Leaving unsaved generator work asks first - the one question here
that can be turned off (`core/prompts.py`; Settings ▸ Questions turns it back on).

**How a weenie is placed**: the top third of the Weenies tab
(`_build_template_box`) chooses what a weenie placed becomes - a landblock instance, a
thing linked to a linkable generator, a row of a generator at an exact spot or relative
to it, or scattered round it - each way showing only what it needs, numbered steps,
and a last line saying what the next click does (`next_click`). The instance and
linkable ways are the instance mode with or without `Building.link_parent`, and the
exact and relative ways are the generator mode with "New rows relative" off or on,
which decides row by row whether the next row has its cell (put at that exact place)
or none (an offset from the generator) - ACE decides it per row too
(`GeneratorProfile.cs:320-345`, aadedb3). The scatter way is the generator mode too
(`scatter_way`), with no generator list: "Drop in a scatter generator" makes a new one
(`drop_scatter`) and a click on one standing on the landblock opens it (`open_scatter`);
each click on the map adds one weenie to its table, wherever the click lands
(`placealone.add_scatter`, the Relative placement generator page's own), and the table
(`scattertable.py`) sets each one's Starts with, Keeps up to and Chance, and the
generator's At most alive, what each chance really comes to beside it
(`placealone.row_said`, the server's roll read in `placealone`); a Radius
box under the way sets the generator's GeneratorRadius (`Building.set_radius`, a step
of the undo, written by Save generator alone): ACE scatters a Scatter row from the
generator's Location by up to GeneratorRadius in X and in Y (`GeneratorProfile.cs:
352-388`, `PhysicsObj.cs:1395-1404`, aadedb3), drawn as the square the map already
draws. The generator is stood before
any weenie of it: while the next click stands one, or a generator way waits for its
generator to be chosen, the weenie lists are greyed and a weenie chosen is held for
after (`_hold_weenie`).

**A landblock file in, and saved into the project**. File ▸ "Open a landblock file…"
(Ctrl+O) opens a landblock's SQL file (what
ACE's export writes, and what this page writes) in the file dialog, starting in the
current project's landblocks folder, and shows that landblock with it; a .sql file
dropped on the map does the same (`open_landblock_file`, `MapView.dropped`). Its rows
replace whatever was loaded for that landblock, as the file replaces the landblock on
the server. File ▸ Save landblock (Ctrl+S) writes the landblock's instances into the current
project's landblocks folder under ACE's own name for the file, `0155.sql`, or over the
project's own file for it - no folder question (`save`, `core/landblock/landblockfiles.py`); with
no current project it asks which, from the Project menu's list, and that project
becomes the current one. A file there this page did not read, or one changed since, is
replaced only after a yes; every write is a safe save. "Save landblock as…" stays for anywhere
else, and offers ACE's name alone: "0134.sql", no dungeon name after it. File ▸ Reload
from disk (F5; part 2, Nov 25, mine) reads the landblock shown again from the file it was
opened from or last saved to (`landblock_files`), asking first through
`core.fileact.may_reload` when what is built is not saved; a landblock with neither has it
greyed.

**The rest of File and Edit**: Load SQL… is File's, under Open; Show SQL
is File's, after the saves; Paste SQL…, Discard changes… (once "Clear placements") and
Rename… (once the list's "Name it…") are Edit's, with Undo (Ctrl+Z), Redo (Ctrl+Y),
Duplicate (Ctrl+D) and Delete (Del) of the thing picked (`edit_rows`, each an `edit_row`
following its item). Those four keys are the window's now: the page's own QShortcuts for
them are gone, as Ctrl+S's went, since both bound would be ambiguous and neither would
run; Duplicate and Delete stay in Edit tools too. "Choose weenie…", "Choose a weenie to
place…" (Ctrl+F) and every "New generator…" are gone; "How a weenie is placed" keeps its
last row, relabelled "New Generator".

**Save landblock and Save landblock as… are rows of File**,
greyed with a tooltip saying why when there is nothing they can write (`why_not_saved`);
Ctrl+S, the window's key, says why on the line along the bottom (`file_rows`).

**A landblock's file is the whole landblock**. The file begins by deleting the landblock (LandblockInstanceWriter.cs:
23-26), so what Save and Save as… write is base ACE's rows as edited here and his. Base
ACE's rows for the landblock are read whether they are shown or not (`base_rows`): a
new instance's GUID skips theirs (`Building.base_guids`), and a save whose file would
leave some out - hidden, cleared, or missing from a file opened, never one taken away
here with Delete - names them and asks (`_whole_landblock`): "Include them" (the
default; a row of his on one of their GUIDs gets a new one), "Save anyway" (said on the
status line, and not asked again for that landblock until it is opened anew) or Cancel.

**Room to stand**: the server
makes a thing only where its first sphere's centre is inside a cell
(`core.placeedit.spawn_cell`, from ACE's AdjustPosition). A level none of whose floors
has room over it (`Plan.shells`, worked out on the worker) is not offered in the Level
drop-down and is drawn dimmed with every level; a click takes the highest floor with
room (`placeedit.floor_at(..., room=ROOM)`); and every instance and generator row in a
cell where the server would not make it is a check ("No room here: …"), a cross on the
map (`NO_ROOM_COLOUR`) and a line of what is said when it is picked. The sphere is the
weenie's Setup's, read with its footprint (`bodies`), at its DefaultScale, or the server's
dummy sphere unscaled; while it is not known nothing is said, and when it cannot be (the
model not in the dat, the weenie not found) the thing is "Not checked", never guessed.

**The server's placement check** (core/placephysics.py, both phases of ACE's
placement, and core/placeworld.py): every thing of the landblock with room and a
known Setup goes to the worker in the order the server is assumed to make them
(`_check_jobs`: plain instances by GUID, then each placed generator's own rows as it
makes them when the landblock loads - every copy, "if made" where it picks by chance
(`_generator_rows`, said in the Checks list and the generator's text) - then each
generator's linked children; in
generator mode the landblock's plain instances, then the rows), sent again whole
by `_ask_checks` whenever anything in it changes; the worker keeps its last answer
and works out again only the thing changed and what its old or new spot could
block or free, and `_checked` takes the answers, each kept with the spot it was
for. A thing the server will not make is crossed like one with no room and said in
the Checks list and when picked, naming what is in the way and saying when that rests
on the assumed order, each line short and its tooltip the rest (`placeedit.Said`).
A thing the server moves, however far, is never said nor drawn. A
generator's rows relative to it, or at it, are drawn, checked and moved from where
the server leaves the generator (`_settle`, `Building.settled`, `lay_out`'s
`settled`), and said not made when the generator is not. Nothing is moved but by
his click: "Put it where the server will" and "Raise it 0.05 m" over the picked thing's text and in its right-click menu
(`_server_fix` says whether and where, `_server_move` makes the one edit).

**The project's version is the default** (`version`, `_find_version`): opening a
landblock the current project has a file for shows that file's rows in place of base
ACE's, said on the line over the map ("Showing MyProject's version - saved Nov 15, 2026
14:02 (0155.sql)"). "Base ACE's original" beside it shows base's rows read-only
(`looking_base`): what was built is set aside, edits and all (`stashed`), and comes
back when the button is pressed again. Changing the current project, or a project's
folders, decides again (`_project_changed`): the same file keeps what is built; another
asks first when there are edits. Without a project file the line says what Save will
write and where.

**One row over the map** (`_build_menus`, a Flow; "organize them and
condense, drop downs over buttons", after Windows screen wrapped the old three rows
to two lines each at 1,100 wide): the weenie to place, cut
short and shown only (the Mode drop-down that stood before it went with the whole panel) (a click on it does nothing). `WeeniePicker` (a dozen hits of the
same NameModel the Weenies tab uses) is opened by the map's right-click "Pick a weenie to
place here…". The tools (`_build_tool_row`) are Edit tools' items:
Select and move, Place, Rotate, Duplicate, Delete, Undo, Redo, each an `Item` with its
key written beside it (`keyed`). Rotate's, Esc's, Fit's and the level keys are the page's
own QShortcuts, calling the methods themselves, so a key that can do nothing says why, as
the item does - a disabled QAction's shortcut would do nothing silently; Edit's four are
the window's, greyed with their items, a greyed one saying why on the line along the
bottom. The mode box is not shown: a landblock tab's lock row sets it (`lbtab.py`), and its
index stays what the page reads and remembers. `tool` is
which of the first three is on; Esc puts Place or Rotate back to Select.

**The view choices float over the map**: the
level with a step up and down, Fit, base ACE's spawns, wireframes, the closeness flag
and how a generator's offsets turn, in a small foldable panel in a corner of the map,
never over the thing picked or its knob. Taking them out of the row is what keeps it one
line on Windows. A thing picked has a
turning knob on a short stalk (MapView.knob); dragging it, or any drag with Rotate,
turns only the drawing until it is let go (`aimed`). A right click (`menu_at`) offers
placing on the floor, or Duplicate, Delete and "Open in the Weenie panel" (the
handoff's `send_open_weenie`) on a thing; the menu runs through `show_menu` and the
picker through `pop_up`, so a test can replace both.

**Never silently nothing.** A press or a drag that does nothing says why on the
status line (`why_locked`, `why_no_plan`, `why_not_placed`, `_refused`): locked, not
part of what is edited, no cell dat (set in Folders ▸ Client cell dat: the page has
no button for it), no portal dat, or the cells still being read. Without a floor plan nothing is placed -
there is no floor or cell to put it on - but a thing can be moved: it keeps its cell
and its height, and in a dungeon ACE finds the cell again from the spot when it makes
the thing (WorldObject.cs:187-189, AddPhysicsObj calling AdjustDungeon;
745-764, AdjustDungeonCells taking AdjustCell.GetCell's answer).

**A landblock's name** (core/dungeonnames.py): "0x01F8 Mite Maze", the others in its
tooltip; the tab's title and the status line use it (Library ▸ Landblocks searches every
name it has), and "Save as…" offers the id alone. The shipped table is read when the panel is
made; the weenie folders' portals are read on the worker (`read_dungeon_names`); a
name typed with Edit ▸ "Rename…" is kept under K + "names", by landblock id.

**No reused instance GUIDs.** Building landblock instances, "Server landblock
folders" names the server's own landblock SQL; the worker reads every GUID they use
(core/placeguids.py) and the building skips them all when it gives a new instance
one. Until that reading has arrived nothing new is placed, so no GUID is handed out
counted from the rows loaded alone while the folders are still being read. The line
under the tools says how many GUIDs are known to be taken and from where.

**The map fills itself from base ACE.** Base ACE's landblock files are the built-in
library's or a base ACE folder's (below). The worker indexes which file holds which
landblock (core/placeguids.py: `read_base_library` from the library's entry table, or
`read_base` from a folder's rows, cached per folder), and when a landblock is opened with "Show base ACE's spawns"
ticked the worker reads that one file and its instances and links are drawn as if
loaded with "Load SQL…". They are kept apart from what the user loads (`own`);
`reading`, which everything else lays out and builds from, is `own` plus base's
rows for the landblock shown (`_recompose`). A landblock file begins by deleting the
whole landblock (LandblockInstanceWriter.cs:23-26), so when `own` has instances on
the landblock, base's are left out and the status line says so. A landblock's base
file is read once and kept. Until it has arrived no instance is placed there, so
nothing is built on half the landblock.

**The Folders menu's places** (`core/places.py`, the `places` service): the portal and
cell dats, the weenie folder and the base ACE folder are set there and nowhere on this
page. The page hears a change (`_place_changed`): a dat reopens the dats at once, base
ACE is read again. With no cell dat open a landblock opened draws its base rows with no
floor plan, saying the plan needs Folders ▸ Client cell dat.

**Base ACE: the built-in library, or a folder.** `core.baseace.sources` decides, for
every panel at once: the landblock and weenie folders found in "Folders ▸ Base ACE
folder" when one is set and holds that kind, else the base ACE library shipped with the
program (`[baseace.LIBRARY]`, core/baselib.py). The base landblocks are `base_sources`;
a placed weenie's file is looked for in Folders ▸ Weenie folder, then Folders ▸ Extra
weenie folders, then base ACE's weenies (`weenie_folders`), so base generators show
what they make. From the library the worker reads only its entry table for which
landblock holds what (`placeguids.read_base_library`) and one entry's text for the
landblock opened, each file standing as a `baseace.LibPath`; nothing of it is ever
written (a generator of the library's is refused a save, with why). Measured
(container, Nov 15, the real library, not the user's machine): the 4,521 landblocks and
365,196 instances indexed in 11-19ms every time, against 3.0s (the patches' folder) and
6-21s (ACE-World's) the first time and 13-27ms cached from folders; 0x02D9's rows read
in 4.7ms and the largest, 0x5369 (704 instances), in 11ms; every weenie's name and
entry listed in about 80ms, kept on the worker. The server's landblock folders are
Folders ▸ Server landblock folders (`server_folders`). The page keeps no list of its
own: it hears a change of any of these (`_place_changed`) and reads again at once, and
the SQL button's tooltip says what is in use (`folders_said`).

**The Landblock page is open whenever base ACE has landblocks** - the built-in
library's, or a base ACE folder's - so it needs no folder at all. Only with no base ACE
folder holding landblocks and the library missing is it shut: in place of the map and
every tool, one line says the library is missing and how it is rebuilt (`_gate`).
The cell dat is asked for apart from this, on the status line, as before.

**The Relative placement generator page** (panels/placement/alone.py) lays out one generator's
rows, relative or scattered, on a plain grid with no landblock, on a second MapView in its grid
state: made only for a generator's heading (`alone_class`, `gentab.GenPage`); a landblock tab
has none (`alone` None). It shares the worker, the weenie folders and the footprints.

**Dragging repaints, it does not lay out.** While a thing is dragged the map moves
its own drawing alone (its point and its footprint polygon translated); the row is
changed once, when it is let go, and then everything is laid out again.

**The generator being built is a thing too**. In a generator's
rows, the generator itself - standing by a spot set on the map (a new one's) or by
its own landblock instance on this landblock - is drawn just after the rows
(`anchor_at`), editable, and its own instance is not drawn again beside it. Dragged or
turned (`_anchor_moved`, `Building.move_anchor`: one step of undo), it takes the cell
and the floor's height under where it is let go; its relative rows, offsets from it,
go with it with no change to their values, and its rows in cells of their own stay -
the status line counts both. Its own instance moved is written by Show SQL and Save
as… after its rows (`core.placeedit.instances_with_moved`). Saving a generator writes
the generator alone: a new generator's own row
(`pending`), or where one dragged now stands (`moved`), is kept for the landblock and
put among its instances the next time they are edited (`_add_pending`), to be written
by the landblock's own Save. Nothing in the paint changed: the map draws whatever
`editable` says.

**Wireframes.** A thing whose Setup the portal dat has is drawn as the lines of its
model seen from above (`core.dat.footprint.wireframe`: silhouette and creases,
worked out once per Setup on the worker, beside the outline). The map turns each
Setup's lines into one QPainterPath, once, shared by every thing of that Setup, and
draws it through the thing's own transform - its DefaultScale and its rotation, the
same numbers the outline is made with - so a drag or a turn moves the lines with no
recomputation. The outline (convex hull) stays what a click picks, and is drawn in
place of the lines for a thing under `WIRE_MIN_PIXELS` across on screen, and for
every thing when more than `WIRE_BUDGET` segments would be on screen at once: the
paint stays quick on the largest base landblock (704 things). "Wireframes" in
View turns them off.

**Open land**. A landblock with a terrain file in the cell dat is drawn on its
ground: the worker gives the plan its `Land` (core/placeland.py, `attach`) and its
buildings' outlines, the view turns `placeland.ground_picture` - the 128 triangles,
shaded, the road and the road's width - into polygons once a plan, under the floors,
with the trees and rocks the server grows there as small dark rings of what is in a
thing's way (core/placescenery.py, `picture`), and the check on
open land answers for a thing written outdoors as the indoor check does for one in a
room (a cross where the server will not make it). A thing written outdoors that the
server takes into a building's room (core/placeland.py) is marked with a square in the
buildings' colour (`_indoors`), and its text names the room; one made inside the walls
of a building the server never tests it against says so in its text
(`Verdict.unmet`). The status line counts the trees and rocks, or says they could not
be worked out, and that a thing near the landblock's edge is not checked
(`open_land_said`).

**Where the work happens.** Opening the dats, sorting landblocks into dungeons
and the rest, reading a landblock's cells and Environments, reading Setups for
footprints, and indexing weenie folders are all done by the worker
(panels/placement/worker.py) on its own thread, asked through the panel's signals,
the dats opened once for every tab's worker (`keptdats.py`) and the rooms of the
instances known worked out on the plan before it comes (`placeedit.warm`),
each queued to one named slot with what that job needs; progress and results come
back as signals. SQL is read here: a
landblock file is a few kilobytes, and a weenie file is read in milliseconds.

**Drawn with QPainter on one widget, not a QGraphicsView.** A floor plan is a
few thousand polygons and a few hundred things; the view keeps them as painter
paths and polygons in landblock coordinates, built once when the plan, the
level or the placements change, and a paint only sets one transform and draws
what is in hand. A graphics scene would hold an item per polygon and do its own
hit-testing for nothing this needs; one transform also gives the test the exact
mapping (`to_screen`, `to_world`). No OpenGL: a 2D map does not need it.

Coordinates are the landblock's own, as cells and positions are written: x east,
y north, so the screen's y is flipped.

Every question asked of the user goes through one method (`ask_files`,
`ask_text`, `ask_yes`, `ask_save`, `ask_landblock_file`, `ask_project`,
`show_text`), so a test can replace them.

**Where the code is**. This file holds `PlacementPanel`
- its signals, `__init__` and the `_build_*` methods it calls in turn, the questions above, the status line and closing - and
`build`; the panel's other methods are in mixins beside it, each one job, moved whole
and unchanged: `maptools.py` (`MapTools`: the menus, the View and Edit tools windows,
the Legend, the tools over the map, right clicks, what a thing is, "Put it where the
server will"), `pages.py` (`SidePages`: the landblock's name, the Project and Template
weenies lists), `howplaced.py` (`HowPlaced`: "How a weenie is placed",
the generator's Settings and Row, the scatter way, linkable generators, templates, the
weenies to place), `landblock.py` (`LandblockShown`: the dats, a landblock opened,
placements read, Base ACE's, what is laid out), `landblockfile.py` (`LandblockFile`:
the landblock's file opened and saved, the File menu's rows and closing, the SQL
written, the server's GUIDs), `checks.py` (`ServerCheck`: the server's placement
check asked of the worker and its answers) and `editing.py` (`Editing`: the mode, the
`Building`, clicks, drags, Heading, Height, Undo). The map itself is `mapview.py`
(`MapView`), the lists and small windows `pickers.py`, and the words, sizes, colours
and small widgets they all share `common.py`. Every name they define is imported here
too, so `panels.placement.view` still answers for each; a test that changes one of
those values for a moment changes it where it is read.
"""
import json
import copy
import os
import time

from PySide6.QtCore import QEvent, QModelIndex, QObject, QPointF, QRectF, QSize, Qt, QThread, Signal, Slot
from PySide6.QtGui import QAction, QColor, QFontMetrics, QKeySequence, QPalette, QShortcut
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
                               QFileDialog, QFormLayout, QHBoxLayout, QLabel, QListWidget, QMenu, QMessageBox,
                               QPlainTextEdit, QProgressBar, QPushButton, QSizePolicy, QSplitter, QStyle, QToolButton,
                               QToolTip, QVBoxLayout, QWidget)

from core import (baseace, dungeonnames, newgen, placeedit, placement, placephysics, placeworld, rightclick, settings,
                  sqlcolour)
from core import gcwindow
from core.fileact import DISCARD, RELOAD, FileRow, changed, may_reload, offer
from core.filemenu import hint
from core.projects import NO_PROJECT
from core.windowfit import place
from core import emotefiles, linkable, prompts, safewrite
from core.encounter import stubs
from core.dat import graphicsizes
from core import places as places_mod
from core.dat import cells
from core.roomy import Flow, Pages, WrapPages, loose, narrow

from .floatview import BOTTOM_LEFT, BOTTOM_RIGHT, LOW_CORNERS, TOP_LEFT, TOP_RIGHT, FloatPanel
from .worker import Worker
from . import keptdats

from .common import (action_button, BACK_TO_INSTANCES, BASE_ONLY, BASE_SOURCE, BASE_TAB, BUILDING_COLOUR, CAPTION_EM,
                     CAPTION_MOST, CAPTION_PAD, CENTRE_LEAST, CHANGED_MARK, CHOOSE_GENERATOR, CHOOSE_ONE, CHOOSE_ROW,
                     colour_for, CutButton, DELETE_KEYS, DOWN_KEYS, drop_button, DUP_KEYS, edit_row, EDIT_TOOLS,
                     edit_words, EDITING_FIRST, ElideLabel, em, EVERY_LEVEL, FIT_KEYS, GEN_HEADER, GEN_SAVE_ELSEWHERE,
                     GENERATOR, HEIGHT_TIP, HoldsCombo, INCLUDE_BASE, INDOORS_NOTE, INSTANCES, Item, K, keyed,
                     KNOB_RADIUS, KNOB_REACH, LAND_BOX_TIP, LAND_CAPTION, LAND_ROW, LAND_ROW_TEXT, LAND_TIP,
                     LEGEND_COUNT_ROLE, LEGEND_EM, LEGEND_ICON, LEGEND_LEAST, LEGEND_SHARE, LINK_HERE, LINK_IT, LINK_NEW,
                     LINK_TO, UNLINK_FROM,
                     LINK_ROW, LINKED_LISTED, LOOK_BASE, LOOKING, MADE_HERE, MODES, NEW_GENERATOR_PROMPT, NEW_ROW, ONLY_OWN,
                     NO_NAME, NO_RADIUS, NO_WEENIE, NOT_BUILT, NOT_CHECKED_SAID, NOT_WRITTEN, OPEN_FILE_LABEL,
                     open_land_said, PAST_ROW, PAST_TIP, PLACE, PLACE_LABEL_LEAST, PLACE_LABEL_WIDTH, placement_row,
                     PROJECT_TAB, PUT, PUT_LABEL, PUT_TIP, RADIUS_TIP, RAISE_LABEL, CLOSE_RING, CLOSE_WORDS,
                     REACH_EDGE, REACH_FILL, REACH_ROW, HEAR_EDGE, HEAR_ROW, PLATE_ROW, REDO_KEYS, RENAME,
                     ROAD_COLOUR, ROTATE, ROTATE_KEYS, ROW, SAVE_ALL, SAVE_ANYWAY, SAVE_AS_TIP, SAVE_TIP, SCATTER_FILL,
                     SCATTER_FIRST, SELECT, SELECT_KEYS, SELECTED_NONE, snap, STAND_FIRST, TEMPLATE_TAB,
                     TEMPLATES_TAB, thing_frame, TITLE_EM, UNDO_KEYS, UNLINK, UP_KEYS, WAY_EXACT, WAY_INSTANCE,
                     WAY_LINK, WAY_RELATIVE, WAY_SCATTER, WAYS, WIRE_BUDGET)
from .common import WholeLabel
from .pickers import LinkableAsk, NameModel, NewGenForm, WeeniePicker
from .mapview import MapView, _path, _shade
from .maptools import MapTools
from .pages import SidePages
from .howplaced import HowPlaced
from .landblock import LandblockShown
from .landblockfile import LandblockFile
from .checks import ServerCheck
from .editing import Editing

# How long closing waits for the worker's job in hand (`PlacementPanel.shutdown`): a tab closed waits a
# moment, then a job still running is left to end on its own (`_park`); the application quitting waits
# for it to end (None), as the Project panel's stop does - a QThread left running when Python ends aborts
# the process, which is worse than the seconds a job that does not look at `cancel` takes.
CLOSE_WAIT_MS = 300
QUIT_WAIT_MS = None
_parked = []                    # [Parked] workers whose job outlasted their panel's close, until each ends


class Parked(QObject):
    """A worker whose thread was still in a job when its panel closed: kept, unparented, until the job
    ends, so the QThread is never destroyed running ("QThread: Destroyed while thread is still running"
    aborts the process). It lives on the window's thread, so `done` runs there."""
    def __init__(self, thread, worker):
        super().__init__()
        self.thread, self.worker = thread, worker
        thread.setParent(None)          # not deleted with the panel
        thread.finished.connect(self.done)

    @Slot()
    def done(self):
        if self.thread is None:
            return
        self.thread.wait()              # over: returns at once
        self.worker.close()
        self.thread.deleteLater()
        self.worker.deleteLater()
        self.thread = self.worker = None
        if self in _parked:
            _parked.remove(self)


def _park(thread, worker):
    _parked.append(Parked(thread, worker))
    app = QApplication.instance()
    if app is not None and not getattr(app, "_placement_parked_wait", False):
        app._placement_parked_wait = True
        app.aboutToQuit.connect(wait_parked)


def _wait(thread, wait_ms):
    """`thread.wait`, `wait_ms` at most, or until it ends with None."""
    return thread.wait() if wait_ms is None else thread.wait(max(0, int(wait_ms)))


def wait_parked():
    """The application quitting: each parked worker waited for until its job ends, and let go."""
    for p in list(_parked):
        if p.thread is not None and _wait(p.thread, QUIT_WAIT_MS):
            p.done()


class PlacementPanel(MapTools, SidePages, HowPlaced, LandblockShown, LandblockFile, ServerCheck, Editing, QWidget):
    want_open = Signal(str, str)
    want_plan = Signal(int, object)
    want_footprints = Signal(object)
    want_checks = Signal(object, object)
    want_weenies = Signal(object, object)
    want_names = Signal(object)
    want_server = Signal(object)
    want_base = Signal(object)
    want_base_file = Signal(int, object)
    want_dungeon_names = Signal(object)
    want_spells = Signal()
    # the Relative placement generator page's class: a generator weenie's tab makes its own (`gentab.py`);
    # a landblock tab has none
    alone_class = None

    def __init__(self, services, tab_id):
        super().__init__()
        # made by a landblock tab (`lbtab.py`, step 5 of the rebuild) or a generator's heading
        # (`gentab.py`) with its tab's id: no landblock list, its right pane the tab's headings
        # (`tabside.py`), its File, Edit and unsaved work the tab's (step 14 took out the whole
        # panel, its list, its SQL page and its row of pages)
        self.tab_id = tab_id
        self.lookups = services.get("lookups")
        self.projects = services.get("projects")
        self.baseace = services.get("baseace")
        # what is set once is the Folders menu's: the dats, the weenie folder, base ACE
        self.places = services.get("places") or places_mod.Places(self.baseace)
        self.places.listen(self._place_changed)
        self.dat_open = False             # a cell dat and a portal dat are open
        self.dat_opening = False          # asked for on the worker, not yet answered
        self.plan = None
        self.own = placement.Reading()        # what the user loaded or pasted
        self.reading = placement.Reading()    # that, and base ACE's rows for this landblock
        self.base = None                  # a placeguids.BaseIndex of base_folders
        self.base_read = {}               # landblock -> (BaseFile, the Reading of its file)
        self.base_asked = None            # the landblock whose base file is being read
        self.base_off = set()             # landblocks "Clear placements" took base's rows off
        self.base_shown = None            # the BaseFile whose rows are in `reading`
        self.base_said = self.plan_said = ""
        self.plan_land_said = ""          # a dungeon's open-land words: said only while ticked
        self.count_said = ""              # "N of the N weenies placed found in ...": said on opening
        self.landblock_line = None        # the landblock's own line as last said
        self.opened_empty = {}            # landblock -> a file opened that empties it, placing nothing
        self.told_no_folders = False
        self.folder_facts, self.folder_rows = {}, placement.Reading()
        self.asked_for = set()            # WCIDs already looked for in the folders
        self.answered = set()             # WCIDs whose look in the folders is over, found or not
        self.footprints = {}
        self.bodies = {}                  # Setup id -> its spheres, or None (not in the dat)
        self.touches = {}                 # Setup id -> its touch shape from the dat, False (none) or None
        self.reaches = {}                 # WCID -> placeedit.HotReach of the hot spots laid out (`_show_things`)
        self.hearers = {}                 # WCID -> placeedit.HotReach (Signal hearing) of the weenies that hear local signals
        self.verdicts = (None, {})        # the plan, and {check key: (pose, Verdict)}
        self.checks_sent = None           # the sigs of the jobs last sent to the worker
        self.settled_spots = {}           # instance GUID -> where the server leaves it (None: not made)
        self.checks_seconds = None        # how long the worker's last placement check took
        self.checks_worked = None         # and how many things it worked out again
        self.checks_back = 0              # how many answers have come back
        self.things, self.unplaced = [], []
        self.hidden = set()               # WCIDs not drawn
        self.flagged = set()              # indexes of things too close to another
        self.left_out = {}                # landblock -> base (GUID, WCID) saved without, said
        self.landblock = None
        self.said = ""
        self.pick_status = None           # (building item, what was just done) while the status line shows its check
        self.link_pending = False         # a linkable generator was chosen and is waiting to be stood
        self.place_after_link = None      # the weenie to place again once it stands
        self.ask_linkable = self._ask_linkable
        self.building = None              # a placeedit.Building while one is being built
        self.new_gen = None               # a newgen.Request: the new generator not yet saved
        self.thing_item = []              # thing index -> building item, for the first few
        self.sel_item = None              # the building item picked
        self.to_place = None              # the WCID a click places
        self.scatter_rows = []
        # each placed generator's own rows as the landblock loads (`_generator_rows`):
        # [RowCheck], and {check key: Verdict} of those not sent to the worker
        self.row_checks, self.row_local = [], {}
        self.again_checks = []           # [AgainCheck]: a fight's start's checker made again
        self._row_read = {}              # id(row) -> (row, what `_generator_rows` reads of it)
        self._row_starts = {}            # what a generator makes at first, by its facts and rows
        self._rows_made = None           # (what they were made from, jobs, row_checks, row_local, again_checks)
        self.folder_names = {}
        self.ghosts = []                  # template rows before they are added: (origin, rot)
        self._writer_lookups = None
        self.server = None                # a placeguids.ServerGuids of server_folders
        self.server_asked = None          # the folders the worker was last asked to read
        self.basics_edit = {}             # a filed generator's basics typed, not yet written
        self.scatter_way = False          # a generator's rows built under the scatter way
        self.known_names = {}             # WCID -> name from To place's own list, for a project weenie not read yet
        self.basics_from, self.basics_file = None, None    # (generator, file) and what it holds
        self.written_rows = {}            # (file, generator) -> the rows this page last wrote
        self.moved = {}                   # landblock -> {guid: (cell, origin, rotation)}: a
        #                                   generator dragged, its own row to move on Save
        self.pending = {}                 # landblock -> [(wcid, cell, origin, rotation)]: saved
        #                                   generators whose own instance row is not in a file yet
        self.handoff = services.get("handoff")
        self.dungeon_names = dungeonnames.Names()
        self.dungeon_names.own = self._own_names()
        self.tool = SELECT
        self.place_after_pick = None      # (x, y): where the picker's weenie goes, once picked
        self.shortcuts = []               # the page's keys (QShortcut), kept
        self.anchor_at = None             # the thing index of the generator being built, to drag
        self.anchor_picked = False        # that generator is the thing picked
        self.version = None               # landblockfiles.Version: the project's file for it
        self.version_cache = {}           # path -> ((mtime, size), Reading), read once
        self.looking_base = False         # "Base ACE's original" is being looked at
        self.stashed = None               # the building set aside meanwhile, its edits kept
        self.gen_wcid = None              # the generator whose rows are built next (`_generator_wanted`)
        self.gen_wcids = []               # the generators loaded, any with rows (`_fill_generators`)

        self._build_worker_thread()

        # Edit ▸ Rename…, once the old landblock list's "Name it…"
        self.name_button = FileRow(RENAME, self, lambda: self.name_landblock(),
                                   tip="Give the landblock open a name of your own, shown before the one found "
                                   "from the portals that lead there; an empty name puts the found one back")

        centre = self._build_map_column()

        self._build_side_pages()

        bottom, split = self._build_landblock_page(centre)
        # the Relative placement generator's page: only a generator's heading has one (`gentab.py`)
        self.alone = self.alone_class(self) if self.alone_class is not None else None
        self.wire_box.toggled.connect(self._wire_changed)
        self._wire_changed(self.wire_box.isChecked())
        self.links_box.toggled.connect(self._links_changed)
        self._links_changed(self.links_box.isChecked())
        self.open_land_box.toggled.connect(self._open_land_changed)
        for box, row in ((self.reach_box, REACH_ROW), (self.plate_box, PLATE_ROW), (self.hear_box, HEAR_ROW)):
            box.toggled.connect(lambda on, row=row: self._set_circle(row, on))
        # the Landblock page alone, no row of pages over it: its File, Edit and unsaved work are
        # the tab's (`lbtab.py`); a generator's page is taken into its weenie tab (`gentab.py`)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(4, 4, 4, 4)
        outer.addWidget(self.landblock_page, 1)
        outer.addLayout(bottom)

        self._connect_page(split)

        if self.projects is not None:
            self.projects.listen(self._project_changed)
        self._update_edit_state()
        self._gate()
        # the worker answers in the order asked: what the list and "ready" wait for first -
        # Base ACE's landblocks (about 0.02 s from the library) and the dats (the list kept,
        # core/placelist.py), asked before the widgets were made (`ask_early`) - then the
        # weenies' names, which take longest and only the weenie lists need
        self.cell_path = self.portal_path = ""
        self._dats_from_places()
        self._ask_names()

    def _build_worker_thread(self):
        """The worker on its thread, its signals both ways, and what is asked of it before the widgets."""
        gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
        self.thread = QThread(self)
        self.worker = Worker(settings.cache_dir("folder-index"),
                             settings.cache_dir("placement-guids"),
                             settings.cache_dir("placement-base"),
                             settings.cache_dir("placement-list"))
        self.worker.moveToThread(self.thread)
        # its own handles on the kept dats shut on its own thread as it ends (keptdats.py)
        self.thread.finished.connect(self.worker.let_go_here, Qt.DirectConnection)
        keptdats.quit_closes()
        self.worker.progress.connect(self._progress)
        self.worker.opened.connect(self._opened)
        self.worker.plan_ready.connect(self._plan_ready)
        self.worker.footprints_ready.connect(self._footprints_ready)
        self.worker.bodies_ready.connect(self._bodies_ready)
        self.worker.touches_ready.connect(self._touches_ready)
        self.worker.checked.connect(self._checked)
        self.worker.weenies_ready.connect(self._weenies_ready)
        self.worker.names_ready.connect(self._names_ready)
        self.worker.server_ready.connect(self._server_ready)
        self.worker.base_ready.connect(self._base_ready)
        self.worker.base_file_ready.connect(self._base_file_ready)
        self.worker.dungeon_names_ready.connect(self._dungeon_names_ready)
        self.worker.spells_ready.connect(self._spells_ready)
        self.want_open.connect(self.worker.open_dats)
        self.want_plan.connect(self.worker.build_plan)
        self.want_footprints.connect(self.worker.read_footprints)
        self.want_checks.connect(self.worker.check_placement)
        self.want_weenies.connect(self.worker.read_weenies)
        self.want_names.connect(self.worker.read_names)
        self.want_server.connect(self.worker.read_server)
        self.want_base.connect(self.worker.read_base)
        self.want_base_file.connect(self.worker.read_base_file)
        self.want_dungeon_names.connect(self.worker.read_dungeon_names)
        self.want_spells.connect(self.worker.read_spells)
        self.thread.start()
        self.asked_early = None           # (cell, portal) asked for before the widgets were made
        self.ask_early()

    def _build_map_column(self):
        """The centre: the line over the row, the tool row, the map, and the line under it."""
        # -- centre: the tools and the map --
        centre = QWidget()
        cv = QVBoxLayout(centre)
        cv.setContentsMargins(0, 0, 0, 0)
        # ONE row over the map: the weenie to place, alone since its drop-downs went (the last, Mode, in
        # step 14). `tool_row` is the same row.
        tools = self.tools_row = self.tool_row = QWidget()
        flow = Flow(tools)
        # the mode is chosen in the Edit menu; this box, never shown, keeps which one is
        # (its index is the setting, and what the rest of the page reads)
        self.mode_box = QComboBox()
        for _m, label in MODES:
            self.mode_box.addItem(label)
        self.mode_box.setCurrentIndex(EDITING_FIRST)    # his: default to instanced weenies
        self.mode_box.setToolTip(
            "What the map edits: this landblock's instances (landblock_instance rows), "
            "one generator's rows (weenie_properties_generator), or nothing (just "
            "looking). Nothing is written anywhere until Show SQL or File \u25b8 Save landblock as\u2026.")
        self.level = HoldsCombo(EVERY_LEVEL)
        self.level.setToolTip("Which level of the dungeon to draw; the others are dimmed")
        self.fit_button = Item(keyed("Fit the map to the window", FIT_KEYS))
        self.fit_button.setToolTip("Zoom and centre so the whole floor plan shows")
        # the SQL menu went into File whole and its button went: Open a landblock
        # file… (one row for it and the button over the list), Load SQL… and Reload from disk
        # are Open's, Show SQL Save's; Paste SQL… and Discard changes… (once "Clear
        # placements") are Edit's
        self.open_file_item = Item(OPEN_FILE_LABEL)
        self.open_file_item.setToolTip("Open a landblock's SQL file - one ACE exported, or one this page saved - "
                                       "and show that landblock with it. A file dropped on the map does the same.")
        self.load_button = Item("Load SQL…")
        self.load_button.section = "open"
        self.load_button.setToolTip("Landblock files, weenie files with generators, or "
                                    "both: everything placed on this landblock is drawn")
        self.reload_row = FileRow(RELOAD, self, lambda: self.reload())
        self.landblock_files = {}         # landblock -> the file it was opened from or last saved to
        self._reloading = False
        self.paste_button = Item("Paste SQL…")
        self.clear_button = Item(DISCARD)
        self.show_base = QCheckBox("Show Base ACE's spawns")
        self.show_base.setToolTip(
            "Draw what Base ACE's landblock file places on the landblock opened, as if "
            "it had been loaded with Load SQL…. Landblock SQL of your own for the same "
            "landblock replaces it, as it does on the server.")
        self.show_base.setChecked(settings.load_value(K + "showbase", True, bool))
        close = QWidget()
        ch = QHBoxLayout(close)
        ch.setContentsMargins(4, 0, 4, 0)
        flag_label = QLabel("Flag closer than")
        flag_label.setToolTip(CLOSE_WORDS + " when they stand nearer each other than this distance "
                              "(the box after it)")
        ch.addWidget(flag_label)
        self.closeness = QDoubleSpinBox()
        self.closeness.setRange(0.0, 50.0)
        self.closeness.setDecimals(2)
        self.closeness.setSingleStep(0.25)
        self.closeness.setSuffix(" m")
        self.closeness.setValue(settings.load_value(K + "closer", 0.5, float))
        self.closeness.setToolTip(f"Things nearer each other than this are ringed {CLOSE_RING}; "
                                  "0 turns it off")
        ch.addWidget(self.closeness)
        self.turned = QCheckBox("Offsets turn with the generator")
        self.turned.setToolTip(
            "Rows turn with their generator when it is turned. ACE's use_generator_rotation_offset, "
            "on unless the server's settings turn it "
            "off: a generator row with cell 0 is offset from the generator turned by the "
            "generator's own facing")
        self.turned.setChecked(settings.load_value(K + "turned", True, bool))
        self.close_row = close
        self.wire_box = QCheckBox("Wireframes")
        self.wire_box.setToolTip(
            "Draw each weenie as the lines of its model seen from above, at its "
            "DefaultScale and facing; off, or when it is a few pixels across, its "
            "outline. A weenie whose Setup is not known is a dot either way.")
        self.wire_box.setChecked(settings.load_value(K + "wire", True, bool))
        self.links_box = QCheckBox("Lines to generators")
        self.links_box.setToolTip(
            "The dashed blue line from a creature or item to the generator it is linked "
            "to. Unticked, the lines are not drawn; nothing is changed in any file.")
        self.links_box.setChecked(settings.load_value(K + "genlines", True, bool))
        self.open_land_box = QCheckBox(LAND_ROW_TEXT)     # off until ticked
        self.open_land_box.setToolTip(LAND_BOX_TIP)
        self.open_land_box.setChecked(settings.load_value(K + "openland", False, bool))
        self.reach_box_on = settings.load_value(K + "hotreach", True, bool)   # the Legend's "Hot spot reach"
        self.plate_box_on = settings.load_value(K + "platereach", True, bool)   # "Pressure plate reach"
        self.hear_box_on = settings.load_value(K + "hearreach", True, bool)   # "Signal hearing"
        self.fire_box_on = settings.load_value(K + "firelines", True, bool)   # the Traps tab's "Line of fire"
        self.often_box_on = settings.load_value(K + "fireoften", True, bool)  # ... and "How often it fires"
        # the View window's ticks for the circles: each one state with its Legend row (`_set_circle`),
        # always there, greyed while none of its kind is laid out
        self.reach_box = QCheckBox(placeedit.reach_row_text("Hot spot"))
        self.plate_box = QCheckBox(placeedit.reach_row_text("Pressure plate"))
        self.hear_box = QCheckBox(placeedit.SIGNAL_HEARING)
        for box, on in ((self.reach_box, self.reach_box_on), (self.plate_box, self.plate_box_on),
                        (self.hear_box, self.hear_box_on)):
            box.setChecked(on)
        # the Legend's "Cells past the count"; remembered as the reach ticks are
        self.past_box_on = settings.load_value(K + "pastcells", False, bool)
        self.map = MapView()
        self.map.show_fire, self.map.show_often = self.fire_box_on, self.often_box_on
        self.edit_tools = QWidget()       # the line over the row: what is not yet written
        self._build_edit_tools(self.edit_tools)
        self._build_tool_row()
        self._build_menus(flow)
        self.version_line = QWidget()     # whose version of the landblock is shown
        vh = QHBoxLayout(self.version_line)
        vh.setContentsMargins(0, 0, 0, 0)
        self.version_label = WholeLabel("")
        self.base_look = QToolButton()
        self.base_look.setCheckable(True)
        self.base_look.setText(LOOK_BASE)
        self.base_look.setToolTip("Look at Base ACE's own rows for this landblock, read-only; "
                                  "switch back with the same button, your edits kept")
        # "New generator…" is gone from the page, the generator list and the Mode menu; "How a weenie is placed" keeps its last row, "New Generator"
        vh.addWidget(self.version_label, 1)
        vh.addWidget(self.base_look)
        cv.addWidget(self.version_line)
        cv.addWidget(self.edit_tools)
        cv.addWidget(tools)
        cv.addWidget(self.map, 1)
        # under the map: what a placed weenie becomes, and the way back to instances
        self.adding_line = QWidget()
        al = QHBoxLayout(self.adding_line)
        al.setContentsMargins(0, 0, 0, 0)
        self.adding_label = ElideLabel("")
        self.instances_button = QToolButton()
        self.instances_button.setText(BACK_TO_INSTANCES)
        self.instances_button.clicked.connect(lambda *_a: self.back_to_instances())
        al.addWidget(self.adding_label, 1)
        al.addWidget(self.instances_button)
        cv.addWidget(self.adding_line)
        return centre

    def _build_side_pages(self):
        """The right: the tab's headings, the kept info and buttons, the floating Legend."""
        # -- right: the tab's headings (`tabside.py`); the legend floats in the map --
        from .tabside import TabSide
        self.pages = TabSide()
        # what is picked, in words, and the two buttons of the server's check: the Inspector shows
        # its own (`lbtab.py`); these, kept hidden, are what the map's right click and the tests read
        self.kept = QWidget(self)
        self.kept.hide()
        self.info = QPlainTextEdit(self.kept)
        self.info.setReadOnly(True)
        self.info.setPlaceholderText("Point at or click something on the map")
        # - one thing, his click
        self.put_button = QPushButton(PUT_LABEL, self.kept)
        self.put_button.clicked.connect(lambda *_a: self.put_where_server_will())
        self.raise_button = QPushButton(RAISE_LABEL, self.kept)
        self.raise_button.clicked.connect(lambda *_a: self.raise_picked())
        self.legend = QListWidget()
        self.legend.setToolTip("Untick a weenie to hide it")
        self.legend.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)   # a long name is cut, not scrolled
        self.legend.setIconSize(QSize(LEGEND_ICON, LEGEND_ICON))   # each row's wire mesh
        self._legend_icons = {}             # (WCID, colour) -> (the lines drawn, or None; its QIcon)
        # the legend floats in the map, in the lower right corner
        self.legend_float = FloatPanel(self.map, K + "legendfolded", "Legend", LOW_CORNERS, steps_aside=True)
        self.legend_float.add(self.legend)
        self._size_legend()
        self.not_drawn = QListWidget()
        self.template_page = self._build_template_page()
        self.names_page = self._build_names_page()
        # Weenies first, and the tab the page opens on (his); "How a weenie is placed"
        # is its top third, the templates in it under the relative way, no tab of their own
        self.project_page = self._build_project_page()
        self.template_tab_page = self._build_template_weenies_page()
        self.pages.addTab(self.names_page, BASE_TAB)
        self.pages.addTab(self.project_page, PROJECT_TAB)
        self.pages.addTab(self.template_tab_page, TEMPLATE_TAB)
        # what an encounter or a quest needs standing, before SQL
        from .toplace import TITLE as TO_PLACE_TAB, ToPlacePage
        self.to_place_page = ToPlacePage(self)
        self.pages.addTab(self.to_place_page, TO_PLACE_TAB)
        self.to_place_page.refresh()                # its count on the tab
        self.pages.currentChanged.connect(lambda *_a: self._page_shown())
        self.pages.addTab(self.not_drawn, "Not on the map")
        self.checks = QListWidget()
        self.checks.setToolTip("What may be wrong with what is being built: shown, "
                               "never fixed. Click one to pick its thing.")
        self.pages.addTab(self.checks, "Checks")
        from .traps import TITLE as TRAPS_TAB, TrapsPage     # the Traps tab (panels/placement/traps.py), last
        self.traps_page = TrapsPage(self)
        self.pages.addTab(self.traps_page, TRAPS_TAB)

    def _build_landblock_page(self, centre):
        """The Landblock page: the gate, the map's pane in its splitter, and the status line under it."""
        # The map's pane says how narrow it may get, in pixels, so its tool rows'
        # widest button or checkbox - words, which Windows draws half as wide again
        # as the suite's Linux - no longer sets the panel's least width (769 on the user's machine, in a window meant to fit 600). Narrower than a button, the button
        # is cut short; the rows already wrap.
        centre.setMinimumWidth(CENTRE_LEAST)
        self.centre = centre
        split = QSplitter(Qt.Horizontal)
        split.addWidget(centre)            # the map alone: the right pane is the tab's (`side`)

        self.status = QLabel("Choose the cell dat to begin")
        self.status.setFixedHeight(self.status.sizeHint().height())
        # a long sentence is cut short in a narrow window (the whole of it is the
        # tooltip): the label's words must not set how narrow the panel can be
        self.status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.progress_bar = QProgressBar()
        self.progress_bar.setMaximumWidth(260)
        self.progress_bar.hide()
        bottom = QHBoxLayout()
        bottom.addWidget(self.status, 1)
        bottom.addWidget(self.progress_bar)
        # the Landblock page: the gate's sentence and button, or everything else
        self.gate_box = QWidget()
        gl = QVBoxLayout(self.gate_box)
        self.gate_label = QLabel("")
        self.gate_label.setWordWrap(True)
        gl.addWidget(self.gate_label)
        gl.addStretch(1)
        self.landblock_page = QWidget()
        pl = QVBoxLayout(self.landblock_page)
        pl.setContentsMargins(0, 0, 0, 0)
        pl.addWidget(self.gate_box)
        pl.addWidget(split, 1)
        self.split = split
        return bottom, split

    def _connect_page(self, split):
        """The page's signals, right clicks and keys."""
        self.level.currentIndexChanged.connect(self._level_changed)
        self.fit_button.triggered.connect(lambda *_a: self.fit())
        self.load_button.triggered.connect(lambda *_a: self.load_files())
        self.open_file_item.triggered.connect(lambda *_a: self.open_landblock_file())
        self.project_save_button.triggered.connect(lambda *_a: self.save())
        self.base_look.toggled.connect(self._look_at_base)
        self.map.setAcceptDrops(True)
        self.map.dropped.connect(self._dropped)
        self.paste_button.triggered.connect(lambda *_a: self.paste())
        self.clear_button.triggered.connect(lambda *_a: self.clear_placements())
        self.closeness.valueChanged.connect(self._closeness_changed)
        self.turned.toggled.connect(self._turned_changed)
        self.show_base.toggled.connect(self._show_base_changed)
        self.legend.itemChanged.connect(self._legend_changed)
        self._legend_ticked = False
        self.legend.itemClicked.connect(self._legend_clicked)
        self.map.resized.connect(self._size_legend)
        self.map.picked.connect(self.show_thing)
        self.map.selection_changed.connect(self._update_selected_line)
        self.map.picked.connect(self._picked_for_edit)
        self.map.hovered.connect(self._hover)
        self.map.moved.connect(self._moved)
        self.map.clicked_at.connect(self._clicked_at)
        self.map.turned.connect(self._turned)
        self.map.aimed.connect(self._aimed)
        self.map.refused.connect(self._refused)
        self.map.menu_at.connect(self._menu_at)
        self.mode_box.currentIndexChanged.connect(self._mode_changed)
        self.pages.currentChanged.connect(lambda *_a: self._update_template())
        self.checks.itemClicked.connect(self._check_clicked)
        self._attach_right_clicks()
        # the keys: shortcuts of the Landblock page alone, each calling the method itself,
        # so a key pressed when it can do nothing says why (a disabled menu item would not).
        # Delete, Undo, Redo and Ctrl+D are Edit's rows now, the window's keys:
        # bound here too they would be ambiguous and neither would run
        for keys, act in ((ROTATE_KEYS, self._rotate_key),
                          (SELECT_KEYS, lambda: self.set_tool(SELECT)),
                          (FIT_KEYS, self.fit),
                          (UP_KEYS, lambda: self.step_level(1)),
                          (DOWN_KEYS, lambda: self.step_level(-1))):
            sc = QShortcut(QKeySequence(keys), split)        # the Landblock page's alone
            sc.setContext(Qt.WidgetWithChildrenShortcut)
            sc.activated.connect(act)
            self.shortcuts.append(sc)

    # ---- questions, replaced by the tests -------------------------------------
    def ask_files(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Load placement SQL", settings.load_value(K + "sqldir", "") or "",
            "SQL (*.sql);;All files (*)")
        return paths

    def ask_text(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Paste SQL")
        box = QPlainTextEdit()
        sqlcolour.attach(box)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        lay = QVBoxLayout(dlg)
        lay.addWidget(box)
        lay.addWidget(buttons)
        dlg.resize(560, 360)
        return box.toPlainText() if dlg.exec() == QDialog.Accepted else ""

    def ask_yes(self, question):
        return QMessageBox.question(self, prompts.act(question), question) == QMessageBox.Yes

    def confirm_new_generator(self, question, plain):
        """The question before a new generator's weenie file is written. `plain`: the
        file is new and its number has no problem, so this only confirms a save and
        can be turned off (`core/prompts.py`); otherwise it is always asked."""
        if not plain:
            return self.ask_yes(question)
        swap = prompts.swapped(self, "ask_yes")
        return prompts.ask(NEW_GENERATOR_PROMPT, self, "Save a new generator", question,
                           instead=None if swap is None else (lambda: swap(question)))

    def ask_drop(self, question, doing):
        """The question before unsaved work is lost, from this panel or its Relative
        placement page: it names what is not saved and offers Save, Discard and Cancel
        (`core.prompts.ask_unsaved`). Where a test has put its own `ask_yes` in place it is
        asked the plain question instead. True to go ahead."""
        swap = prompts.swapped(self, "ask_yes")
        if swap is not None:
            return bool(swap(question))
        got = prompts.ask_unsaved(self, "Unsaved changes", [w.split(" (")[0] for w in self.unsaved_work()], doing)
        if got == prompts.SAVE:
            left = self.save_unsaved()
            if left:
                self.say("Not saved, so nothing was dropped: " + "; ".join(left))
                return False
            return True
        return got == prompts.DISCARD

    def ask_save(self, title, name):
        """A file to save to. `name` is a file name, offered in the folder last saved
        into, or a whole path (a project's landblocks folder, `_landblock_name`)."""
        start = name if os.path.isabs(name) else os.path.join(settings.load_value(K + "sqldir", "") or "", name)
        path, _ = QFileDialog.getSaveFileName(self, title, start, "SQL (*.sql);;All files (*)")
        return path

    def write_text(self, path, text, newline="\n"):
        """Write a file he asked for; True when written. A file that cannot be
        written (read-only, open elsewhere, its folder gone) is said in the status
        line and nothing else changes: an error raised in a slot is only printed."""
        try:
            safewrite.write_text(path, text, "utf-8", newline)
        except OSError as err:
            self.say(f"Not written: {os.path.basename(path)} could not be written "
                     f"({err.strerror or err})")
            return False
        if self.projects is not None and hasattr(self.projects, "wrote"):
            self.projects.wrote(path)       # the one door every save goes through: every panel learns of it
        # a generator weenie with emotes keeps its EmoteScript copy (core/emotefiles.py);
        # a landblock file is no weenie and is passed by
        emotefiles.sync_files([path], bin=safewrite.trash)
        return True

    def show_text(self, title, text):
        dlg = QDialog(self)
        dlg.setWindowTitle(title)
        box = QPlainTextEdit(text)
        box.setReadOnly(True)
        box.setLineWrapMode(QPlainTextEdit.NoWrap)
        sqlcolour.attach(box)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        copy_button = buttons.addButton("Copy", QDialogButtonBox.ActionRole)
        copy_button.clicked.connect(lambda: QApplication.clipboard().setText(text))
        buttons.rejected.connect(dlg.reject)
        lay = QVBoxLayout(dlg)
        lay.addWidget(box)
        lay.addWidget(buttons)
        dlg.resize(760, 460)
        dlg.exec()

    def say(self, text):
        self.said = text
        self.pick_status = None
        self._set_status(text)

    def tell_saved(self, text):
        """What a save wrote, said: the status line here (a landblock tab's the window's too)."""
        self.say(text)

    def _set_status(self, text):
        self.status.setText(text)
        self.status.setToolTip(text)

    def _check_lines(self, k):
        """The server's check of building item k, in words, one line each: what the
        Check list holds for it (a warning, a refusal, or "Not checked: ..."), or - when
        the check ran and found nothing to say, the thing being made - "The server
        makes it here.". A thing the server makes after moving it - lifted out
        of sloping ground, pushed out of a wall, moved past something - is made too:
        the move itself is never said, and before this the line was left
        with no verdict at all, as on most of open land, where the ground under a body
        slopes and the server lifts it onto it. With no floor plan the check cannot
        run, and says so. Nothing at all only while the check has not answered: the
        status line follows when it does (`_checked`). The one source of the picked
        thing's check, for its text and the status line."""
        b = self.building
        if b is None or not 0 <= k < len(b.items):
            return []
        lines = [f"Check: {what}" for _j, what in b.checks(self._level_at, only=k)]
        if lines:
            return lines
        it = b.items[k]
        got = b.pose(it)
        if got is None or not b.movable(it):
            return []
        if self.plan is None:
            why = self.why_no_plan() or "no floor plan"
            return [NOT_CHECKED_SAID.format(why=why[:1].lower() + why[1:])]
        v = self._wall_of(it, *got)
        if v is not None and v.kind in (placephysics.MADE, placephysics.MOVED, placephysics.PASSED):
            return [placephysics.IF_MADE + MADE_HERE if v.if_made else MADE_HERE]
        return []

    def _source_of(self, wcid):
        """Where a weenie's file was found, as the status line names it: the current
        project's name, "Base ACE" (its folder or the built-in library), the name of
        another folder it was found in, or the file it was loaded from; "Base ACE"
        too for a weenie not read yet that base ACE's names list has; "" when not
        known."""
        f = self.facts().get(wcid)
        path = f.path if f is not None else None
        if path is None and f is not None and wcid in self.reading.weenies:
            path = next((r.path for r in self.own.generators
                         if r.value("object_Id") == wcid and r.path), None)
        if path is None:
            if f is None and self.lookups is not None and wcid in self.lookups.weenie_names:
                return BASE_SOURCE
            return ""
        if baseace.is_library(path):
            return BASE_SOURCE
        spelled = str(path)                 # the file's name as written: normcase lowers it on Windows
        path = os.path.normcase(os.path.abspath(spelled))

        def under(folder):
            folder = os.path.normcase(os.path.abspath(folder))
            return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)

        project = self.projects.current_project() if self.projects is not None else None
        if project is not None and any(under(d) for d in project.folders):
            return project.name
        if self.baseace is not None and any(
                under(d) for d in self.baseace.sources(baseace.WEENIES)
                if not baseace.is_library(d)):
            return BASE_SOURCE
        for d in self.weenie_folders():
            if not baseace.is_library(d) and under(d):
                return os.path.basename(os.path.normpath(d)) or d
        return os.path.basename(os.path.normpath(spelled))

    def thing_named(self, wcid):
        """What a thing is, as the status line and the map's hover text begin: "217
        Gold Phyntos Wasp (Base ACE)", "31000300 Three Mite Chief (ScratchThree)"."""
        name = self.name_of(wcid)
        source = self._source_of(wcid)
        return f"{wcid}" + (f" {name}" if name else "") + (f" ({source})" if source else "")

    def _selected_wcids(self):
        """The WCIDs of what is selected now (one pick today; the line says several)."""
        i, b = self.map.selected, self.building
        if 0 <= i < len(self.things):
            return [self.things[i].wcid]
        if b is not None and self.anchor_picked and b.mode == GENERATOR and i >= 0:
            return [b.generator]            # the generator itself
        return []

    def _update_selected_line(self):
        ws = self._selected_wcids()
        if not ws:
            text = SELECTED_NONE
        elif len(ws) == 1 or len(set(ws)) == 1:
            one = f"{ws[0]} {self.name_of(ws[0])}".strip()
            text = f"Selected: {one}" if len(ws) == 1 else f"{len(ws)} selected, all {one}"
        else:
            text = f"{len(ws)} things selected"
        self.selected_line.setText(text)

    def _picked_wcid(self):
        """The WCID of the thing picked: what is built's item, else the thing picked on
        the map; None for none."""
        b = self.building
        k = self.pick_status[0] if self.pick_status is not None else None
        if b is not None and k is not None and 0 <= k < len(b.items):
            return b.items[k].value("weenie_Class_Id")
        if b is not None and self.anchor_picked and b.mode == GENERATOR:
            return b.generator              # the generator itself
        if b is not None:
            return None                     # nothing of what is built picked
        i = self.map.selected
        if 0 <= i < len(self.things):
            return self.things[i].wcid
        return None

    def _say_pick(self, prefix=""):
        """The status line for the thing picked: `prefix` (what was just done), then its
        check line. Kept up to date as the check answers (`_checked`), until anything
        else is said or another thing is pointed at. With nothing to say for it, the
        line is left as it was - unless a thing is picked, which is named."""
        self.pick_status = (self.sel_item if self.building is not None else None, prefix)
        self._update_selected_line()
        self._show_pick_status()

    def _show_pick_status(self):
        if self.pick_status is None:
            return
        k, prefix = self.pick_status
        lines = self._check_lines(k) if k is not None else []
        if prefix and not prefix.endswith((".", ":")):
            prefix += "."
        text = "  ".join(x for x in (prefix, " ".join(str(w) for w in lines)) if x)
        wcid = self._picked_wcid()
        if wcid is not None:            # what it is first, said even with nothing else
            text = f"{self.thing_named(wcid)}: {text}" if text else self.thing_named(wcid)
        if text:
            self.said = text
            self._set_status(text)

    def _did(self, what, said=None, before=-1, after=-1):
        """The edit just made, named for Undo ("turned to face 84.6\u00b0") and said in
        the status line (`said`, else the name begun with a capital) with the check of
        the thing now picked. `before` and `after`: the item it touched, as it was
        before the edit and after it (None: not there); the thing picked by default."""
        k = self.sel_item if self.building is not None else None
        if self.building is not None:
            self.building.name_step(what, k if before == -1 else before,
                                    k if after == -1 else after)
        self._say_pick(said if said is not None else what[:1].upper() + what[1:])

    # ---- closing ---------------------------------------------------------------
    def shutdown(self, wait_ms=QUIT_WAIT_MS):
        """The worker ended (the tab closed, the application quitting): asked to stop (`cancel`, which
        the placement check and the footprints look at between things), its loop ended after the job in
        hand, so the jobs queued behind it are never run, and its answers dropped - the ones it sends
        from now on and the ones already waiting for the window. A tab closes with `CLOSE_WAIT_MS`: a job
        that does not look at `cancel` (opening the dats, a floor plan) and runs past it is left to end on
        its own (`_park`), never destroyed running. The application quits with `QUIT_WAIT_MS`, waiting for
        that job to end (no queued job after it). Safe to call again.

        Before, the stop was a blocking call queued behind every job asked before it: closing a
        tab while a long one ran held the window for all of them (3.0 s for a 3 s job, 6.8 s for a 7 s
        one; container)."""
        self.to_place_page.finish()
        if self.worker is None:
            return                          # stopped already
        thread, worker = self.thread, self.worker
        self.worker = None
        worker.cancel = True
        worker.blockSignals(True)           # nothing it sends from now on lands
        thread.quit()                       # its loop ends after the job in hand
        ended = _wait(thread, wait_ms)     # true at once when it is over (and so waited for)
        QApplication.removePostedEvents(self, QEvent.MetaCall)     # nor what it sent before
        if ended:
            worker.close()                  # the dats let go; its thread is over, so no read is under way
        else:
            _park(thread, worker)

    def closeEvent(self, event):
        self.shutdown(CLOSE_WAIT_MS)
        super().closeEvent(event)

