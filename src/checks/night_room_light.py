"""check: night_room_light (G3, docs/gaps.md W26). A room at night or dusk takes the night too: in a keyframe that
shows both, the room's floor away from its lit lamps is about as dark as the ground outside (at most 1.25x its
luminance at night, 1.6x at dusk), never lit like day. Measured on the drawn still: the median of sample points on
the floor (60 units or more from a lit lamp) against the median of points on the ground outside the room."""
NAME = "night_room_light"
KIND = "check"
TIER = "G3"
DOC = "a room at night or dusk is dark away from its lamps"

POINTS = """() => { const W = window.__COMPILED.world, E = W.env; if (!E || (E.dark || 0) < .5 || !(E.rooms || []).length) return null;
  const lamps = Object.values(W.props).filter(p => (p.type === 'lamp' || p.type === 'lamp_post') && ((W.at(0).states[p.id] || {}).power || 0) > .5).map(p => p.at);
  const [bx0, by0, bx1, by1] = W.bounds, inn = [], out = [];
  for (let x = bx0 - 40; x <= bx1 + 40; x += 6) for (let y = by0 - 40; y <= by1 + 40; y += 6){
    const i = E.indoor(x, y);
    if (i){ if (lamps.every(l => Math.hypot(l[0] - x, l[1] - y) >= 60) && E.rooms.some(r => { const dx = x - r.X, dy = y - r.Y, u = dx * r.c + dy * r.s, v = -dx * r.s + dy * r.c; return Math.abs(u) <= r.U - 6 && Math.abs(v) <= r.V - 6; })) inn.push([x, y, W.base]); }
    else if (!E.rooms.some(r => { const dx = x - r.X, dy = y - r.Y, u = dx * r.c + dy * r.s, v = -dx * r.s + dy * r.c; return Math.abs(u) <= r.U + 14 && Math.abs(v) <= r.V + 14; })) out.push([x, y, W.base]); }
  return { inn, out, dark: E.dark }; }"""


def run(ctx):
    pg = ctx.page()
    sg = pg.evaluate("() => window.__STYLE_GATE || null") or {}
    mode = sg.get("night_room_light", "default")
    if mode == "skip":
        return []
    pts = pg.evaluate(POINTS)
    if not pts or not pts["inn"] or not pts["out"]:
        return []
    lim = 1.25 if pts["dark"] >= .9 else 1.6
    M = ctx.measure
    for t in ctx.keyframes():
        im = ctx.still(t)
        w, h = im.size

        def med(ps):
            v = sorted(M.lum(M.mean(im, (int(x) - 1, int(y) - 1, int(x) + 2, int(y) + 2)))
                       for x, y in pg.evaluate(M.TO_PX, ps) if 2 <= x < w - 2 and 2 <= y < h - 2)
            return (v[len(v) // 2], len(v)) if v else (None, 0)
        ctx.seek(t)
        (fl, nf), (ou, no) = med(pts["inn"]), med(pts["out"])
        if nf >= 6 and no >= 6 and fl > ou * lim + .01:
            msg = (f"the room is lit like day at {t:.1f} s: its floor away from the lamps is {fl / max(ou, 1e-3):.1f}x as bright as "
                   f"the ground outside (at most {lim}x at {'night' if lim < 1.5 else 'dusk'})")
            if mode == "warn":
                ctx.warn(msg)
                return []
            return [msg]
    return []
