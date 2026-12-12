"""Icons the server program sets itself, which no weenie and no dat table names.

An input of the icon sort's build (`tools/sort icons.py`, which writes `icon sort.json`): only that
tool and `tests/test_dat.py` import it.

ACE writes these ids into an object while the game runs, so reading the
weenies and the dat cannot find them; they are copied here from ACE's own
source, ACEmulator/ACE @ 212e05e, and each was followed to the code that
uses it, not taken from the table alone:

    Aetheria.cs:79-95       one icon per colour and sigil, 15 in all, set as
                            the item's Icon when a sigil is revealed
                            (ActivateSigil, :209-220, reached from
                            UseObjectOnTarget :168, from CraftTool.cs:39-41)
    LootGenerationFactory_Aetheria.cs:39-46
                            one overlay per item max level, 1-5, set as
                            IconOverlay on generated Aetheria (:29) and
                            cloaks (LootGenerationFactory_Clothing.cs:367).
                            Written with seven hex digits (0x6006C34)
    CorePlating.cs:173      the overlay a core plating puts on, set at :186
    Corpse.cs:341-342       the underlay every rare dropped from a corpse gets

Left out on purpose, each checked:

    RecipeManager.cs:742-754   ten imbue underlays. The table is read only by
                               PlayerFactoryEx.cs:747, and nothing in ACE
                               calls PlayerFactoryEx - so the server never
                               sets them. Real imbues take their underlay
                               from elsewhere.
    PlayerFactoryEx.cs:678,681 an orb's icons, in the same uncalled class
    Tailoring.cs:37-63         a table of tattoo and armour icons; only its
                               keys are read (:272, :607), never its values

Only ids an image can have are listed; the test checks that.
"""

# (image id, what it is, where ACE sets it)
SERVER_ICONS = (
    (0x06006BF2, "Aetheria, blue, Defense", "Aetheria.cs:79"),
    (0x06006BFE, "Aetheria, blue, Destruction", "Aetheria.cs:80"),
    (0x06006BFF, "Aetheria, blue, Fury", "Aetheria.cs:81"),
    (0x06006C00, "Aetheria, blue, Growth", "Aetheria.cs:82"),
    (0x06006C01, "Aetheria, blue, Vigor", "Aetheria.cs:83"),
    (0x06006C06, "Aetheria, yellow, Defense", "Aetheria.cs:85"),
    (0x06006C07, "Aetheria, yellow, Destruction", "Aetheria.cs:86"),
    (0x06006BF3, "Aetheria, yellow, Fury", "Aetheria.cs:87"),
    (0x06006C08, "Aetheria, yellow, Growth", "Aetheria.cs:88"),
    (0x06006BFD, "Aetheria, yellow, Vigor", "Aetheria.cs:89"),
    (0x06006C02, "Aetheria, red, Defense", "Aetheria.cs:91"),
    (0x06006C03, "Aetheria, red, Destruction", "Aetheria.cs:92"),
    (0x06006C04, "Aetheria, red, Fury", "Aetheria.cs:93"),
    (0x06006BF4, "Aetheria, red, Growth", "Aetheria.cs:94"),
    (0x06006C05, "Aetheria, red, Vigor", "Aetheria.cs:95"),
    (0x06006C34, "item max level 1 overlay", "LootGenerationFactory_Aetheria.cs:41"),
    (0x06006C35, "item max level 2 overlay", "LootGenerationFactory_Aetheria.cs:42"),
    (0x06006C36, "item max level 3 overlay", "LootGenerationFactory_Aetheria.cs:43"),
    (0x06006C37, "item max level 4 overlay", "LootGenerationFactory_Aetheria.cs:44"),
    (0x06006C38, "item max level 5 overlay", "LootGenerationFactory_Aetheria.cs:45"),
    (0x06006D70, "core plating overlay", "CorePlating.cs:173"),
    (0x06005B0C, "rare underlay", "Corpse.cs:341"),
)


def by_image():
    """{image id: [(what, where)]} - one use each, as no id is listed twice."""
    return {oid: [(what, where)] for oid, what, where in SERVER_ICONS}
