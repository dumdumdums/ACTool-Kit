"""Where each stock weenie is equipped: its ValidLocations, for "Add by slot…" in the
Treasure tables panel.

ValidLocations is PropertyInt 9 (ACEmulator/ACE @ 212e05e,
`Source/ACE.Entity/Enum/Properties/PropertyInt.cs:24`), read by the server as an
EquipMask (`Source/ACE.Server/WorldObjects/WorldObject_Properties.cs:1480-1484`): a
[Flags] enum, one bit a slot (`Source/ACE.Entity/Enum/EquipMask.cs:8-42`), the rest of
its members (Armor, Jewelry, Selectable...) unions of those bits (`:43-57`). The
names here are the toolkit's generated EquipMask.

**The rule:** a weenie equips in a slot when its ValidLocations includes that slot's
bit. A coat covering chest, upper arms and lower arms is listed under each of the
three, and its whole coverage is shown beside it so it is recognisable.

The table is `core/data/weenie slots.json`, built by `tools/build slots.py` from
ACE-World and its patches. It is read once, the first time it is asked for (a few
milliseconds: it is small), never at start-up.
"""
import json
import os

from ..enums._generated import ENUMS

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "data", "weenie slots.json")

# Each single-bit EquipMask member in plain words; the enum's own name goes beside it.
PLAIN = {
    "HeadWear": "Head", "ChestWear": "Chest, clothing", "AbdomenWear": "Abdomen, clothing",
    "UpperArmWear": "Upper arms, clothing", "LowerArmWear": "Lower arms, clothing",
    "HandWear": "Hands", "UpperLegWear": "Upper legs, clothing",
    "LowerLegWear": "Lower legs, clothing", "FootWear": "Feet", "ChestArmor": "Chest, armour",
    "AbdomenArmor": "Abdomen, armour", "UpperArmArmor": "Upper arms, armour",
    "LowerArmArmor": "Lower arms, armour", "UpperLegArmor": "Upper legs, armour",
    "LowerLegArmor": "Lower legs, armour", "NeckWear": "Neck", "WristWearLeft": "Left wrist",
    "WristWearRight": "Right wrist", "FingerWearLeft": "Left finger",
    "FingerWearRight": "Right finger", "MeleeWeapon": "Melee weapon", "Shield": "Shield",
    "MissileWeapon": "Missile weapon", "MissileAmmo": "Missile ammunition",
    "Held": "Held", "TwoHanded": "Two-handed", "TrinketOne": "Trinket", "Cloak": "Cloak",
    "SigilOne": "Sigil one", "SigilTwo": "Sigil two", "SigilThree": "Sigil three",
}


def slots():
    """[(bit, EquipMask name, words)]: every one-bit EquipMask member, in bit order."""
    got = []
    for name, value in ENUMS.get("EquipMask", {}).items():
        if value and value & (value - 1) == 0:
            got.append((value, name, f"{PLAIN.get(name, name)} ({name})"))
    return sorted(got)


_WORDS = None


def coverage(mask):
    """A ValidLocations in plain words: "Chest, armour; Upper arms, armour"."""
    global _WORDS
    if _WORDS is None:
        _WORDS = {bit: PLAIN.get(name, name) for bit, name, _w in slots()}
    parts = [_WORDS.get(1 << i, f"bit 0x{1 << i:08X}") for i in range(32) if mask >> i & 1]
    return "; ".join(parts)


class Slots:
    """The shipped table, read the first time it is asked."""

    def __init__(self, path=DATA):
        self.path = path
        self._masks = None
        self.problem = ""

    def masks(self):
        """{wcid: ValidLocations}; {} (with `problem` said) when the file is unreadable."""
        if self._masks is None:
            self._masks = {}
            try:
                with open(self.path, encoding="utf-8") as fh:
                    got = json.load(fh)
                for value, wcids in got["masks"].items():
                    v = int(value)
                    for w in wcids:
                        self._masks[int(w)] = v
            except (OSError, ValueError, KeyError, TypeError) as exc:
                self.problem = f"The slot table could not be read ({type(exc).__name__}: {exc})"
                self._masks = {}
        return self._masks

    def in_slot(self, bit):
        """[(wcid, ValidLocations)] of every weenie whose ValidLocations includes `bit`,
        by WCID."""
        return sorted((w, m) for w, m in self.masks().items() if m & bit)

    def count(self, bit):
        return sum(1 for m in self.masks().values() if m & bit)


_SHIPPED = None


def shipped():
    global _SHIPPED
    if _SHIPPED is None:
        _SHIPPED = Slots()
    return _SHIPPED
