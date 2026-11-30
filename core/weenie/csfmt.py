"""The bits of C# formatting that WeenieSQLWriter's output depends on.

Byte-exact output means matching .NET's semantics, not approximating them. The two
that actually bite are Enum.ToString() on a [Flags] enum and the "0.###" numeric
format, and neither has an obvious Python equivalent.
"""
import struct
from decimal import Decimal, ROUND_HALF_EVEN, ROUND_HALF_UP

from ..enums._generated import BASES, ENUMS
from ..enums._sqlmaps import FLAGS

# C# integral types -> (bit width, signed)
_WIDTH = {
    "sbyte": (8, True), "byte": (8, False),
    "short": (16, True), "ushort": (16, False),
    "int": (32, True), "uint": (32, False),
    "long": (64, True), "ulong": (64, False),
}


def coerce(enum_name, value):
    """Reinterpret a SQL value in the enum's own width and signedness.

    The property columns are signed, so a uint enum member above 0x7FFFFFFF arrives
    negative. ACE's cast reinterprets the bits; so must we, or the member never matches.
    """
    if value is None:
        return None
    bits, signed = _WIDTH.get(BASES.get(enum_name, "int"), (32, True))
    v = int(value) & ((1 << bits) - 1)
    if signed and v >= (1 << (bits - 1)):
        v -= 1 << bits
    return v


def enum_get_name(enum_name, value):
    """System.Enum.GetName: the member with exactly this value, else None.

    .NET returns the FIRST member declared with that value; dict order here is
    declaration order, so a plain scan matches.
    """
    members = ENUMS.get(enum_name)
    if not members:
        return None
    value = coerce(enum_name, value)
    for name, val in members.items():
        if val == value:
            return name
    return None


def enum_to_string(enum_name, value):
    """((SomeEnum)value).ToString().

    Non-flags: the member name, or the number as a string when nothing matches.
    Flags: .NET decomposes greedily from the largest value down, then emits the
    names in ASCENDING order separated by ", ". Anything left over means the whole
    thing renders as the raw number.
    """
    members = ENUMS.get(enum_name)
    if not members:
        return str(value)
    value = coerce(enum_name, value)

    exact = enum_get_name(enum_name, value)
    if exact is not None:
        return exact
    if enum_name not in FLAGS:
        return str(value)

    if value == 0:
        zero = enum_get_name(enum_name, 0)
        return zero if zero is not None else "0"

    remaining = value
    picked = []
    # descending by value; .NET walks its sorted value array from the top
    for name, val in sorted(members.items(), key=lambda kv: kv[1], reverse=True):
        if val == 0:
            continue
        if val & remaining == val:
            picked.append((val, name))
            remaining &= ~val
            if remaining == 0:
                break
    if remaining != 0 or not picked:
        return str(value)
    picked.sort(key=lambda p: p[0])            # back to ascending
    return ", ".join(name for _v, name in picked)


def f32(value):
    """Round a value to the nearest IEEE single, the way a C# `float` column holds it.

    Nearly every numeric column in these tables is `float`, not `double`. Stored as
    37.8814, a single actually holds 37.88140106201171875, which is why ACE writes
    "37.881401" to six places and a float64 would write "37.881400".
    """
    if value is None:
        return None
    return struct.unpack("<f", struct.pack("<f", float(value)))[0]


def _trim(s):
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s or "0"


def fmt_decimals(value, places, single=False):
    """C# ToString("0.###" / "0.######"): round half-even, then drop trailing zeros.

    Deliberately does NOT widen a single first. ACE writes the same OriginX as
    "37.8814" here but "37.881401" in the @teleloc comment: the "0.######" form
    renders the single's own shortest decimal, while "F6" formats the widened
    value. Since parsing gave us that shortest decimal already, leaving it alone
    is what reproduces the file.
    """
    if value is None:
        return ""
    if single:
        value = f32(value)
    d = Decimal(repr(float(value))).quantize(
        Decimal(1).scaleb(-places), rounding=ROUND_HALF_EVEN)
    s = format(d, "f")
    if s.startswith("-"):
        body = _trim(s[1:])
        return "-" + body if body != "0" else "0"      # C# renders -0 as 0 here
    return _trim(s)


def fmt_f6(value, single=True):
    """C# ToString("F6"): always six decimal places."""
    if value is None:
        return ""
    if single:
        value = f32(value)
    d = Decimal(repr(float(value))).quantize(Decimal("0.000001"),
                                             rounding=ROUND_HALF_EVEN)
    s = format(d, "f")
    return "0.000000" if s == "-0.000000" else s


def fmt_n0(value):
    """C# ToString("N0"): thousands separators, no decimals."""
    if value is None:
        return ""
    return f"{int(round(float(value))):,}"


def fmt_plain(value, single=False):
    """C# default interpolation of a number.

    .NET Core renders a double with the shortest string that round-trips, which is
    what Python's repr does too; an integral double still prints without a '.0'.
    """
    if value is None:
        return ""
    if isinstance(value, bool):
        return "True" if value else "False"
    if isinstance(value, int):
        return str(value)
    f = f32(value) if single else float(value)
    if f == int(f) and abs(f) < 1e16:
        return str(int(f))
    return repr(f)


def trim_negative_zero(value):
    """WeenieSQLWriter.TrimNegativeZero - -0 would otherwise print with its sign."""
    if value is None:
        return None
    return 0.0 if float(value) == 0.0 else value


def sql_string(value):
    """SQLWriter.GetSQLString: NULL, or quoted with '' doubling."""
    if value is None:
        return None
    return "'" + str(value).replace("'", "''") + "'"


def fix_null_fields(line):
    """SQLWriter.FixNullFields, applied to a finished VALUES line."""
    line = line.replace(", ,", ", NULL,")
    line = line.replace(", ,", ", NULL,")      # twice, exactly as ACE does
    line = line.replace(", )", ", NULL)")
    line = line.replace(" /*  */", "")
    return line


def pad_left(s, n):
    return str(s).rjust(n)


def pad_right(s, n):
    return str(s).ljust(n)

def fmt_single(value):
    """What ACE's SQL writers print for a `float` position or angle column:
    `{TrimNegativeZero(v):0.######}` (LandblockInstanceWriter.cs:52-58,
    WeenieSQLWriter.cs:781-787; TrimNegativeZero at SQLWriter.cs:450-463), for a
    value that is not yet a single (a position worked out here) as well as one that is.

    .NET (ACE targets net10.0, ACE.Database.csproj:4) formats a float against a
    custom format string in two roundings: first to 7 significant digits of the
    single's exact value (SinglePrecisionCustomFormat; ties to even, as Dragon4
    rounds), then those digits to the format's 6 decimals, a 5 rounding away from
    zero (Number.Formatting.cs, RoundNumber). So 123.456789 is written 123.4568, and
    1234.5625 (a single exactly) 1234.562 - not to six places. Trailing zeros go; a
    value that rounds to nothing is 0 (TrimNegativeZero turns "-0" into "0").

    TrimNegativeZero parses the first result back to a single and the writer formats
    that again. The second pass cannot change the digits: the single nearest the
    7-digit text is the original whenever singles there are spaced wider than the
    7th digit, and lies within half a 7th digit of the text when they are narrower,
    so it rounds back to the same text. It is not done twice here.
    """
    if value is None:
        return ""
    d = Decimal(f32(value))                   # the single's exact value
    seven = d.quantize(Decimal(1).scaleb(d.adjusted() - 6), rounding=ROUND_HALF_EVEN)
    six = seven.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
    if six == 0:
        return "0"
    return _trim(format(six, "f"))


def fmt_f6_single(value):
    """`{TrimNegativeZero(v):F6}`, ACE's @teleloc numbers: the single that
    TrimNegativeZero gives back, its exact value to six places (F formats are
    correctly rounded in .NET Core 3.0 and later)."""
    if value is None:
        return ""
    x = f32(float(fmt_single(value)))        # 0, never -0, or at least 0.000001
    return format(Decimal(x).quantize(Decimal("0.000001"), rounding=ROUND_HALF_EVEN), "f")


def fmt_decimals_keep(value, places, single=False):
    """Like fmt_decimals, but never throws away precision the value actually has.

    ACE's "0.######" truncates origins and angles to six decimals, so its own
    exporter would turn -0.17364818 into -0.173648. Everything ACE wrote already
    fits in six places, so this is byte-identical on ACE's own files; it only
    diverges for hand-authored content that carries more digits, which it keeps.
    """
    if value is None:
        return ""
    short = fmt_decimals(value, places, single=single)
    try:
        if float(short) == float(value):
            return short
    except (TypeError, ValueError):
        return short
    full = repr(float(value))
    if "e" in full or "E" in full:      # keep ACE's shape rather than exponent form
        return short
    return _trim(full)
