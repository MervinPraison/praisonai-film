"""The judge (docs/gaps.md PJ): what is ON SCREEN, measured on drawn stills, never on the scene model.

The rules in src/rules/*.js and the gate's G1/G2 checks judge the scene (footprints, boxes, poses). In round 3 every
gated film passed while the full-size review logged 46 faults, and G2's interpenetration rule caught 0 of park-day's 4
overlaps: they exist only on screen. The judge draws a few stills per shot as an ID PASS (src/stage.js idBuffer): each
actor and prop in one flat colour of its own, each face's features in a second one, no ink filter, no grade, no
antialiasing, with the view zoomed out (ZOOM) so what the frame cuts off is drawn round it. Then it counts pixels.

Passes per still: full (as drawn), faces (only the faces' features, nothing in front), props (no actors), and one solo
pass per actor. The judge's checks (src/checks/judge_*.py, tier `judge`) read them through JudgeCtx.frame(t).

The judge is a referee, not a coach: the automatic edit (bin/film check, picture_faults) consults the `frame` tier
only, so it can never be tuned against these numbers (tests/test_judge.py asserts the edit is the same with the judge's
checks on and off). Run: bin/film judge FILM [--edit NAME] [--at T,T,...] [--json].
"""
from __future__ import annotations

import io
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import film_gate as gate                       # noqa: E402

ZOOM = 1.5                  # the id pass sees 1.5x the frame's width and height: the frame is the middle 2/3
SIZE = (1440, 810)          # the id pass's page: the frame inside it is 960 x 540
G_BODY, G_FACE, B_ID = 128, 200, 77

CSS = """() => { if (document.getElementById('pm-idbuf')) return; const s = document.createElement('style'); s.id = 'pm-idbuf';
  s.textContent = `html.pmidbuf, html.pmidbuf body { background: #000 !important; }
  html.pmidbuf #fig { background: #000 !important; } html.pmidbuf #art { filter: none !important; }
  html.pmidbuf #pm-over, html.pmidbuf #card { visibility: hidden !important; }
  html.pmidbuf #fig > :not(#art):not(#fdefs) { visibility: hidden !important; }
  .pmid, .pmid * { fill: var(--c) !important; stroke: var(--c) !important; opacity: 1 !important; fill-opacity: 1 !important;
    stroke-opacity: 1 !important; filter: none !important; shape-rendering: crispEdges !important; mask: none !important; }
  .pmid [fill="none"] { fill: none !important; } .pmid [stroke="none"] { stroke: none !important; }
  .pmid [opacity="0"], .pmid [opacity="0.00"], .pmid [opacity="0.000"] { visibility: hidden !important; }
  .pmid .pmface, .pmid .pmface * { fill: var(--f) !important; stroke: var(--f) !important; }
  .pmid .pmface [fill="none"] { fill: none !important; } .pmid .pmface [stroke="none"] { stroke: none !important; }
  .pmfo, .pmfo * { visibility: hidden !important; } .pmfo .pmface, .pmfo .pmface * { visibility: visible !important; }`;
  document.head.appendChild(s); }"""

# a see-through shape (glasses' lenses, a fading prop, a shadow glaze: opacity or fill-opacity under .5) is left out, not
# painted solid in its owner's colour
SEE_THROUGH = r"""() => { for (const el of document.querySelectorAll('#art .pmid, #art .pmid *')){
  const o = parseFloat(el.getAttribute('opacity')), fo = parseFloat(el.getAttribute('fill-opacity')), f = el.getAttribute('fill') || '';
  if (o < .5 || (fo < .5 && !(parseFloat(el.getAttribute('stroke-width')) > 0 && el.getAttribute('stroke') && el.getAttribute('stroke') !== 'none')) || f === 'transparent' || /rgba\([^)]*,\s*0?\.[0-4]\d*\)/.test(f))
    el.style.visibility = 'hidden'; } }"""
SEEK = """([n, t, o]) => { document.documentElement.classList.add('pmidbuf'); window.__IDBUF = o; window.__seek(n, t); (""" + SEE_THROUGH + """)(); }"""
END = """([n, t]) => { document.documentElement.classList.remove('pmidbuf'); window.__IDBUF = null; }"""

# at t: each actor on the page (faceBoxes in the id pass's zoomed view), the lines being said, the ids' order
INFO = """([n, t, o]) => { document.documentElement.classList.add('pmidbuf'); window.__IDBUF = o;
  const fb = window.__faceBoxes(n, t), W = window.__COMPILED.world;
  const says = (window.__STEPS || []).filter(s => s.do === 'say' && s.start <= t && t <= s.end).map(s => s.who);
  const actors = Object.keys(W.actors).map(id => { const q = W.pose(id, t); let H = W.actors[id].H || 30;
    return { id, x: q.x, y: q.y, H, off: !!q.off, kind: W.actors[id].ch.kind, sit: q.sit || q.seat || q.sitOn || null }; });
  const parts = (window.__SHOWNP || []).filter(p => p.box && !p.actor && p.owner).map(p => ({ owner: p.owner, box: p.box, flat: !!p.flat, key: p.key }));
  const types = Object.fromEntries(Object.entries(W.props).map(([id, p]) => [id, p.type || '']));
  return { faces: fb, says, actors, parts, types }; }"""


def decode(img):
    """PIL RGB image of an id pass -> (ids, face): 8-bit "L" images (PIL only: the hosts' venvs have no numpy). ids: the
    object's index, 0 = nothing (black, or a colour no object has); face: 255 on a face's features."""
    from PIL import ImageChops
    r, g, b = img.convert("RGB").split()
    ok = ImageChops.multiply(b.point(lambda v: 255 if v == B_ID else 0), g.point(lambda v: 255 if v in (G_BODY, G_FACE) else 0))
    from PIL import Image
    return Image.composite(r, Image.new("L", r.size, 0), ok), ImageChops.multiply(g.point(lambda v: 255 if v == G_FACE else 0), ok)


# pixel arithmetic on "L" images (masks are 0/255)
def eq(im, i):
    return im.point(lambda v: 255 if v == i else 0)


def both(*ms):
    from PIL import ImageChops
    out = ms[0]
    for m in ms[1:]:
        out = ImageChops.multiply(out, m)
    return out


def minus(a, b):
    from PIL import ImageChops
    return ImageChops.subtract(a, b)


def count(m) -> int:
    return m.histogram()[255]


def hist(im, mask) -> dict:
    """{id: pixels} of an id image under a mask (0 left out)."""
    return {i: n for i, n in enumerate(im.histogram(mask=mask.point(lambda v: 255 if v else 0).convert("1"))) if n and i}


def rows(m):
    """(top, bottom) of a mask's pixels, or None."""
    b = m.getbbox()
    return (b[1], b[3]) if b else None


class Frame:
    """One still's id passes, decoded ("L" images). rect: the film's frame inside the pass (x0, y0, x1, y1); inside: its mask."""

    def __init__(self, t, keys, info, full, face, faces_ids, props, solo, size):
        from PIL import Image
        self.t, self.keys, self.info = t, keys, info
        self.full, self.face, self.faces_ids, self.props, self.solo = full, face, faces_ids, props, solo
        W, H = size
        fw, fh = W / ZOOM, H / ZOOM
        self.rect = (int(round((W - fw) / 2)), int(round((H - fh) / 2)), int(round((W + fw) / 2)), int(round((H + fh) / 2)))
        self.inside = Image.new("L", size, 0)
        self.inside.paste(255, self.rect)
        self.frame_px = (self.rect[2] - self.rect[0]) * (self.rect[3] - self.rect[1])
        # __faceBoxes maps the camera's own frame onto the whole page: into the id pass's zoomed view, the frame is rect
        x0, y0 = self.rect[:2]
        for f in info["faces"]:
            b = f["box"]
            f["box"] = [int(round(x0 + b[0] / ZOOM)), int(round(y0 + b[1] / ZOOM)), int(round(x0 + b[2] / ZOOM)), int(round(y0 + b[3] / ZOOM))]

    def idx(self, key):
        """The colour index (R) of an actor or prop id, or None when it was never drawn."""
        return self.keys.index(key) + 1 if key in self.keys else None

    def key(self, i):
        return self.keys[i - 1] if 0 < i <= len(self.keys) else None

    def actor(self, aid):
        return next((a for a in self.info["actors"] if a["id"] == aid), None)

    def face_box(self, aid):
        return next((f for f in self.info["faces"] if f["id"] == aid), None)

    def mask(self, aid, inside=True):
        """An actor's own pixels drawn alone (its solo pass), in the frame only unless inside=False."""
        i = self.idx(aid)
        if i is None or aid not in self.solo:
            return None
        m = eq(self.solo[aid], i)
        return both(m, self.inside) if inside else m


class JudgeCtx:
    """A gate Ctx (bin/film_gate.py) plus the id passes. frame(t) is computed once per (edit, t)."""

    J = sys.modules[__name__]                 # the pixel helpers, for the checks (jc.J.eq, jc.J.count, ...)

    def __init__(self, ctx):
        self.ctx = ctx
        self._frames: dict = {}
        self._page = None

    def __getattr__(self, k):
        return getattr(self.ctx, k)

    def page(self):
        if self._page is None:
            film = self.ctx.pre()[0]
            spec = self.ctx.post()[1]
            fm = self.ctx.fm
            html = fm.page_html(spec.get("title", film.name), fm.plugin_files(film.plugins), film.library, spec, True)
            p = fm.Page(html, SIZE)
            p.__enter__()
            self.ctx._pages["judge"] = p           # closed with the gate's pages
            p.pg.evaluate(CSS)
            self._page = p.pg
        return self._page

    def _shot(self, pg, mode, aid=None):
        from PIL import Image
        import film_chromium
        edit, t = self._cur
        pg.evaluate(SEEK, [edit, t, {"mode": mode, "id": aid, "zoom": ZOOM}])
        return decode(Image.open(io.BytesIO(film_chromium.screenshot(pg))))

    def times(self):
        """The stills judged: the gate's keyframes (2-3 per shot), or JUDGE_AT when given (bin/film judge --at)."""
        return list(getattr(self.ctx, "judge_at", None) or self.ctx.keyframes())

    def frame(self, t) -> Frame:
        k = (self.ctx.edit, round(t, 3))
        if k in self._frames:
            return self._frames[k]
        pg = self.page()
        self._cur = (self.ctx.edit, t)
        try:
            info = pg.evaluate(INFO, [self.ctx.edit, t, {"mode": "full", "zoom": ZOOM}])
            full, face = self._shot(pg, "full")
            faces_ids = self._shot(pg, "faces")[0]
            props, _ = self._shot(pg, "props")
            solo = {}
            for a in info["actors"]:
                if not a["off"]:
                    solo[a["id"]] = self._shot(pg, "solo", a["id"])[0]
            keys = pg.evaluate("() => window.__IDKEYS || []")
        finally:
            pg.evaluate(END, [self.ctx.edit, t])
        f = self._frames[k] = Frame(t, keys, info, full, face, faces_ids, props, solo, SIZE)
        return f

    def shot_at(self, t):
        for s in self.ctx.shots():
            if s["t0"] <= t < s["t1"] or (t == s["t1"] and s is self.ctx.shots()[-1]):
                return s
        return None

    def subjects(self, t, fr: Frame) -> list:
        """Who the shot is about at t: the edit's subject and whoever is speaking at t, else every person in the frame."""
        s = self.shot_at(t) or {}
        subj = [x for x in (s.get("subject") or ()) if x]
        says = [x for x in (fr.info["says"] or ()) if x]
        both = list(dict.fromkeys(subj + says))
        if both:
            return both
        return [f["id"] for f in fr.info["faces"] if f.get("person")]


def judge_checks(fm, film=None) -> list:
    cs = gate.load_checks(fm, film)
    return [(n, m) for r in gate.tiers(cs) if r["tier"] == "judge" for n, m in ((n, cs[n]) for n in r["checks"])]


def run(fm, path: Path, edit: str | None = None, at=None, out=print) -> dict:
    """-> {film, edits, seconds, problems: {check: [...]}}: every judge check on every edit (or the one given)."""
    t_all = time.monotonic()
    ctx = gate.Ctx(fm, path, edit or "cut")
    rep = {"film": str(path), "problems": {}, "seconds": None}
    try:
        film0 = fm.Film(path)
        checks = judge_checks(fm, film0)
        edits = [edit] if edit else (list(ctx.post()[0].edits or {}) or ["cut"])
        rep["edits"] = edits
        jc = JudgeCtx(ctx)
        ctx.judge_at = [float(x) for x in at] if at else None
        for e in edits:
            ctx.edit = e
            for n, m in checks:
                got = m.run(jc)
                if got:
                    rep["problems"].setdefault(n, []).extend(f"edit {e}: {x}" for x in got)
    finally:
        ctx.close()
    rep["seconds"] = round(time.monotonic() - t_all, 1)
    for n, ms in rep["problems"].items():
        for x in ms:
            out(f"  [{n}] {x}")
    out(f"judge: {sum(map(len, rep['problems'].values()))} problem(s) in {rep['seconds']} s")
    return rep


def cmd(fm, a) -> int:
    rep = run(fm, a.film, a.edit, at=a.at.split(",") if a.at else None, out=(lambda *x: None) if a.json else print)
    if a.json:
        print(json.dumps(rep, indent=1))
    return 0 if not rep["problems"] else 1


def add_parser(sub):
    s = sub.add_parser("judge", help="measure what is on screen on drawn stills (face hidden, cut by the edge, drawn "
                                     "through, empty frame); never consulted by the automatic edit")
    s.add_argument("film", type=Path)
    s.add_argument("--edit", help="judge only this edit (or cam:NAME); default: every edit of the film")
    s.add_argument("--at", help="judge these times (seconds, comma separated) instead of the keyframes")
    s.add_argument("--json", action="store_true")
    return s
