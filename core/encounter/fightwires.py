"""What "As boxes" draws for a scripted fight that has steps: the steps as boxes in the fight's order, the
generators folded behind them, and the fight's signals as named dashed arrows between them (piece 8 of the
scripted fight rebuild, branch `fight-boxes-signals`). No Qt here; the drawing is `panels/encounters/fightboard.py`.

**It writes nothing.** It is a third way of looking at the tab's own tree and steps: the steps are
`fightsteps.work_out`'s (with the view's `account`, piece 5), the boxes the canvas's own (`canvas.build`), the
signals the model's (`model.Encounter.signals`). Nothing here holds a state of the fight, and no file, record,
setting or step of the draft comes of it (`tests/test_fight_boxes.py` holds every file under its sandbox, the
draft's records and its Undo count unchanged by every tick and view switch).

**The folded row** (`fold`): one box a step, "1 · Starts" to "6 · Ends", left to right in the fight's order,
wrapping onto another row where one row would be too small to read at Fit (`Board.lay`: the number of columns
that draws the boxes largest in the canvas as it is). "7 · Resets" is no box of its own: the event the fight runs
under and its parts are drawn with the generators. Each step box *is* a box of today's tree - its creature (a
wave's first, the boss), else the step's first generator of its own (the arrival pair's) - a copy of that box with
the same key, weenie, parent and row, so its Open weenie, Signal, Remove, + Add, How many… and flag do exactly what
they do on today's box. A step with no weenie of its own (an "Ends" with nothing appearing, a start on a signal
sent from elsewhere) is a box with no buttons. A step with a placeholder is drawn as a placeholder's box is
(dashed and hatched, its words starting "placeholder: "). What the box says, in short words (`words`): its creatures and
how many (or what appears), what its creatures do - an effect, a line, an event started or stopped (their whens,
`fightwhens.read`, piece 4; a signal row is drawn as an arrow) - the events the
"Ends" step starts, and "+N hidden": the generators, controllers, coordinator, holder and the parts of piece 6
folded behind it, each counted once, at the first step that uses it ("7 · Resets"' parts at the first box).
A weenie no step accounts for ("Added by hand") keeps its own box after the steps: none is ever dropped.

**The arrows** (`step_wires`): a signal is an arrow from the box that sends it to the box that hears it, its
name over it; several between the same two boxes share one arrow. A weenie of one step is that step's box. The
holder and the coordinator are every wave's (`Step.shared`); for them the arrow is worked out from the other
end: what they *send* to a step comes from the step before it that shares them (the coordinator's next wave
signal goes from "Wave 1" to "Wave 2", the waves' end from the last wave to the boss); what they *hear* from a
step that shares them is that step's own business and not drawn (the creatures' reports to their coordinator);
from a step that does not, it goes to the first step after it that shares them (the start signal, from "Starts"
to "Wave 1"). A signal inside one box, or to a weenie with no box (a "Resets" part), is not drawn. On a stock
"From its parts" fight that is five arrows between six steps.

**The whole tree** (generators ticked): today's tree exactly as today, every box; with "Signals" ticked as well,
every signal between two boxes of it is drawn as well, a straight dashed arrow from the first box of the sender
to the first box of the hearer (`tree_wires`), as the canvas draws the picked box's. A creature's report to the
coordinator (Killed, Spawned) is left out there unless one of the two boxes is the picked one: three boxes each
reporting to one made a thicket of the whole tree.

the rule for the holder's and coordinator's arrows above; a step box is its
first creature's box (a wave with two creatures' second named in its words only); the rows wrapping where one row
reads too small; "+N hidden" counting the holder at the first wave and "Resets"' parts at the first box; the words.
"""
from dataclasses import dataclass, field, replace

from . import canvas as cv
from . import fightsteps as FST

SIGNALS = "Signals"
SIGNALS_TIP = "Draw every signal of the fight as a dashed arrow from the box that sends it to the box that hears it"
GENERATORS = "Generators and coordinator ({n} hidden)"
GENERATORS_TIP = ("Draw today's whole tree, every box: the generators, the coordinator, the controllers and the "
                  "fight's event folded behind the steps")
SHOWN = "Signals shown: {n} between {k} steps."
SHOWN_TREE = "Signals shown: {n} between {k} boxes."
HIDDEN = "+{n} hidden"
BY_HAND = "added by hand"
SAYS_LINE = "says a line"
PLACEHOLDER = "placeholder"
STEP_BOX = "step"                   # the kind of a step box with no weenie of its own (no buttons)
GAP = 40.0                          # between two boxes of a row: room for a wire's drop and its arrowhead
LANE = 26.0                         # a wire's lane over a row: its name over the line, a lane apart from the next
NAME_GAP = 5.0                      # a name's distance from its arrowhead's line, and the least between two names
NAME_W = 7.0                        # a letter's width when the board has no font to measure the names with
END_OFF = 16.0                      # a wire leaves and meets a box this far from the body's middle


@dataclass
class Wire:
    frm: int                        # index of the box that sends it (`Board.boxes`)
    to: int                         # of the box that hears it
    names: list                     # the signals, in name order
    points: list = field(default_factory=list)   # [(x, y)] once laid out: the line, its arrowhead at the end
    label: tuple = (0.0, 0.0)       # where its name sits: the middle of its width, its bottom on the line


@dataclass
class Board(cv.Tree):
    wires: list = field(default_factory=list)
    steps: int = 0                  # how many of `boxes` are steps (the rest are added by hand)
    hidden: int = 0                 # how many weenies are folded behind the boxes
    hidden_of: dict = field(default_factory=dict)   # box index -> [wcid] it folds, in tree order
    view: tuple = (0.0, 0.0)        # the canvas's size, to choose the columns (0: one row)
    columns: int = 0                # chosen by `lay`
    shown_signals: bool = True      # whether the wires are drawn (`lay` makes room for them only then)
    text_w: object = None           # (text) -> width of a name as drawn; None: `NAME_W` a letter
    text_h: float = 14.0            # the height of a name as drawn

    def lay(self, w, h, mid, body_right, body_h):
        """Give every box its x and y and every wire its line, for a cell `w` x `h` whose body's middle is at
        `mid`, its right edge at `body_right` and its height `body_h` (the canvas's own sizes, measured as the
        tree is shown). The columns are those that draw it largest in `view` at Fit, never larger than life;
        of those that do, the most (the longest row)."""
        n = len(self.boxes)
        if not n:
            return self
        best = None
        vw, vh = self.view
        for cols in range(1, n + 1):
            got = _place(self, cols, w, h, mid, body_right, body_h, dry=True)
            scale = min(vw / got[0], vh / got[1], 1.0) if vw > 0 and vh > 0 else 0.0
            if best is None or scale >= best[0] - 1e-9:
                best = (scale, cols)
        self.columns = best[1] if vw > 0 and vh > 0 else n
        self.width, self.height = _place(self, self.columns, w, h, mid, body_right, body_h)
        return self


def _first_box(tree, wcid, parent=None, row=None):
    """The box of today's tree showing this weenie as that parent's spawn row, else its first box."""
    if wcid is None:
        return None
    for b in tree.boxes:
        if (b.wcid == wcid and b.link == cv.SPAWN and b.parent is not None and b.parent.wcid == parent
                and b.row == row):
            return b
    return tree.first.get(wcid)


def _rep(tree, step):
    """The box of today's tree a step box stands for: a wave's or the boss's first creature, else the step's first
    generator of its own (the arrival pair's, the reward's); "Ends" its reward generator first, then what appears;
    None when the step has no weenie of its own in the tree."""
    def creature():
        for w, _n in step.subjects:
            parent, row = step.row_of.get(w, (None, None))
            b = _first_box(tree, w, parent, row)
            if b is not None:
                return b
        return None

    def generator():
        for w in step.runs:
            if w not in step.shared and tree.first.get(w) is not None:
                return tree.first[w]
        return None
    first, then = (generator, creature) if step.kind == FST.END else (creature, generator)
    return first() or then()


def _whens_words(reading):
    """What a creature's whens do, in short words: "an effect", "2 lines", "starts PitArenaCleared"; a signal
    row is drawn as an arrow and not said."""
    effects = lines = 0
    starts, stops = [], []
    for wh in (reading.whens if reading is not None else ()):
        for r in wh.rows:
            if r.kind == "effect":
                effects += 1
            elif r.kind in ("room", "aloud", "tell"):
                lines += 1
            elif r.kind == "start" and r.value not in starts:
                starts.append(r.value)
            elif r.kind == "stop" and r.value not in stops:
                stops.append(r.value)
    out = []
    if effects:
        out.append("an effect" if effects == 1 else f"{effects} effects")
    if lines:
        out.append("a line" if lines == 1 else f"{lines} lines")
    if starts:
        out.append("starts " + ", ".join(starts))
    if stops:
        out.append("stops " + ", ".join(stops))
    return out


def words(step, whens_of=None, hidden=0):
    """A step box's words (module docstring): what it has, what its creatures do, "+N hidden".
    `whens_of(wcid)`: a creature's whens (`fightwhens.Reading`), or None where it is not the project's."""
    said = []
    if step.kind == FST.START:                   # "a player arrives", "on the signal X": fightsteps' own words
        said.append(step.head[:1].lower() + step.head[1:])
        if step.when.startswith("says \""):
            said.append(SAYS_LINE)
    elif step.kind == FST.END:
        said.append(step.head)
        if step.when:
            said.append(step.when)
    else:
        said.append(step.head)
        seen = []
        for w, _n in step.subjects:
            if whens_of is None or w in seen:
                continue
            seen.append(w)
            for t in _whens_words(whens_of(w)):
                if t not in said:
                    said.append(t)
    if hidden:
        said.append(HIDDEN.format(n=hidden))
    return ", ".join(t for t in said if t)


def fold(tree, fight, signals=(), whens_of=None):
    """The folded row (`Board`) of today's tree `tree` (`canvas.build`'s, laid out or not) for the fight's steps
    `fight` (`fightsteps.work_out`) and the encounter's signals (`signals_of`), or None when there is no tree or
    no fight."""
    if tree is None or tree.root is None or fight is None:
        return None
    order = []
    for b in tree.boxes:
        if b.wcid is not None and b.wcid not in order:
            order.append(b.wcid)
    rank = {w: i for i, w in enumerate(order)}
    shown = [s for s in fight.steps if s.kind != FST.RESETS]
    board = Board()
    reps = [_rep(tree, s) for s in shown]
    by_hand = [tree.first[w] for w in fight.by_hand if tree.first.get(w) is not None]
    boxed = {b.wcid for b in reps + by_hand if b is not None}
    taken = set(boxed)
    hidden = {}
    first_box = 0
    for s in fight.steps:
        at = shown.index(s) if s in shown else first_box
        named = {w for w, _n in s.subjects}
        for w in sorted((w for w in s.wcids if w in rank), key=rank.get):
            if w in taken:
                continue
            taken.add(w)
            if w not in named:
                hidden.setdefault(at, []).append(w)
    for i, (s, real) in enumerate(zip(shown, reps)):
        n = len(hidden.get(i, ()))
        text = words(s, whens_of, n)
        if real is None:
            box = cv.Box((("step", i),), None, None, cv.ROOT, None, s.title, STEP_BOX, text, "",
                         (PLACEHOLDER,) if s.placeholders else ())
        else:
            marks = tuple(m for m in real.marks if m in ("new", "changed", "placeholder"))
            if s.placeholders and PLACEHOLDER not in marks:
                marks += (PLACEHOLDER,)
            box = replace(real, name=s.title, words=text, how="", marks=marks, children=[], depth=0,
                          drops_hidden=0, place="")
        board.boxes.append(box)
    for real in by_hand:
        board.boxes.append(replace(real, how=BY_HAND, children=[], depth=0, drops_hidden=0))
    for b in board.boxes:
        board.by_key[b.key] = b
        if b.wcid is not None:
            board.first.setdefault(b.wcid, b)
    board.root = board.boxes[0] if board.boxes else None
    board.steps = len(shown)
    board.hidden_of = hidden
    board.hidden = sum(len(v) for v in hidden.values())
    board.wires = step_wires(signals, shown, board)
    return board


def step_wires(signals, shown, board):
    """The arrows between the folded row's boxes (module docstring), [Wire] in the order of the signals' names."""
    own, contains = {}, {}
    for i, s in enumerate(shown):
        for w in s.wcids:
            contains.setdefault(w, []).append(i)
            if w not in s.shared:
                own.setdefault(w, i)
    for i in range(len(shown), len(board.boxes)):
        own.setdefault(board.boxes[i].wcid, i)

    def sender(w, to):
        if w in own:
            return own[w]
        before = [i for i in contains.get(w, ()) if i < to]
        return max(before) if before else None

    def hearer(w, frm):
        if w in own:
            return own[w]
        steps = contains.get(w, ())
        if frm in steps:
            return None
        after = [i for i in steps if i > frm]
        return min(after) if after else None

    out = {}
    for name, senders, hearers in signals:
        for s in senders:
            for h in hearers:
                if s in own:
                    a = own[s]
                    b = hearer(h, a)
                elif h in own:
                    b = own[h]
                    a = sender(s, b)
                else:
                    continue
                if a is None or b is None or a == b:
                    continue
                wire = out.setdefault((a, b), Wire(a, b, []))
                if name not in wire.names:
                    wire.names.append(name)
    return [out[k] for k in sorted(out)]           # in the fight's order: by the box sending, then hearing


def signals_of(enc):
    """[(name, sender wcids, hearer wcids)] of every signal of the encounter, by name (`model.Encounter.signals`)."""
    out = []
    for _k, sig in sorted((enc.signals if enc is not None else {}).items()):
        senders = list(dict.fromkeys(u.wcid for u in sig.senders if u.wcid is not None))
        hearers = list(dict.fromkeys(u.wcid for u in sig.hearers if u.wcid is not None))
        out.append((sig.name, senders, hearers))
    return out


def reports_of(fight):
    """(creatures, listeners): the wcids of the fight's steps' creatures, and of what they share (the coordinator
    and the holder; `tree_wires` leaves the holder out of it), for `tree_wires`' reports."""
    steps = [s for s in fight.steps if s.kind != FST.RESETS] if fight is not None else []
    return ({w for s in steps for w, _n in s.subjects}, {w for s in steps for w in s.shared})


def tree_wires(enc, tree, reports=None, picked=None):
    """Every signal between two boxes of today's whole tree: [(sender's box key, hearer's box key, [names])], from
    the first box of each weenie (module docstring). With `reports` (`reports_of`), a creature's report to the
    coordinator (its Killed and Spawned) is left out unless `picked`, a box key, is one of its two ends."""
    out = {}
    if tree is None or tree.root is None:
        return []
    for name, senders, hearers in signals_of(enc):
        for s in senders:
            for h in hearers:
                a, b = tree.first.get(s), tree.first.get(h)
                if a is None or b is None or a is b:
                    continue
                if reports and s in reports[0] and h in reports[1] and h != tree.root.wcid and picked not in (a.key, b.key):
                    continue
                names = out.setdefault((a.key, b.key), [])
                if name not in names:
                    names.append(name)
    return [(a, b, names) for (a, b), names in out.items()]


def _place(board, cols, w, h, mid, body_right, body_h, dry=False):
    """Place the boxes `cols` to a row and route the wires (`Board.lay`); (width, height). With `dry`, only
    the size: nothing is changed."""
    n = len(board.boxes)
    rows = (n + cols - 1) // cols
    col_of = [i % cols for i in range(n)]
    row_of = [i // cols for i in range(n)]
    x_of = [c * (w + GAP) for c in col_of]
    centre = [x + mid for x in x_of]
    lanes = {}                       # band (the row it is over) -> [[(x0, x1)], ...] a level each
    routes = []
    wires = board.wires if board.shown_signals else []
    for wire in wires:
        a, b = wire.frm, wire.to
        ra, rb = row_of[a], row_of[b]
        fwd = b > a
        if ra == rb:
            band = ra
            sx = centre[a] + (END_OFF if fwd else -END_OFF)
            ex = centre[b] - (END_OFF if fwd else -END_OFF)
            kind = "arc"
        elif rb > ra:                # out of its right side, under Remove, down the gap, along over b
            band = rb
            sx = x_of[a] + w + GAP / 2
            ex = centre[b] - END_OFF
            kind = "down"
        else:
            band = ra
            sx = centre[a] + END_OFF
            ex = centre[b] + 0.7 * (body_right - mid)    # clear of "+ Add" under the body's middle
            kind = "up"
        text = ", ".join(wire.names)
        tw = (board.text_w(text) if board.text_w else NAME_W * len(text)) + 4.0
        toward = -1.0 if sx < ex else 1.0              # from the arrowhead back along the run
        if abs(ex - sx) < tw + 2 * NAME_GAP:             # a run too short for its name: past the head instead
            toward = -toward
        x0 = ex + NAME_GAP if toward > 0 else ex - NAME_GAP - tw
        lo, hi = min(sx, ex, x0), max(sx, ex, x0 + tw)
        levels = lanes.setdefault(band, [])
        for k, used in enumerate(levels):
            if all(hi + NAME_GAP < u0 or lo - NAME_GAP > u1 for u0, u1 in used):
                used.append((lo, hi))
                break
        else:
            k = len(levels)
            levels.append([(lo, hi)])
        routes.append((wire, kind, band, k, sx, ex, x0 + tw / 2, tw))
    band_h = [6.0 + LANE * len(lanes.get(r, ())) + (4.0 if lanes.get(r) else 0.0) for r in range(rows)]
    tops, y = [], 0.0
    for r in range(rows):
        y += band_h[r]
        tops.append(y)
        y += h
    width = cols * (w + GAP)
    height = y
    if dry:
        return width, height
    for i, box in enumerate(board.boxes):
        box.x, box.y = x_of[i], tops[row_of[i]]
    laid = []
    for wire, kind, band, k, sx, ex, mid_x, tw in routes:
        a, b = wire.frm, wire.to
        lane_y = tops[band] - 6.0 - k * LANE
        if kind == "arc":
            top = tops[row_of[a]]
            wire.points = [(sx, top), (sx, lane_y), (ex, lane_y), (ex, top)]
        elif kind == "down":
            ya = tops[row_of[a]] + body_h - 10.0      # low on the body: under Remove
            wire.points = [(x_of[a] + body_right, ya), (sx, ya), (sx, lane_y), (ex, lane_y), (ex, tops[row_of[b]])]
        else:
            wire.points = [(sx, tops[row_of[a]]), (sx, lane_y), (ex, lane_y), (ex, tops[row_of[b]] + h)]
        wire.label = (mid_x, lane_y)
        laid.append((wire, sx, ex, tw))
    _names_clear(board, laid)
    return width, height


def _hits(rect, a, b):
    """Whether the straight, axis-aligned segment a-b crosses the rectangle (x0, y0, x1, y1)."""
    (ax, ay), (bx, by) = a, b
    return (min(ax, bx) <= rect[2] and max(ax, bx) >= rect[0] and min(ay, by) <= rect[3] and max(ay, by) >= rect[1])


def _names_clear(board, laid):
    """Move a name along its lane, to the other side of its arrowhead or to its start, where the first place
    would put it over another arrow's line or another name: at a glance each name belongs to one arrow. A name that
    fits nowhere stays at its first place."""
    placed = []
    for wire, sx, ex, tw in laid:
        y = wire.label[1]
        pad = 2.0
        spots = [wire.label[0]]
        for x0 in (ex - NAME_GAP - tw, ex + NAME_GAP, sx + NAME_GAP, sx - NAME_GAP - tw):
            if x0 + tw / 2 not in spots:
                spots.append(x0 + tw / 2)
        chosen = None
        for mx in spots:
            rect = (mx - tw / 2 - pad, y - board.text_h - 1 - pad, mx + tw / 2 + pad, y - 1 + pad)
            ok = not any(r[0] < rect[2] and rect[0] < r[2] and r[1] < rect[3] and rect[1] < r[3] for r in placed)
            for other in board.wires if board.shown_signals else ():
                if other is wire or not ok:
                    continue
                pts = other.points
                ok = not any(_hits(rect, pts[i], pts[i + 1]) for i in range(len(pts) - 1))
            if ok:
                chosen = mx
                break
        if chosen is None:
            chosen = spots[0]
        wire.label = (chosen, y)
        placed.append((chosen - tw / 2 - pad, y - board.text_h - 1 - pad, chosen + tw / 2 + pad, y - 1 + pad))


def summary(board):
    """The line after the ticks: how many signals the folded row draws, between how many steps."""
    return SHOWN.format(n=len(board.wires), k=board.steps) if board is not None else ""
