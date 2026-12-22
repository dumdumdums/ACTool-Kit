"""The models panel: a base Setup (0x02) or model (0x01) from the portal dat in
3D, free-floating, and a donor beside it to take parts from.

**Only the Appearance editor's tab is made of it** (`apptab.py`; step 14 took out the whole panel:
its row in the Panels list, its `build`, "Apply to <weenie>", the right column moved under the view
when narrow, and its own claim on the hand-off's look). `__init__` (its `_build_*` methods) still lays the parts out as the
panel stood; the tab takes them out of that layout and places them in the window's panes.

**Base and donor.** The base is what is being built. The donor is any other
Setup or model, shown in its own view; clicking one of its parts puts that
part's model on the base at once, with no button, as a texture goes on when it
is chosen (and a donor that is a single model goes on as it is picked). Where
both have the player skeleton (core.dat.slots) the part goes to the same slot - a donor's left hand onto the
base's left hand. Otherwise, and for a donor that is a single model, it goes to
the part picked on the base. The part keeps its own textures: any texture swap
the base had on that part is dropped, since it was for the model taken off.
The base's frames and per-part scale still place it, as they place any part.

**Parts read as the body.** A Setup with the player skeleton shows its first 17
parts as a body diagram named as ACE names them; the rest, and every part of
any other Setup, are listed (core/partmap.py, shared with the NPC Builder's Plating tab).

**Textures**: the picked part, its picture and its own textured surfaces as
pictures of what they show now, sit to the right of the parts; every texture
to try on the one picked is a tab beside the donor (textures.py). The view and the parts share a column split
by a line that is dragged, and remembered, for the base and the donor.

**Swaps are a preview held in the panel**; the list under the view says what is
swapped. They are written only when what is shown is saved as a template
(the Templates tab, templates.py): made a ClothingBase of its own by the worker
(core.dat.tailor) and written straight into the CustomClothingBase mod's json
folder, where the server reads it, live at once. A save asks first only
when it would go over a file that is not the look open in the editor, and is greyed
with no mod folder set. A look left in the old staging folder is not read. A model swap puts another GfxObj at a part index, as a
ClothingBase's object effect does. A texture swap replaces one SurfaceTexture
(0x05) with another on one part, as its texture effects do: it is keyed by the
part and the texture it replaces, so the same texture elsewhere is left alone.

**A weenie's look, and back.** The Weenie panel's "Edit appearance" sends the
open weenie's look through the handoff (`wear_item`): something worn goes on a
body, anything else is shown as its own Setup dressed in its ClothingBase, and
the weenie is remembered (`source`). The tab's Save puts the look back on it
(`apptab.py`, `save_to_weenie`): the properties alone when nothing a ClothingBase
holds was changed (`_edits` against `asis`, `_plain_note`), else a ClothingBase of
the weenie's own saved into the mod's folder, over the one made for it before
(`_own_cid`), with no question.

**The dat and the folders are the Folders menu's** (`core/places.py`, the
`places` service): the portal dat, the highres dat (the larger pictures; with none
set, the one beside the portal dat), the weenie folder names come from, the clothing
mod's folder are set there, once, and this panel
listens and reacts to a change as it did to its own buttons before. The top row is
one status line, cut short with all of it in its tip, so no path or sentence sets
how narrow the panel can be: what is loaded, and which Folders entry sets what is
missing. The Clothing mod checkbox stays here, as it is turned on and off often.

**The libraries**: the left column's list, "Library", and the
donor's ("Donor model") each show one library, picked in a drop-down -
Creatures, Armor/Weapons and Objects (base ACE's weenies, from the shipped
library, core.baselib), the current project's weenies ("Project: <name>", the
Project menu's; with none it says how to pick one, and it follows a change),
Animated Setups (those whose default animation the dat has), then the raw lists
by id: All Setups, All wearables, and for the donor All models. A weenie is one
row, by WCID and name, shown as "Edit appearance" shows it - its Setup,
ClothingBase, PaletteTemplate, Shade and PaletteBase (`wear_item`), never
remembered as the weenie "Apply" goes back to; as a donor, its Setup. Which
library a weenie is in, and its row, are core.weenie.appearance's
(`library_of`, `look_row`). The rows are read on a thread of their own (the
worker's `Shelf`) and come sorted; the list only filters them, never through a
proxy's Python `data()`. A row's key is its WCID above 32 bits that say which
library it came from (`BASE_KEY`, `PROJECT_KEY`), so favourites and thumbnails
work as for ids; its picture is its Setup's, or its ClothingBase's for one worn.

**Playing an animation.** An Animated Setup picked in "Library" plays its
default animation in the view: the worker reads it and sends each part's move at
each frame (`Worker.animation`), and a timer here steps through them, 30 a
second, looping (`PLAY_RATE`) - the view moves the parts it has, building
nothing again (core.view3d `set_motion`). Anything else shown, a pose picked,
or the panel hidden - closing it hides it first - stops it. Many animations put
their parts metres from where the Setup stands at rest, so the camera is framed
on the sphere the worker works out round every part at every frame
(`GLView.frame`), and put back on the Setup at rest when playing stops - unless
the camera has been moved by hand meanwhile (`framing` is no longer what playing
set), when it is left where it is.

**Effects.** A Setup shown plays its default script's particle effects in the
view (core.dat.particles; drawn by core.view3d's `Sparks`), with the "Effects"
tick box beside the view's tools to turn them off (on by default, remembered).
The worker reads them with the Scene (core.dat.scenes, "effects") only when the
Setup or the pose changes: a part swap keeps them running, each emitter going
on at its part index whatever model now sits there (ACE PartArray.cs:451-470);
another Setup rebuilds them from its own script. A timer here steps them 30
times a second (`PLAY_RATE`) - simulated time, a fixed step, not the clock -
and hands the view what is live. An animation playing runs the effect hooks
in each frame as the frame is reached, and the emitters follow its parts.
Anything that is not a Setup shown, the box turned off or the panel hidden
stops them and their timer; shown again, they are read again from the start.
What could not be made is said in the status line in plain words (a part the
Setup lacks, no model to draw, a file the dat lacks).

**The effect libraries**: three more entries in "Library" - "Effects: kinds", "All
effect scripts (by id)" and "All emitters (by id)". Choosing one lists effects
and leaves the model in the view as it is; a row picked plays on the model
shown, over whatever plays there, and on its parts (an emitter alone is tied to
the whole object). Effects: kinds lists the kinds in the effect table in use -
the one picked under "Effect table", else the PhysicsEffectTable of the weenie
row the model came from, else its Setup's own default table - and plays the
version the game was seen to play at "Strength" (core.dat.effectlib, where what
content can write is cited); a new Strength picks and plays again. The status
line says what content writes to play it. The by-id lists say what uses each
file, worked out once per dat with its index on the worker. Picking a row again
plays it from its start; "Stop effect" ends it; showing another model, leaving
the effect libraries or hiding the panel ends it, and nothing plays until a row
is picked. With nothing shown it plays alone at the origin, framed on what it
draws. a picked effect plays whether "Effects" is ticked or
not (that box is the model's own effects); the table picked by hand stays until
"The model's own" is picked again; a pose changed ends it. The "Effect table:"
drop-down has a row of its own under its label, its text read from the start and
its pop-up as wide as its longest entry; effect rows are plain text, a line and a
half tall, with no room for a picture (the weenie and Setup lists keep theirs). The
weenie "Edit appearance" came from carries its PhysicsEffectTable ("effects"), which
is "The model's own" while that weenie's look is what is shown; "Use this table on
the weenie" (`use_table_on_weenie`) sets it on the weenie open in the Weenie panel,
unsaved, as "Apply to weenie" would, and refuses where that does.

**A Setup that shows nothing** says so in the status line - unless its effects
make something, when it is framed on where they go and the line says it shows
only its effects. One with a default script that makes nothing says that too.

**A look applied with no weenie to take it**: the Templates tab's "Use on the open weenie" and "Use
this table on the weenie" ask the Weenie panel what is open (the handoff's
`fetch_weenie_state`) before anything is written. With nothing open, or one of
ACE's own, a PCAP weenie or a template opened read-only, a warning window says
that nothing was changed and what to do (`warn_nothing_changed`). It has no
"Don't ask this again" and does not go through core.prompts: it is shown every
time.

**Where the code is** (the Landblock editor's split, #446, the Weenie panel's, #458,
and the Project panel's, #459, the pattern). This file holds `ModelsPanel` - its
signals, `__init__` (every hook a test replaces: `warn`, `confirm`, `ask_save`) and the
`_build_*` methods it calls in turn, one a part of the tab (every widget built), the Folders menu's places and the dat read (`_place_changed`,
`open`, `_indexed`), closing - and the dialogs behind its hooks (`warn_nothing_changed`,
`ask_save`, `ask`). The panel's other methods are in mixins beside it, each
one job, moved whole and unchanged: `staging.py` (`Staging`: the clothing mod's folder,
the Templates tab, a template saved into it, opened or used), `libraries.py` (`Libraries`: names, thumbnails, the Library and Donor model
drop-downs and lists, the project's rows, a row picked), `playing.py` (`Playing`: an
animation, a Setup's own effects and an effect picked from the effect libraries,
played, stepped and stopped, hiding and showing the panel), `weenielook.py`
(`WeenieLook`: `wear_item`, File's rows, Reload from disk, the unsaved look, "Use this
table on the weenie", the server offered the weenie's file),
`shown.py` (`Shown`: the base and donor asked for and shown, the pose, the parts, a
model swapped or a donor's part taken) and `surfaces.py` (`Surfaces`: a part's
textures read out, the Textures tab, a texture swapped and put back). The words,
sizes, library keys, small helpers and `Elided` are `common.py`; the id list model
`Ids`, `id_list` and `FavouriteTools` are `lists.py`. The Appearance editor's tab of its own is
`apptab.py` (`AppearanceTab`, this panel made with a `tab_id`, its parts placed in the window's
panes), with the cleaner Textures and Colours of `cleaner.py` (`texture_class`, `wear_class`). Every name they define is
imported here too, so `panels.models.view` still answers for each.

**Where the work happens.** Reading and decoding is on the worker's thread
(worker.py); this panel only keeps lists and asks. Lists are filled from the
worker's index, with fixed row sizes, never by reading in a model's data().
"""
import os

from PySide6.QtCore import QModelIndex, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QGuiApplication, QIcon, QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QCompleter, QDialog, QDialogButtonBox, QDoubleSpinBox,
                               QFormLayout, QHBoxLayout, QLabel, QLineEdit, QMenu, QMessageBox, QPushButton,
                               QSizePolicy, QSplitter, QVBoxLayout, QWidget)

from core import gcwindow
from core.prompts import warn, warning_box
from core.fileact import RELOAD, FileRow, changed, may_reload, offer
from core.favourites import Favourites, SETUPS as FAVOURITE_SETUPS
from core import places, rightclick, safewrite, settings
from core.roomy import Flow, Pages, loose, narrow, scrolling
from core.dat import dress, modelnames, modjson, particles, slots, tailor, texfacts
from core.weenie import appearance as looks

from core.view3d import GLView, Thumbnailer
from core.partmap import PartMap
from .templates import TemplatePane
from .textures import CELL, TexturePane
from .wearing import WearPane
from .worker import Shelf, Worker

# The panel's other modules (this docstring says which holds what). Every name they
# define, and every name imported above, is still answered for by `panels.models.view`.
from .common import (ALL_MODELS, ALL_SETUPS, ANIMATED, BASE, BASE_KEY, BASE_LIBRARIES, CANNOT_NAME, CREATURES,
                     DONOR_LIBRARIES, DONOR_SHARES, DONOR_VIEW_LEAST, Elided, GEAR, ICON, K, KIND_KEY, mod_file_ids,
                     MORE, NO_EDITS, NO_PROJECT, NO_TABLE, NO_TABLE_ALONE, NOTHING_CHANGED, OBJECTS, OWN_TABLE,
                     PICK_PROJECT, PLAY_RATE, PLAYER, PLAYER_BOX, PLAYER_SETUP, PROJECT, PROJECT_KEY, QUICK_SAVE, ROW,
                     TRANS_DECIMALS, TRANS_LABEL, TRANS_STEP, TRANS_TIP,
                     THUMB, WEENIE_LIBRARIES)
from .lists import FavouriteTools, id_list, Ids
from .libraries import Libraries
from .playing import Playing
from .shown import Shown
from .staging import Staging
from .surfaces import Surfaces
from .weenielook import WeenieLook


def warn_nothing_changed(parent, text):
    """The warning when a look has no weenie to go on: a plain window with OK,
    no tick box, never turned off (his)."""
    warn(parent, NOTHING_CHANGED, text)


def ask_save(parent, name, cid, free):
    """What the template being saved is called and the ClothingBase id it is saved as, or None
    when he backs out. Starts with `name` and `cid` (0 for none); a changed name takes
    the next free id `free` in the id's place until he types in the id himself."""
    box = QDialog(parent)
    box.setWindowTitle("Save as a template")
    form = QFormLayout(box)
    name_box, id_box = QLineEdit(name, box), QLineEdit(f"0x{cid:08X}" if cid else "", box)
    form.addRow("A name for what is shown:", name_box)
    form.addRow("ClothingBase id it is saved as:", id_box)
    hand = []

    def renamed(text):
        if not hand:
            take = cid if text.strip() == name else free
            id_box.setText(f"0x{take:08X}" if take else "")
    name_box.textEdited.connect(renamed)
    id_box.textEdited.connect(lambda _t: hand.append(1))
    buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel, box)
    buttons.accepted.connect(box.accept)
    buttons.rejected.connect(box.reject)
    form.addRow(buttons)
    if not box.exec():
        return None
    return name_box.text().strip(), id_box.text().strip()


def ask(parent, title, text):
    """A yes or no from the user; the default is no."""
    return QMessageBox.question(parent, title, text, QMessageBox.Yes | QMessageBox.No,
                                QMessageBox.No) == QMessageBox.Yes


def ask_left(parent, title, text, whole, fix=""):
    """Save or Cancel, the default Cancel, before a save that leaves bodies out of its swaps, and with
    `fix` a button of those words that puts the new textures on them too: True (Save), False (Cancel)
    or "fix". The whole list under Show Details only when the text holds part of it: a list shown
    whole twice was copied twice (`core.prompts.warning_box`)."""
    box = warning_box(parent, title, text, QMessageBox.Save | QMessageBox.Cancel)
    box.setDefaultButton(QMessageBox.Cancel)
    fixing = box.addButton(fix, QMessageBox.AcceptRole) if fix else None
    if whole:
        box.setDetailedText(whole)
    got = box.exec()
    if fixing is not None and box.clickedButton() is fixing:
        return "fix"
    return got == QMessageBox.Save


class ModelsPanel(Staging, Libraries, Playing, WeenieLook, Shown, Surfaces, QWidget):
    open_dat = Signal(str, str)       # the portal dat, and the highres dat to read beside it ("" for none)
    want_names = Signal(str)
    want_thumbs = Signal(list)
    want_facts = Signal(bool)
    want = Signal(object)
    want_strips = Signal(object)
    want_mod = Signal(str)            # the clothing mod's folder to dress with, "" for none
    want_templates_folder = Signal(str)   # the folder templates are read from (the mod's json folder), "" for none
    want_save = Signal(object)        # a template to make and save: Worker.save_template
    want_look = Signal(object)        # a creature's dat ClothingBase, to show it dressed: Worker.look
    want_animation = Signal(object)   # a Setup's default animation, to play: Worker.animation
    want_shelf = Signal(object)       # a library of weenies' rows: Shelf.read
    want_effect = Signal(object)      # an effect picked in the effect libraries: Worker.effect
    stop = Signal()
    # what the Textures and Colours pages are made from: the Appearance editor's tab (`apptab.py`) makes
    # the cleaner ones (step 10)
    texture_class, wear_class = TexturePane, WearPane
    templates_class = TemplatePane
    fit_parts = False                 # the body diagrams' tiles fitted to their room (the tab's, `apptab.py`)

    def __init__(self, services=None, tab_id=None):
        super().__init__()
        self.services = services or {}
        self.tab_id = tab_id           # the Appearance editor's tab (`apptab.py`), or None: built alone (a suite's)
        self.pid = tab_id or "models"  # what File, Edit and Modified know it by
        self.index = None
        self.number = 0                # the base view's newest request
        self.quiet_number = -1          # a request nobody made (the mod read again): its line gives way
        self.scene_said = ""            # the last line a scene wrote in the status line
        self.unframed = False          # a new base asked for and not yet shown: frame it when it is
        self.awaited = None            # a creature template whose ClothingBase the worker is asked for
        self.save_shown = []           # what was shown when each save still under way was asked, oldest first
        self.editing = None            # (what is shown, id): the template a save goes over
        self.mine = None               # that template, as last listed; None when a save makes a new one
        self.opened = None             # (what is shown, note): the template it was opened from, kept by a save
        self.one_body_for = {}         # ("wear", ClothingBase) -> "This body only" as that look has it
        self.free_id = 0               # the next id nothing has, for a new one
        self.named_for = None          # the template the name box was last filled from
        self.scene = None
        self.target = None             # ("setup", id), ("gfx", id) or ("wear", request)
        self.colours = None            # a Setup's colours asked for: WearPane.request
        self.pending_wear = None       # an item sent before the dat was read
        self.source = None             # the weenie whose look is being edited: its appearance request
        self.asis = NO_EDITS           # the edits its own ClothingBase already holds
        self.look_kept = None          # `_look_key()` when the look was last saved as a template or let go
        self.dressed = 0               # the ClothingBase a Setup shown is dressed in, 0 for none
        self.applying = False          # a save under way for "Apply to weenie"
        self.rows = {}                 # a weenie row's key -> its row (core.weenie.appearance.look_row)
        self.searched = {}             # a weenie row's key -> "wcid name", lower case, to filter by
        self.library_keys = {}         # library -> [keys] read so far, sorted by WCID
        self.shelf_asked = {}          # library -> what it was asked for (the project's name)
        self.library_said = {}         # library -> why it is empty, when it says something
        self.playing = None            # {"setup", "anim", "frames", "at", "rest", "set"} while an animation plays
        self.play_number = 0           # the newest animation asked for: an older answer is dropped
        self.fx = None                 # core.dat.particles.Effects running in the view, or None
        self.fx_data = None            # core.dat.particles.Gathered it was made from, or None
        self.fx_key = None             # (Setup, placement) whose effects are held: not read again
        self.picked = None             # an effect picked in the effect libraries, playing: particles.Effects
        self.picked_data = None        # the particles.Gathered it was made from
        self.picked_what = None        # what was picked: {"key", "script", "emitter", "kind", "table", ...}
        self.fx_number = 0             # the newest effect asked for: an older answer is dropped
        self.fx_pending = None         # the key asked for and not yet come
        self.shown_row = None          # the weenie row the model shown came from, for its effect table
        self.fx_listed = None          # the effect table whose kinds are listed
        self.warn = lambda text: warn_nothing_changed(self, text)   # a test answers in his place
        self.templates_staged = []     # the mod folder's templates, as last listed
        self.models_over = {}          # part index -> gfx id
        self.textures_over = {}        # (part index, old 0x05) -> new 0x05; (part, old, body Setup): that body alone
        self.swaps_on = None           # the body's index the swaps by hand were last made on (`Shown._ask`)
        self.worn_setup = None         # the Setup of the weenie whose look is worn: its model on the ground
        self.placement = 0
        self.part = None               # the selected part's index
        self.hand_pick = None          # a base part clicked by hand: donor parts go there while it holds
        self.surface = None            # (surface id, old 0x05) of the selected part
        self.donor_number = 0
        self.donor_scene = None
        self.donor = None              # ("setup", id) or ("gfx", id)
        self.donor_part = None
        self.textures = {}             # 0x05 id -> (picture, w, h)
        self.facts = None              # who uses each texture, its colours: Worker.facts
        self._filling = False
        self.dat_path = ""
        self.names = modelnames.Names()
        self.thumbs = {}               # id -> QPixmap, THUMB square
        self.icons = {}                # id -> QIcon of it, scaled to each list
        self.asked = set()             # ids asked for and not yet answered
        self.thumb_dir = ""
        self.thumbnailer = Thumbnailer(THUMB)
        blank = QPixmap(THUMB, THUMB)
        blank.fill(Qt.transparent)
        self.blank = QIcon(blank)
        # the dat and the folders: the Folders menu's, set once (core/places.py)
        self.places = self.services.get("places") or places.Places()
        self.weenie_folder = self.places.get(places.WEENIES)
        self.mod_folder = self.places.get(places.MOD)
        self.mod = {"folder": "", "said": "", "problems": [], "ids": [], "new": [], "staged": []}
        self.confirm = lambda title, text: ask(self, title, text)   # a test answers for him
        self.confirm_left = lambda title, text, whole, fix="": ask_left(self, title, text, whole, fix)   # a test answers too
        self.ask_save = lambda name, cid, free: ask_save(self, name, cid, free)

        self._build_workers()

        top = self._build_top()

        left = self._build_left()

        centre = self._build_centre()

        right = self._build_donor()

        self._build_tabs(right)

        split = QSplitter()
        split.addWidget(left)
        split.addWidget(centre)
        split.addWidget(self.tabs)
        split.setStretchFactor(1, 4)
        split.setStretchFactor(2, 2)
        self.split = split
        self.status = QLabel("")
        self.status.setWordWrap(True)
        loose(self.status)
        self.status.setTextInteractionFlags(Qt.TextSelectableByMouse)
        v = QVBoxLayout(self)
        v.addLayout(top)
        v.addWidget(split, 1)
        # Two lines' room, always, and a bar when it says more. A wrapped label
        # laid straight in made the window's least height follow its width: it
        # could be made wider but not taller, until it was made narrower.
        self.status_box = scrolling(self.status)
        self.status_box.setFixedHeight(2 * self.status.fontMetrics().lineSpacing() + 6)
        self.status.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        v.addWidget(self.status_box)
        # how the room is shared until he drags a line: nothing's least size
        # decides it now, so it is said (Qt keeps the proportions at any width)
        # the two lists' columns are given room for a name by the font's own
        # measure (their picture, and a name of about 26 letters), not a fixed 150
        names = ICON + 20 + self.fontMetrics().horizontalAdvance("1234 Olthoi Warrior Scarab")
        split.setSizes([names, 700, max(350, names)])
        centre.setSizes([420, 280])
        for sp, key in ((split, "split2"), (centre, "centre"), (right, "donor"),
                        (self.part_side, "parts")):
            sp.setHandleWidth(7)          # wide enough to find and grab
            settings.restore_splitter(sp, K + key)
            sp.splitterMoved.connect(lambda *_a, sp=sp, key=key: settings.keep_splitter(sp, K + key))
        app = QGuiApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self._shutdown, Qt.UniqueConnection)

        if self.services.get("unsaved") is not None:       # swaps and added colours not yet a template
            self.services["unsaved"].register("Appearance editor", self.unsaved_work, self.save_unsaved,
                                              self.discard_unsaved)
        # File's rows; the Templates tab's own while it is shown
        offer(self.services, self.pid, self.file_rows, self.unsaved_work, self.edit_rows)
        self.tabs.currentChanged.connect(lambda _i: changed(self.services, self.pid))
        dat = self.places.get(places.DAT)
        if dat:
            self.open(dat)
        else:
            self.status.setText(places.to_begin())

    def _build_workers(self):
        """The dat's worker and the library shelf, each on a thread of its own, and the timers."""
        self.worker = Worker()
        gcwindow.install()          # no worker of ours collects (core/gcwindow.py)
        self.thread = QThread(self)
        self.worker.moveToThread(self.thread)
        self.open_dat.connect(self.worker.open)
        self.want.connect(self.worker.show)
        self.want_names.connect(self.worker.name)
        self.worker.named.connect(self._named)
        self.want_thumbs.connect(self.worker.thumbs)
        self.want_strips.connect(self.worker.strips)
        self.want_facts.connect(self.worker.facts)
        self.want_mod.connect(self.worker.set_mod)
        self.worker.mod_read.connect(self._mod_read)
        self.want_templates_folder.connect(self.worker.set_templates_folder)
        self.want_save.connect(self.worker.save_template)
        self.worker.template_saved.connect(self._template_saved)
        self.want_look.connect(self.worker.look)
        self.worker.look_ready.connect(self._look)
        self.worker.thumb_ready.connect(self._thumb_ready)
        self.worker.naming.connect(self._naming)
        self.stop.connect(self.worker.close)
        self.worker.indexed.connect(self._indexed)
        self.worker.scene_ready.connect(self._scene)
        self.worker.failed.connect(self._failed)
        self.worker.donor_failed.connect(self._donor_failed)
        self.worker.player_failed.connect(self._player_failed)
        self.want_animation.connect(self.worker.animation)
        self.worker.animation_ready.connect(self._animation)
        self.want_effect.connect(self.worker.effect)
        self.worker.effect_ready.connect(self._effect_ready)
        self.thread.start()
        # the libraries of weenies, read on a thread of their own
        self.shelf = Shelf()
        self.shelf_thread = QThread(self)
        self.shelf.moveToThread(self.shelf_thread)
        self.want_shelf.connect(self.shelf.read)
        self.shelf.ready.connect(self._shelf_ready)
        self.shelf_thread.start()
        self.play_timer = QTimer(self)
        self.play_timer.setInterval(1000 // PLAY_RATE)
        self.play_timer.timeout.connect(self._step)
        self.fx_timer = QTimer(self)
        self.fx_timer.setInterval(1000 // PLAY_RATE)
        self.fx_timer.timeout.connect(self._fx_step)
        # Thumbnails are asked for only for rows on screen, a few times a second.
        self.thumb_timer = QTimer(self)
        self.thumb_timer.setInterval(150)
        self.thumb_timer.timeout.connect(self.want_visible)
        self.thumb_timer.start()

    def _build_top(self):
        """The line along the top: the clothing mod, This body only, what is loaded."""
        # top: what is loaded, in one line cut short; the dat and the folders
        # are set in the Folders menu (core/places.py)
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        self.loaded = Elided()
        # what the server dresses with: the dat, and the CustomClothingBase
        # mod's JSON merged over it (core.dat.modjson) - read, never written
        self.use_mod = QCheckBox("Clothing mod")
        self.use_mod.setToolTip("Dress items as the server does with the CustomClothingBase mod: "
                                "its JSON merged over the dat's ClothingBases. Read only.")
        self.use_mod.setChecked(settings.load_value(K + "usemod", True, cast=bool))
        self.use_mod.toggled.connect(self._use_mod)
        top.addWidget(self.use_mod)
        # swaps by hand on every body the look has, or on the body shown alone: the
        # look's own, saved in its file (`Staging._one_body_shown`)
        self.one_body = QCheckBox("This body only")
        self.one_body.toggled.connect(self._one_body_ticked)
        top.addWidget(self.one_body)
        top.addWidget(self.loaded, 1)
        self.mod_tip = ""             # what the mod's files said, for the line's tip
        self._say_where()
        self.places.listen(self._place_changed)
        return top

    def _build_left(self):
        """The left column: the library, its search and list, the effect libraries' controls."""
        # the current project, whose weenies are a library
        self.projects = self.services.get("projects")
        # left: the base to build on, from a library
        self.mode = self._library_choice(BASE_LIBRARIES, "library")
        self.mode.setToolTip("Which library the list shows: Base ACE's creatures, armour and weapons, "
                             "or other objects, one row a weenie as it looks in game; the weenies of "
                             "the project chosen in the Project menu; Setups that move on their own "
                             "(picking one plays it); effects - by the kind content names, or every "
                             "effect script and emitter by its id - played on the model shown; or every "
                             "Setup or wearable in the dat by its id")
        self.mode.currentIndexChanged.connect(self._mode_picked)
        self.find = QLineEdit()
        self.find.setPlaceholderText("Search by name, WCID or hex")
        self.find.textChanged.connect(lambda t: self.ids.filter(t))
        self.favourites = Favourites(FAVOURITE_SETUPS)     # the Base and Donor lists share them
        self.ids = Ids(self.label_of, self.matches, self.icon_of, thumb=self.thumb_of)
        self.ids.favourites = self.favourites
        # what the library has to say when it lists nothing: no project chosen,
        # still being read; a few lines' room, scrolled, so no sentence sets the
        # column's least size (CLAUDE.md, Traps: a wrapped label laid straight in)
        self.lib_note = QLabel("")
        self.lib_note.setWordWrap(True)
        loose(self.lib_note)
        self.lib_note.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.lib_note_box = scrolling(self.lib_note)
        self.lib_note_box.viewport().installEventFilter(self)   # its height follows its width: _fit_note
        self._fit_note()
        self.lib_note_box.setVisible(False)
        self.list = id_list(self.ids)
        self.list.selectionModel().currentChanged.connect(self._picked_id)
        self.list.clicked.connect(self._clicked_row)
        self.fav_tools = FavouriteTools(self.ids, self.list, lambda oid: self._starred(self.donor_ids, oid))
        # the effect libraries' own controls, shown with them
        self.fx_tools = QWidget()
        fv = QVBoxLayout(self.fx_tools)
        fv.setContentsMargins(0, 0, 0, 0)
        self.fx_kind_box = QWidget()
        kv = QVBoxLayout(self.fx_kind_box)
        kv.setContentsMargins(0, 0, 0, 0)
        table_row = Flow()
        self.fx_table = QComboBox()
        self.fx_table.setEditable(True)
        self.fx_table.setInsertPolicy(QComboBox.NoInsert)
        self.fx_table.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)   # the column's width, never its text's
        self.fx_table.setMinimumContentsLength(10)
        self.fx_table.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.fx_table.completer().setFilterMode(Qt.MatchContains)
        self.fx_table.completer().setCompletionMode(QCompleter.PopupCompletion)
        self.fx_table.addItem(OWN_TABLE, 0)
        self.fx_table.setToolTip("Which effect table turns an effect kind into the effect it plays: the model's "
                                 "own (its weenie's PhysicsEffectTable, else its Setup's), or any in the dat - "
                                 "type part of an id to find one. Each is listed with how many of Base ACE's "
                                 "weenies use it")
        self.fx_table.currentIndexChanged.connect(self._fx_table_changed)
        self.fx_table.lineEdit().installEventFilter(self)       # its text is shown from the start
        self.fx_table.lineEdit().editingFinished.connect(self._table_from_start)
        table_row.addWidget(QLabel("Effect table:"))
        self.fx_use = QPushButton("Use this table on the weenie")
        self.fx_use.clicked.connect(lambda _c=False: self.use_table_on_weenie())
        table_row.addWidget(self.fx_use)
        kv.addLayout(table_row)
        kv.addWidget(self.fx_table)               # on a row of its own, the column's width
        self._table_fits()
        self._table_button()
        fv.addWidget(self.fx_kind_box)
        # Strength (with the kinds only) and Stop effect share a row that wraps
        strength_row = Flow()
        self.fx_strength = QDoubleSpinBox()
        self.fx_strength.setRange(-1.0, 1.0)
        self.fx_strength.setDecimals(2)
        self.fx_strength.setSingleStep(0.05)
        self.fx_strength.setValue(1.0)
        self.fx_strength.setToolTip("How strong the effect is played, -1 to 1: what a PhysScript emote's "
                                    "extent or PhysicsScriptIntensity gives. A kind with several versions "
                                    "plays the one made for this strength; below its lowest version "
                                    "the lowest plays (seen in game)")
        self.fx_strength.valueChanged.connect(self._fx_strength_changed)
        self.fx_strength_label = QLabel("Strength:")
        strength_row.addWidget(self.fx_strength_label)
        strength_row.addWidget(self.fx_strength)
        self.fx_stop = QPushButton("Stop effect")
        self.fx_stop.setToolTip("End the effect picked here; the model's own effects go on")
        self.fx_stop.clicked.connect(lambda _c=False: self.stop_picked(say=True))
        strength_row.addWidget(self.fx_stop)
        # a right click on a model list while it lists effects: the two buttons of the effect libraries
        # (Stop effect acts on the row, which the click picks) beside the favourites row
        self.fav_tools.more = lambda hit: [self.fx_use] + ([self.fx_stop] if hit is not None else [])
        fv.addLayout(strength_row)
        self.fx_tools.setVisible(False)
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        for w in (QLabel("<b>Library</b>"), self.mode, self.fx_tools, self.lib_note_box, self.find):
            lv.addWidget(w)
        lv.addLayout(self.fav_tools)
        self.left_column = lv          # the wearables' body goes here, once made
        lv.addWidget(self.list, 1)
        return left

    def _build_centre(self):
        """The centre: the base in 3D with its tools, its parts, and what is swapped."""
        # centre: the base in 3D, its parts, and what is swapped
        self.view = GLView()
        self.view.reach = GLView.FITTING    # the whole model in the picture, head and feet too
        self.view.picked.connect(self.pick_part)
        self.view.ready.connect(self._gl_ready)
        self.view.trouble.connect(self._view_trouble)
        row = Flow()                      # the tools wrap when the view is narrow
        self.pose = QComboBox()
        self.pose.setToolTip("The Setup's placement poses (0 is Default)")
        self.pose.currentIndexChanged.connect(self._pose)
        reset_view = QPushButton("Reset view")
        reset_view.clicked.connect(self.view.reset_camera)
        reset_all = QPushButton("Undo all swaps")
        reset_all.clicked.connect(self.reset_all)
        # a right click on the 3D view: its two buttons above it (core/rightclick.py); not after
        # a right-drag that panned it
        rightclick.attach(self.view, lambda _hit: [reset_view, reset_all],
                          when=lambda: not self.view.moved)
        self.high = QCheckBox("High-res textures")
        self.high.setToolTip("Draw the larger pictures in client_highres.dat when it is "
                             "beside the portal dat; off, only the portal dat's own")
        self.high.setChecked(settings.load_value(K + "highres", True, cast=bool))
        self.high.toggled.connect(self._high)
        self.highlight = QCheckBox("Highlight picked part")
        self.highlight.setToolTip("Tints the picked part; turn off to judge its colours")
        self.highlight.setChecked(True)
        self.highlight.toggled.connect(self.view.set_highlight)
        self.effects_box = QCheckBox("Effects")
        self.effects_box.setToolTip("Play the Setup's particle effects - sparks, glows, smoke - "
                                    "as the game starts them when it appears; turn off to see the "
                                    "model alone")
        self.effects_box.setChecked(settings.load_value(K + "effects", True, cast=bool))
        self.effects_box.toggled.connect(self._effects_toggled)
        # the human male player body beside the model, for size: off to start,
        # remembered; greyed, saying why, until a dat with that body is read (`Shown._player_state`)
        self.player_box = QCheckBox(PLAYER_BOX)
        self.player_box.setChecked(settings.load_value(K + "playersize", False, cast=bool))
        self.player_box.toggled.connect(self._player_toggled)
        self.player_scene = None          # the player body's Scene, read once per dat (`show_player`)
        self.player_number = 0            # the newest asked for: an older answer is dropped
        self._player_state()
        # the weenie's Translucency, the model drawn with it:
        # a label and its box kept together when the row wraps
        self.trans = QDoubleSpinBox()
        self.trans.setRange(0.0, 1.0)
        self.trans.setDecimals(TRANS_DECIMALS)
        self.trans.setSingleStep(TRANS_STEP)
        self.trans.setToolTip(TRANS_TIP)
        self.trans.valueChanged.connect(self._translucency_changed)
        self.trans_label = QLabel(TRANS_LABEL)
        self.trans_label.setToolTip(TRANS_TIP)
        self.trans_label.setBuddy(self.trans)
        trans_box = QWidget()
        trans_row = QHBoxLayout(trans_box)
        trans_row.setContentsMargins(0, 0, 0, 0)
        trans_row.addWidget(self.trans_label)
        trans_row.addWidget(self.trans)
        self.pose_label = QLabel("Pose:")
        self.pose_label.setVisible(False)     # shown only for a Setup with several poses
        self.pose.setVisible(False)
        for w in (self.pose_label, self.pose, reset_view, reset_all, self.high, self.highlight,
                  self.effects_box, self.player_box, trans_box):
            row.addWidget(w)
        self.parts = PartMap(self.icon_of, fit=self.fit_parts)
        self.parts.picked.connect(self.pick_part)
        tex_b = QPushButton("Textures")
        tex_b.setToolTip("Every texture, to try on the picked surface")
        tex_b.clicked.connect(self.open_textures)
        reset_part = QPushButton("Put this part back")
        # a right click on the base's parts: the two buttons under them, acting on the part picked
        rightclick.attach(self.parts, lambda _hit: [reset_part, tex_b])
        reset_part.setToolTip("The picked part's own model and its own textures; "
                              "every other swap stays")
        reset_part.clicked.connect(self.reset_part)
        left_parts = QVBoxLayout()
        left_parts.addWidget(self.parts, 1)
        # the parts, and to their right the picked part and its textures
        # (the texture pane's head, put here once it is made, below); the
        # line between them is dragged
        parts_box = QWidget()
        parts_box.setLayout(left_parts)
        left_parts.setContentsMargins(0, 0, 0, 0)
        below = QSplitter(Qt.Horizontal)
        below.setChildrenCollapsible(False)
        below.addWidget(parts_box)
        self.part_side = below
        self.changes = QLabel("")
        self.changes.setWordWrap(True)
        # the body shown is not the one the swaps were made on: how Save gives them to it (`Shown._body_note`)
        self.body_note = QLabel("")
        self.body_note.setWordWrap(True)
        self.body_note.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.body_note.hide()
        self.changes.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.list_swaps = QCheckBox("List swaps")
        self.list_swaps.setToolTip("Below the parts, every model and texture swapped on the base")
        self.list_swaps.setChecked(settings.load_value(K + "listswaps", False, cast=bool))
        self.list_swaps.toggled.connect(lambda on: settings.save_value(K + "listswaps", bool(on)))
        self.list_swaps.toggled.connect(self.changes.setVisible)
        if not self.list_swaps.isChecked():     # hidden only: shown, it comes with its layout, not as a window
            self.changes.hide()
        row.addWidget(self.list_swaps)
        # Save as template… is a row of File; `file_rows`
        self.save_b = FileRow(QUICK_SAVE, self, self.quick_save,
                              tip="Save what is shown as a template into the mod's folder, under a name you give "
                              "and the next free ClothingBase id - the Templates tab's Save template, from here")
        # Reload from disk (F5) reads the file the look came from again; `file_rows` says
        # when there is none
        self.reload_row = FileRow(RELOAD, self, lambda: self.reload())
        self.look_file = None           # what the look shown was read from: see `_set_look_file`
        self.project_files = {}         # the project library's WCID -> the file its row was read from
        self.read_again = ""            # "Read again from <file>", put in front of the scene's line
        self.keep_framing = None        # (what was shown, its camera) kept over a reload
        lower = QWidget()
        lv2 = QVBoxLayout(lower)
        lv2.setContentsMargins(0, 0, 0, 0)
        lv2.addWidget(below, 1)
        lv2.addWidget(self.body_note)
        lv2.addWidget(self.changes)
        lower = scrolling(lower)          # a body's diagram is scrolled to, not made room for
        self.lower_scroll = lower
        # the three buttons under it are outside what scrolls, so they are always
        # whole: in the scroll they were cut at its foot on a large window (the user's desktop review, Nov 21); they wrap onto a second line when it is narrow
        buttons = Flow()
        buttons.addWidget(reset_part)
        buttons.addWidget(tex_b)
        self.part_buttons = buttons          # "Put this texture back" joins it, once the pane is made
        lower_box = QWidget()
        lbv = QVBoxLayout(lower_box)
        lbv.setContentsMargins(0, 0, 0, 0)
        lbv.addWidget(lower, 1)
        lbv.addLayout(buttons)
        # the tools above the view; the view and the parts share the column,
        # and the line between them is dragged
        upper = QWidget()
        uv = QVBoxLayout(upper)
        uv.setContentsMargins(0, 0, 0, 0)
        uv.addLayout(row)
        # one line over the view: whose look is being edited, or what to do first
        self.view_line = QLabel("")
        self.view_line.setWordWrap(True)
        loose(self.view_line)
        uv.addWidget(self.view_line)
        self._view_words()
        uv.addWidget(self.view, 1)
        self.tools = row
        centre = QSplitter(Qt.Vertical)
        centre.addWidget(upper)
        centre.addWidget(lower_box)
        centre.setStretchFactor(0, 3)
        centre.setStretchFactor(1, 2)
        self.centre_split = centre
        return centre

    def _build_donor(self):
        """The Donor model tab: the donor library, its view and parts."""
        # right: the donor to take parts from, from a library
        self.donor_mode = self._library_choice(DONOR_LIBRARIES, "donorlibrary")
        self.donor_mode.setToolTip("Which library the donors are listed from: a weenie worn on a body is shown "
                                   "worn; any other gives its Setup as the donor")
        self.donor_mode.currentIndexChanged.connect(self._donor_mode_picked)
        self.donor_note = QLabel("")
        self.donor_note.setWordWrap(True)
        loose(self.donor_note)
        self.donor_note.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.donor_note_box = scrolling(self.donor_note)
        self.donor_note_box.setFixedHeight(3 * self.donor_note.fontMetrics().lineSpacing() + 6)
        self.donor_note_box.setVisible(False)
        self.donor_find = QLineEdit()
        self.donor_find.setPlaceholderText("Search by name, WCID or hex")
        self.donor_find.textChanged.connect(lambda t: self.donor_ids.filter(t))
        self.donor_ids = Ids(self.label_of, self.matches, self.icon_of, thumb=self.thumb_of)
        self.donor_ids.favourites = self.favourites
        self.donor_list = id_list(self.donor_ids)
        self.donor_list.selectionModel().currentChanged.connect(self._picked_donor)
        self.donor_fav_tools = FavouriteTools(self.donor_ids, self.donor_list,
                                              lambda oid: self._starred(self.ids, oid))
        self.donor_view = GLView()
        self.donor_view.reach = GLView.FITTING
        self.donor_view.setMinimumSize(200, DONOR_VIEW_LEAST)
        self.donor_view.picked.connect(self.select_donor_part)
        self.donor_parts = PartMap(self.icon_of, fit=self.fit_parts)
        self.donor_parts.picked.connect(self.select_donor_part)
        self.where = QLabel("")
        self.where.setWordWrap(True)
        # what the donor is shown as: a weenie worn on a body, or that it cannot be drawn
        self.donor_said = QLabel("")
        self.donor_said.setWordWrap(True)
        self.donor_said.hide()
        # how the donor is shown, and whether a click takes its part
        self.donor_3d = QCheckBox("Show the donor in 3D")
        self.donor_3d.setToolTip("Off, the donor's view is hidden and its list and parts get the room")
        self.donor_3d.setChecked(settings.load_value(K + "donor3d", True, cast=bool))
        self.donor_3d.toggled.connect(lambda on: settings.save_value(K + "donor3d", bool(on)))
        self.donor_3d.toggled.connect(self.donor_view.setVisible)
        if not self.donor_3d.isChecked():       # hidden only: shown, it comes with its layout, not as a window
            self.donor_view.hide()
        self.auto_take = QCheckBox("Clicking a part puts it on the base")
        self.auto_take.setToolTip("Off, clicking a donor part only picks it; "
                                  "\"Put it on the base\" then takes it")
        self.auto_take.setChecked(settings.load_value(K + "autotake", True, cast=bool))
        self.auto_take.toggled.connect(lambda on: settings.save_value(K + "autotake", bool(on)))
        self.take_b = QPushButton("Put it on the base")
        self.take_b.clicked.connect(self._take_clicked)
        self.auto_take.toggled.connect(lambda on: self.take_b.setVisible(not on))
        if self.auto_take.isChecked():          # hidden only, as the view above
            self.take_b.hide()
        self.auto_take.toggled.connect(lambda _on: self._take_text())
        # a right click on the donor's parts: Put it on the base, while it is shown
        rightclick.attach(self.donor_parts, lambda _hit: [self.take_b])
        top_r = QWidget()
        rv = QVBoxLayout(top_r)
        rv.setContentsMargins(0, 0, 0, 0)
        for w in (self.donor_mode, self.donor_note_box, self.donor_find):
            rv.addWidget(w)
        rv.addLayout(self.donor_fav_tools)
        rv.addWidget(self.donor_list, 1)
        options = Flow()                  # both in sight however narrow the tab
        options.addWidget(self.donor_3d)
        options.addWidget(self.auto_take)
        rv.addLayout(options)
        low_r = QWidget()
        rv2 = QVBoxLayout(low_r)
        rv2.setContentsMargins(0, 0, 0, 0)
        rv2.addWidget(self.donor_said)
        rv2.addWidget(scrolling(self.donor_parts), 1)      # a body's diagram is scrolled to, as the base's is: it
                                                           # no longer sets the least height of the tab's lower third
        take_row = QHBoxLayout()
        take_row.addWidget(self.where, 1)
        take_row.addWidget(self.take_b)
        rv2.addLayout(take_row)
        right = QSplitter(Qt.Vertical)
        for w, stretch in ((top_r, DONOR_SHARES[0]), (self.donor_view, DONOR_SHARES[1]), (low_r, DONOR_SHARES[2])):
            right.addWidget(w)
            right.setStretchFactor(right.count() - 1, stretch)
        right.setSizes([n * 10 for n in DONOR_SHARES])      # how it opens, until a line is dragged (restored below)
        self.donor_split = right
        return right

    def _build_tabs(self, right):
        """The right-hand tabs: Donor model, Textures, Colours and Templates."""
        # the textures: what the base wears, and what to try instead
        self.tex_ids = Ids(self.texture_label, icon=self.icon_of, size=CELL)
        self.part_worn = Ids(self.worn_label, icon=self.icon_of, size=CELL, thumb=lambda k: k[3])
        # a worn part's textures as worn, in the body's colours
        self.worn_icons = {}           # (part, shown 0x05) -> QIcon
        self.part_worn.decorate = lambda k: self.worn_icons.get((k[0], k[3]))
        self.texpane = self.texture_class(self.part_worn, self.tex_ids, THUMB)
        self.part_side.addWidget(self.texpane.head)
        self.part_buttons.addWidget(self.texpane.head_back)
        self.part_side.setStretchFactor(0, 3)
        self.part_side.setStretchFactor(1, 2)
        self.texpane.find.textChanged.connect(self._fill_textures)
        self.texpane.same_size.setChecked(settings.load_value(K + "samesize", False, cast=bool))
        self.texpane.same_size.toggled.connect(lambda on: settings.save_value(K + "samesize", bool(on)))
        self.texpane.same_size.toggled.connect(self._fill_textures)
        self.texpane.chosen.connect(self._texture_chosen)
        self.texpane.picked.connect(self._worn_picked)
        self.texpane.put_back.connect(self.reset_texture)
        self.tabs = Pages()               # each page scrolls: none sets the window's least size
        self.tabs.addTab(right, "Donor model")
        self.tabs.addTab(self.texpane, "Textures")
        # a body from character creation wearing an item, in its colours
        self.wear = self.wear_class(self.label_of)
        self.wear.changed.connect(self._wear)
        self.wear.body_changed.connect(self._wear_body)
        self.wear.grid_wanted.connect(self.want_strips)
        self.worker.strips_ready.connect(self.wear.strips)
        self.worker.facts_ready.connect(self._facts)
        self.worker.facts_progress.connect(self._facts_progress)
        self.texpane.search_changed.connect(self._fill_textures)
        self.left_column.insertWidget(5, self.wear.body_box)
        self.wear.body_box.setVisible(False)
        self.tabs.addTab(self.wear, "Colours")
        # what is shown saved as a template, and the templates there are
        self.templates = self.templates_class()
        self.templates.save_wanted.connect(self.save_template)
        self.templates.open_wanted.connect(self.open_template)
        self.templates.use_wanted.connect(self.use_template)
        self.templates.new_wanted.connect(self.new_weenie)
        self.templates.to_project_wanted.connect(self.copy_to_project)
        self.templates.delete_wanted.connect(self.delete_templates)
        if self.projects is not None:
            self.projects.listen(self._projects_changed)
        self.templates.icon_of = self.icons_get
        self.tabs.addTab(self.templates, "Templates")
        self._fill_templates()

    # ---- opening ---------------------------------------------------------------
    def _place_changed(self, key):
        """A place changed in the Folders menu (or here): do what the panel's own
        button did."""
        if key == places.DAT:
            path = self.places.get(places.DAT)
            if path and path != self.dat_path:
                self.open(path)
            self._view_words()          # what to do first: set a dat, or pick a model
        elif key == places.HIGHDAT:
            # the highres dat changed: read the dat again with it, as for a new portal dat
            if self.dat_path and self.places.get(places.HIGHDAT) != ((self.index or {}).get("highres") or ""):
                self.open(self.dat_path)
        elif key == places.WEENIES:
            self._weenie_folder(self.places.get(places.WEENIES))
        elif key == places.MOD:
            self._mod_folder(self.places.get(places.MOD))

    def _say_where(self):
        """The top line: what is loaded, and where to set what is missing."""
        parts, tip = [], []
        if self.dat_path:
            parts.append("Dat: " + os.path.basename(self.dat_path))
            tip.append("Dat: " + self.dat_path)
        else:
            parts.append("No dat: set it in Folders ▸ Client portal dat")
            tip.append("No dat. Folders ▸ Client portal dat sets it.")
        n = self.names
        if n.shipped:
            parts.append(f"names from the shipped library ({n.weenies:,} weenies)"
                         + ("" if self.weenie_folder else ": Folders ▸ Other folders (optional) ▸ Weenie folder"))
        elif n.weenies:
            parts.append(f"{n.weenies:,} weenies")
        elif not self.weenie_folder:
            parts.append("no weenie folder: Folders ▸ Other folders (optional) ▸ Weenie folder")
        tip.append("Weenie folder: " + (self.weenie_folder or "none set (Folders ▸ Other folders (optional) ▸ Weenie "
                   "folder)"))
        if not self.mod_folder:
            parts.append("no mod folder: Folders ▸ Clothing mod folder")
            tip.append("Clothing mod: no folder (Folders ▸ Clothing mod folder)")
        elif not self.use_mod.isChecked():
            parts.append("mod: off")
            tip.append("Clothing mod: off; its folder is " + self.mod_folder)
        else:
            said = self.mod.get("said") or ""
            files = len(self.mod.get("ids") or ())
            parts.append(f"mod: {files:,} ClothingBase{'s' if files != 1 else ''}" if said else "mod: on")
            tip.append("Clothing mod: " + (self.mod_tip or said or self.mod_folder))
        self.loaded.say(" · ".join(parts), "\n".join(tip))

    def open(self, path):
        self.dat_path = path
        if self.places.stored(places.DAT) != path:
            self.places.set(places.DAT, path)     # heard by _place_changed: the same path, nothing more
        self._say_where()
        self.status.setText("Reading the dat's Setups, models and textures…")
        self.want_templates_folder.emit(self.templates_dir())      # templates too
        self.want_mod.emit(self.mod_in_use())     # read with the dat, before it is shown
        self.open_dat.emit(path, self.places.get(places.HIGHDAT))

    def _indexed(self, index):
        self.index = index
        self.textures = {t[0]: t[1:] for t in index["textures"]}
        self.facts = None
        self._fill_fx_tables()
        self._mode()
        self._donor_mode()
        said = (f"{len(index['setups']):,} Setups, {len(index['gfx']):,} models, "
                f"{len(index['textures']):,} textures")
        if index["refused"]:
            said += f"; {index['refused']} Setups would not read"
        said += ("; high-res pictures from " + os.path.basename(index["highres"])
                 if index["highres"] else "; no highres dat: " + places.hint(places.HIGHDAT))
        self.status.setText(said)
        self.thumb_dir = index["thumbs"]
        self.thumbs, self.icons, self.asked = {}, {}, set()
        self.wear.set_index(index.get("bodies", []), index.get("clothing", {}))
        self._player_state()              # another dat: its own player body, read again if ticked
        self._show_mod(index.get("mod") or self.mod)
        if self.pending_wear is not None:
            self.wear_item(self.pending_wear)
        if getattr(self, "pending_file", None):          # a look file asked for before the dat was read
            path, self.pending_file = self.pending_file, None
            self.show_file(path)
        self._say_where()
        self.want_names.emit(self.weenie_folder)

    def edit_rows(self):
        """Edit's rows: none here; Undo and Redo are the Appearance editor's tab's (`apptab.py`)."""
        return []

    # ---- closing ---------------------------------------------------------------
    def _shutdown(self):
        if self.thread.isRunning():
            self.stop.emit()
            self.thread.quit()
            self.thread.wait()
        if self.shelf_thread.isRunning():
            self.shelf_thread.quit()
            self.shelf_thread.wait()

    def closeEvent(self, event):
        self.thumb_timer.stop()
        self.stop_picked()
        self.stop_effects()
        self.thumbnailer.close()
        self.view.release_gl()
        self.donor_view.release_gl()
        self._shutdown()
        super().closeEvent(event)
