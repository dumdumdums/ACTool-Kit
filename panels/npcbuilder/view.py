"""The NPC Builder: the look of an NPC of any race, saved as one new NPC weenie.

"Want to
build a custom face every time, have the ability to allow for generic 'random' spawn
features, also a random button that randomizes features." So every part of the face
is chosen and kept by default; each can be ticked "Random feature on spawn" (his
words for it), which writes nothing for it and leaves it to the server; "Randomise"
picks features here for him to keep or change. Every race in the dat but the Olthoi
player races. Colours are the race's own sets and shades. What each choice writes,
and the ACE source behind it, is in `core/npc.py`.

The layout:

* **Who**, over the 3D view: folded, one line - the name, the WCID and "Details";
  open, the class name, WCID, level, the stock NPC its stats are copied from, the
  creature type it gets, and whether it can be attacked, talked to or handed items.
* **The body strip**, over the tabs on the right: race, as square buttons with a picture
  of the race under its name, and male or female. Every tab follows it, so
  it is always shown.
* **The tabs**: Look - the
  steps in order, each a titled block in one column that scrolls beside the 3D view:
  1 · Body (the size, the stats, the race's bodies) or a Gear Knight's 1 · Head (its
  "Head:" row, another race's head on a Gear Knight, plating.py), 2 · Face (head and
  hair style, eyes, nose and mouth, each a grid of pictures in a frame of its own, the
  frames divided by bars that drag - the grid scrolling in itself) or a
  Gear Knight's 2 · Plating (plating.py: its plating parts, each a texture of its own,
  in the NPC's look file), 3 · Colours (colours.py: skin, hair and eyes a box each,
  picked and split as the Gear Knight Creator does it - the race's colours or any
  palette in the dat, and "Split this band" into pieces, each with a colour of its own,
  saved as a look file of the NPC's own); Clothes
  (clothes.py), Actions (npcaction.py), Save (the SQL it will write, "Save as a new NPC" and
  "Open in the Weenie panel"), Many (many.py: many NPCs at once from this one, each
  with its own name, WCID and quest name) and Advanced (advanced.py: the advanced emote
  editor - any weenie's emotes as an outline, everything editable; the Weenie panel and
  Encounters' Quest builder open a weenie in it through the hand-off).

**Where the code is** (the Landblock editor's split, #446, and the Weenie panel's,
the Project panel's and the Appearance editor's, #458-#460, the pattern). This file
holds `NpcBuilder` - its signals, `__init__` (every hook a test replaces: `confirm`,
`ask_from_picks`), the unsaved work told to the shell, `showEvent` and the panel's room
(`_fit_tabs`, `eventFilter`, `resizeEvent`, `changeEvent`) - and `build`. Its other
methods are in mixins beside it, each one job, moved whole and unchanged, and listed
first among its bases: `window.py` (`Window`: the two columns, the Who box, the body
strip, the Clothes and SQL tabs, the tab changed, File's and Edit's rows), `looktab.py`
(`LookSteps`: the Look tab's steps, the Face step's frames and bars, the swatches),
`reading.py` (`Reading`: the worker started and stopped, the dat and the stock NPCs
read, the Folders menu's places and the project followed), `filling.py` (`Filling`: the
race buttons, male and female, the bodies, the face's grids and the stats list filled),
`pictures.py` (`Pictures`: the grids' and race buttons' pictures asked for and put in,
and those kept on disk), `clicks.py` (`Clicks`: what a click or a typed value does),
`showing.py` (`Showing`: the 3D view, the Who box and the SQL tab brought up to date,
and the weenie made from the picks), `sqltyped.py` (`SqlTyped`: typing in the SQL tab
read back) and `saving.py` (`Saving`: the look file's id, the saves, a new NPC, the
Quest builder's NPC, Put NPC on server, Open in the Weenie panel). The words, sizes and
small helpers (`_DownOnly`, `_Panes`, `_Grip`, `_swatch`, ...) are `common.py`. Every
name they define is imported here too, so `panels.npcbuilder.view` still answers for each.

**Where the work happens.** The dat and the base ACE library are read on the
panel's own worker (`worker.py`): character creation with its palettes once a dat,
the stock NPCs once a run. Everything after that is plain values: a click changes
the face (a dict, `core.npc`), and the look, the rows and the SQL are worked out
from it on the window thread in a few milliseconds. The 3D view is core.look3d's,
whose shared worker builds the picture (the look is sent "built", core.dat.scenes).
One stock weenie is parsed on the window thread when its stats are first wanted.

Nothing with a least size of its own goes straight into the window: each tab's page
scrolls, rows of buttons wrap (`core.roomy.Flow`), drop-downs are cut short, and the two
columns stack where the window is narrower than both (`_Panes`).
"""
import os
import random
import re
import time
from types import SimpleNamespace

from PySide6.QtCore import QBuffer, QByteArray, QEvent, QIODevice, QSize, QThread, Qt, QTimer, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout,
                               QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
                               QScrollArea, QSizePolicy, QSpinBox, QSplitter, QStyle, QVBoxLayout, QWidget)

from core.fileact import FileRow, changed, offer
from core.filemenu import hint
from core.pathsay import said as native
from core import npc, npcanekshay, npcaction, npcpics, npcplating, npcsplit, npcsql, settings
from core import places as P
from core.look3d import LookView
from core.dat import dress, modjson, tailor
from core.enums._generated import ENUMS
from core.roomy import Beside, Flow, Pages, loose, narrow
from core.sqledit import SqlEditor
from core.weenie.identity import clean_class_name, suggest_class_name
from core.weenie.sqlwrite import WeenieWriter

from .advanced import AdvancedTab
from .colours import ColoursTab
from .plating import PLATING_BLOCKS, PlatingTab
from .roll import RollBlock
from .views import VIEW_LEAST, ViewsRow
from .looks import SavedLooks
from .npcaction import NpcActionTab
from .npcactiontemplates import NpcActionTemplates
from .many import ManyTab
from .clothes import ClothesPage
from .grid import PictureGrid, RaceButton, SideBySide, pixmap_of
from .worker import RACES, Worker
from .common import (K, NO_DAT, READING, GIVE_NAME, SQL_HINT, SQL_ON, SQL_NOT_READ, SQL_READ_ONLY, FROM_PICKS,
                     KEPT, REPLACED, WCID_TYPED, FIXED_TYPED, LOOK_TYPED, STATS_EDITED, RACE_TYPED,
                     RANDOM_TYPED, SWATCH, STRIP_CELL, HEAD_CELL, HEAD_ROWS, STRIP_ROWS, MOUTH_ROWS, RACE_PIC,
                     FACE_BAR, SQL_TAB, SAVE_NPC, SAVE_NEW, PUT_NPC, LOOK_TAB, CLOTHES_TAB, STEP_MARGIN, GRIP,
                     RANDOM, ASK_MS, _DownOnly, _Panes, _Grip, _words, _template_words, _clear, _swatch,
                     _no_time, _listed)
from .clicks import Clicks
from .filling import Filling
from .looktab import LookSteps
from .pictures import Pictures
from .reading import Reading
from .saving import Saving
from .showing import Showing
from .sqltyped import SqlTyped
from .window import Window


def build(services):
    return NpcBuilder(services)


class NpcBuilder(Window, LookSteps, Reading, Filling, Pictures, Clicks, Showing, SqlTyped, Saving,
                 AdvancedTab, ManyTab, NpcActionTab, NpcActionTemplates, SavedLooks, RollBlock, ViewsRow, PlatingTab,
                 ColoursTab, QWidget):
    RANDOM_WORDS = RANDOM
    looked = Signal(object)        # the look sent to the view (for tests)
    want_open = Signal(object)
    want_stock = Signal(object)
    want_pictures = Signal(object)
    want_palettes = Signal(object)
    want_sets = Signal(object)
    want_textures = Signal(object)
    want_counts = Signal(object)
    pictures_shown = Signal(str)   # a grid's pictures have been put in (for tests): its kind

    def __init__(self, services):
        super().__init__()
        self.services = services
        self.places = services.get("places")
        self.projects = services.get("projects")
        if getattr(self.projects, "hold", None) is not None:
            from .many import HOLD_KEY
            self.projects.hold(HOLD_KEY, self.many_held_wcids)    # a batch's numbers not saved, for every panel
        self.handoff = services.get("handoff")
        self.lookups = services.get("lookups")
        self.cat = None            # core.npc.catalogue of the dat read
        self.names = {}            # {Setup: SetupConst name}
        self.dat_read = None       # the dat the catalogue is of
        self.stock = None          # core.npc.stock_npcs, once read
        self.stock_weenies = {}    # WCID -> its parsed Weenie, read when first wanted
        self.types = {}            # {heritage: {CreatureType or None: stock NPCs}}, with the stock
        self._stats_for = None     # the (race, sex) the stats list was last filled for
        self.race = self.sex = self.face = None
        self.rng = random.Random()
        self.saved_path = None
        self.saved_here = None     # (path, WCID) of the file the NPC on screen was saved to: a further "Save" writes it again
        self.saved_look = None     # (ClothingBase id, name, race id, sex id) of the look file the last save wrote
        self.for_quest = None      # {"quest", "project"}: the NPC being made is for the Quest builder's quest
        # the question before the mod's folder is written to: never one that can be turned off
        self.confirm = lambda title, text: QMessageBox.question(
            self, title, text, QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes
        self.asked = {"open": 0, "stock": 0}
        self.number = 0
        self.filling = False       # controls being set from the face: their signals do nothing
        self.class_typed = False   # the class name was typed by hand
        self.typed = npcsql.Typed()  # what typing in the SQL tab keeps over the picks (core/npcsql.py)
        self._typed_said = []      # what the last typing, or a pick since, said of it
        self._sql_key = None       # the SQL as last read from typing, the time taken out: the box is left as typed
        self._sql_applying = False  # typing being read back into the picks: the box is not written meanwhile
        # "From the picks" with something kept as typed: asked first (a test puts its own answer here)
        self.ask_from_picks = lambda text: QMessageBox.question(
            self, FROM_PICKS, text, QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes
        self.read_said = ""        # why the dat gave no races, when it did not
        self.stock_said = ""
        self.body_choices = []
        self._shown_for = {}       # what each row of buttons was last made for
        self._thread = self._worker = None
        self._stock_thread = self._stock_worker = None   # the stock NPCs' own (_ensure_worker)
        self.pic_asked = {}        # kind -> the number of the newest pictures asked for
        self._pictures_for = {}    # part -> what its grid's pictures were asked for
        self.thumbnailer = None    # core.view3d.Thumbnailer, made when the first head is drawn
        self.race_pics = {}        # (dat, race) -> its button's QPixmap, once the worker has built it
        # the finished pictures kept on disk (core/npcpics.py): read with the dat by the worker
        self.kept, self.kept_key, self.kept_dat = {}, None, None
        self._stock_later = False  # the stock NPCs waiting until the pictures are asked (showEvent)
        self._entries = {}         # (kind, value) -> the entry key of the picture asked for it
        self.kept_root = settings.cache_dir("npc pictures", make=False)
        self.keep_timer = QTimer(self)
        self.keep_timer.setSingleShot(True)
        self.keep_timer.setInterval(400)
        self.keep_timer.timeout.connect(self._write_kept)
        self._colours_state()      # the Colours step's (colours.py)
        self._plating_state()      # the Plating step's and the head's (plating.py)
        self._roll_state()         # the Roll block's ticks and its Undo (roll.py)
        self._looks_state()        # Saved looks, beside Roll (looks.py)
        self._action_state()         # the Actions tab's (npcaction.py)
        self._templates_state()    # its quest templates (npcactiontemplates.py)
        self._new_base = None      # `_new_key()` when the panel began or the last NPC was saved
        self._many_state()         # the Many tab's (many.py)
        self._advanced_state()     # the Advanced tab's (advanced.py)
        self.pic_timer = QTimer(self)
        self.pic_timer.setSingleShot(True)
        self.pic_timer.setInterval(ASK_MS)
        self.pic_timer.timeout.connect(self._ask_pictures)
        self._build_ui()
        if self.places is not None:
            self.places.listen(self._place_changed)
        if self.projects is not None:
            self.projects.listen(self._project_changed)
            if hasattr(self.projects, "watch_scans"):   # a save in any panel (`Projects.wrote`): the number follows
                self.projects.watch_scans(self._folder_told)
        if services.get("unsaved") is not None:       # an NPC open for editing (npcaction.py), emotes (advanced.py)
            services["unsaved"].register("NPC Builder", self.all_unsaved, self.save_all_unsaved,
                                         self.discard_all_unsaved)
        # File's rows follow the tab
        offer(services, "npcs", self.file_rows, self.all_unsaved, self.edit_rows)
        if self.handoff is not None:                  # a weenie sent to the advanced emote editor
            self.handoff.accept_emotes(self.emotes_sent)
            self.handoff.accept_new_npc(self.new_npc_for)   # the Quest builder's "New NPC…"
        app = QApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.stop)
        self._refresh_all()

    # ---- unsaved work: the Actions tab's NPC open for editing, and the Advanced tab's emotes ----
    def all_unsaved(self):
        return self.new_unsaved() + self.many_unsaved() + self.unsaved_work() + self.adv_unsaved()

    def save_all_unsaved(self):
        return (self.new_save_unsaved() + self.many_save_unsaved() + self.save_unsaved()
                + self.adv_save_unsaved())

    def discard_all_unsaved(self):
        self.new_discard()
        self.many_discard()
        self.discard_unsaved()
        self.adv_discard()

    # the NPC being made on the Look, Clothes and Actions tabs: what would be saved
    # (the weenie as written, with the WCID and the time taken out) against what it was when
    # the panel began or the last NPC was saved
    def _new_key(self):
        """What the NPC being made would be saved as, or None when it cannot be told."""
        if self.face is None or self.cat is None:
            return None
        try:
            cid = 1 if self.has_look_file() else None
            text = WeenieWriter(self.lookups, strict=False).write(self.make(0, cid))
        except Exception:                 # noqa: BLE001 - nothing to compare: nothing is reported
            return None
        return re.sub(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d", "", text)

    def new_unsaved(self):
        if self.editing is not None or not self.name.text().strip():
            return []
        key = self._new_key()
        if self._new_base is None:
            self._new_base = key
        if key is None or key == self._new_base:
            return []
        n = self.typed.count()
        kept = f" ({n} row{'s' if n != 1 else ''} kept as typed in the SQL tab)" if n else ""
        if self.saved_wcid() is not None:           # saved already: it has changes since, it is not new
            return [f"{self.name.text().strip()} has changes not saved{kept}"]
        return [f"a new NPC, {self.name.text().strip()}, not saved{kept}"]

    def new_save_unsaved(self):
        if not self.new_unsaved():
            return []
        if self.save_again() is None:
            return [f"a new NPC, {self.name.text().strip()}: " + (self.saved.text() or "not saved")]
        return []

    def new_discard(self):
        self._new_base = self._new_key()

    def showEvent(self, event):
        super().showEvent(event)
        dat = self._dat()
        if dat and dat != self.dat_read and not self.asked["open"]:
            self._ask("open", {"dat": dat})
            # the stock NPCs (every Base ACE weenie read, seconds) are asked once the pictures
            # are: on the one worker they would otherwise come first and the pictures wait
            self._stock_later = True
        if not self._stock_later:
            self._ask_stock()
        self._refresh_all()

    # ---- room ------------------------------------------------------------------------
    def _fit_tabs(self):
        """Give the tabs the room their widest page needs, so no page scrolls sideways at
        the panel's least width: each page's own least width, measured with what it shows
        now, plus the scroll area's frame and its vertical bar."""
        pages = (self.look_page, self.clothes_page, self.action_page, self.save_page, self.many_page, self.adv_page)
        need = max(p.minimumSizeHint().width() for p in pages)
        bar = self.style().pixelMetric(QStyle.PM_ScrollBarExtent)
        want = need + bar + 2 * self.tabs.style().pixelMetric(QStyle.PM_DefaultFrameWidth) + 8
        if self.tabs.minimumWidth() != want:
            self.tabs.setMinimumWidth(want)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.LayoutRequest and (obj is self.look_page or obj is getattr(self, "action_page", None)):
            # the Actions tab too: a quest's rows are wider than talk's (on Windows, Shared with the
            # fellowship set the tabs 36 pixels wider, Nov 27), and nothing else fitted them for it
            self._fit_soon.start()
        elif obj is self.face_split and event.type() == QEvent.LayoutRequest:
            # a frame shown or hidden: the splitter works out its own least and most height again,
            # over the one set here (QSplitter's recalc), so it is set again after
            QTimer.singleShot(0, self._fit_face)
        return super().eventFilter(obj, event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        QTimer.singleShot(0, self._fit_face)       # the eyes and nose may now lie side by side, or not
        QTimer.singleShot(0, self._fit_part_list)  # the plating's parts beside the tiles, or under them

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.FontChange:
            self._fit_tabs()
            self._fit_race_buttons()
            if self.adv_tree is not None:            # the outline's tags are drawn in the font's size
                self._adv_fill(keep_boxes=True)
