"""What a generator will actually do, read out of ACE's own source.

A generator that never fires looks exactly like one that does: the rows are there,
the SQL is valid, and nothing in the file says anything is wrong. That is how
`12820155 Magic Siraluun` sat there not dropping its gumdrop - the weenie was
missing one int property, and nothing anywhere said so.

Every rule below cites the code it comes from, in ACE @ 7f87f9d. Nothing here is
inferred from how things seem to behave; where the source is subtle it is quoted.
If a rule cannot be traced to a line of ACE, it does not belong in this file,
because a confident warning that is wrong is worse than no warning.

Property ids used:  int 81 MaxGeneratedObjects, int 82 InitGeneratedObjects,
float 41 RegenerationInterval.
"""
# Re-exported on purpose: gentab and the tests import the severities and `worst`
# from here rather than reaching past this module into findings.
from .findings import (ERROR, NOTE, WARNING, Finding, in_order,  # noqa: F401
                       worst)

MAX_GENERATED_OBJECTS = 81
INIT_GENERATED_OBJECTS = 82

PLACEHOLDER_WCID = 3666
TREASURE_FLAG = 0x40            # RegenLocationType.Treasure


def _int(weenie, type_id):
    """A weenie's int property, or None. ACE reads these as 0 when absent."""
    for r in weenie.rows("weenie_properties_int"):
        if r.get("type") == type_id:
            return r.get("value")
    return None


def check(weenie):
    """Everything worth saying about this weenie's generator, worst first."""
    rows = weenie.rows("weenie_properties_generator")
    if not rows:
        return []

    out = []
    out += _check_slots(weenie, rows)
    out += _check_profiles(rows)
    out += _check_probabilities(rows)
    out += _check_delay(rows)
    return in_order(out)


def _check_slots(weenie, rows):
    """The weenie-level slot count, which is what silently kills a generator.

    WorldObject_Properties.cs: `MaxCreate => MaxGeneratedObjects`, whose getter is
    `GetProperty(PropertyInt.MaxGeneratedObjects) ?? 0` - absent reads as zero.
    WorldObject_Generators.cs GenStopSelectProfileConditions: `if (CurrentCreate >=
    MaxCreate) return true`, and SelectAProfile returns immediately when that is
    true. With no int 81, that is `0 >= 0`, so no profile is ever selected.

    InitializeGenerator softens it: when InitGeneratedObjects > 0 and Max is 0 or
    below Init, ACE logs a warning and sets Max = Init. So the fatal case needs both
    to be missing - which is exactly the case that is easy to create by hand.
    """
    mx, init = _int(weenie, MAX_GENERATED_OBJECTS), _int(weenie, INIT_GENERATED_OBJECTS)
    mxv, initv = mx or 0, init or 0
    real = [r for r in rows if r.get("weenie_Class_Id") != PLACEHOLDER_WCID]
    out = []
    if mxv <= 0 and initv <= 0 and not real:
        # Not a fault. 95 of the 109 weenies in ACE-World that would otherwise be
        # flagged here hold nothing but a placeholder slot, waiting for a landblock
        # instance to fill it, and are driven by emotes rather than by the profile.
        out.append(Finding(
            NOTE,
            "this generator holds only a placeholder slot and no object budget, so "
            "it spawns nothing by itself - which is normal for a weenie whose "
            "spawning is driven by a landblock instance or an emote.",
            source="GeneratorProfile.IsPlaceholder"))
    elif mxv <= 0 and initv <= 0:
        out.append(Finding(
            ERROR,
            "nothing will ever spawn: this weenie has generator rows but no "
            "MaxGeneratedObjects (int 81) and no InitGeneratedObjects (int 82). "
            "ACE reads both as 0, and a generator stops selecting profiles as soon "
            "as CurrentCreate >= MaxCreate - which 0 >= 0 already is.",
            source="WorldObject_Generators.GenStopSelectProfileConditions"))
    elif mxv <= 0 and initv > 0:
        out.append(Finding(
            WARNING,
            f"MaxGeneratedObjects (int 81) is missing, so ACE will set it to "
            f"InitGeneratedObjects ({initv}) at startup and log a warning each "
            f"time. Setting it explicitly says what you meant.",
            source="WorldObject_Generators.InitializeGenerator"))
    elif 0 < mxv < initv:
        out.append(Finding(
            WARNING,
            f"MaxGeneratedObjects ({mxv}) is below InitGeneratedObjects ({initv}); "
            f"ACE will raise it to {initv} at startup and log a warning.",
            source="WorldObject_Generators.InitializeGenerator"))
    return out


def _check_profiles(rows):
    """Per-row settings whose meaning is not what the column name suggests."""
    out = []
    for i, r in enumerate(rows):
        wcid = r.get("weenie_Class_Id")
        where = r.get("where_Create") or 0
        init, mx = r.get("init_Create"), r.get("max_Create")
        treasure = bool(where & TREASURE_FLAG)

        if wcid == PLACEHOLDER_WCID:
            out.append(Finding(
                NOTE, "this is a placeholder slot (WCID 3666); ACE skips it when "
                "selecting a profile.", i,
                "GeneratorProfile.IsPlaceholder"))
            continue

        if treasure and (init or 0) > 1:
            out.append(Finding(
                WARNING,
                f"a Treasure profile with init_Create {init}: ACE forces it to 1 "
                f"and logs a warning.", i,
                "WorldObject_Generators.SelectAProfile"))
        if treasure and (mx or 0) > 1:
            out.append(Finding(
                WARNING,
                f"a Treasure profile with max_Create {mx}: ACE forces it to 1 and "
                f"logs a warning.", i,
                "WorldObject_Generators.SelectAProfile"))
        if treasure:
            out.append(Finding(
                NOTE,
                f"where_Create has the Treasure flag, so weenie_Class_Id "
                f"({wcid}) is a death-treasure type id, not a weenie.", i,
                "WorldObject_Generators.SelectAProfile"))

        if mx == -1:
            out.append(Finding(
                NOTE, "max_Create -1 means unlimited: this profile is never maxed, "
                "so only the generator's own MaxGeneratedObjects limits it.", i,
                "GeneratorProfile.IsMaxed"))
        elif mx == 0:
            out.append(Finding(
                WARNING,
                "max_Create is 0, so this profile is maxed before it starts and is "
                "skipped every time.", i,
                "GeneratorProfile.IsMaxed"))
        if init == -1:
            out.append(Finding(
                NOTE, "init_Create -1 spawns one object at a time.", i,
                "WorldObject_Generators.GetSpawnObjectsForProfile"))
    return out


def _check_probabilities(rows):
    """Profile probabilities are a rising ladder, not independent chances.

    GetAdjustedProbability walks profiles 0..index accumulating
    `diff = probability - lastProbability`, and resets the running total whenever
    `lastProbability > probability`. SelectAProfile then rolls
    `rng = Next(0, GetTotalProbability())` and takes the first profile with
    `rng < probability`. Written as a ladder (0.3, 0.6, 1.0) that behaves as
    intended; written as equal or falling values it does not.

    -1 is the exception: it skips the roll entirely, and selection carries on to
    later profiles instead of stopping.
    """
    live = [(i, r.get("probability")) for i, r in enumerate(rows)
            if r.get("weenie_Class_Id") != PLACEHOLDER_WCID]
    rng = [(i, p) for i, p in live if p is not None and p != -1]
    out = []
    for i, p in live:
        if p == -1:
            out.append(Finding(
                NOTE, "probability -1 skips the random roll: this profile is always "
                "selected when it has room, and selection continues past it.", i,
                "WorldObject_Generators.SelectAProfile"))
    if len(rng) > 1:
        values = [p for _i, p in rng]
        if values != sorted(values) or len(set(values)) != len(values):
            out.append(Finding(
                WARNING,
                "these probabilities are not a rising ladder "
                f"({', '.join(str(v) for v in values)}). ACE adds up the gaps "
                "between consecutive profiles and resets the total whenever one "
                "is lower than the last, so equal or falling values do not give "
                "each profile that chance.",
                source="WorldObject_Generators.GetAdjustedProbability"))
    return out


def _check_delay(rows):
    """`delay` is a cooldown after spawning, not a wait before it.

    GeneratorProfile: `NextAvailable = DateTime.UtcNow.AddSeconds(Delay)` after a
    spawn, and `IsAvailable => DateTime.UtcNow > NextAvailable`. GetSpawnTime
    returns UtcNow unconditionally, so nothing is ever delayed on the way in.

    The Delay getter also falls back to `Generator.GeneratorProfiles[0].Biota.Delay`
    when a profile has none of its own, which is why a blank delay on a later row
    is not the same as zero.
    """
    out = []
    if not rows:
        return out
    first = rows[0].get("delay")
    for i, r in enumerate(rows[1:], 1):
        if r.get("delay") is None and first:
            out.append(Finding(
                NOTE,
                f"no delay of its own, so it inherits the first profile's ({first}).",
                i, "GeneratorProfile.Delay"))
    return out
