"""Render the /* ... */ comments WeenieSQLWriter puts on each row.

Two sources, and they are not interchangeable:

  * enum mappings, code-generated into _sqlmaps.py from ACE's two switches;
  * data lookups, which in ACE come from a loaded world database (WeenieNames,
    SpellNames, TreasureDeath, TreasureWielded) and here come from an index built
    off the corpus. These few cases are written out by hand because they are not
    enum lookups at all - they query tables and, for wielded treasure, run a
    hundred-line renderer.
"""
import json
import os
from datetime import datetime, timezone

from ..enums._sqlmaps import FALLBACK, PRIMARY
from .csfmt import enum_get_name, enum_to_string
from . import treasure

_INDEX_PATH = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "data", "index.json")

# PropertyDataId members whose comment is a weenie name
DID_WEENIE_NAME = {
    "AugmentationCreateItem", "LastPortal", "LinkedPortalOne", "LinkedPortalTwo",
    "OriginalPortal", "UseCreateItem", "VendorsClassId",
    "PCAPPhysicsDIDDataTemplatedFrom",
}
# PropertyDataId members whose comment is a spell name
DID_SPELL_NAME = {
    "BlueSurgeSpell", "DeathSpell", "ProcSpell", "RedSurgeSpell", "Spell",
    "YellowSurgeSpell",
}
# PropertyInt members whose comment is a weenie name
INT_WEENIE_NAME = {"ActivationCreateClass", "AttackersClass", "PetClass"}
# PropertyInt members rendered as a date rather than an enum
INT_UNIX_TIME = {"GeneratorStartTime", "GeneratorEndTime"}
# treasure members -> which table ACE consults first
DID_TREASURE_DEATH_FIRST = {"DeathTreasureType"}
DID_TREASURE_WIELDED_FIRST = {"WieldedTreasureType", "InventoryTreasureType",
                              "ShopTreasureType"}


class Lookups:
    """The four dictionaries, loaded from the corpus index.

    If the index cannot be read this used to end up as four empty dictionaries
    and nothing else - no error, no mark, just every weenie in the world suddenly
    nameless and no way to tell that from "this id is unknown". `problem` says
    what went wrong so the program can show it instead of shrugging.
    """

    def __init__(self, path=None):
        self.weenie_names, self.spell_names = {}, {}
        self.death_tier, self.wielded = {}, {}
        self.loaded = False
        self.problem = ""
        self.path = path or _INDEX_PATH
        p = self.path
        if not os.path.exists(p):
            self.problem = f"ACE name index not found at {p}"
            return
        try:
            with open(p, encoding="utf-8") as fh:
                d = json.load(fh)
        except (OSError, ValueError, UnicodeDecodeError) as exc:
            self.problem = (f"ACE name index at {p} could not be read - "
                            f"{type(exc).__name__}: {exc}")
            return
        if not isinstance(d, dict) or "weenie_names" not in d:
            self.problem = f"ACE name index at {p} is not in the expected shape"
            return
        self.weenie_names = {int(k): v for k, v in d.get("weenie_names", {}).items()}
        self.spell_names = {int(k): v for k, v in d.get("spell_names", {}).items()}
        self.death_tier = {int(k): v for k, v in d.get("treasure_death_tier", {}).items()}
        self.wielded = {int(k): v for k, v in d.get("treasure_wielded_rows", {}).items()}
        self.loaded = True

    def __repr__(self):
        return (f"<Lookups weenies={len(self.weenie_names):,} spells={len(self.spell_names):,} "
                f"death={len(self.death_tier):,} wielded={len(self.wielded):,}>")


class _Missing:
    """A lookup-backed comment whose data we do not have.

    Distinct from None, which means "this property has no value suffix at all".
    Without the distinction a missing spell name would silently emit a bare
    "Spell" where ACE wrote "Spell - Priest's Curse", and the difference would
    look like a writer bug rather than an absent table.
    """
    def __repr__(self):
        return "<missing lookup>"


MISSING = _Missing()


class Unrenderable(Exception):
    """A comment ACE would produce that we cannot reproduce.

    Raised only for wielded-treasure breakdowns, which need a faithful port of
    GetValuesForTreasureDID. The writer's preserving mode falls back to the comment
    the parser read; strict mode lets this propagate so the round-trip keeps score.
    """


def wielded_breakdown(value, lk):
    """ACE's breakdown of a wielded-treasure table (core.weenie.treasure), or
    Unrenderable when the rows, or a name ACE would need, are not here."""
    rows = treasure.table().get(value)
    if rows is None:
        raise Unrenderable(f"wielded treasure {value}: no rows")
    try:
        return treasure.breakdown(rows, lk.weenie_names)
    except treasure.Missing as exc:
        raise Unrenderable(f"wielded treasure {value}: {exc}") from None


def value_comment(owner, type_id, value, lk):
    """The text after ' - ' in a property row comment, or None for no suffix."""
    member = enum_get_name(owner, type_id)
    if member is None:
        return None

    if owner == "PropertyDataId":
        if member in DID_WEENIE_NAME:
            return lk.weenie_names.get(value, MISSING)
        if member in DID_SPELL_NAME:
            return lk.spell_names.get(value, MISSING)
        if member in DID_TREASURE_DEATH_FIRST:
            if value in lk.death_tier:
                return f"Loot Tier: {lk.death_tier[value]}"
            if value in lk.wielded:
                return wielded_breakdown(value, lk)
            return MISSING
        if member in DID_TREASURE_WIELDED_FIRST:
            if value in lk.wielded:
                return wielded_breakdown(value, lk)
            if value in lk.death_tier:
                return f"Loot Tier: {lk.death_tier[value]}"
            # Our treasure tables are partial, so an id in neither is unknown rather
            # than genuinely absent - MISSING, so the original comment is kept.
            return MISSING
    elif owner == "PropertyInt":
        if member in INT_WEENIE_NAME:
            return lk.weenie_names.get(value, MISSING)
        if member in INT_UNIX_TIME:
            # DateTimeOffset.FromUnixTimeSeconds(v).DateTime.ToString(InvariantCulture)
            # InvariantCulture's default DateTime format is MM/dd/yyyy HH:mm:ss, and
            # .DateTime on a zero-offset DateTimeOffset is the UTC wall clock.
            return datetime.fromtimestamp(value, timezone.utc).strftime("%m/%d/%Y %H:%M:%S")

    key = (owner, member)
    hit = PRIMARY.get(key) or FALLBACK.get(key)
    if not hit:
        return None
    target, kind = hit
    if kind == "tostring":
        return enum_to_string(target, value)
    if kind == "getname":
        return enum_get_name(target, value)
    return None


def property_comment(owner, type_id, value, lk):
    """The whole comment body: 'PropName' or 'PropName - Value'."""
    member = enum_get_name(owner, type_id)
    if member is None:
        return None
    suffix = value_comment(owner, type_id, value, lk)
    if suffix is MISSING:
        return MISSING
    return member + (f" - {suffix}" if suffix is not None else "")
