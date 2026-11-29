"""Measurements on a drawn film page, shared by the tests (tests/test_film.py, tests/test_worlds.py) and the gate's
checks (src/checks/*.py, bin/film gate): one copy of each, so the gate measures exactly what the tests assert.

    FACE_SLOPES_JS   window.__faceSlopes(hc, HB, r, svg, col): a drawn face's brow slope and mouth bend in the face's own
                     screen frame (F1). install(pg) puts it on a page.
    FACE_MEASURE_JS  F1's sweep: every view, heading and tilt the films use, per mood (needs install(pg) first)
    BUBBLE_TAILS_JS  each speech bubble's tail at a time: its length, base and end against the speaker's face (C10)
    bubble_faults    the C10 rule on those rows
    ROAD_JS          walkers off the zebra or on it on red/amber (demo-street round 1)
    lab, lum, mean, hue, face_contrast, skin_fault   colour measures (H13 Monk skin, W26 night rooms)
"""
from __future__ import annotations

import colorsys
import math

FACE_SLOPES_JS = """() => { window.__faceSlopes = (hc, HB, r, svg, col) => {
  // brow: the lowest (inner end height - outer end height) / length of the brows drawn in col (inner = nearer the nose),
  // in the face's own screen frame (U: the head's up as drawn); < 0: the inner end drops (reads angry). mouth: the
  // corners' height over the middle (< 0: the corners turn down). null when not drawn (seen from behind).
  const pts = d => [...d.matchAll(/(-?[\\d.]+) (-?[\\d.]+)/g)].map(m => [+m[1], +m[2]]);
  const at = (v, k) => v.map((x, i) => x + HB[k][i] * r), c = P(...hc), up = P(...at(hc, 'up'));
  const ul = Math.hypot(up[0] - c[0], up[1] - c[1]); if (ul < 1e-6) return { brow: null, mouth: null, n: 0 };
  const U = [(up[0] - c[0]) / ul, (up[1] - c[1]) / ul], S = [-U[1], U[0]], hgt = p => ((p[0] - c[0]) * U[0] + (p[1] - c[1]) * U[1]) / ul;
  const nose = P(...at(hc, 'fw'));
  let brow = null, n = 0, mouth = null, browScreen = null, arch = null;
  const esc = col.replace(/[.*+?^${}()|[\\]\\\\]/g, '\\\\$&');
  for (const m of svg.matchAll(new RegExp('<path d="([^"]*)" fill="none" stroke="' + esc + '"', 'g'))){
    let q = pts(m[1]); if (q.length === 3 && m[1].includes('Q')) q = [q[0], q[2]];   // an arched brow (fk3): its two ends
    if (q.length !== 2) continue;                // a brow is one stroke (a closed mouth has 3 points)
    const a = q[0], b = q[1], len = Math.hypot(b[0] - a[0], b[1] - a[1]) / ul; if (len < .05) continue;
    const da = Math.hypot(a[0] - nose[0], a[1] - nose[1]), db = Math.hypot(b[0] - nose[0], b[1] - nose[1]);
    const [inn, outer] = da < db ? [a, b] : [b, a], s = (hgt(inn) - hgt(outer)) / len;
    // the viewer reads a brow on the screen too: its inner end lower there reads angry though the face frame says level
    // (round 9, fk3: a three-quarter face from a high camera). browScreen: (outer y - inner y) / length, y down.
    const ss = (outer[1] - inn[1]) / (Math.hypot(b[0] - a[0], b[1] - a[1]) || 1);
    const ar = q.length && m[1].includes('Q') ? (hgt(pts(m[1])[1]) - (hgt(a) + hgt(b)) / 2) / 2 : 0;   // arch: the curve's middle over its ends (half the control point's)
    n++; if (brow === null || s < brow) brow = s; if (browScreen === null || ss < browScreen) browScreen = ss; if (arch === null || ar / len < arch) arch = ar / len; }
  const open = svg.match(/<path d="([^"]*)" fill="#7a3434"/);
  if (open){ const q = pts(open[1]).map(p => [(p[0] - c[0]) * S[0] + (p[1] - c[1]) * S[1], hgt(p)]);
    // the corners are the drawn ring's points 0 and 6 (CAST.face: angle 0 and 180 degrees), not the leftmost and rightmost
    // on screen: near profile the ring is foreshortened and its screen extremes are points above or below the corners (R5-5:
    // Priya near profile in street-corner read -0.031 on a happy mouth whose corners are up)
    const ring = q.length === 12, lo = ring ? q[0] : q.reduce((a, p) => p[0] < a[0] ? p : a), hi = ring ? q[6] : q.reduce((a, p) => p[0] > a[0] ? p : a), mid = q.reduce((a, p) => a + p[1], 0) / q.length;
    mouth = (lo[1] + hi[1]) / 2 - mid; }
  else { const m = [...svg.matchAll(/<path d="(M[^"]*)" fill="none" stroke="[^"]*" stroke-width/g)].map(x => pts(x[1])).find(q => q.length === 3);
    if (m) mouth = (hgt(m[0]) + hgt(m[2])) / 2 - hgt(m[1]); }
  return { brow, mouth, n, browScreen, arch }; }; }"""


def install(pg):
    """Put the shared page-side measures on a page (window.__faceSlopes)."""
    pg.evaluate(FACE_SLOPES_JS)


FACE_MEASURE_JS = """(arg) => {
  // every view the films use (yaw all round, pitch eye level to the 47 degree high two-shot), every heading that shows a
  // brow, a few head tilts: measure the drawn brows and mouth in the face's own screen frame (window.__faceSlopes)
  const out = {}, COL = '#123456', EYE = '#654321', r = 40, hc = [0, 0, 60];   // a big head: the path's rounding is noise
  for (const mood of arg.moods) for (const talk of [0, 1]) {
    const R = out[mood + (talk ? ':talk' : '')] = { brow: 1e9, mouth: 1e9, n: 0, worst: null, browScreen: 1e9, arch: 1e9 };
    for (const pitch of [12, 25, 35, 47]) for (let yaw = 0; yaw < 360; yaw += 30) {
      setView(yaw, pitch);
      for (let hd = 0; hd < 360; hd += 30) for (const hp of [0, .15]) {
        const HB = CAST.basis(hd * Math.PI / 180, hp);
        for (const t of talk ? [.05, .17, .3, .44] : [0]) {
          const m = window.__faceSlopes(hc, HB, r, CAST.face(hc, HB, r, { mood, talk, t, browCol: COL, eyeCol: EYE }), COL);
          R.n += m.n;
          if (m.brow !== null && m.brow < R.brow) { R.brow = m.brow; R.worst = { yaw, pitch, hd, hp, what: 'brow' }; }
          if (m.arch !== null && m.arch < R.arch) R.arch = m.arch;
          if (m.browScreen !== null && m.browScreen < R.browScreen) { R.browScreen = m.browScreen; R.sworst = { yaw, pitch, hd, hp }; }
          if (m.mouth !== null && m.mouth < R.mouth) { R.mouth = m.mouth; R.mworst = { yaw, pitch, hd, hp, t }; }
        }
      }
    }
  }
  return out; }"""

BROW_MIN, MOUTH_MIN = -.05, -.005      # F1: a brow's inner end no lower than this, a mouth's corners no lower than this

BUBBLE_TAILS_JS = """([clip, times]) => { const W = window.__COMPILED.world, out = [], s = 1080 / Math.min(innerWidth, innerHeight);
  for (const t of times){ window.__seek(clip, t);
    for (const l of W.lines.filter(l => t >= l.t0 && t < l.t1)){
      const fc = window.__FACES.find(f => f.id === l.who); if (!fc) continue;
      const onScreen = fc.x > 0 && fc.x < innerWidth && fc.y > 0 && fc.y < innerHeight;
      const b = document.querySelector('#pm-over .pm-b[data-who="' + l.who + '"]'); if (!b || !onScreen) continue;
      const tail = document.querySelector('#pm-over .pm-tail[data-who="' + l.who + '"] path');
      const row = { t: +t.toFixed(2), who: l.who, named: !!b.querySelector('b'), tail: null };
      if (tail){ const n = tail.getAttribute('d').match(/-?[\\d.]+/g).map(Number);
        const [x1, y1, tx, ty, x2, y2] = n, mx = (x1 + x2) / 2, my = (y1 + y2) / 2, len = Math.hypot(tx - mx, ty - my) || 1;
        const ux = (tx - mx) / len, uy = (ty - my) / len;
        row.tail = { len: +(len * s).toFixed(1), base: +(Math.abs((x2 - x1) * uy - (y2 - y1) * ux) * s).toFixed(1),
                     toFace: +(Math.hypot(tx - fc.x, ty - fc.y) / fc.r).toFixed(2) }; }
      out.push(row); } }
  return out; }"""


def line_times(pg) -> list:
    """The start, middle and end of every spoken line longer than 0.7 s (where a bubble is judged)."""
    lines = pg.evaluate("() => window.__COMPILED.world.lines.map(l => [l.t0, l.t1])")
    return sorted({round(v, 2) for a, b in lines for v in (a + .3, (a + b) / 2, b - .3) if b - a > .7})


def bubble_faults(rows) -> list:
    """C10 on BUBBLE_TAILS_JS rows (the speaker's face on screen): a tail, a wedge at least 16 px across at 1080p, at most
    220 px long, ending on the speaker's face. Naming the speaker instead is for a speaker off screen only (gap G8, review
    of f13feda: demo-chars 2.8-5.2 s, Mira on screen got a corner box with her name and no tail)."""
    bad = []
    for r in rows:
        tl, where = r["tail"], (r.get("clip"), r["t"], r["who"])
        if tl is None:
            bad.append(where + ("on screen, no tail" + (" (named only)" if r["named"] else " and no name"),))
            continue
        if tl["base"] < 16:
            bad.append(where + (f"edge-on tail: {tl['base']} px across",))
        if tl["len"] > 220:
            bad.append(where + (f"tail {tl['len']} px long",))
        if tl["toFace"] > 1:
            bad.append(where + (f"tail ends {tl['toFace']} face radii from the face",))
    return bad


ROAD_JS = """() => { const W = window.__COMPILED.world, out = [], D = W.duration;
  const zs = Object.entries(W.props).filter(([id, p]) => p.type === 'zebra_crossing'), lights = Object.entries(W.props).filter(([id, p]) => p.type === 'traffic_light').map(([id]) => id);
  for (const [zid, z] of zs){ const a = W.point(zid + '.start', 0), b = W.point(zid + '.end', 0), L = Math.hypot(b[0] - a[0], b[1] - a[1]);
    const u = [(b[0] - a[0]) / L, (b[1] - a[1]) / L], half = (z.width || 26) / 2;
    for (let t = 0; t <= D; t += .1) for (const id of Object.keys(W.actors)){ const q = W.pose(id, t); if (q.off) continue;
      const du = (q.x - a[0]) * u[0] + (q.y - a[1]) * u[1], dv = -(q.x - a[0]) * u[1] + (q.y - a[1]) * u[0];
      if (du < 4 || du > L - 4) continue;                                   // on a pavement (the kerbs are 4 past the bars)
      if (Math.abs(dv) > half) { out.push([+t.toFixed(1), id, 'on the road ' + Math.abs(dv).toFixed(0) + ' from the crossing']); continue; }
      const F = W.at(t); for (const l of lights){ const s = (F.states[l] || {}).signal; const g = typeof s === 'string' ? ({ red: 0, amber: 1, green: 2 })[s] : (s || 0);
        if (g < 1.5) out.push([+t.toFixed(1), id, 'on the crossing while ' + l + ' shows ' + (g < .5 ? 'red' : 'amber')]); } } }
  return out; }"""

TO_PX = """(pts) => { const fig = document.getElementById('fig'), vb = fig.viewBox.baseVal, R = fig.getBoundingClientRect();
  return pts.map(a => { const o = P(...a); return [(o[0] - vb.x) / vb.width * R.width + R.left, (o[1] - vb.y) / vb.height * R.height + R.top]; }); }"""


# ---------- colour ----------
def lab(rgb):
    """sRGB 0-255 -> CIE Lab (D65)."""
    def f(c):
        c /= 255
        return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
    r, g, b = map(f, rgb)
    X, Y, Z = (.4124 * r + .3576 * g + .1805 * b) / .95047, .2126 * r + .7152 * g + .0722 * b, (.0193 * r + .1192 * g + .9505 * b) / 1.08883
    F = lambda t: t ** (1 / 3) if t > .008856 else 7.787 * t + 16 / 116
    return 116 * F(Y) - 16, 500 * (F(X) - F(Y)), 200 * (F(Y) - F(Z))


def hex_rgb(h: str):
    return tuple(int(h[k:k + 2], 16) for k in (1, 3, 5))


def lum(c):
    """Relative luminance of an RGB triple in 0..1."""
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]


def mean(im, box):
    """Mean RGB (0..1) of a crop."""
    from PIL import ImageStat
    return [v / 255 for v in ImageStat.Stat(im.crop(box)).mean]


def hue(rgb):
    return colorsys.rgb_to_hsv(*rgb)[0] * 360


def face_contrast(im, box):
    """WCAG-style contrast of a face crop: its light skin (90th percentile luminance) over its features and ink (10th)."""
    px = sorted(lum([v / 255 for v in q]) for q in im.crop(box).getdata())
    lo, hi = px[len(px) // 10], px[len(px) * 9 // 10]
    return (hi + .05) / (lo + .05), hi


MAGENTA = lambda q: q[0] > 200 and q[1] < 80 and q[2] > 200


def skin_fault(px, published: str, chroma=.95, hue_deg=20, lighter=2):
    """H13: the median colour (CIE Lab) of skin pixels against the published tone: at least `chroma` of its chroma, a
    hue within `hue_deg`, no more than `lighter` L lighter. -> None, or what is wrong."""
    labs = [lab(q) for q in px]
    med = [sorted(v[k] for v in labs)[len(labs) // 2] for k in range(3)]
    pub = lab(hex_rgb(published))
    h = lambda v: math.degrees(math.atan2(v[2], v[1]))
    c, cp = math.hypot(med[1], med[2]), math.hypot(pub[1], pub[2])
    dh = abs((h(med) - h(pub) + 180) % 360 - 180)
    if c < chroma * cp or dh > hue_deg or med[0] > pub[0] + lighter:
        return f"drawn L{med[0]:.0f} C{c:.1f} h{h(med):.0f}, published {published} L{pub[0]:.0f} C{cp:.1f} h{h(pub):.0f}"
    return None
