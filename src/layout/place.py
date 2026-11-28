"""Relational placement (docs/architecture.md "Locations and worlds"): a prop says where it goes in words, and this
module turns that into plain coordinates before anything else sees the film, so `bin/film check` validates the result.

    - {id: counter, type: counter, place: {against: room.back}}
    - {id: stove,   type: stove,   place: {against: room.back, near: counter}}
    - {id: table,   type: table,   place: {middle: true}}
    - {id: chair1,  type: chair,   place: {near: table, face: table}}
    - {id: bench,   type: bench,   place: {near: pond, face: pond}}

Keys: against (ROOM.back|front|left|right: back to that wall, facing into the room; or a prop: back to its front),
near (a prop: as close to it as fits), face (a prop or [x, y]: turned to look at it), middle (true: the middle of the
room, or of the wall when `against` is given), side (left|right: which side of `near`), gap (units, default 1),
in (a room: keep inside it; the default when `against` names a room or `near` stands in one), turn (degrees added to
the heading it would get: `{middle: true, turn: 90}` stands a table end-on to the back wall).

solve(props, bounds, geo) -> (props with at/h and no place, problems)
  geo(type, params) -> {"size": [depth along its front, width, height], "anchors": {name: [u, v, w]}} at heading 0
Candidates are tried best first; one is kept only when its footprint is inside the room (or the set), clear of every
prop already there by `gap`, clear of the room's doorway, and when every prop's front (where a person stands to use it)
can still be walked to from the door (a flood fill on a 2-unit grid, each footprint grown by a walker's half width).
"""
from __future__ import annotations

import math

WALKER = 6.5          # a person's half width as the engine routes them (film.walkRadius: .17 H + 1 for H = 31)
CELL = 2.0
SIDES = ("back", "front", "left", "right")


class PlaceError(Exception):
    pass


def _rot(u, v, h):
    a = math.radians(h)
    return (u * math.cos(a) - v * math.sin(a), u * math.sin(a) + v * math.cos(a))


def footprint(at, h, size):
    """World AABB [x0, y0, x1, y1] of a prop of size [d, w, _] centred at `at` with heading h (degrees)."""
    d, w = size[0] / 2, size[1] / 2
    pts = [_rot(u, v, h) for u in (-d, d) for v in (-w, w)]
    return [at[0] + min(p[0] for p in pts), at[1] + min(p[1] for p in pts), at[0] + max(p[0] for p in pts), at[1] + max(p[1] for p in pts)]


def _overlap(a, b, g=0.0):
    return a[0] < b[2] + g and a[2] + g > b[0] and a[1] < b[3] + g and a[3] + g > b[1]


def _inside(r, box, m=0.0):
    return r[0] >= box[0] + m - 1e-6 and r[1] >= box[1] + m - 1e-6 and r[2] <= box[2] - m + 1e-6 and r[3] <= box[3] - m + 1e-6


class Room:
    """A room prop's interior in world coordinates (its walls' inner faces), its walls and its doorway."""

    def __init__(self, p):
        self.id, self.at, self.h = p["id"], p["at"], float(p.get("h") or 0)
        self.W, self.D = float(p.get("width", 120)) / 2, float(p.get("depth", 100)) / 2
        self.p = p
        c = [_rot(u, v, self.h) for u in (-self.D, self.D) for v in (-self.W, self.W)]
        self.box = [self.at[0] + min(q[0] for q in c), self.at[1] + min(q[1] for q in c), self.at[0] + max(q[0] for q in c), self.at[1] + max(q[1] for q in c)]

    def world(self, u, v):
        x, y = _rot(u, v, self.h)
        return [self.at[0] + x, self.at[1] + y]

    def wall(self, side):
        """-> (point on the inner face at the wall's middle, heading facing into the room, the wall's along-axis (unit), half length)"""
        D, W = self.D, self.W
        u, v, into, along, half = {"back": (-D, 0, 0, (0, 1), W), "front": (D, 0, 180, (0, 1), W),
                                   "left": (0, W, -90, (1, 0), D), "right": (0, -W, 90, (1, 0), D)}[side]
        ax = _rot(*along, self.h)
        return self.world(u, v), (self.h + into) % 360, ax, half

    def door(self):
        side = self.p.get("door", "left")
        if side not in SIDES:
            return None
        at = float(self.p.get("door_at", 0))
        D, W = self.D, self.W
        u, v = {"back": (-D + 9, at), "front": (D - 9, at), "left": (at, W - 9), "right": (at, -W + 9)}[side]
        return self.world(u, v)


def _front_point(prop, geo):
    an = geo["anchors"].get("front")
    if not an:
        return None
    x, y = _rot(an[0], an[1], prop.get("h") or 0)
    return [prop["at"][0] + x, prop["at"][1] + y]


def _sides(b):
    m = WALKER + 1.5
    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    return [[b[0] - m, cy], [b[2] + m, cy], [cx, b[1] - m], [cx, b[3] + m]]


def _reachable(blocked, area, start, goals):
    """Flood fill on a grid over `area` from `start`; -> the goals (points) that cannot be reached."""
    x0, y0, x1, y1 = area
    nx, ny = max(1, int((x1 - x0) / CELL)), max(1, int((y1 - y0) / CELL))
    cell = lambda p: (min(nx - 1, max(0, int((p[0] - x0) / CELL))), min(ny - 1, max(0, int((p[1] - y0) / CELL))))
    inner = [x0 + WALKER, y0 + WALKER, x1 - WALKER, y1 - WALKER]     # the walls hold a walker off by the same width
    free = lambda i, j: inner[0] <= x0 + (i + .5) * CELL <= inner[2] and inner[1] <= y0 + (j + .5) * CELL <= inner[3] and \
        not any(b[0] < x0 + (i + .5) * CELL < b[2] and b[1] < y0 + (j + .5) * CELL < b[3] for b in blocked)
    seen = set()
    s = cell(start)
    if not free(*s):          # the door cell itself may touch a grown footprint: start from the nearest free cell
        cand = sorted(((i, j) for i in range(max(0, s[0] - 4), min(nx, s[0] + 5)) for j in range(max(0, s[1] - 4), min(ny, s[1] + 5)) if free(i, j)),
                      key=lambda c: abs(c[0] - s[0]) + abs(c[1] - s[1]))
        if not cand:
            return list(goals)
        s = cand[0]
    stack = [s]
    seen.add(s)
    while stack:
        i, j = stack.pop()
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            q = (i + di, j + dj)
            if 0 <= q[0] < nx and 0 <= q[1] < ny and q not in seen and free(*q):
                seen.add(q)
                stack.append(q)
    out = []
    for g in goals:
        c = cell(g)
        near = [(c[0] + a, c[1] + b) for a in (-2, -1, 0, 1, 2) for b in (-2, -1, 0, 1, 2)]
        if not any(q in seen for q in near):
            out.append(g)
    return out


def solve(props, bounds, geo):
    """-> (new prop list: every `place` turned into at/h, problems [(index, message)])."""
    out = [dict(p) for p in props]
    problems = []
    rooms = {p["id"]: Room(p) for p in out if p.get("type") == "room" and "place" not in p and p.get("at")}
    placed = {}          # id -> (prop, footprint, geo)
    pending = []
    for i, p in enumerate(out):
        if "place" in p or p.get("atop"):
            pending.append(i)
            continue
        if p.get("type") == "room" or not p.get("at"):
            continue
        g = geo(p["type"], p)
        placed[p["id"]] = (p, footprint(p["at"], p.get("h") or 0, g["size"]), g)
    for i in pending:
        p = out[i]
        if "place" not in p:
            continue                                       # atop: the set builder stands it on its host
        pl = p.pop("place") or {}
        try:
            at, h = _solve_one(p, pl, bounds, geo, rooms, placed)
        except PlaceError as e:
            problems.append((i, str(e)))
            continue
        p["at"], p["h"] = [round(at[0], 1), round(at[1], 1)], round(h, 1)
        placed[p["id"]] = (p, footprint(p["at"], p["h"], geo(p["type"], p)["size"]), geo(p["type"], p))
    return out, problems


def _target(ref, placed, rooms, what):
    if isinstance(ref, (list, tuple)) and len(ref) >= 2:
        return {"at": list(ref[:2]), "box": [ref[0], ref[1], ref[0], ref[1]]}
    rid = str(ref).split(".")[0]
    if rid in placed:
        p, box, g = placed[rid]
        return {"at": p["at"], "box": box, "h": p.get("h") or 0, "g": g, "id": rid}
    if rid in rooms:
        return {"room": rooms[rid], "at": rooms[rid].at, "box": rooms[rid].box, "id": rid}
    raise PlaceError(f"{what}: '{ref}' names no prop placed before this one (placed: {', '.join(placed) or 'none'}; rooms: {', '.join(rooms) or 'none'})")


def _solve_one(p, pl, bounds, geo, rooms, placed):
    known = {"against", "near", "face", "middle", "side", "gap", "in", "turn"}
    bad = [k for k in pl if k not in known]
    if bad:
        raise PlaceError(f"place: unknown key '{bad[0]}' (valid: {', '.join(sorted(known))})")
    g = geo(p["type"], p)
    d, w = g["size"][0], g["size"][1]
    gap = float(pl.get("gap", 1))
    try:
        turn = float(pl.get("turn", 0))
    except (TypeError, ValueError):
        raise PlaceError(f"place.turn: '{pl.get('turn')}' is not a number of degrees")
    room = None
    if pl.get("in") is not None:
        if pl["in"] not in rooms:
            raise PlaceError(f"place.in: '{pl['in']}' is not a room (rooms: {', '.join(rooms) or 'none'})")
        room = rooms[pl["in"]]
    against = pl.get("against")
    wall = None
    tgt_ag = None
    if against is not None:
        rid, _, side = str(against).partition(".")
        if rid in rooms:
            if side not in SIDES:
                raise PlaceError(f"place.against: '{against}': a room's wall is {', '.join(rid + '.' + s for s in SIDES)}")
            room, wall = rooms[rid], side
        else:
            tgt_ag = _target(against, placed, rooms, "place.against")
    near = _target(pl["near"], placed, rooms, "place.near") if pl.get("near") is not None else None
    face = _target(pl["face"], placed, rooms, "place.face") if pl.get("face") is not None else None
    if room is None:
        for t in (near, face, tgt_ag):
            if t and "room" not in t:
                for r in rooms.values():
                    if _inside([t["at"][0], t["at"][1], t["at"][0], t["at"][1]], r.box):
                        room = r
                        break
            if room:
                break
    area = room.box if room else list(bounds)
    cands = []          # (score, at, h)
    if wall:
        mid, h, ax, half = room.wall(wall)
        off = d / 2 + .6
        inward = _rot(1, 0, h)
        span = half - w / 2 - .6
        k = -span
        while k <= span + 1e-6:
            at = [mid[0] + ax[0] * k + inward[0] * off, mid[1] + ax[1] * k + inward[1] * off]
            cands.append((at, h, k))
            k += 2
    elif tgt_ag:
        th = tgt_ag.get("h", 0)
        tg = tgt_ag.get("g")
        td = tg["size"][0] / 2 if tg else 0
        fwd, lat = _rot(1, 0, th), _rot(0, 1, th)
        tw = tg["size"][1] / 2 if tg else 0
        for k in [x * 2 for x in range(-int(tw / 2) - 1, int(tw / 2) + 2)]:
            at = [tgt_ag["at"][0] + fwd[0] * (td + d / 2 + gap) + lat[0] * k, tgt_ag["at"][1] + fwd[1] * (td + d / 2 + gap) + lat[1] * k]
            cands.append((at, th, k))
    elif near:
        nb = near["box"]
        cx, cy = (nb[0] + nb[2]) / 2, (nb[1] + nb[3]) / 2
        for k in range(16):
            a = 2 * math.pi * k / 16
            ux, uy = math.cos(a), math.sin(a)
            # the distance from the target's middle to just outside its box along this direction, plus our own half size
            ex = (nb[2] - nb[0]) / 2 / max(abs(ux), 1e-6)
            ey = (nb[3] - nb[1]) / 2 / max(abs(uy), 1e-6)
            h0 = math.degrees(a) + 180
            r = min(ex, ey)
            while _overlap(footprint([cx + ux * r, cy + uy * r], h0, g["size"]), nb, gap - 1e-6) and r < 400:
                r += .5                                         # out from the target until this one's turned footprint clears it
            cands.append(([cx + ux * r, cy + uy * r], h0, k))
    elif pl.get("middle"):
        cx, cy = (area[0] + area[2]) / 2, (area[1] + area[3]) / 2
        for dx in (0, -6, 6, -12, 12):
            for dy in (0, -6, 6, -12, 12):
                cands.append(([cx + dx, cy + dy], 0, 0))
    else:
        for x in range(int(area[0] + d / 2 + 2), int(area[2] - d / 2 - 2), 4):
            for y in range(int(area[1] + w / 2 + 2), int(area[3] - w / 2 - 2), 4):
                cands.append(([x, y], 0, 0))
    if not cands:
        raise PlaceError(f"place: {p['id']} ({p['type']}) has nowhere to go")

    def score(c):
        at, h, k = c
        s = 0.0
        if near:
            nb = near["box"]
            fp = footprint(at, h, g["size"])
            gx = max(nb[0] - fp[2], fp[0] - nb[2], 0)
            gy = max(nb[1] - fp[3], fp[1] - nb[3], 0)
            s += math.hypot(gx, gy) * 4 + math.hypot(at[0] - near["at"][0], at[1] - near["at"][1]) * .2
            if pl.get("side") in ("left", "right") and "h" in near:
                lat = _rot(0, 1, near["h"])
                v = (at[0] - near["at"][0]) * lat[0] + (at[1] - near["at"][1]) * lat[1]
                s += 0 if (v > 0) == (pl["side"] == "left") else 500
        if pl.get("middle"):
            s += abs(k) * 1.5 if wall else math.hypot(at[0] - (area[0] + area[2]) / 2, at[1] - (area[1] + area[3]) / 2)
        if not near and not pl.get("middle"):
            s += abs(k) * .01                                     # a plain `against`: the middle of the wall first
        return s

    door = room.door() if room else None
    why = {}
    for c in sorted(cands, key=score):
        at, h, _ = c
        if face:
            h = math.degrees(math.atan2(face["at"][1] - at[1], face["at"][0] - at[0]))
        h = (h + turn) % 360 if turn else h
        fp = footprint(at, h, g["size"])
        if not _inside(fp, area, .5 if room else 1):
            why.setdefault("outside", 0)
            why["outside"] += 1
            continue
        hit = next((pid for pid, (_, b, _) in placed.items() if _overlap(fp, b, gap - 1e-6)), None)
        if hit:
            why[f"on {hit}"] = why.get(f"on {hit}", 0) + 1
            continue
        if door and _overlap(fp, [door[0] - 9, door[1] - 9, door[0] + 9, door[1] + 9]):
            why["in the doorway"] = why.get("in the doorway", 0) + 1
            continue
        trial = dict(p, at=at, h=h)
        if room and door:
            blocked = [[b[0] - WALKER, b[1] - WALKER, b[2] + WALKER, b[3] + WALKER] for (_, b, _) in placed.values()] + \
                      [[fp[0] - WALKER, fp[1] - WALKER, fp[2] + WALKER, fp[3] + WALKER]]
            # every prop must still be reachable from the door: its front, or any side a step past its grown box (a chair
            # faces its table, so its front is tucked in; a person comes to it from the side)
            lost = []
            for (q, b, gg) in list(placed.values()) + [(trial, fp, g)]:
                pts = [f for f in [_front_point(q, gg)] + _sides(b) if f and _inside([f[0], f[1], f[0], f[1]], area)]
                if pts and len(_reachable(blocked, area, door, pts)) == len(pts):
                    lost.append(q["id"])
            if lost:
                why[f"cuts off {lost[0]} from the door"] = why.get(f"cuts off {lost[0]} from the door", 0) + 1
                continue
        return at, h
    reasons = "; ".join(f"{n} {k}" for k, n in sorted(why.items(), key=lambda kv: -kv[1])[:4])
    raise PlaceError(f"place: no spot for {p['id']} ({p['type']}, {d:g} x {w:g}) {'in ' + room.id if room else 'on the set'}: "
                     f"{len(cands)} tried ({reasons})")
