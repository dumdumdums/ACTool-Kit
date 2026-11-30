"""Every palette set (0x0F) and every palette (0x04) in the open dat.

The Appearance editor's palette grid lists sets, and the NPC Builder's later
stages offer any palette in the dat; both need the same scan, so it is here and
not in a panel. Nothing here touches Qt: a panel's worker calls it off the GUI
thread (`Dat.read` opens a handle per thread).

`palette_sets` reads every 0x0F with `dress.read_palette_set` (ACE's PaletteSet:
the id, a count, that many palette ids) and leaves out a set that is empty or
refused. A caller that already caches sets (`Builder.palette_set`) passes its
own reader, so each set is read once for both. `palette_ids` is the 0x04 ids
alone: reading the 4,521 palettes of a real dat is the slow part, so the
listing does not, and `colours` reads one when asked. A palette is one
`core.dat.palette.read`: an `array('I')` of ARGB, or None when the dat lacks
the file or it is refused (the same answer `Library.palette` gives, without
remembering it).
"""
from core.dat import dress, palette

SET_KIND = 0x0F
PALETTE_KIND = 0x04


def palette_sets(dat, read_set=None):
    """{palette set id: [its palette ids]}, every non-empty 0x0F in the dat.

    `read_set(id)` gives a set's members or None; by default the dat's own file
    read as ACE reads it."""
    if read_set is None:
        def read_set(sid):
            return dress.read_palette_set(dat.read(sid))
    out = {}
    for e in sorted(dat.of_kind(SET_KIND), key=lambda e: e.object_id):
        got = read_set(e.object_id)
        if got:
            out[e.object_id] = got
    return out


def palette_ids(dat):
    """Every 0x04 id in the dat, ascending."""
    return sorted(e.object_id for e in dat.of_kind(PALETTE_KIND))


def colours(dat, pid):
    """One palette's ARGB colours as an array('I'), or None if the dat lacks it
    or it is refused or empty."""
    blob = dat.read(pid)
    if blob is None:
        return None
    try:
        got = palette.read(blob)
    except palette.PaletteError:
        return None
    return got or None
