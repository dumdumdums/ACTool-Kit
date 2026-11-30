"""What a property is, and what values it can sensibly take.

Both answers come from enums generated out of ACE's own source, so the lists are
whatever the server actually recognises rather than a hand-kept table that drifts.

One deliberate limitation: the value lists are **suggestions, not constraints**.
ACE's enums do not cover every value real content uses - flags combine, and some
values in circulation are not declared anywhere in ACE (Bonded = 2147483647 is one:
stock ACE's BondedStatus stops at Sticky = 2, and no weenie in 21,000 files uses it,
yet it is a value people reach for). A UI that refused it would be wrong.
"""
from .enums._generated import ENUMS
from .enums._sqlmaps import FALLBACK, FLAGS, PRIMARY

# the property-table tabs and the enum naming each one's `type` column
PROPERTY_OWNERS = {
    "weenie_properties_int": "PropertyInt",
    "weenie_properties_int64": "PropertyInt64",
    "weenie_properties_bool": "PropertyBool",
    "weenie_properties_float": "PropertyFloat",
    "weenie_properties_string": "PropertyString",
    "weenie_properties_d_i_d": "PropertyDataId",
    "weenie_properties_i_i_d": "PropertyInstanceId",
}


def available_properties(owner):
    """[(type_id, name)] every property this table can hold, by id.

    Undef (0) is dropped: it is the enum's placeholder, not a usable property.
    """
    members = ENUMS.get(owner) or {}
    seen, out = set(), []
    for name, value in members.items():
        if value == 0 and name.lower() in ("undef", "undefined", "none"):
            continue
        if value in seen:
            continue
        seen.add(value)
        out.append((value, name))
    out.sort(key=lambda p: p[0])
    return out


def value_enum_for(owner, type_id):
    """The enum name backing this property's VALUE, or None.

    Resolution order matches SQLWriter: its own switch first, then the
    PropertyInt/PropertyDataId extension method.
    """
    members = ENUMS.get(owner) or {}
    name = next((n for n, v in members.items() if v == type_id), None)
    if name is None:
        return None
    hit = PRIMARY.get((owner, name)) or FALLBACK.get((owner, name))
    if not hit:
        return None
    target = hit[0]
    return target if ENUMS.get(target) else None


def value_choices(owner, type_id):
    """[(value, label)] to offer for this property's value, or [] if it is free-form."""
    target = value_enum_for(owner, type_id)
    if not target:
        return []
    members = ENUMS.get(target) or {}
    seen, out = set(), []
    for name, value in members.items():
        if value in seen:
            continue
        seen.add(value)
        out.append((value, f"{value}  {name}"))
    out.sort(key=lambda p: p[0])
    return out


def is_flags(owner, type_id):
    """True when the value is a bitfield, so several members can be combined."""
    target = value_enum_for(owner, type_id)
    return bool(target and target in FLAGS)


def enum_choices(enum_name):
    """[(value, "N  Name")] for any enum by name - WeenieType, say - or []."""
    members = ENUMS.get(enum_name) or {}
    seen, out = set(), []
    for name, value in members.items():
        if value in seen:
            continue
        seen.add(value)
        out.append((value, f"{value}  {name}"))
    out.sort(key=lambda p: p[0])
    return out


def describe(owner, type_id):
    """The property's own name, for a dropdown label."""
    members = ENUMS.get(owner) or {}
    return next((n for n, v in members.items() if v == type_id), None)
