"""The composer: an item's icon built from its layers, as the game stacks them.

One row per layer, bottom to top as core.dat.iconlayers orders them. Each
takes an image id typed in; the effect is a choice from the dat's own
UIEffectIcons table, and is not drawn as a layer: it colours the white of the
icon and overlay (core.iconstack). The result is drawn at the size the game draws it and
enlarged beside it.

One image layer at a time is the one being picked for - the radio button at
the start of its row, the icon layer to begin with. While the Compose tab is
showing, every icon clicked or arrowed to in the grid goes into that layer, so
clicking through the grid previews each one in place. A re-click counts too,
so an icon selected before the layer was chosen can still be put in it.

The right pane's Layers heading (`ontab.py`, `icontab.py`) holds the rows: Clear all under the
result, and at the foot "From this weenie" and "Put on this weenie", which ask the tab itself
(`fetch` and `put`, the tab's own methods, handed over by the shell's maker).

On the Icon Editor's tab of its own (`icontab.py`, `alone`; step 11, piece 2) there is no weenie: the
two are greyed, each with a tip, and a small line under them says why (`ALONE_LINE`).

Everything here is a handful of 32x32 images, so it is all done on the GUI
thread as the layers change: the grid's work is on its thread because there
are 20,684 of those, not because one picture is slow.
"""
from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QRadioButton, QVBoxLayout, QWidget)

from core import iconstack, theme
from core.dat import iconlayers

from .images import image_for


def item_types():
    """[(flag, ACE's name)] each single ItemType flag, by value."""
    from core.enums._generated import ENUMS
    return sorted((v, n) for n, v in ENUMS["ItemType"].items() if v and v & (v - 1) == 0)

# the enlarged copy is this many times the real size
ENLARGE = 4
# on a weenie's tab
FROM_THIS, PUT_ON_THIS = "From this weenie", "Put on this weenie"
FROM_THIS_TIP = "Fill the layers from this tab's weenie, with its edits not yet saved"
PUT_ON_THIS_TIP = ("Put these layers on this tab's weenie: one step of its Undo, marked Modified, not saved.\n"
                   "File \u25b8 Save weenie saves it.")
# on the Icon Editor's tab of its own, for browsing (step 11, piece 2): both greyed, the line's words the coordinator's
ALONE_LINE = "Both are greyed: no weenie tab is open. Open a weenie and press Edit Icon."
FROM_ALONE_TIP = "Greyed: this tab is for browsing. Open a weenie and press Edit Icon to fill the layers from it"
PUT_ALONE_TIP = "Greyed: this tab is for browsing. Open a weenie and press Edit Icon to put these layers on it"


def parse_id(text):
    """An image id from what was typed: (id, "") or (None, why). Empty is (0, "").

    0x... is hex. Digits alone are decimal when that reads as an image id
    (100663296 and up, as a weenie's SQL writes them), and hex otherwise, so
    06001234 and 6001234 both mean 0x06001234.
    """
    t = (text or "").strip()
    if not t:
        return 0, ""
    try:
        if t.lower().startswith("0x"):
            n = int(t, 16)
        elif t.isdigit() and int(t) >> 24 == 0x06:
            n = int(t)
        else:
            n = int(t, 16)
    except ValueError:
        return None, f"{t} is not a number"
    if n >> 24 != 0x06:
        return None, f"0x{n:08X} is not an image id (they start 0x06)"
    return n, ""


compose = iconstack.overlay_all     # kept under its old name: one image from several


class Composer(QWidget):
    def __init__(self, panel, alone=False):
        super().__init__()
        self.panel = panel
        self.alone = alone                # the tab of its own: no weenie to read from or put on
        self.fetch = None                 # on a tab: () -> the tab's layers, or why not
        self.put = None                   # on a tab: (chosen) -> what putting them on the tab's weenie did
        self.effects = []                 # [(flag, name, image id)]
        self.backgrounds = {}             # UIIconBackgrounds: {key: (name, image id)}
        self.extra = 0                    # a UiEffects value the list has no single entry for
        self.image = None                 # the last composite
        self.edits = {}                   # layer key -> QLineEdit
        self.pickers = {}                 # layer key -> its radio button
        self.armed = "icon"               # the layer the grid fills
        self.following = True             # False while the panel itself moves the grid's current icon
        self.picking = QButtonGroup(self)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 6, 0, 0)

        grid = QGridLayout()
        for row, layer in enumerate(reversed(iconlayers.LAYERS)):   # top first
            if layer.key == "effect":
                grid.addWidget(QLabel(layer.title), row, 0)
                self.effect = QComboBox()
                self.effect.currentIndexChanged.connect(self.redraw)
                grid.addWidget(self.effect, row, 1, 1, 3)
                continue
            edit = QLineEdit()
            edit.setPlaceholderText("none")
            theme.mono(edit, 9)
            edit.textChanged.connect(self.redraw)
            self.edits[layer.key] = edit
            pick = QRadioButton(layer.title)
            pick.setToolTip(f"Icons clicked in the grid go into the "
                            f"{layer.title.lower()} layer")
            pick.setChecked(layer.key == self.armed)
            pick.toggled.connect(
                lambda on, k=layer.key: on and self.arm(k))
            self.picking.addButton(pick)
            self.pickers[layer.key] = pick
            clear = QPushButton("Clear")
            clear.clicked.connect(edit.clear)
            grid.addWidget(pick, row, 0)
            grid.addWidget(edit, row, 1, 1, 2)
            grid.addWidget(clear, row, 3)
        # the item's type: what the game draws behind an item with no underlay
        # (a tester's notes 15 and 16, confirmed in game Dec 1 for a MeleeWeapon)
        self.item_type = QComboBox()
        self.item_type.setToolTip("The item's ItemType. With no underlay the game draws the type's own "
                                  "background behind the icon, and so does this preview")
        self.item_type.addItem("none", 0)
        for flag, name in item_types():
            self.item_type.addItem(f"{name}  ({flag})", flag)
        self.item_type.currentIndexChanged.connect(self.redraw)
        at = grid.rowCount()
        grid.addWidget(QLabel("Item type"), at, 0)
        grid.addWidget(self.item_type, at, 1, 1, 3)
        lay.addLayout(grid)
        self._fill_effects()

        shown = QHBoxLayout()
        self.big = QLabel()
        self.big.setFixedSize(32 * ENLARGE + 4, 32 * ENLARGE + 4)
        self.big.setAlignment(Qt.AlignCenter)
        self.big.setStyleSheet("background: #000;")
        self.real = QLabel()
        self.real.setFixedSize(36, 36)
        self.real.setAlignment(Qt.AlignCenter)
        self.real.setStyleSheet("background: #000;")
        shown.addWidget(self.big)
        shown.addWidget(self.real, 0, Qt.AlignTop)
        shown.addStretch(1)
        lay.addLayout(shown)

        buttons = QHBoxLayout()
        self.from_weenie = QPushButton(FROM_THIS)
        self.from_weenie.setToolTip(FROM_THIS_TIP)
        self.from_weenie.clicked.connect(self.load_from_weenie)
        self.add = QPushButton(PUT_ON_THIS)
        self.add.setToolTip(PUT_ON_THIS_TIP)
        self.add.clicked.connect(self.add_to_weenie)
        self.clear_all = QPushButton("Clear all")
        self.clear_all.clicked.connect(self.clear)
        # Clear all under the result, the weenie's two at the foot
        shown.insertWidget(shown.count() - 1, self.clear_all, 0, Qt.AlignBottom)
        for b in (self.from_weenie, self.add):
            buttons.addWidget(b)
        self.alone_line = None
        if alone:                         # greyed, each saying why, and the line under them
            self.from_weenie.setEnabled(False)
            self.from_weenie.setToolTip(FROM_ALONE_TIP)
            self.add.setToolTip(PUT_ALONE_TIP)
            self.alone_line = QLabel(ALONE_LINE)
            self.alone_line.setWordWrap(True)
            f = self.alone_line.font()
            f.setPointSizeF(f.pointSizeF() * 0.9)
            self.alone_line.setFont(f)
            self.alone_line.setStyleSheet(f"color: {theme.DIM};")

        self.note = QLabel("")
        self.note.setWordWrap(True)
        self.note.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.note)
        lay.addStretch(1)
        lay.addLayout(buttons)
        if self.alone_line is not None:
            lay.addWidget(self.alone_line)
        self.redraw()

    # ---- the dat ---------------------------------------------------------------
    def dat_changed(self):
        """The panel opened a dat, or closed one: read its glow pictures."""
        lib = self.panel.library
        self.effects = iconlayers.effects(lib.dat) if lib is not None else []
        self.backgrounds = iconlayers.backgrounds(lib.dat) if lib is not None else {}
        # a value picked that the new list has no entry for stays in the box, shown
        # whole; with no dat open there are no glow choices, extra or not
        picked = self.effect.currentData() or 0
        self.extra = picked if lib is not None and picked not in {
            f for f, _n, _i in self.effects} else 0
        self._fill_effects()
        self.redraw()

    def _fill_effects(self, keep=None):
        keep = self.effect.currentData() if keep is None else keep
        self.effect.blockSignals(True)
        self.effect.clear()
        self.effect.addItem("none", 0)
        for flag, name, image in self.effects:
            self.effect.addItem(f"{name}  ({flag})  0x{image:08X}", flag)
        if self.extra and self.extra not in {f for f, _n, _i in self.effects}:
            self.effect.addItem(self.extra_words(self.extra), self.extra)
        at = self.effect.findData(keep) if keep else 0
        self.effect.setCurrentIndex(max(at, 0))
        self.effect.blockSignals(False)

    def extra_words(self, value):
        """The box's line for a value that is not one flag of the list: every flag
        set, then which is drawn. "Magical + Fire (33) → Magical"."""
        flags, other, drawn = iconlayers.effect_words(value, self.effects)
        said = " + ".join(p for p in (flags, other) if p)
        return f"{said} ({value}) → " + (drawn if drawn else "no glow")

    # ---- the layers ------------------------------------------------------------
    def chosen(self):
        """({layer key: value}, [why a layer is not usable])"""
        out, bad = {}, []
        flag = self.effect.currentData()
        if flag:
            out["effect"] = flag
        for key, edit in self.edits.items():
            n, why = parse_id(edit.text())
            if why:
                bad.append(f"{iconlayers.BY_KEY[key].title}: {why}")
            elif n:
                out[key] = n
        return out, bad

    def set_layers(self, layers):
        """Fill the rows from {layer key: value}; anything not named is cleared."""
        for key, edit in self.edits.items():
            edit.blockSignals(True)
            edit.setText(f"0x{layers[key]:08X}" if layers.get(key) else "")
            edit.blockSignals(False)
        kind = int(layers.get("item_type") or 0) & 0xFFFFFFFF
        self.item_type.blockSignals(True)
        at = self.item_type.findData(kind)
        if at < 0 and kind:                   # several flags, or one ACE does not name: shown as it is
            self.item_type.addItem(f"ItemType {kind}", kind)
            at = self.item_type.count() - 1
        self.item_type.setCurrentIndex(max(at, 0))
        self.item_type.blockSignals(False)
        flag = layers.get("effect") or 0
        # a value that is not one listed flag (33 is Magical and Fire) gets a line
        # of its own in the box, so it is shown whole and written back whole
        self.extra = flag if flag not in {f for f, _n, _i in self.effects} else 0
        self._fill_effects(flag)
        self.redraw()
        if flag and iconstack.glow_for(flag, self.effects, self._image) is None:
            self.note.setText(self.note.text() + (
                f"\nUiEffects {flag} has no glow picture in this dat, so none is shown"))

    def arm(self, key):
        """Make `key` the layer the grid fills."""
        self.armed = key
        if not self.pickers[key].isChecked():
            self.pickers[key].setChecked(True)

    def follow(self, *_a):
        """The grid's current icon, into the armed layer - while this tab shows.

        Called on every click and every change of the grid's current item, so
        clicking or arrowing through the grid previews each icon in place.
        """
        if not self.following or self.panel.side_tabs.currentWidget() is not self:
            return
        icon = self.panel.current()
        if icon is None:
            return
        self.edits[self.armed].setText(icon.label)

    def clear(self):
        self.set_layers({})

    def _image(self, object_id):
        lib = self.panel.library
        return image_for(lib, object_id) if lib is not None else None

    def redraw(self, *_a):
        chosen, bad = self.chosen()
        notes = list(bad)
        layers = {}
        for layer in iconlayers.LAYERS:
            value = chosen.get(layer.key)
            if not value or layer.key == "effect":
                continue
            image = self._image(value)
            if image is None and self.panel.library is not None:
                notes.append(f"{layer.title}: 0x{value:08X} is not in this dat "
                             "or will not decode")
            layers[layer.key] = image
        flag = chosen.get("effect") or 0
        if flag and self.panel.library is not None and iconstack.glow_for(
                flag, self.effects, self._image) is None:
            notes.append("Effect glow: its picture is not in this dat or will not decode")
        # with no underlay the game draws the item type's own background there
        background = None
        if not layers.get("underlay"):
            got = iconlayers.background_for(self.item_type.currentData(), self.backgrounds)
            if got is not None:
                background = self._image(got[1])
                if background is not None:
                    notes.append(f"No underlay: drawn behind it is the {got[0]} background "
                                 f"0x{got[1]:08X}, as the game draws it for that item type")
        # the effect is no layer: it only colours the white of the icon and overlay
        self.image = iconstack.stack(layers, flag, self.effects, self._image, background)
        if self.image is None:
            self.big.setPixmap(QPixmap())
            self.real.setPixmap(QPixmap())
        else:
            pix = QPixmap.fromImage(self.image)
            self.real.setPixmap(pix)
            self.big.setPixmap(pix.scaled(pix.width() * ENLARGE, pix.height() * ENLARGE,
                                          Qt.KeepAspectRatio, Qt.FastTransformation))
        if self.panel.library is None:
            notes.append("Open a dat to see the layers")
        self.note.setText("\n".join(notes))
        self.add.setEnabled(bool(chosen) and not bad and not self.alone)

    # ---- the weenie --------------------------------------------------------
    def add_to_weenie(self):
        chosen, bad = self.chosen()
        if bad:
            self.note.setText("\n".join(bad))
            return None
        said = self.put(chosen) if self.put is not None else "This window has no weenie to put the layers on"
        self.note.setText(said)
        self.panel.status.setText(said)
        return said

    def load_from_weenie(self):
        got = self.fetch() if self.fetch is not None else "This window has no weenie to read from"
        if isinstance(got, str):
            self.note.setText(got)
            return False
        self.set_layers(got)
        return True
