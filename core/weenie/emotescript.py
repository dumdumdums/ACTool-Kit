"""EmoteScript: emotes as text, the way people actually write them.

A grid is the wrong shape for emotes. A real script is hundreds of lines of
"one more reward at this probability", and the chain an author thinks in is a
tree - `InqQuest` with its `QuestSuccess` and `QuestFailure` nested underneath -
while the database stores it as flat sets joined by a quest string.

This is a port of ACEmulator/EmoteScript, the canonical `.es` compiler. What is
written here goes back to it, and what that tool reads here reads too, in the forms
below; the writer stays the toolkit's own (`render`), so a script in the tool's forms
is read into the same rows and written back in the toolkit's form. The tool's forms
(ACEmulator/EmoteScript at `aa22635`, `EmoteScriptLib/`):

- a name with its enum's name in front: `Motion.Wave`, `PScript.X`, `Sound.X`,
  `PropertyInt.NumDeaths` (`Parser.cs:238-239, 366-368, 387, 406-407, 446, 458-459,
  518, 530, 542, 554, 566, 578-579`; see `PREFIXES`);
- `true` and `false` for a positional Amount: `SetBoolStat: Attackable, True`
  (`Emote_Line.cs:322-332`);
- `Name = value` for a type with more than one positional field:
  `SetBoolStat: Attackable = True` (`Emote_Line.cs:274-293, 307-309`);
- a heading for Turn: `Turn: 90`, `Turn: West` (`Parser.cs:852-880`);
- a Palette by name (`Parser.cs:344-362`), a field name and a space for a named
  argument, `Shade 0.5` (`Line.cs:289-306`), and percents in a float range,
  `0% - 50%` (`Parser.cs:731-757`).

The parts
that are tables upstream - what each action's arguments mean, which blocks may nest
under which action - are generated into `_emotefields.py` rather than copied.

Nothing here guesses. A line it cannot read becomes a reported error with its line
number, never a silently wrong row.
"""
import math
import re
import struct
from dataclasses import dataclass, field

from ._emotefields import (DEFAULT_FIELDS, FIELD_TYPES, IS_RANGE_TYPE,
                           RANGE_TYPES, SET_FIELDS, VALID_BRANCHES)
from .csfmt import enum_get_name
from .model import EmoteSet
from ..enums._generated import ENUMS

# EmoteField/EmoteSetField -> the SQL column that holds it
ACTION_COLUMN = {
    "Delay": "delay", "Extent": "extent", "Motion": "motion", "Message": "message",
    "TestString": "test_String", "Min": "min", "Max": "max", "Min64": "min_64",
    "Max64": "max_64", "MinFloat": "min_Dbl", "MaxFloat": "max_Dbl", "Stat": "stat",
    "Display": "display", "Amount": "amount", "Amount64": "amount_64",
    "HeroXP64": "hero_X_P_64", "Percent": "percent", "SpellId": "spell_Id",
    "WealthRating": "wealth_Rating", "TreasureClass": "treasure_Class",
    "TreasureType": "treasure_Type", "PScript": "p_Script", "Sound": "sound",
    "DestinationType": "destination_Type", "WeenieClassId": "weenie_Class_Id",
    "StackSize": "stack_Size", "Palette": "palette", "Shade": "shade",
    "TryToBond": "try_To_Bond", "ObjCellId": "obj_Cell_Id", "OriginX": "origin_X",
    "OriginY": "origin_Y", "OriginZ": "origin_Z", "AnglesW": "angles_W",
    "AnglesX": "angles_X", "AnglesY": "angles_Y", "AnglesZ": "angles_Z",
}

SET_COLUMN = {
    "Probability": "probability", "WeenieClassId": "weenie_Class_Id",
    "Style": "style", "Substyle": "substyle", "Quest": "quest",
    "VendorType": "vendor_Type", "MinHealth": "min_Health",
    "MaxHealth": "max_Health",
}

# The enum behind a field whose argument is written as a name
NAMED = {
    "Motion": "MotionCommand", "Style": "MotionStance", "Substyle": "MotionCommand",
    "SpellId": "SpellId", "PScript": "PlayScript", "Sound": "Sound",
    "DestinationType": "DestinationType", "VendorType": "VendorType",
    "SkillStat": "Skill", "CharacterTitle": "CharacterTitle",
    "PropertyAttributeStat": "PropertyAttribute",
    "PropertyAttribute2ndStat": "PropertyAttribute2nd",
    "PropertyBoolStat": "PropertyBool", "PropertyFloatStat": "PropertyFloat",
    "PropertyIntStat": "PropertyInt", "PropertyInt64Stat": "PropertyInt64",
    "PropertyStringStat": "PropertyString", "ContractId": "ContractId",
}

# Fields written as a name and kept in the `stat` column. A contract is one of them:
# ACE's AddContract and RemoveContract read the contract's id from `Stat`
# (EmoteManager.cs:103-108, 1098-1102), and upstream's reader puts a ContractId
# argument there (Emote_Line.cs:498-501).
STAT_FIELDS = {"SkillStat", "PropertyAttributeStat", "PropertyAttribute2ndStat",
               "PropertyBoolStat", "PropertyFloatStat", "PropertyIntStat",
               "PropertyInt64Stat", "PropertyStringStat", "ContractId"}
RANGE_FIELDS = {"Range": ("min", "max"), "Range64": ("min_64", "max_64"),
                "RangeFloat": ("min_Dbl", "max_Dbl")}

# The toolkit's stamp on a `.es` it wrote beside a weenie (`core/emotefiles.py`):
# one line whose first word is neither an emote nor a category, so ACEmulator's
# own compiler passes it by (EmoteScript `aa22635`, Line.cs:34-46 returns null
# for it, Parser.cs:46-49 skips a null line), and this reader skips it too.
STAMP_WORD = "ACToolkitStamp"

_INT = re.compile(r"^[+-]?[\d,]+$")
_HEX = re.compile(r"^0x[0-9a-fA-F]+$", re.I)
# "Heavy Pumpkin(12800201)" and "Tipped Pack Cow (33965)" are both a name and an id
_NAMED_ID = re.compile(r"^(.*?)\s*\((\d+)\)$")
# "0x219A001C [87.59 83.61 30.00] 0.83 0.0 0.0 0.54"
_ORIGIN_ANGLES = re.compile(
    r"^\[\s*([-\d.eE+]+)\s+([-\d.eE+]+)\s+([-\d.eE+]+)\s*\]"
    r"(?:\s+([-\d.eE+]+)\s+([-\d.eE+]+)\s+([-\d.eE+]+)\s+([-\d.eE+]+))?\s*$")
_POSITION = re.compile(
    r"^(0x[0-9a-fA-F]+)\s*\[\s*([-\d.eE+]+)\s+([-\d.eE+]+)\s+([-\d.eE+]+)\s*\]"
    r"(?:\s+([-\d.eE+]+)\s+([-\d.eE+]+)\s+([-\d.eE+]+)\s+([-\d.eE+]+))?\s*$")


@dataclass
class ScriptError:
    line: int                   # 1-based, as an editor counts
    text: str
    detail: str

    def __str__(self):
        return f"line {self.line}: {self.detail}"


@dataclass
class Script:
    sets: list = field(default_factory=list)
    errors: list = field(default_factory=list)

    @property
    def ok(self):
        return not self.errors


def _enum_value(enum_name, token):
    """A number, or a member of the enum by name, or None."""
    t = str(token).strip()
    if _HEX.match(t):
        return int(t, 16)
    if _INT.match(t):
        return int(t.replace(",", ""))
    t = _unprefixed(enum_name, t)
    if _HEX.match(t):
        return int(t, 16)
    members = ENUMS.get(enum_name) or {}
    # The member as it is named, underscores and all, as upstream writes one
    # (`Contract_186_Find_the_Barkeeper`; Parser.cs:576-587 takes it whole).
    want = t.lower()
    for name, value in members.items():
        if name.lower() == want:
            return value
    # Spaces and underscores left out where the member has none: `Non Combat`.
    flat = t.replace(" ", "").replace("_", "").lower()
    for name, value in members.items():
        if name.lower() == flat:
            return value
    return None


# What the EmoteScript tool takes off a name before it looks the name up, so
# `Motion.Wave` is `Wave`: each of its `TryParse<Enum>` methods takes the enum's name
# and a dot (and a short word or two) out of the text with `Replace`, anywhere in it
# (ACEmulator/EmoteScript `aa22635`, `EmoteScriptLib/Parser.cs`). The flag: whether
# the tool ignores case there (`StringComparison.OrdinalIgnoreCase`) or not.
PREFIXES = {
    "MotionCommand": (("Motion.", "MotionCommand."), True),                 # 238-239
    "MotionStance": (("MotionStance.",), True),                             # 252
    "PlayScript": (("PlayScript.", "PhysScript.", "PScript."), False),      # 366-368
    "Sound": (("Sound.",), False),                                          # 387
    "PaletteTemplate": (("Palette.", "PaletteTemplate."), False),           # 346-347
    "DestinationType": (("DestinationType.", "Destination."), False),       # 406-407
    "VendorType": (("VendorType.", "Vendor."), False),                      # 445-446
    "CharacterTitle": (("CharacterTitle.", "Title."), False),               # 458-459
    "PropertyAttribute": (("PropertyAttribute.",), True),                   # 494
    "PropertyAttribute2nd": (("PropertyAttribute2nd.",), True),             # 506
    "PropertyBool": (("PropertyBool.",), True),                             # 518
    "PropertyFloat": (("PropertyFloat.",), True),                           # 530
    "PropertyInt": (("PropertyInt.",), True),                               # 542
    "PropertyInt64": (("PropertyInt64.",), True),                           # 554
    "PropertyString": (("PropertyString.",), True),                         # 566
    "ContractId": (("ContractId.", "Contract."), True),                     # 578-579
}


def _unprefixed(enum_name, text):
    words, nocase = PREFIXES.get(enum_name, ((), False))
    for word in words:
        text = re.sub(re.escape(word), "", text, flags=re.I if nocase else 0)
    return text.strip()


def _number(token):
    t = str(token).strip().replace(",", "")
    if t == "":
        return None
    if _HEX.match(t):
        return int(t, 16)
    try:
        return int(t)
    except ValueError:
        pass
    try:
        return float(t)
    except ValueError:
        return None


def _percent(token):
    """"50%" and "0.5" and ".05" all mean the same thing."""
    t = str(token).strip()
    if t.endswith("%"):
        v = _number(t[:-1])
        return None if v is None else v / 100.0
    return _number(t)


def _bool(token):
    t = str(token).strip().lower()
    if t in ("true", "yes", "1"):
        return True
    if t in ("false", "no", "0"):
        return False
    return None


# The text fields a script writes positionally (`InqYesNo: Do you go?, GoQuestion`)
_TEXT_FIELDS = ("Message", "TestString")


def _split_args(text):
    """Split on commas, keeping `Key: value` pairs together.

    A comma that groups thousands is not a separator: `Give: Trade Note (20630),
    2,000` is two arguments, and `InqIntStat: Level, 1,000 - 2,000` is two. A
    group is three digits straight after the comma, no space, after a digit -
    upstream reads numbers the same way (`Parser.TryParseNumbers`, `^[0-9, -]+`).
    """
    out = []
    for raw in str(text).split(","):
        if out and out[-1][-1:].isdigit() and re.match(r"\d{3}(?!\d)", raw):
            out[-1] += "," + raw.rstrip()
            continue
        if raw.strip():
            out.append(raw.strip())
    return out


def _named_pieces(text):
    """Split `A: x, B: y` before each field name, and only there.

    A named value runs up to the next `, <Field>:` and no further, so a text with
    commas in it stays whole (`TestString: Go, traveller?, Message: Ask`). That is
    how upstream splits a line (Line.cs:198-239). A piece with no name, such as
    the `2,000` of `Amount: 1,000, 2,000`, is kept with the one before it.
    """
    text = str(text)
    marks = [m.start() for m in re.finditer(r",\s*(\w+)\s*[:=]", text)
             if _field_name(re.match(r",\s*(\w+)", text[m.start():]).group(1))]
    marks = sorted(set(marks) | {m.start() for m in _spaced_fields(text)})
    pieces, last = [], 0
    for at in marks:
        pieces.append(text[last:at].strip())
        last = at + 1
    pieces.append(text[last:].strip())
    return [p for p in pieces if p]


# `Shade 0.5`, a field's name and a space and a number where a colon may go
# (`Line.ParseKVP`, Line.cs:289-306), found after a comma. Only a field that takes a
# number and only a number after it, so a text with ", Max Power" in it stays a text.
_SPACED = re.compile(r",\s*(\w+)\s+([-+]?(?:0x[0-9a-fA-F]+|[\d.]+(?:[eE][+-]?\d+)?%?))"
                     r"\s*(?=$|,(?!\d{3}(?!\d)))")


def _spaced_fields(text):
    return [m for m in _SPACED.finditer(text)
            if _field_name(m.group(1)) and FIELD_TYPES.get(m.group(1)) != "String"]


def _field_name(name):
    return (name in ACTION_COLUMN or name in NAMED or name in RANGE_FIELDS
            or name in STAT_FIELDS)


def _is_named(token):
    """`Max: 150` is a named argument; `150` is positional."""
    return ":" in token


def _directive(line):
    """The word before the first ':' (or the first space), as upstream reads it."""
    i = line.find(":")
    if i == -1:
        i = line.find(" ")
        if i == -1:
            return line, ""
        return line[:i].strip(), line[i + 1:].strip()
    return line[:i].strip(), line[i + 1:].strip()


def _category(name):
    return _lookup("EmoteCategory", name)


def _emote_type(name):
    return _lookup("EmoteType", name)


def _lookup(enum_name, name):
    """Case-insensitive member lookup, which is how upstream's Enum.TryParse works."""
    members = ENUMS.get(enum_name) or {}
    want = str(name).strip().lower()
    for member, value in members.items():
        if member.lower() == want:
            return member, value
    return None, None


def _set_args(category, args, row, lineno, errors):
    """Fill a set header's fields: `Heartbeat: Style: NonCombat, Probability: 25%`."""
    if not args:
        return
    defaults = SET_FIELDS.get(category, ["Quest"])
    tokens = _split_args(args) if (len(defaults) > 1 or ":" in args) else [args]
    pos = 0
    for token in tokens:
        name, value = (token.split(":", 1) if _is_named(token) else (None, token))
        if name is not None and name.strip() in SET_COLUMN:
            field_name, raw = name.strip(), value.strip()
        elif pos < len(defaults):
            field_name, raw = defaults[pos], token
            pos += 1
        else:
            errors.append(ScriptError(lineno, token,
                                      f"{category} takes no argument {token!r}"))
            continue
        col = SET_COLUMN.get(field_name)
        if col is None:
            errors.append(ScriptError(lineno, token,
                                      f"unknown set field {field_name!r}"))
            continue
        if field_name in ("Probability", "MinHealth", "MaxHealth"):
            row[col] = _percent(raw)
        elif field_name in NAMED:
            v = _enum_value(NAMED[field_name], raw)
            if v is None:
                errors.append(ScriptError(lineno, token,
                                          f"{raw!r} is not a {NAMED[field_name]}"))
            else:
                row[col] = v
        elif field_name == "WeenieClassId":
            m = _NAMED_ID.match(raw)
            v = int(m.group(2)) if m else _number(raw)
            if v is None:
                errors.append(ScriptError(lineno, token,
                                          f"{raw!r} is not a weenie id"))
            else:
                row[col] = v
        else:
            row[col] = raw


# The compass words `Turn` takes, in degrees (`Parser.Dirs`, Parser.cs:852-871).
_HEADINGS = {"n": 0, "nw": 45, "w": 90, "sw": 135, "s": 180, "se": 225, "e": 270,
             "ne": 315, "north": 0, "northwest": 45, "west": 90, "southwest": 135,
             "south": 180, "southeast": 225, "east": 270, "northeast": 315}
_DEGREES = re.compile(r"^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$")


def _f32(x):
    return struct.unpack("f", struct.pack("f", x))[0]


def _f32_text(x):
    """The float as the EmoteScript tool writes it: the shortest text that is the same
    32-bit float (`Quaternion.W.ToString()`, Emote_Line.cs:519-524)."""
    x = _f32(x)
    for digits in range(1, 10):
        if _f32(float(f"{x:.{digits}g}")) == x:
            return float(f"{x:.{digits}g}")
    return x


def _heading(text):
    """(w, x, y, z) of a turn about the vertical axis, from degrees or a compass word
    (`Parser.TryParseQuaternion`, Parser.cs:873-880, with single-precision sums as
    System.Numerics does them: `DegreesToRads` Parser.cs:847-850, then
    `Quaternion.CreateFromAxisAngle` about Z), or None when `text` is neither."""
    text = text.strip()
    if _DEGREES.match(text):
        degrees = _f32(float(text))
    elif text.lower() in _HEADINGS:
        degrees = float(_HEADINGS[text.lower()])
    else:
        return None
    rads = _f32(_f32(degrees * _f32(math.pi)) / 180.0)
    half = _f32(rads * 0.5)
    return (_f32_text(math.cos(half)), 0.0, 0.0, _f32_text(math.sin(half)))


def _apply_field(field_name, raw, action, type_name, lineno, token, errors):
    """Put one argument into the action's columns."""
    if field_name in ("Position", "OriginAngles", "Angles"):
        text = raw.strip()
        if field_name == "Angles":
            parts = text.replace(",", " ").split()
            if len(parts) == 1 and _heading(parts[0]) is not None:
                for col, v in zip(("angles_W", "angles_X", "angles_Y", "angles_Z"),
                                  _heading(parts[0])):
                    action[col] = v
                return
            if len(parts) != 4 or any(_number(p) is None for p in parts):
                errors.append(ScriptError(lineno, token,
                                          "angles read as four numbers"))
                return
            for col, v in zip(("angles_W", "angles_X", "angles_Y", "angles_Z"),
                              parts):
                action[col] = float(v)
            return
        if field_name == "OriginAngles":
            m = _ORIGIN_ANGLES.match(text)
            if not m:
                errors.append(ScriptError(
                    lineno, token, "this reads like [x y z] w x y z"))
                return
            for col, g in (("origin_X", 1), ("origin_Y", 2), ("origin_Z", 3)):
                action[col] = float(m.group(g))
            if m.group(4) is not None:
                for col, g in (("angles_W", 4), ("angles_X", 5),
                               ("angles_Y", 6), ("angles_Z", 7)):
                    action[col] = float(m.group(g))
            return
        m = _POSITION.match(text)
        if not m:
            errors.append(ScriptError(
                lineno, token,
                "a position reads like 0xCELLID [x y z] w x y z"))
            return
        action["obj_Cell_Id"] = int(m.group(1), 16)
        for col, g in (("origin_X", 2), ("origin_Y", 3), ("origin_Z", 4)):
            action[col] = float(m.group(g))
        if m.group(5) is not None:
            for col, g in (("angles_W", 5), ("angles_X", 6),
                           ("angles_Y", 7), ("angles_Z", 8)):
                action[col] = float(m.group(g))
        return

    if field_name in RANGE_FIELDS:
        lo_col, hi_col = RANGE_FIELDS[field_name]
        text = raw.strip()
        parts = [p.strip() for p in re.split(r"\s*-\s*", text)
                 if p.strip()] if "-" in text[1:] else [text]
        # A float range may be written in percents (`0% - 50%`, `Parser.TryParseRangeFloat`,
        # Parser.cs:731-757); the other ranges are whole numbers.
        values = [(_percent if field_name == "RangeFloat" else _number)(p)
                  for p in parts]
        if any(v is None for v in values):
            errors.append(ScriptError(lineno, token, f"{raw!r} is not a range"))
            return
        if len(values) == 2:
            action[lo_col], action[hi_col] = values
        elif RANGE_TYPES.get(type_name) == "Max":
            action[hi_col] = values[0]
        else:
            action[lo_col] = values[0]
        return

    if field_name in STAT_FIELDS:
        v = _enum_value(NAMED[field_name], raw)
        if v is None:
            errors.append(ScriptError(lineno, token,
                                      f"{raw!r} is not a {NAMED[field_name]}"))
        else:
            action["stat"] = v
        return

    if field_name == "CharacterTitle":
        v = _enum_value("CharacterTitle", raw)
        if v is None:
            errors.append(ScriptError(lineno, token,
                                      f"{raw!r} is not a character title"))
        else:
            action["amount"] = v
        return

    if field_name == "Percent":
        action["percent"] = _percent(raw)
        return

    col = ACTION_COLUMN.get(field_name)
    if col is None:
        errors.append(ScriptError(lineno, token, f"unknown field {field_name!r}"))
        return

    if field_name == "SpellId":
        # `2046 - Portal to Teth`: the number is the spell, the rest is its name.
        # Upstream takes a leading number before anything else (TryParseSpellId).
        m = re.match(r"^\s*(\d+)(?:\s*-\s.*)?\s*$", raw)
        if m:
            action[col] = int(m.group(1))
            return

    if field_name in NAMED:
        m = _NAMED_ID.match(raw.strip())
        v = _enum_value(NAMED[field_name], m.group(1) if m else raw)
        if v is None and m:
            v = int(m.group(2))
        if v is None:
            errors.append(ScriptError(lineno, token,
                                      f"{raw!r} is not a {NAMED[field_name]}"))
        else:
            action[col] = v
        return

    if field_name == "Palette" and _number(raw) is None:
        # A palette by name, `Palette: Red` (`Parser.TryParsePaletteTemplate`,
        # Parser.cs:344-362); the column holds its number, as for one written as a number.
        v = _enum_value("PaletteTemplate", raw)
        if v is None:
            errors.append(ScriptError(lineno, token, f"{raw!r} is not a PaletteTemplate"))
        else:
            action[col] = v
        return

    kind = FIELD_TYPES.get(field_name, "String")
    if kind == "String":
        text = raw.strip()
        # Only a matched pair is quoting. A line that merely ends in a quote -
        # ... and murmurs, "Somewhere..." - keeps it. Inside the pair `\"` is a
        # quote mark, as upstream reads it (Line.cs:247-258).
        if len(text) >= 2 and text[0] == '"' and text[-1] == '"':
            text = text[1:-1].replace('\\"', '"')
        action[col] = text
    elif kind == "Bool":
        b = _bool(raw)
        action[col] = b if b is not None else bool(_number(raw))
    elif field_name == "WeenieClassId":
        m = _NAMED_ID.match(raw.strip())
        action[col] = int(m.group(2)) if m else _number(raw)
    else:
        v = _number(raw)
        if v is None:
            errors.append(ScriptError(lineno, token, f"{raw!r} is not a number"))
        else:
            action[col] = v


def _parse_action(type_name, type_value, args, lineno, errors):
    """One `- Action: arguments` line."""
    action = {"type": type_value, "delay": 0, "extent": 1}
    defaults = DEFAULT_FIELDS.get(type_name, [])
    if not args:
        return action

    # Named arguments are pulled out first, whatever the action is, and only what
    # is left is read positionally - and that only splits on commas when the action
    # takes more than one argument, so `Tell: Hello, world` stays one message.
    # Doing it the other way round turned `AwardXP: 160000000, HeroXP64: 0` into a
    # single unreadable number on 675 of ACE-World's weenies.
    # Find where the named arguments start, and keep everything before it exactly
    # as written. Splitting and rejoining turned `"Ah, Mirakah," he murmurs` into
    # `"Ah, Mirakah, " he murmurs` - a message is text, not a list.
    cut = len(args)
    named = []
    if not defaults:
        # Nothing is positional here, so a leading `OriginX: 0` is a named field
        # and not a stray argument. 92 weenies in ACE-World land here.
        for piece in _split_args(args):
            m = re.match(r"^(\w+)\s*[:=]\s*(.*)$", piece)
            if m:
                named.append((m.group(1), m.group(2)))
            else:
                errors.append(ScriptError(
                    lineno, piece, f"{type_name} takes no argument {piece!r}"))
        for name, raw in named:
            _apply_field(name, raw, action, type_name, lineno,
                         f"{name}: {raw}", errors)
        return action
    # A line may open with a named argument when its first positional one is left
    # out - `AwardLuminance: HeroXP64: 5,000`, `MoveToPos: OriginX: 157.5, ...` (a
    # position with no cell) - but not when that first one is text: `Tell: Amount:
    # 3 coins` is a message. A position, a range or a stat is not text.
    lead_ok = FIELD_TYPES.get(defaults[0]) != "String"
    for m in re.finditer(r"(?:^|,)\s*(\w+)\s*[:=]\s*" if lead_ok
                         else r",\s*(\w+)\s*[:=]\s*", args):
        name = m.group(1)
        if (name in ACTION_COLUMN or name in NAMED or name in RANGE_FIELDS
                or name in STAT_FIELDS):
            cut = m.start()
            break
    # `Give: 1234, Shade 0.5`: where a type takes more than one argument (or one that
    # is not text) a field may be named by a space and a number as well.
    if lead_ok or len(defaults) > 1:
        spaced = _spaced_fields(args)
        if spaced:
            cut = min(cut, spaced[0].start())
    # A type with several positional fields whose text comes first by name
    # (`InqYesNo: TestString: Go, traveller?, Message: Ask`) is written wholly by
    # name: the writer does it for a text with a comma in it.
    if len(defaults) > 1:
        lead = re.match(r"\s*(\w+)\s*:", args)
        if lead and lead.group(1) in defaults and lead.group(1) in _TEXT_FIELDS:
            cut = 0
    head = args[:cut]
    if cut < len(args):
        for piece in _named_pieces(args[cut:]):
            m = re.match(r"^(\w+)\s*[:=]\s*(.*)$", piece, re.S)
            if m:
                named.append((m.group(1), m.group(2)))
            else:
                m = re.match(r"^(\w+)\s+(.*)$", piece, re.S)
                if m and _field_name(m.group(1)):
                    named.append((m.group(1), m.group(2)))

    tokens = _split_args(head) if len(defaults) > 1 else (
        [head] if head.strip() else [])
    if len(defaults) > 1:
        # `SetBoolStat: Attackable = True`: a name, " = " and a value are two arguments
        # (`Emote_Line.GetSubTokens`, Emote_Line.cs:274-293). Not where the argument is
        # a text, which may hold " = " and which the toolkit's writer writes
        # positionally: it must read back whole.
        spread = []
        for token in tokens:
            at = defaults[len(spread)] if len(spread) < len(defaults) else None
            if " = " in token and FIELD_TYPES.get(at) != "String":
                spread += [t.strip() for t in token.split(" = ") if t.strip()]
            else:
                spread.append(token)
        tokens = spread
    for pos, token in enumerate(tokens):
        if pos >= len(defaults):
            errors.append(ScriptError(
                lineno, token, f"{type_name} takes no argument {token!r}"))
            continue
        if defaults[pos] == "Amount" and token.strip().lower() in ("true", "false"):
            # `SetBoolStat: Attackable, True` (`Emote_Line.cs:322-332`)
            token = "1" if token.strip().lower() == "true" else "0"
        _apply_field(defaults[pos], token, action, type_name, lineno, token, errors)
    for name, raw in named:
        _apply_field(name, raw, action, type_name, lineno, f"{name}: {raw}", errors)
    return action


def _message_key(type_name, action, taken, keep=True):
    """Emote.GetMessageKey: the name a branch set has to match.

    A quest or event action keys its branches on its message. Upstream always
    makes that key its own: a range is folded in with an `@` and a repeat numbered
    (`InqQuestSolves: thing, 300` keys its sets `thing@300`), across the file.
    Here a quest or event action keeps the message as written (`keep`), so the
    name comes back exactly as the weenie had it; `parse` asks again with `keep`
    off only for an action whose nested sets another lookup could take, which is
    when upstream's renaming changes what ACE does (`_unshare`). Either name runs
    the same quest: ACE drops everything from the `@` when it looks a quest up
    (QuestManager.cs:494-502, used at 95, 268, 509) and matches the whole message to
    pick the branch set (EmoteManager.cs:627-633).
    """
    message = action.get("message")
    quest_or_event = "Quest" in type_name or "Event" in type_name
    key = message
    if key is not None:
        if not quest_or_event or "@" in key:
            return key
        if keep:
            taken.add(key)
            return key
    if key is None:
        key = _derived_key(type_name, action)
    div = "@" if quest_or_event else "_"
    if type_name in IS_RANGE_TYPE:
        lo = action.get("min", action.get("min_64", action.get("min_Dbl")))
        hi = action.get("max", action.get("max_64", action.get("max_Dbl")))
        bits = _plain(lo) if lo is not None else ""
        if hi is not None:
            bits = f"{bits}-{_plain(hi)}" if bits else _plain(hi)
        if bits:
            key = f"{key}{div}{bits}"
            div = "_"
    out, n = key, 2
    while out in taken:
        out = f"{key}{div}{n}"
        n += 1
    taken.add(out)
    return out


def _plain(value):
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def _derived_key(type_name, action):
    """The key for a branching action with no message of its own.

    Upstream's `Emote.GetMessageKey` (EmoteScriptLib/Entity/Emote.cs:292-380),
    case for case.
    """
    stat = action.get("stat")
    by_stat = {
        "InqAttributeStat": "PropertyAttribute",
        "InqRawAttributeStat": "PropertyAttribute",
        "InqSecondaryAttributeStat": "PropertyAttribute2nd",
        "InqRawSecondaryAttributeStat": "PropertyAttribute2nd",
        "InqBoolStat": "PropertyBool", "InqFloatStat": "PropertyFloat",
        "InqIntStat": "PropertyInt", "InqInt64Stat": "PropertyInt64",
        "InqStringStat": "PropertyString",
    }
    if type_name in by_stat and stat is not None:
        return enum_get_name(by_stat[type_name], stat) or str(stat)
    if type_name in ("InqSkillStat", "InqRawSkillStat") and stat is not None:
        return enum_get_name("Skill", stat) or str(stat)
    if type_name == "InqSkillSpecialized" and stat is not None:
        return (enum_get_name("Skill", stat) or str(stat)) + "Spec"
    if type_name == "InqSkillTrained" and stat is not None:
        return (enum_get_name("Skill", stat) or str(stat)) + "Trained"
    if type_name == "InqContractsFull":
        return "ContractsFull"
    if type_name == "InqYesNo":
        return "InqYesNo"
    if type_name == "InqFellowNum":
        return "HasFellowNum"
    if type_name == "InqNumCharacterTitles":
        return "HasNumCharacterTitles"
    if type_name == "InqOwnsItems":
        wcid = action.get("weenie_Class_Id")
        return f"OwnsItem-{'' if wcid is None else _plain(wcid)}"
    if type_name == "InqPackSpace":
        return "PackSpace"
    return type_name


def _strip_delay_extent(body):
    """`Delay: 2, Tell: hi` - a leading Delay/Extent belongs to the action itself."""
    lead = {}
    while True:
        m = re.match(r"^(Delay|Extent)\s*[:=]\s*([^,]+),\s*(.*)$", body, re.I)
        if not m:
            return body, lead
        value = _number(m.group(2))
        if value is not None:
            lead[m.group(1).lower()] = value
        body = m.group(3)


INDENT = "    "      # one level, as `render` writes it


def _indent_of(raw):
    """The run of whitespace a line starts with."""
    return raw[:len(raw) - len(raw.lstrip())]


def _readings(ws):
    """How far in a line starts, read every way an editor might show it: the
    compiler's own (each character one: a tab is 1), a tab worth w columns
    (w = 2 to 8) as a tab stop, and as a flat w. Two lines whose order differs
    between readings are nested by what a tab is worth - the same text a
    different tree on another screen."""
    out = [len(ws)]
    for w in range(2, 9):
        col = 0
        for ch in ws:
            col = (col // w + 1) * w if ch == "\t" else col + 1
        out.append(col)
        out.append(sum(w if ch == "\t" else 1 for ch in ws))
    return out


def _sign(x):
    return (x > 0) - (x < 0)


def indent_clash(lines):
    """(i, j): the first line (0-based, i) whose indentation cannot be told
    apart from an earlier line j's without knowing what a tab is worth, else
    None. Spaces alone, tabs alone, and a mix that every reading orders the
    same way (a tab, then four spaces for each level deeper) all pass."""
    seen = {}               # indentation -> the first line that has it
    for i, raw in enumerate(lines):
        if not raw.strip():
            continue
        ws = _indent_of(raw)
        if ws in seen:
            continue
        mine = _readings(ws)
        for other, j in seen.items():
            if "\t" not in ws and "\t" not in other:
                continue
            theirs = _readings(other)
            if len({_sign(a - b) for a, b in zip(mine, theirs)}) > 1:
                return i, j
        seen[ws] = i
    return None


def tabs_to_spaces(text):
    """The text with each tab in a line's indentation made four spaces, when no
    two of its lines' indentations clash (`indent_clash`); else unchanged. Tabs
    after the first word are left where they stand."""
    if "\t" not in text:
        return text
    lines = text.split("\n")
    if indent_clash(lines) is not None:
        return text
    return "\n".join(_indent_of(l).replace("\t", INDENT) + l[len(_indent_of(l)):]
                     for l in lines)


def parse(text, object_id=None):
    """Read an EmoteScript into emote sets. Never raises; errors are reported."""
    text = str(text or "")
    lines = (text[1:] if text.startswith("\ufeff") else text).splitlines()   # as the compiler's ReadAllLines
    clash = indent_clash(lines) if "\t" in text else None
    if clash is not None:
        i, j = clash
        return Script(sets=[], errors=[ScriptError(
            i + 1, lines[i].strip(),
            f"this line mixes tabs and spaces, and its indentation cannot be told from line {j + 1}'s "
            f"without knowing what a tab is worth, so it could sit at a different depth in another "
            f"editor. Use the same on every line: {len(INDENT)} spaces for each level")])
    sets, errors, taken = [], [], set()
    # [[set, indent of its actions, last_action, type_name, indent of its header]]
    stack = []
    branching = []      # (type name, action, its set) for every branching action
    nested = {}         # id(action) -> the rows of the sets that took its message

    for i, raw in enumerate(lines, 1):
        if not raw.strip():
            continue
        indent = len(raw) - len(raw.lstrip())
        body = raw.strip()
        dashed = body.startswith("-")
        if dashed:
            body = body[1:].strip()
        if not body:
            continue
        if not dashed and body.split(":", 1)[0].strip() == STAMP_WORD:
            continue                     # the toolkit's stamp: not an emote, never an error
        body, lead = _strip_delay_extent(body)
        head, args = _directive(body)

        type_name, type_value = _emote_type(head)
        cat_name, cat_value = _category(head)

        # Upstream's rule, verbatim: an action wins unless it is `Give`, which is
        # both an action and a category and is told apart by the leading dash.
        as_action = (type_name is not None and type_name != "Give") or \
                    (dashed and type_name is not None)
        if not as_action and cat_name is not None:
            # Close any set whose last action cannot take a nested block, and any
            # set indented at or past this line.
            while stack:
                top = stack[-1]
                if top[2] is not None and top[3] in VALID_BRANCHES \
                        and top[1] <= indent:
                    break
                stack.pop()
            row = {"category": cat_value, "probability": 1.0}
            if object_id is not None:
                row["object_Id"] = object_id
            _set_args(cat_name, args, row, i, errors)
            if stack:
                parent = stack[-1]
                allowed = VALID_BRANCHES.get(parent[3], [])
                if cat_name not in allowed:
                    errors.append(ScriptError(
                        i, body,
                        f"{cat_name} cannot follow {parent[3]}"
                        + (f"; it takes {', '.join(allowed)}" if allowed else "")))
                elif row.get("quest") is None:
                    row["quest"] = parent[2].get("message")
                    nested.setdefault(id(parent[2]), []).append(row)
            es = EmoteSet(fields=row, actions=[])
            sets.append(es)
            stack.append([es, indent, None, None, indent])
            continue

        if type_name is None:
            errors.append(ScriptError(i, body,
                                      f"{head!r} is not an emote or a category"))
            continue
        if not stack:
            errors.append(ScriptError(i, body,
                                      "an action needs a category above it"))
            continue
        # An action back at its set's depth after a nested block belongs to the
        # set, not to the block: upstream writes the block straight under the
        # action that branches to it, and the set's own actions carry on after.
        while len(stack) > 1 and stack[-1][4] > indent:
            stack.pop()
        action = _parse_action(type_name, type_value, args, i, errors)
        action.update(lead)
        if type_name in VALID_BRANCHES:
            action["message"] = _message_key(type_name, action, taken)
            branching.append((type_name, action, stack[-1][0]))
        top = stack[-1]
        action["order"] = len(top[0].actions)
        top[0].actions.append(action)
        top[1] = indent
        top[2] = action
        top[3] = type_name

    _unshare(branching, nested, sets, taken)
    return Script(sets=sets, errors=errors)


def _unshare(branching, nested, sets, taken):
    """Give a quest or event action upstream's own key where its plain one is shared.

    The sets nested under an action are meant for that action alone. ACE looks a
    branch set up by category and quest, ignoring case (EmoteManager.cs:1523-
    1526), so when another branching action that can take one of the nested sets'
    categories has the same message, or another set of one of those categories
    has it as its quest, the nested sets would be found by the wrong caller, or
    the caller would find the wrong set. Only then is the key made the file's
    own, as upstream makes every key (`_message_key` with `keep` off), and the
    sets nested under it follow. A weenie written by `render` never has this: a
    set two actions reach is not nested.
    """
    shared = []
    for type_name, action, _owner in branching:
        rows = nested.get(id(action))
        msg = action.get("message")
        if not rows or msg is None or "@" in msg or not (
                "Quest" in type_name or "Event" in type_name):
            continue
        mine = {enum_get_name("EmoteCategory", r.get("category")) for r in rows}
        want = msg.lower()
        ids = {id(r) for r in rows}
        if any(other is not action
               and str(other.get("message") or "").lower() == want
               and mine & set(VALID_BRANCHES.get(other_type, []))
               for other_type, other, _ in branching) or any(
                id(es.fields) not in ids
                and str(es.fields.get("quest") or "").lower() == want
                and enum_get_name("EmoteCategory", es.fields.get("category")) in mine
                for es in sets):
            shared.append((type_name, action, rows))
    # Keyed in file order against every other key, as upstream keys them, so the
    # first keeps its plain name where that is free: cow.es's `InqQuest:
    # cowtipcounter` stays `cowtipcounter`, its `InqQuestSolves: cowtipcounter,
    # 300` becomes `cowtipcounter@300`, as the compiler's cow.sql has them.
    taken -= {action["message"] for _t, action, _r in shared}
    for type_name, action, rows in shared:
        key = _message_key(type_name, action, taken, keep=False)
        action["message"] = key
        for row in rows:
            row["quest"] = key


# ---- rendering: emote sets back to script ---------------------------------
#
# The shape is upstream's `Converter.BuildScript` (EmoteScriptLib/Converter.cs:
# 226-269), which is also what WeenieFab writes: a set that exactly one action
# branches to is written straight under that action, and everything else stands
# at the top level in the weenie's own order. One line per action, carrying only
# what the action does - `Give: Gauntlet Coin (52797), 2`, not
# `Give: Gauntlet Coin (52797), 2, 0, 0, DestinationType: Undef, TryToBond: false`.
#
# Unlike upstream, nothing is dropped that ACE reads. Upstream's one-line forms
# leave out any field they have no slot for - a luminance award stored in
# HeroXP64, a Palette on a TakeItems - and a script that goes back to the
# database without them is a different weenie. Here such a field is written by
# name, and only a value that does exactly what an empty column does is left out.

# Columns whose value, when it is this, does what an empty column does in ACE -
# so writing it says nothing. Each is a `?? x` in ACE's EmoteManager.cs, or a
# column no emote in ACE.Server reads at all. (ACEmulator/ACE @ aadedb3, 212e05e)
_ABSENT = {
    # Give 379-390, InqOwnsItems 584, TakeItems 1302: `emote.StackSize ?? 1`
    "stack_Size": 1,
    # Give 390: `emote.Palette ?? 0, emote.Shade ?? 0`; nothing else reads them
    "palette": 0, "shade": 0,
    # AwardLuminance 138, SpendLuminance 1249: `Amount64 ?? HeroXP64 ?? 0` -
    # the only two reads
    "hero_X_P_64": 0,
    # never read by any emote: `destination_Type` is DestinationType.Undef
    "destination_Type": 0, "try_To_Bond": False,
}

# Plain counts, written the way people read them: `AwardXP: 75,000,000`
_GROUPED = {"amount", "amount_64", "hero_X_P_64", "stack_Size",
            "min", "max", "min_64", "max_64"}


def _absent(col, value):
    if value is None:
        return True
    if col not in _ABSENT:
        return False
    if isinstance(_ABSENT[col], bool):
        return not value
    return value == _ABSENT[col]


def _num(col, value):
    if col in _GROUPED and isinstance(value, int) and not isinstance(value, bool):
        return f"{value:,}"
    return _plain(value)


def _weenie_label(value, names):
    """`Gauntlet Coin (52797)` when the name is known and survives being read back."""
    label = (names or {}).get(int(value)) if value is not None else None
    # A name with a comma or bracket in it would not survive being read back, and
    # the id is what matters: "Trade Note (5,000)" is real.
    if label and not re.search(r"[,()]", label):
        return f"{label} ({_plain(value)})"
    return _plain(value)


def _set_header(es, inherited_quest, names=None):
    """`Refuse: Helm of Tremb'Orh (52817)` / `HeartBeat: Style: NonCombat, ...`."""
    f = es.fields
    cat = enum_get_name("EmoteCategory", f.get("category")) or str(f.get("category"))
    bits = []
    defaults = SET_FIELDS.get(cat, ["Quest"])
    if "Quest" in defaults and f.get("quest") and f.get("quest") != inherited_quest:
        bits.append(str(f["quest"]))
    if "WeenieClassId" in defaults and f.get("weenie_Class_Id") is not None:
        bits.append(_weenie_label(f["weenie_Class_Id"], names))
    if f.get("vendor_Type") is not None:
        bits.append(enum_get_name("VendorType", f["vendor_Type"])
                    or str(f["vendor_Type"]))
    if f.get("style") is not None:
        bits.append("Style: " + (enum_get_name("MotionStance", f["style"])
                                 or str(f["style"])))
    if f.get("substyle") is not None:
        bits.append("Substyle: " + (enum_get_name("MotionCommand", f["substyle"])
                                    or str(f["substyle"])))
    prob = f.get("probability")
    if prob is None or prob != 1.0:
        bits.append("Probability: " + ("" if prob is None else _plain(prob)))
    if f.get("min_Health") is not None:
        bits.append("MinHealth: " + _plain(f["min_Health"]))
    if f.get("max_Health") is not None:
        bits.append("MaxHealth: " + _plain(f["max_Health"]))
    return f"{cat}:" + (" " + ", ".join(bits) if bits else "")


# Columns that are not arguments: structure, or written as a prefix
_NOT_ARGS = {"type", "order", "delay", "extent", "object_Id", "emote_Id"}


def _action_args(type_name, a, names=None, spells=None, skip=()):
    """The arguments of one action, in the order the script writes them.

    Positional while nothing has been left out; once an argument is left out,
    the ones after it are written by name, or they would be read into the wrong
    slot - `InqOwnsItems: Red Society Band (52785), OwnsItem-52785` reads the key
    as a stack size. Anything the type's own list does not cover is appended by
    name rather than dropped: upstream routes a few named arguments to columns its
    positional list never mentions - `AwardLevelProportionalXP: .05, Max: 150`
    writes `max`, not `max_64`.

    `skip` holds columns to leave out on purpose: a branch key the reader will
    work out again by itself.
    """
    out = []
    used = set(skip)
    gap = False
    defaults = DEFAULT_FIELDS.get(type_name, [])
    # A text with a comma in a type that has other positional fields is read back
    # split at the comma, here and in upstream (Emote_Line.cs:274-290), which splits
    # only before a field name (Line.cs:198-239). So from that text on, every field
    # is written by name.
    comma_at = None
    if len(defaults) > 1:
        for fname in defaults:
            col = ACTION_COLUMN.get(fname)
            if (fname in _TEXT_FIELDS and col and col not in used
                    and ", " in str(a.get(col) or "")):
                comma_at = fname
                break

    def put(fname, text):
        out.append(f"{fname}: {text}" if gap else text)

    for fname in defaults:
        if fname == comma_at:
            gap = True
        if fname == "Angles":
            if a.get("angles_W") is None:
                gap = True
                continue
            put(fname, " ".join(_plain(a.get(k, 0)) for k in
                                ("angles_W", "angles_X", "angles_Y", "angles_Z")))
            used |= {"angles_W", "angles_X", "angles_Y", "angles_Z"}
            continue
        if fname == "OriginAngles":
            if a.get("origin_X") is None:
                gap = True
                continue
            text = "[" + " ".join(_plain(a.get(k, 0)) for k in
                                  ("origin_X", "origin_Y", "origin_Z")) + "]"
            if a.get("angles_W") is not None:
                text += " " + " ".join(_plain(a.get(k, 0)) for k in
                                       ("angles_W", "angles_X", "angles_Y",
                                        "angles_Z"))
            put(fname, text)
            used |= {"origin_X", "origin_Y", "origin_Z",
                     "angles_W", "angles_X", "angles_Y", "angles_Z"}
            continue
        if fname == "Position":
            if a.get("obj_Cell_Id") is None:
                gap = True
                continue
            origin = " ".join(_plain(a.get(k, 0)) for k in
                              ("origin_X", "origin_Y", "origin_Z"))
            text = f"0x{int(a['obj_Cell_Id']):08X} [{origin}]"
            if a.get("angles_W") is not None:
                text += " " + " ".join(_plain(a.get(k, 0)) for k in
                                       ("angles_W", "angles_X", "angles_Y",
                                        "angles_Z"))
            put(fname, text)
            used |= {"obj_Cell_Id", "origin_X", "origin_Y", "origin_Z",
                     "angles_W", "angles_X", "angles_Y", "angles_Z"}
            continue
        if fname in RANGE_FIELDS:
            lo_col, hi_col = RANGE_FIELDS[fname]
            lo, hi = a.get(lo_col), a.get(hi_col)
            used |= {lo_col, hi_col}
            if lo is None and hi is None:
                gap = True
                continue
            if lo is not None and hi is not None:
                put(fname, f"{_num(lo_col, lo)} - {_num(hi_col, hi)}")
            elif hi is not None:
                out.append(f"Max: {_num(hi_col, hi)}")
            else:
                put(fname, _num(lo_col, lo))
            continue
        if fname in STAT_FIELDS:
            used.add("stat")
            if a.get("stat") is None:
                gap = True
                continue
            put(fname, enum_get_name(NAMED[fname], a["stat"]) or str(a["stat"]))
            continue
        if fname == "CharacterTitle":
            used.add("amount")
            if a.get("amount") is None:
                gap = True
                continue
            put(fname, enum_get_name("CharacterTitle", a["amount"])
                or str(a["amount"]))
            continue
        if fname == "Percent":
            used.add("percent")
            if a.get("percent") is None:
                gap = True
                continue
            put(fname, _plain(a["percent"]))
            continue
        col = ACTION_COLUMN.get(fname)
        if col is None:
            gap = True
            continue
        skipped = col in used
        used.add(col)
        if skipped or _absent(col, a.get(col)):
            gap = True
            continue
        value = a[col]
        if fname == "WeenieClassId":
            # "Give: Tipped Pack Cow (33965)" - the name is a comment the parser
            # throws away, and the whole point of a script is being readable.
            put(fname, _weenie_label(value, names))
        elif fname == "SpellId":
            put(fname, _spell_label(value, spells))
        elif fname in NAMED:
            put(fname, enum_get_name(NAMED[fname], value) or str(value))
        elif FIELD_TYPES.get(fname) == "Bool":
            put(fname, "true" if value else "false")
        elif FIELD_TYPES.get(fname) == "String":
            put(fname, _text(value))
        else:
            put(fname, _num(col, value))

    # whatever the argument list did not cover, named explicitly
    for fname, col in ACTION_COLUMN.items():
        if col in used or col in _NOT_ARGS or _absent(col, a.get(col)):
            continue
        value = a[col]
        if fname == "SpellId":
            out.append(f"{fname}: " + _spell_label(value, spells))
        elif fname in NAMED:
            out.append(f"{fname}: " + (enum_get_name(NAMED[fname], value)
                                       or _plain(value)))
        elif FIELD_TYPES.get(fname) == "Bool":
            out.append(f"{fname}: " + ("true" if value else "false"))
        elif FIELD_TYPES.get(fname) == "String":
            out.append(f"{fname}: {_text(value)}")
        else:
            out.append(f"{fname}: {_num(col, value)}")
    return out


def _text(value):
    """A text argument as the reader will take it back, every character kept.

    The reader trims a line and takes one matched pair of quote marks off, so text
    that is empty, starts or ends with a space, or is itself wrapped in quote marks
    (a Harbinger's whole speech is) is written inside a pair of its own, its quote
    marks written `\\"` as upstream does (Line.cs:247-258). Anything else is written
    as it is: `Tell: He said "no".`
    """
    text = str(value)
    if text == "" or text != text.strip() or (
            len(text) >= 2 and text[0] == '"' and text[-1] == '"'):
        return '"' + text.replace('"', '\\"') + '"'
    return text


def _spell_label(value, spells):
    """`2046 - Portal to Teth`, as upstream and WeenieFab write a spell.

    The name comes from the spell table, not the SpellId enum: the enum names
    2046 `BaelzharonPortalExile`, which is not the spell the player sees cast.
    """
    name = (spells or {}).get(int(value))
    if name and "," not in name:
        return f"{int(value)} - {name}"
    return enum_get_name("SpellId", value) or _plain(value)


def _action_line(a, names=None, spells=None, skip=()):
    type_name = enum_get_name("EmoteType", a.get("type")) or str(a.get("type"))
    # A quest's message is written whole, `@` and all: the reader keeps it as
    # written (`_message_key`), so taking a range suffix off would lose it.
    args = _action_args(type_name, a, names, spells, skip)
    lead = []
    if a.get("delay"):
        lead.append(f"Delay: {_plain(a['delay'])}")
    if a.get("extent") is not None and a["extent"] != 1:
        lead.append(f"Extent: {_plain(a['extent'])}")
    text = type_name + (": " + ", ".join(args) if args else "")
    return ", ".join(lead + [text]) if lead else text


def _branch_categories():
    return {c for cats in VALID_BRANCHES.values() for c in cats}


def _loose(sets):
    """Categories some branching action here looks up with no key at all.

    ACE filters a lookup by quest only when it is given one (EmoteManager.cs:
    1523-1526), so an InqYesNo with an empty message runs whichever TestSuccess
    set comes first, whatever its quest. Every set of such a category competes
    with every other, and none may move.
    """
    out = set()
    for es in sets:
        for a in es.actions:
            tname = enum_get_name("EmoteType", a.get("type"))
            if tname in VALID_BRANCHES and a.get("message") is None:
                out.update(VALID_BRANCHES[tname])
    return out


def _competes(es, loose, branch_cats):
    """Which sets ACE could choose between when it picks this one.

    Every branch category is looked up with the branching action's message as
    the quest (EmoteManager.cs:400-750, OnQuest 2032-2040, Confirmation.cs:222),
    compared ignoring case (1526), and the winner is the first of the lowest
    probability above the roll (1546-1552) - a stable sort, so between sets
    that compete, file order decides ties. Every other category is looked up by
    category and whatever else the caller has, so all its sets compete.
    """
    f = es.fields
    cat = enum_get_name("EmoteCategory", f.get("category"))
    if cat in branch_cats and cat not in loose:
        return (f.get("category"), str(f.get("quest") or "").lower())
    return (f.get("category"), None)


def ace_order(sets):
    """The sets reordered so two lists ACE treats the same come out equal.

    Writing a script moves a branch set under the action that calls it, so the
    sets do not come back in the weenie's order. That is safe exactly when no two
    sets that compete for the same lookup swap places; sorting by what competes,
    stably, makes that a plain comparison.
    """
    sets = list(sets or [])
    loose, branch_cats = _loose(sets), _branch_categories()

    def key(es):
        cat, quest = _competes(es, loose, branch_cats)
        return (cat if cat is not None else -1, quest is not None, quest or "")
    return sorted(sets, key=key)


def ace_actions(es):
    """A set's actions in the sequence ACE runs them: by `order`, as ACE sorts
    them when it loads a weenie (WeenieConverter.cs:191). The sort is stable, so
    actions with no number keep their place."""
    return sorted(es.actions, key=lambda r: (r.get("order") is None,
                                             r.get("order") or 0))


def same_action(a, b):
    """True when two action rows do the same thing in ACE.

    The columns in `_ABSENT` hold either their do-nothing value or nothing; a
    script leaves the first out and reads back the second. An action's `order` is
    not compared: ACE reads a set's actions sorted by it and keeps no number
    (WeenieConverter.cs:191, and PropertiesEmoteAction has no Order), then runs
    them by their place in that list (EmoteManager.cs:1605, 1668-1669), so only
    the sequence counts - and a script, like upstream's (SQLWriter.cs writes `i`),
    numbers them from 0. Compare lists put in that sequence: `ace_actions`.
    """
    keys = (set(a) | set(b)) - {"object_Id", "emote_Id", "order"}
    for k in keys:
        if k.startswith("_"):
            continue
        x, y = a.get(k), b.get(k)
        if x == y or (_absent(k, x) and _absent(k, y)):
            continue
        return False
    return True


def render(emote_sets, indent=INDENT, names=None, spells=None):
    """Emote sets as an EmoteScript, with the branch chains nested.

    `names` maps weenie ids to names and `spells` spell ids to the spell table's
    names; both are only labels, and the reader ignores them. Each set's actions
    are written in the sequence ACE runs them (`ace_actions`), whatever order the
    weenie's file lists them in.
    """
    sets = [EmoteSet(fields=es.fields, actions=ace_actions(es))
            for es in emote_sets or []]
    loose, branch_cats = _loose(sets), _branch_categories()

    # Which actions branch to each set: those whose categories include the set's
    # and whose message is the set's quest (upstream EmoteTable.GetLinks,
    # EmoteScriptLib/EmoteTable.cs:68-83) - ignoring case, as ACE matches them
    # (EmoteManager.cs:1523-1526), so a set two spellings reach is not nested.
    callers = {i: [] for i in range(len(sets))}
    for pi, es in enumerate(sets):
        for ai, a in enumerate(es.actions):
            tname = enum_get_name("EmoteType", a.get("type"))
            if tname not in VALID_BRANCHES or a.get("message") is None:
                continue
            for si, target in enumerate(sets):
                cat = enum_get_name("EmoteCategory", target.fields.get("category"))
                if cat in VALID_BRANCHES[tname] and str(
                        target.fields.get("quest") or "").lower() \
                        == a["message"].lower():
                    callers[si].append((pi, ai))

    # Quests that differ only in case are one lookup to ACE but two to the
    # linking rule, which could nest one and leave the other: keep both put.
    spellings = {}
    for es in sets:
        k = _competes(es, loose, branch_cats)
        if k[1] is not None:
            spellings.setdefault(k, set()).add(es.fields.get("quest"))

    # A set is written under its caller when there is exactly one (upstream's
    # EmoteSet.Inline, Entity/EmoteSet.cs:158). One called from several places is
    # a shared jump target - a subroutine - and stands on its own, or the first
    # caller would swallow it and every other caller would lose its destination.
    parent = {}
    for si, found in callers.items():
        k = _competes(sets[si], loose, branch_cats)
        if len(found) == 1 and k[1] is not None and len(spellings[k]) == 1:
            parent[si] = found[0]
    # A set that would end up nested inside itself - a loop of calls - is never
    # reached from the top, so it stands at the top instead.
    for si in list(parent):
        seen, p = {si}, parent.get(si)
        while p is not None:
            if p[0] in seen:
                parent.pop(si, None)
                break
            seen.add(p[0])
            p = parent.get(p[0])
    kids = {}
    for si in sorted(parent):
        kids.setdefault(parent[si], []).append(si)

    out = []
    taken = set()       # the branch keys the reader will have handed out so far

    def emit(si, depth, inherited):
        es = sets[si]
        out.append(indent * depth + _set_header(es, inherited, names))
        for ai, a in enumerate(es.actions):
            skip = ()
            tname = enum_get_name("EmoteType", a.get("type"))
            if tname in VALID_BRANCHES:
                # A key the reader would work out for itself is not written:
                # `InqOwnsItems: Red Society Band (52785)` comes back keyed
                # OwnsItem-52785 by itself. The reader numbers repeats across the
                # whole file, so ask it in the order it will read them.
                msg = a.get("message")
                quest = "Quest" in tname or "Event" in tname
                if msg is not None and not quest:
                    probe = {k: v for k, v in a.items() if k != "message"}
                    if _message_key(tname, probe, set(taken)) == msg:
                        skip = ("message",)
                        _message_key(tname, probe, taken)
                if not skip:
                    _message_key(tname, a, taken)
            out.append(indent * (depth + 1) + "- "
                       + _action_line(a, names, spells, skip))
            for child in kids.get((si, ai), []):
                emit(child, depth + 2, a.get("message"))

    first = True
    for si in range(len(sets)):
        if si in parent:
            continue
        if not first:
            out.append("")
        first = False
        emit(si, 0, None)
    return "\n".join(out) + "\n"
