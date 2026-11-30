"""Names for Setups (0x02), models (0x01) and textures (0x05), from the weenies
that use them. The dat has none of its own.

A weenie's name is given to:

    its Setup (DID 1)                         directly
    its ClothingBase (DID 7)                  directly
    a model or texture its own anim_part or
      texture_map rows swap in                directly
    the models and textures its ClothingBase
      puts on (core.dat.clothing)             "worn"
    the models its Setup is built from        "part of"
    the textures those models' surfaces show  "shown on"

A player body's Setup is named first by character creation (core.dat.chargen:
each heritage's sexes give one). Aluvian, Gharu'ndim, Sho and Viamontian share
0x02000001 and 0x0200004E, so the human male reads "Aluvian Male, Gharu'ndim
Male (+2)" and not "Name Me Please", the commonest of the 1,920 weenie names it
carries.

Each id is labelled by a creature's name when it has one, of whatever kind:
a model worn by both a lugian creature's ClothingBase and the Pack Lugian item's
reads as the creature. Otherwise by the most direct kind of
name it has. Within the kind, creatures' names come first, then commonest. A creature is a weenie whose type makes
ACE build a Creature or a kind of one (WorldObjectFactory.cs:49-52 builds
Creature for 10 and Cow for 15; Vendor, Pet and GamePiece derive from Creature,
Vendor.cs:27, Pet.cs:23, GamePiece.cs:11, and CombatPet from Pet, CombatPet.cs:13),
so a Setup a tusker and a plush tusker share reads "Tusker" first. A model only
items use still reads as the item that wears it. Every name of every kind is
searched. Character creation's body names come before all of them.

A WCID read twice counts once, the first time.

A model that shows nothing (core.dat.meshes.is_empty) is labelled "empty
model" whatever uses it: 0x010001EC fills the human body's parts 17-33, so
otherwise it reads as part of every player-shaped creature.

On a real folder (50,316 weenies) only 11 weenies swap a model or texture
themselves, so most models and textures are named through Setups and
ClothingBases.
"""
from collections import Counter, defaultdict

BODY, DIRECT, WORN, PART_OF, SHOWN_ON = "body", "direct", "worn", "part of", "shown on"
ORDER = (BODY, DIRECT, WORN, PART_OF, SHOWN_ON)
# WeenieType: Creature 10, Vendor 12, Cow 15, GamePiece 61, Pet 69, CombatPet 71
CREATURE_TYPES = frozenset({10, 12, 15, 61, 69, 71})
EMPTY = "empty model"


class Names:
    def __init__(self):
        self.by = defaultdict(lambda: defaultdict(Counter))   # id -> kind -> Counter
        self.weenies = 0
        self.empty = set()          # models that show nothing
        self.creatures = set()      # names that are a creature weenie's
        self.shipped = False        # read from core/data/model names.json.gz
        self.wearable = None        # ClothingBases some wearable weenie wears; None: not known

    def add(self, oid, kind, names):
        if oid:
            self.by[oid][kind].update(names)

    def kinds(self, oid):
        """{kind: Counter} for an id, empty if nothing names it."""
        return self.by.get(oid, {})

    def best(self, oid):
        """(kind, Counter) of the names an id is labelled by, or (None, empty):
        character creation's, else the most direct kind that has a creature's
        name in it, else the most direct kind."""
        got = self.by.get(oid)
        if got:
            if got.get(BODY):
                return BODY, got[BODY]
            for kind in ORDER:
                if got.get(kind) and not self.creatures.isdisjoint(got[kind]):
                    return kind, got[kind]
            for kind in ORDER:
                if got.get(kind):
                    return kind, got[kind]
        return None, Counter()

    def label(self, oid, most=2):
        """"Drudge Prowler, Drudge Slave (+3)", or "" for an id nothing names."""
        if oid in self.empty:
            return EMPTY
        kind, names = self.best(oid)
        if not names:
            return ""
        ranked = sorted(names.items(), key=lambda nc: (nc[0] not in self.creatures, -nc[1]))
        top = [n for n, _c in ranked[:most]]
        more = len(names) - len(top)
        text = ", ".join(top) + (f" (+{more})" if more > 0 else "")
        return text if kind in (BODY, DIRECT, None) else f"{kind} {text}"

    def search_text(self, oid):
        """Every name an id has, lower-cased, for filtering."""
        got = self.by.get(oid)
        text = "\n".join(n.lower() for c in got.values() for n in c) if got else ""
        return EMPTY + "\n" + text if oid in self.empty else text


# EquipMask.Clothing | Armor | Cloak (ACE.Entity/Enum/EquipMask.cs:12-45): an
# item ACE dresses a body with only when it is worn in one of these
# (Creature_Networking.cs:157)
COVERS = 0x80000000 | 0x1FF | 0x7E00 | 0x08000000


def build(records, setup_parts, model_textures, clothing_of, bodies=(), empty=()):
    """Names from scanned weenies (core.weenie.appearance records).

    setup_parts(id) -> [0x01 ids] or None; model_textures(id) -> [0x05 ids] or
    None; clothing_of(id) -> a core.dat.clothing.Clothing or None; bodies is
    [(Setup id, "Aluvian Male")] from character creation, which names a player
    body before any weenie does; empty is the models that show nothing."""
    n = Names()
    n.empty = set(empty)
    for setup, name in bodies:
        n.add(setup, BODY, [name])
    by_setup, by_clothing = defaultdict(Counter), defaultdict(Counter)
    seen = set()
    n.wearable = set()
    for r in records:
        if r["wcid"] in seen:
            continue        # a weenie twice counts once: the first read wins
        seen.add(r["wcid"])
        name = r["name"] or f"WCID {r['wcid']}"
        n.weenies += 1
        if r.get("type") in CREATURE_TYPES:
            n.creatures.add(name)
        if r["setup"]:
            by_setup[r["setup"]][name] += 1
        if r["clothing"]:
            by_clothing[r["clothing"]][name] += 1
            if r.get("locations", 0) & COVERS:
                n.wearable.add(r["clothing"])
        for _index, model in r["parts"]:
            n.add(model, DIRECT, [name])
        for _index, _old, new in r["textures"]:
            n.add(new, DIRECT, [name])
    for sid, names in by_setup.items():
        n.add(sid, DIRECT, names)
        for model in setup_parts(sid) or ():
            n.add(model, PART_OF, names)
    for cid, names in by_clothing.items():
        n.add(cid, DIRECT, names)
        c = clothing_of(cid)
        if c is None:
            continue
        for _setup, _part, model in c.models:
            n.add(model, WORN, names)
        for _part, _old, new in c.textures:
            n.add(new, WORN, names)
    for model in [k for k in n.by if k >> 24 == 0x01]:
        kind, names = n.best(model)
        for tex in model_textures(model) or ():
            # a texture worn takes the item's name; one on a body takes its author's
            n.add(tex, WORN if kind in (DIRECT, WORN) else SHOWN_ON, names)
    return n
