"""The camera lane (ideas-cams): named shot sizes, the screen composer, pins inside automatic edits, cut on action,
camera effects (handheld shake, impulses, roll), blends between cameras and the rail camera. Behaviour, not source text.

Needs Playwright + Chromium. Run one test at a time on a shared machine (python3 -m pytest tests/test_film_cams.py -k NAME).

RECORD_CAMS=1 python3 -m pytest tests/test_film_cams.py -k unchanged   rewrites tests/reference_cams.json (only on the
commit BEFORE the camera lane's changes: that file is the proof that old films draw the same)."""
from __future__ import annotations

import hashlib
import importlib.machinery
import importlib.util
import json
import math
import os
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "tests" / "reference_cams.json"


def _film_module():
    loader = importlib.machinery.SourceFileLoader("film_cli_cams", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_cli_cams", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


fm = _film_module()


@pytest.fixture(scope="module", autouse=True)
def _one_browser_per_module():
    yield
    fm.close_browser()


@pytest.fixture(scope="module")
def cat():
    pytest.importorskip("playwright.sync_api")
    return fm.catalog()


# ---------- old films draw the same when no new key is used ----------
FINGERPRINT_JS = """([clip, ts]) => ts.map(t => { window.__seek(clip, t);
  const s = document.getElementById('fig').getAttribute('viewBox') + '|' + document.getElementById('art').innerHTML + '|'
          + (document.getElementById('art').getAttribute('transform') || '') + '|' + ((document.getElementById('pm-over') || {}).innerHTML || '');
  return s; })"""


def fingerprint(path: Path, cat) -> dict:
    """What a film draws: its edits as compiled (after the measured pass) and a hash of every frame's SVG and overlay
    at five times of each edit and each of its own cameras."""
    film = fm.Film(path)
    spec, probs, _, _ = fm.check_film(film, cat=cat)
    assert probs == [], probs
    html = fm.page_html("fp", fm.plugin_files(film.plugins), film.library, spec, True)
    out = {}
    with fm.Page(html) as p:
        edits = p.pg.evaluate("() => window.__COMPILED.cfg.edits")
        dur = p.pg.evaluate("() => window.__COMPILED.world.duration")
        ts = [round(x, 3) for x in (.4, dur * .25, dur * .5, dur * .75, dur - .1)]
        out["edits"] = edits
        for clip in [*edits, *[f"cam:{c}" for c in film.data.get("cameras") or {}]]:
            frames = p.pg.evaluate(FINGERPRINT_JS, [clip, ts])
            out[clip] = [hashlib.sha256(f.encode()).hexdigest()[:16] for f in frames]
        assert not p.errors, p.errors
    return out


OLD_FILMS = ["tea-time", "park-day", "street-corner", "miras-letter"]


@pytest.mark.parametrize("name", OLD_FILMS)
def test_cams_old_films_unchanged_without_the_new_keys(cat, name):
    """tea-time, park-day, street-corner and miras-letter cut and draw exactly as they did before the camera lane:
    the same edit rows and the same SVG at five times of every edit and camera (recorded at ff33ee8; re-recorded on integrate at 66d4181, the tree before the cams merge, after lane-park changed these films on purpose)."""
    got = fingerprint(ROOT / "films" / f"{name}.yaml", cat)
    if os.environ.get("RECORD_CAMS"):
        ref = json.loads(REF.read_text()) if REF.is_file() else {}
        ref[name] = got
        REF.write_text(json.dumps(ref, indent=1, sort_keys=True) + "\n")
        pytest.skip("recorded")
    ref = json.loads(REF.read_text())[name]
    assert got["edits"] == ref["edits"], (name, got["edits"], ref["edits"])
    diff = {k: (v, ref.get(k)) for k, v in got.items() if k != "edits" and v != ref.get(k)}
    assert not diff, (name, diff)


# ---------- helpers ----------
BASE = (ROOT / "tests" / "films" / "base.yaml").read_text()


def check_text(tmp_path, text, cat, measure=False):
    """Run check on a film written from text; -> (problems, film, explain, spec)."""
    f = tmp_path / "film.yaml"
    f.write_text(text)
    film = fm.Film(f)
    spec, probs, ex, _ = fm.check_film(film, cat=cat, measure=measure)
    return probs, film, ex, spec


def page_of(film, spec):
    return fm.Page(fm.page_html("cams", fm.plugin_files(film.plugins), film.library, spec, True))


def with_cameras(text, cams: str, edit: str | None = None):
    """base.yaml with these camera lines (YAML, two-space indented) added, and optionally another cut."""
    text = text.replace("  close: {preset: closeup, who: ana}\n", "  close: {preset: closeup, who: ana}\n" + cams, 1)
    if edit is not None:
        text = text.replace("  cut: {auto: true, seed: 1}", edit, 1)
    return text


# where an actor shows in a camera's frame at time t: -1..1 across (x right, y up), and its visible height share
SCREEN_JS = """([cam, who, t, ks]) => { const C = window.__COMPILED, W = C.world, c = C.cams[cam].at(t);
  return PM.film.inView(c, vb => ks.map(k => { const q = k === 'head' ? P(...PM.film.headAt(W, who, t)) : P(...W.pos(who, t, k));
    return [(q[0] - vb[0]) / vb[2] * 2 - 1, 1 - (q[1] - vb[1]) / vb[3] * 2]; })); }"""


def screen(p, cam, who, t, ks=("head",)):
    return p.pg.evaluate(SCREEN_JS, [cam, who, t, list(ks)])


# ---------- 1. named shot sizes ----------
SIZES = ["ELS", "LS", "FS", "MLS", "MS", "MCU", "CU", "ECU"]


def test_cams_sizes_frame_their_named_band(tmp_path, cat):
    """size: on a camera frames the band its size names: the band [lo, hi] of the actor (0 feet, 1 top of head) is in
    the frame, and the actor fills more of the frame at each tighter size, ELS to ECU."""
    cams = "".join(f"  s_{s.lower()}: {{preset: medium, who: ana, size: {s}}}\n" for s in SIZES)
    probs, film, _, spec = check_text(tmp_path, with_cameras(BASE, cams), cat)
    assert probs == [], probs
    with page_of(film, spec) as p:
        rows = p.pg.evaluate("""(names) => { const C = window.__COMPILED, W = C.world, t = W.duration - .5;
          return names.map(n => { const cam = C.cams[n], c = cam.at(t), S = PM.film.size(n.slice(2));
            return PM.film.inView(c, vb => { const y = k => (P(...W.pos('ana', t, k))[1] - vb[1]) / vb[3];
              return { n, frames: cam.frames, band: S.frames, lo: y(S.frames[0]), hi: y(S.frames[1]), tall: (y(0) - y(1)) }; }); }); }""",
                         [f"s_{s.lower()}" for s in SIZES])
    for r in rows:
        assert r["frames"] == r["band"], r                                     # the edit's in-frame rule reads the size's band
        assert 0 < r["hi"] < r["lo"] < 1, r                                    # the band is inside the frame (y down)
    talls = [r["tall"] for r in rows]
    assert all(b > a * 1.15 for a, b in zip(talls, talls[1:])), talls         # each size tighter than the one before
    assert talls[0] < .25 and talls[-1] > 3, talls                             # ELS: a small figure; ECU: the face fills it


def test_cams_a_wrong_size_names_the_choices(tmp_path, cat):
    probs, _, _, _ = check_text(tmp_path, with_cameras(BASE, "  tight: {preset: medium, who: ana, size: XCU}\n"), cat)
    hit = [p for p in probs if "XCU" in p]
    assert hit and all(s in hit[0] for s in SIZES) and "did you mean 'CU'" in hit[0], probs
    probs, _, _, _ = check_text(tmp_path, with_cameras(BASE, "  pair2: {preset: two_shot, who: [ana, ben], size: CU}\n"), cat)
    assert any("unknown key 'size'" in p for p in probs), probs                # a two-shot has no one actor to size


def test_cams_one_file_adds_a_size(tmp_path, cat):
    """A new shot size is one file: a plugin the film loads defines it, and a camera uses it by name."""
    (tmp_path / "half.js").write_text("PM.define('size', 'half', { doc: 'half of the person', params: { e: .66, k: .75, frames: [.5, 1.02], order: 5.5 } });\n")
    text = with_cameras(BASE, "  h: {preset: medium, who: ana, size: HALF}\n").replace("cast:", "plugins: [half.js]\ncast:", 1)
    f = tmp_path / "film.yaml"
    f.write_text(text)
    film = fm.Film(f)
    c2 = fm.catalog(film.plugins)
    assert "half" in [s["name"] for s in c2["size"]]
    spec, probs, _, _ = fm.check_film(film, cat=c2, measure=False)
    assert probs == [], probs
    with page_of(film, spec) as p:
        e, H, frames = p.pg.evaluate("() => { const C = window.__COMPILED; return [C.cams.h.at(2).e, C.world.actors.ana.H, C.cams.h.frames]; }")
    assert abs(e - .66 * H) < 1e-6 and frames == [.5, 1.02]


# ---------- 2. the screen composer ----------
def test_cams_screen_puts_the_subject_where_it_says(tmp_path, cat):
    """screen: [x, y] puts the subject at that place on screen (the thirds: -0.33 / 0.33), at every time; the same
    camera without it keeps the subject in the middle; headroom: puts the top of the head that far below the top."""
    cams = ("  mid0: {preset: medium, who: ana}\n"
            "  left: {preset: medium, who: ana, screen: [-0.33, 0]}\n"
            "  right_up: {preset: closeup, who: ana, screen: [0.33, 0.2]}\n"
            "  room: {preset: closeup, who: ana, headroom: 0.1}\n")
    probs, film, _, spec = check_text(tmp_path, with_cameras(BASE, cams), cat)
    assert probs == [], probs
    with page_of(film, spec) as p:
        for t in (3, 6, 9):
            (x0, y0), = screen(p, "mid0", "ana", t, [.6])
            (x1, y1), = screen(p, "left", "ana", t, [.6])
            (xc, yc), = screen(p, "close", "ana", t, [.82])
            (x2, y2), = screen(p, "right_up", "ana", t, [.82])
            assert abs(x0) < .1 and abs(y0) < .1, (t, x0, y0)                   # (the preset's own glide lags a walker a little)
            assert abs(x1 - x0 + .33) < .01 and abs(y1 - y0) < .01, (t, x0, x1)    # moved by exactly the third
            assert abs(x2 - xc - .33) < .01 and abs(y2 - yc - .2) < .01, (t, xc, x2, yc, y2)
            top = p.pg.evaluate("""(t) => { const C = window.__COMPILED, W = C.world, c = C.cams.room.at(t), an = W.actors.ana.ch.anchors(W.pose('ana', t), {base: W.base});
              return PM.film.inView(c, vb => (P(...an.top)[1] - vb[1]) / vb[3]); }""", t)
            assert abs(top - .1) < .01, (t, top)


def test_cams_lead_gives_room_ahead(tmp_path, cat):
    """lead: true puts a moving subject on the side it comes from (room ahead of it), whichever way it walks on
    screen; a camera without lead keeps it in the middle."""
    text = BASE[:BASE.index("action:")].replace("ana: {from: ada}", "ana: {from: ada, at: [40, 110]}").replace("ben: {from: leo}", "ben: {from: leo, at: [20, 185]}") + ("action:\n  - {who: ana, do: walk, to: [40, 110]}\n  - {who: ana, do: walk, to: [200, 110]}\n"
                                         "  - {who: ana, do: walk, to: [40, 110]}\n" + BASE[BASE.index("cameras:"):])
    cams = "  side: {preset: follow, who: ana, yaw: 90, avoid: false, lead: true}\n  side0: {preset: follow, who: ana, yaw: 90, avoid: false}\n"
    probs, film, _, spec = check_text(tmp_path, with_cameras(text, cams), cat)
    assert probs == [], probs
    with page_of(film, spec) as p:
        rows = p.pg.evaluate("""() => { const C = window.__COMPILED, W = C.world, out = [];
          const walks = W.steps.filter(s => s.who === 'ana' && ['walk', 'enter'].includes(s.r.do) && s.end - s.start > 1.5);
          for (const s of walks){ const t = (s.start + s.end) / 2, v = W.vel('ana', t);
            const at = n => { const c = C.cams[n].at(t); return PM.film.inView(c, (vb, B) => { const q = P(...W.pos('ana', t, .5));
              return [(q[0] - vb[0]) / vb[2] * 2 - 1, (v[0] * B.R[0] + v[1] * B.R[1]) / (Math.hypot(v[0], v[1]) || 1)]; }); };
            out.push({ t, lead: at('side'), none: at('side0') }); }
          return out; }""")
    moving = [r for r in rows if abs(r["lead"][1]) > .5]
    assert len(moving) >= 2 and {r["lead"][1] > 0 for r in moving} == {True, False}, rows   # both ways across the screen
    for r in moving:
        x, way = r["lead"]
        assert x * way < 0 and abs(x) > .25 * abs(way), r                       # behind the middle, by a third of how much it crosses the screen
        assert abs(r["none"][0]) < .15, r


def test_cams_deadzone_holds_the_camera_still(tmp_path, cat):
    """deadzone: the camera does not move while the subject stays inside the zone round its place; when it moves it
    moves only as far as the subject leaves the zone, so the subject never ends further out than the zone."""
    cams = "  dz: {preset: follow, who: ana, yaw: 40, avoid: false, deadzone: 0.3}\n  fol: {preset: follow, who: ana, yaw: 40, avoid: false}\n"
    probs, film, _, spec = check_text(tmp_path, with_cameras(BASE, cams), cat)
    assert probs == [], probs
    with page_of(film, spec) as p:
        r = p.pg.evaluate("""() => { const C = window.__COMPILED, W = C.world, D = W.duration; let still = 0, n = 0, worst = 0, moved = 0;
          for (let t = 1; t < D - .2; t += .1){ const a = C.cams.dz.at(t), b = C.cams.dz.at(t + .1), f = C.cams.fol.at(t); n++;
            const B = camBasis(a.yaw, a.pitch), on = (u, v) => { const d = [0, 1, 2].map(i => u[i] - v[i]); return Math.hypot(dot(d, B.R), dot(d, B.U)); };   // movement on screen (depth is not seen)
            const d = on(a.c, b.c), df = on(f.c, C.cams.fol.at(t + .1).c);
            if (d < 1e-6 && df > 1e-3) still++; if (df > 1e-3) moved++;
            const x = PM.film.inView(a, (vb, B) => { const q = P(...f.c), o = P(...a.c); return [Math.abs(q[0] - o[0]) / (vb[2] / 2), Math.abs(q[1] - o[1]) / (vb[3] / 2)]; });
            worst = Math.max(worst, ...x); }
          return { still, n, moved, worst }; }""")
    assert r["moved"] > 10 and r["still"] >= 5, r                               # it held still while the follow camera moved
    assert r["worst"] < .3 + .03, r                                             # never further out than the zone


def test_cams_a_wrong_composition_says_what_to_write(tmp_path, cat):
    probs, _, _, _ = check_text(tmp_path, with_cameras(BASE, "  bad: {preset: medium, who: ana, screen: [2, 0]}\n"), cat)
    assert any("screen" in p and "bad" in p for p in probs), probs
    probs, _, _, _ = check_text(tmp_path, with_cameras(BASE, "  bad: {preset: master, lead: true}\n"), cat)
    assert any("lead: needs who" in p for p in probs), probs


def test_cams_thirds_keep_a_conversation_left_and_right(tmp_path, cat):
    """thirds: true in an automatic edit: in every shot of the conversation that shows both, the first of the pair
    (in cast order) is on the left of the other, and the speaker shots are composed on a third."""
    text = (ROOT / "tests" / "films" / "talk.yaml").read_text().replace("edits:\n  cut: auto", "edits:\n  cut: {auto: true, seed: 1, thirds: true}")
    probs, film, ex, spec = check_text(tmp_path, text, cat)
    assert probs == [], probs
    shots = [s for s in ex["cut"] if s["idiom"] in ("conversation", "speaker")]
    assert len(shots) >= 3, ex["cut"]
    with page_of(film, spec) as p:
        bad = p.pg.evaluate("""(shots) => { const C = window.__COMPILED, W = C.world, out = [], A = 'sam', B = 'priya';
          for (const s of shots) for (const t of [s.t0 + .1, (s.t0 + s.t1) / 2, s.t1 - .1]){ const c = C.cams[s.camera].at(t);
            PM.film.inView(c, vb => { const a = P(...PM.film.headAt(W, A, t)), b = P(...PM.film.headAt(W, B, t)), inF = q => q[0] > vb[0] && q[0] < vb[0] + vb[2] && q[1] > vb[1] && q[1] < vb[1] + vb[3];
              if (inF(a) && inF(b) && a[0] > b[0]) out.push([s.camera, +t.toFixed(2)]); }); }
          return out; }""", shots)
    assert bad == [], bad
    assert any(s["camera"].endswith("_th") for s in shots), [s["camera"] for s in shots]   # composed on the thirds
    # the pair the other way round (Priya first): the cameras that keep Sam on the left are turned down for it
    swapped = text.replace("  sam: {from: sam, at: bench.front, facing: pond}\n  priya: {from: priya}\n", "  priya: {from: priya}\n  sam: {from: sam, at: bench.front, facing: pond}\n")
    assert swapped != text
    probs, _, ex, _ = check_text(tmp_path, swapped, cat)
    assert probs == [], probs
    said = [w for s in ex["cut"] for w in [s["why"]] + [r["why"] for r in s["rejected"]] if "priya keeps the left" in w]
    assert said, [(s["t0"], s["why"]) for s in ex["cut"]]


# ---------- 3. pins inside an automatic edit ----------
PIN_BASE = BASE.replace('{who: ben, do: say, text: "Shall we sit?"', '{id: sit_q, who: ben, do: say, text: "Shall we sit?"', 1)


def _boundary_angles(p, edit):
    """[(t, degrees, size ratio)] at every cut of the edit (as the tests of test_film.py measure a jump cut)."""
    return p.pg.evaluate("""(name) => { const C = window.__COMPILED, ed = C.cfg.edits[name], out = [];
      for (let i = 1; i < ed.length; i++){ const a = C.cams[ed[i-1][1]].at(ed[i][0]), b = C.cams[ed[i][1]].at(ed[i][0]);
        const u = camBasis(a.yaw, Math.max(.5, a.pitch)).V, v = camBasis(b.yaw, Math.max(.5, b.pitch)).V;
        out.push([ed[i][0], Math.acos(Math.max(-1, Math.min(1, u[0]*v[0] + u[1]*v[1] + u[2]*v[2]))) * 180 / Math.PI, Math.max(a.e / b.e, b.e / a.e)]); }
      return out; }""", edit)


def test_cams_pins_stay_and_the_edit_fills_round_them(tmp_path, cat):
    """Pinned shots are in the cut exactly where and as long as the author says ([4.0, close] for 2.4 s; a CU of Ben
    for his line); the edit's own shots fill the rest and make no jump cut against a pin on either side."""
    edit = "  cut: {auto: true, seed: 1, pin: [[4.0, close], {at: sit_q, size: CU, who: ben}]}"
    probs, film, ex, spec = check_text(tmp_path, with_cameras(PIN_BASE, "", edit), cat)
    assert probs == [], probs
    rows, shots = None, ex["cut"]
    with page_of(film, spec) as p:
        rows = p.pg.evaluate("() => window.__COMPILED.cfg.edits.cut")
        q = p.pg.evaluate("() => { const W = window.__COMPILED.world, s = W.steps.find(x => x.r.id === 'sit_q'); return [s.start, s.end]; }")
        angles = _boundary_angles(p, "cut")
    starts = [r[0] for r in rows] + [film.duration]
    i = [r[0] for r in rows].index(4.0)
    assert rows[i][1] == "close" and abs(starts[i + 1] - 6.4) < 1e-6, rows
    j = next(k for k, r in enumerate(rows) if r[1].startswith("pin_1_"))
    end = starts[j + 1]                                                        # the step's end, or the film's end (a last piece too short for a shot stays with the pin)
    assert abs(rows[j][0] - round(q[0], 3)) < 1e-3 and (abs(end - max(q[1], q[0] + 1.6)) < 1e-2 or end == film.duration), (rows, q)
    pins = [s for s in shots if s["idiom"] == "pin"]
    assert len(pins) == 2 and all(s["why"].startswith("pinned by the author") for s in pins), pins
    pinned_t = {round(s["t0"], 2) for s in pins} | {round(s["t1"], 2) for s in pins}
    relaxed = {round(s["t0"], 2) for s in shots if s["why"].startswith("nothing passed")}
    for t, deg, size in angles:
        if round(t, 2) in pinned_t and round(t, 2) not in relaxed:
            assert deg >= 30 - 1e-6 or size >= 1.8, (t, deg, size, rows)


# the camera the automatic edit picks for the slot that starts at 6.958 s in PIN_BASE (seed 1) when nothing is pinned:
# pinning a copy of it from 8.658 s makes that first choice a jump cut into the pin (0 degrees, the same size)
TWIN = "  twin: {preset: wide, who: ana, yaw: 75, pitch: 38, distance: 32.479, smooth: 1.2, avoid: false}\n"


def test_cams_no_jump_cut_into_a_pin_from_the_shot_before(tmp_path, cat):
    """When the shot the edit would pick before a pin is the pin's own framing (a copy of it pinned right after), the
    edit picks another: the cut into the pin turns at least the edit's angle or changes the size, measured at the cut."""
    edit = "  cut: {auto: true, seed: 1, pin: [{at: 8.658, camera: twin, dur: 1.8}]}"
    probs, film, ex, spec = check_text(tmp_path, with_cameras(PIN_BASE, TWIN, edit), cat)
    assert probs == [], probs
    with page_of(film, spec) as p:
        rows = p.pg.evaluate("() => window.__COMPILED.cfg.edits.cut")
        angles = _boundary_angles(p, "cut")
    assert [8.658, "twin"] in rows, rows
    deg, size = next((d, z) for t, d, z in angles if abs(t - 8.658) < 1e-3)
    assert deg >= 30 - 1e-6 or size >= 1.8, (deg, size, rows)


def test_cams_a_pin_is_judged_but_never_replaced(tmp_path, cat):
    """A pin the rules object to (a camera far too tight on Ana: her head cut off) stays in the cut; the edit lists
    what it objects to (faults) and does not change the author's shot."""
    cams = "  tight: {preset: closeup, who: ana, distance: 2}\n"
    edit = "  cut: {auto: true, seed: 1, pin: [{at: 5, camera: tight, dur: 2}]}"
    probs, film, ex, spec = check_text(tmp_path, with_cameras(PIN_BASE, cams, edit), cat)
    assert probs == [], probs
    pin = [s for s in ex["cut"] if s["idiom"] == "pin"]
    assert len(pin) == 1 and pin[0]["camera"] == "tight" and pin[0]["t0"] == 5 and pin[0]["t1"] == 7, pin
    assert pin[0]["faults"] and "rules would object" in pin[0]["why"], pin


def test_cams_a_wrong_pin_says_what_to_write(tmp_path, cat):
    edit = "  cut: {auto: true, seed: 1, pin: [[4.0, clos]]}"
    text = with_cameras(PIN_BASE, "", edit)
    probs, _, _, _ = check_text(tmp_path, text, cat)
    hit = [p for p in probs if "pin[0]" in p and "clos" in p and "did you mean 'close'" in p]
    assert hit, probs
    line = int(re.search(r":(\d+):", hit[0]).group(1))
    assert "pin:" in text.splitlines()[line - 1], (hit[0], text.splitlines()[line - 1])
    probs, _, _, _ = check_text(tmp_path, with_cameras(PIN_BASE, "", "  cut: {auto: true, pin: [{at: nope, size: CU, who: ben}]}"), cat)
    assert any("'nope' is no step id" in p and "sit_q" in p for p in probs), probs
    probs, _, _, _ = check_text(tmp_path, with_cameras(PIN_BASE, "", "  cut: {auto: true, pinn: [[4.0, close]]}"), cat)
    assert any("unknown key 'pinn'" in p and "did you mean 'pin'" in p for p in probs), probs       # a typo in the edit's options is named


# ---------- 4. cut on action ----------
def test_cams_cut_on_action_lands_inside_the_movement(tmp_path, cat):
    """cut_on_action: 0.3 moves each cut into a sit, open, jump or give 0.3 s into it (never making a shot shorter than
    min_shot); without it the same cuts are on the movement's first frame."""
    every = (ROOT / "tests" / "films" / "everything.yaml").read_text()
    res = {}
    for k, opt in (("off", ""), ("on", ", cut_on_action: 0.3")):
        text = every.replace("  cut: {auto: true, seed: 3}", "  cut: {auto: true, seed: 3" + opt + "}", 1)
        probs, film, ex, spec = check_text(tmp_path, text.replace("../../schema", "schema"), cat)
        assert probs == [], probs
        with page_of(film, spec) as p:
            steps = p.pg.evaluate("() => window.__COMPILED.world.steps.map(s => [s.label, s.start, s.end])")
        res[k] = (ex["cut"], {lab: (a, b) for lab, a, b in steps}, film.duration)
    on, starts, D = res["on"]
    moved = [s for s in on if "cut on action" in s["why"]]
    assert moved, [(s["t0"], s["why"]) for s in on]
    for s in moved:
        b0, b1 = starts[s["beat"]]
        was = float(re.search(r"cut on action, from ([\d.]+) s", s["why"]).group(1))
        clamped = abs(s["t1"] - s["t0"] - 1.6) < 1e-2 or abs(s["t0"] - (b1 - .1)) < 1e-2          # held back by min_shot or the movement's end
        assert 0 < s["t0"] - was <= .3 + 1e-2 and (abs(s["t0"] - was - .3) < 1e-2 or clamped), (s, b0, b1)   # 0.3 s into the movement
        assert b0 - .05 <= was < b1 and s["t0"] < b1, (s, b0, b1)
    assert any(abs(s["t0"] - float(re.search(r"from ([\d.]+) s", s["why"]).group(1)) - .3) < 1e-2 for s in moved), moved   # one at least, the full 0.3 s
    ts = [s["t0"] for s in on] + [D]
    assert min(b - a for a, b in zip(ts, ts[1:])) >= 1.6 - 1e-3, ts
    off = res["off"][0]
    assert not any("cut on action" in s["why"] for s in off)
    first = float(re.search(r"cut on action, from ([\d.]+) s", moved[0]["why"]).group(1))
    assert any(abs(s["t0"] - first) < 1e-2 for s in off), (first, [s["t0"] for s in off])   # without it the cut is where it was


# ---------- 5. camera effects: shake, impulse, roll ----------
CAMV_JS = """([names, ts]) => { const C = window.__COMPILED; return names.map(n => ts.map(t => { const c = C.cams[n].at(t); return [c.yaw, c.pitch, ...c.c, c.e, c.roll || 0]; })); }"""


def test_cams_shake_is_a_small_smooth_seeded_wobble(tmp_path, cat):
    cams = ("  m: {preset: medium, who: ana}\n  sh: {preset: medium, who: ana, shake: 1}\n"
            "  sh2: {preset: medium, who: ana, shake: {amp: 1, seed: 2}}\n  big: {preset: medium, who: ana, shake: 3}\n")
    probs, film, _, spec = check_text(tmp_path, with_cameras(BASE, cams), cat)
    assert probs == [], probs
    ts = [round(.5 + .37 * i, 2) for i in range(int((film.duration - 1) / .37))]
    runs = []
    for _ in range(2):                                                         # two pages: the same numbers (no Math.random, no clock)
        with page_of(film, spec) as p:
            runs.append(p.pg.evaluate(CAMV_JS, [["m", "sh", "sh2", "big"], ts]))
            sw = p.pg.evaluate("""() => ['m', 'sh'].map(n => { const at = window.__COMPILED.cams[n].at, V = c => camBasis(c.yaw, Math.max(.5, c.pitch)).V; let deg = 0;
              for (let t = 1; t < window.__COMPILED.world.duration - .6; t += .05){ const u = V(at(t)), v = V(at(t + .1));   // the edit's swing measure
                deg = Math.max(deg, Math.acos(Math.max(-1, Math.min(1, u[0]*v[0] + u[1]*v[1] + u[2]*v[2]))) * 180 / Math.PI / .1); }
              return deg; })""")
    assert runs[0] == runs[1]
    m, sh, sh2, big = runs[0]
    dy = [abs(b[0] - a[0]) for a, b in zip(m, sh)]
    assert max(dy) <= 1.1 * 1.35 + 1e-6 and sum(d > .05 for d in dy) > len(dy) * .6, dy      # about a degree, nearly always moving
    assert max(abs(b[0] - a[0]) for a, b in zip(m, big)) > max(dy) * 1.5                     # amp scales it
    assert any(abs(a[0] - b[0]) > .05 for a, b in zip(sh, sh2))                              # another seed, another wobble
    assert all(r[4 + 1] == r2[4 + 1] for r, r2 in zip(m, sh))                                # the framing size stays
    assert sw[1] < sw[0] + 10, sw                                                             # adds a few degrees a second at most to the turn rule's measure


def test_cams_impulse_jolts_on_its_event_and_settles(tmp_path, cat):
    cams = "  m: {preset: medium, who: ana}\n  imp: {preset: medium, who: ana, impulse: [{on: ana.wave, amp: 2}]}\n"
    probs, film, _, spec = check_text(tmp_path, with_cameras(BASE, cams), cat)
    assert probs == [], probs
    with page_of(film, spec) as p:
        t0 = p.pg.evaluate("() => window.__COMPILED.world.steps.find(s => s.r.do === 'wave').start")
        ts = [t0 - .3, t0 - .01, t0 + .05, t0 + .12, t0 + 3]
        m, imp = p.pg.evaluate(CAMV_JS, [["m", "imp"], ts])
    d = [abs(a[1] - b[1]) for a, b in zip(m, imp)]
    assert d[0] == 0 and d[1] == 0, d                                          # nothing before the event
    assert max(d[2], d[3]) > .5, d                                             # a jolt just after it
    assert d[4] < 1e-6, d                                                      # settled
    probs, _, _, _ = check_text(tmp_path, with_cameras(BASE, "  imp: {preset: medium, who: ana, impulse: [{on: ana.jmp}]}\n"), cat)
    assert any("never does 'jmp'" in p and "wave" in p for p in probs), probs


def test_cams_roll_turns_the_picture_and_shows_no_page(tmp_path, cat):
    """roll: 8 draws the picture turned 8 degrees round the frame centre, scaled up so no corner shows the page:
    measured on the rendered frame (the page painted magenta), as bin/film measures blank paper."""
    cams = "  rl: {preset: medium, who: ana, roll: 8}\n  rl2: {preset: wide, who: ana, roll: -12}\n"
    edit = "  cut: {auto: true, seed: 1}\n  tilt: [[0, rl], [5, rl2]]"
    probs, film, _, spec = check_text(tmp_path, with_cameras(BASE, cams, edit), cat)
    assert probs == [], probs
    with page_of(film, spec) as p:
        for t in (2.5, 7.5):
            p.pg.evaluate("t => window.__seek('tilt', t)", t)
            tr = p.pg.evaluate("() => document.getElementById('art').getAttribute('transform') || ''")
            assert ("rotate(8.000)" if t < 5 else "rotate(-12.000)") in tr, tr
            assert fm.paper_share(p.pg, "tilt", t) == 0, t
        p.pg.evaluate("() => window.__seek('cam:close', 2.5)")
        assert p.pg.evaluate("() => document.getElementById('art').hasAttribute('transform')") is False


def test_cams_one_file_adds_a_camera_effect(tmp_path, cat):
    (tmp_path / "push.js").write_text("PM.define('camfx', 'push', { doc: 'tighter by a tenth a step', params: { by: 1 }, value: 'by',\n"
                                      "  apply(c, t, p){ return Object.assign({}, c, { e: c.e / (1 + .1 * p.by) }); } });\n")
    text = with_cameras(BASE, "  m: {preset: medium, who: ana}\n  pm: {preset: medium, who: ana, push: 2}\n").replace("cast:", "plugins: [push.js]\ncast:", 1)
    f = tmp_path / "film.yaml"
    f.write_text(text)
    film = fm.Film(f)
    c2 = fm.catalog(film.plugins)
    spec, probs, _, _ = fm.check_film(film, cat=c2, measure=False)
    assert probs == [], probs
    with page_of(film, spec) as p:
        m, pm = p.pg.evaluate(CAMV_JS, [["m", "pm"], [3]])
    assert abs(pm[0][5] * 1.2 - m[0][5]) < 1e-9
    probs, _, _, _ = check_text(tmp_path, with_cameras(BASE, "  sh: {preset: medium, who: ana, shake: {amp: 1, sped: 2}}\n"), cat)
    assert any("no shake setting 'sped'" in p and "rate" in p for p in probs), probs


# ---------- 6. blends ----------
KEYCAMS = ("  k1: {keys: [{t: 0, yaw: 350, pitch: 30, c: [100, 100, 20], e: 60}]}\n"
           "  k2: {keys: [{t: 0, yaw: 40, pitch: 20, c: [120, 100, 20], e: 30}]}\n")


# R4-3b: at e 60 and 30 the blend held Ben cut by the frame edge from 4.38 s (its picture judge refused it); framed wider
# (80 to 60) it frames everyone cleanly, and the arithmetic is the same: yaw the short way, pitch, centre and size lerped
BLENDCAMS = ("  k1: {keys: [{t: 0, yaw: 350, pitch: 30, c: [100, 100, 20], e: 80}]}\n"
             "  k2: {keys: [{t: 0, yaw: 40, pitch: 20, c: [120, 100, 20], e: 60}], hide: [car]}\n")


def test_cams_a_blend_eases_between_two_cameras(tmp_path, cat):
    """[t, cam, {blend: 2}] eases from the camera before over 2 s: yaw the short way (350 to 40 through 15, not
    through 195), pitch, centre and size lerped; before t the old camera, after t + 2 the new one exactly."""
    # k2 cheats the parked car out: on the way this keyed blend drew Ana's feet on its top edge for 0.5 s, which the
    # blend's picture judge refuses (src/cameras/_blendjudge.js, docs/gaps.md R4-3); this test measures the arithmetic
    probs, film, _, spec = check_text(tmp_path, with_cameras(BASE, BLENDCAMS, "  cut: {auto: true, seed: 1}\n  bl: [[0, k1], [4, k2, {blend: 2}]]"), cat)
    assert probs == [], probs
    with page_of(film, spec) as p:
        v = p.pg.evaluate("""() => { const C = window.__COMPILED, ed = C.cfg.edits.bl, at = t => C.cams[window.__film.shotAt(ed, t)].at(t);
          return [3.9, 5, 6.01].map(t => { const c = at(t); return [c.yaw, c.pitch, ...c.c, c.e]; }); }""")
        p.pg.evaluate("() => window.__seek('bl', 5)")
        assert not p.errors, p.errors
    before, mid, after = v
    assert before == [350, 30, 100, 100, 20, 80], before
    assert abs(((mid[0] + 360) % 360) - 15) < 1e-6 and abs(mid[1] - 25) < 1e-6 and abs(mid[2] - 110) < 1e-6 and abs(mid[5] - 70) < 1e-6, mid
    assert after == [40, 20, 120, 100, 20, 60], after


def test_cams_a_blend_too_fast_for_the_turn_rule_is_refused(tmp_path, cat):
    text = with_cameras(BASE, KEYCAMS, "  cut: {auto: true, seed: 1}\n  bl: [[0, k1], [4, k2, {blend: 0.4}]]")
    probs, _, _, _ = check_text(tmp_path, text, cat)
    hit = [p for p in probs if "turns" in p and "degrees a second" in p and "make blend: at least" in p]
    assert hit, probs
    line = int(re.search(r":(\d+):", hit[0]).group(1))
    assert "blend: 0.4" in text.splitlines()[line - 1], (hit[0], text.splitlines()[line - 1])
    probs, _, _, _ = check_text(tmp_path, with_cameras(BASE, KEYCAMS, "  cut: {auto: true, seed: 1}\n  bl: [[0, k1, {blend: 1}]]"), cat)
    assert any("first row" in p for p in probs), probs




def test_cams_a_pin_can_blend_in(tmp_path, cat):
    """A pin with blend: eases in from the edit's shot before it, and the eased camera is judged by the turn rule."""
    edit = "  cut: {auto: true, seed: 1, pin: [{at: sit_q, camera: close, blend: 1.2}]}"
    probs, film, ex, spec = check_text(tmp_path, with_cameras(PIN_BASE, "", edit), cat)
    assert probs == [], probs
    with page_of(film, spec) as p:
        rows = p.pg.evaluate("() => window.__COMPILED.cfg.edits.cut")
    row = next(r for r in rows if r[1].startswith("blend_"))
    assert row[1].startswith("blend_") and row[1].endswith("_close"), rows
    # a pin turned 90 degrees from the shot the edit would pick before it (yaw 165 against 75): the edit picks the shot
    # before so that the 1.2 s blend into the pin turns no faster than the turn rule allows, measured on the blend
    cams = "  turned: {preset: wide, who: ana, yaw: 165, pitch: 38, distance: 32.479, smooth: 1.2, avoid: false}\n"
    edit = "  cut: {auto: true, seed: 1, pin: [{at: 8.658, camera: turned, dur: 1.8, blend: 1.2}]}"
    probs, film, ex, spec = check_text(tmp_path, with_cameras(PIN_BASE, cams, edit), cat)
    assert probs == [], probs
    with page_of(film, spec) as p:
        sw = p.pg.evaluate("""() => { const C = window.__COMPILED, r = C.cfg.edits.cut.find(x => x[1].startsWith('blend_'));
          return r && [r[1], PM.film.swingOf(C.cams[r[1]].at, r[0], r[0] + 1.2).deg, PM.film.SWING]; }""")
    assert sw and sw[0].endswith("_turned") and sw[1] <= sw[2], sw



# ---------- 7. the rail camera ----------
def test_cams_rail_travels_its_path_aiming_at_its_subject(tmp_path, cat):
    """A rail camera stands at the first point until from:, at the last after to:, moves along the path between
    (eased), and always looks from where it stands at its subject."""
    cams = "  rl: {preset: rail, path: [[20, 30], [100, 20], [180, 40]], look: ana, from: 2, to: 8, pitch: 14}\n"
    probs, film, _, spec = check_text(tmp_path, with_cameras(BASE, cams), cat)
    assert probs == [], probs
    with page_of(film, spec) as p:
        r = p.pg.evaluate("""() => { const C = window.__COMPILED, W = C.world, cam = C.cams.rl, path = makePath([[20, 30], [100, 20], [180, 40]]);
          return [0.5, 2, 3.5, 5, 6.5, 8, 9].map(t => { const c = cam.at(t), k = ease(seg(t, 2, 8)), pos = path.at(k * path.len), tg = W.smooth(tt => W.focus('ana', tt), t, .5);
            const want = Math.atan2(pos[1] - tg[1], pos[0] - tg[0]) * 180 / Math.PI, d = ((c.yaw - want) % 360 + 540) % 360 - 180;
            return { t, err: Math.abs(d), pitch: c.pitch, pos, cdist: Math.hypot(c.c[0] - tg[0], c.c[1] - tg[1]) }; }); }""")
    for x in r:
        assert x["err"] < 1e-6 and x["pitch"] == 14 and x["cdist"] < 1e-6, x
    assert r[0]["pos"] == [20, 30] and r[-1]["pos"] == [180, 40], r
    xs = [x["pos"][0] for x in r]
    assert xs == sorted(xs) and len(set(xs)) >= 5, xs
    probs, _, _, _ = check_text(tmp_path, with_cameras(BASE, "  rl: {preset: rail, path: [bench.frnt, [10, 10]], look: ana}\n"), cat)
    assert any("path[0]" in p and "bench.front" in p for p in probs), probs


# ---------- 8. director styles ----------
def test_cams_a_style_sets_the_pace_the_sizes_and_the_handheld(tmp_path, cat):
    """style: documentary (library/directors/documentary.yaml): no shot under its min_shot (2.2 s), every camera the
    edit makes after the opening is handheld at its shake (0.6), and its shots take the style's sizes (a speaker
    at MCU when the preset takes a size); a wrong style name lists the styles."""
    talk = (ROOT / "tests" / "films" / "talk.yaml").read_text()
    probs, film, ex, spec = check_text(tmp_path, talk.replace("edits:\n  cut: auto", "edits:\n  cut: {auto: true, seed: 1, style: documentary}"), cat)
    assert probs == [], probs
    shots = ex["cut"]
    assert min(s["t1"] - s["t0"] for s in shots) >= 2.2 - 1e-3, [(s["t0"], s["t1"]) for s in shots]
    with page_of(film, spec) as p:
        cams = p.pg.evaluate("(names) => names.map(n => { const c = window.__COMPILED.cams[n]; return [n, c.preset, c.params.shake == null ? null : c.params.shake, c.params.size || null, c.params.distance == null ? null : c.params.distance]; })",
                             [s["camera"] for s in shots])
    made = [c for s, c in zip(shots, cams) if s["idiom"] != "establish"]
    assert made and all(c[2] == .6 for c in made), cams
    # the style's size goes on the cameras the edit makes from an idiom's own list; a framing variant or a search-round
    # camera gives its own distance: and keeps it (src/cameras/_styles.js), so it is not held to the size
    sized = [c for s, c in zip(shots, cams) if s["idiom"] == "speaker" and c[1] in ("closeup", "medium") and c[4] is None]
    assert all(c[3] == "MCU" for c in sized), cams
    # style: classic (sizes: {moving: FS}): the walk in talk.yaml is filmed by a camera that takes FS, measured on its
    # framing: half the framed box at least FS's e in actor heights (more only when the edit widens it to include
    # someone) and under LS's, and the band FS keeps is in the frame
    probs, film, ex, spec = check_text(tmp_path, talk.replace("edits:\n  cut: auto", "edits:\n  cut: {auto: true, seed: 1, style: classic}"), cat)
    assert probs == [], probs
    moving = [s for s in ex["cut"] if s["idiom"] == "moving"]
    assert moving, [(s["idiom"], s["camera"]) for s in ex["cut"]]
    with page_of(film, spec) as p:
        got = p.pg.evaluate("""(shots) => shots.map(s => { const C = window.__COMPILED, W = C.world, cam = C.cams[s.camera], t = (s.t0 + s.t1) / 2,
          S = PM.film.size('FS'), who = cam.who, c = cam.at(t);
          return { cam: s.camera, size: cam.params.size || null, e: c.e / W.actors[who].H, want: S.e, wider: PM.film.size('LS').e,
                   band: PM.film.inView(c, vb => S.frames.map(k => (P(...W.pos(who, t, k))[1] - vb[1]) / vb[3])) }; })""", moving)
    for g in got:
        assert g["size"] == "FS" and g["want"] * .98 <= g["e"] < g["wider"], g
        assert all(0 < y < 1 for y in g["band"]), g
    probs, _, _, _ = check_text(tmp_path, talk.replace("edits:\n  cut: auto", "edits:\n  cut: {auto: true, style: documentry}"), cat)
    assert any("'documentry'" in p and "did you mean 'documentary'" in p for p in probs), probs


def test_cams_the_edit_s_own_options_win_over_its_style(tmp_path, cat):
    talk = (ROOT / "tests" / "films" / "talk.yaml").read_text()
    probs, _, ex, _ = check_text(tmp_path, talk.replace("edits:\n  cut: auto", "edits:\n  cut: {auto: true, seed: 1, style: documentary, min_shot: 1.6}"), cat)
    assert probs == [], probs
    assert min(s["t1"] - s["t0"] for s in ex["cut"]) < 2.2, [(s["t0"], s["t1"]) for s in ex["cut"]]


# a test rule that opens a narrow window between the coarse search's steps, for one shot (T0): a camera of the search
# round its subject passes only at yaw Y (3 degrees either side) and a distance strictly between LO and HI, a band that
# lies between two of the coarse grid's three distances; elsewhere it fails once per 7.5 degrees and once per 25% of
# distance away, so the cameras nearest the window score best (a near miss, as the far end of a size ladder is on a real
# set: docs/gaps.md Z5); every other camera fails 30 times. LO -1: every camera of the search passes (to find its angle)
NARROW = """PM.define('rule', 'narrow_window', { doc: 'the test passes one narrow window of the search for one shot',
  judge: ctx => { if (Math.abs(ctx.s.t0 - T0) > .01) return [];
    const P = ctx.cam.params || {}; if (typeof P.yaw !== 'number' || !ctx.cam._grid) return Array.from({ length: 30 }, (_, i) => 'not in the search round the subject ' + i);
    if (LO < 0) return [];
    const dy = Math.abs(((P.yaw - Y) % 360 + 540) % 360 - 180), d = P.distance, off = d > LO && d < HI ? 0 : Math.ceil(Math.abs(Math.log(d / Math.sqrt(LO * HI))) / Math.log(1.25));
    const n = (dy < 3 ? 0 : Math.ceil(dy / 7.5)) + off; return Array.from({ length: n }, (_, i) => 'outside the window ' + i); } });
"""
WORLDS = (ROOT / "films" / "demo-worlds.yaml").read_text()    # a film whose shots the coarse search can film (the test films settle for least bad)


def test_cams_a_new_edit_rule_is_one_plugin_file(tmp_path, cat):
    """(docs/gaps.md M5) an edit rule is a plugin: PM.define('rule', NAME, {judge(ctx) -> [why]}) in src/rules/ or a film's own
    .js plugin; the automatic edit turns a camera down for what it returns, with the why, and no edit of src/edit.js."""
    probs, _, ex, _ = check_text(tmp_path, WORLDS, cat)   # demo-worlds: shots the edit films clean (BASE now settles for least bad)
    assert probs == [], probs
    shot = min((s for s in ex["cut"] if s["idiom"] != "establish" and s["why"].startswith("passes every")), key=lambda s: len(s["rejected"]))   # a clean pick: refused, another is taken (explain lists at most 200 rejected)
    (tmp_path / "refuse.js").write_text(
        "PM.define('rule', 'refuse_one_camera', { doc: 'the test refuses one camera',\n"
        f"  judge: ctx => ctx.cam.name === {json.dumps(shot['camera'])} ? ['refused by the test rule'] : [] }});\n")
    probs, _, ex2, _ = check_text(tmp_path, WORLDS.replace("\ncast:", "\nplugins: [refuse.js]\ncast:", 1), cat)
    assert probs == [], probs
    after = next(s for s in ex2["cut"] if abs(s["t0"] - shot["t0"]) < .01)
    assert after["camera"] != shot["camera"], (shot["camera"], after)
    assert any(r["camera"] == shot["camera"] and "refused by the test rule" in r["why"] for r in after["rejected"]), after["rejected"][:5]


def test_cams_a_new_cut_rule_is_one_plugin_file_and_sees_the_shot_before(tmp_path, cat):
    """(docs/gaps.md M5, mod5 left) the cut's own rules (the shot before, the line, the pin after) are plugins too:
    PM.define('cut', NAME, {judge(ctx) -> [why]}) in src/cuts/ or a film's own .js; ctx.prev is the shot before, so a
    film's cut rule can refuse a clean pick for what came before it, with its why, and no edit of src/edit.js. The four
    built in (jump_before, crosses_line, jump_after_pin, blend_into_pin) are registered there."""
    probs, _, ex, _ = check_text(tmp_path, WORLDS, cat)   # demo-worlds: shots the edit films clean (BASE settles for least bad)
    assert probs == [], probs
    shots = ex["cut"]
    i, shot = min(((i, s) for i, s in enumerate(shots) if i and s["idiom"] != "establish" and s["why"].startswith("passes every")),
                  key=lambda x: len(x[1]["rejected"]))          # the explain row lists at most 200 rejected cameras: one with room
    before = shots[i - 1]["camera"]
    (tmp_path / "cutrule.js").write_text(
        "PM.define('cut', 'refuse_after_one_camera', { doc: 'the test refuses one camera after a given one',\n"
        f"  judge: ctx => ctx.prev && ctx.prev.cam.name === {json.dumps(before)} && ctx.cam.name === {json.dumps(shot['camera'])} ? ['refused by the test cut rule'] : [] }});\n")
    probs, _, ex2, _ = check_text(tmp_path, WORLDS.replace("\ncast:", "\nplugins: [cutrule.js]\ncast:", 1), cat)
    assert probs == [], probs
    after = next(s for s in ex2["cut"] if abs(s["t0"] - shot["t0"]) < .01)
    assert after["camera"] != shot["camera"], (shot["camera"], after)
    assert any(r["camera"] == shot["camera"] and "refused by the test cut rule" in r["why"] for r in after["rejected"]), after["rejected"][:5]
    names = {p.stem for p in (ROOT / "src" / "cuts").glob("[!_]*.js")}
    assert {"jump_before", "crosses_line", "jump_after_pin", "blend_into_pin"} <= names, names


def _narrow(tmp_path, cat, t0, y=0, lo=-1, hi=-1):
    js = NARROW
    for k, v in (("T0", t0), ("LO", lo), ("HI", hi), ("Y", y)):
        js = re.sub(rf"\b{k}\b", str(v), js)
    (tmp_path / "narrow.js").write_text(js)
    probs, _, ex, _ = check_text(tmp_path, WORLDS.replace("\ncast:", "\nplugins: [narrow.js]\ncast:", 1), cat)
    assert probs == [], probs
    return ex["cut"]


def test_cams_a_window_between_the_grid_steps_is_found(tmp_path, cat):
    """(docs/gaps.md Z5) when nothing passes after the 15-degree search round the subject, the edit searches finer round
    the cameras that came closest (half the yaw step, the distances and heights between) and takes the first that passes
    every rule: a window the coarse grid steps over (a distance band between two of its three distances, at the angle the
    coarse search finds) is found, not settled as least bad, and the same cut comes out every run. No rule is loosened:
    the test rule judges every camera, the fine ones too."""
    probs, _, ex, _ = check_text(tmp_path, WORLDS, cat)
    for shot in [s for s in ex["cut"] if s["idiom"] not in ("establish", "pin")]:   # a shot the coarse search round its subject can film
        first = next(s for s in _narrow(tmp_path, cat, shot["t0"]) if abs(s["t0"] - shot["t0"]) < .01)
        m = re.search(r"_g(\d+)_(\d+)_(\d+)", first["camera"])
        if m and first["why"].startswith("passes every"):
            break
    else:
        raise AssertionError("no shot that the coarse search films")
    y, d = int(m.group(1)), int(m.group(2))
    lo, hi = d * 1.05, d * 1.45                       # the grid's next distance out is 1.25 / .85 = 1.47 times this one
    runs = [[(s["t0"], s["camera"], s["why"]) for s in _narrow(tmp_path, cat, shot["t0"], y, lo, hi)] for _ in range(2)]
    assert runs[0] == runs[1], runs                                            # deterministic
    got = next(r for r in runs[0] if abs(r[0] - shot["t0"]) < .01)
    g = re.search(r"_g(\d+(?:_5)?)_(\d+)_", got[1])
    assert got[2].startswith("passes every") and g and lo - .5 < int(g.group(2)) < hi + .5, (y, lo, hi, got)


WIDER = """PM.define('rule', 'variant_only', { doc: 'the test passes one shot only on a wider, tighter or opened-up view of a camera (_w, _t, _inc)',
  judge: ctx => Math.abs(ctx.s.t0 - T0) > .01 || /_(w|t|inc)$/.test(ctx.cam.name) ? [] : ['not the view the test wants'] });
"""


def _wider(tmp_path, cat, t0, cascade=True):
    (tmp_path / "wider.js").write_text(re.sub(r"\bT0\b", str(t0), WIDER))
    text = WORLDS.replace("\ncast:", "\nplugins: [wider.js]\ncast:", 1)
    if not cascade:
        text = text.replace("cut: {auto: true, seed: 1}", "cut: {auto: true, seed: 1, cascade: false}", 1)
        assert "cascade: false" in text
    probs, _, ex, _ = check_text(tmp_path, text, cat)
    assert probs == [], probs
    return ex["cut"]


def test_cams_an_earlier_shot_is_replanned_so_a_later_one_passes(tmp_path, cat):
    """(docs/gaps.md Z5c) a shot whose only clean camera depends on the shot BEFORE it: a test rule passes one shot only on
    a wider, tighter or opened-up view of a camera, which no search makes for it (the shot before's camera is passed over before its variants
    are made). Planned one shot at a time, it settles for least bad (cascade: false shows it); the cascade plans the shot
    before again with the cameras this one could hold on from, the shot before takes such a view of its own camera,
    holds on through this one, and it is not least bad (no other shot becomes so). The same cut comes out every run."""
    probs, _, ex, _ = check_text(tmp_path, WORLDS, cat)
    assert probs == [], probs
    base = ex["cut"]
    lb0 = [s["t0"] for s in base if s["why"].startswith("nothing passed")]      # demo-worlds' own least-bad shots (the kettle at 2.4 s)
    tried = []
    for k in range(2, len(base)):
        a, b = base[k - 1], base[k]
        if a["idiom"] in ("establish", "pin") or b["idiom"] in ("establish", "pin"):
            continue
        off = _wider(tmp_path, cat, b["t0"], cascade=False)
        lb = [s["t0"] for s in off if s["why"].startswith("nothing passed")]
        tried.append((b["t0"], lb))
        if a["t0"] in lb or sorted(lb) != sorted(lb0 + [b["t0"]]):
            continue                                        # the made case: without the cascade, this shot is least bad too, nothing else changes
        runs = [_wider(tmp_path, cat, b["t0"]) for _ in range(2)]
        assert [(s["t0"], s["camera"], s["why"]) for s in runs[0]] == [(s["t0"], s["camera"], s["why"]) for s in runs[1]]   # deterministic
        cut = runs[0]
        lb1 = [s["t0"] for s in cut if s["why"].startswith("nothing passed")]
        if b["t0"] in lb1:
            tried[-1] += ("still least bad with the cascade",)   # its own rules turn those views down here (a face turned away)
            continue
        assert lb1 == lb0, [(s["t0"], s["camera"], s["why"][:120]) for s in cut]
        held = next(s for s in cut if s["t0"] <= a["t0"] + .01 and s["t1"] >= b["t1"] - .01)   # one camera through both shots
        assert re.search(r"_(w|t|inc)$", held["camera"]) and "has a clean angle" in held["why"], held
        return
    raise AssertionError(f"no shot of demo-worlds made the case: {tried}")


def test_cams_cinematic_style_reestablishes_and_caps_holds(tmp_path, cat):
    """library/directors/cinematic.yaml + reestablish / max_hold / variety options:
    - reestablish: 2 cuts back to a wider re-establishing shot after 2 tight speaker shots
    - max_hold: 6 prevents holding one camera across multiple dialogue beats past the cap
    - variety: true prefers fresh camera angles over repeating an already-used camera"""
    # 1. Garden 5-line conversation: reestablish + variety + cinematic director style
    chat = (
        "title: Cinematic chat\n"
        "set: garden\n"
        "cast:\n"
        "  mira: {from: mira, at: [100, 82], facing: [132, 76]}\n"
        "  leo: {from: leo, at: [132, 76], facing: [100, 82]}\n"
        "action:\n"
        "  - {who: mira, do: say, text: 'Line one in the garden.', to: leo, mood: happy, dur: 2.6, at: 0.5}\n"
        "  - {who: leo, do: say, text: 'Line two back to you.', to: mira, mood: happy, dur: 2.6, after: prev}\n"
        "  - {who: mira, do: say, text: 'Line three right here.', to: leo, mood: happy, dur: 2.6, after: prev}\n"
        "  - {who: leo, do: say, text: 'Line four after two tight shots.', to: mira, mood: happy, dur: 2.6, after: prev}\n"
        "  - {who: mira, do: say, text: 'Line five to wrap up.', to: leo, mood: happy, dur: 2.6, after: prev}\n"
        "cameras:\n"
        "  wide: {preset: master, yaw: 30}\n"
        "edits:\n"
        "  cut: {auto: true, style: cinematic, seed: 2}\n"
    )
    probs, _, ex, _ = check_text(tmp_path, chat, cat)
    assert probs == [], probs
    cut = ex["cut"]
    assert any("re-establishing wider shot" in s["why"] for s in cut), [(s["t0"], s["camera"], s["why"]) for s in cut]
    # Variety: compare variety: true vs variety: false with repeated camera candidates
    chat_var = (
        chat.replace("  cut: {auto: true, style: cinematic, seed: 2}", "  cut: {auto: true, seed: 2, variety: true}")
        .replace(
            "  wide: {preset: master, yaw: 30}",
            "  wide: {preset: master, yaw: 30}\n"
            "  c1: {preset: closeup, who: mira, yaw: 20, pitch: 18}\n"
            "  c2: {preset: closeup, who: mira, yaw: 110, pitch: 18}\n"
            "  l1: {preset: closeup, who: leo, yaw: 340, pitch: 18}\n"
            "  l2: {preset: closeup, who: leo, yaw: 245, pitch: 18}",
        )
    )
    probs_v, _, ex_v, _ = check_text(tmp_path, chat_var, cat)
    assert probs_v == [], probs_v
    cams_v = [s["camera"] for s in ex_v["cut"]]
    assert len(cams_v) == len(set(cams_v)), f"variety: true should avoid repeating cameras when fresh ones pass: {cams_v}"

    # 2. max_hold: 6 breaks a long multi-beat hold on street_corner into fresh cuts
    street = (
        "title: Street hold cap\n"
        "set: street_corner\n"
        "cast:\n"
        "  sam: {from: sam, at: [86, 152], facing: [110, 176]}\n"
        "  priya: {from: priya, at: [70, 168], facing: [94, 192]}\n"
        "action:\n"
        "  - {who: sam, do: say, text: 'First warm line at the corner.', mood: happy, dur: 3.5, at: 0.4}\n"
        "  - {who: priya, do: say, text: 'Second line right beside the bakery.', mood: happy, dur: 3.5, after: prev}\n"
        "  - {who: sam, do: say, text: 'Third line under the streetlamp.', mood: happy, dur: 3.5, after: prev}\n"
        "  - {who: priya, do: say, text: 'Fourth line before we sit down.', mood: happy, dur: 3.5, after: prev}\n"
        "cameras:\n"
        "  wide: {preset: master, yaw: 30}\n"
        "edits:\n"
        "  cut: {auto: true, seed: 2, max_hold: 6.0}\n"
    )
    probs_h, _, ex_h, _ = check_text(tmp_path, street, cat)
    assert probs_h == [], probs_h
    longest = max(s["t1"] - s["t0"] for s in ex_h["cut"])
    assert longest <= 7.0, f"max_hold: 6.0 should cap holds across beats, got {longest:.2f}s: {[(s['t0'], s['t1'], s['camera']) for s in ex_h['cut']]}"
