"""Round 4 (engine-r4, 21 Nov 2026): the problems the lead saw in the round-2 example renders of demo-cams, demo-street and
demo-worlds, each measured on the film (docs/gaps.md R4-1 .. R4-7). Pixel measures run anywhere (no stored hashes)."""
from __future__ import annotations

import io
import statistics
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_film import ROOT, fm  # noqa: E402

FILMS = ROOT / "films"


@pytest.fixture(scope="module")
def cat():
    pytest.importorskip("playwright.sync_api")
    return fm.catalog()


def _page(name, cat):
    film = fm.Film(FILMS / name)
    spec, probs, ex, steps = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    html = fm.page_html("r4", fm.plugin_files(film.plugins), film.library, spec, True)
    return film, spec, ex, steps, html


def _times(t0, t1, every=.25, inset=.1):
    out, t = [], t0 + inset
    while t < t1 - inset + 1e-9:
        out.append(round(t, 3)); t += every
    return out


# the camera an edit shows at t (a blend row names its blend camera), then the frame's own view
CAM_JS = """const C = window.__COMPILED, W = C.world, f = PM.film; window.__seek(clip, t);
  const rows = (C.edits || {})[clip] || C.cfg.edits[clip]; let name = null; for (const [t0, n] of rows) if (t >= t0 - 1e-9) name = n;
  const c = C.cams[name].at(t);"""

# R4-1. A tree's trunk (from its foot half way up to its top: the canopy is above) or any tall narrow piece drawn behind
# a head, rising past the head's top on screen and reaching down into the head, reads as growing out of it. Every
# person whose head is in the frame, in every shot after the opening.
TALL_JS = """([clip, t]) => { """ + CAM_JS + """
  return f.inView(c, vb => { const res = [], F = W.at(t), ctx = { base: W.base, view: { yaw: YAW, pitch: PITCH }, t };
    const V = camBasis(c.yaw, Math.max(.5, Math.min(89.5, c.pitch))).V, depth = v => V[0] * v[0] + V[1] * v[1] + V[2] * v[2];
    const tall = b => { const d = [0, 1, 2].map(k => b[1][k] - b[0][k]); return d[2] >= 12 && d[2] >= 3 * Math.max(d[0], d[1]); };
    const drawn = new Set(window.__SHOWNP.filter(q => !q.actor && q.owner).map(q => q.owner));
    for (const id of Object.keys(W.actors)){ const q = W.pose(id, t); if (q.off || !f.HAS_FACE.includes(W.actors[id].ch.kind)) continue;
      const an = W.actors[id].ch.anchors(q, { base: W.base }), r = (an.top[2] - an.head[2]) / 1.25;
      const fp = [[r, 0, 0], [-r, 0, 0], [0, r, 0], [0, -r, 0], [0, 0, r], [0, 0, -r]].map(d => [an.head[0] + d[0], an.head[1] + d[1], an.head[2] + d[2]]).map(v => P(...v));
      const xs = fp.map(v => v[0]), ys = fp.map(v => v[1]), fb = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
      if (fb[2] < vb[0] || fb[0] > vb[0] + vb[2] || fb[3] < vb[1] || fb[1] > vb[1] + vb[3]) continue;     // the head not in the frame
      const hw = fb[2] - fb[0], hh = fb[3] - fb[1];
      for (const o of drawn){ const inst = W.props[o]; if (inst.cutaway) continue;
        const tp = inst.type === 'tree' ? (inst.anchors(inst.state0 || {}) || {}).top : null;
        const trunk = tp ? [[[tp[0] - 1, tp[1] - 1, W.base], [tp[0] + 1, tp[1] + 1, W.base + .5 * (tp[2] - W.base)]]] : [];
        const pieces = inst.type === 'tree' ? trunk : (f.placedBuild(W, F, inst, ctx) || { parts: [] }).parts.filter(p => p.box && !p.flat).flatMap(p => p.pieces && p.pieces.length ? p.pieces : [p.box]);
        for (const b of pieces.filter(tall)){
          if (depth([(b[0][0] + b[1][0]) / 2, (b[0][1] + b[1][1]) / 2, (b[0][2] + b[1][2]) / 2]) >= depth(an.head)) continue;   // in front of the head
          const pts = []; for (const x of [0, 1]) for (const y of [0, 1]) for (const z of [0, 1]) pts.push(P(b[x][0], b[y][1], b[z][2]));
          const sx = pts.map(v => v[0]), sy = pts.map(v => v[1]);
          if (Math.min(...sx) < fb[2] + .35 * hw && Math.max(...sx) > fb[0] - .35 * hw && Math.min(...sy) < fb[1] && Math.max(...sy) > fb[1] + .25 * hh){ res.push([o, id]); break; } } } }
    return res; }); }"""


@pytest.mark.parametrize("name", ["demo-cams"])   # one film for now: stage 2 runs it in that film's job (docs/gaps.md Z4)
def test_no_trunk_grows_out_of_a_head_in_any_shot(cat, name):
    """(R4-1; demo-cams round 2, 4.0 / 9.9 / 11.5 s) tree2's trunk ran straight up behind Mira's head in every two-shot of
    the cut. The edit's tall-behind-a-head rule (P56) judged every shot, but only a piece running past the head's top AND
    its bottom on screen; the trunk's foot, hidden behind her, ended inside her head (its drawn bottom 180, her head
    173-182), so it passed. Every shot the edit chose (not the opening, not a pin: the author's), every 0.25 s, every
    head in the frame: no tall piece rises past the head's top and reaches a quarter of the way into it, within 0.35 of
    its width each side."""
    film, spec, ex, steps, html = _page(f"{name}.yaml", cat)
    bad = []
    with fm.Page(html) as p:
        for s in ex["cut"]:
            if s["idiom"] in ("establish", "pin"):        # a pin is the author's shot: the edit names its objections (the fence, P67)
                continue
            for t in _times(s["t0"], s["t1"]):
                for hit in p.pg.evaluate(TALL_JS, ["cut", t]):
                    bad.append((t, s["camera"], *hit))
    assert bad == [], bad[:6]


# R4-2. Rex's jump, as the cut shows it: his back's rise on screen over its place at rest (the same pose with no jump, the
# same camera), as a share of his drawn height at rest, at the highest frame the cut shows him whole.
JUMP_JS = """([clip, t, id]) => { """ + CAM_JS + """
  const q = W.pose(id, t), an = W.actors[id].ch.anchors(q, { base: W.base }), an0 = W.actors[id].ch.anchors(Object.assign({}, q, { jump: 0, squash: 0 }), { base: W.base });
  return f.inView(c, vb => { const a = P(...an.chest), a0 = P(...an0.chest), top0 = P(...an0.top), g0 = P(an0.top[0], an0.top[1], W.base);
    const r = f.bodyRect(W, id, t), whole = r[0] > vb[0] && r[2] < vb[0] + vb[2] && r[1] > vb[1] && r[3] < vb[1] + vb[3];
    return { jump: q.jump || 0, whole, rise: (a0[1] - a[1]) / (g0[1] - top0[1]) }; }); }"""


def test_rex_leaps_clear_of_the_ground_in_the_demo_cams_cut(cat):
    """(R4-2; demo-cams round 2, 9.9 s) Rex's jump read as a crouch: his body rose 7.2 (a third of his height: the
    human default), his legs folded under him, and from the two-shot's 31-degree camera his back rose 0.28 of his drawn
    height. Every frame of the jump the cut shows (1/24 s), with Rex whole in the frame: at the highest, his back is
    drawn at least 0.45 of his height above its place at rest."""
    film, spec, ex, steps, html = _page("demo-cams.yaml", cat)
    hop = [s for s in steps if s["who"] == "rex" and s["do"] == "jump"]
    assert len(hop) == 1, hop
    t0, t1 = hop[0]["start"], hop[0]["end"]
    best = (0, None)
    with fm.Page(html) as p:
        t = t0
        while t < t1:
            m = p.pg.evaluate(JUMP_JS, ["cut", round(t, 4), "rex"])
            if m["whole"] and m["rise"] > best[0]:
                best = (m["rise"], round(t, 3))
            t += 1 / 24
    assert best[0] >= .45, best


def test_the_demo_cams_hand_blend_cuts_nobody_by_the_frame_edge(cat):
    """(R4-3; demo-cams hand edit, round 2, 5.0 s) the blend from the glide into Mira's MCU drew Sam cut in half by the
    right edge (the MCU put Mira on the right third, Sam beside her past it). Measured on the rendered frame (each
    actor drawn alone on magenta), every 0.25 s from the blend's start to the next cut: nobody touches the left, right or
    top edge four samples in a row (1 s; a push-in may move someone out across an edge), up to nine tenths of the blend
    (then it is the MCU the author framed; a person's legs may leave by the bottom of a close or medium frame).
    cams2: the film now cuts into the MCU and its blend is the push-in on Sam past Mira's shoulder (sam_ots_in): the
    test judges the hand edit's first blend, whichever it is."""
    film, spec, ex, steps, html = _page("demo-cams.yaml", cat)
    rows = spec["edits"]["hand"]
    i = next(k for k, r in enumerate(rows) if len(r) > 2 and "blend" in r[2])
    t0, t1 = rows[i][0], rows[i + 1][0]
    cut = {}
    with fm.Page(html) as p:
        b = rows[i][2]["blend"]
        ts = [t for t in _times(t0, t1) if (t - t0) / b < .9]       # the blend's way; its last tenth is the author's MCU
        for t in ts:
            for m in fm.measure_frame(p.pg, "hand", t):
                if m["shoulder"]:                                       # an over-the-shoulder's shoulder is meant to be cut
                    continue
                e = set(m["edges"]) - ({"bottom"} if m["person"] and m["tight"] else set())
                if e:
                    cut.setdefault(m["id"], []).append(t)
    held = []
    for who, xs in cut.items():
        runs, r = [], [xs[0]]
        for a, b in zip(xs, xs[1:]):
            if b - a < .3:
                r.append(b)
            else:
                runs.append(r); r = [b]
        runs.append(r)
        held += [(who, r[0], r[-1]) for r in runs if len(r) >= 4]
    assert held == [], held


def _row_band(im):
    """-> the height (share of the frame) of the pale band along the top: rows whose median colour is at least 28 brighter
    (sum of R, G, B) than the ground's median just below (rows at 8-14% of the height), counted down from the top."""
    W, H = im.size
    px = im.load()
    med = lambda y: [statistics.median(px[x, y][k] for x in range(0, W, 6)) for k in range(3)]
    ref = [statistics.median(v) for v in zip(*[med(y) for y in range(int(H * .08), int(H * .14), 3)])]
    n = 0
    for y in range(0, int(H * .08)):
        m = med(y)
        if sum(m) - sum(ref) >= 28:
            n = y + 1
        else:
            break
    return n / H


def test_no_pale_band_along_the_top_of_the_frame_in_demo_cams(cat):
    """(R4-4; demo-cams round 2: wide and blend frames, hand 3.2 / 13.5 s) a pale band along the top edge: the horizon sat
    just above the frame's top (0.9-2.5% of its height) and the haze strip drawn on it (1.5% above to 4% below) spilled
    into the frame. The paper gate (page magenta) never saw it: the band is the haze, drawn. Measured on the frame:
    rows from the top whose median colour is 28 or more brighter than the ground's just below: under 0.4% of the height.
    Both edits, every 0.5 s."""
    from PIL import Image
    film, spec, ex, steps, html = _page("demo-cams.yaml", cat)
    bad = []
    with fm.Page(html) as p:
        D = p.pg.evaluate("() => window.__COMPILED.world.duration")
        for clip in ("hand", "cut"):
            for t in _times(0, D, .5):
                p.pg.evaluate("([n, t]) => window.__seek(n, t)", [clip, t])
                b = _row_band(Image.open(io.BytesIO(p.pg.screenshot())).convert("RGB"))
                if b > .004:
                    bad.append((clip, t, round(b, 4)))
    assert bad == [], bad[:8]


# R4-5. An animal's or a person's feet drawn inside the outline of a nearer prop they do not stand in (a planter): they
# read as standing on it. The prop's box corners on screen (its convex outline), the feet the lowest paw or shoe.
ON_PROP_JS = """([clip, t]) => { """ + CAM_JS + """
  const F = W.at(t), ctx = { base: W.base, view: { yaw: YAW, pitch: PITCH }, t }, out = [];
  return f.inView(c, vb => { const V = camBasis(c.yaw, Math.max(.5, Math.min(89.5, c.pitch))).V, depth = v => V[0] * v[0] + V[1] * v[1] + V[2] * v[2];
    const drawn = new Set(window.__SHOWNP.filter(q => !q.actor && q.owner).map(q => q.owner));
    const hull = pts => { pts = pts.slice().sort((a, b) => a[0] - b[0] || a[1] - b[1]); const cr = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
      const lo = [], up = []; for (const p of pts){ while (lo.length > 1 && cr(lo[lo.length - 2], lo[lo.length - 1], p) <= 0) lo.pop(); lo.push(p); }
      for (const p of pts.slice().reverse()){ while (up.length > 1 && cr(up[up.length - 2], up[up.length - 1], p) <= 0) up.pop(); up.push(p); }
      return lo.slice(0, -1).concat(up.slice(0, -1)); };
    const inside = (h, p) => h.every((a, i) => { const b = h[(i + 1) % h.length]; return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) >= 0; });
    for (const id of Object.keys(W.actors)){ const q = W.pose(id, t); if (q.off || (q.sit || 0) > .05) continue;
      const an = W.actors[id].ch.anchors(q, { base: W.base }), feet = Object.keys(an).filter(k => /^paw_|^foot_/.test(k)).map(k => an[k]);
      if (!feet.length) continue;
      const low = feet.map(v => P(...v)).sort((a, b) => b[1] - a[1])[0];
      if (!(low[0] > vb[0] && low[0] < vb[0] + vb[2] && low[1] > vb[1] && low[1] < vb[1] + vb[3])) continue;
      for (const o of drawn){ const inst = W.props[o]; if (inst.cutaway || inst.type !== 'flower_bed') continue;
        const b = f.placedBuild(W, F, inst, ctx); if (!b) continue;
        const boxes = b.parts.filter(p => p.box && !p.flat).map(p => p.box); if (!boxes.length) continue;
        const lo = [0, 1, 2].map(k => Math.min(...boxes.map(x => x[0][k]))), hi = [0, 1, 2].map(k => Math.max(...boxes.map(x => x[1][k])));
        if (q.x > lo[0] && q.x < hi[0] && q.y > lo[1] && q.y < hi[1]) continue;                          // really in it
        if (depth([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2]) <= depth([q.x, q.y, W.base])) continue;   // behind them
        const pts = []; for (const x of [lo[0], hi[0]]) for (const y of [lo[1], hi[1]]) for (const z of [lo[2], hi[2]]) pts.push(P(x, y, z));
        if (inside(hull(pts), low)) out.push([id, o]); } }
    return out; }); }"""


def test_rex_is_never_drawn_standing_on_a_nearer_planter_in_demo_cams(cat):
    """(R4-5; demo-cams hand edit, round 2, 3.2 s: the blend into Mira's MCU) Rex's feet were drawn on the top edge of the
    near planter (bed1), so he read as standing on it. Both edits, every 0.25 s: nobody's lowest foot or paw is drawn
    inside the outline of a nearer flower bed they are not in."""
    film, spec, ex, steps, html = _page("demo-cams.yaml", cat)
    bad = []
    with fm.Page(html) as p:
        D = p.pg.evaluate("() => window.__COMPILED.world.duration")
        for clip in ("hand", "cut"):
            for t in _times(0, D):
                for hit in p.pg.evaluate(ON_PROP_JS, [clip, t]):
                    bad.append((clip, t, *hit))
    assert bad == [], bad[:6]


# R4-6. A shop's sign text on screen: the sign anchor, the text along the facade (a char 0.62 of its size 7 wide), the
# band 34-44 up; the poles (lamp posts, traffic lights) drawn over it measured by hiding them.
SIGNS_JS = """([clip, t]) => { """ + CAM_JS + """
  const out = [];
  return f.inView(c, vb => { for (const [id, inst] of Object.entries(W.props)){ if (inst.type !== 'shop_front' || !(window.__SHOWN || []).some(k => k.startsWith(id + '#'))) continue;
      const a = inst.anchors(inst.state0 || {}), s = a.sign, w = a.window, d = [w[0] - s[0], w[1] - s[1]], n = Math.hypot(...d) || 1, u = [d[0] / n, d[1] / n];
      const half = String((inst.params || {}).sign || '').length * 7 * .31, z0 = W.base + 35, z1 = W.base + 43;
      const pts = [-half, half].flatMap(k => [z0, z1].map(z => P(s[0] + u[0] * k, s[1] + u[1] * k, z)));
      const sx = pts.map(v => v[0]), sy = pts.map(v => v[1]);
      out.push([id, (Math.min(...sx) - vb[0]) / vb[2], (Math.min(...sy) - vb[1]) / vb[3], (Math.max(...sx) - vb[0]) / vb[2], (Math.max(...sy) - vb[1]) / vb[3]]); }
    return out; }); }"""


@pytest.mark.parametrize("name", ["demo-street"])   # one film for now: stage 2 runs it in that film's job (docs/gaps.md Z4)
def test_no_pole_is_drawn_across_a_shop_sign(cat, name):
    """(R4-6; demo-street round 2, 1.2 s and 5.5 s) the opening wide drew lamp2's post across BAKERY and the traffic
    light's pole split CAFE. Measured on the frame: each shop sign's text box (its inner 90% along the word), drawn with
    and without the street's poles (lamp posts, traffic lights): under 4% of its pixels change. Every shot of the cut,
    every 0.5 s."""
    from PIL import Image, ImageChops
    film, spec, ex, steps, html = _page(f"{name}.yaml", cat)
    bad, seen = [], 0
    with fm.Page(html) as p:
        poles = p.pg.evaluate("() => Object.entries(window.__COMPILED.world.props).filter(([k, i]) => ['lamp_post', 'traffic_light'].includes(i.type)).map(([k]) => k)")
        assert poles, "no poles in demo-street: the test proves nothing"
        for s in ex["cut"]:
            for t in _times(s["t0"], s["t1"], .5):
                p.pg.evaluate("() => { window.__HIDEPROPS = []; }")
                signs = p.pg.evaluate(SIGNS_JS, ["cut", t])
                full = Image.open(io.BytesIO(p.pg.screenshot())).convert("RGB")
                p.pg.evaluate("([n, t, h]) => { window.__HIDEPROPS = h; window.__seek(n, t); }", ["cut", t, poles])
                bare = Image.open(io.BytesIO(p.pg.screenshot())).convert("RGB")
                p.pg.evaluate("([n, t]) => { window.__HIDEPROPS = []; window.__seek(n, t); }", ["cut", t])
                W, H = full.size
                for sid, x0, y0, x1, y1 in signs:
                    x0, x1 = x0 + .05 * (x1 - x0), x1 - .05 * (x1 - x0)          # the word's inner 90% (a lantern clipping an end letter's edge is let off)
                    box = (max(0, int(x0 * W)), max(0, int(y0 * H)), min(W, int(x1 * W)), min(H, int(y1 * H)))
                    if box[2] - box[0] < 8 or box[3] - box[1] < 4:
                        continue
                    seen += 1
                    d = ImageChops.difference(full.crop(box), bare.crop(box)).convert("L").point(lambda v: 255 if v > 30 else 0)
                    share = sum(1 for v in d.getdata() if v) / (d.width * d.height)
                    if share > .04:
                        bad.append((t, s["camera"], sid, round(share, 3)))
    assert seen >= 6, f"only {seen} signs measured"
    assert bad == [], bad[:6]


# R4-7. A prop sliced by the top edge of the frame just above a person's head (a lamp's base in a close-up, a stub hanging
# into the frame over the bubble). The prop's drawn parts on screen; the head as in TALL_JS.
TOP_JS = """([clip, t, who]) => { """ + CAM_JS + """
  const F = W.at(t), ctx = { base: W.base, view: { yaw: YAW, pitch: PITCH }, t }, out = [];
  return f.inView(c, vb => { const drawn = new Set(window.__SHOWNP.filter(q => !q.actor && q.owner).map(q => q.owner));
    for (const id of who){ const q = W.pose(id, t); if (q.off) continue;
      const an = W.actors[id].ch.anchors(q, { base: W.base }), r = (an.top[2] - an.head[2]) / 1.25;
      const fp = [[r, 0, 0], [-r, 0, 0], [0, r, 0], [0, -r, 0], [0, 0, r], [0, 0, -r]].map(d => P(an.head[0] + d[0], an.head[1] + d[1], an.head[2] + d[2]));
      const xs = fp.map(v => v[0]), ys = fp.map(v => v[1]), fb = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)], hw = fb[2] - fb[0], hh = fb[3] - fb[1];
      if (fb[1] < vb[1] || fb[3] > vb[1] + vb[3]) continue;
      for (const o of drawn){ const inst = W.props[o]; if (inst.cutaway) continue;
        const b = f.placedBuild(W, F, inst, ctx); if (!b) continue;
        for (const p of b.parts.filter(p => p.box && !p.flat)){ const pts = []; for (const x of [0, 1]) for (const y of [0, 1]) for (const z of [0, 1]) pts.push(P(p.box[x][0], p.box[y][1], p.box[z][2]));
          const sx = pts.map(v => v[0]), sy = pts.map(v => v[1]), x0 = Math.min(...sx), x1 = Math.max(...sx), y0 = Math.min(...sy), y1 = Math.max(...sy);
          if (y0 < vb[1] && y1 > vb[1] && y1 - vb[1] < 1.5 * hh && y1 < fb[1] && fb[1] - y1 < 1.5 * hh && x0 < fb[2] + hw && x1 > fb[0] - hw && x1 - x0 < 4 * hw){ out.push([o, id]); break; } } } }
    return out; }); }"""


@pytest.mark.parametrize("name", ["demo-worlds"])   # one film for now: stage 2 runs it in that film's job (docs/gaps.md Z4)
def test_no_prop_hangs_into_the_frame_over_a_head(cat, name):
    """(R4-7; demo-worlds round 2, 6.3 s) the close-up of Nana's line had the lamp's dark base sliced by the frame's top edge
    right over her bubble. Every shot after the opening, every 0.25 s, for its subject: no prop's part (under 4 head widths
    wide) hangs into the frame from its top edge as a stub (under 1.5 head heights of it showing) with its drawn bottom
    within 1.5 head heights above the head and over it (within a head width each side)."""
    film, spec, ex, steps, html = _page(f"{name}.yaml", cat)
    bad = []
    with fm.Page(html) as p:
        for s in ex["cut"]:
            if s["idiom"] == "establish" or not s["subject"]:
                continue
            for t in _times(s["t0"], s["t1"]):
                for hit in p.pg.evaluate(TOP_JS, ["cut", t, s["subject"].split(" + ")]):
                    bad.append((t, s["camera"], *hit))
    assert bad == [], bad[:6]


# R4-8. Two people drawn over each other with no depth between them: the nearer one's head over the other's shins or
# feet (standing on her toes), or overlapping bodies whose feet are drawn level (pressed into each other). Each body
# as the middle 60% of its drawn box (feet to the top of the head, as wide as the body is drawn).
PAIR_JS = """([clip, t]) => { """ + CAM_JS + """
  return f.inView(c, vb => { const V = camBasis(c.yaw, Math.max(.5, Math.min(89.5, c.pitch))).V, out = [];
    const ppl = Object.keys(W.actors).filter(id => f.HAS_FACE.includes(W.actors[id].ch.kind) && !W.pose(id, t).off && !(W.pose(id, t).fade < .5) && !((W.pose(id, t).walk || 0) > .1)).map(id => {
      const r = f.bodyRect(W, id, t), ft = P(...W.pos(id, t, 0)), tp = P(...W.pos(id, t, 1)), cx = (r[0] + r[2]) / 2, hw = (r[2] - r[0]) * .3, q = W.pose(id, t);
      return { id, r: [cx - hw, tp[1], cx + hw, ft[1]], foot: ft[1], top: tp[1], h: ft[1] - tp[1], d: V[0] * q.x + V[1] * q.y }; })
      .filter(o => o.r[2] > vb[0] && o.r[0] < vb[0] + vb[2] && o.r[3] > vb[1] && o.r[1] < vb[1] + vb[3]);
    for (let i = 0; i < ppl.length; i++) for (let j = i + 1; j < ppl.length; j++){ const [n, fa] = ppl[i].d > ppl[j].d ? [ppl[i], ppl[j]] : [ppl[j], ppl[i]];
      if ((W.pose(n.id, t).sit || 0) > .5 || (W.pose(fa.id, t).sit || 0) > .5) continue;
      const w = Math.min(n.r[2], fa.r[2]) - Math.max(n.r[0], fa.r[0]), hh = Math.min(n.r[3], fa.r[3]) - Math.max(n.r[1], fa.r[1]);
      if (w <= 0 || hh <= 0) continue;
      const H = Math.max(n.h, fa.h);
      if (n.top > fa.foot - .3 * fa.h && n.top < fa.foot + .05 * fa.h) out.push(['on the toes of', n.id, fa.id]);
      else if (Math.abs(n.foot - fa.foot) < .06 * H && w > .25 * Math.min(n.r[2] - n.r[0], fa.r[2] - fa.r[0])) out.push(['pressed into', n.id, fa.id]); }
    return out; }); }"""


@pytest.mark.parametrize("leo", ["130, 66", "125, 70"], ids=["as-staged", "round-2-mark"])
def test_nobody_stands_on_toes_or_is_pressed_into_someone_in_demo_life(tmp_path, cat, leo):
    """(R4-8; demo-life round 2, 5.6 s and 17.8 s) from the high two-shot Leo's head was drawn over Mira's shins: he read as
    standing on her toes; in the closing shot, from behind him at eye level, his body overlapped her leg with both pairs
    of feet drawn level: pressed into her. The overlap rule (P36) lets a pair off while they talk (a two-shot) and
    judges a small actor only past 0.6 of the tallest's height. Every shot after the opening, every 0.25 s, each pair of
    people standing still in the frame (one walking past reads as passing): the nearer's head is not drawn from 0.3 of the other's height above their feet to
    just below them, and overlapping bodies (a quarter of the narrower's width) do not have feet drawn level (within 0.06
    of the taller's height). As staged (Leo stops at [130, 66]) and with round 2's mark ([125, 70], where the edit must
    find other angles: the rule itself, not the restage, is what is measured)."""
    text = (FILMS / "demo-life.yaml").read_text()
    assert "to: [130, 66]}" in text
    f = tmp_path / "demo-life.yaml"
    f.write_text(text.replace("to: [130, 66]}", f"to: [{leo}]}}", 1))
    film = fm.Film(f)
    spec, probs, ex, steps = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    html = fm.page_html("r4", fm.plugin_files(film.plugins), film.library, spec, True)
    bad = []
    with fm.Page(html) as p:
        for s in ex["cut"]:
            if s["idiom"] == "establish":
                continue
            for t in _times(s["t0"], s["t1"]):
                for hit in p.pg.evaluate(PAIR_JS, ["cut", t]):
                    bad.append((t, s["camera"], *hit))
    assert bad == [], bad[:6]


# R4-9. A prop on the ground drawn with its top at the bottom edge of a raised piece behind it (a tree's crown, open below):
# it reads as hanging from it. The front prop's top on screen from 0.25 of its own drawn height up into the piece to 0.08
# under its bottom edge, across a third of its width.
HANG_JS = """([clip, t]) => { """ + CAM_JS + """
  const F = W.at(t), ctx = { base: W.base, view: { yaw: YAW, pitch: PITCH }, t }, out = [];
  return f.inView(c, vb => { const V = camBasis(c.yaw, Math.max(.5, Math.min(89.5, c.pitch))).V, depth = v => V[0] * v[0] + V[1] * v[1] + V[2] * v[2];
    const drawn = [...new Set(window.__SHOWNP.filter(q => !q.actor && q.owner).map(q => q.owner))].map(o => W.props[o]).filter(i => !i.cutaway);
    const scr = b => { const pts = []; for (const x of [0, 1]) for (const y of [0, 1]) for (const z of [0, 1]) pts.push(P(b[x][0], b[y][1], b[z][2]));
      return [Math.min(...pts.map(v => v[0])), Math.min(...pts.map(v => v[1])), Math.max(...pts.map(v => v[0])), Math.max(...pts.map(v => v[1]))]; };
    const pieces = inst => { const b = f.placedBuild(W, F, inst, ctx); return b ? b.parts.filter(p => p.box && !p.flat).flatMap(p => p.pieces && p.pieces.length ? p.pieces : [p.box]) : []; };
    for (const a of drawn){ const pa = pieces(a); if (!pa.length || Math.min(...pa.map(b => b[0][2])) > W.base + 1) continue;     // on the ground
      const lo = [0, 1, 2].map(k => Math.min(...pa.map(b => b[0][k]))), hi = [0, 1, 2].map(k => Math.max(...pa.map(b => b[1][k]))), A = scr([lo, hi]), ah = A[3] - A[1];
      if (A[2] < vb[0] || A[0] > vb[0] + vb[2] || A[3] < vb[1] || A[1] > vb[1] + vb[3]) continue;
      const da = depth([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2]);
      for (const b of drawn){ if (b === a || b.type !== 'tree') continue; const all = pieces(b);
        for (const pb of all){ if (pb[0][2] < W.base + 8) continue;                                                            // a raised piece: a crown
          const fp = (pb[1][0] - pb[0][0]) * (pb[1][1] - pb[0][1]), under = all.filter(o => o !== pb && o[1][2] <= pb[0][2] + .5).reduce((s, o) => s + Math.max(0, Math.min(o[1][0], pb[1][0]) - Math.max(o[0][0], pb[0][0])) * Math.max(0, Math.min(o[1][1], pb[1][1]) - Math.max(o[0][1], pb[0][1])), 0);
          if (under >= .5 * fp) continue;                                                                                       // a counter's top: its cupboard is under it
          if (depth([(pb[0][0] + pb[1][0]) / 2, (pb[0][1] + pb[1][1]) / 2, (pb[0][2] + pb[1][2]) / 2]) >= da) continue;           // behind the prop
          const B = scr(pb), w = Math.min(A[2], B[2]) - Math.max(A[0], B[0]);
          if (w > .33 * (A[2] - A[0]) && A[1] > B[3] - .25 * ah && A[1] < B[3] + .08 * ah){ out.push([a.id, b.id]); break; } } } }
    return out; }); }"""


@pytest.mark.parametrize("name", ["demo-life"])   # one film for now: stage 2 runs it in that film's job (docs/gaps.md Z4)
def test_no_prop_is_drawn_hanging_from_a_crown_behind_it(cat, name):
    """(R4-9; demo-life round 2, 17.8 s) in the closing shot the mailbox's top touched the tree's crown behind it on screen,
    (its flag up into it), so it read as hanging from the tree. Every shot of the cut, every 0.25 s: no prop standing on
    the ground has its drawn top from 0.25 of its height up into a raised piece behind it (8 or more up, under half of
    it over the prop's own lower pieces: a crown, not a counter's top) to 0.08 under its bottom edge, across a third of
    its width."""
    film, spec, ex, steps, html = _page(f"{name}.yaml", cat)
    bad = []
    with fm.Page(html) as p:
        for s in ex["cut"]:
            for t in _times(s["t0"], s["t1"]):
                for hit in p.pg.evaluate(HANG_JS, ["cut", t]):
                    bad.append((t, s["camera"], *hit))
    assert bad == [], bad[:6]


# cams2 cuts from the glide to the two-shot (glide screen -0.3) and moved the demo's blend to a push-in on Sam: a blend that
# turns from the glide swept Rex over the edge (docs/gaps.md cams2-3). The fixture puts round 4's blend back itself.
ROUND4_BLEND = [("screen: [-0.3, 0], hide: [tree2, rock, bed2]}", "hide: [tree2, rock, bed2]}"),
                ("[1.9, pair, {exact: true}], [6.6, sam_ots, {exact: true}], [7.6, sam_ots_in, {blend: 1.0}]", "[1.9, mira_mcu, {blend: 4.4}], [6.6, sam_ots, {exact: true}]")]


@pytest.mark.parametrize("old,new,why", [
    pytest.param("at: [10, 170], facing: sam}", "at: [24, 158], facing: sam}", "standing on",           # Rex where round 2 had him
                 marks=pytest.mark.xfail(strict=True, reason="docs/gaps.md R4-5b: his planter tangency falls in the blend's first tenth (the author's glide), which the judge leaves out; the restage cheats bed2 out")),
    ("size: MCU, screen: [-0.33, 0]}", "size: MCU, screen: [0.33, 0]}", "by the frame edge"),          # round 2's MCU (Sam cut)
], ids=["rex-on-a-planter", "sam-cut-by-the-edge"])
def test_check_refuses_a_blend_that_stands_someone_on_a_prop_or_holds_them_cut(tmp_path, cat, old, new, why):
    """(R4-3, R4-5; docs/gaps.md C6g) a blend was judged by its turn speed only. demo-cams with one round-2 setting put
    back: check refuses the hand edit's blend from the glide to Mira's MCU, saying why."""
    text = (FILMS / "demo-cams.yaml").read_text()
    for o, n in ROUND4_BLEND:          # round 4's blend from the glide into Mira's MCU, as the film had it (cams2 cuts there)
        assert o in text, o
        text = text.replace(o, n, 1)
    assert old in text
    f = tmp_path / "film.yaml"
    f.write_text(text.replace(old, new, 1))
    _, probs, _, _ = fm.check_film(fm.Film(f), cat=cat, measure=False)
    assert any("the blend from glide to mira_mcu" in p and why in p for p in probs), probs


def test_two_copies_of_bin_film_share_one_browser():
    """(docs/gaps.md R4-10) the full suite under xdist had 50 errors 'It looks like you are using Playwright Sync API inside
    the asyncio loop': test_film.py, test_film_cams.py and test_worlds.py each load bin/film as their own module, each
    kept its own sync_playwright, and a worker running tests of two files started a second one while the first was open.
    Two module copies of bin/film, each opening a page: no error, and one browser."""
    pytest.importorskip("playwright.sync_api")
    import importlib.machinery
    import importlib.util
    mods = []
    for name in ("film_copy_a", "film_copy_b"):
        loader = importlib.machinery.SourceFileLoader(name, str(ROOT / "bin" / "film"))
        mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
        loader.exec_module(mod)
        mods.append(mod)
    a, b = (m._browser() for m in mods)
    assert a is b


def test_a_push_in_past_one_shoulder_keeps_that_shoulder(cat):
    """(cams2) demo-cams' hand blend from sam_ots to sam_ots_in, both past Mira's shoulder: the blend camera had no
    shoulder (only an over_shoulder preset had one), so Mira's shoulder, cut by the bottom edge as it is meant to be,
    was judged as a person cut by the frame. A blend between two shots over the same shoulder keeps it."""
    film, spec, ex, steps, html = _page("demo-cams.yaml", cat)
    rows = spec["edits"]["hand"]
    i = next(k for k, r in enumerate(rows) if len(r) > 2 and "blend" in r[2])
    t = rows[i][0] + rows[i][2]["blend"] / 2
    with fm.Page(html) as p:
        boxes = p.pg.evaluate("([n, t]) => window.__faceBoxes(n, t)", ["hand", t])
    assert {b["id"]: b["shoulder"] for b in boxes}.get("mira") is True, boxes


def test_a_prop_the_camera_hides_is_never_cut_by_its_frame_edge(tmp_path, cat):
    """(cams2; G5) the edge-crop rule judged every prop, drawn or not: demo-cams' pinned over-the-shoulder shot hides the
    bench behind Sam's legs (hide: [bench]), and the edit still objected "the bench bench cut by the frame edge". With
    the bench shown again the objection is there; hidden, it is not."""
    text = (FILMS / "demo-cams.yaml").read_text()
    shown = "turn: 36, pitch: 18, screen: [-0.33, 0]}"
    hid = "turn: 36, pitch: 18, screen: [-0.33, 0], hide: [bench]}"
    assert hid in text
    faults = {}
    for name, t in (("hidden", text), ("shown", text.replace(hid, shown, 1))):
        f = tmp_path / f"{name}.yaml"
        f.write_text(t)
        _, probs, ex, _ = fm.check_film(fm.Film(f), cat=cat, measure=False)
        faults[name] = [x for r in ex["cut"] if r["camera"] == "sam_ots" for x in r.get("faults") or []]
    assert any("bench bench cut by the frame edge" in x for x in faults["shown"]), faults
    assert not any("bench" in x for x in faults["hidden"]), faults
