"""What a DeathTreasureType rolls, said in plain words. No Qt; the Weenie panel shows
the sentence beside the property's value and in its tooltip, read-only.

Everything below was read in ACEmulator/ACE @ 212e05e; paths are under Source/.

* A creature's DeathTreasureType is PropertyDataId 35 (the toolkit's generated enum)
  and names the `treasure_death` row whose `treasure_Type` equals it
  (`ACE.Server/WorldObjects/Creature_Death.cs:22`, `GetCachedDeathTreasure`).
* `LootGenerationFactory.CreateRandomLootObjects(profile)`
  (`ACE.Server/Factories/LootGenerationFactory.cs:37-97`) makes **three separate
  rolls**, each its own random number, so they are independent:
  `item_Chance` then `item_Min_Amount`..`item_Max_Amount` plain items (`:48-60`);
  `magic_Item_Chance` with its min and max, magic items (`:62-74`);
  `mundane_Item_Chance` with its min and max, mundane items (`:76-90`), after which
  the server rolls one extra mundane add-on (`TryRollMundaneAddon`, `:92`; not
  said here).
* **How a chance is compared:** `ThreadSafeRandom.Next(1, 100)` is an integer from 1
  to 100 inclusive (`ACE.Common/ThreadSafeRandom.cs:28-31`, `Random.Next(min, max+1)`)
  and the roll succeeds when `roll <= chance` (`LootGenerationFactory.cs:48-49, 62-63,
  76-77`). So a chance of 100 or more always succeeds, a chance of 0 never does, and
  a chance of 25 succeeds on 25 of the 100 numbers: exactly 25%.
* The count on a success is `ThreadSafeRandom.Next(min, max)`, both bounds inclusive
  (`ThreadSafeRandom.cs:28-31`). A made item can come out null and is then dropped
  (`if (lootWorldObject != null)` in each loop, `:48-90`), so the count is "up to"; the sentence gives the roll's own
  numbers and does not claim more.
* `tier` and `loot_Quality_Mod` feed what each item is, not how many: the tier
  picks the item tables; the modifier is taken off the random number that decides an
  item's enchantments (`ThreadSafeRandom.NextInterval(qualityMod)` is
  `max(0, random - qualityMod)`, `ThreadSafeRandom.cs:33-36`; used at
  `LootGenerationFactory_Spells.cs:200, 212, 220`). Said here only as "loot quality
  modifier", with the number.

The rows come from `core/data/treasure death.json` ("tools/build treasure death.py"):
every stock row of ACE-World-16PY and its patches, the patches winning.
"""
import json
import os

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "data", "treasure death.json")
NOT_STOCK = "not a stock death treasure: its row is in your own SQL"

_TABLE = None
_FIELDS = ()


def table():
    """{treasure type: [value per fields]}, read once; {} when the file is missing."""
    global _TABLE, _FIELDS
    if _TABLE is None:
        try:
            with open(DATA, encoding="utf-8") as fh:
                got = json.load(fh)
            _FIELDS = tuple(got["fields"])
            _TABLE = {int(k): v for k, v in got["types"].items()}
        except (OSError, ValueError, KeyError):
            _FIELDS, _TABLE = (), {}
    return _TABLE


def fields():
    table()
    return _FIELDS


def _count(low, high):
    return str(low) if low == high else f"{low}-{high}"


def _roll(chance, low, high, kind):
    """'<chance>% chance of <low>-<high> <kind>', or None when the roll never gives
    anything (a chance of 0 or less, or a most of 0)."""
    if chance <= 0 or high <= 0:
        return None
    noun = f"{kind} item" if kind else "item"
    if high != 1:
        noun += "s"
    return f"{min(chance, 100)}% chance of {_count(low, high)} {noun}"


def words(tier, quality_mod, item, magic, mundane):
    """The sentence for one row. item, magic and mundane are (chance, min, max)."""
    rolls = [r for r in (_roll(*item, ""), _roll(*magic, "magic"), _roll(*mundane, "mundane"))
             if r]
    out = f"Tier {tier}: " + (", ".join(rolls) if rolls else "no random loot")
    if quality_mod:
        out += f"; loot quality modifier {quality_mod:g}"
    return out


def words_of_row(row):
    """The sentence for a list in `fields()` order."""
    v = dict(zip(fields(), row))
    return words(v["tier"], v["loot_Quality_Mod"],
                 (v["item_Chance"], v["item_Min_Amount"], v["item_Max_Amount"]),
                 (v["magic_Item_Chance"], v["magic_Item_Min_Amount"], v["magic_Item_Max_Amount"]),
                 (v["mundane_Item_Chance"], v["mundane_Item_Min_Amount"],
                  v["mundane_Item_Max_Amount"]))


def sentence(treasure_type):
    """What a DeathTreasureType value rolls; NOT_STOCK when it is not a shipped id."""
    row = table().get(treasure_type) if isinstance(treasure_type, int) else None
    return NOT_STOCK if row is None else words_of_row(row)
