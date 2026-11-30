"""The WCID space as a picture: every project's ranges on one number line.

No widget here. `Space` is worked out once from a `Survey` (and the stock
numbers); `View` turns it into things to draw for one width, zoom and position
(`View.layout`), and says what is under a point (`View.at`, `describe`; a point on a run of a project's weenies outside its
ranges is told in `Hit.outside`, which the right-click menu offers to bring in). The
panel's map widget paints what `layout` prepared and nothing else, so the work
is done when the survey or the view changes, never in a paint, and all of it
can be tested and timed without a window. Nothing is read from disk.

**The line is folded, not linear.** A WCID can be anything up to 4,294,967,295;
stock ACE-World ends in the tens of thousands and a project's numbers can be in
the millions, so a plain line is one sliver and a desert. The line is cut into
*segments* - each stretch that holds something: a range, a run of stock
numbers, a project's weenies that sit outside its ranges - and the empty
stretch between two segments is folded into a short joint that says how many
numbers it skips ("gap of 812,000"). Inside a segment the line is linear, so
used and free numbers are where they are. A segment's share of the width grows
with the number of digits in its size (2 + log10): a range of a million is
wider than a range of a hundred, but the hundred can still be seen and read on
first open. A segment that holds only stock numbers gets half that: it is the
background, not his work. Ranges that overlap share a segment (so the overlap
is drawn to scale); ranges that only touch do not.

On top of that the whole line can be magnified and moved (`zoom_at`, `pan`,
`fit_all`, `fit_span`), which is how one range is looked at closely.

**What is drawn.** A lane for the stock numbers (how densely a stretch is
taken, in three steps, never a mark a number unless there is room), and a lane
a project: each range a bar, its bands inside it, the numbers its weenies take
filled (by density while a pixel is many numbers), another project's weenie
inside the range, a weenie outside every range of its project, a weenie of
another kind than its band, and where two ranges overlap. Reference files take
no number and are not drawn.

A project's colour is an index into a fixed set, from its name (`colour_of`), so
it is the same every time. When a project's own colour is already another's
(an earlier project in the registry's order) it takes the next one free, while
any is; past the set's size two projects share one, which is why every lane
carries its name and every hover says it in words.
"""
import bisect
import math
import zlib
from dataclasses import dataclass, field

from . import projects as pj

COLOURS = 7                 # how many colours the panel's set has
BASE = 1000.0               # the whole line's width in units, before zoom
JOINT = 24.0                # a folded gap's width in units (less when there are many)
STOCK_JOIN = 5000           # stock numbers closer than this are one run
STRAY_JOIN = 200            # a project's weenies outside its ranges, likewise
STRAY_PAD = 20              # ... and the empty numbers drawn either side of such a run
MOST_PX = 14.0              # the closest zoom: pixels a number
STOCK = -1                  # the stock lane's index


def colour_of(name):
    """A project's place in the colour set: from its name, any case, nothing else."""
    return zlib.crc32(" ".join(str(name).lower().split()).encode("utf-8")) % COLOURS


@dataclass
class Segment:
    first: int
    last: int
    u0: float = 0.0
    u1: float = 0.0

    @property
    def size(self):
        return self.last - self.first + 1


@dataclass
class Bar:
    project: str
    index: int                  # which of the project's ranges, as the registry keeps them
    range: object


@dataclass
class Lane:
    project: str
    colour: int
    bars: list = field(default_factory=list)
    own: list = field(default_factory=list)       # sorted: the numbers its weenies take inside its ranges
    loose: list = field(default_factory=list)     # ... of a project with no ranges at all
    strays: list = field(default_factory=list)    # ... outside every range of a project that has some
    foreign: list = field(default_factory=list)   # inside its ranges, taken by another project's file
    odd: list = field(default_factory=list)       # of another kind than the band they are in
    overlaps: list = field(default_factory=list)  # (first, last) shared with another range
    hues: dict = field(default_factory=dict)      # range index -> "#rrggbb", for the ranges he coloured


def hex_rgb(text):
    """(r, g, b) of "#rrggbb"."""
    return int(text[1:3], 16), int(text[3:5], 16), int(text[5:7], 16)


def too_close(colour, background, least=70):
    """True when a colour is too near its background to be seen as a fill: the
    straight distance between the two in RGB is under `least` (of 441). The map
    then draws an edge in the text colour as well. `background` is "#rrggbb"."""
    a, b = hex_rgb(colour), hex_rgb(background)
    return sum((x - y) ** 2 for x, y in zip(a, b)) < least * least


def _merge(spans):
    out = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def _clusters(numbers, join):
    out = []
    for n in numbers:
        if out and n - out[-1][1] <= join:
            out[-1][1] = n
        else:
            out.append([n, n])
    return out


class Space:
    """Everything the map shows, from one Survey. `stock` is the stock WCIDs, sorted."""

    def __init__(self, survey, stock=()):
        self.survey = survey
        self.stock = stock
        self.taken = survey.taken
        self.lanes = []
        spans = [tuple(c) for c in _clusters(stock, STOCK_JOIN)]
        every, used = [], set()
        for p in survey.projects:
            colour = colour_of(p.name)
            while colour in used and len(used) < COLOURS:
                colour = (colour + 1) % COLOURS
            used.add(colour)
            lane = Lane(p.name, colour,
                        [Bar(p.name, i, r) for i, r in sorted(enumerate(p.ranges),
                                                              key=lambda t: (t[1].first, t[1].last))])
            lane.hues = {i: r.colour for i, r in enumerate(p.ranges) if r.colour}
            mine = survey.by_project[p.name]
            numbers = sorted({i.found.wcid for i in mine})
            if not p.ranges:
                lane.loose = numbers
            else:
                lane.own = [w for w in numbers if p.holds(w)]
                lane.strays = sorted({i.found.wcid for i in survey.outside_ranges(p.name)})
                have = set(numbers)
                for r in p.ranges:
                    lo, hi = bisect.bisect_left(self.taken, r.first), bisect.bisect_right(self.taken, r.last)
                    lane.foreign += [w for w in self.taken[lo:hi] if w not in have]
                lane.foreign = sorted(set(lane.foreign))
                if any(r.bands for r in p.ranges):
                    odd = set()
                    for i in mine:
                        r = p.range_of(i.found.wcid)
                        b = r.band_of(i.found.wcid) if r is not None else None
                        if b is not None and pj.other_kind(b.kind, i.found.fits, pj.has_levers_band(p)):
                            odd.add(i.found.wcid)
                    lane.odd = sorted(odd)
            spans += [(r.first, r.last) for r in p.ranges]
            # room either side, so a lone weenie is a mark on a stretch and not the stretch
            spans += [(max(0, a - STRAY_PAD), min(pj.MAX_WCID, b + STRAY_PAD))
                      for a, b in _clusters(lane.loose or lane.strays, STRAY_JOIN)]
            every += [(lane, bar) for bar in lane.bars]
            self.lanes.append(lane)
        # where two ranges share numbers: within a project or between two
        self.overlaps = []
        for i, (la, a) in enumerate(every):
            for lb, b in every[i + 1:]:
                if a.range.overlaps(b.range):
                    first, last = max(a.range.first, b.range.first), min(a.range.last, b.range.last)
                    self.overlaps.append((first, last, a, b))
                    la.overlaps.append((first, last))
                    lb.overlaps.append((first, last))
        self.segments = [Segment(a, b) for a, b in _merge(spans)]
        self._all_ranges = sorted((bar.range.first, bar.range.last) for _l, bar in every)
        self._place()

    def _place(self):
        segs = self.segments
        gaps = sum(1 for a, b in zip(segs, segs[1:]) if b.first > a.last + 1)
        self.joint = min(JOINT, 0.35 * BASE / gaps) if gaps else 0.0
        mine = _merge([(a, b) for a, b in self._all_ranges]
                      + [(n, n) for ln in self.lanes for n in ln.strays + ln.loose])
        starts = [a for a, _b in mine]

        def weight(s):
            i = bisect.bisect_right(starts, s.last) - 1
            full = 2.0 + math.log10(s.size)
            return full if i >= 0 and mine[i][1] >= s.first else full / 2    # only stock: half
        weights = [weight(s) for s in segs]
        room, total, u = BASE - gaps * self.joint, sum(weights) or 1.0, 0.0
        for s, w, nxt in zip(segs, weights, segs[1:] + [None]):
            s.u0, s.u1 = u, u + room * w / total
            u = s.u1 + (self.joint if nxt is not None and nxt.first > s.last + 1 else 0.0)
        self._firsts = [s.first for s in segs]
        self._starts = [s.u0 for s in segs]

    # ---- numbers and places on the line ---------------------------------------
    def left(self, n):
        """Where number `n` begins on the line, in units."""
        segs = self.segments
        i = bisect.bisect_right(self._firsts, n) - 1
        if i < 0:
            return 0.0
        s = segs[i]
        if n <= s.last:
            return s.u0 + (n - s.first) * (s.u1 - s.u0) / s.size
        if n == s.last + 1 or i + 1 == len(segs):
            return s.u1
        nxt = segs[i + 1]
        return s.u1 + (n - s.last - 1) * (nxt.u0 - s.u1) / (nxt.first - s.last - 1)

    def right(self, n):
        return self.left(n + 1)

    def number_at(self, u):
        """(the number at this place, whether the place is in a folded gap)."""
        segs = self.segments
        if not segs:
            return 0, True
        i = max(0, bisect.bisect_right(self._starts, u) - 1)
        s = segs[i]
        if u < s.u1 or i + 1 == len(segs):
            return min(s.last, max(s.first, s.first + int((u - s.u0) * s.size / (s.u1 - s.u0)))), False
        nxt = segs[i + 1]
        size = nxt.first - s.last - 1
        if size <= 0 or nxt.u0 <= s.u1:
            return nxt.first, False
        return min(nxt.first - 1, s.last + 1 + int((u - s.u1) * size / (nxt.u0 - s.u1))), True

    def gap_at(self, n):
        """(first, last) of the folded gap holding `n`, or None."""
        i = bisect.bisect_right(self._firsts, n) - 1
        if i < 0 or i + 1 >= len(self.segments) or n <= self.segments[i].last:
            return None
        return self.segments[i].last + 1, self.segments[i + 1].first - 1

    def free_run(self, n):
        """(first, last): the longest run of numbers around `n` that no range of
        any project holds, no file takes and no stock weenie has; None when `n`
        itself is spoken for."""
        if any(a <= n <= b for a, b in self._all_ranges):
            return None
        lo, hi = 0, pj.MAX_WCID
        for a, b in self._all_ranges:
            if b < n:
                lo = max(lo, b + 1)
            elif a > n:
                hi = min(hi, a - 1)
        for numbers in (self.taken, self.stock):
            i = bisect.bisect_left(numbers, n)
            if i < len(numbers) and numbers[i] == n:
                return None
            if i:
                lo = max(lo, numbers[i - 1] + 1)
            if i < len(numbers):
                hi = min(hi, numbers[i] - 1)
        return lo, hi

    def overlap_lines(self):
        """Each overlap in words, for the list under the map."""
        def one(bar):
            return f"{bar.project} {bar.range.text()}"
        return [f"{first:,} to {last:,}: {one(a)} and {one(b)}" for first, last, a, b in self.overlaps]


@dataclass
class LaneDrawing:
    project: str
    colour: int
    bars: list = field(default_factory=list)      # (x0, x1, range index, words on it)
    bands: list = field(default_factory=list)     # (x0, x1, range index, band index, words on it)
    used: list = field(default_factory=list)      # (x0, x1, level 1-3)
    foreign: list = field(default_factory=list)   # (x0, x1)
    strays: list = field(default_factory=list)
    odd: list = field(default_factory=list)
    overlaps: list = field(default_factory=list)
    hues: dict = field(default_factory=dict)      # range index -> "#rrggbb": a range's own colour

    def hue_at(self, x):
        """The own colour of the range whose bar holds pixel `x`, else None (the
        project's colour). A narrower bar wins where two overlap."""
        if not self.hues:
            return None
        best = None
        for x0, x1, index, _words in self.bars:
            if x0 <= x < x1 and (best is None or x1 - x0 < best[0]):
                best = (x1 - x0, index)
        return self.hues.get(best[1]) if best else None


@dataclass
class Drawing:
    width: int = 0
    joints: list = field(default_factory=list)    # (x0, x1, words)
    ticks: list = field(default_factory=list)     # (x, words, True when the words end at x)
    stock: list = field(default_factory=list)     # (x0, x1, level 1-3)
    lanes: list = field(default_factory=list)


@dataclass
class Hit:
    """What is under a point of the map."""
    first: int = 0
    last: int = 0
    gap: bool = False              # in a folded gap between two segments
    lane: object = None            # STOCK, a project lane's index, or None (the axis)
    project: str = ""
    index: object = None           # the project's range under the point
    band: object = None            # index of the band under the point
    wcids: list = field(default_factory=list)     # the lane's project's weenies' numbers there
    stock: list = field(default_factory=list)     # stock numbers there
    free: object = None            # (first, last) of the free run, when the point is on empty space
    outside: object = None         # (first, last, [numbers]) of the run of the project's weenies outside
                                   # its ranges that the point is on (clusters STRAY_JOIN apart), else None


class View:
    """A Space at one width, zoom and position. `measure(text)` gives a text's
    width in pixels (the widget's font; a guess without one)."""

    def __init__(self, space, width=800, measure=None):
        self.space = space
        self.width = max(50, int(width))
        self.zoom, self.off = 1.0, 0.0
        self.measure = measure or (lambda text: 7 * len(text))
        self.picked = None             # (project, range index, band index or None)
        self.drawing = Drawing()

    # ---- moving about --------------------------------------------------------
    @property
    def k(self):
        return self.zoom * self.width / BASE

    def px(self, u):
        return (u - self.off) * self.k

    def _most_zoom(self):
        closest = max((s.size / (s.u1 - s.u0) for s in self.space.segments if s.u1 > s.u0), default=1.0)
        return max(1.0, MOST_PX * closest * BASE / self.width)

    def _clamp(self):
        self.zoom = min(max(1.0, self.zoom), self._most_zoom())
        self.off = min(max(0.0, self.off), BASE - BASE / self.zoom)

    def fit_all(self):
        self.zoom, self.off = 1.0, 0.0

    def fit_span(self, first, last):
        """Fill most of the width with first..last."""
        a, b = self.space.left(first), self.space.right(last)
        self.zoom = BASE * 0.86 / max(b - a, 1e-9)
        self._clamp()
        self.off = (a + b) / 2 - BASE / self.zoom / 2
        self._clamp()

    def fit_project(self, name):
        """Fill the width with one project's ranges and its weenies outside them.
        False when it has neither."""
        lane = next((ln for ln in self.space.lanes if ln.project == name), None)
        ends = [] if lane is None else (
            [n for bar in lane.bars for n in (bar.range.first, bar.range.last)]
            + lane.strays[:1] + lane.strays[-1:] + lane.loose[:1] + lane.loose[-1:])
        if not ends:
            return False
        self.fit_span(min(ends), max(ends))
        return True

    def zoom_at(self, x, factor):
        """Magnify by `factor`, keeping what is under pixel `x` where it is."""
        u = x / self.k + self.off
        self.zoom *= factor
        self._clamp()
        self.off = u - x / self.k
        self._clamp()

    def pan(self, pixels):
        self.off -= pixels / self.k
        self._clamp()

    # ---- what to draw ----------------------------------------------------------
    def _marks(self, numbers, segs, least=1.0):
        """[x0, x1] for each of the sorted numbers in sight, those that touch joined."""
        out, k, off = [], self.k, self.off
        lo_x, hi_x = -least - 2, self.width + 2
        for s in segs:
            a, b = bisect.bisect_left(numbers, s.first), bisect.bisect_right(numbers, s.last)
            if a >= b or (s.u1 - off) * k < lo_x or (s.u0 - off) * k > hi_x:
                continue                           # nothing of it, or none of it in sight
            scale = (s.u1 - s.u0) / s.size * k
            base = (s.u0 - off) * k - s.first * scale
            cell = max(scale, least)
            # only the numbers in the window
            a = max(a, bisect.bisect_left(numbers, int(s.first + (lo_x - (s.u0 - off) * k) / scale) - 1))
            b = min(b, bisect.bisect_right(numbers, int(s.first + (hi_x - (s.u0 - off) * k) / scale) + 1))
            start = len(out)
            for n in numbers[a:b]:
                x = base + n * scale
                if len(out) > start and x <= out[-1][1] + 0.25:
                    out[-1][1] = x + cell
                else:
                    out.append([x, x + cell])
        return out

    def _density(self, numbers, segs):
        """(x0, x1, level): how much of each pixel the sorted numbers take, in three
        steps; a mark a number where a number is a pixel or more."""
        out, k, off = [], self.k, self.off
        for s in segs:
            scale = (s.u1 - s.u0) / s.size * k
            if scale >= 1.0:
                out += [(x0, x1, 3) for x0, x1 in self._marks(numbers, [s])]
                continue
            a, b = bisect.bisect_left(numbers, s.first), bisect.bisect_right(numbers, s.last)
            x_first = (s.u0 - off) * k
            if a >= b or (s.u1 - off) * k < -2 or x_first > self.width + 2:
                continue
            base = x_first - s.first * scale
            a = max(a, bisect.bisect_left(numbers, int(s.first + (-2 - x_first) / scale) - 1))
            b = min(b, bisect.bisect_right(numbers, int(s.first + (self.width + 2 - x_first) / scale) + 1))
            per = 1.0 / scale                       # numbers a pixel
            col, count, runs = None, 0, []
            for n in numbers[a:b]:
                c = int(base + n * scale) if base + n * scale >= 0 else int(base + n * scale) - 1
                if c == col:
                    count += 1
                else:
                    if col is not None:
                        runs.append((col, count))
                    col, count = c, 1
            if col is not None:
                runs.append((col, count))
            start = len(out)
            for c, count in runs:
                share = count / per
                level = 1 if share <= 0.34 else 2 if share <= 0.67 else 3
                if len(out) > start and out[-1][2] == level and out[-1][1] == c:
                    out[-1] = (out[-1][0], c + 1, level)
                else:
                    out.append((c, c + 1, level))
        return out

    def _fit(self, words, room):
        """The first of the texts that fits the room, or ""."""
        return next((w for w in words if w and self.measure(w) <= room), "")

    def layout(self):
        """Work out everything to draw, as `self.drawing`."""
        sp, w = self.space, self.width
        d = Drawing(width=w)
        segs = sp.segments
        for s, nxt in zip(sp.segments, sp.segments[1:]):
            if nxt.first > s.last + 1:
                x0, x1 = self.px(s.u1), self.px(nxt.u0)
                if x1 >= 0 and x0 <= w:
                    n = nxt.first - s.last - 1
                    d.joints.append((x0, x1, self._fit((f"gap of {n:,}", f"{n:,}"), x1 - x0 - 4)))
        for s in segs:
            x0, x1 = self.px(s.u0), self.px(s.u1)
            if x1 < 0 or x0 > w:
                continue
            a, b = f"{s.first:,}", f"{s.last:,}"
            if self.measure(a) + self.measure(b) + 12 <= x1 - x0:
                d.ticks += [(x0, a, False), (x1, b, True)]
            elif self.measure(a) + 4 <= x1 - x0:
                d.ticks.append((x0, a, False))
        d.stock = self._density(sp.stock, segs)
        for lane in sp.lanes:
            ld = LaneDrawing(lane.project, lane.colour)
            ld.hues = dict(lane.hues)
            for bar in lane.bars:
                r = bar.range
                x0, x1 = self.px(sp.left(r.first)), self.px(sp.right(r.last))
                if x1 < 0 or x0 > w:
                    continue
                x1 = max(x1, x0 + 3)               # a range can always be seen, and hit
                span = f"{r.first:,} to {r.last:,}"
                room = min(x1, w) - max(x0, 0) - 6
                ld.bars.append((x0, x1, bar.index, self._fit(
                    (f"{r.note}  {span}" if r.note else span, r.note or span, r.note[:1]), room)))
                for bi, band in enumerate(r.bands):
                    b0, b1 = self.px(sp.left(band.first)), self.px(sp.right(band.last))
                    if b1 < 0 or b0 > w:
                        continue
                    room = min(b1, w) - max(b0, 0) - 4
                    title = band.note or band.kind
                    ld.bands.append((b0, b1, bar.index, bi, self._fit((title, title[:1]), room)))
            ld.used = self._density(lane.own or lane.loose, segs)
            ld.foreign = [tuple(m) for m in self._marks(lane.foreign, segs, 2.0)]
            ld.strays = [tuple(m) for m in self._marks(lane.strays, segs, 2.0)]
            ld.odd = [tuple(m) for m in self._marks(lane.odd, segs, 2.0)]
            for first, last in lane.overlaps:
                x0, x1 = self.px(sp.left(first)), self.px(sp.right(last))
                if x1 >= 0 and x0 <= w:
                    ld.overlaps.append((x0, max(x1, x0 + 3)))
            d.lanes.append(ld)
        self.drawing = d
        return d

    # ---- what is under a point ---------------------------------------------------
    def at(self, x, lane=None):
        """The Hit for pixel `x` of a lane (STOCK, a project lane's index, None)."""
        sp = self.space
        first, gap = sp.number_at(x / self.k + self.off)
        last, gap2 = sp.number_at((x + 0.999) / self.k + self.off)
        if gap2 != gap or last < first:            # the pixel straddles a joint's edge: its start decides
            last = first
        hit = Hit(first, last, gap, lane)
        if gap:
            run = sp.gap_at(first)
            hit.free = run
            if run is not None:
                hit.first, hit.last = run
            return hit
        lo, hi = bisect.bisect_left(sp.stock, first), bisect.bisect_right(sp.stock, last)
        hit.stock = list(sp.stock[lo:hi])
        if lane is not None and 0 <= lane < len(sp.lanes):
            ln = sp.lanes[lane]
            hit.project = ln.project
            for drawn in (self.drawing.lanes[lane].bars if lane < len(self.drawing.lanes) else ()):
                if drawn[0] <= x < drawn[1]:
                    rng = next(b.range for b in ln.bars if b.index == drawn[2])
                    if hit.index is None or rng.size < size:
                        hit.index, size = drawn[2], rng.size
                        mid = min(max(first, rng.first), rng.last)
                        hit.band = next((i for i, b in enumerate(rng.bands) if mid in b), None)
            numbers = sorted(set(ln.own) | set(ln.strays) | set(ln.loose)) if (
                ln.strays or ln.loose) else ln.own
            lo, hi = bisect.bisect_left(numbers, first), bisect.bisect_right(numbers, last)
            hit.wcids = list(numbers[lo:hi])
            mine = ln.strays or ln.loose
            near = next((w for w in hit.wcids if hit.index is None
                         and bisect.bisect_left(mine, w) < len(mine) and mine[bisect.bisect_left(mine, w)] == w), None)
            if near is not None:
                a, b = next(c for c in _clusters(mine, STRAY_JOIN) if c[0] <= near <= c[1])
                hit.outside = (a, b, mine[bisect.bisect_left(mine, a):bisect.bisect_right(mine, b)])
        if hit.index is None:
            run = sp.free_run(first)
            if run is not None and sp.free_run(last) == run:
                hit.free = run
        return hit


def describe(view, hit):
    """One line of words for what is under the pointer: the number or run, whose
    range and band, and the weenie there."""
    sp, survey = view.space, view.space.survey
    span = f"{hit.first:,}" if hit.first == hit.last else f"{hit.first:,} to {hit.last:,}"
    if hit.gap:
        return (f"Gap of {hit.last - hit.first + 1:,} numbers, {span}: no range, no weenie and no "
                "stock number in it")
    parts = [span]
    if hit.lane == STOCK or hit.lane is None:
        if len(hit.stock) == 1:
            parts.append(f"stock ACE-World: {survey.stock_name(hit.stock[0]) or hit.stock[0]}")
        elif hit.stock:
            parts.append(f"{len(hit.stock):,} stock ACE-World numbers here")
        elif hit.lane == STOCK:
            parts.append("no stock ACE-World number")
    if hit.project:
        project = survey.project(hit.project)
        if hit.index is not None:
            r = project.ranges[hit.index]
            parts.append(f"{hit.project}, range {r.text()}")
            if r.bands:
                parts.append(f"band {r.bands[hit.band].text()}" if hit.band is not None
                             else "unassigned (in no band)")
        else:
            parts.append(f"{hit.project}, outside its ranges" if project.ranges else hit.project)
        items = [i for w in hit.wcids for i in survey.who_has(w) if i.project == hit.project]
        if len(items) == 1:
            f = items[0].found
            word = f.one
            odd = (hit.index is not None and hit.band is not None
                   and pj.other_kind(project.ranges[hit.index].bands[hit.band].kind, f.fits,
                                  pj.has_levers_band(project)))
            parts.append(f"{f.wcid} {f.name or f.class_name} ({word}"
                         + (", another kind than its band" if odd else "") + f"), {f.path}")
        elif items:
            parts.append(f"{len(items):,} weenies here")
        elif hit.index is not None:
            others = [i for w in range(hit.first, min(hit.last, hit.first + 64) + 1)
                      for i in survey.who_has(w)]
            parts.append(f"taken by {others[0].project}: {others[0].found.name or others[0].found.wcid}"
                         if others else "free" if not hit.stock else "a stock number")
    if hit.free is not None:
        a, b = hit.free
        parts.append(f"free run {a:,} to {b:,} ({b - a + 1:,} numbers)")
    return " · ".join(parts)
