"""What you can write in a script, described from the generated tables.

The grid gave one thing the text does not: a dropdown told you what existed. This
puts that back as a reference you can read and search, built from the same tables
the parser uses - so it cannot drift from what actually compiles, which a
hand-written cheat sheet would do within a month.
"""
from ._emotefields import (DEFAULT_FIELDS, FIELD_TYPES, IS_RANGE_TYPE, RANGE_TYPES,
                           SET_FIELDS, VALID_BRANCHES)
from ._emotebranch import BRANCHES
from ..enums._generated import ENUMS

# How each argument reads in a script, for the example line
ARG_SHAPE = {
    "Message": "text", "TestString": "text",
    "Motion": "MotionName", "Style": "StanceName", "Substyle": "MotionName",
    "SpellId": "SpellName", "PScript": "ScriptName", "Sound": "SoundName",
    "DestinationType": "DestinationName", "VendorType": "VendorName",
    "SkillStat": "SkillName", "CharacterTitle": "TitleName",
    "PropertyAttributeStat": "AttributeName",
    "PropertyAttribute2ndStat": "VitalName",
    "PropertyBoolStat": "BoolPropertyName",
    "PropertyFloatStat": "FloatPropertyName",
    "PropertyIntStat": "IntPropertyName",
    "PropertyInt64Stat": "Int64PropertyName",
    "PropertyStringStat": "StringPropertyName",
    "ContractId": "ContractName",
    "WeenieClassId": "WCID", "Percent": "50%",
    "Position": "0xCELL [x y z] w x y z",
    "OriginAngles": "[x y z] w x y z", "Angles": "w x y z",
    "Range": "min - max", "Range64": "min - max", "RangeFloat": "min - max",
    "Display": "true", "TryToBond": "true",
}


def action_names():
    """Every emote action, by name."""
    members = ENUMS.get("EmoteType") or {}
    return sorted(n for n, v in members.items() if v != 0)


def category_names():
    members = ENUMS.get("EmoteCategory") or {}
    return sorted(n for n, v in members.items() if v != 0)


def _shape(field):
    return ARG_SHAPE.get(field, field)


def example(name):
    """How a line reads: `Give: WCID, StackSize, Palette, Shade`."""
    args = DEFAULT_FIELDS.get(name, [])
    if not args:
        return f"- {name}"
    return f"- {name}: " + ", ".join(_shape(a) for a in args)


def set_example(name):
    """How a set header reads: `QuestSuccess: Quest`."""
    fields = SET_FIELDS.get(name)
    if not fields:
        return f"{name}:"
    return f"{name}: " + ", ".join(_shape(f) for f in fields)


def action(name):
    """Everything known about one action, for a detail pane."""
    members = ENUMS.get("EmoteType") or {}
    if name not in members:
        return None
    args = DEFAULT_FIELDS.get(name, [])
    return {
        "name": name,
        "value": members[name],
        "args": list(args),
        "arg_types": {a: FIELD_TYPES.get(a, "") for a in args},
        "example": example(name),
        "branches": list(VALID_BRANCHES.get(name, [])),
        "dispatches": BRANCHES.get(name),
        "range": RANGE_TYPES.get(name),
        "keys_range": name in IS_RANGE_TYPE,
    }


def category(name):
    members = ENUMS.get("EmoteCategory") or {}
    if name not in members:
        return None
    # which actions can open a block of this category
    openers = sorted(t for t, cats in VALID_BRANCHES.items() if name in cats)
    return {
        "name": name,
        "value": members[name],
        "fields": list(SET_FIELDS.get(name, [])),
        "example": set_example(name),
        "opened_by": openers,
    }


def describe_action(name):
    """The detail pane's text for one action."""
    a = action(name)
    if a is None:
        return ""
    out = [f"{a['name']}   (EmoteType {a['value']})", "", a["example"]]
    if a["args"]:
        out.append("")
        out.append("Arguments, in order:")
        for arg in a["args"]:
            kind = a["arg_types"].get(arg)
            out.append(f"    {arg}" + (f"   ({kind})" if kind else ""))
    else:
        out.append("")
        out.append("Takes no arguments.")
    if a["branches"]:
        out.append("")
        out.append("Blocks that can be nested under it:")
        for b in a["branches"]:
            out.append(f"    {b}:")
    if a["keys_range"]:
        out.append("")
        out.append("Its range is folded into the branch key, so "
                   f"`- {a['name']}: thing, 300` keys its blocks on 'thing@300' "
                   "and the block underneath must match that whole string.")
    elif a["range"]:
        out.append("")
        out.append(f"A bare number in its range position is a {a['range']}.")
    if a["dispatches"] and not a["branches"]:
        ok, bad = a["dispatches"]
        out.append("")
        out.append(f"ACE dispatches it to {ok}"
                   + (f" or {bad}" if bad else "") + ".")
    return "\n".join(out)


def describe_category(name):
    c = category(name)
    if c is None:
        return ""
    out = [f"{c['name']}   (EmoteCategory {c['value']})", "", c["example"]]
    if c["fields"]:
        out.append("")
        out.append("Its argument is: " + ", ".join(c["fields"]))
    out.append("")
    out.append("Every set header may also carry: Probability, Style, Substyle,")
    out.append("MinHealth, MaxHealth.")
    if c["opened_by"]:
        out.append("")
        out.append("Opened as a block under:")
        for t in c["opened_by"]:
            out.append(f"    - {t}")
    return "\n".join(out)


def entries():
    """[(kind, name, one-line summary)] for the whole reference, for a list."""
    out = []
    for name in category_names():
        out.append(("category", name, set_example(name)))
    for name in action_names():
        out.append(("action", name, example(name)))
    return out
