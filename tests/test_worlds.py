"""Locations and worlds (docs/architecture.md "Locations and worlds"): env presets, backdrops, actor marks, relational
placement, set generators, dressing rules and the Fountain importer. Behaviour, measured on the drawn page.

Run: python3 -m pytest tests/test_worlds.py -k <name> -x   (needs Playwright + Chromium)."""
from __future__ import annotations

import colorsys
import hashlib
import importlib.machinery
import importlib.util
import io
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "films"


def _film_module():
    loader = importlib.machinery.SourceFileLoader("film_cli_worlds", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_cli_worlds", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


fm = _film_module()
sys.path.insert(0, str(ROOT / "bin"))
import film_measure as fmz                     # noqa: E402  measurements shared with the gate (bin/film gate)


@pytest.fixture(scope="module", autouse=True)
def _one_browser_per_module():
    yield
    fm.close_browser()


@pytest.fixture(scope="module")
def cat():
    pytest.importorskip("playwright.sync_api")
    return fm.catalog()


def _film(tmp_path, text, name="film.yaml"):
    f = tmp_path / name
    f.write_text(text)
    return fm.Film(f)


def _check(tmp_path, text, cat=None):
    film = _film(tmp_path, text)
    spec, probs, _, _ = fm.check_film(film, cat=cat, measure=False)
    return spec, probs, film


class _Open:
    """A film's page, opened once: .seek(clip, t) -> the drawn SVG; .shot(clip, t) -> a PIL image; .js(expr, arg)."""

    def __init__(self, film, spec, size=(960, 540)):
        self.html = fm.page_html("w", fm.plugin_files(film.plugins), film.library, spec, True)
        self.size = size

    def __enter__(self):
        self.p = fm.Page(self.html, self.size).__enter__()
        return self

    def __exit__(self, *a):
        self.p.__exit__(*a)

    def js(self, expr, arg=None):
        return self.p.pg.evaluate(expr, arg)

    def seek(self, clip, t):
        return self.js("([n, t]) => { window.__seek(n, t); return document.getElementById('art').innerHTML; }", [clip, t])

    def shot(self, clip, t):
        from PIL import Image
        self.seek(clip, t)
        return Image.open(io.BytesIO(self.p.pg.screenshot())).convert("RGB")


def _open(tmp_path, text, size=(960, 540)):
    spec, probs, film = _check(tmp_path, text)
    assert probs == [], probs
    return _Open(film, spec, size)


_mean = fmz.mean


_hue = fmz.hue


# ---------- old films: not one byte changes when the new keys are absent ----------
def _hash_old_films(root: Path) -> dict:
    """sha256 of the drawn frame (#art + the speech-bubble overlay) of the four old films at a few times. Run against a
    clean export of the base commit to make tests/films/worlds-old-films.json (only when a picture change is meant)."""
    if root.resolve() == ROOT:
        mod = fm
    else:
        fm.close_browser()                                       # one Playwright per thread: this module's browser goes first
        loader = importlib.machinery.SourceFileLoader("film_cli_ref", str(root / "bin" / "film"))
        spec_ = importlib.util.spec_from_loader("film_cli_ref", loader)
        mod = importlib.util.module_from_spec(spec_)
        loader.exec_module(mod)
    ref = json.loads((FIX / "worlds-old-films.json").read_text())["hashes"]
    out = {}
    for key in ref:
        name, clip, t = key.split("|")
        out.setdefault(name, []).append((clip, float(t), key))
    res = {}
    for name, shots in out.items():
        film = mod.Film(root / "films" / f"{name}.yaml")
        spec, probs, _, _ = mod.check_film(film, measure=False)
        assert probs == [], probs
        html = mod.page_html("r", mod.plugin_files(film.plugins), film.library, spec, True)
        with mod.Page(html, (1920, 1080)) as p:
            for clip, t, key in shots:
                h = p.pg.evaluate("""([n, t]) => { window.__seek(n, t); const o = document.getElementById('pm-over');
                  return document.getElementById('art').innerHTML + '|' + (o ? o.innerHTML : ''); }""", [clip, t])
                res[key] = hashlib.sha256(h.encode()).hexdigest()
    if mod is not fm:
        mod.close_browser()
    return res


def test_worlds_old_films_draw_byte_identical_frames():
    """tea-time, park-day, street-corner and miras-letter use none of the new keys: every frame drawn is byte for byte
    the frame the base commit (the fixture's "base": f82b831 since the integrate merge; was ff33ee8) drew, at 10 times across the four films."""
    ref = json.loads((FIX / "worlds-old-films.json").read_text())["hashes"]
    now = _hash_old_films(ROOT)
    assert now == ref, [k for k in ref if now.get(k) != ref[k]]


# ---------- env ----------
KITCHEN = """title: Env
set: kitchen
{env}
props:
  - {{id: lamp, type: lamp, at: [96, 96]}}
cast:
  nana: {{from: nana-rose, at: [88, 50], facing: table}}
action:
  - {{who: nana, do: wave, dur: 2}}
cameras:
  wide: {{preset: master, yaw: 40}}
  map: {{preset: top}}
edits:
  cut: [[0, wide]]
"""

PARK = """title: Env
set: park
{env}
cast:
  ana: {{from: ada, at: [60, 100]}}
action:
  - {{who: ana, do: wave, dur: 3}}
cameras:
  wide: {{preset: master, yaw: 40}}
  low: {{preset: low, who: ana, yaw: 200}}
edits:
  cut: [[0, wide]]
"""


def test_worlds_env_wrong_value_names_the_valid_choices(tmp_path, cat):
    _, probs, _ = _check(tmp_path, KITCHEN.format(env="env: {time: nite, weather: rain}"), cat)
    hit = [p for p in probs if "'nite' is not one of" in p]
    assert hit and all(w in hit[0] for w in ("night", "dusk", "golden", "dawn")), probs
    _, probs, _ = _check(tmp_path, KITCHEN.format(env="env: {time: night, weather: autumn}"), cat)
    assert any("'autumn' is not one of" in p and "rain" in p for p in probs), probs        # a season is not a weather
    _, probs, _ = _check(tmp_path, KITCHEN.format(env="env: {time: night, wind: 3}"), cat)
    assert any("env.wind" in p and "0 (still) to 1" in p for p in probs), probs


def test_worlds_env_grades_the_scene_by_hue_but_never_the_sky(tmp_path):
    """Night shifts the scene's hues (blue outside, warm inside a lit room), not only its brightness; the sky is the
    preset's own gradient and is never under the grade."""
    with _open(tmp_path, PARK.format(env="")) as day:
        a = day.shot("cam:wide", 1)
    with _open(tmp_path, PARK.format(env="env: {time: night}")) as night:
        b = night.shot("cam:wide", 1)
        sky = night.js("""() => { const st = [...document.querySelectorAll('#pm-sky stop')].map(s => s.getAttribute('stop-color'));
          const r = document.querySelector('rect[fill="url(#pm-sky)"]'); let g = r, filtered = false;
          while (g && g.id !== 'art'){ if (g.getAttribute && g.getAttribute('filter') && g.getAttribute('filter').includes('pm-grade')) filtered = true; g = g.parentNode; }
          return {st, filtered}; }""")
    assert sky["st"] == ["#0b1530", "#2c3f6b"] and not sky["filtered"], sky
    box = (330, 300, 630, 450)                                   # the lawn in the middle of the park
    ha, hb = _hue(_mean(a, box)), _hue(_mean(b, box))
    assert 60 < ha < 140 and 170 < hb < 260, (ha, hb)            # green by day, blue at night: a hue shift


def test_worlds_env_night_lights_lamps_and_rooms_glow_warm(tmp_path):
    with _open(tmp_path, KITCHEN.format(env="")) as day:
        p0 = day.js("() => window.__COMPILED.world.at(0).states.lamp.power")
        a = day.shot("cam:wide", 1)
    with _open(tmp_path, KITCHEN.format(env="env: {time: night}")) as night:
        p1 = night.js("() => window.__COMPILED.world.at(0).states.lamp.power")
        b = night.shot("cam:wide", 1)
        halo = night.js("() => document.querySelectorAll('circle[fill=\"url(#pm-halo)\"]').length")
        win = night.js("""() => { const W = window.__COMPILED.world, a = W.props.room.anchors(W.props.room.state0).window, o = P(...a),
          vb = document.getElementById('fig').viewBox.baseVal, R = document.getElementById('fig').getBoundingClientRect();
          return [(o[0] - vb.x) / vb.width * R.width + R.left, (o[1] - vb.y) / vb.height * R.height + R.top]; }""")
        pool = night.js(TO_PX, [[84, 100, night.js("() => window.__COMPILED.world.base")]])[0]
    assert p0 == 0 and p1 == 1 and halo >= 1, (p0, p1, halo)
    # the kitchen floor in the lamp's light: warm under the night (lit inside); away from the lamp it is dark (W26)
    r, g, bl = _mean(b, (int(pool[0]) - 6, int(pool[1]) - 4, int(pool[0]) + 6, int(pool[1]) + 4))
    assert r > bl and _hue([r, g, bl]) < 60, (r, g, bl)
    x, y = int(win[0]), int(win[1])                             # the window seen from inside: the night outside, dark blue
    w0, w1 = _mean(a, (x - 3, y + 6, x + 3, y + 12)), _mean(b, (x - 3, y + 6, x + 3, y + 12))
    assert sum(w1) < sum(w0) * .5 and w1[2] > w1[0], (w0, w1)


NIGHT_ROOM = """title: Env
set: kitchen
{env}
props:
  - {{id: lamp, type: lamp, at: [96, 96]}}
cast:
  nana: {{from: nana-rose, at: [{x}, {y}], facing: [10, 55]}}
action:
  - {{who: nana, do: wave, dur: 2}}
cameras:
  wide: {{preset: master, yaw: 40}}
  face: {{preset: closeup, who: nana}}
edits:
  cut: [[0, wide]]
"""

TO_PX = fmz.TO_PX


_lum = fmz.lum


_face_contrast = fmz.face_contrast


def _night_room(tmp_path, env, x=30, y=20):
    """(floor away from the lamp, floor in the lamp's pool, wall away from the lamp, the ground outside, face contrast,
    face skin luminance) for nana standing at (x, y) in the kitchen with a lamp at (96, 96)."""
    with _open(tmp_path, NIGHT_ROOM.format(env=env, x=x, y=y)) as o:
        o.seek("cam:wide", 1)
        base = o.js("() => window.__COMPILED.world.base")
        pts = o.js(TO_PX, [[60, 25, base], [64, 100, base], [10, 15, base + 34], [60, -40, base]])
        a = o.shot("cam:wide", 1)
        o.seek("cam:face", 1)
        hd = o.js(TO_PX, [o.js("() => window.__COMPILED.world.point('nana.head', 1)")])[0]
        b = o.shot("cam:face", 1)
    m = lambda q: _lum(_mean(a, (int(q[0]) - 4, int(q[1]) - 4, int(q[0]) + 4, int(q[1]) + 4)))
    w, h = b.size
    hx, hy = min(max(int(hd[0]), 60), w - 60), min(max(int(hd[1]), 60), h - 60)
    fc, skin = _face_contrast(b, (hx - 50, hy - 50, hx + 50, hy + 50))
    return m(pts[0]), m(pts[1]), m(pts[2]), m(pts[3]), fc, skin


@pytest.mark.parametrize("time", ["night", "dusk"])
def test_worlds_env_a_room_at_night_is_dark_but_for_the_lamp_and_faces_still_read(tmp_path, time):
    """A room at night (and dusk) takes the night too: its floor and walls away from the lamp are about as dark as the
    ground outside, the lamp's pool is the lit area (brighter, falling off), and a face away from the lamp keeps its
    contrast (skin over features) high enough to read. Before: the whole room drew in the warm lit grade, as by day
    (demo-worlds; docs/gaps.md W26)."""
    floor, pool, wall, outside, fc, skin = _night_room(tmp_path, f"env: {{time: {time}}}")
    dfloor, _, dwall, _, dfc, _ = _night_room(tmp_path, "")
    lim = 1.25 if time == "night" else 1.6                     # dusk is half-dark: the room a little above outside
    assert floor < outside * lim and wall < outside * lim, (floor, wall, outside)
    assert floor < dfloor * .7 and wall < dwall * .7, (floor, dfloor, wall, dwall)
    assert pool > floor * 2.2, (pool, floor)                    # the lamp lights the floor past its drawn pool (falloff)
    assert fc >= 4 and skin > .18, (fc, skin, dfc)               # a face in the dark part of the room still reads


BEHIND_LAMP_JS = """() => { const W = window.__COMPILED.world, E = W.env, c = window.__COMPILED.cams.wide.at(1), V = camBasis(c.yaw, Math.max(.5, Math.min(89.5, c.pitch))).V;
  const n = Math.hypot(V[0], V[1]), v = [-V[0] / n, -V[1] / n], s = [-v[1], v[0]], L = [96, 96], out = [];   // V points to the camera: -V away, behind the lamp
  for (let d = 60; d <= 140; d += 8) for (let a = -60; a <= 60; a += 8){ const x = L[0] + v[0] * d + s[0] * a, y = L[1] + v[1] * d + s[1] * a;
    if (Math.hypot(x - L[0], y - L[1]) < 65 || !E.indoor(x, y) || !E.rooms.some(r => { const dx = x - r.X, dy = y - r.Y, u = dx * r.c + dy * r.s, w = -dx * r.s + dy * r.c; return Math.abs(u) <= r.U - 8 && Math.abs(w) <= r.V - 8; })) continue;
    out.push([x, y, W.base]); }
  return out; }"""


def test_worlds_env_a_lamp_does_not_light_the_floor_behind_it_at_night(tmp_path):
    """(Z3i) A lamp's light falls off on the floor round it, whichever way the camera looks: the floor 65 units or more
    from the lamp, on the far side of it from the camera, is as dark as with no lamp there at all. The lit mask was one
    ellipse from the floor's circle up to above the light, so a lamp standing near the camera lit the floor behind it as
    far as it stood tall on screen: demo-worlds 11.6 s, the floor round the table 1.3x the ground outside (G3
    night_room_light). The lamp's own column (its shade, the wall beside it) is left out: a third of the circle's width.
    A low camera (pitch 14) is where it showed: the lamp tall on screen, the floor behind it short (1.43x median before)."""
    env = "env: {time: night}"
    film = NIGHT_ROOM.format(env=env, x=30, y=20).replace("{preset: master, yaw: 40}", "{preset: master, yaw: 40, pitch: 14}")
    with _open(tmp_path, film) as o:
        o.seek("cam:wide", 1)
        pts = o.js(BEHIND_LAMP_JS)
        lamp = o.js(TO_PX, [[96, 96, o.js("() => window.__COMPILED.world.base")]])[0]
        px = o.js(TO_PX, pts)
        a = o.shot("cam:wide", 1)
        g = o.js(TO_PX, [[96 + 55, 96, 0], [96, 96, 0]])
    col = abs(g[0][0] - g[1][0]) / 3 + 6                        # the lamp's column on screen (and its shade), left out
    with _open(tmp_path, film.replace("props:\n  - {id: lamp, type: lamp, at: [96, 96]}\n", "props: []\n")) as o:
        b = o.shot("cam:wide", 1)
    w, h = a.size
    m = lambda im, q: _lum(_mean(im, (int(q[0]) - 2, int(q[1]) - 2, int(q[0]) + 3, int(q[1]) + 3)))
    keep = [q for q in px if 4 <= q[0] < w - 4 and 4 <= q[1] < h - 4 and q[1] < lamp[1] and abs(q[0] - lamp[0]) > col]
    assert len(keep) >= 6, (len(pts), len(keep))
    r = sorted(m(a, q) / max(m(b, q), 1e-3) for q in keep)
    assert r[len(r) // 2] < 1.08 and r[-1] < 1.25, (r[len(r) // 2], r[-1], len(keep))


def test_worlds_env_rain_never_falls_indoors_and_frames_repeat(tmp_path):
    with _open(tmp_path, KITCHEN.format(env="env: {time: night, weather: rain, wind: .4}")) as o:
        # drops round a camera framing only the room's middle: none; round one well outside: many
        counts = o.js("""() => { const W = window.__COMPILED.world, E = W.env, r = PM.get('env', 'rain'), cam = c => ({ at: () => ({ yaw: 45, pitch: 30, c, e: 12 }) });
          const n = c => { const X = E.frameCtx(W, cam(c), 2.3), p = r.particles(E, X); return ((p.back + p.front).match(/<line/g) || []).length; };
          return [n([60, 55, 3]), n([60, 260, 3])]; }""")
        a1, b1, a2 = o.seek("cam:wide", 1.3), o.seek("cam:wide", 4.1), o.seek("cam:wide", 1.3)
        puddles = o.js("""() => { const W = window.__COMPILED.world, E = W.env, X = E.frameCtx(W, window.__COMPILED.cams.wide, 1);
          return (PM.get('env', 'rain').ground(E, X).match(/<path/g) || []).length; }""")
    assert counts[0] == 0 and counts[1] > 100, counts
    assert a1 == a2 != b1                                         # a frame is a pure function of t; the rain moves
    assert puddles > 0



def test_worlds_env_rain_reads_as_falling_streaks_outdoors_and_through_a_window(tmp_path):
    """(Z3) demo-worlds r3: "rain is not visible anywhere ... nothing falls". A drop fell its 2.4 frame-sizes in .5-.75 s, so
    from one frame to the next it jumped ~2x its own streak: dashes that flicker, never a fall. Now each drop moves no more
    than ~1.3x its streak a frame (the eye joins them into falling rain), the streak is long enough to see, it moves DOWN,
    and a window's glass shows streaks falling down the pane (a camera that sees outside only through glass)."""
    with _open(tmp_path, KITCHEN.format(env="env: {time: night, weather: rain, wind: .4}")) as o:
        r = o.js("""() => { const W = window.__COMPILED.world, E = W.env, R = PM.get('env', 'rain'), dt = 1 / 24;
          const X = E.frameCtx(W, { at: () => ({ yaw: 45, pitch: 30, c: [60, 260, 3], e: 40 }) }, 2.3), e = 40;
          const len = [], fall = [], down = [];
          for (let i = 0; i < 200; i++){ const a = R.drop(E, X, i, 2.3), b = R.drop(E, X, i, 2.3 + dt);
            if (a.k !== b.k) continue;                                  // a new fall: not the same drop
            len.push(Math.hypot(a.b[0] - a.a[0], a.b[1] - a.a[1], a.b[2] - a.a[2]) / e);
            fall.push(Math.hypot(b.a[0] - a.a[0], b.a[1] - a.a[1], b.a[2] - a.a[2]) / e); down.push(b.a[2] < a.a[2]); }
          const q = [[0, 0, 0], [20, 0, 0], [20, 0, 20], [0, 0, 20]], g = t => { const Y = Object.assign({}, X, { t });
            const m = R.glass(E, Y, { pts: q }).match(/pm-rain-glass[^>]*>(.*?)<[/]g>/); return m ? (m[1].match(/<line/g) || []).length : 0; };
          const gy = t => { const Y = Object.assign({}, X, { t }); return R.glass(E, Y, { pts: q }); };
          return { len, fall, down, glass: [g(1.1), g(1.6)], moved: gy(1.1) !== gy(1.1 + dt) }; }""")
    med = lambda v: sorted(v)[len(v) // 2]
    assert len(r["len"]) > 100, len(r["len"])
    assert med(r["len"]) >= .07, med(r["len"])                         # a streak, not a dot
    assert med(r["fall"]) <= 1.3 * med(r["len"]), (med(r["fall"]), med(r["len"]))   # moves about its length a frame
    assert all(r["down"]), "a drop goes up between frames"
    assert min(r["glass"]) >= 8 and r["moved"], r["glass"]


def test_worlds_an_open_mailbox_door_keeps_its_thickness_from_every_side(tmp_path):
    """(Z3) miras-letter r3 12.5 s: "the open door is a flat red ellipse floating beside the pole". The door was one flat
    sheet: from a yaw along its plane it shrank to a line, from near it to a thin disc. Now it is a slab: at every yaw
    (3 degree steps) and pitch 4-40, shut, half open and open, its outline on screen keeps at least 6% of the area it
    has seen face on."""
    with _open(tmp_path, KITCHEN.format(env="")) as o:
        r = o.js("""() => { const M = PM.get('prop', 'mailbox'), p = Object.assign({}, M.params, { at: [0, 0], h: 0 });
          const area = q => { let a = 0; for (let i = 0; i < q.length; i++){ const u = q[i], v = q[(i + 1) % q.length]; a += u[0] * v[1] - v[0] * u[1]; } return Math.abs(a) / 2; };
          const y0 = YAW, p0 = PITCH, out = [];
          for (const door of [0, .5, 1]){ const D = M.door(p, { door, flag: 1, letter: 1 }, { base: 0 }), pts = [...D.inner, ...D.outer];
            let lo = 1e9, hi = 0;
            for (let yaw = 0; yaw < 360; yaw += 3) for (const pitch of [4, 16, 26, 40]){ setCam(yaw, pitch);
              const a = area(hull(pts.map(q => Dv(...q)))); lo = Math.min(lo, a); hi = Math.max(hi, a); }
            out.push([door, lo / hi]); }
          setCam(y0, p0); return out; }""")
    assert all(k >= .06 for _, k in r), r

SCREEN_OF = """(ref) => { const W = window.__COMPILED.world, a = W.point(ref, 0), o = P(...a), fig = document.getElementById('fig');
  const vb = fig.viewBox.baseVal, R = fig.getBoundingClientRect(); return [(o[0] - vb.x) / vb.width * R.width + R.left, (o[1] - vb.y) / vb.height * R.height + R.top]; }"""


def test_worlds_env_snow_lightens_the_tops_outdoors_only(tmp_path):
    """Snow whitens the lit tops outdoors (the picnic table's top: its own wood, not the lawn's colour), drops flakes,
    and changes nothing on a kitchen floor indoors."""
    def top(o):
        x, y = o.js(SCREEN_OF, "picnic.top")
        return int(x), int(y)
    with _open(tmp_path, PARK.format(env="env: {time: day}")) as o:
        a = o.shot("cam:wide", 1)
        x, y = top(o)
    with _open(tmp_path, PARK.format(env="env: {time: day, weather: snow}")) as o:
        b = o.shot("cam:wide", 1)
        flakes = o.js("() => (document.getElementById('art').innerHTML.match(/<circle/g) || []).length")
    box = (x - 4, y - 2, x + 4, y + 2)
    la, lb = sum(_mean(a, box)) / 3, sum(_mean(b, box)) / 3
    assert lb > la + .15 and flakes > 40, (la, lb, flakes)
    with _open(tmp_path, KITCHEN.format(env="env: {time: day, weather: snow}")) as o:
        k = o.shot("cam:wide", 1)
    with _open(tmp_path, KITCHEN.format(env="env: {time: day}")) as o:
        k0 = o.shot("cam:wide", 1)
    floor = (380, 360, 420, 380)                                 # indoors nothing whitens
    assert abs(sum(_mean(k, floor)) - sum(_mean(k0, floor))) < .12, (_mean(k, floor), _mean(k0, floor))


def test_worlds_env_wind_sways_trees_and_seasons_colour_leaves(tmp_path):
    with _open(tmp_path, PARK.format(env="env: {season: autumn, wind: .8}")) as o:
        s1, s2 = o.seek("cam:wide", 1), o.seek("cam:wide", 2)
        cols = o.js("() => Object.values(window.__COMPILED.world.props).filter(i => i.type === 'tree').map(i => i.params.color)")
        grass = o.js("() => window.__COMPILED.world.set.spec.ground.color")
    leaves = ["#e8913a", "#d9612f", "#f2c14e", "#c8452c", "#d4a04a"]
    assert cols and all(c in leaves for c in cols) and grass == "#bcc27f", (cols, grass)
    shear = lambda s: re.findall(r'transform="matrix\(1 0 (-?[\d.]+) 1', s)
    assert shear(s1) and shear(s1) != shear(s2), shear(s1)[:3]
    with _open(tmp_path, PARK.format(env="env: {season: autumn}")) as o:
        assert not shear(o.seek("cam:wide", 1))                  # no wind, no sway
    text = PARK.format(env="env: {season: autumn}").replace("cast:", "props:\n  - {id: tree1, color: '#123456'}\ncast:")
    with _open(tmp_path, text) as o:                             # a film's own colour wins over the season
        assert o.js("() => window.__COMPILED.world.props.tree1.params.color") == "#123456"


def test_worlds_env_one_new_preset_is_one_file(tmp_path):
    """A preset dropped in as a film plugin is a valid env value and is used, with nothing else changed."""
    (tmp_path / "midnight.js").write_text("""PM.define('env', 'midnight', { slot: 'time', doc: 'a test preset',
      sky: ['#010203', '#040506'], grade: { tint: [.2, .2, .9] }, lamps: true, glow: 1, dark: 1 });\n""")
    text = KITCHEN.format(env="env: {time: midnight}").replace("title: Env", "title: Env\nplugins: [midnight.js]")
    spec, probs, film = _check(tmp_path, text)
    assert probs == [], probs
    with _Open(film, spec) as o:
        o.seek("cam:wide", 1)
        st = o.js("() => [...document.querySelectorAll('#pm-sky stop')].map(s => s.getAttribute('stop-color'))")
        p = o.js("() => window.__COMPILED.world.at(0).states.lamp.power")
    assert st == ["#010203", "#040506"] and p == 1


# ---------- backdrop ----------
LOWPARK = """title: Back
set: park
{bd}
cast:
  ana: {{from: ada, at: [60, 100]}}
action:
  - {{who: ana, do: wave, dur: 3}}
cameras:
  low: {{preset: low, who: ana, yaw: 200}}
  map: {{preset: top}}
edits:
  cut: [[0, low]]
"""


def _above_horizon_changed(a, b, yh_px):
    """The share of the frame above the horizon whose pixels differ between two renders (a: without, b: with)."""
    from PIL import ImageChops
    h = max(1, int(yh_px) - 4)
    d = ImageChops.difference(a.crop((0, 0, a.width, h)), b.crop((0, 0, b.width, h))).convert("L").point(lambda v: 255 if v > 30 else 0)
    return sum(1 for v in d.getdata() if v) / (a.width * h)


def test_worlds_backdrop_fills_part_of_an_empty_sky_and_old_films_never_get_one(tmp_path):
    """docs/gaps.md P33: a low shot showed a featureless sky. With a backdrop, bands stand on the horizon: some, not most,
    of what is above it (8%-60%), drawn under the sky's own light (never the paper); without the key, the sky is as before."""
    def render(bd):
        with _open(tmp_path, LOWPARK.format(bd=bd)) as o:
            im = o.shot("cam:low", 1.5)
            yh = o.js("""() => { const H = window.__HORIZON, R = document.getElementById('fig').getBoundingClientRect();
              return (H.y - H.vb[1]) / H.vb[3] * R.height + R.top; }""")
            typ = o.js("() => window.__COMPILED.world.backdrop ? window.__COMPILED.world.backdrop.type : null")
        return im, yh, typ
    a, yh, t0 = render("")
    b, _, t1 = render("backdrop: auto")
    share = _above_horizon_changed(a, b, yh)
    assert t0 is None and t1 == "hills" and yh > 100, (t0, t1, yh)
    assert .08 < share < .6, share


def test_worlds_backdrop_auto_follows_the_ground_and_a_wrong_name_lists_the_choices(tmp_path, cat):
    picks = {}
    for set_name, at in (("park", "[60, 100]"), ("street_corner", "[60, 140]"), ("kitchen", "[88, 50]")):
        text = LOWPARK.format(bd="backdrop: auto").replace("set: park", f"set: {set_name}").replace("at: [60, 100]", f"at: {at}")
        with _open(tmp_path, text) as o:
            picks[set_name] = o.js("() => window.__COMPILED.world.backdrop.type")
    assert picks == {"park": "hills", "street_corner": "skyline", "kitchen": "treeline"}, picks
    _, probs, _ = _check(tmp_path, LOWPARK.format(bd="backdrop: hils"), cat)
    assert any("'hils' is not one of" in p and "hills" in p and "skyline" in p for p in probs), probs


def test_worlds_backdrop_slides_with_the_camera_and_one_new_backdrop_is_one_file(tmp_path):
    """Turning the camera slides the bands (they belong to the world, not the screen); a backdrop dropped in as a film
    plugin is used with nothing else changed."""
    (tmp_path / "dunes.js").write_text("""PM.define('backdrop', 'dunes', { doc: 'a test backdrop', params: { seed: 1, height: 1 },
      bands: p => [{ kind: 'smooth', height: .3, freq: 3, color: '#ff0000' }] });\n""")
    text = LOWPARK.format(bd="backdrop: dunes").replace("title: Back", "title: Back\nplugins: [dunes.js]").replace(
        "  map: {preset: top}", "  turned: {preset: low, who: ana, yaw: 215}")
    spec, probs, film = _check(tmp_path, text)
    assert probs == [], probs
    with _Open(film, spec) as o:
        o.seek("cam:low", 1.5)
        # the same frame and horizon, the camera turned by 0, 0 and 15 degrees: the same bands twice, then slid
        d = o.js("""() => { const W = window.__COMPILED.world, H = window.__HORIZON, c = window.__COMPILED.cams.low.at(1.5);
          const at = yaw => W.backdrop.draw({ frame: H.vb, yh: H.y, c: Object.assign({}, c, { yaw }), t: 1.5 });
          return [at(c.yaw), at(c.yaw), at(c.yaw + 15), W.backdrop.type]; }""")
    assert d[3] == "dunes" and d[0] == d[1] != d[2] and "<path" in d[0]


# ---------- marks ----------
MARKS = """title: Marks
set: park
cast:
  ana: {{from: ada, at: [60, 100]}}
  ben: {{from: leo, at: [40, 60]}}
action:
{steps}
cameras:
  wide: {{preset: master}}
edits:
  cut: [[0, wide]]
"""


def test_worlds_marks_walk_and_sit_where_the_set_says(tmp_path):
    steps = "  - {who: ana, do: walk, to: mark.D}\n  - {who: ben, do: sit, on: mark.A}"
    with _open(tmp_path, MARKS.format(steps=steps)) as o:
        r = o.js("""() => { const W = window.__COMPILED.world, T = W.duration - .05, a = W.pose('ana', T), b = W.pose('ben', T);
          const d = W.point('pond.front', 0), s = W.point('bench.seat_l', 0);
          return [Math.hypot(a.x - d[0], a.y - d[1]), b.sit, Math.hypot(b.x - s[0], b.y - s[1])]; }""")
    assert r[0] < 8 and r[1] > .99 and r[2] < 1, r


def test_worlds_check_refuses_two_actors_on_one_mark_at_once(tmp_path, cat):
    both = "  - {who: ana, do: sit, on: mark.A}\n  - {who: ben, do: sit, on: mark.A}"
    _, probs, _ = _check(tmp_path, MARKS.format(steps=both), cat)
    hit = [p for p in probs if "mark A" in p and "ana and ben" in p or "ben and ana" in p]
    assert hit and "capacity: 1" in hit[0] and "send ben to another mark" in hit[0], probs
    line = int(re.search(r":(\d+):", hit[0]).group(1))
    assert "who: ben" in MARKS.format(steps=both).splitlines()[line - 1]
    apart = "  - {who: ana, do: sit, on: mark.A}\n  - {who: ben, do: sit, on: mark.B}"         # the other seat of the same bench
    _, probs, _ = _check(tmp_path, MARKS.format(steps=apart), cat)
    assert probs == [], probs
    turns = "  - {id: s, who: ana, do: sit, on: mark.A}\n  - {who: ana, do: walk, to: mark.D}\n  - {who: ben, do: sit, on: mark.A, after: prev}"
    _, probs, _ = _check(tmp_path, MARKS.format(steps=turns), cat)                    # one leaves, then the other comes
    assert probs == [], probs
    _, probs, _ = _check(tmp_path, MARKS.format(steps="  - {who: ana, do: walk, to: mark.Q}"), cat)
    assert any("no mark Q" in p and "mark.A" in p for p in probs), probs


def test_worlds_marks_capacity_and_every_library_mark_is_a_real_place(tmp_path, cat):
    text = MARKS.format(steps="  - {who: ana, do: walk, to: mark.C}\n  - {who: ben, do: walk, to: mark.C}").replace("set: park", "set: street_corner") \
        .replace("[60, 100]", "[60, 140]").replace("[40, 60]", "[30, 60]")
    _, probs, _ = _check(tmp_path, text, cat)                                         # the bus stop holds 3
    assert not any("mark C" in p for p in probs), probs
    lib = fm.load_library()["sets"]
    assert all((v or {}).get("marks") for v in lib.values()), [k for k, v in lib.items() if not (v or {}).get("marks")]


# ---------- relational placement ----------
PLACED = """title: Placed
set:
  ground: {{type: floor, kind: tile}}
  bounds: [0, 0, {bx}, {by}]
  base: 3
  props:
    - {{id: room, type: room, at: [{rx}, {ry}], h: 0, width: {w}, depth: {d}, door: right, door_at: {door_at}, window: back}}
{props}
cast:
  ana: {{from: ada, at: room.inside}}
action:
{steps}
cameras:
  wide: {{preset: master}}
edits:
  cut: [[0, wide]]
"""


def _placed(w=100, d=90, door_at=20, props="", steps="  - {who: ana, do: wave}"):
    return PLACED.format(bx=d + 16, by=w + 16, rx=d / 2 + 8, ry=w / 2 + 8, w=w, d=d, door_at=door_at, props=props, steps=steps)


KITCHEN_WORDS = """    - {id: counter, type: counter, place: {against: room.back, middle: true}}
    - {id: stove, type: stove, place: {against: room.back, near: counter}}
    - {id: fridge, type: fridge, place: {against: room.back, near: stove}}
    - {id: table, type: table, place: {middle: true, in: room}}
    - {id: chair1, type: chair, place: {near: table, face: table}}
    - {id: chair2, type: chair, place: {near: table, face: table}}
    - {id: kettle, type: kettle, atop: counter}
    - {id: lamp, type: lamp, place: {against: room.left, near: fridge, face: table}}"""


def test_worlds_place_solves_words_into_coordinates_the_check_accepts(tmp_path, cat):
    steps = "  - {who: ana, do: walk, to: counter.front}\n  - {who: ana, do: sit, on: chair1.seat}"
    spec, probs, film = _check(tmp_path, _placed(props=KITCHEN_WORDS, steps=steps), cat)
    assert probs == [], probs
    P = {p["id"]: p for p in spec["set"]["props"]}
    assert not any("place" in p for p in P.values())
    room_back = 8                                                # the room's inner back face (x), it is at x = d/2 + 8 - d/2
    for pid in ("counter", "stove", "fridge"):
        assert P[pid]["h"] == 0, (pid, P[pid])                    # facing into the room
    assert abs(P["counter"]["at"][0] - (room_back + 13 / 2 + .6)) < .2           # its back on the wall
    assert abs(P["counter"]["at"][1] - 58) < 2                                   # the middle of the wall
    sz = {"counter": 40, "stove": 14, "fridge": 16}
    gap = lambda a, b: abs(P[a]["at"][1] - P[b]["at"][1]) - (sz[a] + sz[b]) / 2
    # each beside the one it is near (the fridge on the counter's far side when the stove's other side is the wall)
    assert -.01 < gap("counter", "stove") < 2.5 and min(gap("stove", "fridge"), gap("counter", "fridge")) < 2.5, (gap("counter", "stove"), gap("stove", "fridge"))
    import math
    for c in ("chair1", "chair2", "lamp"):                       # each chair faces the table; so does the lamp in the corner
        h = math.degrees(math.atan2(P["table"]["at"][1] - P[c]["at"][1], P["table"]["at"][0] - P[c]["at"][0]))
        assert abs((P[c]["h"] - h + 180) % 360 - 180) < 1, (c, P[c], h)


def test_worlds_place_says_why_when_there_is_no_room(tmp_path, cat):
    many = "\n".join(f"    - {{id: f{i}, type: fridge, place: {{against: room.back}}}}" for i in range(9))
    _, probs, _ = _check(tmp_path, _placed(w=60, d=50, props=many), cat)
    hit = [p for p in probs if "no spot for f" in p]
    assert hit and "in room" in hit[0] and "tried" in hit[0], probs
    line = int(re.search(r":(\d+):", hit[0]).group(1))
    assert "type: fridge" in _placed(w=60, d=50, props=many).splitlines()[line - 1]
    _, probs, _ = _check(tmp_path, _placed(props="    - {id: t, type: table, place: {near: nothing}}"), cat)
    assert any("'nothing' names no prop" in p for p in probs), probs


def test_worlds_place_keeps_a_way_from_the_door_to_every_front(tmp_path, cat):
    """A narrow room: a long table in the middle would wall off the counter's front from the door. The solver puts it where
    the counter can still be reached, and a walk from the door to the counter plans."""
    props = """    - {id: counter, type: counter, place: {against: room.back, middle: true}}
    - {id: table, type: table, length: 34, depth: 18, place: {middle: true, in: room}}"""
    spec, probs, _ = _check(tmp_path, _placed(w=56, d=90, door_at=20, props=props, steps="  - {who: ana, do: walk, to: counter.front}"), cat)
    assert probs == [], probs
    t = next(p for p in spec["set"]["props"] if p["id"] == "table")
    assert abs(t["at"][1] - 36) > 3, t                           # not in the very middle, where it walls the room in two


# ---------- generators ----------
GEN = """title: Gen
set: {set}
cast:
  ana: {{from: ada, at: {at}}}
action:
  - {{who: ana, do: walk, to: {to}}}
cameras:
  wide: {{preset: master}}
edits:
  cut: [[0, wide]]
"""


def _props(spec):
    return {p["id"]: p for p in spec["set"]["props"]}


def test_worlds_gen_kitchen_from_its_recipe_repeats_by_seed(tmp_path, cat):
    text = lambda seed, size="small": GEN.format(set=f"{{gen: kitchen, seed: {seed}, size: {size}}}", at="room.inside", to="mark.C")
    a, probs, _ = _check(tmp_path, text(4), cat)
    assert probs == [], probs
    b, _, _ = _check(tmp_path, text(4), cat)
    c, _, _ = _check(tmp_path, text(9), cat)
    P = _props(a)
    assert {"room", "counter", "stove", "fridge", "table", "chair1", "chair2", "kettle"} <= set(P), sorted(P)
    assert not any("place" in p for p in P.values()) and set(a["set"]["marks"]) >= {"A", "B", "C", "D"}
    assert a["set"] == b["set"] and a["set"] != c["set"]                  # the same seed, the same kitchen; another, another
    big, probs, _ = _check(tmp_path, text(4, "large"), cat)
    assert probs == [] and _props(big)["room"]["width"] > P["room"]["width"]
    mid, probs, _ = _check(tmp_path, text(4, "medium"), cat)      # its optional bin finds no spot: left out, not an error
    assert probs == [] and "bin" not in _props(mid), probs


SIT = """title: Sit
set: {set}
cast:
  ana: {{from: nana-rose, at: {at}}}
action:
{steps}
cameras:
  wide: {{preset: master}}
edits:
  cut: [[0, wide]]
"""

SIT_WALK_JS = """(who) => { const W = window.__COMPILED.world, s = W.steps.filter(x => x.r.do === 'sit').pop(), a = W.pose(who, s.start);
  let L = 0, prev = a;                                   // the walk before sitting: until the hips start to go down
  for (let t = s.start; t <= s.end; t += .02){ const q = W.pose(who, t); if ((q.sit || 0) > 0) break; L += Math.hypot(q.x - prev.x, q.y - prev.y); prev = q; }
  return { path: L, straight: Math.hypot(prev.x - a.x, prev.y - a.y), at: [prev.x, prev.y] }; }"""


def _sit_walk(tmp_path, text):
    with _open(tmp_path, text) as o:
        return o.js(SIT_WALK_JS, "ana")


def test_worlds_a_sitter_comes_to_a_tucked_in_chair_from_their_own_side(tmp_path, cat):
    """(W23) A chair tucked in at a table is sat on from its side. The side was always the same one, wherever the sitter
    stood: from the other side she walked round the chair to its far side first (demo-worlds, after W22: 61 units of walk
    for 46 straight, ending turned away from the camera). The library kitchen's chair1 faces the table; Ana starts on
    the chair's right (+x), the side sit tried second."""
    r = _sit_walk(tmp_path, SIT.format(set="kitchen", at="[100, 30]", steps="  - {who: ana, do: sit, on: chair1.seat}"))
    assert r["at"][0] > 72, r                                     # chair1 stands at x 72: she comes in on her own side
    assert r["path"] < 1.15 * r["straight"], r                    # and straight there, not round the chair



SEATED_ARMS_JS = """(who) => { const W = window.__COMPILED.world, s = W.steps.filter(x => x.r.do === 'sit').pop(), id = String(s.r.on).split('.')[0], ch = W.props[id].params;
  const a = (ch.h || 0) * Math.PI / 180, c = Math.cos(a), sn = Math.sin(a), Z = W.base + (ch.z || 0);
  const loc = p => { const dx = p[0] - ch.at[0], dy = p[1] - ch.at[1]; return [dx * c + dy * sn, -dx * sn + dy * c, p[2] - Z]; };
  const out = [];
  for (let t = s.end + .1; t < W.duration; t += .1) for (const k of ['elbow_l', 'elbow_r', 'hand_l', 'hand_r']) out.push(loc(W.point(who + '.' + k, t)));
  return out; }"""


def test_worlds_a_seated_arm_stays_inside_the_chair_and_in_front_of_its_back_posts(tmp_path, cat):
    """(Z3) demo-worlds r3, "her far arm overlaps the chair back (arm through chair post)": seated, the hands rested out by
    the hips and, talking, the elbows went out to the side (7-8 units from the middle of a chair 8.8 wide), so an arm
    wrapped round the back post. Seated and talking, every elbow and hand stays within the seat's width (+1) and in
    front of the back posts (chair-local u >= -2.5; the posts stand at u -3.8)."""
    text = SIT.format(set="kitchen", at="[100, 30]", steps='  - {who: ana, do: sit, on: chair1.seat}\n  - {who: ana, do: say, text: "A good night for tea."}')
    with _open(tmp_path, text) as o:
        pts = o.js(SEATED_ARMS_JS, "ana")
    assert len(pts) > 40
    assert max(abs(p[1]) for p in pts) <= 5.4, max(abs(p[1]) for p in pts)
    assert min(p[0] for p in pts) >= -2.5, min(p[0] for p in pts)

@pytest.mark.parametrize("size", ["small", "medium", "large"])
def test_worlds_gen_kitchen_both_chairs_are_reached_from_the_counter_without_going_round_the_table(tmp_path, cat, size):
    """(W22) From the sink (mark C) to either chair (mark A or B), the walk before sitting goes straight there. The
    generated table stood along the back wall with a chair on each long side, so chair1 faced the counter across the
    table: every walk to it went round the table and stepped in towards it at the end, turned away from every camera on
    its side of the line (demo-worlds 7.7-12.3 s, the least-bad 'back of nana's head' shot, at every generator seed)."""
    for seed in (2, 4):
        for mark in ("A", "B"):
            steps = "  - {who: ana, do: walk, to: mark.C}\n  - {who: ana, do: sit, on: mark.%s}" % mark
            r = _sit_walk(tmp_path, SIT.format(set=f"{{gen: kitchen, seed: {seed}, size: {size}}}", at="room.inside", steps=steps))
            assert r["path"] < 1.15 * r["straight"], (size, seed, mark, r)


def test_worlds_gen_street_has_its_shops_lamps_and_crossing(tmp_path, cat):
    text = GEN.format(set="{gen: street, shops: [BAKERY, CAFE, BOOKS], crossing: true, seed: 7}", at="[60, 20]", to="mark.B")
    spec, probs, _ = _check(tmp_path, text, cat)
    assert probs == [], probs
    P = list(_props(spec).values())
    assert [p["sign"] for p in P if p["type"] == "shop_front"] == ["BAKERY", "CAFE", "BOOKS"]
    assert sum(p["type"] == "lamp_post" for p in P) >= 3 and any(p["type"] == "zebra_crossing" for p in P)
    assert any(p["type"] == "tree" for p in P) and any(p["type"] == "bin" for p in P)
    spec, probs, _ = _check(tmp_path, text.replace("crossing: true", "crossing: false"), cat)
    assert probs == [] and not any(p["type"] == "zebra_crossing" for p in _props(spec).values())


def test_worlds_gen_park_benches_face_the_water(tmp_path, cat):
    import math
    spec, probs, _ = _check(tmp_path, GEN.format(set="{gen: park, seed: 3}", at="[20, 20]", to="mark.C"), cat)
    assert probs == [], probs
    P = _props(spec)
    pond = P["pond"]["at"]
    for b in ("bench1", "bench2"):
        h = math.degrees(math.atan2(pond[1] - P[b]["at"][1], pond[0] - P[b]["at"][0]))
        assert abs((P[b]["h"] - h + 180) % 360 - 180) < 1, (b, P[b], pond)
    assert P["path"]["type"] == "stepping_stones" and len(P["path"]["points"]) >= 4


def test_worlds_expand_prints_plain_yaml_that_checks_the_same(tmp_path, cat, capsys):
    f = tmp_path / "g.yaml"
    f.write_text(GEN.format(set="{gen: kitchen, seed: 4, size: small}", at="room.inside", to="mark.C"))
    assert fm.main(["expand", str(f)]) == 0
    out = capsys.readouterr().out
    assert "gen:" not in out and "place:" not in out and "marks:" in out
    g = tmp_path / "frozen.yaml"
    g.write_text(out)
    a, pa, _ = _check(tmp_path, f.read_text(), cat)
    film = fm.Film(g)
    b, pb, _, _ = fm.check_film(film, cat=cat, measure=False)
    assert pa == [] and pb == [], pb
    strip = lambda s: {k: v for k, v in s.items() if k != "doc"}
    assert strip(a["set"]) == strip(b["set"])


def test_worlds_gen_wrong_names_and_one_new_generator_is_one_file(tmp_path, cat):
    _, probs, _ = _check(tmp_path, GEN.format(set="{gen: kitchn, seed: 1}", at="[10, 10]", to="[20, 20]"), cat)
    assert any("'kitchn' is not one of" in p and "kitchen" in p and "street" in p for p in probs), probs
    _, probs, _ = _check(tmp_path, GEN.format(set="{gen: park, seed: 1, shops: [A]}", at="[20, 20]", to="[30, 30]"), cat)
    assert any("generator park has no 'shops'" in p and "seed" in p for p in probs), probs
    (tmp_path / "hut.py").write_text('''KIND = "generator"
NAME = "hut"
DOC = "a test generator: one bench on grass"
PARAMS = {"seed": 1}


def generate(params, rng, recipe=None):
    return {"ground": "grass", "bounds": [0, 0, 100, 100], "base": 3,
            "props": [{"id": "bench", "type": "bench", "at": [50, 50], "h": 0}], "marks": {"A": {"at": "bench.front", "sit": "bench.seat"}}}
''')
    text = GEN.format(set="{gen: hut, seed: 2}", at="[20, 20]", to="mark.A").replace("title: Gen", "title: Gen\nplugins: [hut.py]")
    spec, probs, _ = _check(tmp_path, text, cat)
    assert probs == [] and _props(spec)["bench"]["type"] == "bench", probs


# ---------- dressing ----------
def _boxes_overlap(a, b, g=0):
    return a[0] < b[2] + g and a[2] + g > b[0] and a[1] < b[3] + g and a[3] + g > b[1]


def test_worlds_dress_counter_clutter_and_a_rug_in_a_generated_kitchen(tmp_path, cat):
    text = lambda d: GEN.format(set=f"{{gen: kitchen, seed: 4, size: small, dress: {d}}}", at="room.inside", to="mark.C")
    spec, probs, _ = _check(tmp_path, text("{density: 1, seed: 2, rules: [counter_clutter, rug_under]}"), cat)
    assert probs == [], probs
    P = _props(spec)
    on_counter = [p for p in P.values() if p.get("atop") == "counter"]
    assert len(on_counter) >= 3, on_counter                                   # the kettle and the clutter
    ys = sorted(p["at"][1] for p in on_counter if "at" in p)
    assert all(b - a > 5 for a, b in zip(ys, ys[1:])), ys                      # spaced along the top
    sink_y = P["counter"]["at"][1] + 8
    assert all(abs(y - sink_y) > 5 for y in ys), (ys, sink_y)                  # never in the sink
    rug = next(p for p in P.values() if p["type"] == "rug")
    rx0, ry0 = rug["at"][0] - rug["length"] / 2, rug["at"][1] - rug["width"] / 2
    for k in ("table", "chair1", "chair2"):                                    # under the table and its chairs
        assert rx0 <= P[k]["at"][0] <= rx0 + rug["length"] and ry0 <= P[k]["at"][1] <= ry0 + rug["width"], (k, P[k], rug)
    bare, probs, _ = _check(tmp_path, text("{density: 0, rules: [counter_clutter]}"), cat)
    assert probs == [] and [p for p in _props(bare).values() if p.get("atop") == "counter"] == [P["kettle"]]


def test_worlds_dress_bushes_along_a_fence_but_not_its_gate(tmp_path, cat):
    text = GEN.format(set="{from: park, dress: {density: .8, seed: 2, rules: [fence_bushes]}}", at="[60, 100]", to="[70, 110]")
    spec, probs, _ = _check(tmp_path, text, cat)
    assert probs == [], probs
    P = _props(spec)
    bushes = [p for p in P.values() if p["type"] == "bush" and p["id"].endswith(tuple("0123456789")) and "_d" in p["id"]]
    fence = P["fence"]                                                         # at [110, 8], h 90: it runs along x; the gate at x = 110
    assert len(bushes) >= 6, bushes
    assert all(abs(b["at"][0] - 110) > 10 for b in bushes), [b["at"] for b in bushes]
    assert all(8 < b["at"][1] < 22 for b in bushes), [b["at"] for b in bushes]   # just inside it


def test_worlds_dress_street_furniture_on_the_pavements_where_it_fits(tmp_path, cat):
    text = GEN.format(set="{from: street_corner, dress: {density: 1, seed: 3, rules: [street_furniture]}}", at="[60, 140]", to="[60, 120]")
    spec, probs, film = _check(tmp_path, text, cat)
    assert probs == [], probs
    pav = spec["set"]["ground"]["pavements"]
    new = [p for p in spec["set"]["props"] if "_d" in p["id"]]
    assert len(new) >= 4, new
    assert all(any(r[0] <= p["at"][0] <= r[2] and r[1] <= p["at"][1] <= r[3] for r in pav) for p in new), [p["at"] for p in new]
    geo = fm._worlds().Geo(fm._PAGES, [])
    try:
        box = lambda p: fm._worlds().place_module().footprint(p["at"], p.get("h") or 0, geo(p["type"], p)["size"])
        solid = [p for p in spec["set"]["props"] if p.get("at") and p["type"] not in ("road", "zebra_crossing") and not p.get("atop")]
        clash = [(a["id"], b["id"]) for a in new for b in solid if a is not b and _boxes_overlap(box(a), box(b))]
    finally:
        geo.close()
    assert clash == [], clash


def test_worlds_dress_wrong_rule_and_one_new_rule_is_one_file(tmp_path, cat):
    _, probs, _ = _check(tmp_path, GEN.format(set="{from: park, dress: {rules: [rugs]}}", at="[60, 100]", to="[70, 110]"), cat)
    assert any("'rugs' is not one of" in p and "rug_under" in p for p in probs), probs
    (tmp_path / "rocks.py").write_text('''KIND = "dress"
NAME = "rocks"
DOC = "a test rule: one rock in a corner"


def apply(props, ctx):
    return [{"id": ctx.new_id("rock"), "type": "rock", "at": [ctx.bounds[0] + 12, ctx.bounds[1] + 12]}]
''')
    text = GEN.format(set="{from: park, dress: {rules: [rocks]}}", at="[60, 100]", to="[70, 110]").replace("title: Gen", "title: Gen\nplugins: [rocks.py]")
    spec, probs, _ = _check(tmp_path, text, cat)
    assert probs == [] and _props(spec)["rock_d1"]["at"] == [12, 12], probs


# ---------- Fountain importer ----------
def test_worlds_from_script_maps_a_screenplay_and_marks_the_rest_todo(tmp_path, cat, capsys):
    assert fm.main(["from-script", str(FIX / "worlds-story.fountain")]) == 0
    text = capsys.readouterr().out
    _, probs, film = _check(tmp_path, text, cat)
    assert probs == [], probs                                     # what it writes checks clean
    d = film.data
    assert d["set"] == "kitchen" and d["env"] == {"time": "night", "weather": "rain"} and d["title"] == "The Bench"
    assert {c["from"] for c in d["cast"].values()} == {"nana-rose", "sam"}
    acts = [(a["who"], a["do"], a.get("to") or a.get("on"), a.get("mood")) for a in d["action"]]
    assert acts == [("nana_rose", "say", None, "happy"), ("sam", "walk", "counter.front", None), ("sam", "say", None, None),
                    ("sam", "sit", "mark.A", None), ("nana_rose", "say", None, None), ("nana_rose", "wave", "sam", None)], acts
    todo = [l for l in text.splitlines() if "# TODO:" in l]
    assert any("Rain against the window" in l for l in todo) and any("whistles" in l for l in todo)
    assert any("thoughtful" in l for l in todo) and any("another scene (EXT. PARK - DAY)" in l for l in todo), todo


def test_worlds_from_script_unknown_place_and_person_are_todo_not_guesses(tmp_path, cat):
    story = "EXT. MOON BASE - DAY\n\nZORG\nGreetings.\n\nZorg waves.\n"
    text = fm._worlds().from_script(story, fm.load_library(), "moon")
    _, probs, film = _check(tmp_path, text, cat)
    assert probs == [], probs
    assert "# TODO: no library set for the place in 'EXT. MOON BASE - DAY': using park" in text
    assert "ZORG is not in library/characters" in text and film.data["set"] == "park"
