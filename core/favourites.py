"""Favourites: Setups and palette sets marked to find again.

Three lists, each a set of ids kept in the settings: one for what the Base and
Donor lists show (Setups - and, as the id says what it is, wearables and models
too), one for the Colours tab's palette sets, and one for single palettes (0x04),
starred in core.palettegrid.AnyPaletteGrid (the NPC Builder's "Any palette"). A
favourite is shown with a star before its name, and each list can be cut to its
favourites alone. The NPC Builder's "Any texture" stars SurfaceTextures (0x05) per
plating part, in a file of its own (core/npcfavourites.py); the one list it kept here
before, `TEXTURES`, is read once by that module, to carry its stars into the file, and
is otherwise left as it is (nothing else ever used it).

It lives in core because the palette grid (core/palettegrid.py) keeps its own
stars; the Appearance editor's Base and Donor lists use `SETUPS`.

They are kept as text - "0x02000010,0x0F000150" - not as a list: an INI file
reads a list of one back as a string, and an empty list as nothing at all.
They are not per dat: an id is the same thing in any portal dat he opens, and a
favourite the dat lacks is simply never listed.
"""
from core import settings

SETUPS = "models/favourites"          # the Base and Donor lists' ids
PALETTES = "models/favouritesets"     # the Colours tab's palette sets (0x0F)
ANY_PALETTES = "palettes/favourites"  # palettes (0x04) starred in any panel's "Any palette" grid
TEXTURES = "textures/favourites"      # the NPC Builder's "Any texture" stars before they were per part:
                                      # read once by core/npcfavourites.py, never written
STAR = "★ "


class Favourites:
    def __init__(self, key):
        self.key = key
        self.ids = set()
        for part in str(settings.load_value(key, "") or "").split(","):
            try:
                self.ids.add(int(part, 16))
            except ValueError:
                pass

    def __contains__(self, oid):
        return oid in self.ids

    def set(self, oid, on):
        if on:
            self.ids.add(oid)
        else:
            self.ids.discard(oid)
        settings.save_value(self.key, ",".join(f"0x{i:08X}" for i in sorted(self.ids)))

    def toggle(self, oid):
        self.set(oid, oid not in self.ids)
        return oid in self.ids

    def mark(self, oid, text):
        """The text a row shows: starred when a favourite."""
        return STAR + text if oid in self.ids else text
