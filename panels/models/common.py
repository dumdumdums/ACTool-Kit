"""The Appearance editor's shared words, sizes, library keys and small helpers, and
`Elided`, the one-line status label. Moved from view.py as they were.
"""
import os
from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QLabel, QSizePolicy
from core.dat import effectlib, modjson
from core.weenie import appearance as looks


K = "models/"
NO_EDITS = ({}, {}, [], {})      # ModelsPanel._edits with nothing changed
ICON = 48
THUMB = 96
ROW = QSize(10, ICON + 4)
BASE, DONOR = "base", "donor"
PLAYER = "player"                 # the player body shown beside the base for size (`Shown.show_player`)
# The human male player body stood beside the model for size: the
# Setup (PropertyDataId 1) of Base ACE's weenie 1 "Clay", class `human`, the human male as Make base
# weenie takes it (docs/Appearance editor.md, "Decided"). Read from the toolkit's own Base ACE library
# (core.baselib; ACE-World-16PY 8bcf8f5, "Database/3-Core/9 WeenieDefaults/SQL/Creature/Human/
# 00001 Clay.sql": `VALUES (1,   1, 0x02000001) /* Setup */`).
PLAYER_SETUP = 0x02000001
PLAYER_BOX = "Show a player for size"
PLAYER_TIP = ("Stand the human male player body (Setup 0x02000001, Base ACE's 1 Clay) beside the model, "
              "at its true size, feet on the same ground and facing the same way. Only to judge size: "
              "it is never part of the look and nothing of it is saved")
# the weenie's Translucency, PropertyFloat 76. ACE sends it in the object's physics description when set and at least 0.001
# (WorldObject_Networking.cs:385-389, 504); unset is 0, opaque (PhysicsGlobals.cs:19); 1 is not drawn
# (Physics/PhysicsPart.cs:142-146). Three places, as the weenie tab shows a float's figures.
TRANS_LABEL = "Translucency:"
TRANS_DECIMALS = 3
TRANS_TIP = ("The weenie's Translucency (PropertyFloat 76): 0 is solid, as an object with none is drawn; "
             "towards 1 more see-through; 1 is not drawn at all. The model here is drawn with it. "
             "Opened from a weenie, Save puts it on the weenie when changed; otherwise it only previews. "
             "How the game client draws it is to be tried in game")
TRANS_STEP = 0.05
PLAYER_NO_DAT = "Needs the client dat to draw the player body: set it in Folders ▸ Client portal dat"
PLAYER_NOT_IN_DAT = "This dat has no player body to draw: Setup 0x02000001 is not in it, or would not read"
THUMB_ROLE = Qt.UserRole + 1          # the id whose thumbnail a row shows

# the libraries a list shows, in the order offered; the raw lists by
# id last. A weenie row's key is its WCID with the library it came from above it.
CREATURES, GEAR, OBJECTS = looks.CREATURES, looks.GEAR, looks.OBJECTS
PROJECT, ANIMATED = "project", "animated"
EFFECT_SETUPS = "fxsetups"      # Setups the shipped graphic sizes library says show an effect only
ALL_SETUPS, ALL_WEARABLES, ALL_MODELS = "setups", "wearables", "models"
# the effect libraries
FX_KINDS, FX_SCRIPTS, FX_EMITTERS = "fxkinds", "fxscripts", "fxemitters"
# How the Donor model tab opens: the shares of its height, in percent, of the list of weenies
# with its tools, the donor's 3D view and the parts under it. The view's least height is low enough to let it
# be a quarter of the tab at its smallest, where it was 200 and the view took most of the tab; and the parts'
# body diagram scrolls in its third, where it set that third's least height to 377 with a player's body shown.
DONOR_SHARES = (45, 25, 30)
DONOR_VIEW_LEAST = 90
EFFECT_LIBRARIES = (FX_KINDS, FX_SCRIPTS, FX_EMITTERS)
BASE_LIBRARIES = (CREATURES, GEAR, OBJECTS, PROJECT, ANIMATED, EFFECT_SETUPS, FX_KINDS, FX_SCRIPTS, FX_EMITTERS,
                  ALL_SETUPS, ALL_WEARABLES)
DONOR_LIBRARIES = (CREATURES, GEAR, OBJECTS, PROJECT, ANIMATED, EFFECT_SETUPS, ALL_SETUPS, ALL_MODELS)
WEENIE_LIBRARIES = (CREATURES, GEAR, OBJECTS, PROJECT)
LIBRARY_WORDS = {CREATURES: "Creatures", GEAR: "Armor/Weapons", OBJECTS: "Objects",
                 ANIMATED: "Animated Setups", EFFECT_SETUPS: "Effect Setups", ALL_SETUPS: "All Setups (by id)",
                 ALL_WEARABLES: "All wearables (by id)", ALL_MODELS: "All models (by id)",
                 FX_KINDS: "Effects: kinds", FX_SCRIPTS: "All effect scripts (by id)",
                 FX_EMITTERS: "All emitters (by id)"}
BASE_KEY, PROJECT_KEY, KIND_KEY = 1 << 32, 2 << 32, 3 << 32     # KIND_KEY | an effect kind
WCID_MASK = (1 << 32) - 1
NO_PROJECT = "Project: none chosen"
PICK_PROJECT = ("No project is chosen. Pick one in the Project menu at the top of the window: "
                "its weenies are then listed here.")
PLAY_RATE = 30                        # frames a second
NOTHING_CHANGED = "Nothing was changed"
OWN_TABLE = "The model's own"          # the effect table drop-down's first entry
NO_TABLE = ("This model has no effect table: its weenie names no PhysicsEffectTable and its Setup no "
            "default one. Pick one under \"Effect table\" to try its effect kinds on it.")
NO_TABLE_ALONE = ("Nothing is shown. Pick an effect table under \"Effect table\" to list its effect "
                  "kinds: they play alone at the origin.")
NO_EFFECT_SETUPS = ("The toolkit's library of graphic sizes lists no Setup that shows an effect only (it ships empty "
                    "until it is built from a dat).")
NEEDS_DAT = "No dat is set: the row is listed from the toolkit's library, but drawing it needs the dat."
NO_SCRIPTS = "This dat has no effect scripts."
NO_EMITTERS = "This dat has no emitters."
NO_EFFECTS = effectlib.Index(None)     # before a dat is read
MORE = "\x00"        # in an effect's sentence: what follows is for the tooltip, not the line
CANNOT_NAME = ("Content cannot name an effect script or an emitter itself - only an effect kind, which "
               "the object's effect table turns into a script.")


def project_words(name):
    """The project library's name on screen: it names the project shown."""
    return f"Project: {name}" if name else NO_PROJECT


def mod_file_ids(folder):
    """The ids the files in the mod's json folder are named for, read or not:
    none of them is free for a new ClothingBase. Names only; nothing is opened."""
    out = set()
    try:
        names = os.listdir(modjson.json_dir(folder)) if folder else []
    except OSError:
        names = []
    for name in names:
        if name.lower().endswith(".json"):
            try:
                out.add(int(name[:-5], 16))
            except ValueError:
                pass
    return out


def is_effect(key):
    """A row of the effect libraries: a kind, an effect script or an emitter."""
    return key >> 32 == KIND_KEY >> 32 or (key >> 32 == 0 and key >> 24 in (0x32, 0x33))


QUICK_SAVE = "Save as template\u2026"           # File's row

class Elided(QLabel):
    """One line cut short at its end to the width it is given, the whole of it in
    the tip: its words never set how narrow the panel can be."""

    def __init__(self, text=""):
        super().__init__()
        self.whole = ""
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.setMinimumWidth(1)
        self.setFixedHeight(self.fontMetrics().lineSpacing() + 6)
        self.say(text)

    def say(self, text, tip=None):
        self.whole = text
        self.setToolTip(tip if tip is not None else text)
        self._fit()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()

    def _fit(self):
        self.setText(self.fontMetrics().elidedText(self.whole, Qt.ElideRight, max(self.width(), 1)))
