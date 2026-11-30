"""The AoE Hot Spots Generators page's words and the small pieces its parts share: the labels and tips,
the colours of the rings, `Fit` (what `fitted` worked out), and the form's note and number boxes.

Moved out of `patterns.py` as it was; `patterns.py` imports every name again."""
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QDoubleSpinBox, QLabel, QSpinBox

from core.encounter import patterns as PT
from core.roomy import loose


PATTERNS_TAB = "AoE Hot Spots Generators"      # his name for the tab, Nov 22
# colours of the rings in the drawing, in turn: readable on light and dark alike
RING_COLOURS = ("#e4572e", "#f3a712", "#29a19c", "#4c6ef5", "#b05cc9", "#7a9e2e")
TIP_WIDTH = ("How far across one spot hurts, in metres: twice the hot spot's touch radius. It is filled "
             "in from the hot spot's shape when that is known; type another to space the spots yourself.")
TIP_OVERLAP = "How much each spot reaches over the next, so no gap is left between them."
OVERLAP_UNUSED = ("Not used while Spacing is \"Fewest spots with no safe place\": the spacing is worked out from "
                  "how far the shape that hurts reaches a player. Choose \"By overlap\" to set it here.")
TIP_STEP = "Seconds from one {one} appearing to the next."
TIP_LASTS = "Seconds from the first {one} appearing until everything goes at once."
TIP_TURNED = ("Degrees the whole pattern is turned, clockwise as seen from above: 90 puts what points north "
              "pointing east.")
TIP_TURN = ("Seconds the windmill takes to turn once. It turns in steps: each step moves a blade's tip about "
            "one spacing, and the line below says how many steps a turn makes and how long each lasts.")
# the form's words for each shape: the count box, the delay, how long it lasts, the behaviour's row and its two
COUNT_WORDS = {PT.RING: "Rings", PT.SQUARE: "Squares", PT.CROSS: "Arm length (spots)",
               PT.WINDMILL: "Blade length (spots)"}
COUNT_TIPS = {PT.RING: "How many rings, each larger than the one before",
              PT.SQUARE: "How many squares, each larger than the one before",
              PT.CROSS: "How many spots long each arm is: it grows outward a spot at a time",
              PT.WINDMILL: "How many spots long each blade is"}
STEP_WORDS = {PT.RING: "Seconds between rings", PT.SQUARE: "Seconds between squares",
              PT.CROSS: "Seconds between steps"}
LASTS_WORDS = {PT.RING: "Lasts (seconds from the first ring)", PT.SQUARE: "Lasts (seconds from the first square)",
               PT.CROSS: "Lasts (seconds from the first step)", PT.WINDMILL: "Runs for (seconds from the first step)"}
BEHAVIOUR_WORDS = {PT.RING: ("The rings", "Rings stay", "One ring at a time"),
                   PT.SQUARE: ("The squares", "Squares stay", "One square at a time"),
                   PT.CROSS: ("The arms", "The arms lengthen", "A spot runs out along each arm")}
TIP_PLAY = ("Play the pattern as the server runs it, or pause to see every ring at once, coloured by when it "
            "appears")
REACH_COLOUR, SAFE_COLOUR = "#c0392b", "#1f9d55"    # the reach's dotted ring; a safe place's mark
SEEN_COLOUR, SEEN_ALPHA = "#7b61c9", 60             # what is seen: one pale area from above, a dashed outline from the side
HURTS_KEY, PLAYER_COLOUR = RING_COLOURS[0], "#2563eb"   # what hurts (the side view, the key); a player from the side
KEY_WORDS = (f'<span style="color:{RING_COLOURS[0]}">&#9632;</span> hurts &nbsp;'
             f'<span style="color:{SEEN_COLOUR}">&#9632;</span> is seen &nbsp;'
             f'<span style="color:{PLAYER_COLOUR}">&#9632;</span> a player')
PLAYER_TALL = 1.8                                   # metres: the player drawn from the side
HURT_COLOUR, SAFE_EDGE = "#e02424", "#16a34a"       # the player's edge: hurt where it stands, or safe
PLAY_TICK = 100        # ms between the drawing's steps while it plays a pattern
WIDER = "Players standing in the picture but outside the part that hurts take no damage."
BY_OVERLAP_WORDS = "By overlap"
FEWEST_WORDS = "Fewest spots with no safe place"
TIP_SPACING = ("By overlap: spots the spot width less the overlap apart. Fewest spots with no safe place: the widest "
               "spacing at which a player standing anywhere inside the pattern is hurt, worked out from how far "
               "the shape that hurts reaches a player's body; it covers the same ground as by overlap.")
# the form's four steps and the two ways of step 2: a graphic, its hot spot made to fit it; or his own
STEP_HEADS = ("1. Damage and how it starts", "2. What each spot is", "3. The pattern")
SPOT_FIT, SPOT_MINE = "fit", "mine"
CHOICES = {SPOT_FIT: "A graphic, with a hot spot that fits it",
           SPOT_MINE: "Prebuilt Hotspot"}
CHOICE_TIPS = {
    SPOT_FIT: ("Each spot is a graphic players see, and the part that hurts is made as wide as its picture: "
               "the graphic itself when its own touch shape is about as wide (the project's own copy, type HotSpot "
               "with the damage above, IsHot, ReportCollisions and Ethereal, no Visibility; the picked weenie is "
               "not changed), else an unseen hot spot under it whose Setup has the nearest touch shape in the "
               "dat."),
    SPOT_MINE: "Each spot is a weenie of yours (or Base ACE's) that already hurts, used as it is: its own damage."}
FROM_LIST = "Choose from the list…"
MINE_DAMAGE = "The damage, the tick and the message are your weenie's own."
# an effect laid down only while moving (touchshapes.moving_only) is left out of the Graphics list; a weenie already naming one is said, not changed
MOVING_NOT_LISTED = ("Its graphic is an effect seen only while the thing carrying it moves: in game nothing of it "
                     "shows on a hot spot, which stands still, so the Graphics list leaves it out. Pick another for "
                     "the spots.")
NO_GRAPHIC = "Pick a graphic: Choose… under What each spot is. A hot spot is made to fit it."
USE_GRAPHIC = "Use this graphic"
TIP_USE_GRAPHIC = ("Make the selected Setup each spot's graphic: written as a new weenie of the project with the "
                   "pattern's other files, seen, and hurting by itself only when its own touch shape fits its "
                   "picture (as a double click on the row does). A single click only shows it in 3D.")
TOUCH_TAB = "Graphics"           # the list of Setups with a touch shape, "labeled graphics"
BACK = "Back to the picked graphic"
GRAPHIC_NO_DAT = "No dat: to see the graphic, {hint}."
NO_DAT = "No portal dat: nothing can be fitted to a picture. To list every touch shape, {hint}."
FROM_LIBRARY = ("{n:,} Setups from the toolkit's library of graphic sizes ({shaped:,} with a touch shape), built from "
                "{dat}. To read your own, {hint}.")
FROM_DAT = " (measured from your dat)"   # the picture's width, said only when not the library's
READING = "Reading the touch shapes from the dat…"
TIP_TOUCH_LIST = ("Every Setup in the portal dat that shows something or can touch, by its touch size (the largest "
                  "radius of its spheres and cylinders), those with no touch shape of their own last. Select one to "
                  "see it in the 3D view. A hot spot under a graphic is chosen by itself from the round ones, the one "
                  "nearest the picture's width.")
NO_SHAPE_SIZE = "No touch shape"
SHOWS_WORDS = {"model": "a model", "effect": "an effect only", "nothing": "nothing (unseen)", None: ""}
TIP_START = ("From a signal: you place the building block, and it starts when it hears the signal you name.\n"
             "As it appears: it starts as soon as a generator makes its run (\"<Name> Run\") - a boss with a row "
             "for it and a Generate emote. Placed straight into a landblock it never starts.")
TIP_STOP = ("Anything on the same landblock that sends this signal, within the start signal's reach of the pattern, "
            "ends it at once: everything it made goes, and it can be started again. Made from the pattern's name.")
TIP_RUNS = ("Once, then done: it runs through one time, everything it made goes, and it waits until it is started "
            "again.\nKeeps going until stopped: when it ends it begins again within a second, over and over, until "
            "its stop signal.")


_UNKNOWN = object()
STOCK_SETUP = PT.SETUPS[0][0]       # the stock ball, 1 m across: the hot spot until a fit can be made


class Fit:
    """What `PatternPage.fitted` worked out: `one` the graphic is its own hot spot, else `setup`
    the hot spot's Setup (the fitted one, or the stock ball while `why` says nothing could be
    fitted: "no dat", "measuring", "draws nothing", "unread" or "none"); `target` the picture's
    width fitted to, `own` the graphic's own touch width, `width` the part that hurts, `match`
    the dat's row chosen."""

    def __init__(self, target=0.0, setup=None):
        self.target, self.setup = target, setup
        self.one, self.own, self.width, self.match, self.why = False, None, None, None, ""


def _note(text=""):
    """A note under a field: dim, wrapped, as wide as the form, its whole wording on hover."""
    lab = loose(QLabel(text))
    lab.setWordWrap(True)
    lab.setForegroundRole(QPalette.PlaceholderText)
    return lab


def _said(lab, text, whole=None):
    """A note's words, as short as they can be said, and the whole on hover."""
    lab.setText(text)
    lab.setToolTip(text if whole is None else whole)


def _spin(lo, hi, value, step=1.0, decimals=None, tip=""):
    s = QSpinBox() if decimals is None else QDoubleSpinBox()
    if decimals is not None:
        s.setDecimals(decimals)
        s.setSingleStep(step)
    s.setRange(lo, hi)
    s.setValue(value)
    s.setToolTip(tip)
    return s
