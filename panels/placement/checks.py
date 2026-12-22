"""The server's placement check as the panel asks it: each thing's body and job sent
to the worker (`core/placephysics.py`, `core/placeworld.py`), its generator's rows,
and the lines each answer gives (`view.py`'s docstring says how the editor works).

A part of `PlacementPanel` (its methods, unchanged), split out of `view.py` with no
change in behaviour.
"""
from core import placeedit, placement, placephysics, placeworld, linkable

from .common import GENERATOR, INSTANCES, LINKED_LISTED, AgainCheck, RowCheck


class ServerCheck:
    # ---- the server's walls check (core/placephysics.py), on the worker -------------
    def _body_of(self, wcid):
        """(the Setup's spheres, its scale, its weenie type) for the walls check; None
        while not known yet; a text when it cannot be known."""
        f = self.facts().get(wcid)
        if f is None:
            return placeedit.Said("its weenie was not found", (
                f"its weenie, WCID {wcid}, is in none of the folders read: add its folder "
                f"under Folders \u25b8 Other folders (optional) \u25b8 Extra weenie "
                f"folders.")) if wcid in self.answered else None
        if not f.setup:
            return placeedit.Said("its weenie names no model",
                                  f"its weenie, WCID {wcid}, has no Setup (DataId 1).")
        if f.setup not in self.bodies:
            return None
        spheres = self.bodies[f.setup]
        if spheres is None:
            return placeedit.Said("its model is not in your dat",
                                  f"its model, Setup 0x{f.setup:08X}, is not in your portal "
                                  f"dat.")
        return spheres, f.scale, f.weenie_type

    def _check_key(self, it):
        """What names a thing across checks: a landblock instance by its GUID, a
        generator's row by the row itself (rows have no number of their own)."""
        if self.building is not None and self.building.mode == GENERATOR:
            return ("row", id(it))
        return ("guid", it.value("guid"))

    def _wall_of(self, it, cell, origin, rotation):
        """The worker's placement-check Verdict for a thing at a pose, or None while
        it is being worked out. An answer is kept while the thing stands where it was
        checked; `_ask_checks` sends the whole landblock again whenever anything in
        it changes, so what a move blocks or frees elsewhere comes back too."""
        if self.plan is None:
            return None
        if self.verdicts[0] is not self.plan:
            self.verdicts = (self.plan, {})
            self.checks_sent = None
            self.settled_spots = {}
        if not isinstance(self._body_of(it.value("weenie_Class_Id")), tuple):
            return None
        got = self.verdicts[1].get(self._check_key(it))
        if got is None or got[0] != (cell, tuple(origin), tuple(rotation),
                                     it.value("weenie_Class_Id")):
            return None
        return got[1]

    def _job_of(self, key, wcid, cell, origin, rotation, group, follow=None, maker=None,
                chance=False, slope=False):
        """A placeworld.Job for a thing whose Setup is known, else None. `slope`: made
        by a generator's Specific profile, so the server tests the ground's slope
        first (core/placeland.py, `steep`)."""
        if wcid == placeedit.LINK_SPOT or not isinstance(self._body_of(wcid), tuple):
            return None
        f = self.facts().get(wcid)
        return placeworld.Job(key, cell, origin, rotation, wcid, self.name_of(wcid), f.setup,
                              f.scale, f.weenie_type, f.physics_state, f.bools, group, follow,
                              maker, chance, slope)

    def _specific_links(self, parent):
        """The generator instances (by GUID) whose link children are made by a Specific
        profile: AddGeneratorLinks gives each link the where_Create of the generator's
        first row (WorldObject_Generators.cs:596-616), and a Specific one tests the
        slope (GeneratorProfile.cs:285-287, 346)."""
        b = self.building
        firsts = {}
        for r in self.scatter_rows:
            firsts.setdefault(r.value("object_Id"), r.value("where_Create", 0) or 0)
        wcid_of = {it.value("guid"): it.value("weenie_Class_Id") for it in b.items}
        return {g for g in set(parent.values())
                if firsts.get(wcid_of.get(g), 0) & placement.SPECIFIC}

    def _gen_key(self):
        """The check's key for the generator whose rows are being built: its own
        landblock instance, or the spot set for it on the map."""
        a = self.building.anchor
        return ("guid", a.guid) if a.guid is not None else ("generator", self.building.generator)

    def _follow(self, it):
        """What a row placed from its generator carries to the worker (Job.follow),
        or None for a row in a cell of its own."""
        b = self.building
        kind = b.where_kind(it)
        if kind not in (placeedit.RELATIVE, placeedit.AT_GENERATOR):
            return None
        return (self._gen_key(), kind == placeedit.AT_GENERATOR, tuple(it.origin()),
                tuple(it.rotation()), b.rotation_offset, b._gen_turns())

    def _settle(self):
        """Take where the server leaves the generator, and every generator instance,
        from the check's answers: a generator's rows are measured from there
        (`Building.settled`, `placement.lay_out`'s `settled`). True when that changed
        what is laid out."""
        b = self.building
        verdicts = self.verdicts[1]
        made = (placephysics.MADE, placephysics.MOVED, placephysics.PASSED)
        if b.mode == GENERATOR:
            a = b.anchor
            v = verdicts.get(self._gen_key()) if a is not None else None
            was = b.settled
            b.settled = None
            if v is not None and v[1].kind in made and v[0][:3] == (
                    a.cell, tuple(a.origin), tuple(a.rotation)):
                b.settled = ((a.cell, tuple(a.origin), tuple(a.rotation)),
                             (v[1].cell, tuple(v[1].origin)))
            return was != b.settled
        spots = {}
        for it in b.items:
            guid = it.value("guid")
            v = verdicts.get(("guid", guid))
            got = b.pose(it)
            if v is None or got is None or v[0][:3] != (got[0], tuple(got[1]), tuple(got[2])):
                continue
            if v[1].kind in made:
                spots[guid] = (v[1].cell, tuple(v[1].origin))
            elif v[1].kind in (placephysics.NOT_MADE, placephysics.NOT_PLACED):
                spots[guid] = None
        was, self.settled_spots = self.settled_spots, spots
        return was != spots

    def _check_jobs(self):
        """Every thing of the landblock the server would try to make, in the order
        it is assumed to (core/placeworld.py): in instance mode the plain instances
        by GUID - the order the database gives, which ACE does not sort
        (WorldDatabaseWithEntityCache.cs:600-604) - then each generator's linked
        children after them, grouped by generator; in generator mode the landblock's
        plain instances, then the rows being built, in their order. Things with no
        room, refused cell numbers or no known Setup are left out: the server makes
        none of them, or nothing is known of them."""
        b = self.building
        jobs = []
        self.row_checks, self.row_local, self.again_checks = [], {}, []

        def add(key, it_wcid, got, group, slope=False):
            job = self._job_of(key, it_wcid, got[0], tuple(got[1]), tuple(got[2]), group,
                               slope=slope)
            if job is not None:
                jobs.append(job)

        if b.mode == INSTANCES:
            parent = {ln.value("child_GUID"): ln.value("parent_GUID") for ln in b.links}
            specific = self._specific_links(parent)
            order = sorted(range(len(b.items)), key=lambda k: (
                b.items[k].value("guid") in parent, b.items[k].value("guid") or 0))
            rows = None
            for k in order:
                it = b.items[k]
                if rows is None and it.value("guid") in parent:
                    rows = self._generator_rows()     # before every link child
                    jobs += rows
                got = b.pose(it)
                if got is None or b.no_room(it, *got):
                    continue
                add(self._check_key(it), it.value("weenie_Class_Id"), got,
                    parent.get(it.value("guid")), parent.get(it.value("guid")) in specific)
            if rows is None:
                jobs += self._generator_rows()
            return jobs
        plain = [t for t in self.things if t.how == placement.FROM_INSTANCE
                 and t.row is not None and t.row.value("is_Link_Child") is not True
                 and t.landblock == b.landblock]
        a = b.anchor
        gen = None
        if a is not None:                 # the generator itself, where it is written
            gen = self._job_of(self._gen_key(), b.generator, a.cell, tuple(a.origin),
                               tuple(a.rotation), None)
        for t in sorted(plain, key=lambda t: t.row.value("guid") or 0):
            if gen is not None and a.guid is not None and (t.row.value("guid") or 0) > a.guid:
                jobs.append(gen)
                gen = None
            if gen is not None or a is None or t.row.value("guid") != a.guid:
                add(("guid", t.row.value("guid")), t.wcid, (t.cell, t.origin, t.rotation), None)
        if gen is not None:               # a spot set on the map: a new GUID, the highest
            jobs.append(gen)
        for it in b.items:
            got = b.pose(it, written=True)
            if got is None or b.where_kind(it) not in (placeedit.IN_CELL, placeedit.RELATIVE) \
                    or b.no_room(it, *b.pose(it)):
                continue
            job = self._job_of(self._check_key(it), it.value("weenie_Class_Id"), got[0],
                               tuple(got[1]), tuple(got[2]), ("generator", b.generator),
                               self._follow(it), slope=True)     # in a cell or relative: Specific
            if job is not None:
                jobs.append(job)
        return jobs

    def _generator_rows(self):
        """Each placed generator's own rows, as the server makes them when the landblock
        loads (core/placeworld.py, `first_spawn`on 0x005E: 82
        creatures of generators' own rows refused): [placeworld.Job] - every copy of a
        row its generator makes, grouped by generator in GUID order, its rows in order,
        each seeing the landblock's instances and its own generator's earlier things -
        to go after the instances and before the link children (a generator's link
        profiles come after its own rows, WorldObject_Generators.cs:41-50, 589-625).
        A row relative to its generator, or at it, follows where the check leaves the
        generator (`Job.follow`); every row is not made when its generator is not
        (`Job.maker`). A Scatter row goes to the worker for its odds
        (core/placescatter.py), said on its generator's list and not on the Checks list.
        What needs no placement check - a row never made as the landblock loads,
        Treasure, in the generator's inventory - is answered here (`row_local`); `row_checks` lists every row of every generator, for the
        generator's own text and the Checks list."""
        b = self.building
        # an edit asks twice (drawing, then the Checks list) with nothing changed between:
        # the second takes the first's. Every edit lays the things out anew, and so does
        # whatever moves a generator's spot (`_settle`), its facts or the rows read; a
        # Setup's spheres arriving does not, and is counted in.
        made_from = (self.things, self.plan, b, len(self.bodies), len(self.answered),
                     self.turned.isChecked())
        got = self._rows_made
        if got is not None and got[0][0] is self.things and got[0][1:] == made_from[1:]:
            self.row_checks, self.row_local, self.again_checks = got[2], got[3], got[4]
            return list(got[1])
        self.row_checks, self.row_local, self.again_checks = [], {}, []
        facts = self.facts()
        read = self._row_read                # a row's text parsed once, not on every edit
        if len(read) > 50000:
            read.clear()

        def of(r):
            got = read.get(id(r))
            if got is None or got[0] is not r:
                got = read[id(r)] = (r, r.value("object_Id"), r.value("where_Create", 0) or 0,
                                     r.value("obj_Cell_Id", 0) or 0, r.value("weenie_Class_Id"),
                                     placement.position_of(r))
            return got
        rows_of = {}
        for r in self.scatter_rows:
            rows_of.setdefault(of(r)[1], []).append(r)
        starts = self._row_starts
        if len(starts) > 5000:
            starts.clear()
        parent = {ln.value("child_GUID"): ln.value("parent_GUID") for ln in b.links}
        links = {}
        for p in parent.values():
            links[p] = links.get(p, 0) + 1
        turned = self.turned.isChecked()
        jobs = []
        gens = []
        for it in b.items:
            gwcid = it.value("weenie_Class_Id")
            if gwcid in rows_of:
                guid = it.value("guid")
                got = b.pose(it) if guid not in parent else None
                if got is not None:
                    gens.append((guid or 0, guid, gwcid, it, got))
        for _order, guid, gwcid, it, (cell, origin, rot) in sorted(gens, key=lambda g: g[0]):
            left = self.settled_spots.get(guid)    # where the check leaves it
            base = (left[0], tuple(left[1]), rot) if left else (cell, origin, rot)
            gen_lb = placement.landblock_after(base[0], base[1][0], base[1][1])
            gf = facts.get(gwcid)
            sk = (gwcid, links.get(guid, 0), id(gf), tuple(map(id, rows_of[gwcid])))
            if sk not in starts:            # kept while the facts and rows are the same
                starts[sk] = (gf, rows_of[gwcid], placeworld.first_spawn(
                    gf, rows_of[gwcid], links.get(guid, 0)))
            start = starts[sk][2]
            lost = b.no_room(it, cell, origin, rot)          # the generator is never made
            turns = gf is not None and gf.generator_type == placement.RELATIVE
            for idx, row in enumerate(rows_of[gwcid]):
                rc = RowCheck(guid, gwcid, idx, row)
                self.row_checks.append(rc)
                _r, _gen, where, rcell, wcid, (off, r_rot) = of(row)
                local, scatter = None, None
                if (not where & placement.SPECIFIC and where & placement.SCATTER
                        and not where & placement.TREASURE):
                    # its odds, said on its generator's list alone (core/placescatter.py)
                    rc.quiet = True
                    scatter = ((gf.radius or 0.0) if gf is not None else 0.0,
                               None if rcell > 0 else tuple(off))
                if lost:
                    local = placephysics.Verdict(placephysics.NOT_MADE,
                                                 why=placeworld.WHY_NO_GENERATOR)
                elif (not where & placement.SPECIFIC and where & placement.SCATTER
                      and scatter is None):
                    local = placephysics.Verdict(placephysics.NOT_CHECKED, why=(
                        "it is scattered at random around its generator (Scatter)"))
                    rc.quiet = True
                elif not where & placement.SPECIFIC and where & (placement.CONTAIN
                                                                 | placement.SHOP):
                    local = placephysics.Verdict(placephysics.NOT_PLACED, why=(
                        "made in its generator's inventory or shop"))
                    rc.quiet = True
                elif wcid == placeworld.PLACEHOLDER:
                    local = placephysics.Verdict(placephysics.NOT_PLACED, why=(
                        linkable.PLACEHOLDER_WHY))
                    rc.quiet = True
                elif where & placement.TREASURE:
                    local = placephysics.Verdict(placephysics.NOT_CHECKED, why=(
                        "its things are rolled from a treasure table"))
                else:
                    local = start.verdict(idx)
                if where & placement.SPECIFIC and rcell > 0:
                    spot, follow, near = (rcell, off, r_rot), None, (rcell, off, r_rot)
                elif where & placement.SPECIFIC:
                    spot = placement.offset_from((cell, origin, rot), off, r_rot, turned, turns)
                    follow = (("guid", guid), False, off, r_rot, turned, turns)
                    near = placement.offset_from(base, off, r_rot, turned, turns)
                else:                          # Spawn_Default: no VerifyLandblock
                    spot, near = (cell, origin, rot), base
                    follow = (("guid", guid), True, off, r_rot, turned, turns)
                lb = placement.landblock_after(near[0], near[1][0], near[1][1])
                if local is None and lb != gen_lb:
                    # VerifyLandblock (GeneratorProfile.cs:340-341, 426-434), from where
                    # the check leaves the generator, as the row is drawn
                    local = placephysics.Verdict(placephysics.NOT_MADE, why=(
                        f"its spot is on landblock 0x{lb:04X}, not its generator's "
                        f"0x{gen_lb:04X}"), detail=placement.NEVER_MADE[0].upper()
                        + placement.NEVER_MADE[1:] + ".")
                copies = 1
                if local is None and start.kind == placeworld.COUNTS:
                    copies = start.copies[idx]
                rc.copies = copies if start.kind == placeworld.COUNTS else None
                for c in range(copies):
                    key = ("genrow", guid, idx, c)
                    rc.keys.append(key)
                    if local is not None:
                        local.if_made = start.kind == placeworld.CHANCE and not rc.quiet
                        self.row_local[key] = local
                        continue
                    f = facts.get(wcid)
                    if f is None or not f.setup or self.bodies.get(f.setup) is None:
                        body = self._body_of(wcid)
                        if body is not None:           # it cannot be known: not checked
                            v = placephysics.Verdict(placephysics.NOT_CHECKED, why=str(body),
                                                     detail=getattr(body, "tip", ""))
                            self.row_local[key] = v
                        continue
                    # as `_job_of`, with the facts taken once: 200 rows cost 3.5 ms a
                    # call through it (container), most of it copying the facts
                    name = f.name or (self.lookups.weenie_names.get(wcid, "")
                                      if self.lookups is not None else "")
                    jobs.append(placeworld.Job(
                        key, spot[0], tuple(spot[1]), tuple(spot[2]), wcid, name, f.setup,
                        f.scale, f.weenie_type, f.physics_state, f.bools, guid, follow,
                        ("guid", guid), start.kind == placeworld.CHANCE,
                        bool(where & placement.SPECIFIC), scatter))
                    if scatter is None:
                        jobs += self._start_again(key, wcid, spot, rc, rows_of, facts, turned)
        self._rows_made = (made_from, list(jobs), self.row_checks, self.row_local,
                           self.again_checks)
        return jobs

    def _start_again(self, key, wcid, spot, rc, rows_of, facts, turned):
        """A Scripted fight's start made by a placed generator's row (`key`, standing at
        `spot` as written): its checker made again, placed from where the check leaves
        the start (core/placeworld.py, "A Scripted fight's start made again"); [] for
        any other row, or a checker whose Setup is not known."""
        sf = facts.get(wcid)
        got = placeworld.start_checker(sf, rows_of.get(wcid, ()), facts)
        if got is None:
            return []
        crow, above = got
        cwcid = crow.value("weenie_Class_Id")
        cf = facts.get(cwcid)
        if cf is None or not cf.setup or self.bodies.get(cf.setup) is None:
            return []
        off, r_rot = placement.position_of(crow)
        turns = sf.generator_type == placement.RELATIVE
        at = placement.offset_from(spot, off, r_rot, turned, turns) if above else spot
        akey = ("again",) + key[1:]
        self.again_checks.append(AgainCheck(rc.guid, rc.gen_wcid, wcid, akey, above, off[2]))
        return [placeworld.Job(akey, at[0], tuple(at[1]), tuple(at[2]), cwcid, self.name_of(cwcid),
                               cf.setup, cf.scale, cf.weenie_type, cf.physics_state, cf.bools, key,
                               (key, not above, tuple(off), tuple(r_rot), turned, turns), key,
                               False, above)]

    def _again_lines(self, guid):
        """The warnings of the placed generator `guid` (every one when None) whose fight's
        start cannot make its checker again: [(guid, the line)]."""
        out = []
        for ac in self.again_checks:
            if guid is not None and ac.guid != guid:
                continue
            said = placeworld.again_said(self.name_of(ac.start_wcid), self._row_verdict(ac.key),
                                         ac.above, ac.up)
            if said:
                out.append((ac.guid, said))
        return out

    def _row_verdict(self, key):
        """A generator row copy's Verdict: answered here or by the worker; None while
        it is being worked out."""
        if key in self.row_local:
            return self.row_local[key]
        got = self.verdicts[1].get(key) if self.verdicts[0] is self.plan else None
        return got[1] if got is not None else None

    def _row_lines(self, rc, quiet=False):
        """[(what is said, its tip)] of each copy of one generator row: its verdict in
        the words the landblock's own things are checked in; `quiet`, only what the
        Checks list says (nothing for a row made where it stands, Scatter or in the
        generator's inventory)."""
        out = []
        n = len(rc.keys)
        for c, key in enumerate(rc.keys):
            copy = f" (copy {c + 1} of {n})" if n > 1 else ""
            v = self._row_verdict(key)
            if v is None:
                said = "" if quiet else "Still being checked."
            elif v.kind == placephysics.NOT_PLACED:
                said = "" if quiet else f"Not on the map: {v.why}."
            elif quiet:
                said = "" if rc.quiet else v.check()
            else:
                said = placeworld.row_said(v)
            if said:
                out.append((copy, said))
        return out

    def _linked_lines(self, guid):
        """What a linkable generator makes, for its text: the instances linked to it are
        its rows - they are what it makes - counted, each with its own check; its row
        naming WCID 3666 is only a placeholder (core/linkable.py)."""
        b = self.building
        kids = [ln.value("child_GUID") for ln in b.links if ln.value("parent_GUID") == guid]
        if not kids:
            return ["  Makes nothing: it has no linked things."]
        at = {it.value("guid"): k for k, it in enumerate(b.items)}
        n = len(kids)
        out = [f"  Makes its {n:,} linked thing{'' if n == 1 else 's'}; the row naming "
               f"{linkable.PLACEHOLDER} is only a placeholder."]
        for child in kids[:LINKED_LISTED]:
            k = at.get(child)
            if k is None:
                out.append(f"  0x{child:08X}: not one of this landblock's instances")
                continue
            wcid = b.items[k].value("weenie_Class_Id")
            said = "; ".join(w[7:] if w.startswith("Check: ") else w for w in self._check_lines(k))
            out.append(f"  {wcid} {self.name_of(wcid)} (0x{child:08X})" + (f": {said}" if said else ""))
        if n > LINKED_LISTED:
            out.append(f"  ... and {n - LINKED_LISTED:,} more")
        return out

    def _rows_said(self, t=None, guid=None):
        """Lines for a thing's text: a generator row's verdicts (`t`, a row drawn), or
        every row of the generator instance `guid`, each with its row."""
        if self.building is None or self.building.mode != INSTANCES:
            return []
        if guid is not None:
            got = [rc for rc in self.row_checks if rc.guid == guid]
            if not got:
                return []
            out = ["Its rows as the landblock loads:"]
            holder = any(rc.row.value("weenie_Class_Id") == linkable.PLACEHOLDER for rc in got)
            if holder:
                out += self._linked_lines(guid)
            for rc in got:
                wcid = rc.row.value("weenie_Class_Id")
                if wcid == linkable.PLACEHOLDER:
                    continue                  # said above: it is only a placeholder
                out += [f"  {wcid} {self.name_of(wcid)}{copy}: {said}"
                        for copy, said in self._row_lines(rc)]
            return out + [f"  {said}" for _g, said in self._again_lines(guid)]
        a = t.anchor
        if a is not None and (a.how != placement.FROM_INSTANCE or a.row is None):
            return ["Check: Not checked: its generator is made by another generator."]
        got = [rc for rc in self.row_checks if rc.row is t.row
               and (a is None or rc.guid == a.row.value("guid"))]
        if not got:
            return ["Check: Not checked: its generator is not one of this landblock's "
                    "instances."]
        return [f"Check{copy}: {said}" for rc in got for copy, said in self._row_lines(rc)]

    def _ask_checks(self):
        """Send the whole landblock to the worker when anything the check reads has
        changed since it was last sent: a thing moved, added, deleted or linked, or
        a Setup become known."""
        if self.plan is None or self.building is None:
            self.row_checks, self.row_local, self.again_checks = [], {}, []
            return
        if self.verdicts[0] is not self.plan:
            self.verdicts = (self.plan, {})
            self.checks_sent = None
            self.settled_spots = {}
        jobs = self._check_jobs()
        sent = tuple(j.sig() + (j.key,) for j in jobs)
        if sent == self.checks_sent:
            return
        self.checks_sent = sent
        self.want_checks.emit(self.plan, jobs)

    def _checked(self, got):
        plan, verdicts, seconds, worked = got
        if plan is not self.plan or self.verdicts[0] is not plan:
            return                         # for a plan since replaced
        self.verdicts = (plan, verdicts)
        self.checks_seconds, self.checks_worked = seconds, worked
        self.checks_back += 1
        if self.building is not None and self._settle():
            self.relayout()               # a generator's rows follow where it is left
        else:
            self._show_things()
        self._fill_checks()
        if self.sel_item is not None and self.sel_item in self.thing_item:
            self.show_thing(self.thing_item.index(self.sel_item))
        self._show_pick_status()
