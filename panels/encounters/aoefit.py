"""The AoE Hot Spots Generators page's hot spot fitted to the picture, and the part that hurts, the
player and the safe places worked out and said (`Fitting`, a part of `PatternPage`): the spec
the page writes is made here.

Moved out of `patterns.py` as it was."""
import math
from dataclasses import replace

from core import places
from core.dat import graphicsizes as GS
from core.dat import touchshapes as TS
from core.encounter import patterns as PT
from core.encounter import reach as RCH

from .aoecommon import (TIP_OVERLAP, OVERLAP_UNUSED, TIP_STEP, TIP_LASTS, COUNT_WORDS, COUNT_TIPS, STEP_WORDS,
                        LASTS_WORDS, BEHAVIOUR_WORDS, WIDER, SPOT_FIT, SPOT_MINE, MOVING_NOT_LISTED, NO_GRAPHIC,
                        FROM_DAT, _UNKNOWN, STOCK_SETUP, Fit, _said)


class Fitting:
    # ---- the hot spot fitted to the picture ---------------------------------------------------
    def fitted(self):
        """The page's fit for a picked graphic, worked out afresh at every refresh from the graphic, its picture's width as
        measured (`_measure_now`; nothing is typed: "It's two sizes seems to be unneeded") and the
        dat's touch shapes, so the measure or the dat's reading arriving fit again by themselves:
        a `Fit`."""
        g = self.graphic
        if self.mode() != SPOT_FIT or g is None:
            return Fit()
        key = (g.wcid, g.setup, g.new, self.picture(), self.measured_now() is None, self._measure_asked, id(self.touch),
               self.places.get(places.DAT) if self.places is not None else "")
        if self._fit is not None and self._fit[0] == key:
            return self._fit[1]
        f = self._fit_now(g)
        self._fit = (key, f)
        return f

    def _fit_now(self, g):
        target = self.picture()
        f = Fit(target=target, setup=STOCK_SETUP)
        own = self.shape_of(g.setup) if g.setup else None
        f.own = 2 * own[2] if own is not None else None
        if not target > 0:
            dat = self.places.get(places.DAT) if self.places is not None else ""
            f.why = ("draws nothing" if self.measured_now() is not None else
                     "measuring" if self._measure_asked or dat else "no dat")
        elif self.touch is None:
            f.why = "unread"
        elif TS.fits(f.own, target):
            f.one, f.setup, f.width = True, g.setup, f.own
        else:
            m = GS.load().fit_for(g.setup, target, self.touch.rows)
            if m is None:
                f.why = "none"
            else:
                f.setup, f.width, f.match = m.setup, m.width, m
        return f

    def fit_said(self, f):
        """The one plain line under the graphic: what each spot is made of, how wide the picture
        and the part that hurts are, how close the fit is; or why nothing can be fitted yet."""
        if f.why == "no dat":
            return ("Nothing can be fitted yet: the picture's width is measured from the client's portal dat. "
                    f"To fit a hot spot, {places.hint(places.DAT)}.")
        if f.why == "measuring":
            return "Measuring the picture: the hot spot is fitted as soon as its width is known."
        if f.why == "draws nothing":
            if self.moving:             # a weenie naming one: said, not changed
                return MOVING_NOT_LISTED
            return ("This graphic draws nothing, so there is no picture to fit a hot spot to"
                    + (f" ({self.measure[2]})" if self.measure[2] != "it draws nothing" else "")
                    + ": pick another.")
        if f.why == "unread":
            return "Reading the dat's touch shapes: the hot spot is fitted once they are read."
        if f.why == "none":
            return "The dat has no round touch shape on the ground to fit a hot spot to its picture."
        pic = TS.size_words(f.target)
        said = FROM_DAT if self.measure_from == "dat" else ""
        if f.one:
            return f"Each spot is the graphic alone: its own touch shape is as wide as its picture, about {pic}{said}."
        line = (f"Each spot is the graphic and an unseen hot spot under it: the picture is about {pic} across{said}, "
                f"the hot spot {TS.size_words(f.width)}")
        if TS.fits(f.width, f.target):
            return line + ", a touch shape that fits it."
        return line + ", the nearest touch shape there is: the dat has none nearer."

    # ---- the part that hurts, the player, and the safe places ----------------------------------
    def graphic_hot_on(self):
        """The graphic is its own hot spot: its own touch shape fits its picture (`fitted`)."""
        return self.fitted().one

    def hurting_setup(self):
        """The Setup whose shape hurts: with a graphic, the fit's (its own, or the fitted hot
        spot's); Prebuilt Hotspot, the weenie's own. None when nothing is chosen yet."""
        if self.mode() == SPOT_FIT:
            return self.fitted().setup if self.graphic is not None else None
        hot = self.hot_spec()
        return getattr(hot, "setup", None)

    def shape_of(self, setup):
        """(kind, a ball's centre or a cylinder's foot off the ground, radius, height, off the
        middle) of a Setup's largest shape: the dat's touch shapes when read, else the stock
        table's; None when not known."""
        t = self.touch_row(setup)
        if t is not None and t.shapes:
            return (t.kind, t.low if t.kind == TS.CYLINDER else t.centre_z, t.radius, t.height, t.off_middle)
        got = PT.STOCK_SHAPES.get(setup)
        return None if got is None else got + (0.0,)

    def body(self):
        """The player's balls: the dat's 0x02000001 when read, else `reach.PLAYER`."""
        return (getattr(self.touch, "body", None) or RCH.PLAYER) if self.touch is not None else RCH.PLAYER

    def unknown_why(self, setup):
        """Why the shape that hurts is not known, in plain words (fault a of the review, Nov 23):
        nothing chosen yet; the dat not set, or not read yet; or its Setup has no touch shape.
        The sentence pointing at the dat's setting is said only when no dat is set."""
        if not setup:
            return ("Nothing that hurts is chosen yet (step 2, What each spot is), so how far it reaches a player is "
                    "not worked out.")
        if self.touch is None:
            path = self.places.get(places.DAT) if self.places is not None else ""
            if not path:
                return (f"The shape that hurts is not known, so how far it reaches a player is not worked out: "
                        f"{places.hint(places.DAT)}.")
            return (f"The shape of Setup 0x{setup:08X} is not read yet: how far it reaches a player is worked out "
                    f"once the touch shapes are read from the dat.")
        return (f"Setup 0x{setup:08X} has no touch shape in the dat: it hurts nobody, so no reach is worked out.")

    def reach(self):
        """(how far from a spot's middle a standing player is hurt, in metres, or None; and the
        words when it is not known or reaches nobody, else "")."""
        setup = self.hurting_setup()
        shape = self.shape_of(setup) if setup else None
        if shape is None:
            return None, self.unknown_why(setup)
        kind, z, r, h, off = shape
        got = RCH.spot_reach(kind, z, r, h, off, self.body())
        if got is None:
            return None, ("Its shape is too high or too low to touch a player standing on the ground: nobody "
                          "standing is hurt.")
        return got, ""

    def player_radius(self):
        b = self.body()
        return max(math.hypot(x, y) + r for x, y, _z, r in b)

    def whose_shape(self):
        """Whose touch shape hurts, in words."""
        if self.mode() == SPOT_MINE:
            return "your weenie's own shape"
        return "the graphic's own shape" if self.fitted().one else "the fitted hot spot's shape"

    def _show_reach(self, spec, groups):
        """The reach, the safe places and the player in the drawings; the one line under the
        graphic, and the lines under the spot width and the spacing."""
        reach, why = self.reach()
        self.reach_m, self.reach_why = reach, why
        self.safe = PT.coverage(spec, reach)[0] if reach and groups else None
        self.drawing.show_reach(reach, self.safe.points if self.safe is not None else [], self.player_radius())
        setup = self.hurting_setup()
        shape = self.shape_of(setup) if setup else None
        self.side.set_spot(shape, self.picture(), reach, self.player_radius())
        whose = self.whose_shape()
        if shape is None:
            _said(self.width_from, "Typed: the shape that hurts is not known." if setup else "")
        else:
            kind, z, r, h, _off = shape
            what = (f"a round column {TS.size_words(2 * r)} across" if kind == TS.CYLINDER
                    else f"a ball {TS.size_words(2 * r)} across")
            if abs(self.spot_width.value() - round(2 * r, 2)) < 0.005:
                _said(self.width_from, f"{what[0].upper()}{what[1:]}, from {whose}.", f"From {whose}: {what}.")
            else:
                _said(self.width_from, f"Typed over: {whose} is {what}.")
        # the spacing: no row comes or goes, the line under
        # Spacing always says how far apart the spots are, and the Overlap box is greyed saying why
        fewest = self.spacing_kind.currentData() == PT.FEWEST
        typed = self.typed_spec()
        needs = PT.fewest_needs(typed, reach) if fewest and reach else 0
        greyed = fewest and typed.shape != PT.WINDMILL and reach is not None and needs <= PT.MOST_RINGS
        self.overlap.setEnabled(not greyed)
        self.overlap.setToolTip(OVERLAP_UNUSED if greyed else TIP_OVERLAP)
        apart = PT.spacing(typed.width, typed.overlap)
        if fewest and typed.shape == PT.WINDMILL:
            _said(self.spacing_line, f"Spots {TS.size_words(apart)} apart, by overlap: a windmill is spaced by "
                                      f"overlap, its size is its blades'.")
        elif fewest and reach is None:
            _said(self.spacing_line, f"Spots {TS.size_words(apart)} apart, by overlap meanwhile: "
                                      + why[0].lower() + why[1:])
        elif fewest and needs > PT.MOST_RINGS:
            _said(self.spacing_line, 
                f"Spots {TS.size_words(apart)} apart, by overlap meanwhile: with no safe place the spots would be "
                f"{needs} rings deep to reach as far out ({TS.size_words(typed.rings * apart)}), more than the "
                f"{PT.MOST_RINGS} a pattern can have. Make the spot width smaller, or have fewer rings.")
        elif fewest and spec.gap:
            _said(self.spacing_line, f"Spots {TS.size_words(spec.gap)} apart, the widest that leaves no safe place.",
                  f"Spots {TS.size_words(spec.gap)} apart, middle to middle: the widest that "
                                      f"leaves no safe place, each reaching a player {TS.size_words(reach)} from its "
                                      f"middle. The overlap is not used.")
        else:
            _said(self.spacing_line, f"Spots {TS.size_words(apart)} apart, middle to middle.",
                  f"Spots {TS.size_words(apart)} apart, middle to middle: the spot width less "
                                      f"the overlap.")
        # step 2: the one line - what each spot is made of, its two sizes, how close the fit is
        self.hurts_line.setText(self.hurts_words(shape, spec))

    def choice_stops(self):
        """What step 2 still lacks, before the core's own problems: plain sentences. With no
        graphic nothing can be fitted, and nothing stands in for it (no stock hot spot alone)."""
        mode = self.mode()
        if mode == SPOT_MINE and self.hot_picked is None:
            return ["Choose your weenie that hurts: Choose… under What each spot is."]
        if mode == SPOT_FIT and self.graphic is None:
            return [NO_GRAPHIC]
        if mode == SPOT_FIT and self.fitted().why:
            return [self.fit_said(self.fitted())]      # nothing fitted yet: not written with a stand-in
        return []

    def coverage_words(self, spec, groups):
        """The counts, and whether a player can stand anywhere unhurt; with the reach known, how
        many spots the other spacing would write."""
        line = PT.counts_line(spec, groups)
        if self.reach_m is None:
            return line + (f". {self.reach_why}" if self.reach_why else "")
        p = self.safe
        if p is None or p.none:
            line += ". No safe place inside the pattern"
        else:
            line += (f". {p.count} place{'s' if p.count != 1 else ''} a player can stand unhurt "
                     f"(the largest about {TS.size_words(p.largest)} across)")
        if p is not None and p.step > self.reach_m * RCH.STEP * 1.001:
            line += (f" (looked for every {TS.size_words(p.step)}: the pattern is large, so a place narrower than "
                     f"that may be missed)")
        typed = self.typed_spec()
        if typed.shape != PT.WINDMILL:
            other = self.effective(replace(typed, spacing=PT.FEWEST), self.reach_m)
            n, m = PT.spots_of(spec), PT.spots_of(other)
            if typed.spacing == PT.FEWEST:
                by = PT.spots_of(replace(typed, spacing=PT.BY_OVERLAP))
                line += f". {n} spots; {by} by overlap"
            elif other.gap:
                line += f". {n} spots; {m} would leave no safe place"
        return line + "."

    def hurts_words(self, shape, spec=None):
        """The one line under the graphic: what
        each spot is made of, how wide the picture is and how wide the part that hurts, how close
        the fit is, or why nothing can be fitted yet; and, where the picture is wider than the
        spots, that players in its edge take no damage."""
        size = f" ({TS.size_words(2 * shape[2])} across)" if shape is not None else ""
        if self.mode() == SPOT_MINE:
            h = self.hot_picked
            line = (f"Each spot is {h.wcid} {h.name}, used as it is, hurting by its own touch shape{size}."
                    if h is not None else "Choose your weenie that hurts: Choose… above.")
        elif self.graphic is None:
            return "No graphic picked yet: pick one, and a hot spot is made to fit it."
        else:
            f = self.fitted()
            line = self.fit_said(f)
            if f.why:
                return line
            if self.moving:
                line += " " + MOVING_NOT_LISTED
        width = spec.width if spec is not None else self.spot_width.value()
        if self.picture() > width > 0:
            line += " " + WIDER
        return line

    def hot_spec(self):
        """The hot spot: Prebuilt Hotspot - his weenie; else a new one from the form, unseen, of
        the fitted Setup (`fitted`; the stock ball while nothing can be fitted). Where the
        graphic is its own hot spot, only its damage, tick and message are used."""
        if self.mode() == SPOT_MINE:
            return self.hot_picked
        return PT.NewHotSpot(self.damage_type.currentData(), self.damage.value(), self.spread.value() / 100.0,
                             self.seconds.value(), self.message.text(), True, self.monsters.isChecked(),
                             self.fitted().setup or STOCK_SETUP)

    def spec(self):
        """The pattern as it will be written: "Fewest spots with no safe place" has its spacing and
        count worked out from the reach (`patterns.effective`)."""
        return self.effective(self.typed_spec(), self.reach()[0])

    def effective(self, typed, reach):
        """`patterns.effective`, kept for the last few forms: it is asked several times an edit,
        and "Fewest spots" tries many spacings."""
        if typed.spacing != PT.FEWEST or not reach:
            return PT.effective(typed, reach)
        key = (typed.shape, int(typed.rings), float(typed.width), float(typed.overlap), bool(typed.centre),
               typed.behaviour, float(typed.turned or 0), int(typed.arms), round(reach, 9))
        got = self._fewest_kept.get(key, _UNKNOWN)
        if got is _UNKNOWN:                 # None is an answer too: no spacing leaves no safe place
            got = PT.fewest(typed, reach)
            if len(self._fewest_kept) > 32:
                self._fewest_kept.clear()
            self._fewest_kept[key] = got
        return PT.effective(typed, reach, got)

    def typed_spec(self):
        """The pattern as the form has it."""
        return PT.Spec(name=self.name.text().strip(), shape=self.shape.currentData(), rings=self.rings.value(),
                       width=self.spot_width.value(), overlap=self.overlap.value() / 100.0,
                       centre=self.centre.isChecked(), step=self.step.value(), lasts=self.lasts.value(),
                       behaviour=self.behaviour.currentData(), hot=self.hot_spec(),
                       graphic=self.graphic if self.mode() != SPOT_MINE else None,
                       start=self.start.currentData(), signal=self.signal.text().strip(),
                       turned=self.turned.value(), arms=self.arms.value(), blades=self.blades.value(),
                       turn=self.turn.value(), direction=self.direction.currentData(),
                       spacing=self.spacing_kind.currentData(), graphic_hot=self.graphic_hot_on(),
                       runs=self.runs.currentData())

    def fit_words(self, shape):
        """The form's words and rows fitted to the shape: what the count box counts, the
        delay's and the end's words, the behaviour's two, and the windmill's own rows."""
        wind = shape == PT.WINDMILL
        one = PT.GROUP_WORDS[shape][0]
        self.rings_label.setText(COUNT_WORDS[shape])
        self.rings.setToolTip(COUNT_TIPS[shape])
        for lab, w in self.windmill_rows:
            w.setVisible(wind)
            if lab is not None:
                lab.setVisible(wind)
        self.arms.setVisible(shape == PT.CROSS)
        self.arms_label.setVisible(shape == PT.CROSS)
        for lab, w in ((self.step_label, self.step), (self.behaviour_label, self.behaviour)):
            lab.setVisible(not wind)
            w.setVisible(not wind)
        if not wind:
            self.step_label.setText(STEP_WORDS[shape])
            self.step.setToolTip(TIP_STEP.format(one="step" if shape == PT.CROSS else one))
            row, stay, each = BEHAVIOUR_WORDS[shape]
            self.behaviour_label.setText(row)
            self.behaviour.setItemText(0, stay)
            self.behaviour.setItemText(1, each)
            self.behaviour.setToolTip(f"{stay}: each lasts to the end. {each}: each goes as the next appears.")
        self.lasts_label.setText(LASTS_WORDS[shape])
        self.lasts.setToolTip(TIP_LASTS.format(one="step" if shape in (PT.CROSS, PT.WINDMILL) else one))
        self.centre.setToolTip("It is in every step position, turning with the blades" if wind
                               else "It appears with the first " + ("step" if shape == PT.CROSS else one))

    def changed(self):
        if self._filling:
            return
        self.dirty = True
        self.refresh()
