"""ACE's breakdown of a wielded-treasure table, as its SQL writer writes it.

A weenie's WieldedTreasureType (and DeathTreasureType, InventoryTreasureType or
ShopTreasureType, when the id is a wielded table) is written with every set the
table can give, and a generator's treasure row with the same after "something
from one or more sets from Wielded Treasure Table id: N". This is a port of
SQLWriter.GetValuesForTreasureDID (ACEmulator/ACE @ 212e05e,
Source/ACE.Database/SQLFormatters/SQLWriter.cs:275-406), line for line, so the
toolkit writes the comment ACE would write rather than keeping the one it read.

**The arithmetic is single precision.** Probability, Shade and StackSizeVariance
are C# floats (TreasureWielded.cs), and every sum and product here is float
arithmetic, rounded to 32 bits at each step (`_f`). The running total of a set is
what decides "chance of nothing", and a double total would land on the other
side of 1.0 for some sets.

**The numbers are .NET's formatting.** `{x,6:#.00}` takes a float to 7
significant digits (a double to 15) before rounding to two decimals, half away
from zero, and writes no leading zero: 0.64% is "   .64". A float's plain
`{x}` is its shortest round-trip form. `_hash00` and `_plain` do the same.

The rows come from `core/data/treasure wielded.json` ("tools/build treasure.py"),
in the order ACE reads them back: the order they were inserted.
"""
import json
import math
import os
import struct
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal

from .csfmt import enum_get_name

DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "data", "treasure wielded.json")
PAD = "\n" + " " * 35                 # Environment.NewLine and the writer's indent


class Missing(Exception):
    """ACE would throw here - a weenie with no name (WeenieNames[...]) or a
    subset deeper than any opened - so there is no comment to match."""


def _f(x):
    """A value rounded to a C# float."""
    return struct.unpack("<f", struct.pack("<f", x))[0]


def _hash00(x, single=True):
    """`x.ToString("#.00")`: 7 (float) or 15 (double) significant digits, then
    two decimals rounded half away from zero; no digit before the point for
    a value under 1."""
    if x == 0:
        return ".00"
    d = Decimal(x)                    # the binary value exactly
    sig = 7 if single else 15
    q = Decimal(1).scaleb(d.copy_abs().adjusted() - sig + 1)
    d = d.quantize(q, rounding=ROUND_HALF_EVEN)
    d = d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    whole, frac = f"{abs(d):.2f}".split(".")
    return ("-" if d < 0 else "") + ("" if whole == "0" else whole) + "." + frac


def _plain(x):
    """A float's own ToString(): the shortest digits that read back as it."""
    for p in range(1, 10):
        s = f"{x:.{p}g}"
        if _f(float(s)) == x:
            break
    m, _, e = s.partition("e")
    if e:
        exp = int(e)
        if -5 < exp < 15:
            return f"{Decimal(s):f}"
        return f"{m}E{'+' if exp > 0 else '-'}{abs(exp):02d}"
    return s


def _pct(x, single=True):
    return f"{_hash00(x, single):>6}"


def breakdown(rows, weenie_names):
    """GetValuesForTreasureDID: the text after "WieldedTreasureType - " (or
    after a generator row's label), starting with a new line. `rows` are the
    table's [wcid, palette, shade, stack, variance, probability, set start,
    has subset, continues previous set], in ACE's order."""
    treasure = ""
    set_number = 0
    set_total = 0.0
    next_starts_subset = False
    next_in_subset = False
    depth = 0
    subset_total = {}

    def nothing_from_set():
        nonlocal treasure
        if 0.0 < set_total < 1.0:
            left = _f(_f(1.0 - set_total) * 100)
            if left < _f(0.01):
                treasure += PAD + f"| {_pct(float(math.ceil(left)), single=False)}% chance of nothing from this set"
            else:
                treasure += PAD + f"| {_pct(left)}% chance of nothing from this set"

    def nothing_from_subset():
        nonlocal treasure
        if depth > 0:
            if depth not in subset_total:
                raise Missing(f"no subset open at depth {depth}")
            s = subset_total[depth]
            if 0.0 < s < 1.0:
                left = _f(_f(1.0 - s) * 100)
                lead = PAD + "|          " + " " * depth + " "
                if left < _f(0.01):
                    treasure += lead + f"{_pct(float(math.ceil(left)), single=False)}% chance of nothing from this subset"
                else:
                    treasure += lead + f"{_pct(left)}% chance of nothing from this subset"

    for wcid, palette, shade, stack, variance, prob, set_start, has_subset, continues in rows:
        shade, variance, prob = _f(shade), _f(variance), _f(prob)
        item = ""
        if stack > 1 and variance == 0:
            item += f"{stack}x "
        if stack > 1 and variance > 0:
            low = _f(stack * _f(1.0 - variance))
            low = max(1, int(math.floor(abs(low) + 0.5)) * (1 if low >= 0 else -1))
            item += f"{low}x to {stack}x " if low != stack else f"{stack}x "
        if wcid not in weenie_names:
            raise Missing(f"no name for weenie {wcid}")
        item += f"{weenie_names[wcid]} ({wcid})"
        if palette > 0:
            item += f" | Palette: {enum_get_name('PaletteTemplate', palette) or ''} ({palette})"
        if shade > 0:
            item += f" | Shade: {_plain(shade)}"
        if variance > 0:
            item += f" | StackSizeVariance: {_plain(variance)}"

        if set_start or (set_total >= 1.0 and not next_in_subset):
            if ((not next_starts_subset and not continues) or (next_starts_subset and continues)
                    or (set_total >= 1.0 and not next_starts_subset)):
                nothing_from_set()
                nothing_from_subset()
                set_number += 1
                treasure += PAD + f"# Set: {set_number}"
                next_starts_subset = next_in_subset = False
                set_total = 0.0
                if depth > 0:
                    depth -= 1
            elif next_starts_subset:
                treasure += PAD + "|       " + " " * depth + " with"
                next_starts_subset, next_in_subset = False, True
            elif next_in_subset and continues:
                next_starts_subset = next_in_subset = False
                if depth > 0:
                    depth -= 1

        if not next_in_subset:
            if _f(set_total + prob) > 1.0:
                real = _f(prob - _f(_f(set_total + prob) - 1.0))
                if _hash00(real) != _hash00(prob):
                    item += (f" | Chance adjusted down from {_hash00(_f(prob * 100))}% "
                             f"due to overage for this set")
                treasure += PAD + f"| {_pct(_f(real * 100))}% chance of {item}"
            else:
                treasure += PAD + f"| {_pct(_f(prob * 100))}% chance of {item}"
            set_total = _f(set_total + prob)
        else:
            if depth not in subset_total:
                raise Missing(f"no subset open at depth {depth}")
            treasure += PAD + "|          " + " " * depth + f" {_pct(_f(prob * 100))}% chance of {item}"
            subset_total[depth] = _f(subset_total[depth] + prob)

        if has_subset:
            next_starts_subset, next_in_subset = True, False
            depth += 1
            subset_total[depth] = 0.0

    nothing_from_subset()
    nothing_from_set()
    return treasure


_TABLE = None


def table():
    """{treasure type: rows}, read once; {} when the file is missing."""
    global _TABLE
    if _TABLE is None:
        try:
            with open(DATA, encoding="utf-8") as fh:
                got = json.load(fh)
            _TABLE = {int(k): v for k, v in got["types"].items()}
        except (OSError, ValueError, KeyError):
            _TABLE = {}
    return _TABLE
