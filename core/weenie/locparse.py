"""Turn a pasted location into position-table columns.

A location gets copied around in several shapes - out of the client, out of a
server console, out of a `.sql` comment ACE wrote - and they are all the same
seven numbers behind a landmark cell id:

    0xE6D3000E [37.881401 134.464005 218.000000] -0.866025 0.000000 0.000000 -0.500000
    @teleloc 0xE6D3000E [37.881401 134.464005 218.000000] -0.866025 0 0 -0.5
    /* @teleloc 0xE6D3000E [...] ... */;
    Location: 0xE6D3000E 37.881401 134.464005 218.000000 -0.866025 0 0 -0.5

So rather than matching a format, this finds a hex cell id and then the next seven
numbers, and ignores everything else - brackets, commas, labels, the comment
wrapper, the trailing semicolon. Anything that does not hold a cell id and seven
numbers is refused rather than half-read: a position filled in with the wrong
numbers puts an NPC inside a wall, and silence is a worse way to find that out
than a message.
"""
import re

CELL = re.compile(r"0[xX]([0-9A-Fa-f]{1,8})")
NUMBER = re.compile(r"[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?")

FIELDS = ("obj_Cell_Id", "origin_X", "origin_Y", "origin_Z",
          "angles_W", "angles_X", "angles_Y", "angles_Z")


def parse_one(text):
    """One location's columns, or None. The first cell id in the text wins."""
    if not text:
        return None
    m = CELL.search(str(text))
    if not m:
        return None
    rest = str(text)[m.end():]
    # the seven numbers after the cell id - a bare hex digit run cannot be
    # mistaken for one, because the cell id itself has been cut away first
    nums = NUMBER.findall(rest)
    if len(nums) < 7:
        return None
    try:
        values = [float(n) for n in nums[:7]]
    except ValueError:
        return None
    cell = int(m.group(1), 16)
    return dict(zip(FIELDS, [cell] + values))


def parse(text):
    """Every location in a block of text, in the order they appear.

    Several at once because that is how they arrive - a handful of lines pasted
    out of a spreadsheet or a chat log.
    """
    if not text:
        return []
    out = []
    s = str(text)
    for m in CELL.finditer(s):
        got = parse_one(s[m.start():])
        if got is not None:
            out.append(got)
    # Overlapping matches: a cell id inside a previous location's numbers would be
    # read twice. Dropping an entry whose cell id repeats the one before it with
    # the same origin is enough, and keeps genuinely repeated positions.
    deduped = []
    for row in out:
        if deduped and row == deduped[-1]:
            continue
        deduped.append(row)
    return deduped


def describe(row):
    """"0xE6D3000E  [37.88 134.46 218.00]" - what was understood, to show back."""
    if not row:
        return ""
    return ("0x{:08X}  [{:.3f} {:.3f} {:.3f}]  {:.3f} {:.3f} {:.3f} {:.3f}".format(
        row["obj_Cell_Id"], row["origin_X"], row["origin_Y"], row["origin_Z"],
        row["angles_W"], row["angles_X"], row["angles_Y"], row["angles_Z"]))
