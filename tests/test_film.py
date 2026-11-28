"""bin/film and the film compiler (src/stage.js, src/edit.js, src/actions, src/cameras): behaviour, not source text.

Needs Playwright + Chromium. The films under films/*.yaml are the examples; tests/films/*.yaml are fixtures."""
from __future__ import annotations

import hashlib
import importlib.machinery
import importlib.util
import json
import math
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "films"
EXAMPLES = sorted(p for p in (ROOT / "films").glob("*.yaml"))


def _film_module():
    loader = importlib.machinery.SourceFileLoader("film_cli", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_cli", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


fm = _film_module()
sys.path.insert(0, str(ROOT / "bin"))
import film_measure as fmz                     # noqa: E402  measurements shared with the gate (bin/film gate)
import film_gate as _gate                      # noqa: E402
FACE_COVER = _gate.load_checks(fm)["face_hidden"].FACE_COVER   # a test may name a check; engine code never does (M4)


@pytest.fixture(scope="module", autouse=True)
def _one_browser_per_module():
    """bin/film shares one browser per process; close it so the other test files can start their own."""
    yield
    fm.close_browser()


@pytest.fixture(scope="module")
def cat():
    pytest.importorskip("playwright.sync_api")
    return fm.catalog()


def check_text(tmp_path, text, cat):
    """Run check on a film written from text; -> (problems, film)."""
    f = tmp_path / "film.yaml"
    f.write_text(text)
    film = fm.Film(f)
    _, probs, ex, steps = fm.check_film(film, cat=cat, measure=False)   # about the messages: no need to render the cut
    return probs, film, ex, steps


BASE = (FIX / "base.yaml").read_text() if (FIX / "base.yaml").is_file() else ""


def test_the_base_fixture_is_clean(tmp_path, cat):
    probs, film, _, steps = check_text(tmp_path, BASE, cat)
    assert probs == []
    assert film.duration > 5 and len(steps) >= 5


# one mistake of each class: (what to change in base.yaml, the words the message must contain, the line it must name)
MISTAKES = [
    ("title: Two friends", "titel: Two friends", ["unknown key 'titel'", "did you mean 'title'"], "titel:"),
    ("  ana: {from: ada", "  ana: {from: adda", ["adda", "ada"], "  ana:"),
    ("set: street_corner", "set: street_cornr", ["street_cornr", "did you mean 'street_corner'"], "set:"),
    ("do: walk, to: bench.front", "do: wlak, to: bench.front", ["'wlak'", "did you mean 'walk'"], "do: wlak"),
    ("do: walk, to: bench.front", "do: walk, to: bench.frnt", ["no place 'bench.frnt'", "bench.front"], "bench.frnt"),
    ("text: \"Morning!\"", "text: \"Morning!\", loud: true", ["unknown key 'loud'", "valid here"], "loud: true"),
    ("{who: ana, do: wave", "{who: bob, do: wave", ["'bob' is not in the cast", "ana"], "who: bob"),
    ("close: {preset: closeup, who: ana}", "close: {preset: closeup}", ["needs who"], "close:"),
    ("cut: {auto: true, seed: 1}", "cut: [[0, wide], [2, nowhere]]", ["no camera 'nowhere'"], "cut:"),
    ("  - {who: ana, do: wave", "  - {who: ana, do: give, to: ben}\n  - {who: ana, do: wave", ["holds nothing"], "do: give"),
    ("{who: ana, do: say", "{who: ana, do: say, after: nothing", ["'nothing' is no step id"], "after: nothing"),
]


@pytest.mark.parametrize("old,new,words,line_has", MISTAKES, ids=[m[2][0][:30] for m in MISTAKES])
def test_check_names_each_mistake_on_its_line(tmp_path, cat, old, new, words, line_has):
    assert old in BASE, f"fixture changed: {old!r} not in base.yaml"
    text = BASE.replace(old, new, 1)
    probs, _, _, _ = check_text(tmp_path, text, cat)
    hit = [p for p in probs if all(w in p for w in words)]
    assert hit, f"no message with {words}: {probs}"
    line = int(re.search(r":(\d+):", hit[0]).group(1))
    assert line_has in text.splitlines()[line - 1], (hit[0], text.splitlines()[line - 1])


def test_a_walk_to_where_you_already_are_is_no_walk(tmp_path, cat):
    """A zero-length walk once divided by zero: the actor's position became NaN and every camera lost them."""
    text = BASE.replace("  - {who: ana, do: wave", "  - {who: ana, do: walk, to: ana}\n  - {who: ana, do: walk, to: bench.front}\n  - {who: ana, do: wave", 1)
    probs, film, _, _ = check_text(tmp_path, text, cat)
    assert not any("no position" in p for p in probs), probs
    html = fm.page_html("z", fm.plugin_files(film.plugins), film.library, film.expand(), True)
    with fm.Page(html) as p:
        bad = p.pg.evaluate("""() => { const W = window.__COMPILED.world, out = [];
          for (let t = 0; t < W.duration; t += .2) for (const [id, q] of Object.entries(W.at(t).poses)) if (!q.off && !Number.isFinite(q.x)) out.push([id, t]);
          return out.slice(0, 3); }""")
    assert bad == [], bad


def test_duplicate_key_is_an_error(tmp_path, cat):
    text = BASE.replace("title: Two friends", "title: Two friends\ntitle: Again", 1)
    probs, _, _, _ = check_text(tmp_path, text, cat)
    line = text.splitlines().index("title: Again") + 1
    assert any("written twice" in p and f":{line}:" in p for p in probs), probs


def test_speaking_before_entering_and_two_in_one_spot(tmp_path, cat):
    text = BASE.replace("  - {who: ben, do: enter", "  - {who: ben, do: say, text: \"Too soon\", at: 0}\n  - {who: ben, do: enter", 1)
    probs, _, _, _ = check_text(tmp_path, text, cat)
    assert any("before entering" in p for p in probs), probs
    text = BASE.replace("  ana: {from: ada}", "  ana: {from: ada, at: bench.front}\n  cat2: {from: marmalade, at: bench.front}", 1)
    probs, _, _, _ = check_text(tmp_path, text, cat)
    assert any("same spot" in p for p in probs), probs


def test_strict_yaml_keeps_words_as_written(tmp_path, cat):
    text = BASE.replace("text: \"Morning!\"", "text: no", 1).replace("text: \"Shall we sit?\"", "text: 9.30", 1)
    text = text.replace("  ben: {from: leo}", "  ben: {from: leo, name: Null}", 1)
    probs, film, _, _ = check_text(tmp_path, text, cat)
    assert probs == []
    texts = [s.get("text") for s in film.data["action"] if s.get("do") == "say"]
    assert "no" in texts and "9.30" in texts, texts
    assert film.data["cast"]["ben"]["name"] == "Null"


def test_the_loader_reads_yaml_1_2_words_as_words():
    data, lines, raw, probs = fm.load_strict("a: no\nb: NO\nc: on\nd: Off\ne: yes\nf: Null\ng: 9.30\nh: true\ni: ~\n", "x.yaml")
    assert probs == []
    assert data == {"a": "no", "b": "NO", "c": "on", "d": "Off", "e": "yes", "f": "Null", "g": 9.3, "h": True, "i": None}
    assert raw[("g",)] == "9.30" and lines[("f",)] == 6     # the text as written, for where a word is expected


def test_schema_is_valid_and_the_examples_pass_it():
    jsonschema = pytest.importorskip("jsonschema")
    import yaml
    sch = json.loads((ROOT / "schema" / "film.schema.json").read_text())
    jsonschema.Draft202012Validator.check_schema(sch)
    for f in EXAMPLES:
        film = fm.Film(f)
        data = fm.coerce_strings(film.data, sch, sch, (), film.raw)
        errs = sorted(jsonschema.Draft202012Validator(sch).iter_errors(data), key=str)
        assert not errs, (f.name, [e.message for e in errs[:3]])
    assert yaml  # the editor reads the same schema: first line of every example names it
    for f in EXAMPLES:
        assert f.read_text().startswith("# yaml-language-server: $schema=../schema/film.schema.json"), f.name


# ---------- every action and camera preset, and what each one does ----------
EVERY = FIX / "everything.yaml"


@pytest.fixture(scope="module")
def every(cat):
    film = fm.Film(EVERY)
    spec, probs, ex, steps = fm.check_film(film, cat=cat, measure=False)   # the world and the named cameras: the measured
    assert probs == [], probs                                               # cut reaches neither (test_the_measured_cut_reaches_only_the_cut)
    html = fm.page_html("every", fm.plugin_files(film.plugins), film.library, spec, True)
    p = fm.Page(html).__enter__()
    yield film, p
    p.__exit__()


def test_every_action_and_preset_is_used(cat, every):
    film, _ = every
    used = {s["do"] for s in film.data["action"]}
    assert used == {a["name"] for a in cat["action"]}, sorted({a["name"] for a in cat["action"]} - used)
    presets = {(c or {}).get("preset", "keys") for c in film.data["cameras"].values()}
    assert presets == {c["name"] for c in cat["camera"]}, sorted({c["name"] for c in cat["camera"]} - presets)


def test_every_camera_and_edit_seeks_cleanly(every):
    film, p = every
    clips = list(p.pg.evaluate("() => Object.keys(window.__clips)"))
    dur = p.pg.evaluate("() => window.__COMPILED.world.duration")
    for clip in clips:
        for t in (0, dur * .3, dur * .6, dur - .01):
            p.pg.evaluate("([n, t]) => window.__seek(n, t)", [clip, t])
    assert not p.errors, p.errors
    assert p.pg.evaluate("() => document.documentElement.dataset.errors || ''") == ""
    nan = p.pg.evaluate("() => /NaN|undefined|Infinity/.test(document.getElementById('art').innerHTML)")
    assert not nan


def _ev(p, js):
    return p.pg.evaluate("() => { const W = window.__COMPILED.world, S = W.steps; " + js + " }")


def test_actions_do_what_they_say(every):
    """Walk ends at its place with feet locked to the stride; open/take/put/give/set move the right state; sit sits;
    enter starts off the set; exit ends off it; drive moves the car; follow keeps its distance."""
    _, p = every
    r = _ev(p, """
      const by = d => S.filter(s => s.r.do === d), end = s => s.start + s.dur + .01, out = {};
      const w = [...by('walk'), ...by('run')].find(s => String(s.r.to).includes('.')), pe = W.pose(w.who, end(w)), goal = W.point(w.r.to, end(w));
      out.walkGap = Math.hypot(pe.x - goal[0], pe.y - goal[1]);
      // feet locked: phase advances exactly distance / stride * 2 pi over the walk
      const p0 = W.pose(w.who, w.start + .5), p1 = W.pose(w.who, w.start + 1.0), a = W.actors[w.who];
      out.lock = Math.abs((p1.phase - p0.phase) - (p1.dist - p0.dist) / w.plan.stride * 2 * Math.PI);
      const o = by('open')[0]; out.open = W.state(o.r.what.split('.')[0], end(o))[o.r.what.split('.')[1]];
      const c = by('close')[0]; out.close = W.state(c.r.what.split('.')[0], end(c))[c.r.what.split('.')[1]];
      const tk = by('take')[0], [tp, tkey] = tk.r.what.split('.'); out.takeState = W.state(tp, end(tk))[tkey]; out.takeHold = W.pose(tk.who, end(tk)).hold;
      const pt = by('put')[0]; out.putHold = W.pose(pt.who, end(pt)).hold;
      const g = by('give')[0]; out.giverHolds = !!W.pose(g.who, end(g)).held; out.takerHolds = W.pose(g.r.to, end(g)).hold;
      const st = by('set')[0]; out.set = W.state(st.r.what.split('.')[0], end(st))[st.r.what.split('.')[1]]; out.setTo = st.r.to;
      const si = by('sit')[0]; out.sit = W.pose(si.who, end(si)).sit;
      const sd = by('stand')[0]; out.stand = W.pose(sd.who, end(sd)).sit;
      const en = by('enter').find(s => s.start > .2); out.offBefore = W.pose(en.who, Math.max(0, en.start - .05)).off; out.onAfter = !W.pose(en.who, end(en)).off;
      const ex = by('exit')[0]; out.offAfter = W.pose(ex.who, end(ex)).off;
      const dr = by('drive')[0], car = dr.plan.car; out.carMoved = Math.hypot(W.at(end(dr)).place[car].at[0] - W.props[car].at[0], W.at(end(dr)).place[car].at[1] - W.props[car].at[1]);
      const fo = by('follow')[0], tm = (fo.start + end(fo)) / 2, q = W.pose(fo.who, tm), tg = W.pose(fo.r.target, tm);
      out.followGap = Math.hypot(q.x - tg.x, q.y - tg.y) / fo.plan.dist;
      // along the target's own track: from the last moment it stood where the follower now is, to where it is now
      let along = null; { let best = 1e9, tb = null; for (let t = fo.start; t <= tm; t += .05){ const p = W.pose(fo.r.target, t); if (p.off) continue; const d = Math.hypot(p.x - q.x, p.y - q.y); if (d < best){ best = d; tb = t; } }
        if (tb != null && best < 6){ along = 0; for (let t = tb; t < tm; t += .05){ const a = W.pose(fo.r.target, t), b = W.pose(fo.r.target, Math.min(tm, t + .05)); along += Math.hypot(b.x - a.x, b.y - a.y); } } }
      out.followAlong = along == null ? null : along / fo.plan.dist;
      const ju = by('jump')[0]; out.jump = W.pose(ju.who, ju.start + ju.dur / 2).jump;
      const wv = by('wave')[0]; out.wave = W.pose(wv.who, wv.start + wv.dur / 2).wave;
      const sy = by('say')[0]; out.talk = W.pose(sy.who, sy.start + sy.dur / 2).talk; out.lines = W.lines.length;
      const tu = by('turn')[0]; const te = tu.start + tu.dur; out.turnErr = Math.abs(Math.atan2(Math.sin(W.pose(tu.who, te).h - tu.plan.h1), Math.cos(W.pose(tu.who, te).h - tu.plan.h1)));
      return out;""")
    assert r["walkGap"] < 1.0, r
    assert r["lock"] < 1e-3, r                      # a sliding foot is off by whole radians
    assert r["open"] == 1 and r["close"] == 0, r
    assert r["takeState"] == 0 and r["takeHold"] == pytest.approx(1, abs=1e-3), r
    assert r["putHold"] == 0, r
    assert not r["giverHolds"] and r["takerHolds"] == pytest.approx(1, abs=1e-3), r
    assert r["set"] == pytest.approx(r["setTo"]), r
    assert r["sit"] == pytest.approx(1, abs=1e-3) and r["stand"] == pytest.approx(0, abs=1e-3), r
    assert r["offBefore"] and r["onAfter"] and r["offAfter"], r
    assert r["carMoved"] > 20, r
    # keeps the distance it was given, measured along the target's own track (where the track bends, the straight line
    # between them is shorter; it is still never closer than the two bodies need)
    assert r["followAlong"] is None or .85 < r["followAlong"] < 1.15, r    # (None: it waits off the track, the straight line below holds)
    assert .7 < r["followGap"] < 1.15, r                      # and in a straight line (as before)
    assert r["jump"] > 3 and r["wave"] > .5 and r["talk"] > .1 and r["lines"] >= 1, r
    assert r["turnErr"] < 1e-6, r


def test_walkers_never_pass_through_props(every):
    _, p = every
    hits = _ev(p, """
      const feet = PM.film.solids(W).filter(b => b.box[0][2] < W.base + 20 && b.box[1][2] - b.box[0][2] > 1.5).map(b => b);
      const bad = [];
      for (const s of S.filter(s => ['walk', 'run', 'enter', 'exit', 'sit'].includes(s.r.do))) for (let t = s.start; t < s.start + s.dur; t += .05){
        const q = W.pose(s.who, t);
        for (const b of feet) if (q.x > b.box[0][0] + .5 && q.x < b.box[1][0] - .5 && q.y > b.box[0][1] + .5 && q.y < b.box[1][1] - .5
                                && !(s.r.do === 'sit')) bad.push([s.label, b.id, +t.toFixed(2)]);
      }
      return bad.slice(0, 5);""")
    assert hits == [], hits


def test_every_preset_keeps_its_subject_in_frame(every):
    """At three times each, a camera's subject (its who:) is inside the frame and nothing gives NaN."""
    _, p = every
    out = _ev(p, """
      const VW = innerWidth, VH = innerHeight, bad = [];
      for (const [name, cam] of Object.entries(window.__COMPILED.cams)){ if (cam.auto || !cam.who) continue;
        for (const t of [W.duration * .25, W.duration * .5, W.duration * .75]){
          const c = cam.at(t); if (![c.yaw, c.pitch, c.e, ...c.c].every(Number.isFinite)) { bad.push([name, t, 'NaN']); continue; }
          for (const id of [].concat(cam.who)){ if (W.pose(id, t).off) continue;
            const y = YAW, pi = PITCH; setView(c.yaw, c.pitch); const vb = frameBox(c.c, c.e, VW, VH), q = P(...W.pos(id, t, cam.frames[1] > 1 ? .9 : .9)); setView(y, pi);
            if (!(q[0] > vb[0] && q[0] < vb[0] + vb[2] && q[1] > vb[1] && q[1] < vb[1] + vb[3])) bad.push([name, +t.toFixed(1), id]); } } }
      return bad;""")
    assert out == [], out


# ---------- the automatic edit ----------
def _edit_facts(f: Path, cat, seed=None, cameras=None):
    film = fm.Film(f)
    if cameras:
        film.data.setdefault("cameras", {}).update(cameras)
    if seed is not None:
        film.data.setdefault("edits", {})["cut"] = {"auto": True, "seed": seed}
    spec, probs, ex0, _ = fm.check_film(film, cat=cat)                  # measures each shot's blank paper on its render
    assert probs == [], probs
    measured = {(n, r["t0"]): (r.get("fill") or {}).get("paper_px") for n, rows in ex0.items() for r in rows}
    html = fm.page_html("e", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        facts = p.pg.evaluate("""() => { const C = window.__COMPILED, W = C.world, out = {};
          for (const [name, shots] of Object.entries(C.explain)){
            const ed = C.cfg.edits[name], ang = [];
            for (let i = 1; i < ed.length; i++){ const a = C.cams[ed[i-1][1]].at(ed[i][0]), b = C.cams[ed[i][1]].at(ed[i][0]);
              const u = camBasis(a.yaw, Math.max(.5, a.pitch)).V, v = camBasis(b.yaw, Math.max(.5, b.pitch)).V;
              const deg = Math.acos(Math.max(-1, Math.min(1, u[0]*v[0] + u[1]*v[1] + u[2]*v[2]))) * 180 / Math.PI;
              ang.push(Math.max(a.e / b.e, b.e / a.e) >= 1.8 ? 90 : deg); }       // a clear change of size counts as a new angle
            out[name] = { edit: ed, shots, angles: ang, first: C.cams[ed[0][1]].preset, dur: W.duration }; }
          return out; }""")
    for n, x in facts.items():
        for s in x["shots"]:
            s["fill"]["paper_px"] = measured.get((n, s["t0"]))
    # (lane hand) a hand edit ([[t, camera], ...]) is now judged as pins and has explain rows too; these facts are the
    # automatic edits' (miras-letter's hand `film` and `cut`: a keys camera first, an opening wide with no subject)
    hand = {n for n, v in (film.data.get("edits") or {}).items() if isinstance(v, list)}
    return {n: x for n, x in facts.items() if n not in hand}


@pytest.mark.parametrize("f", [e for e in EXAMPLES if "cut" in (e.read_text())], ids=lambda p: p.stem)
def test_auto_edit_obeys_its_rules(cat, f):
    facts = _edit_facts(f, cat)
    autos = {k: v for k, v in facts.items()}
    assert autos, "no automatic edit"
    for name, x in autos.items():
        ed, shots = x["edit"], x["shots"]
        assert x["first"] == "master", (name, ed[0])                         # establishing master first
        starts = [s[0] for s in ed] + [x["dur"]]
        assert min(b - a for a, b in zip(starts, starts[1:])) >= 1.6 - 1e-6, (name, ed)      # no shot under 1.6 s
        assert all(ed[i][1] != ed[i + 1][1] for i in range(len(ed) - 1))
        # every rule holds, except on a shot the edit itself reports as "nothing passed every rule" (at most two a film),
        # and even there the picture rules hold (in frame, no prop or person in the way, no head cut, not too far out)
        relaxed = {s["t0"] for s in shots if s["why"].startswith("nothing passed")}
        assert len(relaxed) <= 2, [(s["t0"], s["why"]) for s in shots if s["t0"] in relaxed]
        for s in shots:
            if s["t0"] in relaxed:
                assert not re.search(r"loses|blocked|hidden behind|head off|too far out", s["why"]), s
        cut_at = {round(a[0], 2): i for i, a in enumerate(ed)}
        for s in shots:
            i = cut_at.get(round(s["t0"], 2))
            if s["t0"] not in relaxed and i:
                assert x["angles"][i - 1] >= 30 - 1e-6, (name, s["t0"], x["angles"][i - 1])   # no jump cut: 30 degrees or 1.8x the size
                assert "crosses the line" not in s["why"], s                                       # 180-degree rule
        assert len(ed) >= 5, (name, ed)


# the films as written, and tea-time offered its own far-out wide camera on Nana (the edit tries a film's own cameras first)
FILL_CASES = [(f, None) for f in EXAMPLES] + [(ROOT / "films" / "tea-time.yaml", {"far": {"preset": "wide", "who": "nana", "distance": 160}})]


@pytest.mark.parametrize("f,cams", FILL_CASES, ids=[f.stem + ("+far" if c else "") for f, c in FILL_CASES])
def test_auto_edit_never_picks_a_small_picture_in_an_empty_frame(cat, f, cams):
    """The opening shows the set across 40% of the frame width or more; every other shot shows its subject at least
    25% of the frame tall, or is all set (90% of the width). Measured on the camera picked, at the middle of its shot."""
    for name, x in _edit_facts(f, cat, cameras=cams).items():
        for s in x["shots"]:
            fl = s["fill"]
            if s["idiom"] == "establish":
                assert fl["set"] >= .4, (name, s["t0"], s["camera"], fl)
            else:
                assert fl["subject"] >= .25 or fl["set"] >= .9, (name, s["t0"], s["camera"], fl)


@pytest.mark.parametrize("f", EXAMPLES, ids=lambda p: p.stem)
def test_speech_bubbles_are_readable_at_any_distance_and_never_cover_a_face(f):
    """Every line, on every camera, in the middle of the line: capitals at least 28 px tall at 1080p, and the bubble
    clear of every face on screen."""
    film = fm.Film(f)
    spec, probs, _, _ = fm.check_film(film)
    assert probs == []
    html = fm.page_html("b", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        bad = p.pg.evaluate("""() => { const W = window.__COMPILED.world, out = [], c = document.createElement('canvas').getContext('2d');
          for (const l of W.lines) for (const clip of Object.keys(window.__clips)){
            const t = (l.t0 + l.t1) / 2; window.__seek(clip, t);
            const el = document.querySelector('.pm-b'); if (!el) { out.push([clip, t, 'no bubble']); continue; }
            const cs = getComputedStyle(el); c.font = cs.fontWeight + ' ' + cs.fontSize + ' ' + cs.fontFamily;
            const cap = c.measureText('N').actualBoundingBoxAscent * 1080 / innerHeight;
            if (cap < 28) out.push([clip, +t.toFixed(1), 'capitals ' + cap.toFixed(1) + ' px']);
            for (const [x, y, w, h] of window.__BUBBLES) for (const fc of window.__FACES){
              const cx = Math.max(x, Math.min(fc.x, x + w)), cy = Math.max(y, Math.min(fc.y, y + h));
              const onScreen = fc.x > 0 && fc.x < innerWidth && fc.y > 0 && fc.y < innerHeight;
              if (onScreen && Math.hypot(cx - fc.x, cy - fc.y) < fc.r * .8) out.push([clip, +t.toFixed(1), 'covers ' + fc.id]); } }
          return out; }""")
    assert bad == [], bad[:8]


def _starter(tmp_path, set_name):
    out = tmp_path / f"starter-{set_name}.yaml"
    fm.cmd_new("starter", set_name, out)
    return out


SETS = sorted(p.stem for p in (ROOT / "library" / "sets").glob("*.yaml"))
PAPER_CASES = [("film", f) for f in EXAMPLES] + [("starter", s) for s in SETS]


@pytest.mark.parametrize("kind,what", PAPER_CASES, ids=[f"{k}-{w.stem if k == 'film' else w}" for k, w in PAPER_CASES])
def test_no_blank_paper_in_any_shot_of_any_edit_or_camera(tmp_path, kind, what):
    """Owner, 16 Nov 2026: no shot shows the blank paper round the set, the opening included. Every edit and every
    camera's coverage (cam:NAME), five times each, measured in pixels with the page's paper turned magenta: at most 2%.
    The examples and the starter film in every library set."""
    f = what if kind == "film" else _starter(tmp_path, what)
    film = fm.Film(f)
    spec, probs, _, _ = fm.check_film(film, measure=False)
    assert probs == [], probs
    html = fm.page_html("p", fm.plugin_files(film.plugins), film.library, spec, True)
    worst = []
    with fm.Page(html, (960, 540)) as p:
        clips = p.pg.evaluate("() => Object.keys(window.__clips)")
        dur = p.pg.evaluate("() => window.__COMPILED.world.duration")
        for clip in clips:
            for k in range(5):
                t = dur * (k + .5) / 5
                worst.append((round(fm.paper_share(p.pg, clip, t), 3), clip, round(t, 1)))
    worst.sort(reverse=True)
    assert worst[0][0] <= .02, worst[:5]          # where the sky may show (only above the horizon): test_the_set_stands_in_a_world


@pytest.mark.parametrize("f", [EVERY] + EXAMPLES, ids=lambda p: p.stem)
def test_entrances_and_exits_happen_on_the_board_and_nobody_is_a_ghost(f):
    """An actor coming on from a side appears at the board's edge, fully drawn; an actor leaving reaches the edge and
    goes; nobody ever stands on the paper beyond the board; nobody is see-through unless the film asks for a fade."""
    film = fm.Film(f)
    spec, probs, _, _ = fm.check_film(film, measure=False)       # the world only: the measured cut cannot change it (see below)
    assert probs == []
    html = fm.page_html("e", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        bad = p.pg.evaluate("""() => { const W = window.__COMPILED.world, [x0, y0, x1, y1] = W.bounds, out = [];
          const offBoard = q => Math.max(x0 - q.x, q.x - x1, y0 - q.y, q.y - y1, 0);
          const asked = new Set(W.steps.filter(s => s.params && s.params.fade > 0).map(s => s.who));
          for (const s of W.steps) if (['enter', 'exit'].includes(s.r.do) && PM.film.SIDES[s.r.from || s.r.to]){
            const q = W.pose(s.who, s.r.do === 'enter' ? s.start + .02 : s.start + s.dur - .02);
            if (offBoard(q) > 2) out.push([s.label, 'starts/ends off the board by ' + offBoard(q).toFixed(1)]);
            if (q.fade < 1) out.push([s.label, 'see-through at the edge']); }
          for (let t = 0; t < W.duration; t += .1) for (const id of Object.keys(W.actors)){ const q = W.pose(id, t);
            if (q.off || q.alt > 0) continue;
            if (offBoard(q) > 2) out.push([id, +t.toFixed(1), 'on the paper']);
            if (q.fade < 1 && !asked.has(id)) out.push([id, +t.toFixed(1), 'see-through']); }
          return out.slice(0, 6); }""")
    assert bad == [], bad


@pytest.mark.parametrize("f", [EVERY] + EXAMPLES, ids=lambda p: p.stem)
def test_cameras_on_a_subject_aim_inward_over_the_board(f):
    """A named camera that frames an actor and looks down (pitch over 20 degrees) keeps the centre of its view over the
    board (within 5 units), so the subject is seen against the set, not against the paper beyond its edge."""
    film = fm.Film(f)
    spec, probs, _, _ = fm.check_film(film, measure=False)       # named cameras only (auto ones are skipped): not the measured cut
    html = fm.page_html("i", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        bad = p.pg.evaluate("""() => { const W = window.__COMPILED.world, [x0, y0, x1, y1] = W.bounds, out = [];
          for (const [n, cam] of Object.entries(window.__COMPILED.cams)){ if (cam.auto || !cam.who || cam.preset === 'keys') continue;
            for (let t = .5; t < W.duration; t += .5){ const c = cam.at(t); if (c.pitch <= 20) continue;
              const V = camBasis(c.yaw, c.pitch).V, k = (c.c[2] - W.base) / V[2], G = [c.c[0] - V[0] * k, c.c[1] - V[1] * k];
              const off = Math.max(0, x0 - G[0], G[0] - x1, y0 - G[1], G[1] - y1);
              if (off > 5){ out.push([n, t, +off.toFixed(1)]); break; } } }
          return out; }""")
    assert bad == [], bad


MEASURED_REACH_JS = """() => { const C = window.__COMPILED, W = C.world, out = {steps: W.steps.map(s => [s.label, s.who, s.start, s.dur])};
  const ts = []; for (let t = 0; t < W.duration; t += .25) ts.push(t);
  out.poses = Object.keys(W.actors).map(id => ts.map(t => { const q = W.pose(id, t); return [q.x, q.y, q.h, q.off ? 1 : 0, q.fade]; }));
  out.cams = Object.entries(C.cams).filter(([n, c]) => !c.auto).map(([n, c]) => [n, ts.map(t => { const v = c.at(t); return [v.yaw, v.pitch, ...v.c, v.e]; })]);
  out.cut = Object.fromEntries(Object.entries(C.cfg.edits).map(([n, e]) => [n, e.map(x => x[1])]));
  out.problems = window.__PROBLEMS || []; return JSON.stringify(out); }"""


@pytest.mark.parametrize("f", [EVERY, ROOT / "films" / "demo-cams.yaml"], ids=lambda p: p.stem)
def test_the_measured_cut_reaches_only_the_cut(cat, f):
    """What `check` measures on the rendered frames (measure_paper) only turns cameras down for shots of the automatic cut
    (edits.NAME.exclude). So the world, the named cameras and the page's problems are the same with or without it, and
    the tests that read only those (the every fixture, entrances and exits, cameras aiming inward) check them unmeasured:
    measuring the everything fixture's crowded cut took 73-87 min cold on the Spark, three times over. Here every camera
    of every shot, its alternates included, is turned down, which is more than any measure does: the cut must change and
    nothing else may."""
    film = fm.Film(f)
    spec, probs, ex, _ = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    auto = {n: e for n, e in (spec.get("edits") or {"cut": "auto"}).items() if not isinstance(e, list)}
    assert auto, "the film has no automatic cut: the test proves nothing"

    def facts(sp):
        with fm.Page(fm.page_html("m", fm.plugin_files(film.plugins), film.library, sp, True)) as p:
            return json.loads(p.pg.evaluate(MEASURED_REACH_JS))

    before = facts(spec)
    turned = json.loads(json.dumps(spec))
    turned["edits"] = dict(turned.get("edits") or {"cut": "auto"})
    for n, e in auto.items():
        e = turned["edits"][n] = dict(e) if isinstance(e, dict) else {"auto": True}
        for r in ex.get(n, []):
            if r.get("pinned") or r.get("idiom") == "establish":
                continue
            e.setdefault("exclude", {}).setdefault(f"{r['t0']:.2f}", []).extend([r["camera"], *(r.get("alternates") or [])])
            e.setdefault("reasons", {})[f"{r['t0']:.2f}|{r['camera']}"] = "turned down by the test"
    after = facts(turned)
    assert after["cut"] != before["cut"], "turning every camera down changed no shot: the test proves nothing"
    for k in ("steps", "poses", "cams", "problems"):
        assert after[k] == before[k], k


PURE_TIME_JS = """(nearFirst) => { const C = window.__COMPILED, W = C.world, ts = [];
  for (let t = 0; t < W.duration; t += .25) ts.push(t);
  const ids = Object.keys(W.actors), cams = Object.entries(C.cams), out = [];
  if (nearFirst){ W._memo.clear(); if (W._heads) W._heads.clear(); }   // the page's own build asked for the grid times first: start the world afresh
  for (const t of ts){
    if (nearFirst) for (const d of [4e-4, -4e-4, 4e-5, -4e-5]){ const u = Math.max(0, t + d); W.at(u);
      for (const id of ids) PM.film.headAt(W, id, u); for (const [, c] of cams) c.at(u); }
    out.push([ids.map(id => { const q = W.pose(id, t); return [q.t, q.x, q.y, q.h, q.jump || 0, q.talk || 0, ...PM.film.headAt(W, id, t)]; }),   // q.t: the world folded at t reports t (a walk's spot can hold still over 4e-5 s)
              cams.map(([, c]) => { const v = c.at(t); return [v.yaw, v.pitch, ...v.c, v.e, v.roll || 0]; })]); }
  return JSON.stringify(out); }"""


def test_a_frame_is_a_pure_function_of_time(cat):
    """The world, a head and every camera at time t are the same whatever times were asked for before (cams2). Their
    memos were keyed by the time rounded (W.at and headAt to 1e-4 s, a camera and a blend to 1e-3 s), so the first time
    asked for in a bucket answered for every other: demo-cams' sam_ots moved by 1e-14 when the measured cut turned other
    cameras down (test_the_measured_cut_reaches_only_the_cut), and by a near time's motion when the edit asked for one.
    Here one page asks only for the 0.25 s grid; another asks first for times 4e-4 and 4e-5 s either side of each."""
    film = fm.Film(ROOT / "films" / "demo-cams.yaml")
    spec, probs, _, _ = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs

    def sample(near):
        with fm.Page(fm.page_html("p", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
            return json.loads(p.pg.evaluate(PURE_TIME_JS, near))

    grid, near = sample(False), sample(True)
    assert len(grid) > 40 and any(c[0] != grid[0][1][0][0] for _, cs in grid for c in cs), "no camera moves: the test proves nothing"
    bad = [(i * .25, k) for i, (a, b) in enumerate(zip(grid, near)) for k, x, y in (("poses", a[0], b[0]), ("cameras", a[1], b[1])) if x != y]
    assert bad == [], bad[:8]


CAMS_AFTER_MOUNT_JS = """(given) => { const C = window.__COMPILED, W = C.world, ts = []; for (let t = 0; t < W.duration; t += .25) ts.push(t);
  const grid = c => ts.map(t => { const v = c.at(t); return [v.yaw, v.pitch, ...v.c, v.e, v.roll || 0]; });
  return JSON.stringify(Object.entries(given).map(([n, g0]) => { const g = JSON.parse(JSON.stringify(g0)), pr = g.preset || 'keys'; delete g.preset;
    return [n, grid(C.cams[n]), grid(PM.film.makeCamera(W, n, pr, g))]; })); }"""


def test_a_camera_is_the_same_whether_first_asked_before_or_after_the_mount(cat):
    """cams2-7: a camera with screen: (a dead zone, include:) places itself through the projection P, whose origin (the
    core's OX, OY, RC, RCZ) is 0 while the film compiles and moves when the film is mounted. Its memo kept whatever it
    worked out first, so the times the automatic edit judged held the compile's rounding and the rest the mount's:
    demo-cams' sam_ots, sam_ots_in and mira_mcu moved by 1e-13 on a second page load (the edit replayed from the cache,
    nothing judged) and with the cut's cameras turned down. Here every named camera of the booted page (judged) is
    compared with the same camera made again after the mount and asked only now: exactly equal (not a tolerance)."""
    film = fm.Film(ROOT / "films" / "demo-cams.yaml")
    spec, probs, _, _ = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    given = {n: c for n, c in (spec.get("cameras") or {}).items() if isinstance(c, dict)}
    assert any("screen" in c for c in given.values()), "no camera composes on screen: the test proves nothing"
    with fm.Page(fm.page_html("mt", fm.plugin_files(film.plugins), film.library, spec, True), (480, 270)) as p:
        rows = json.loads(p.pg.evaluate(CAMS_AFTER_MOUNT_JS, given))
    bad = [(n, i * .25, max(abs(x - y) for x, y in zip(u, v))) for n, a, b in rows for i, (u, v) in enumerate(zip(a, b)) if u != v]
    assert bad == [], bad[:8]


@pytest.mark.parametrize("f", EXAMPLES, ids=lambda p: p.stem)
def test_no_cut_off_heads_and_no_hidden_faces(cat, f):
    """In every shot of the automatic cut (start, middle, end): nobody whose body is in frame has their head cut off by
    the top edge, and the shot's subject is not hidden behind another actor. Checked here on its own, not by the edit."""
    facts = _edit_facts(f, cat)
    film = fm.Film(f)
    spec, _, _, _ = fm.check_film(film, cat=cat)
    html = fm.page_html("h", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        bad = p.pg.evaluate("""(shots) => { const C = window.__COMPILED, W = C.world, out = [], VW = innerWidth, VH = innerHeight;
          for (const s of shots){ if (s.idiom === 'establish') continue; const cam = C.cams[s.camera];
            for (const t of [s.t0 + .25, (s.t0 + s.t1) / 2, s.t1 - .25]){ const c = cam.at(t), y = YAW, pi = PITCH; setView(c.yaw, c.pitch);
              const vb = frameBox(c.c, c.e, VW, VH), V = camBasis(c.yaw, Math.max(.5, c.pitch)).V;
              for (const id of Object.keys(W.actors)){ const q = W.pose(id, t); if (q.off) continue;
                const mid = P(...W.pos(id, t, .5)), top = P(...W.pos(id, t, 1.02));
                if (mid[0] > vb[0] && mid[0] < vb[0] + vb[2] && mid[1] > vb[1] && mid[1] < vb[1] + vb[3] && top[1] < vb[1]) out.push([s.t0, s.camera, +t.toFixed(1), id + ' head cut']); }
              const who = (s.subject || '').split(' + ')[0];
              if (W.actors[who] && !W.pose(who, t).off){ const h = W.pos(who, t, .85);
                for (const id of Object.keys(W.actors)){ if (id === who || W.pose(id, t).off) continue; const q = W.pose(id, t), a = W.actors[id];
                  const lam = ((q.x - h[0]) * V[0] + (q.y - h[1]) * V[1]) / (V[0] * V[0] + V[1] * V[1] || 1);
                  if (lam > 2 && Math.hypot(h[0] + lam * V[0] - q.x, h[1] + lam * V[1] - q.y) < a.H * .2 && h[2] + lam * V[2] < W.pos(id, t, 1.05)[2])
                    out.push([s.t0, s.camera, +t.toFixed(1), who + ' hidden behind ' + id]); } }
              setView(y, pi); } }
          return out; }""", facts["cut" if "cut" in facts else next(iter(facts))]["shots"])
    assert bad == [], bad[:6]


CELLS_JS = """() => { const H = window.__HORIZON, W = window.__COMPILED.world; if (!H) return null;
  const vb = H.vb, [x0, y0, x1, y1] = W.bounds, o = P(0, 0, W.base), ex = sub(P(1, 0, W.base), o), ey = sub(P(0, 1, W.base), o), det = ex[0] * ey[1] - ex[1] * ey[0];
  const cellPx = Math.max(30, 30 * 1.22 * innerWidth / vb[2]);            // about 30 world units of ground a cell (several lines of any pattern)
  const NX = Math.max(4, Math.round(innerWidth / cellPx)), NY = Math.max(3, Math.round(innerHeight / cellPx)), rows = [];
  for (let j = 0; j < NY; j++){ const row = []; for (let i = 0; i < NX; i++){
    const sx = vb[0] + vb[2] * (i + .5) / NX, sy = vb[1] + vb[3] * (j + .5) / NY;
    if (sy < H.y){ row.push('sky'); continue; }
    if (Math.abs(det) < 1e-9){ row.push('ground'); continue; }
    const dx = sx - o[0], dy = sy - o[1], gx = (dx * ey[1] - dy * ey[0]) / det, gy = (ex[0] * dy - ex[1] * dx) / det;
    row.push(gx >= x0 && gx <= x1 && gy >= y0 && gy <= y1 ? 'set' : 'ground'); } rows.push(row); }
  return { rows, NX, NY, horizonFrac: (H.y - vb[1]) / vb[3], widthUnits: vb[2] / 1.22 }; }"""


def _frame_report(pg, clip, t):
    """One frame measured: the sky share above and below the horizon (sky painted magenta), and the share of ground
    cells outside the set that are featureless (little detail AND nearly colourless: paper in another colour)."""
    import colorsys
    import io
    from PIL import Image, ImageStat
    pg.evaluate("() => { window.__SKY_PROBE = false; }")
    pg.evaluate("([n, t]) => window.__seek(n, t)", [clip, t])
    cells = pg.evaluate(CELLS_JS)
    if cells is None:
        return None
    shot = Image.open(io.BytesIO(pg.screenshot())).convert("RGB")
    pg.evaluate("""() => { window.__SKY_PROBE = true; window.__WORLD_PROBE = true;            // sky magenta, carried-on ground cyan,
      for (const el of [document.documentElement, document.body]) el.style.background = '#ffff00'; }""")   # the page's paper yellow
    pg.evaluate("([n, t]) => window.__seek(n, t)", [clip, t])
    probe = Image.open(io.BytesIO(pg.screenshot())).convert("RGB")
    pg.evaluate("""() => { window.__SKY_PROBE = false; window.__WORLD_PROBE = false;
      for (const el of [document.documentElement, document.body]) el.style.background = ''; }""")
    W, H = shot.size
    NX, NY = cells["NX"], cells["NY"]
    cw, ch = W / NX, H / NY
    sky_above = ground_above = sky_below = n_below = void = ground = 0
    hz = cells["horizonFrac"] * NY
    for j, row in enumerate(cells["rows"]):
        if abs(j + .5 - hz) < 1:                                           # the row on the horizon itself is mixed
            continue
        for i, kind in enumerate(row):
            box = (int(i * cw), int(j * ch), int((i + 1) * cw), int((j + 1) * ch))
            px = probe.crop(box).resize((6, 6)).getdata()
            mag = sum(1 for r, g, b in px if r > 200 and g < 70 and b > 200) / 36
            cyan = sum(1 for r, g, b in px if r < 70 and g > 200 and b > 200) / 36
            paper = sum(1 for r, g, b in px if r > 200 and g > 200 and b < 70) / 36
            if kind == "sky":
                sky_above += mag
                ground_above += cyan + paper                              # past the set it must be sky: not ground, not paper
                continue
            n_below += 1
            sky_below += mag
            if kind == "ground" and j + .5 > hz + max(1, NY * .08):    # not the haze strip just under the horizon
                ground += 1
                c = shot.crop(box)
                std = ImageStat.Stat(c.convert("L")).stddev[0]
                r, g, b = [v / 255 for v in ImageStat.Stat(c).mean]
                sat = colorsys.rgb_to_hsv(r, g, b)[1]
                if std < 8 and sat < .15:
                    void += 1
    seen = sky_above + ground_above                                       # above the horizon, wherever the set does not cover it
    wide = cells["widthUnits"] >= 60                                     # a void reads in a wide view; a close-up shows too little ground to judge
    return {"sky_above": sky_above / seen if seen > .5 else None, "sky_below": sky_below / n_below if n_below else 0,
            "void": void / ground if ground and wide else None, "ground_cells": ground if wide else 0, "horizon": cells["horizonFrac"]}


# and an outdoor set under each time of day (the worlds lane's env: a grade must never turn the grass into grey paper;
# demo-chars at dusk, docs/gaps.md W25)
ENV_TIMES = ["dawn", "golden", "dusk", "night"]
WORLD_CASES = [("film", f) for f in EXAMPLES] + [("starter", s) for s in SETS] + [("env", f"garden@{t}") for t in ENV_TIMES]


def _env_starter(tmp_path, what):
    set_name, time = what.split("@")
    f = _starter(tmp_path, set_name)
    text = f.read_text()
    assert "\nset: " in text, text[:300]
    f.write_text(text.replace("\nset: ", f"\nenv: {{time: {time}}}\nset: ", 1))
    return f


@pytest.mark.parametrize("kind,what", WORLD_CASES, ids=[f"{k}-{w.stem if k == 'film' else w}" for k, w in WORLD_CASES])
def test_the_set_stands_in_a_world_not_on_a_void(tmp_path, kind, what):
    """Owner, 16 Nov 2026: a set must read as a place, not a model on a table. Every edit and named camera, 4 times each:
    (i) where the horizon is in frame, what shows above it past the set is sky (98% or more: never a wall of ground),
        and below the horizon there is no sky (at most 2%: the set never floats);
    (ii) of the ground outside the set, at most 15% is a featureless void (little detail AND nearly colourless: paper
         in another colour), judged in frames at least 60 units across (a close-up shows too little ground to judge).
         The check must have seen ground outside the set in at least one such frame, or it says so."""
    f = what if kind == "film" else _env_starter(tmp_path, what) if kind == "env" else _starter(tmp_path, what)
    film = fm.Film(f)
    spec, probs, _, _ = fm.check_film(film, measure=False)
    assert probs == [], probs
    html = fm.page_html("w", fm.plugin_files(film.plugins), film.library, spec, True)
    bad, seen_ground, seen_sky = [], 0, 0
    with fm.Page(html, (960, 540)) as p:
        clips = p.pg.evaluate("() => Object.keys(window.__clips)")
        dur = p.pg.evaluate("() => window.__COMPILED.world.duration")
        for clip in clips:
            for k in range(4):
                t = dur * (k + .5) / 4
                r = _frame_report(p.pg, clip, t)
                if r is None:
                    continue
                seen_ground += r["ground_cells"]
                if r["sky_above"] is not None and r["horizon"] > .04:
                    seen_sky += 1
                    if r["sky_above"] < .98:
                        bad.append((clip, round(t, 1), "ground or paper above the horizon, not sky", round(r["sky_above"], 2)))
                if r["sky_below"] > .02:
                    bad.append((clip, round(t, 1), "sky below the horizon", round(r["sky_below"], 3)))
                if r["void"] is not None and r["void"] > .15:
                    bad.append((clip, round(t, 1), "featureless ground", round(r["void"], 2)))
    assert seen_ground > 0, "no frame showed ground outside the set: the void check verified nothing"
    assert bad == [], bad[:6]


def test_auto_edit_seed_changes_the_cut_and_repeats(cat):
    f = next(e for e in EXAMPLES if e.stem == "street-corner")         # by name: demo-street sorts first and has one cut
    a, b = _edit_facts(f, cat, 1), _edit_facts(f, cat, 1)
    assert a["cut"]["edit"] == b["cut"]["edit"]                          # the same seed, the same cut
    others = [_edit_facts(f, cat, s)["cut"]["edit"] for s in (2, 3, 5, 7)]
    assert any(o != a["cut"]["edit"] for o in others), others             # another seed can give another cut


def test_conversation_idiom_two_shot_then_over_the_shoulder(cat):
    facts = _edit_facts(FIX / "talk.yaml", cat)
    idioms = [(s["idiom"], s["camera"]) for s in facts["cut"]["shots"]]
    conv = [i for i, (k, _) in enumerate(idioms) if k == "conversation"]
    assert conv, idioms
    i = conv[0]
    assert "two_shot" in idioms[i][1], idioms
    assert any(k == "speaker" and "over_shoulder" in c for k, c in idioms[i + 1:]), idioms


# ---------- pages: build, seek, determinism, the scene folder ----------
@pytest.mark.parametrize("f", EXAMPLES, ids=lambda p: p.stem)
def test_examples_build_and_seek_with_no_page_error(tmp_path, f):
    film = fm.Film(f)
    page = fm.build(film, tmp_path / film.name, quiet=True)
    meta = __import__("yaml").safe_load((tmp_path / film.name / "scene.yaml").read_text())
    assert meta["name"] == film.name and meta["built_by"] == "bin/film" and "praisonai-motion" in meta["license"]
    assert set(meta["clips"]) >= {"cut"} | {f"cam:{c}" for c in film.data.get("cameras") or {}}
    with fm.Page("", keep=page) as p:
        for clip in meta["clips"]:
            d = p.pg.evaluate("n => window.__seek(n, 0)", clip)
            assert 0 < d <= 60
            for t in (d / 3, d * 2 / 3, d - .01):
                p.pg.evaluate("([n, t]) => window.__seek(n, t)", [clip, t])
        assert not p.errors, p.errors
        assert p.pg.evaluate("() => document.documentElement.dataset.errors || ''") == ""


def test_same_time_same_pixels_and_same_page(tmp_path):
    f = next(e for e in EXAMPLES if "miras" in e.stem)
    a = fm.build(fm.Film(f), tmp_path / "a", quiet=True)
    b = fm.build(fm.Film(f), tmp_path / "b", quiet=True)
    assert a.read_bytes() == b.read_bytes()
    with fm.Page("", keep=a) as p:
        shots = []
        for t in (9.3, 3.0, 9.3):
            p.pg.evaluate("t => window.__seek('cut', t)", t)
            shots.append(hashlib.sha256(p.pg.screenshot()).hexdigest())
    assert shots[0] == shots[2] != shots[1]


def test_miras_letter_yaml_rebuilds_the_story():
    """The YAML Mira's letter: the door opens, she walks to the mailbox, opens it, takes the letter, closes it, steps back,
    turns and waves; the seven original cameras plus rs3's path_side/at_box/wave; `film` is one moving camera and `cut`
    the hand-made cut list."""
    film = fm.Film(ROOT / "films" / "miras-letter.yaml")
    assert len(film.data["cameras"]) == 10
    dos = [s["do"] for s in film.data["action"]]
    assert [d for d in dos if d != "set"] == ["open", "enter", "walk", "turn", "open", "take", "close", "walk", "turn", "wave"], dos
    spec, probs, _, _ = fm.check_film(film)
    assert probs == []
    assert 15 < film.duration < 22


def test_a_scene_folder_never_overwrites_a_hand_made_scene(tmp_path):
    d = tmp_path / "x"
    d.mkdir()
    (d / "scene.yaml").write_text("name: x\n")
    with pytest.raises(fm.FilmError, match="hand-made"):
        fm.build(fm.Film(next(iter(EXAMPLES))), d, quiet=True)


def _schema_target(film_file: Path) -> Path:
    from urllib.parse import unquote, urlparse
    ref = film_file.read_text().splitlines()[0].split("$schema=", 1)[1]
    return Path(unquote(urlparse(ref).path)) if ref.startswith("file://") else (film_file.resolve().parent / ref).resolve()


def test_new_puts_a_schema_line_first_that_resolves_from_anywhere(tmp_path):
    inside = ROOT / "films" / "_t_" / "deep" / "x.yaml"
    try:
        for f in (tmp_path / "x.yaml", inside):
            fm.cmd_new("x", None, f)
            assert f.read_text().startswith("# yaml-language-server: $schema=")
            assert _schema_target(f).read_bytes() == (ROOT / "schema" / "film.schema.json").read_bytes()
            assert not f.read_text().splitlines()[0].split("$schema=")[1].startswith("file:")
        assert _schema_target(tmp_path / "x.yaml").parent == tmp_path.resolve()
        assert "file://" not in inside.read_text().splitlines()[0]          # inside the repo: relative, so it survives a move
    finally:
        import shutil
        shutil.rmtree(ROOT / "films" / "_t_", ignore_errors=True)


@pytest.mark.parametrize("set_name", sorted(p.stem for p in (ROOT / "library" / "sets").glob("*.yaml")))
def test_the_starter_checks_clean_in_every_library_set(tmp_path, cat, set_name):
    out = tmp_path / f"{set_name}.yaml"
    fm.cmd_new("starter", set_name, out)
    _, probs, _, _ = fm.check_film(fm.Film(out), cat=cat)
    assert probs == [], probs


def test_the_three_common_beginner_mistakes_say_what_was_meant(tmp_path, cat):
    out = tmp_path / "first.yaml"
    fm.cmd_new("first", "park", out)
    good = out.read_text()
    cases = [("to: bench.front}", "to: bench.frnt}", ["no place 'bench.frnt'", "did you mean 'bench.front'?"]),
             ("  - {who: ada, do: wave", "  - {who: ad, do: wave", ["'ad' is not in the cast", "did you mean 'ada'?"]),
             ('text: "Hello! Lovely day."', 'txt: "Hello! Lovely day."', ["unknown key 'txt'", "did you mean 'text'?"])]
    for old, new, words in cases:
        assert old in good, old
        probs, _, _, _ = check_text(tmp_path, good.replace(old, new, 1), cat)
        assert any(all(w in p for w in words) for p in probs), probs
        assert sum("until that is fixed" in p for p in probs) <= 1 and not any("does not run" in p for p in probs), probs


def test_new_writes_a_film_that_checks_clean(tmp_path, cat):
    out = tmp_path / "films" / "starter.yaml"
    fm.cmd_new("starter", None, out)
    text = out.read_text()
    assert text.startswith("# yaml-language-server: $schema=")
    film = fm.Film(out)
    _, probs, _, _ = fm.check_film(film, cat=cat)
    assert probs == [], probs


def test_cli_check_exit_codes(tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_text(BASE.replace("do: walk, to: bench.front", "do: wlak, to: bench.front", 1))
    r = subprocess.run([sys.executable, str(ROOT / "bin" / "film"), "check", str(bad)], capture_output=True, text=True)
    assert r.returncode == 1 and "did you mean 'walk'" in r.stdout
    good = tmp_path / "good.yaml"
    good.write_text(BASE)
    r = subprocess.run([sys.executable, str(ROOT / "bin" / "film"), "check", str(good), "--explain-edit"], capture_output=True, text=True)
    assert r.returncode == 0 and "establish" in r.stdout, r.stdout + r.stderr


# ---------- the picture rules, measured on the rendered cut (owner review, 17 Nov 2026) ----------
SHOT_FACTS_JS = """([shots, t]) => { const C = window.__COMPILED, W = C.world, out = [];
  const wrap = a => Math.atan2(Math.sin(a), Math.cos(a));
  for (const s of shots){ if (!(t >= s.t0 && t < s.t1)) continue; const cam = C.cams[s.camera], c = cam.at(t), V = camBasis(c.yaw, Math.max(.5, c.pitch)).V;
    const toCam = Math.atan2(V[1], V[0]);
    for (const id of Object.keys(W.actors)){ const q = W.pose(id, t); if (q.off) continue;
      // where the head points, as the kinds draw it: the body heading, turned toward lookAt by at most 1.25 rad
      const head = q.lookAt ? q.h + Math.max(-1.25, Math.min(1.25, wrap(Math.atan2(q.lookAt[1] - q.y, q.lookAt[0] - q.x) - q.h))) : q.h;
      const y = YAW, pi = PITCH; setView(c.yaw, c.pitch); const vb = frameBox(c.c, c.e, innerWidth, innerHeight), f = P(...W.pos(id, t, .87)); setView(y, pi);
      out.push({ id, kind: W.actors[id].ch.kind, fade: q.fade == null ? 1 : q.fade, facing: Math.acos(Math.cos(wrap(head - toCam))) * 180 / Math.PI,
                 faceIn: f[0] > vb[0] && f[0] < vb[0] + vb[2] && f[1] > vb[1] && f[1] < vb[1] + vb[3],
                 face: PM.film.faceSize(W, c, id, t), person: PM.film.HAS_FACE.includes(W.actors[id].ch.kind),
                 preset: cam.preset, tight: (cam.frames || [0])[0] > .05, shoulder: cam.preset === 'over_shoulder' && [].concat(cam.who || []).includes(id),
                 onFace: (a => typeof a === 'string' && !!W.actors[a.split('.')[0]] && PM.film.HAS_FACE.includes(W.actors[a.split('.')[0]].ch.kind))((cam.params || {}).at) }); } }
  return out; }"""


@pytest.mark.parametrize("f", EXAMPLES, ids=lambda p: p.stem)
def test_picture_rules_hold_on_every_shot_measured(cat, f):
    """Every shot of the automatic cut, at its start, middle and end, measured on the drawn frame (not on the edit's own
    geometry): (1) nobody cut by the frame edge (an actor drawn alone touches no edge, animals included; the subject of a
    close or medium shot may run off the bottom, the shoulder of an over-the-shoulder shot is meant to be cut); (2) no
    face more than 30% hidden by a prop or another actor; (4) every line's speaker in frame and facing the camera
    within 65 degrees (a two-shot too) 0.3 s into the line and in its middle (3: so a line starting inside a shot that
    does not show the speaker fails); (5) no shot of the back of a person's head (the shoulder of an over-the-shoulder
    shot is let off only when the shot looks at someone's face)."""
    film = fm.Film(f)
    spec, probs, ex, steps = fm.check_film(film, cat=cat)
    assert probs == [], probs
    clip = auto_clip(film, ex)                                               # the automatic edit (Mira's film names it auto)
    shots = ex[clip]
    html = fm.page_html("r", fm.plugin_files(film.plugins), film.library, spec, True)
    bad = []
    with fm.Page(html) as p:
        times = sorted({round(x, 2) for s in shots for x in (s["t0"] + .25, (s["t0"] + s["t1"]) / 2, s["t1"] - .25)})
        talking = lambda t: {st["who"] for st in steps if st["do"] == "say" and st["start"] <= t <= st["end"]}
        for t in times:
            s = next(s for s in shots if s["t0"] <= t < s["t1"])
            facts = p.pg.evaluate(SHOT_FACTS_JS, [shots, t])
            subj = (s["subject"] or "").split(" + ")
            if s["idiom"] == "establish":                                    # the opening: every face seen (Sam under the awning), every 0.3 s
                if t == round(s["t0"] + .25, 2):
                    for x in [s["t0"] + .25 + .3 * k for k in range(int((s["t1"] - s["t0"] - .5) / .3) + 1)] + [s["t1"] - .25]:
                        bad += [(round(x, 2), s["camera"], f"{m['hidden']:.0%} of {m['id']}'s face hidden") for m in fm.measure_frame(p.pg, clip, x)
                                if m["person"] and not m["shoulder"] and m["hidden"] is not None and m["hidden"] > .3]
                continue
            # (1) and (2), measured on the frame, with the rules written out here (not bin/film's own wording of them): nobody
            # touches a frame edge, except a person's legs at the bottom of a close shot of them; no face > 30% hidden
            for m in fm.measure_frame(p.pg, clip, t):
                if m["shoulder"]:
                    continue
                edges = [e for e in m["edges"] if not (e == "bottom" and m["tight"] and m["person"] and m["id"] in subj)]
                if edges:
                    bad.append((t, s["camera"], f"{m['id']} cut by the {'/'.join(edges)} edge"))
                if m["hidden"] is not None and m["hidden"] > .3:
                    bad.append((t, s["camera"], f"{m['hidden']:.0%} of {m['id']}'s face hidden"))
            # (5) the back of the head, in every kind of shot: the subject of a one-person shot and whoever is speaking
            watch = (set(subj[:1]) if len(subj) == 1 else set()) | talking(t)
            for a in facts:
                if a["fade"] < .5 or (a["shoulder"] and a["onFace"]) or not a["person"] or a["id"] not in watch:   # over her shoulder onto a kettle: still her back
                    continue
                if t > s["t0"] + .3 and a["facing"] > 95:
                    bad.append((t, s["camera"], f"the back of {a['id']}'s head ({a['facing']:.0f} degrees)"))
        for st in steps:
            if st["do"] != "say":
                continue
            for t in (st["start"] + .3, (st["start"] + st["end"]) / 2):
                s = next(s for s in shots if s["t0"] <= t < s["t1"])
                a = next(a for a in p.pg.evaluate(SHOT_FACTS_JS, [shots, t]) if a["id"] == st["who"])
                limit = 65
                if not a["faceIn"] or a["facing"] > limit:
                    bad.append((round(t, 2), s["camera"], f"{st['who']} speaks {'out of frame' if not a['faceIn'] else 'facing away (%.0f degrees)' % a['facing']}"))
                if a["person"] and a["face"] < .05:                          # big enough to read: brow to chin 5% of the frame height
                    bad.append((round(t, 2), s["camera"], f"{st['who']} speaks too small ({a['face']:.1%} of the frame height)"))
        # (bubbles) every line, at its start, middle and end: the bubble fully on screen and solid
        for st in steps:
            if st["do"] != "say":
                continue
            for t in (st["start"] + .05, (st["start"] + st["end"]) / 2, st["end"] - .05):
                p.pg.evaluate("([n, t]) => window.__seek(n, t)", [clip, t])
                bs = p.pg.evaluate("""() => [...document.querySelectorAll('#pm-over .pm-b')].map(b => { const r = b.getBoundingClientRect();
                  return { o: +getComputedStyle(b).opacity, r: [r.left, r.top, r.right, r.bottom], W: innerWidth, H: innerHeight }; })""")
                if not bs:
                    bad.append((round(t, 2), "bubble", f"no bubble for {st['who']}'s line"))
                for b in bs:
                    if b["o"] < .999 or b["r"][0] < 0 or b["r"][1] < 0 or b["r"][2] > b["W"] or b["r"][3] > b["H"]:
                        bad.append((round(t, 2), "bubble", f"bubble see-through ({b['o']:.2f}) or off the frame {[round(v) for v in b['r']]}"))
    assert bad == [], bad[:12]


@pytest.mark.parametrize("f", EXAMPLES, ids=lambda p: p.stem)
def test_no_example_cut_settles_for_a_least_bad_shot(cat, f):
    """The edit finds a good angle by itself (its own search round the subject when no offered camera passes): no shot of
    a bundled film's automatic cut is 'nothing passed every rule'. And the film ends on a person: the last shot's subject
    has a face (the one in the final line or action), never a pet."""
    film = fm.Film(f)
    spec, probs, ex, steps = fm.check_film(film, cat=cat)
    assert probs == [], probs
    hand = {n for n, v in (film.data.get("edits") or {}).items() if isinstance(v, list)}   # (lane hand) a hand edit has explain rows now: the author picks its last shot
    for name, shots in ((n, x) for n, x in ex.items() if n not in hand):
        least = [(s["t0"], s["why"]) for s in shots if s["why"].startswith("nothing passed")]
        assert least == [], (name, least)
        last = shots[-1]
        html = fm.page_html("l", fm.plugin_files(film.plugins), film.library, spec, True)
        with fm.Page(html) as p:
            kind = p.pg.evaluate("(id) => { const a = window.__COMPILED.world.actors[id]; return a ? a.ch.kind : null; }", (last["subject"] or "").split(" + ")[0])
        assert kind in ("human", "robot"), (name, last["t0"], last["subject"], kind)


def test_park_day_re_films_the_shot_before_rather_than_settle(cat):
    """(E10) mutation 26 was MISSED at 1563497: tea-time no longer needs the re-film (its -k ran tea only). Park-day does:
    when Nana arrives (about 11.5 s) the only clear angles are too close to the walk before. The edit films the walk
    from another angle instead of settling: Nana's arriving shot is not a least-bad one, and the cut into it turns the
    camera at least 30 degrees or changes the shot size at least 1.8 times (measured on the two cameras at the cut)."""
    film = fm.Film(ROOT / "films" / "park-day.yaml")
    spec, probs, ex, steps = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    k = next(i for i, s in enumerate(ex["cut"]) if s["idiom"] == "arriving" and s["subject"] == "nana")
    before, arr = ex["cut"][k - 1], ex["cut"][k]
    assert before["idiom"] != "establish", "Nana's arrival follows the opening: the test proves nothing"
    html = fm.page_html("rf", fm.plugin_files(film.plugins), film.library, spec, True)
    js = """([a, b, t]) => { const C = window.__COMPILED, p = C.cams[a].at(t), n = C.cams[b].at(t), d = Math.PI / 180;
      const v = c => [Math.cos(c.pitch * d) * Math.cos(c.yaw * d), Math.cos(c.pitch * d) * Math.sin(c.yaw * d), Math.sin(c.pitch * d)];
      const u = v(p), w = v(n), dot = Math.max(-1, Math.min(1, u[0] * w[0] + u[1] * w[1] + u[2] * w[2]));
      return [Math.acos(dot) / d, Math.max(p.e / n.e, n.e / p.e)]; }"""
    with fm.Page(html) as p:
        turn, size = p.pg.evaluate(js, [before["camera"], arr["camera"], arr["t0"]])
    assert not arr["why"].startswith("nothing passed"), (arr["t0"], arr["why"][:200])
    assert turn >= 29.5 or size >= 1.8, f"the cut into Nana's arrival at {arr['t0']} s is a jump cut: {turn:.0f} degrees, {size:.2f}x"


LAST_NOD = """title: Pip has the last nod
set: park
cast:
  leo: {from: leo, at: [118, 76], facing: pip}
  pip: {from: pip, at: [100, 85]}
action:
  - {who: leo, do: wave, to: pip, at: 3}
  - {who: pip, do: nod, at: 6.5}
cameras:
  wide: {preset: master}
edits:
  cut: {auto: true, seed: 1}
"""


def test_a_film_whose_last_beat_is_a_pet_s_still_ends_on_a_person(tmp_path, cat):
    """(P12) mutation 9 was MISSED at 1563497: no example film ends on an animal's beat any more, so dropping the rule
    changed none of their cuts. Leo waves to Pip and Pip has the last beat, a nod: the last shot still holds Leo (a
    person, the one with the final human beat), and his head is in the frame at the film's last moments (measured on
    the cut)."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, LAST_NOD)
    assert probs == [], probs
    assert max(steps, key=lambda s: s["end"])["who"] == "pip", "Pip's nod is not the last beat: the test proves nothing"
    last = ex["cut"][-1]
    html = fm.page_html("ln", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        kind = p.pg.evaluate("(id) => { const a = window.__COMPILED.world.actors[id]; return a ? a.ch.kind : null; }", (last["subject"] or "").split(" + ")[0])
        D = p.pg.evaluate("() => window.__COMPILED.world.duration")
        seen = [p.pg.evaluate("""(t) => { const C = window.__COMPILED, W = C.world, f = PM.film; let n = null;
              for (const [t0, c] of C.cfg.edits.cut) if (t >= t0 - 1e-9) n = c;
              return f.inView(C.cams[n].at(t), vb => { const h = P(...f.headAt(W, 'leo', t)); return h[0] > vb[0] && h[0] < vb[0] + vb[2] && h[1] > vb[1] && h[1] < vb[1] + vb[3]; }); }""", t)
                for t in (D - .6, D - .3, D - .05)]
    assert kind in ("human", "robot"), (last["t0"], last["subject"], kind)
    assert all(seen), f"Leo's head is not in the frame at the film's end: {seen}"


def test_nobody_stands_in_walks_over_or_jumps_through_a_prop(tmp_path, cat):
    """(staging) A walk to the middle of the pond ends at its rim, a walk past the pond goes round it, and someone made
    to stand (and jump) on a bench is a problem with its time."""
    text = """title: Round the pond
set: park
cast:
  leo: {from: leo}
action:
  - {who: leo, do: enter, from: left, to: pond.edge_l}
  - {who: leo, do: walk, to: pond.edge_r}
  - {who: leo, do: walk, to: pond.centre}
cameras:
  wide: {preset: master}
edits:
  cut: {auto: true, seed: 1}
"""
    probs, film, _, steps = check_text(tmp_path, text, cat)
    assert probs == [], probs
    html = fm.page_html("s", fm.plugin_files(film.plugins), film.library, fm.check_film(film, cat=cat, measure=False)[0], True)
    with fm.Page(html) as p:
        r = p.pg.evaluate("""() => { const W = window.__COMPILED.world, pond = W.props.pond, f = PM.film, out = [];
          const box = (pond.build(pond.state0, { base: W.base, view: { yaw: 45, pitch: 30 }, t: 0 }).parts[0].box);
          for (let t = 0; t <= W.duration; t += .1){ const q = W.pose('leo', t); if (q.off) continue;
            if (q.x > box[0][0] && q.x < box[1][0] && q.y > box[0][1] && q.y < box[1][1]) out.push(+t.toFixed(1)); }
          // the route on its own (a follower's way to a track uses it without the walk's own clearing): a goal in the
          // pond ends at its rim, never walks back in
          const c = W.point('pond.centre', 0), path = f.route(W, [box[0][0] - 20, c[1]], c, 6, []), e = path[path.length - 1];
          if (e[0] > box[0][0] && e[0] < box[1][0] && e[1] > box[0][1] && e[1] < box[1][1]) out.push('route ends in the pond');
          return out; }""")
    assert r == [], f"leo on the water at {r[:5]}"
    bench = BASE.replace("  ana: {from: ada}", "  ana: {from: ada, at: [62, 160]}", 1)       # a point inside the bench (a named place would be moved clear)
    a = bench.index("action:\n"), bench.index("cameras:\n")
    bench = bench[:a[0]] + "action:\n  - {who: ana, do: jump, at: 1}\n  - {who: ben, do: enter, from: right, to: stop.front}\n" + bench[a[1]:]
    probs, _, _, _ = check_text(tmp_path, bench, cat)
    assert any("ana" in m and ("stands in bench" in m or "jumps through bench" in m) for m in probs), probs


def test_two_actors_walking_through_each_other_is_reported(tmp_path, cat):
    """(6) Two people crossing the same spot at the same time is a problem with its time (avoid: false: no detour, no
    giving way); a dog following at a distance is not (it keeps its gap, even when the person stops and turns back
    towards it)."""
    text = BASE.replace("  ana: {from: ada}\n  ben: {from: leo}", "  ana: {from: ada, at: stop.front}\n  ben: {from: leo, at: bench.front}", 1)
    a = text.index("action:\n"), text.index("cameras:\n")
    text = text[:a[0]] + """action:
  - {id: go, who: ana, do: walk, to: bench.front, at: 0.5, avoid: false}
  - {who: ben, do: walk, to: stop.front, with: go, avoid: false}
""" + text[a[1]:]
    probs, _, _, _ = check_text(tmp_path, text, cat)
    assert any("overlap" in p and "passes through" in p for p in probs), probs
    text = BASE.replace("  ben: {from: leo}", "  ben: {from: leo}\n  rex: {from: rex}", 1).replace(
        "  - {who: ana, do: walk, to: bench.front}", "  - {who: rex, do: follow, target: ana, with: prev, distance: 14}\n  - {who: ana, do: walk, to: bench.front}", 1)
    probs, _, _, _ = check_text(tmp_path, text, cat)
    assert not [p for p in probs if "overlap" in p], probs
    # the target turns round and walks straight back along her way (avoid: false: she does not go round him): the dog
    # steps out of her way rather than be walked through
    back = text.replace("  - {who: ana, do: walk, to: bench.front}", "  - {who: ana, do: walk, to: bench.front}\n  - {who: ana, do: walk, to: stop.front, avoid: false}", 1)   # straight back, not round him
    probs, _, _, _ = check_text(tmp_path, back, cat)
    assert not [p for p in probs if "overlap" in p], probs


def test_the_speaker_face_rule_reads_the_head_not_the_body(tmp_path, cat):
    """(4) The street 8 s shot passed 'speaks with their back to us' because the rule read the body heading, while the
    head turns up to 1.25 rad toward whoever is spoken to. The exact case: a body facing the camera (yaw 0) with the
    head turned 90 degrees away (clamped to 72) is NOT facing a camera within 65 degrees; a camera along the head is."""
    film = fm.Film(FIX / "base.yaml")
    spec, probs, _, steps = fm.check_film(film, cat=cat, measure=False)
    line = next(s for s in steps if s["do"] == "say")
    html = fm.page_html("f", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        r = p.pg.evaluate("""(t) => { const W = window.__COMPILED.world, q = W.pose('ana', t);
          q.h = 0; q.lookAt = [q.x, q.y + 10, 0];                         // body toward +x (a camera at yaw 0), head toward +y
          const same = W.pose('ana', t) === q;
          return { same, body: PM.film.faceToward(W, 'ana', t, 0, 65), head: PM.film.faceToward(W, 'ana', t, 72, 65),
                   dir: PM.film.faceDir(W, 'ana', t) * 180 / Math.PI }; }""", line["start"] + .5)
    assert r["same"], "the pose is not memoised: the test cannot set it"
    assert abs(r["dir"] - 71.6) < 1, r
    assert r["body"] is False and r["head"] is True, r


def test_a_roof_over_a_face_is_measured_on_the_frame(tmp_path, cat):
    """(7) The bus shelter is one part box; a face standing inside that box was skipped by the geometric ray test, so its
    roof could hide a face unseen. The measured check draws the frame and the actor alone and compares: under the
    shelter roof, seen from above, the face is hidden, and through the tinted glass back; from the open front it is not."""
    text = BASE.replace("  - {who: ana, do: walk, to: bench.front}", "  - {who: ana, do: sit, on: stop.seat}", 1).replace(
        "  close: {preset: closeup, who: ana}", "  close: {preset: closeup, who: ana}\n  above: {preset: top}\n  front: {preset: medium, who: ana, yaw: 180, pitch: 12}\n  back: {preset: medium, who: ana, yaw: 0, pitch: 12}", 1)
    f = tmp_path / "film.yaml"
    f.write_text(text)
    film = fm.Film(f)
    spec, probs, _, steps = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    t = next(s for s in steps if s["do"] == "sit")["end"] + .3
    html = fm.page_html("m", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        above = dict((i, h) for i, h, _ in fm.face_cover(p.pg, "cam:above", t))
        front = dict((i, h) for i, h, _ in fm.face_cover(p.pg, "cam:front", t))
        back = dict((i, h) for i, h, _ in fm.face_cover(p.pg, "cam:back", t))
    assert above.get("ana", 0) > FACE_COVER, above            # the roof
    assert back.get("ana", 0) > FACE_COVER, back              # the tinted glass back and a post
    assert front.get("ana", 1) < .1, front                       # the open front


def test_the_edit_turns_down_a_camera_with_a_roof_over_the_face(tmp_path, cat):
    """(7, in the edit) Ana alone sits in the bus shelter; the film offers one camera of its own, high above on her face
    side, where the shelter roof hides her face and nothing else is wrong with it (so the face rule alone must turn it
    down: with Ben there, or from the other side, other rules turned it down first and the test proved nothing). Every
    shot of the cut is measured on the drawn frame: no face more than 30% hidden."""
    text = BASE.replace("  ben: {from: leo}\n", "", 1)
    text = text[:text.index("action:\n")] + """action:
  - {who: ana, do: enter, from: left, to: stop.front}
  - {who: ana, do: sit, on: stop.seat}
  - {who: ana, do: wave, at: 9}
""" + text[text.index("cameras:\n"):]
    text = text.replace("  close: {preset: closeup, who: ana}", "  roof: {preset: medium, who: ana, yaw: 0, pitch: 78, avoid: false}", 1)
    f = tmp_path / "film.yaml"
    f.write_text(text)
    film = fm.Film(f)
    spec, probs, ex, steps = fm.check_film(film, cat=cat)
    assert probs == [], probs
    shots = ex["cut"]
    html = fm.page_html("o", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        roof = dict((i, h) for i, h, _ in fm.face_cover(p.pg, "cam:roof", 10))
        assert roof.get("ana", 0) > FACE_COVER, f"the offered camera does not hide her face ({roof}): the test proves nothing"
        bad = [(round(t, 2), s["camera"], f"{m['hidden']:.0%} of ana's face hidden") for s in shots if s["idiom"] != "establish"
               for t in (s["t0"] + .25, (s["t0"] + s["t1"]) / 2, s["t1"] - .25)
               for m in fm.measure_frame(p.pg, "cut", t) if m["id"] == "ana" and m["hidden"] is not None and m["hidden"] > .3]
    assert bad == [], bad


MID_LINE = """title: A long line
set: street_corner
cast:
  ana: {from: ada, at: bench.front}
  ben: {from: leo, at: stop.front}
action:
  - {who: ana, do: say, text: "I walked all the way here this morning, and the bus never came at all.", to: ben, at: 3}
  - {who: ben, do: wave, to: ana, at: 5.5}
  - {who: ben, do: nod, at: 11}
cameras:
  wide: {preset: master}
edits:
  cut: {auto: true, seed: 1}
"""


def test_no_cut_away_from_a_speaker_mid_line(tmp_path, cat):
    """(E2) mutation 3 was MISSED at 1563497: no example film starts another beat in the middle of someone's line any
    more, so cutting away mid-line changed none of their cuts. Ana says a seven-second line and Ben waves to her 2.5 s
    into it (checked first): no cut of the automatic edit lands inside her line; the wave waits for the line to end."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, MID_LINE)
    assert probs == [], probs
    line = next(s for s in steps if s["do"] == "say")
    wave = next(s for s in steps if s["do"] == "wave")
    assert line["start"] + .5 < wave["start"] < line["end"] - .5, "the wave does not start inside the line: the test proves nothing"
    inside = [(s["t0"], s["camera"], s["idiom"]) for s in ex["cut"] if line["start"] + .05 < s["t0"] < line["end"] - .05]
    assert inside == [], f"cuts inside Ana's line ({line['start']:.2f}-{line['end']:.2f} s): {inside}"


def test_a_speaker_too_small_to_see_is_turned_down_by_the_edit(tmp_path, cat):
    """(P10) mutation 10 was MISSED at 1563497: the example films' cuts never needed the face-size floor any more (other
    rules turn the far cameras down first), so switching it off changed no cut; a pinned shot is not judged as a line's
    shot. In MID_LINE the edit judges far angles for Ana's long line: some are turned down because she speaks too small
    to see, and for each of those her face (brow to chin, as drawn) measures under 5% of the frame height at the shot's
    middle or end on that camera."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, MID_LINE)
    assert probs == [], probs
    sh = next(s for s in ex["cut"] if (s.get("beat") or "").endswith("(ana say)"))
    named = [r["camera"] for r in sh.get("rejected", []) if re.search(r"\bana speaks too small to see", r["why"])]
    html = fm.page_html("fs", fm.plugin_files(film.plugins), film.library, spec, True)
    js = "([c, t]) => { const C = window.__COMPILED; return PM.film.faceSize(C.world, C.cams[c].at(t), 'ana', t); }"
    with fm.Page(html) as p:
        small = [r["camera"] for r in sh.get("rejected", [])
                 if min(p.pg.evaluate(js, [r["camera"], t]) for t in ((sh["t0"] + sh["t1"]) / 2, sh["t1"] - .05)) < .05]
        wrong = [(c, round(min(p.pg.evaluate(js, [c, t]) for t in ((sh["t0"] + sh["t1"]) / 2, sh["t1"] - .05)), 3)) for c in named if c not in small]
    assert small, "no angle the edit judged for the line shows her face small: the test proves nothing"
    assert named, f"{len(small)} angles the edit turned down show her face under 5% of the frame, but none for being too small to see"
    assert wrong == [], f"turned down as too small though her face measures 5% or more: {wrong}"


def test_an_animal_is_never_cut_by_the_bottom_edge_even_in_a_close_shot(tmp_path, cat):
    """(1b) A person's legs may run off the bottom of a close shot of them; an animal's may not. Rex looks about (a look
    prefers a close shot) and the film offers its own close shot of him, tight enough to cut his legs off at the bottom.
    Every shot of the cut is measured on the drawn frame: Rex touches no edge. (A jump prefers low and wide shots, so
    an earlier version of this test never offered the close shot to the edit at all and proved nothing.)"""
    text = BASE.replace("  ana: {from: ada}\n  ben: {from: leo}", "  rex: {from: rex, at: bench.front}", 1)
    a = text.index("action:\n"), text.index("cameras:\n")
    text = text[:a[0]] + "action:\n  - {who: rex, do: look, at: stop, delay: 2.5}\n  - {who: rex, do: look, at: bench, delay: 1}\n  - {who: rex, do: nod}\n" + text[a[1]:]
    text = text.replace("  close: {preset: closeup, who: ana}", "  dogclose: {preset: closeup, who: rex, distance: 9, avoid: false}", 1)
    f = tmp_path / "film.yaml"
    f.write_text(text)
    film = fm.Film(f)
    spec, probs, ex, _ = fm.check_film(film, cat=cat)
    assert probs == [], probs
    html = fm.page_html("d", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        cut = p.pg.evaluate("() => { const W = window.__COMPILED.world, c = window.__COMPILED.cams.dogclose;"
                            " return PM.film.edgeCut(W, c.at(3.3), 3.3, {}); }")
        assert "rex" in cut, f"the fixture's own close shot does not cut Rex at all ({cut}): it tests nothing"
        bad = [(round(t, 2), s["camera"], m["edges"]) for s in ex["cut"] for t in (s["t0"] + .25, (s["t0"] + s["t1"]) / 2, s["t1"] - .25)
               for m in fm.measure_frame(p.pg, "cut", t) if m["id"] == "rex" and m["edges"]]
    assert bad == [], bad



def _rex_close_text():
    """BASE with Rex looking about and the film's own close shot of him, tight enough to cut his legs at the bottom."""
    text = BASE.replace("  ana: {from: ada}\n  ben: {from: leo}", "  rex: {from: rex, at: bench.front}", 1)
    a = text.index("action:\n"), text.index("cameras:\n")
    text = text[:a[0]] + "action:\n  - {who: rex, do: look, at: stop, delay: 2.5}\n  - {who: rex, do: look, at: bench, delay: 1}\n  - {who: rex, do: nod}\n" + text[a[1]:]
    return text.replace("  close: {preset: closeup, who: ana}", "  dogclose: {preset: closeup, who: rex, distance: 9, avoid: false}", 1)


def test_an_animal_is_never_cut_by_the_bottom_edge_on_a_pinned_close_shot(tmp_path, cat):
    """(P5) mutation 1b was MISSED at 1563497: the cut no longer takes the close shot of Rex with the allowance given to
    animals too (another camera is preferred), so giving animals the bottom allowance changed no cut. Rex's own close
    shot pinned over his looks: at every 0.25 s where the drawn frame cuts Rex by its bottom edge (measured, Rex drawn
    alone), the edit's judge of the pinned shot and the measured picture check (bin/film) both name Rex cut by the edge,
    though he is the shot's subject and the shot is tight."""
    film, spec, steps, sh = _pinned_shot(tmp_path, cat, _rex_close_text(), "{at: 2.6, camera: dogclose, dur: 2}")
    assert sh["camera"] == "dogclose", sh
    html = fm.page_html("rp", fm.plugin_files(film.plugins), film.library, spec, True)
    seen, unnamed = [], []
    with fm.Page(html) as p:
        t = sh["t0"] + .1
        while t < sh["t1"] - .05:
            if any(m["id"] == "rex" and "bottom" in m["edges"] for m in fm.measure_frame(p.pg, "cut", t)):
                seen.append(round(t, 2))
                if not any(re.search(r"\brex cut by the [a-z/]*bottom", x) for x in fm.picture_faults(p.pg, "cut", t, ["rex"])):
                    unnamed.append(round(t, 2))
            t += .25
    assert seen, "the pinned close shot never cuts Rex by the bottom edge: the test proves nothing"
    assert any(re.search(r"\bcuts [a-z, ]*\brex\b[a-z, ]* by the frame edge", x) for x in sh["faults"]), \
        f"the frame cuts Rex by its bottom edge at {seen}, but the pinned shot's faults do not say so: {sh['faults']}"
    assert unnamed == [], f"the frame cuts Rex by its bottom edge at {seen}, but the measured picture check lets it off at {unnamed}"


def test_cast_starts_clear_of_props(tmp_path, cat):
    """(S9) Where a cast member starts is never inside a prop. Two cases, each a real failure: (a) given no place, the
    street's default spot was in the parked car; (b) given a named place on the ground, the kitchen's bin.front lies
    inside the room's front wall in that corner. Both start clear (the check reports nobody standing in a prop), while a
    point written by hand is kept exactly as written."""
    still = "action:\n  - {who: ana, do: wave, at: 1}\n  - {who: ben, do: wave, at: 1}\n"
    a = BASE.index("action:\n"), BASE.index("cameras:\n")
    text = BASE[:a[0]] + still + BASE[a[1]:]
    probs, _, _, _ = check_text(tmp_path, text, cat)
    assert not [p for p in probs if "stands in" in p], probs
    kitchen = """title: Cat by the bin
set: kitchen
cast:
  cat: {from: marmalade, at: bin.front}
action:
  - {who: cat, do: wait, dur: 2}
cameras:
  wide: {preset: master}
edits:
  cut: {auto: true, seed: 1}
"""
    probs, _, _, _ = check_text(tmp_path, kitchen, cat)
    assert not [p for p in probs if "stands in" in p], probs
    probs, film, _, _ = check_text(tmp_path, kitchen.replace("at: bin.front", "at: [88, 90]"), cat)
    html = fm.page_html("c", fm.plugin_files(film.plugins), film.library, fm.check_film(film, cat=cat, measure=False)[0], True)
    with fm.Page(html) as p:
        xy = p.pg.evaluate("() => { const q = window.__COMPILED.world.pose('cat', 0); return [q.x, q.y]; }")
    assert xy == [88, 90], xy


def test_a_seated_person_is_met_in_front_and_stays_square_to_the_seat(tmp_path, cat):
    """(S13) street-corner 9-24 s: Priya walked to Sam on the bench from behind it and stopped behind the backrest, and
    Sam's wave and lines turned his whole body round on the seat (170 degrees: his legs through the backrest, then the
    two sat back to back). Someone who walks to a seated person stops in front of them; a seated person waves and talks
    with the head turned, the body square to the seat."""
    head = BASE[:BASE.index("cast:\n")]
    tail = BASE[BASE.index("cameras:\n"):]
    met = head + """cast:
  ana: {from: ada, at: bench.front}
  ben: {from: leo}
action:
  - {who: ana, do: sit, on: bench.seat}
  - {id: come, who: ben, do: enter, from: back, to: ana, after: prev}
  - {who: ana, do: wave, to: ben, after: come}
  - {who: ana, do: say, text: "Hello there!", to: ben}
""" + tail
    behind = head + """cast:
  ana: {from: ada, at: bench.front}
  ben: {from: leo, at: [40, 160]}
action:
  - {who: ana, do: sit, on: bench.seat}
  - {who: ana, do: wave, to: ben}
  - {who: ana, do: say, text: "Hello there!", to: ben}
""" + tail
    for text, front in ((met, True), (behind, False)):
        probs, film, _, steps = check_text(tmp_path, text, cat)
        sat = next(s for s in steps if s["do"] == "sit")["end"]
        html = fm.page_html("s", fm.plugin_files(film.plugins), film.library, fm.check_film(film, cat=cat, measure=False)[0], True)
        with fm.Page(html) as p:
            r = p.pg.evaluate("""([t0, t1]) => { const W = window.__COMPILED.world, out = { h: [] };
              for (let t = t0 + .05; t <= t1; t += .1) out.h.push(W.pose('ana', t).h * 180 / Math.PI);
              const a = W.pose('ana', t1), b = W.pose('ben', t1);
              out.ahead = ((b.x - a.x) * Math.cos(a.h) + (b.y - a.y) * Math.sin(a.h)) / Math.hypot(b.x - a.x, b.y - a.y);   // 1: straight in front
              return out; }""", [sat, max(s["end"] for s in steps)])
        turn = max(abs((h - r["h"][0] + 180) % 360 - 180) for h in r["h"])
        assert turn < 2, f"ana turned {turn:.0f} degrees on the seat ({'met' if front else 'behind'})"
        if front:
            assert r["ahead"] > .5, f"ben stopped beside or behind the seated ana (cos {r['ahead']:.2f})"


def test_a_thing_out_of_reach_is_walked_to_before_it_is_taken(tmp_path, cat):
    """(S14) tea-time 0.5-2 s: Nana stood by the door and 'took' the mug from the middle of the table, two table lengths
    away: the mug jumped into her hand. Someone taking a thing out of arm's reach walks up to it first: when the thing
    leaves its place, the hand that takes it is near it."""
    text = """title: Mug
set: kitchen
cast:
  nana: {from: nana-rose, at: room.inside, facing: table}
action:
  - {who: nana, do: take, what: mug1}
cameras:
  wide: {preset: master}
edits:
  cut: {auto: true, seed: 1}
"""
    probs, film, _, steps = check_text(tmp_path, text, cat)
    assert probs == [], probs
    take = next(s for s in steps if s["do"] == "take")
    html = fm.page_html("t", fm.plugin_files(film.plugins), film.library, fm.check_film(film, cat=cat, measure=False)[0], True)
    with fm.Page(html) as p:
        r = p.pg.evaluate("""([t0, t1]) => { const W = window.__COMPILED.world, m = W.point('mug1', 0), H = W.actors.nana.H;
          let gone = null; for (let t = t0; t <= t1 + .05; t += .05){ if (W.at(t).taken && W.at(t).taken.mug1){ gone = t; break; } }
          const q = W.pose('nana', gone == null ? t1 : gone);
          return { gone, d: Math.hypot(q.x - m[0], q.y - m[1]), H, start: Math.hypot(W.pose('nana', t0).x - m[0], W.pose('nana', t0).y - m[1]) }; }""",
                       [take["start"], take["end"]])
    assert r["start"] > r["H"] * .5, f"the fixture starts within reach ({r}): it tests nothing"
    assert r["gone"] is not None, r
    assert r["d"] < r["H"] * .6, f"the mug left the table with nana {r['d']:.0f} away (arm's reach is about {r['H'] * .5:.0f})"


def test_the_first_step_starts_where_the_cast_member_stands(tmp_path, cat):
    """(S15) A step at 0 s was planned from where the cast member stood before the film placed them (a pose worked out
    while placing the cast was kept): Nana's first walk began at the middle of the kitchen while she was drawn by the
    door, so she jumped. Every frame of a walk moves her no further than her walking speed allows."""
    text = """title: Walk
set: kitchen
cast:
  nana: {from: nana-rose, at: room.inside, facing: table}
action:
  - {who: nana, do: walk, to: counter.front}
cameras:
  wide: {preset: master}
edits:
  cut: {auto: true, seed: 1}
"""
    probs, film, _, steps = check_text(tmp_path, text, cat)
    assert probs == [], probs
    html = fm.page_html("w", fm.plugin_files(film.plugins), film.library, fm.check_film(film, cat=cat, measure=False)[0], True)
    with fm.Page(html) as p:
        r = p.pg.evaluate("""(t1) => { const W = window.__COMPILED.world, a = W.actors.nana, v = (a.ch.speed || a.H * .68), out = [];
          let q0 = W.pose('nana', 0); for (let t = 1 / 24; t <= t1; t += 1 / 24){ const q = W.pose('nana', t);
            const d = Math.hypot(q.x - q0.x, q.y - q0.y); if (d > v / 24 * 2) out.push([+t.toFixed(2), +d.toFixed(1)]); q0 = q; }
          return { jumps: out, start: [W.pose('nana', 0).x, W.pose('nana', 0).y], placed: [a.pose0.x, a.pose0.y] }; }""", steps[0]["end"])
    assert r["jumps"] == [], r


def test_render_out_may_be_a_folder(tmp_path):
    """(R8) `bin/film render FILM --out out/films/mp4/` rendered for 14 minutes, then ffmpeg refused the folder as a file
    name. A folder (existing, or ending in /) gets <film>-<edit>.mp4; anything else must be a video file, refused before
    the render starts."""
    film = fm.Film(ROOT / "films" / "street-corner.yaml")
    d = tmp_path / "mp4"
    assert fm.render_target(film, "cut", str(d) + "/") == d / "street-corner-cut.mp4" and d.is_dir()
    assert fm.render_target(film, "cam:wide", d) == d / "street-corner-cam-wide.mp4"
    assert fm.render_target(film, "cut", tmp_path / "x.mp4") == tmp_path / "x.mp4"
    with pytest.raises(fm.FilmError):
        fm.render_target(film, "cut", tmp_path / "nofolder")


def test_a_thing_put_on_a_surface_lands_on_a_free_spot(tmp_path, cat):
    """(S18) tea 8-16 s: `put to: counter.top` set the red mug down inside the kettle (the anchor is next to it), and Nana
    later took it out of the kettle's body. A thing put on a surface lands clear of every other prop standing on it, and
    still on the surface."""
    text = """title: Put
set: kitchen
cast:
  nana: {from: nana-rose, at: [88, 50], facing: table}
action:
  - {who: nana, do: take, what: mug1}
  - {who: nana, do: walk, to: counter.front}
  - {who: nana, do: put, to: counter.top}
cameras:
  wide: {preset: master}
edits:
  cut: {auto: true, seed: 1}
"""
    probs, film, _, steps = check_text(tmp_path, text, cat)
    assert probs == [], probs
    end = steps[-1]["end"]
    html = fm.page_html("p", fm.plugin_files(film.plugins), film.library, fm.check_film(film, cat=cat, measure=False)[0], True)
    with fm.Page(html) as p:
        r = p.pg.evaluate("""(t) => { const W = window.__COMPILED.world, m = W.at(t).moved.mug1, S = PM.film.solids(W);
          const k = S.filter(b => b.id === 'kettle').map(b => b.box), c = S.filter(b => b.id === 'counter').map(b => b.box), r = 4.5;   // the mug's half size and its own width: touching the kettle reads as one object
          return { m, inKettle: k.some(b => m[0] + r > b[0][0] && m[0] - r < b[1][0] && m[1] + r > b[0][1] && m[1] - r < b[1][1]),
                   onCounter: c.some(b => m[0] > b[0][0] && m[0] < b[1][0] && m[1] > b[0][1] && m[1] < b[1][1]),
                   anchorInKettle: (q => k.some(b => q[0] + r > b[0][0] && q[0] - r < b[1][0] && q[1] + r > b[0][1] && q[1] - r < b[1][1]))(W.point('counter.top', 0)) }; }""", end + .5)
    assert r["anchorInKettle"], f"counter.top is clear of the kettle now ({r}): the test proves nothing"
    assert not r["inKettle"] and r["onCounter"], r


def test_steam_is_never_drawn_without_its_kettle(cat):
    """(P17) tea 22-25 s: steam rose from a tiny nub at the counter edge. Over every camera and the cut of tea-time, every
    0.25 s: when the kettle's body is not drawn, neither is its steam (and the sweep must meet such a moment, or it proves
    nothing); when both are drawn, the kettle is drawn after (over) every counter part under it; and no puff is drawn in front
    of a face (the steam rose through the cat's face); a body in front of a puff covers it in the depth sort."""
    film = fm.Film(ROOT / "films" / "tea-time.yaml")
    spec, probs, ex, _ = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    html = fm.page_html("k", fm.plugin_files(film.plugins), film.library, spec, True)
    clips = ["cut"] + [f"cam:{c}" for c in (film.data.get("cameras") or {})]
    with fm.Page(html) as p:
        r = p.pg.evaluate("""([clips, dur]) => { const bad = [], hidden = [];
          for (const n of clips) for (let t = 0; t <= dur; t += .25){ window.__seek(n, t); const s = new Set(window.__SHOWN || []);
            const body = s.has('kettle#kettle'), steam = [...s].some(k => /^kettle#kettle\\.steam\\d$/.test(k));
            if (!body) hidden.push([n, +t.toFixed(2)]); if (steam && !body) bad.push([n, +t.toFixed(2)]);
            const scr = b => { const c = []; for (const x of [b[0][0], b[1][0]]) for (const y of [b[0][1], b[1][1]]) for (const z of [b[0][2], b[1][2]]) c.push(P(x, y, z));
              return [Math.min(...c.map(q => q[0])), Math.min(...c.map(q => q[1])), Math.max(...c.map(q => q[0])), Math.max(...c.map(q => q[1]))]; };
            // no puff in front of a face (a puff behind a body is covered by it in the depth sort)
            const W0 = window.__COMPILED.world;
            for (const pf of window.__SHOWNP.filter(p => /^kettle#kettle\\.steam\\d$/.test(p.key))){ const sb = scr(pf.box), d = depthOf(boxMid(pf.box));
              for (const id of Object.keys(W0.actors)){ if (W0.pose(id, t).off) continue; const fp = PM.film.facePoints(W0, id, t).map(q => P(...q));
                const fb = [Math.min(...fp.map(q => q[0])), Math.min(...fp.map(q => q[1])), Math.max(...fp.map(q => q[0])), Math.max(...fp.map(q => q[1]))];
                if (fb[0] < sb[2] && fb[2] > sb[0] && fb[1] < sb[3] && fb[3] > sb[1] && d > depthOf(W0.pos(id, t, .87))) bad.push([n, +t.toFixed(2), `steam in front of ${id}'s face`]); } }
            // two things standing on the counter (the kettle, the mug put down), where they overlap on screen: the draw order
            // agrees with the axis that separates them (a squashed sort box once put the mug over the kettle in front of it)
            const onTop = ['kettle#kettle', 'mug1#mug1'].map(k => window.__SHOWNP.findIndex(p => p.key === k));
            if (onTop.every(i => i >= 0)){ const ps0 = window.__SHOWNP, keys = window.__ORDER, ord = { indexOf: p => keys.indexOf(p.key) };   // the order the frame was really drawn in
              const [a, b] = onTop.map(i => ps0[i]), m = W => W.box[1][2] < 22 || W.box[0][2] > 30;      // the mug in a hand is not on the counter
              const sa = scr(a.box), sb2 = scr(b.box), meet = sa[0] < sb2[2] && sa[2] > sb2[0] && sa[1] < sb2[3] && sa[3] > sb2[1];   // only where they overlap on screen
              if (!m(b) && meet){ const sep = sepOrder(a, b);        // apart along an axis: the one on the camera's side of it is in front
                if (sep === 0) bad.push([n, +t.toFixed(2), 'kettle and mug boxes overlap']);
                else if ((sep < 0) !== (ord.indexOf(a) < ord.indexOf(b))) bad.push([n, +t.toFixed(2), `${sep < 0 ? b.key : a.key} drawn under the one behind it`]); } }
            if (body){ const ps = window.__ORDER.map(k => window.__SHOWNP.find(p => p.key === k));
              const k = ps.findIndex(p => p.key === 'kettle#kettle'), kb = ps[k].box;
              const under = ps.findIndex(p => p.owner === 'counter' && p.box && p.box[0][0] < kb[1][0] && p.box[1][0] > kb[0][0] && p.box[0][1] < kb[1][1] && p.box[1][1] > kb[0][1]);
              if (under > k) bad.push([n, +t.toFixed(2), 'counter drawn over the kettle']); } }
          return { bad, hidden: hidden.length, seen: clips.length * Math.floor(dur / .25 + 1) - hidden.length }; }""", [clips, film.duration])
    assert r["seen"] > 0, "the kettle is never drawn: the test proves nothing (a part key changed?)"
    assert r["bad"] == [], r["bad"][:10]


def _render_module():
    loader = importlib.machinery.SourceFileLoader("render_cli", str(ROOT / "bin" / "render"))
    spec = importlib.util.spec_from_loader("render_cli", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def test_a_render_survives_a_screenshot_timeout_and_never_leaves_the_old_film(tmp_path):
    """(R10) A 15-minute street render died on one 30 s screenshot timeout, and the old MP4 stayed at the same path, so
    the frame review read the old film as if it were new. A timed-out screenshot is tried again; an MP4 already at --out
    is set aside (<name>.prev.mp4) before rendering, so a failed render leaves no file there."""
    rm = _render_module()

    class TimeoutError(Exception):
        pass

    class Page:
        def __init__(self, fails):
            self.fails, self.calls = fails, 0

        def screenshot(self, path, timeout):
            self.calls += 1
            if self.calls <= self.fails:
                raise TimeoutError("Page.screenshot: Timeout 30000ms exceeded.")
            Path(path).write_text("png")

    pg = Page(2)
    rm.shot(pg, str(tmp_path / "f.png"))
    assert pg.calls == 3 and (tmp_path / "f.png").is_file()
    with pytest.raises(TimeoutError):
        rm.shot(Page(5), str(tmp_path / "g.png"))
    out = tmp_path / "film.mp4"
    out.write_text("old film")
    assert rm.set_aside(str(out)) == str(tmp_path / "film.prev.mp4")
    assert not out.exists() and (tmp_path / "film.prev.mp4").read_text() == "old film"


def test_the_kettle_steams_in_every_shot_that_shows_it(cat):
    """(P21) Under "Nearly ready." the kettle showed no steam at all (12-16 s of the 5fbc9266 render), and the steam came and
    went from one shot to the next: one box round the whole plume hid it whenever anyone stood near the kettle. Measured on
    the drawn frame: in every shot of the cut (start, middle, end), while the kettle is on (steam = 1) and at least 40% of it
    (drawn alone) really shows (at 13.9 s it stands behind Nana and only a nub of its handle shows), the frame with steam
    differs from the same frame drawn without it."""
    import io
    from PIL import Image, ImageChops
    film = fm.Film(ROOT / "films" / "tea-time.yaml")
    spec, probs, ex, steps = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    html = fm.page_html("v", fm.plugin_files(film.plugins), film.library, spec, True)
    checked, bad = 0, []
    with fm.Page(html) as p:
        for s in ex["cut"]:
            for t in (s["t0"] + .3, (s["t0"] + s["t1"]) / 2, s["t1"] - .3):
                on = p.pg.evaluate("""([t]) => { window.__NOSTEAM = false; window.__seek('cut', t); const W = window.__COMPILED.world;
                  return (W.at(t).states.kettle || {}).steam > .9 && (window.__SHOWN || []).includes('kettle#kettle'); }""", [t])
                if not on:
                    continue
                # the kettle must really show (not only be drawn behind someone): the frame without steam, with and without it
                p.pg.evaluate("([t]) => { window.__NOSTEAM = true; window.__seek('cut', t); }", [t])
                bare = Image.open(io.BytesIO(p.pg.screenshot())).convert("L").resize((480, 270))
                p.pg.evaluate("([t]) => { window.__HIDEPROPS = ['kettle']; window.__seek('cut', t); }", [t])
                nok = Image.open(io.BytesIO(p.pg.screenshot())).convert("L").resize((480, 270))
                p.pg.evaluate("([t]) => { window.__HIDEPROPS = []; window.__NOSTEAM = false; window.__seek('cut', t); }", [t])
                p.pg.evaluate("""([t]) => { for (const el of [document.documentElement, document.body]) el.style.background = '#ff00ff';
                  window.__SOLOPROP = 'kettle'; window.__seek('cut', t); }""", [t])
                solo = Image.open(io.BytesIO(p.pg.screenshot())).convert("RGB").resize((480, 270))
                p.pg.evaluate("([t]) => { window.__SOLOPROP = null; for (const el of [document.documentElement, document.body]) el.style.background = ''; window.__seek('cut', t); }", [t])
                sp, dp = solo.load(), ImageChops.difference(bare, nok).load()
                body = [(x, y) for x in range(480) for y in range(270) if abs(sp[x, y][0] - 255) + sp[x, y][1] + abs(sp[x, y][2] - 255) > 150]
                if len(body) < 10 or sum(1 for x, y in body if dp[x, y] > 24) < .4 * len(body):   # under 40% of the kettle shows (behind Nana)
                    continue
                checked += 1
                a = p.pg.screenshot()
                p.pg.evaluate("([t]) => { window.__NOSTEAM = true; window.__seek('cut', t); }", [t])
                b = p.pg.screenshot()
                p.pg.evaluate("([t]) => { window.__NOSTEAM = false; window.__seek('cut', t); }", [t])
                if a == b:
                    bad.append((round(t, 2), s["camera"]))
    assert checked >= 3, f"only {checked} moments with the kettle on and drawn: the test proves too little"
    assert bad == [], f"no steam drawn while the kettle is on and in shot: {bad}"


def test_no_steam_drawn_over_anyone_but_the_one_at_the_kettle(cat):
    """(P26) tea 20 s (4b78c109): the steam column lay on the cat's chest and front legs, so it read as steam coming out of
    the cat. Measured on the drawn frame, at the start, middle and end of every shot: the pixels the steam changes (the
    frame drawn with and without it) inside each body's own silhouette (that body drawn alone) are under 1% of it, for
    everyone but the one standing at the kettle (steam past her arm is what it looks like)."""
    import io
    from PIL import Image, ImageChops
    film = fm.Film(ROOT / "films" / "tea-time.yaml")
    spec, probs, ex, _ = fm.check_film(film, cat=cat)
    assert probs == [], probs
    html = fm.page_html("z", fm.plugin_files(film.plugins), film.library, spec, True)
    shot = lambda p: Image.open(io.BytesIO(p.pg.screenshot())).convert("RGB").resize((480, 270))
    bad, looked = [], 0
    with fm.Page(html) as p:
        p.pg.evaluate("() => { for (const el of [document.documentElement, document.body]) el.style.background = '#ff00ff';"
                      " const o = document.getElementById('pm-over'); if (o) o.style.visibility = 'hidden'; }")
        for s in ex["cut"]:
            for t in (s["t0"] + .25, (s["t0"] + s["t1"]) / 2, s["t1"] - .25):
                who = p.pg.evaluate("""([t]) => { window.__SOLO = null; window.__NOSTEAM = false; window.__seek('cut', t); const W = window.__COMPILED.world;
                  if (!((W.at(t).states.kettle || {}).steam > .02)) return null; const k = W.props.kettle.at;
                  return Object.keys(W.actors).filter(id => { const q = W.pose(id, t); return !q.off && Math.hypot(q.x - k[0], q.y - k[1]) >= W.actors[id].H * .6; }); }""", [t])
                if not who:
                    continue
                a = shot(p)
                p.pg.evaluate("([t]) => { window.__NOSTEAM = true; window.__seek('cut', t); }", [t])
                b = shot(p)
                steam = ImageChops.difference(a, b).convert("L").point(lambda v: 255 if v > 24 else 0)
                for id in who:
                    p.pg.evaluate("([t, id]) => { window.__NOSTEAM = false; window.__SOLO = id; window.__seek('cut', t); }", [t, id])
                    solo = shot(p).load()
                    mask = [(x, y) for x in range(480) for y in range(270) if abs(solo[x, y][0] - 255) + solo[x, y][1] + abs(solo[x, y][2] - 255) > 150]
                    if len(mask) < 30:
                        continue
                    looked += 1
                    sp = steam.load()
                    over = sum(1 for x, y in mask if sp[x, y])
                    if over > .01 * len(mask):
                        bad.append((round(t, 2), s["camera"], id, f"{over / len(mask):.0%} of {id} under steam"))
                p.pg.evaluate("([t]) => { window.__SOLO = null; window.__NOSTEAM = false; window.__seek('cut', t); }", [t])
    assert looked >= 5, f"only {looked} bodies looked at with the kettle steaming: the test proves too little"
    assert bad == [], bad


def test_steam_drawn_over_anyone_is_a_measured_fault_on_a_pinned_shot(tmp_path, cat):
    """(P26) mutation 32f (the measured pass in bin/film) was MISSED at 1563497: the edit's own geometry rule (31f) already
    turns down every angle that lines steam up with a body in tea-time, so the measured pass never had a camera left to
    turn down. Tea-time with a two-shot pinned over the last lines, from the side where the steam rises across the cat:
    every 0.25 s of the pinned shot, wherever the frame measures the cat's own pixels more than 1% under steam (drawn
    with and without it), the measured picture check names the steam over the cat, and the edit's judge of the pinned
    shot (its geometry rule, mutation 31f, MISSED at 1563497 too) lines the steam up with the cat."""
    text = (ROOT / "films" / "tea-time.yaml").read_text()
    assert "  cut: {auto: true, seed: 2}" in text
    f = tmp_path / "tea.yaml"
    f.write_text(text.replace("  cut: {auto: true, seed: 2}", "  cut: {auto: true, seed: 2, pin: [{at: 22.5, preset: two_shot, who: [nana, cat], side: 1, turn: 0, dur: 3}]}", 1))
    film = fm.Film(f)
    spec, probs, ex, _ = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    sh = next(s for s in ex["cut"] if s.get("pinned"))
    html = fm.page_html("sp", fm.plugin_files(film.plugins), film.library, spec, True)
    under, missed = [], []
    with fm.Page(html) as p:
        t = sh["t0"] + .25
        while t < sh["t1"] - .05:
            s = next((m["steam"] for m in fm.measure_frame(p.pg, "cut", t) if m["id"] == "cat"), None)
            if s is not None and s > .01:
                under.append((round(t, 2), round(s, 3)))
                if not any(re.search(r"\bsteam over \d+% of cat\b", x) for x in fm.picture_faults(p.pg, "cut", t)):
                    missed.append(round(t, 2))
            t += .25
    assert under, "the pinned two-shot never draws steam over the cat: the test proves nothing"
    assert missed == [], f"steam over the cat measured at {under}, but the picture check does not name it at {missed}"
    # the edit's own geometry rule (31f, also MISSED at 1563497: the measured pass re-cut round it) judges the same camera
    assert any(re.search(r"\bsteam lines up with cat on screen", x) for x in sh["faults"]), \
        f"steam over the cat measured at {under}, but the pinned shot's faults do not line it up with the cat: {sh['faults']}"


@pytest.mark.parametrize("f", ["tea-time", "street-corner"])
def test_people_are_drawn_in_depth_order_with_the_props_they_overlap(cat, f):
    """(P34) tea 10-12 s (dc5070c5): Nana stood behind the counter from that camera, but her legs were drawn over its
    worktop and sink, so she read as standing in the counter. The core's depth comparator is not transitive, so a pair it
    orders correctly on its own can come out wrong in the full sort. Over the cut every 0.25 s: wherever a person or an
    animal overlaps a prop's part on screen and the two are apart along an axis (judged on the body itself when a reaching
    arm overlaps the prop: tea 15-16 s, Nana's shoes over the worktop), the frame draws them in that axis's order."""
    film = fm.Film(ROOT / "films" / f"{f}.yaml")
    spec, probs, ex, _ = fm.check_film(film, cat=cat, measure=False)
    html = fm.page_html("o", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        r = p.pg.evaluate("""(dur) => { const bad = []; let pairs = 0;
          const scr = b => { const c = []; for (const x of [b[0][0], b[1][0]]) for (const y of [b[0][1], b[1][1]]) for (const z of [b[0][2], b[1][2]]) c.push(P(x, y, z));
            return [Math.min(...c.map(q => q[0])), Math.min(...c.map(q => q[1])), Math.max(...c.map(q => q[0])), Math.max(...c.map(q => q[1]))]; };
          for (let t = 0; t <= dur; t += .25){ window.__seek('cut', t); const S = window.__SHOWNP, O = window.__ORDER;
            for (const a of S.filter(p => p.actor && p.box)) for (const q of S.filter(p => !p.actor && p.box && p.owner)){
              const A = scr(a.box), B = scr(q.box); if (!(A[0] < B[2] && A[2] > B[0] && A[1] < B[3] && A[3] > B[1])) continue;
              const W0 = window.__COMPILED.world, ps = W0.pose(a.key, t), r = Math.max(2, PM.film.extent(W0, a.key).W * .6);
              const body = { box: [[ps.x - r, ps.y - r, W0.base], [ps.x + r, ps.y + r, W0.base + W0.actors[a.key].H]] };   // the body, not a reaching arm
              // apart along two axes that disagree (Nana and the far chair, tea 19.75 s: across x she is in front, across y behind):
              // each separating plane says only the box on the camera's side of it can hide the other, so neither hides the other and
              // their order shows nowhere; sepOrder took the first axis, x, and the test asked for that order (P47). Only pairs whose
              // separating axes agree are judged
              const ax = b => [0, 1, 2].map(k => b.box[1][k] <= q.box[0][k] ? (CAM_V[k] >= 0 ? -1 : 1) : q.box[1][k] <= b.box[0][k] ? (CAM_V[k] >= 0 ? 1 : -1) : 0);
              const pick = v => { const k = [0, 1, 2].filter(k => v[k]); return k.length && k.every(i => v[i] === v[k[0]]) ? v[k[0]] : 0; };
              const vb = ax(body), o = [0, 1, 2].some(k => vb[k]) ? pick(vb) : pick(ax(a)); if (!o) continue; pairs++;
              if ((o < 0) !== (O.indexOf(a.key) < O.indexOf(q.key))) bad.push([+t.toFixed(2), a.key, q.key]); } }
          return { bad, pairs }; }""", film.duration)
    assert r["pairs"] > 50, f"only {r['pairs']} pairs looked at: the test proves too little"
    assert r["bad"] == [], r["bad"][:12]


TEA_COUNTER = """title: Nana at the counter
set: kitchen
cast:
  nana: {from: nana-rose, at: [88, 50], facing: table}
  cat: {from: marmalade, at: [88, 90], facing: nana}
action:
  - {who: nana, do: take, what: mug1}
  - {who: nana, do: walk, to: counter.front}
  - {who: nana, do: put, to: counter.top}
  - {who: nana, do: set, what: kettle.power, to: 1, dur: 0.6}
  - {do: set, what: kettle.steam, to: 1, dur: 2.5, after: prev}
  - {who: nana, do: say, text: "Nearly ready.", to: cat, mood: happy, after: prev}
  - {who: nana, do: take, what: mug1}
cameras:
  wide: {preset: master, yaw: 40}
edits:
  cut: {auto: true, seed: 2}
"""


def test_feet_inside_a_worktop_on_screen_are_drawn_behind_it(tmp_path, cat):
    """(P34, the lead's frames) tea 14.89 and 16.0 s (e0cdcf78), camera g90_26_38: Nana stood behind the counter and her
    shoes, whose point on screen lies inside its worktop, were drawn over it, so she read as standing ON the counter.
    Feet whose point on screen lies inside a raised top (a worktop, a table, a seat: from 4 up to 0.65 of the person's
    height) are behind that top, so the frame draws the top over them (hidden is fine). Tea's staging at the counter, six
    cameras round the sink end (the ones that drew her shoes on the worktop at 82391a1, 120 frames), every 0.5 s."""
    cams = {f"g{y}_{d}": {"preset": "medium", "who": "nana", "yaw": y, "distance": d, "pitch": 38, "avoid": False} for y in (80, 100, 120) for d in (26, 45)}
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, TEA_COUNTER.replace("cameras:\n", "cameras:\n" + "".join(
        f"  {n}: {{preset: medium, who: nana, yaw: {c['yaw']}, distance: {c['distance']}, pitch: 38, avoid: false}}\n" for n, c in cams.items()), 1))
    assert probs == [], probs
    html = fm.page_html("w", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        r = p.pg.evaluate("""(names) => { const W = window.__COMPILED.world, out = { inside: 0, over: [] };
          const inPoly = (pt, poly) => { let c = false; for (let k = 0, j = poly.length - 1; k < poly.length; j = k++){ const A = poly[k], B = poly[j];
            if ((A[1] > pt[1]) !== (B[1] > pt[1]) && pt[0] < A[0] + (pt[1] - A[1]) * (B[0] - A[0]) / (B[1] - A[1])) c = !c; } return c; };
          for (const n of names) for (let t = 8; t <= 17.01; t += .5){ window.__seek('cam:' + n, t); const O = window.__ORDER;
            for (const id of Object.keys(W.actors)){ const q = W.pose(id, t); if (q.off || (q.sit || 0) > .05 || (q.alt || 0) > 1) continue;
              const ft = P(...W.pos(id, t, 0));
              for (const pt of window.__SHOWNP){ if (pt.actor || !pt.box || !pt.owner) continue; const inst = W.props[pt.owner]; let top = null;
                try { const an = inst.anchors(inst.state0) || {}; top = an.top || an.seat || null; } catch (e) {}
                const [[x0, y0, z0], [x1, y1, z1]] = pt.box, zt = top ? top[2] : z1;
                if (zt < W.base + 4 || zt > W.base + .65 * W.actors[id].H || z1 - z0 < 1.5) continue;
                if (!inPoly(ft, [[x0, y0], [x1, y0], [x1, y1], [x0, y1]].map(([x, y]) => P(x, y, zt)))) continue;
                out.inside++; if (O.indexOf(id) > O.indexOf(pt.key)) out.over.push([n, +t.toFixed(2), id, pt.key]); } } }
          return out; }""", list(cams))
    assert r["inside"] > 20, f"only {r['inside']} frames put feet inside a top on screen: the test proves nothing"
    assert r["over"] == [], r["over"][:8]


def test_the_edit_judges_each_prop_where_the_frame_draws_it(cat):
    """(P39) tea 9.9-14.8 s: Nana had put the red mug on the counter by the kettle, but the edit built every prop at its
    starting place, so its rules judged the mug on the table (a mug at her head was not seen; one on the table was
    turned down for a shot where it was not there), and a mug in her hand still stood on the table. Every 0.5 s of
    tea-time, the edit's props are the frame's: the same props (none in a hand), each at the same place on the ground."""
    film = fm.Film(ROOT / "films" / "tea-time.yaml")
    spec, probs, ex, _ = fm.check_film(film, cat=cat, measure=False)
    html = fm.page_html("q", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        r = p.pg.evaluate("""(dur) => { const bad = []; let n = 0;
          const where = parts => { const m = {}; for (const [o, b] of parts){ if (!b) continue; const v = m[o] = m[o] || [0, 0, 0]; v[0] += (b[0][0] + b[1][0]) / 2; v[1] += (b[0][1] + b[1][1]) / 2; v[2]++; }
            return Object.fromEntries(Object.entries(m).map(([o, v]) => [o, [v[0] / v[2], v[1] / v[2]]])); };
          for (let t = 0; t <= dur; t += .5){ window.__seek('cut', t);
            const fr = where(window.__SHOWNP.filter(q => !q.actor && q.owner && !/steam\\d*$/.test(q.key)).map(q => [q.owner, q.box]));
            const ed = where(PM.autoEdit.builtAt(t).flatMap(({ inst, parts }) => parts.filter(q => !/steam\\d*$/.test(q.id || '')).map(q => [inst.id, q.box])));
            for (const o of new Set([...Object.keys(fr), ...Object.keys(ed)])){ if (window.__COMPILED.world.props[o].cutaway) continue; n++;   // a room's walls: hidden per camera
              if (!fr[o] || !ed[o] || Math.hypot(fr[o][0] - ed[o][0], fr[o][1] - ed[o][1]) > .5) bad.push([+t.toFixed(1), o, fr[o] || 'not drawn', ed[o] || 'not judged']); } }
          return { bad, n }; }""", film.duration)
    assert r["n"] > 200, r["n"]
    assert r["bad"] == [], r["bad"][:8]


PARK_LEO = """title: Leo at the pond
set: park
cast:
  leo: {from: leo}
action:
  - {who: leo, do: enter, from: left, to: PLACE}
  - {who: leo, do: wave, at: 4}
cameras:
  wide: {preset: master}
edits:
  cut: {auto: true, seed: 1}
"""


def test_feet_stay_off_props_and_clear_of_a_pond_rim(tmp_path, cat):
    """(S19) park-day 2.5-20 s: Leo stood at pond.front with his shoes on the pond's stone ring, so he read as standing in
    the pond. The body-core check passed him (his middle was outside the ring), pond.front was 2.4 past the stones, and
    the pond's footprint stopped short of its own stones. (a) Feet at the rim are a problem with the actor and the time;
    (b) pond.front is on the grass: each foot (ankle) of Leo, measured here, is more than 0.18 of his height past the
    stones (pond.js draws them 1.4 past the water, up to 2.2 across: 3.6 past it in all)."""
    probs, _, _, _ = check_text(tmp_path, PARK_LEO.replace("PLACE", "[178.8, 118]"), cat)
    assert any("leo" in m and "foot on pond" in m for m in probs), probs
    probs, film, _, _ = check_text(tmp_path, PARK_LEO.replace("PLACE", "pond.front"), cat)
    assert not [m for m in probs if "foot on" in m or "stands in" in m], probs
    html = fm.page_html("f", fm.plugin_files(film.plugins), film.library, fm.check_film(film, cat=cat, measure=False)[0], True)
    with fm.Page(html) as p:
        r = p.pg.evaluate("""() => { const W = window.__COMPILED.world, pond = W.props.pond, a = W.actors.leo, out = [];
          const A = pond.params.length / 2 + 3.6, B = pond.params.width / 2 + 3.6, m = .18 * a.H;
          for (let t = 2; t <= W.duration; t += .25){ const q = W.pose('leo', t); if (q.off) continue;
            const an = a.ch.anchors(q, { base: W.base });
            for (const k of ['foot_l', 'foot_r']){ const [x, y] = an[k];
              if (Math.abs(x - pond.at[0]) < A + m && Math.abs(y - pond.at[1]) < B + m) out.push([+t.toFixed(2), k, +x.toFixed(1), +y.toFixed(1)]); } }
          return out; }""")
    assert r == [], f"leo's feet within 0.18 H of the pond's stones: {r[:4]}"


# ---------- park-day review, 17 Nov 2026: what each shot shows, read from the projection (the tests' own arithmetic) ----------
FRAME_JS = """([clip, t]) => { const C = window.__COMPILED, W = C.world, f = PM.film;
  const name = clip.startsWith('cam:') ? clip.slice(4) : (() => { let n = null; for (const [t0, c] of C.cfg.edits[clip]) if (t >= t0 - 1e-9) n = c; return n; })();
  const c = C.cams[name].at(t), wrap = a => Math.atan2(Math.sin(a), Math.cos(a));
  return f.inView(c, vb => { const out = { camera: name, preset: C.cams[name].preset, vb, actors: {}, props: [], ponds: [] }, V = camBasis(c.yaw, Math.max(.5, Math.min(89.5, c.pitch))).V;
    for (const id of Object.keys(W.actors)){ const q = W.pose(id, t); if (q.off) continue;
      out.actors[id] = { rect: f.bodyRect(W, id, t), feet: P(...W.pos(id, t, 0)), head: P(...W.pos(id, t, 1)), headX: P(...W.pos(id, t, .9))[0],
        depth: V[0] * q.x + V[1] * q.y + V[2] * W.pos(id, t, .5)[2], mid: W.pos(id, t, .5), H: W.actors[id].H, person: f.HAS_FACE.includes(W.actors[id].ch.kind),
        sit: q.sit || 0, alt: q.alt || 0, fade: q.fade == null ? 1 : q.fade, point: q.point || 0, wave: q.wave || 0, nod: q.nod || 0, jump: q.jump || 0,
        facing: Math.acos(Math.cos(wrap(f.faceDir(W, id, t) - c.yaw * Math.PI / 180))) * 180 / Math.PI }; }
    const F = W.at(t);
    for (const inst of Object.values(W.props)){ const b = inst.build(F.states[inst.id], { base: W.base, view: { yaw: YAW, pitch: PITCH }, t });
      for (const p of b.parts || []){ if (!p.box) continue;
        if (p.flat){ if (p.blocks){ const [[x0, y0], [x1, y1]] = p.box, cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
            out.ponds.push({ id: inst.id, oval: Array.from({ length: 36 }, (_, k) => P(cx + (x1 - x0) / 2 * Math.cos(k / 36 * 2 * Math.PI), cy + (y1 - y0) / 2 * Math.sin(k / 36 * 2 * Math.PI), W.base + .5)) }); }
          continue; }
        const pts = []; for (const x of [0, 1]) for (const y of [0, 1]) for (const z of [0, 1]) pts.push(P(p.box[x][0], p.box[y][1], p.box[z][2]));
        const mid = [0, 1, 2].map(k => (p.box[0][k] + p.box[1][k]) / 2);
        out.props.push({ id: inst.id, depth: V[0] * mid[0] + V[1] * mid[1] + V[2] * mid[2], rect: [Math.min(...pts.map(q => q[0])), Math.min(...pts.map(q => q[1])), Math.max(...pts.map(q => q[0])), Math.max(...pts.map(q => q[1]))],
          corners: (p.outline || []).length ? p.outline.map(v => P(...v)).map(q => [q[0], q[1]]) : pts.map(q => [q[0], q[1]]), outlined: !!(p.outline || []).length, box: p.box }); } }
    out.V = V;
    return out; }); }"""


def _in_frame(r, vb, margin=0.0):
    return r[0] >= vb[0] + margin and r[2] <= vb[0] + vb[2] - margin and r[1] >= vb[1] + margin and r[3] <= vb[1] + vb[3] - margin


def auto_clip(film, ex):
    """The automatic edit's name in a check's explain: `cut`, else the first. (lane hand) Hand edits ([[t, camera], ...])
    are judged as pins now and have explain rows too: miras-letter's hand `cut` is not its automatic edit (`auto`)."""
    hand = {n for n, v in (film.data.get("edits") or {}).items() if isinstance(v, list)}
    autos = [n for n in ex if n not in hand] or list(ex)
    return "cut" if "cut" in autos else autos[0]


def _film_page(tmp_path, cat, text):
    f = tmp_path / "film.yaml"
    f.write_text(text)
    film = fm.Film(f)
    spec, probs, ex, steps = fm.check_film(film, cat=cat, measure=False)
    return film, spec, probs, ex, steps


def _cut_times(shots, every=.25):
    """Every `every` seconds of each shot after the opening, 0.1 s inside its ends."""
    out = []
    for s in shots:
        if s["idiom"] == "establish":
            continue
        t = s["t0"] + .1
        while t < s["t1"] - .1:
            out.append((round(t, 2), s))
            t += every
    return out


def _perched(fr):
    """[(small, person)] where a small one's drawing is on a person's head or shoulders in this frame."""
    out, A, vb = [], fr["actors"], fr["vb"]
    inF = lambda r: r[2] > vb[0] and r[0] < vb[0] + vb[2] and r[3] > vb[1] and r[1] < vb[1] + vb[3]
    for a, qa in A.items():
        for b, qb in A.items():
            if a == b or not qb["person"] or qa["H"] > .6 * qb["H"] or qa["fade"] < .5 or qb["fade"] < .5 or not (inF(qa["rect"]) and inF(qb["rect"])):
                continue
            ra, rb = qa["rect"], qb["rect"]
            h, w = rb[3] - rb[1], rb[2] - rb[0]
            if ra[2] > qb["headX"] - .3 * w and ra[0] < qb["headX"] + .3 * w and ra[3] > rb[1] - .08 * h and ra[1] < rb[1] + .22 * h:
                out.append((a, b))
    return out


PERCHED = """title: A bird behind Nana's head
set: park
cast:
  nana: {from: nana-rose, at: [95, 160], h: 90}
  pip: {from: pip, at: [95, 146, 39]}
action:
  - {who: nana, do: wave, at: 3}
  - {who: nana, do: nod, at: 6.5}
cameras:
  wide: {preset: master}
  look: {preset: medium, who: nana, yaw: 90, pitch: 8, distance: 50}
edits:
  cut: {auto: true, seed: 1}
"""


def test_a_small_one_is_never_drawn_sitting_on_a_head(tmp_path, cat):
    """(P23) park-day 10 s: Pip landed on the rock just behind Nana and, from that camera, sat right on top of her head.
    No shot shows a small one (a bird, a cat: under 0.6 of the person's height) drawn on a person's head or shoulders.
    The film offers its own camera, level behind the bird's line, where Pip sits on Nana's head (checked first), in open
    grass so no other rule turns it down (with the rule off the edit picks it; at e9894a1 the first version of this
    fixture, by the flower bed, was turned down by other rules and the mutation was MISSED)."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, PERCHED)
    assert probs == [], probs
    html = fm.page_html("b", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        assert ("pip", "nana") in _perched(p.pg.evaluate(FRAME_JS, ["cam:look", 4])), "the film's own camera does not perch Pip on her head: the test proves nothing"
        bad = [(t, s["camera"], x) for t, s in _cut_times(ex["cut"]) for x in _perched(p.pg.evaluate(FRAME_JS, ["cut", t]))]
    assert bad == [], bad[:6]


AT_THE_KETTLE = """title: Nana at the kettle
set: kitchen
cast:
  nana: {from: nana-rose, at: counter.front, facing: kettle}
action:
  - {who: nana, do: wave, at: 3}
cameras:
  wide: {preset: master, yaw: 200}
  ots: {preset: over_shoulder, who: nana, at: kettle}
edits:
  cut: {auto: true, seed: 1}
"""


def test_over_a_shoulder_onto_a_thing_is_the_back_of_her_head_on_a_pinned_shot(tmp_path, cat):
    """(P16) mutation 24 was MISSED at 1563497: the cut no longer takes an over-the-shoulder shot onto a thing (newer rules
    turn those down first), so letting the shoulder off whatever the shot looks at changed no cut. Nana faces the kettle
    and the film's own camera looks over her shoulder onto it, pinned over her wave: at the shot's start, middle and end
    her face is turned more than 95 degrees from the camera (measured: the back of her head), and the pinned shot's
    faults say so; the shoulder is let off only when the shot looks at someone's face."""
    film, spec, steps, sh = _pinned_shot(tmp_path, cat, AT_THE_KETTLE, "{at: 3, camera: ots, dur: 2.5}")
    assert sh["camera"] == "ots", sh
    html = fm.page_html("os", fm.plugin_files(film.plugins), film.library, spec, True)
    js = "(t) => { const C = window.__COMPILED; return PM.film.faceShare(C.world, 'nana', t, C.cams.ots.at(t)); }"
    with fm.Page(html) as p:
        away = [math.degrees(math.acos(max(-1, min(1, p.pg.evaluate(js, t))))) for t in (sh["t0"] + .1, (sh["t0"] + sh["t1"]) / 2, sh["t1"] - .1)]
    assert min(away) > 95, f"over her shoulder her face is only {min(away):.0f} degrees from the camera: the test proves nothing"
    assert any(re.search(r"\bshows the back of nana's head", f) for f in sh["faults"]), \
        f"her face is turned {min(away):.0f} degrees or more from the camera, but the pinned shot's faults do not say so: {sh['faults']}"


def test_a_small_one_sitting_on_a_head_is_judged_on_a_pinned_shot(tmp_path, cat):
    """(P23) mutation 34 was MISSED at 1563497: the film's own camera, where Pip sits on Nana's head, is turned down by
    newer rules as well (Pip drawn on the fence, the fence touching her head), so switching the perched rule off changed
    no cut. Pinned over the wave, the camera is judged by every rule: at the shot's moments where the frame perches Pip
    on her head (measured), the pinned shot's faults say so."""
    film, spec, steps, sh = _pinned_shot(tmp_path, cat, PERCHED, "{at: 3, camera: look, dur: 2.5}")
    assert sh["camera"] == "look", sh
    html = fm.page_html("bp", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        seen = [round(t, 2) for t in (sh["t0"] + .05, (sh["t0"] + sh["t1"]) / 2, sh["t1"] - .05)
                if ("pip", "nana") in _perched(p.pg.evaluate(FRAME_JS, ["cut", round(t, 3)]))]
    assert seen, "the pinned camera never perches Pip on her head: the test proves nothing"
    assert any(re.search(r"\bpip looks perched on nana's head", f) for f in sh["faults"]), \
        f"the frame perches Pip on her head at {seen}, but the pinned shot's faults do not say so: {sh['faults']}"


PROP_AT_HEAD_JS ="""([clip, t]) => { const C = window.__COMPILED, W = C.world, f = PM.film; window.__seek(clip, t);
  const name = clip.startsWith('cam:') ? clip.slice(4) : (() => { let n = null; for (const [t0, c] of C.cfg.edits[clip]) if (t >= t0 - 1e-9) n = c; return n; })();
  return f.inView(C.cams[name].at(t), vb => { const out = [];
    const things = window.__SHOWNP.filter(p => !p.actor && p.owner && p.box && !/steam\\d*$/.test(p.key) && W.props[p.owner] && W.props[p.owner].size
      && Math.max(...W.props[p.owner].size) < 12).map(p => { const pts = []; for (const x of [0, 1]) for (const y of [0, 1]) for (const z of [0, 1]) pts.push(P(p.box[x][0], p.box[y][1], p.box[z][2]));
        return [p.owner, [Math.min(...pts.map(q => q[0])), Math.min(...pts.map(q => q[1])), Math.max(...pts.map(q => q[0])), Math.max(...pts.map(q => q[1]))]]; });
    for (const id of Object.keys(W.actors)){ const q = W.pose(id, t); if (q.off || (q.fade != null && q.fade < .5) || !f.HAS_FACE.includes(W.actors[id].ch.kind)) continue;
      const r = f.bodyRect(W, id, t), w = r[2] - r[0], hz = [r[0] + .1 * w, r[1], r[2] - .1 * w, r[1] + .3 * (r[3] - r[1])];
      if (!(r[2] > vb[0] && r[0] < vb[0] + vb[2] && r[3] > vb[1] && r[1] < vb[1] + vb[3])) continue;
      for (const [pid, b] of things) if (b[0] < hz[2] && b[2] > hz[0] && b[1] < hz[3] && b[3] > hz[1]) out.push([pid, id]); }
    return out; }); }"""


PROP_AT_HEAD = """title: Nana by the kettle
set: kitchen
cast:
  nana: {from: nana-rose, at: counter.front, facing: table}
action:
  - {who: nana, do: wave, at: 3}
cameras:
  wide: {preset: master, yaw: 200}
  shoulder: {preset: medium, who: nana, yaw: 15, pitch: 20, distance: 40, avoid: false}
edits:
  cut: {auto: true, seed: 1}
"""


def test_a_small_prop_is_never_drawn_at_a_head(tmp_path, cat):
    """(P35) tea 13.1, 14.0 and 17.4 s (e0cdcf78): the kettle on the counter behind Nana was drawn at her shoulder, a
    black thing that read as a backpack or a camera. No shot draws a thing small enough to hold (under 12 every way: a
    kettle, a mug) inside the top 30% of a person's body on screen; what is in their hand is drawn as part of them, not
    as the prop. Nana stands at the counter with her back to it and the film offers its own camera, checked first,
    where the kettle sits on her shoulder and nothing else is wrong (it passes every other rule)."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, PROP_AT_HEAD)
    assert probs == [], probs
    html = fm.page_html("k", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        assert ["kettle", "nana"] in p.pg.evaluate(PROP_AT_HEAD_JS, ["cam:shoulder", 3.5]), "the film's own camera does not put the kettle at her shoulder: the test proves nothing"
        bad = [(t, s["camera"], x) for t, s in _cut_times(ex["cut"]) for x in p.pg.evaluate(PROP_AT_HEAD_JS, ["cut", t])]
    assert bad == [], bad[:6]


def test_the_small_prop_is_never_drawn_at_a_head_rule_judges_a_pinned_shot(tmp_path, cat):
    """(P35) mutation 39f was MISSED at 1563497: the film's own camera, where the kettle sits on Nana's shoulder, is turned
    down by a newer rule as well (the kettle drawn touching her head), so switching the prop-at-head rule off changed no
    cut. Pinned over the wave, the camera is judged by every rule: at the shot's moments where the frame draws the
    kettle in the top 30% of her body (measured), the pinned shot's faults say so."""
    film, spec, steps, sh = _pinned_shot(tmp_path, cat, PROP_AT_HEAD, "{at: 3, camera: shoulder, dur: 2.5}")
    assert sh["camera"] == "shoulder", sh
    html = fm.page_html("kp", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        seen = [round(t, 2) for t in (sh["t0"] + .05, (sh["t0"] + sh["t1"]) / 2, sh["t1"] - .05)
                if ["kettle", "nana"] in p.pg.evaluate(PROP_AT_HEAD_JS, ["cut", round(t, 3)])]
    assert seen, "the pinned camera never draws the kettle at her head: the test proves nothing"
    assert any(re.search(r"\bkettle drawn at nana's head or shoulders", f) for f in sh["faults"]), \
        f"the frame draws the kettle at her head at {seen}, but the pinned shot's faults do not say so: {sh['faults']}"


PROP_ON_EDGE_JS = """([clip, t]) => { const C = window.__COMPILED, W = C.world, f = PM.film; window.__seek(clip, t);
  const name = clip.startsWith('cam:') ? clip.slice(4) : (() => { let n = null; for (const [t0, c] of C.cfg.edits[clip]) if (t >= t0 - 1e-9) n = c; return n; })();
  const c = C.cams[name].at(t), V = camBasis(c.yaw, Math.max(.5, Math.min(89.5, c.pitch))).V, dp = q => V[0] * q[0] + V[1] * q[1] + V[2] * q[2];
  return f.inView(c, vb => { const out = [], small = o => W.props[o] && W.props[o].size && Math.max(...W.props[o].size) < 12, by = {};
    const drawn = new Set(window.__SHOWNP.filter(q => !q.actor && q.owner).map(q => q.owner)), F = W.at(t), ctx = { base: W.base, view: { yaw: YAW, pitch: PITCH }, t };
    for (const o of drawn){ const inst = W.props[o]; if (inst.cutaway) continue;   // the parts as built (the frame's sort lifts a small thing's box to its host's top)
      for (const q of (f.placedBuild(W, F, inst, ctx) || { parts: [] }).parts) if (q.box && !q.flat && !/steam\\d*$/.test(q.id || '')) (by[o] = by[o] || []).push(q); }
    for (const [o, ps] of Object.entries(by)){ if (!small(o)) continue;
      const lo = [0, 1, 2].map(k => Math.min(...ps.map(q => q.box[0][k]))), hi = [0, 1, 2].map(k => Math.max(...ps.map(q => q.box[1][k])));
      const mx = (lo[0] + hi[0]) / 2, my = (lo[1] + hi[1]) / 2, bp = P(mx, my, lo[2]), h = Math.abs(bp[1] - P(mx, my, hi[2])[1]), d = dp([mx, my, (lo[2] + hi[2]) / 2]);
      for (const [o2, ps2] of Object.entries(by)){ if (o2 === o || small(o2)) continue;
        for (const q of ps2){ const [[x0, y0, z0], [x1, y1, z1]] = q.box; if (z1 - z0 < 1.5 || dp(q.box[0].map((v, k) => (v + q.box[1][k]) / 2)) <= d) continue;
          if (mx > x0 - 1 && mx < x1 + 1 && my > y0 - 1 && my < y1 + 1) continue;
          const pts = []; for (const x of [x0, x1]) for (const y of [y0, y1]) for (const z of [z0, z1]) pts.push(P(x, y, z));
          const top = Math.min(...pts.map(v => v[1]));
          if (bp[0] > Math.min(...pts.map(v => v[0])) && bp[0] < Math.max(...pts.map(v => v[0])) && bp[1] - top > -.3 * h && bp[1] - top < .6 * h) out.push([o, o2]); } } }
    return out; }); }"""


PROP_ON_EDGE = """title: Nana talks to the cat by the kettle
set: kitchen
cast:
  nana: {from: nana-rose, at: counter.front, facing: table}
  cat: {from: marmalade, at: [50, 90], facing: nana}
action:
  - {who: nana, do: say, text: "Nearly ready.", to: cat, at: 3}
cameras:
  wide: {preset: master, yaw: 200}
  side: {preset: two_shot, who: [nana, cat], yaw: 90, distance: 67, pitch: 16, avoid: false}
edits:
  cut: {auto: true, seed: 1}
"""


def test_a_small_prop_never_stands_on_the_edge_of_a_nearer_one(tmp_path, cat):
    """(P38) tea 13.1-14 s (the restaged cut, lane-film 18 Nov): from a low side two-shot the kettle on the counter, behind
    the fridge, sat on the fridge's top edge, so it read as standing on the fridge. No shot draws a thing small enough to
    hold with its foot on screen inside the width of a nearer, larger prop's top edge, from 0.3 of its own height above
    that edge to 0.6 below it (half hidden behind it). The film offers that two-shot as its own camera, checked first;
    nothing else is wrong with it."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, PROP_ON_EDGE)
    assert probs == [], probs
    html = fm.page_html("e", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        assert ["kettle", "fridge"] in p.pg.evaluate(PROP_ON_EDGE_JS, ["cam:side", 4]), "the film's own camera does not stand the kettle on the fridge: the test proves nothing"
        bad = [(t, s["camera"], x) for t, s in _cut_times(ex["cut"]) for x in p.pg.evaluate(PROP_ON_EDGE_JS, ["cut", t])]
    assert bad == [], bad[:6]


SPEAKER_FROM_ABOVE = """title: Nana talks to the cat from the counter
set: kitchen
cast:
  nana: {from: nana-rose, at: counter.front, facing: counter}
  cat: {from: marmalade, at: [50, 90], facing: nana}
action:
  - {who: nana, do: say, text: "Nearly ready.", to: cat, at: 3}
cameras:
  wide: {preset: master, yaw: 300}
  high: {preset: two_shot, who: [nana, cat], yaw: 120, distance: 45, pitch: 38, avoid: false}
edits:
  cut: {auto: true, seed: 1}
"""


def test_a_speaker_s_face_is_seen_from_a_high_camera_too(tmp_path, cat):
    """(P41) tea 14.0 s (12308966, the lead's review): Nana said "Nearly ready." with the back of her head to us, only hair
    and a sliver of cheek, though the speaker rule passed it: her face pointed 60 degrees round from the camera, inside
    the 63 allowed, but the camera looked down from 38 degrees, so it saw the top and back of her head. The rule now
    asks how much of the face the camera sees (the cosine between the face's way and the way to the lens, pitch
    included): at least what a level camera 63 degrees round sees. The film offers that high two-shot as its own camera
    (checked first); every 0.25 s of the line after its first 0.3 s, the speaker's face share is that much or more."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, SPEAKER_FROM_ABOVE)
    assert probs == [], probs
    line = next(s for s in steps if s["do"] == "say")
    html = fm.page_html("s", fm.plugin_files(film.plugins), film.library, spec, True)
    js = """([clip, t]) => { const C = window.__COMPILED, W = C.world, f = PM.film;
      const name = clip.startsWith('cam:') ? clip.slice(4) : (() => { let n = null; for (const [t0, c] of C.cfg.edits[clip]) if (t >= t0 - 1e-9) n = c; return n; })();
      const c = C.cams[name].at(t), d = Math.acos(Math.cos(c.yaw * Math.PI / 180 - f.faceDir(W, 'nana', t))) * 180 / Math.PI;
      return { name, share: Math.cos(c.pitch * Math.PI / 180) * Math.cos(d * Math.PI / 180), round: d, pitch: c.pitch }; }"""
    with fm.Page(html) as p:
        own = p.pg.evaluate(js, ["cam:high", (line["start"] + line["end"]) / 2])
        assert own["round"] < 63 and own["share"] < math.cos(math.radians(63)), f"the film's own camera is not the lenient case: {own}"
        bad, t = [], line["start"] + .3
        while t < line["end"] - .05:
            r = p.pg.evaluate(js, ["cut", t])
            if r["share"] < math.cos(math.radians(63)) - 1e-6:
                bad.append((round(t, 2), r["name"], round(r["share"], 2), round(r["round"]), r["pitch"]))
            t += .25
    assert bad == [], bad[:6]


def test_a_speaker_s_face_is_seen_rule_judges_a_pinned_high_shot(tmp_path, cat):
    """(P41) mutation 43f was MISSED at 1563497: the film's own high two-shot is turned down by a newer rule as well (Nana's
    feet touching the stove), so judging her face share by the level angle alone changed no cut. Pinned over the line,
    the camera is judged by every rule: where her face share from that height is under what a level camera 63 degrees
    round sees though she is turned under 63 degrees (measured every 0.25 s of the line), the pinned shot's faults name
    her face."""
    film, spec, steps, sh = _pinned_shot(tmp_path, cat, SPEAKER_FROM_ABOVE, "{at: 2.8, camera: high, dur: 3}")
    assert sh["camera"] == "high", sh
    line = next(s for s in steps if s["do"] == "say")
    js = """(t) => { const C = window.__COMPILED, W = C.world, f = PM.film, c = C.cams.high.at(t);
      const d = Math.acos(Math.cos(c.yaw * Math.PI / 180 - f.faceDir(W, 'nana', t))) * 180 / Math.PI;
      return { share: Math.cos(c.pitch * Math.PI / 180) * Math.cos(d * Math.PI / 180), round: d }; }"""
    html = fm.page_html("sp", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        lenient, t = [], line["start"] + .3
        while t < line["end"] - .05:
            r = p.pg.evaluate(js, t)
            if r["round"] < 63 and r["share"] < math.cos(math.radians(63)) - 1e-6:
                lenient.append((round(t, 2), round(r["share"], 2), round(r["round"])))
            t += .25
    assert lenient, "the pinned camera never sees her face turned under 63 degrees yet too little of it: the test proves nothing"
    assert any(re.search(r"\bnana's face\b", f) for f in sh["faults"]), \
        f"her face share is too small at {lenient[:4]}, but the pinned shot's faults do not name her face: {sh['faults']}"


LEG_CUT_JS ="""([clip, t]) => { const C = window.__COMPILED, W = C.world, f = PM.film;
  const name = clip.startsWith('cam:') ? clip.slice(4) : (() => { let n = null; for (const [t0, c] of C.cfg.edits[clip]) if (t >= t0 - 1e-9) n = c; return n; })();
  return f.inView(C.cams[name].at(t), vb => { const bot = vb[1] + vb[3], out = [];
    for (const id of Object.keys(W.actors)){ const q = W.pose(id, t); if (q.off || !f.HAS_FACE.includes(W.actors[id].ch.kind)) continue;
      const ft = P(...W.pos(id, t, 0)), kn = P(...W.pos(id, t, .3)), hd = P(...W.pos(id, t, .9));
      if (hd[0] < vb[0] || hd[0] > vb[0] + vb[2] || hd[1] > bot) continue;
      if (ft[1] > bot - .02 * vb[3] && kn[1] < bot) out.push([id, +((ft[1] - bot) / vb[3]).toFixed(3)]); }
    return out; }); }"""


LEG_CUT = """title: Nana in the garden
set: garden
cast:
  nana: {from: nana-rose, at: [120, 95], h: 0}
action:
  - {who: nana, do: say, text: "What a day.", at: 3}
cameras:
  wide: {preset: master, yaw: 200}
  mid: {preset: medium, who: nana, yaw: 0, turn: 0}
edits:
  cut: {auto: true, seed: 3}
"""


def test_a_frame_never_cuts_a_person_through_the_shins_or_shoes(tmp_path, cat):
    """(P42) tea 2.52 s and 6.0 s (12308966, the lead's review): a medium shot's bottom edge ran through Nana's shoes.
    A person's legs may run off the bottom of a close shot only above the knees: the bottom edge never lies between
    their knees and their shoes (the shoes in with at least 2% of the frame to spare). The film's own medium shot,
    checked first, puts her shoes on the bottom edge and nothing else is wrong with it."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, LEG_CUT)
    assert probs == [], probs
    html = fm.page_html("l", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        assert p.pg.evaluate(LEG_CUT_JS, ["cam:mid", 3.5]), "the film's own camera does not cut her legs below the knee: the test proves nothing"
        bad = [(t, s["camera"], x) for t, s in _cut_times(ex["cut"]) for x in p.pg.evaluate(LEG_CUT_JS, ["cut", t])]
    assert bad == [], bad[:6]


def test_a_frame_through_the_shins_is_judged_on_a_pinned_shot(tmp_path, cat):
    """(P42) mutation 44f was MISSED at 1563497: the cut does not take the film's own medium shot for the line with the
    shins rule on or off (it breaks no other rule: another camera is preferred), so switching the rule off changed no
    cut. Pinned over the line, the camera is
    judged by every rule: at the shot's moments where the frame's bottom edge runs between Nana's knees and shoes
    (measured), the pinned shot's faults say so."""
    film, spec, steps, sh = _pinned_shot(tmp_path, cat, LEG_CUT, "{at: 3, camera: mid, dur: 2}")
    assert sh["camera"] == "mid", sh
    html = fm.page_html("lp", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        seen = [round(t, 2) for t in (sh["t0"] + .05, (sh["t0"] + sh["t1"]) / 2, sh["t1"] - .05) if p.pg.evaluate(LEG_CUT_JS, ["cut", round(t, 3)])]
    assert seen, "the pinned camera never cuts her legs below the knee: the test proves nothing"
    assert any(re.search(r"\bcuts nana through the legs below the knee", f) for f in sh["faults"]), \
        f"the frame cuts her legs below the knee at {seen}, but the pinned shot's faults do not say so: {sh['faults']}"


THIN_AT_FACE_JS = """([clip, t]) => { const C = window.__COMPILED, W = C.world, f = PM.film; window.__seek(clip, t);
  const name = clip.startsWith('cam:') ? clip.slice(4) : (() => { let n = null; for (const [t0, c] of C.cfg.edits[clip]) if (t >= t0 - 1e-9) n = c; return n; })();
  const c = C.cams[name].at(t);
  return f.inView(c, vb => { const out = [], F = W.at(t), ctx = { base: W.base, view: { yaw: YAW, pitch: PITCH }, t };
    const thin = b => { const d = [0, 1, 2].map(k => b[1][k] - b[0][k]).sort((x, y) => x - y); return d[1] <= 2.5 || d[2] <= 6; };
    const drawn = new Set(window.__SHOWNP.filter(q => !q.actor && q.owner).map(q => q.owner));
    for (const id of Object.keys(W.actors)){ if (!f.HAS_FACE.includes(W.actors[id].ch.kind) || W.pose(id, t).off) continue;
      const an = W.actors[id].ch.anchors(W.pose(id, t), { base: W.base }), r = (an.top[2] - an.head[2]) / 1.25;
      const fp = [[r, 0, 0], [-r, 0, 0], [0, r, 0], [0, -r, 0], [0, 0, r], [0, 0, -r]].map(d => [an.head[0] + d[0], an.head[1] + d[1], an.head[2] + d[2]]).concat([an.eye, an.mouth].filter(Boolean)).map(v => P(...v));
      const xs = fp.map(v => v[0]), ys = fp.map(v => v[1]), m = .05 * (Math.max(...ys) - Math.min(...ys));
      const fb = [Math.min(...xs) - m, Math.min(...ys) - m, Math.max(...xs) + m, Math.max(...ys) + m];
      if (fb[2] < vb[0] || fb[0] > vb[0] + vb[2] || fb[3] < vb[1] || fb[1] > vb[1] + vb[3]) continue;
      for (const o of drawn){ const inst = W.props[o]; if (inst.cutaway) continue;
        for (const p of (f.placedBuild(W, F, inst, ctx) || { parts: [] }).parts){ if (!p.box || p.flat || /steam\\d*$/.test(p.id || '')) continue;
          for (const b of [p.box, ...(p.pieces || [])].filter(thin)){ const pts = []; for (const x of [0, 1]) for (const y of [0, 1]) for (const z of [0, 1]) pts.push(P(b[x][0], b[y][1], b[z][2]));
            if (Math.min(...pts.map(v => v[0])) < fb[2] && Math.max(...pts.map(v => v[0])) > fb[0] && Math.min(...pts.map(v => v[1])) < fb[3] && Math.max(...pts.map(v => v[1])) > fb[1]) { out.push([o, id]); break; } } } } }
    return out; }); }"""


THIN_AT_FACE = """title: Nana by the sink
set: kitchen
cast:
  nana: {from: nana-rose, at: counter.front, facing: table}
action:
  - {who: nana, do: say, text: "Tea time.", at: 3}
cameras:
  wide: {preset: master, yaw: 200}
  tap: {preset: medium, who: nana, yaw: 300, pitch: 20, avoid: false}
edits:
  cut: {auto: true, seed: 3}
"""


def test_no_thin_part_is_drawn_at_a_face(tmp_path, cat):
    """(P43) tea 17.31 s (12308966, the lead's review): the sink's white tap, behind Nana, was drawn at her chin and read
    as a pipe out of her mouth. No shot draws a thin fixed piece (a tap, a chair's rail, a pole: two of its sizes 2.5 or
    less, or a fitting 6 or less every way) touching or entering a head as drawn (its own anchor, not the body's pose
    point), in front or behind. The counter's tap is its own piece now, so it can be seen; the film's own camera,
    checked first, puts it at Nana's face and nothing else is wrong with it."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, THIN_AT_FACE)
    assert probs == [], probs
    html = fm.page_html("t", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        assert ["counter", "nana"] in p.pg.evaluate(THIN_AT_FACE_JS, ["cam:tap", 3.5]), "the film's own camera does not put the tap at her face: the test proves nothing"
        bad = [(t, s["camera"], x) for t, s in _cut_times(ex["cut"]) for x in p.pg.evaluate(THIN_AT_FACE_JS, ["cut", t])]
    assert bad == [], bad[:6]


SEATED_AT_TABLE = """title: Nana at the table
set: kitchen
cast:
  nana: {from: nana-rose, at: [72, 28], facing: table}
  cat: {from: marmalade, at: [72, 88], facing: nana}
action:
  - {id: sits, who: nana, do: sit, on: chair1.seat}
  - {who: nana, do: say, text: "Ahh. Perfect.", to: cat, mood: happy, after: sits}
cameras:
  wide: {preset: master, yaw: 300}
edits:
  cut: {auto: true, seed: 1}
"""


def test_a_line_said_seated_at_a_table_gets_a_clean_shot(tmp_path, cat):
    """(P45) tea "Ahh. Perfect." after P41: Nana, seated at the table, spoke to the cat across it, and every camera that saw
    her face was turned down as 'view blocked by table': the table she sits at hid her lap (the waist point), which is
    what a table does. A seated person's lap behind the table they sit at (lower than their chest, within half their
    height) no longer counts as blocked; the head still must be seen. The cut films the line with a shot that passes
    every rule, and the speaker's face share holds through the line."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, SEATED_AT_TABLE)
    assert probs == [], probs
    least = [(s["t0"], s["why"]) for s in ex["cut"] if s["why"].startswith("nothing passed")]
    assert least == [], least
    line = next(s for s in steps if s["do"] == "say")
    html = fm.page_html("st", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        shares = [p.pg.evaluate("""(t) => { const C = window.__COMPILED, W = C.world; let n = null;
          for (const [t0, c] of C.cfg.edits.cut) if (t >= t0 - 1e-9) n = c; return PM.film.faceShare(W, 'nana', t, C.cams[n].at(t)); }""", line["start"] + .3 + k * .5)
          for k in range(int((line["end"] - line["start"] - .4) / .5) + 1)]
    assert min(shares) >= math.cos(math.radians(63)) - 1e-6, shares


def test_a_film_changes_a_set_prop_by_its_id(tmp_path, cat):
    """(P46) tea 2.52 s (12308966, the lead's review): Nana's red scarf ran straight into the red mug in her hand and read as
    one object. The cheapest fix is the mug's colour in the film, but a film could only add props to its set, never change
    one (the same id twice was refused). A film prop with the id of a set prop now changes that prop: its type comes from
    the set, its other params are merged in, and the set keeps one prop of that id."""
    text = """title: A yellow mug
set: kitchen
cast:
  nana: {from: nana-rose, at: [88, 50], facing: table}
props:
  - {id: mug1, color: mustard}
action:
  - {who: nana, do: take, what: mug1}
"""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, text)
    assert probs == [], probs
    mugs = [p for p in spec["set"]["props"] if p.get("id") == "mug1"]
    assert len(mugs) == 1 and mugs[0]["type"] == "mug" and mugs[0]["color"] == "mustard", mugs
    html = fm.page_html("pr", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        assert p.pg.evaluate("() => window.__COMPILED.world.props.mug1.params.color") == "mustard"


def test_a_film_prop_without_a_type_must_name_a_set_prop(tmp_path, cat):
    """The schema lets a film prop leave out type: (it then changes the set's prop of that id, P46), so editors accept
    tea-time's `{id: mug1, color: mustard}`. The schema cannot know the set's ids, so the check must: a typeless prop whose
    id is in no set is refused, naming the line and the set's props, never passed on to the page as a prop of no kind."""
    text = """title: A cup that is not there
set: kitchen
cast:
  nana: {from: nana-rose, at: [88, 50], facing: table}
props:
  - {id: cup9, color: mustard}
action:
  - {who: nana, do: wave}
"""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, text)
    hits = [m for m in probs if "cup9" in m and "type" in m]
    assert hits and ":6:" in hits[0] and "mug1" in hits[0], probs
    assert len(probs) == 1, probs                  # said once, at its line; not again by the page as "set prop #N has no type"


POLE_AT_HEAD = """title: Nana by the lamp post
set: street_corner
cast:
  nana: {from: nana-rose, at: [156, 170], h: 180}
action:
  - {who: nana, do: say, text: "What a lovely day.", at: 3}
cameras:
  wide: {preset: master}
  pole: {preset: medium, who: nana, yaw: 165, pitch: 20, avoid: false}
edits:
  cut: {auto: true, seed: 3}
"""


def test_no_pole_is_drawn_through_a_head(tmp_path, cat):
    """(P43, the lead's addition; park-day 20 s on 65e55d0b, lane-park P48) the lamp post was drawn straight through the
    back of Nana's head. The head rule judges the whole head as drawn, the back of it included, and a lamp post (like a
    traffic light) now shows the edit its pole, arm and lantern as pieces. Nana stands by the street's lamp post and the
    film's own camera, checked first, puts the pole through her head with nothing else wrong."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, POLE_AT_HEAD)
    assert probs == [], probs
    html = fm.page_html("pl", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        assert ["lamp2", "nana"] in p.pg.evaluate(THIN_AT_FACE_JS, ["cam:pole", 3.5]), "the film's own camera does not put the pole through her head: the test proves nothing"
        bad = [(t, s["camera"], x) for t, s in _cut_times(ex["cut"]) for x in p.pg.evaluate(THIN_AT_FACE_JS, ["cut", t])]
    assert bad == [], bad[:6]


def test_glasses_are_drawn_only_over_eyes_that_are_drawn(cat):
    """(P49) tea 10-12 s (ad7e3e5c, the lead's review): seen from behind and above, Nana's glasses were drawn as a solid black
    patch at the edge of her face, an eye-patch. A lens was drawn while its normal faced the viewer by .05, its eye only from
    .3: in between, the lens ring was drawn almost edge-on with its dark rim and no eye in it. Over every camera round her
    (every 10 degrees, three heights) at tea 10 s and 12 s: never more lenses drawn than eyes."""
    film = fm.Film(ROOT / "films" / "tea-time.yaml")
    spec, probs, ex, _ = fm.check_film(film, cat=cat, measure=False)
    html = fm.page_html("gl", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        r = p.pg.evaluate("""() => { const W = window.__COMPILED.world, a = W.actors.nana, bad = [], patch = []; let views = 0, lensed = 0;
          for (const t of [10, 12]) for (let yaw = 0; yaw < 360; yaw += 10) for (const pitch of [10, 25, 38]){
            setView(yaw, pitch); const q = W.pose('nana', t), d = a.ch.draw(q, { base: W.base, t });
            const lenses = (d.svg.match(/fill="#e8f4f8"/g) || []).length, eyes = (d.svg.match(/<circle [^>]*fill="#231e16"/g) || []).length;
            views++; if (lenses) lensed++; if (lenses > eyes) bad.push([t, yaw, pitch, lenses, eyes]);
            // counting is not enough: the coat and the bun draw dark dots of the eye's colour too (4-5 per view), so a lens
            // over a hidden eye still had "enough eyes". Each lens must hold an eye dot inside its own ring on screen.
            const dots = [...d.svg.matchAll(/<circle cx="([-\\d.]+)" cy="([-\\d.]+)" r="[\\d.]+" fill="#231e16"/g)].map(m => [+m[1], +m[2]]);
            for (const m of d.svg.matchAll(/<path d="M([^"]+)Z" fill="#e8f4f8"/g)){
              const ring = m[1].split('L').map(s => s.trim().split(/\\s+/).map(Number));
              const inside = ([x, y]) => { let c = false; for (let i = 0, j = ring.length - 1; i < ring.length; j = i++){
                const [xi, yi] = ring[i], [xj, yj] = ring[j]; if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) c = !c; } return c; };
              if (!dots.some(inside)) patch.push([t, yaw, pitch]); } }
          return { bad, patch, views, lensed }; }""")
    assert r["lensed"] > 20, f"glasses drawn in only {r['lensed']} of {r['views']} views: the test proves nothing"
    assert r["bad"] == [], r["bad"][:8]
    assert r["patch"] == [], f"a lens with no eye inside it (an eye-patch) at [t, yaw, pitch]: {r['patch'][:8]}"


FACE_MOST = """title: Nana at the kettle
set: kitchen
cast:
  nana: {from: nana-rose, at: counter.front, facing: counter}
action:
  - {who: nana, do: set, what: kettle.power, to: 1, dur: 3.5, at: 3}
  - {who: nana, do: say, text: "There we are.", mood: happy, after: prev}
cameras:
  wide: {preset: master, yaw: 120}
  back: {preset: medium, who: nana, yaw: 300, turn: 0, distance: 30, pitch: 38, avoid: false}
edits:
  cut: {auto: true, seed: 1}
"""


def test_a_shot_of_one_person_shows_their_face_for_most_of_it(tmp_path, cat):
    """(P50) tea 9.9-13 s (ad7e3e5c, the lead's review): 3.1 s held on the back of Nana's head as she worked at the counter;
    the back-of-head rule passed it (her face was within 95 degrees at the middle and the end). A shot of one person
    longer than 1.5 s shows their face (as much of it as a speaker's, P41) at most of its moments every 0.25 s, unless
    they are walking away from us then; working at a counter is not walking away. The film offers its own camera,
    beside and behind her at the kettle, where nothing else is wrong. She speaks after it, so the kettle shot is not the
    closing one: as the closing shot, 'ends on nana in profile' (P56) turned the camera down as well, and the rule could be
    switched off unseen (mutation 49f, MISSED at cdc6a6d). Every camera the edit would take for the kettle shot (the one
    it picked, its alternates and each named camera it did not turn down) is measured, not only the one it picked."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, FACE_MOST)
    assert probs == [], probs
    html = fm.page_html("fm", fm.plugin_files(film.plugins), film.library, spec, True)
    js = """([clip, t0, t1]) => { const C = window.__COMPILED, W = C.world; let n = 0, ok = 0;
      for (let t = t0 + .1; t < t1 - .05; t += .25){ let name = clip.slice(4); if (!clip.startsWith('cam:')) for (const [a, c] of C.cfg.edits[clip]) if (t >= a - 1e-9) name = c;
        const c = C.cams[name].at(t); n++;
        if (PM.film.faceShare(W, 'nana', t, c) >= Math.cos(63 * Math.PI / 180)){ ok++; continue; }
        const v = W.vel('nana', t), sp = Math.hypot(v[0], v[1]), V = camBasis(c.yaw, Math.max(.5, Math.min(89.5, c.pitch))).V;
        if (sp > W.actors.nana.H * .15 && (v[0] * V[0] + v[1] * V[1]) / (sp * (Math.hypot(V[0], V[1]) || 1)) < -.3) ok++; }
      return n ? ok / n : 1; }"""
    with fm.Page(html) as p:
        sh = next(s for s in ex["cut"] if s["idiom"] != "establish")
        assert p.pg.evaluate(js, ["cam:back", sh["t0"], sh["t1"]]) < .5, "the film's own camera shows her face for most of the shot: the test proves nothing"
        bad = [(s["t0"], s["camera"], round(f, 2)) for s in ex["cut"] if s["idiom"] != "establish" and s["t1"] - s["t0"] > 1.5
               for f in [p.pg.evaluate(js, ["cut", s["t0"], s["t1"]])] if f < .5]
        turned_down = {r["camera"] for r in sh.get("rejected", [])}
        takes = {sh["camera"], *(a if isinstance(a, str) else a.get("camera") for a in sh.get("alternates", []))}
        takes |= {"back"} - turned_down                 # the wide is the opening's own camera: never cut to from itself
        takes.discard(None)
        would = [(c, round(f, 2)) for c in sorted(takes) for f in [p.pg.evaluate(js, [f"cam:{c}", sh["t0"], sh["t1"]])] if f < .5]
    assert bad == [], bad
    assert would == [], f"cameras the edit would take for the kettle shot {sh['t0']}-{sh['t1']} s that show her face for under half of it: {would}"


def test_a_beat_over_inside_the_opening_asks_for_no_shot(tmp_path, cat):
    """(E14) tea (ad7e3e5c and the round-3 restagings): Nana takes the mug in the first 1.6 s, inside the 2.4 s opening, and
    the take still asked for a 'using' shot at 2.4 s, so the start of her walk away to the counter was cut as a shot of
    her hands and judged as one (the back of her head). E11 let off only walks. Any beat over inside the opening asks
    for no shot of its own: the shot after the opening belongs to the next beat."""
    text = """title: Nana takes her mug and goes
set: kitchen
cast:
  nana: {from: nana-rose, at: [88, 50], facing: table}
action:
  - {who: nana, do: take, what: mug1}
  - {who: nana, do: walk, to: counter.front}
cameras:
  wide: {preset: master, yaw: 40}
edits:
  cut: {auto: true, seed: 2}
"""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, text)
    assert probs == [], probs
    take = next(s for s in steps if s["do"] == "take")
    opening = ex["cut"][0]["t1"]
    assert take["end"] <= opening, (take, opening)
    late = [(s["t0"], s["idiom"], s["beat"]) for s in ex["cut"][1:] if "(nana take)" in (s.get("beat") or "")]
    assert late == [], late


def test_no_lens_is_drawn_nearly_edge_on(cat):
    """(P51) tea 16.1 s (7a69f744, the lead's review): as Nana turned from the kettle her glasses still showed as a black blob
    at the edge of her cheek: a lens ring seen nearly edge-on (its short axis 0.14 of its long one on screen), filled by
    its rim. Every lens drawn, in tea's cut every 0.05 s from 15.6 to 16.6 s and from every camera round her (every 10
    degrees, three heights) at 16.1 s, is at least 0.4 as wide as it is long on screen."""
    film = fm.Film(ROOT / "films" / "tea-time.yaml")
    spec, probs, ex, _ = fm.check_film(film, cat=cat, measure=False)
    html = fm.page_html("ln", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        r = p.pg.evaluate("""() => { const C = window.__COMPILED, W = C.world, a = W.actors.nana, bad = []; let lenses = 0;
          const aspect = d => { const v = d.replace(/[MLZ]/g, ' ').trim().split(/\\s+/).map(Number), x = [], y = []; for (let i = 0; i + 1 < v.length; i += 2){ x.push(v[i]); y.push(v[i + 1]); }
            const mx = x.reduce((s, q) => s + q, 0) / x.length, my = y.reduce((s, q) => s + q, 0) / y.length; let xx = 0, yy = 0, xy = 0;
            for (let i = 0; i < x.length; i++){ xx += (x[i] - mx) ** 2; yy += (y[i] - my) ** 2; xy += (x[i] - mx) * (y[i] - my); }
            const h = (xx + yy) / 2, d2 = Math.sqrt(Math.max(0, h * h - (xx * yy - xy * xy))); return Math.sqrt(Math.max(0, h - d2) / (h + d2)); };
          const look = (c, t, tag) => PM.film.inView(c, () => { const d = a.ch.draw(W.pose('nana', t), { base: W.base, t });
            for (const m of d.svg.matchAll(/<path d="([^"]+)" fill="#e8f4f8"/g)){ lenses++; const k = aspect(m[1]); if (k < .4) bad.push([tag, +t.toFixed(2), +k.toFixed(2)]); } });
          for (let t = 15.6; t <= 16.6; t += .05){ let n = null; for (const [s, c] of C.cfg.edits.cut) if (t >= s - 1e-9) n = c; look(C.cams[n].at(t), t, n); }
          for (let yaw = 0; yaw < 360; yaw += 10) for (const pitch of [10, 25, 38]) look({ yaw, pitch, c: [0, 0, 0], e: 10 }, 16.1, `${yaw}/${pitch}`);
          return { bad, lenses }; }""")
    assert r["lenses"] > 30, f"only {r['lenses']} lenses drawn: the test proves nothing"
    assert r["bad"] == [], r["bad"][:8]


SWING_JS = """([name, t0, t1]) => { const C = window.__COMPILED, cam = C.cams[name]; let deg = 0, at = t0;
  const V = c => camBasis(c.yaw, Math.max(.5, Math.min(89.5, c.pitch))).V;
  for (let t = t0 + .05; t + .1 <= t1 - .05 + 1e-9; t += .05){ const a = V(cam.at(t)), b = V(cam.at(t + .1));
    const d = Math.acos(Math.max(-1, Math.min(1, a[0]*b[0] + a[1]*b[1] + a[2]*b[2]))) * 180 / Math.PI / .1; if (d > deg){ deg = d; at = t; } }
  return [deg, at]; }"""


@pytest.mark.parametrize("f", ["tea-time", "park-day", "street-corner"])
def test_no_camera_swings_inside_a_shot(cat, f):
    """(P52) tea 22.7-22.8 s (7a69f744, the lead's review): inside the "Ahh. Perfect." shot the over-the-shoulder camera
    jumped 36 degrees in 0.05 s (its blocked-view fallback steps the yaw), so the door and the bubble swapped sides mid-line:
    a cut nobody counted. The good moving shots of the bundled films turn at most about 50 degrees a second. In every
    shot of the cut the camera turns at most 60 degrees a second (over each 0.1 s), and at most 25 while a line is spoken.
    Park's tracking camera of Nana turning round (89 degrees a second at 2.75 s) is still made by the edit, so the test
    also checks there is something to catch."""
    film = fm.Film(ROOT / "films" / f"{f}.yaml")
    spec, probs, ex, steps = fm.check_film(film, cat=cat, measure=False)
    lines = [(s["start"], s["end"]) for s in steps if s["do"] == "say"]
    html = fm.page_html("sw", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        if f == "park-day":                  # a camera the edit makes that does swing (park's tracking shot of Nana turning round)
            assert p.pg.evaluate("() => !!window.__COMPILED.cams.auto_tracking_nana__1_0_high"), "park's swinging camera is no longer made: re-pin the test"
            assert p.pg.evaluate(SWING_JS, ["auto_tracking_nana__1_0_high", 2.4, 6.11])[0] > 60, "park's camera no longer swings: the test proves nothing"
        bad = []
        for s in ex["cut"]:
            deg, at = p.pg.evaluate(SWING_JS, [s["camera"], s["t0"], s["t1"]])
            if deg > 60:
                bad.append((s["t0"], s["camera"], round(deg), round(at, 2)))
            for a, b in lines:
                lo, hi = max(a, s["t0"]), min(b, s["t1"])
                if hi - lo > .3:
                    d2, at2 = p.pg.evaluate(SWING_JS, [s["camera"], lo, hi])
                    if d2 > 25:
                        bad.append((s["t0"], s["camera"], "line", round(d2), round(at2, 2)))
    assert bad == [], bad


@pytest.mark.parametrize("f", ["tea-time", "park-day"])
def test_the_face_measures_sit_on_the_drawn_head(cat, f):
    """(P44) the face points every face measure uses (hidden face on the frame, face size, a face in frame, a face behind
    someone) started from the body's pose point at .87 of the height, while the kind draws the head at its own anchor: at
    tea 17.31 s (12308966) Nana walked with the mug and her drawn head was 3.5 units, about a head's radius, ahead of them.
    Every 0.25 s of the film, for every person, the face points are centred on the drawn head (within 0.3)."""
    film = fm.Film(ROOT / "films" / f"{f}.yaml")
    spec, probs, ex, _ = fm.check_film(film, cat=cat, measure=False)
    html = fm.page_html("hd", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        r = p.pg.evaluate("""(dur) => { const W = window.__COMPILED.world, bad = []; let n = 0, worst = 0;
          for (let t = 0; t <= dur; t += .25) for (const id of Object.keys(W.actors)){ if (!PM.film.HAS_FACE.includes(W.actors[id].ch.kind)) continue;
            const q = W.pose(id, t); if (q.off) continue; const an = W.actors[id].ch.anchors(q, { base: W.base }), fp = PM.film.facePoints(W, id, t)[0];
            const d = Math.hypot(fp[0] - an.head[0], fp[1] - an.head[1], fp[2] - an.head[2]); n++; worst = Math.max(worst, d);
            if (d > .3) bad.push([+t.toFixed(2), id, +d.toFixed(2)]); }
          return { bad, n, worst }; }""", film.duration)
    assert r["n"] > 50, r["n"]
    assert r["bad"] == [], (r["worst"], r["bad"][:8])


def test_a_camera_eases_round_a_blocker(cat):
    """(P52 follow-up) tea 22.8 s (7a69f744): the over-the-shoulder camera from the cat to Nana stepped its yaw whenever the
    cat walking behind blocked the view: 36 degrees in 0.05 s, 560 degrees a second, so the edit had to turn it down.
    `film.avoid` now slew-limits the turn it adds (40 degrees a second, both ways, so it starts turning before the blocker
    comes): that camera now turns at most 60 degrees a second over the line, so the edit can use it."""
    film = fm.Film(ROOT / "films" / "tea-time.yaml")
    spec, probs, ex, _ = fm.check_film(film, cat=cat, measure=False)
    html = fm.page_html("av", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        assert p.pg.evaluate("() => !!window.__COMPILED.cams.auto_over_shoulder_cat_nana__1_0"), "the camera that stepped is no longer made: re-pin the test"
        deg, at = p.pg.evaluate(SWING_JS, ["auto_over_shoulder_cat_nana__1_0", 22.44, 25.74])
    assert deg <= 60, (round(deg), round(at, 2))


def test_a_shot_of_one_person_takes_the_camera_that_shows_the_face_best(cat):
    """(P64) tea 9.7-14.2 s (507aa2a, the lead's still check): Nana at the counter was filmed from a high medium opened up to
    take in the cat (her face 8% of the frame, turning away by the end) because it was the first camera in the idiom's list
    to pass every rule; the eye-level front view (in_139, face 15% and facing us), the best shot of the signed render, came
    later in the list. Of the idiom's own cameras that pass, a shot of one person doing something takes the one showing the
    face best (face share x face size at the shot's start, middle and end). The tea shot's pick shows her face at least
    0.9 as well as in_139 does."""
    film = fm.Film(ROOT / "films" / "tea-time.yaml")
    spec, probs, ex, _ = fm.check_film(film, cat=cat, measure=False)
    shot = next(s for s in ex["cut"] if s["idiom"] == "arrived" and s["t0"] < 10 < s["t1"])
    html = fm.page_html("fb", fm.plugin_files(film.plugins), film.library, spec, True)
    js = """([n, ts]) => { const C = window.__COMPILED, W = C.world, c = C.cams[n]; if (!c) return null;
      return ts.reduce((a, t) => a + Math.max(0, PM.film.faceShare(W, 'nana', t, c.at(t))) * PM.film.faceSize(W, c.at(t), 'nana', t), 0) / ts.length; }"""
    ts = [shot["t0"] + .05, (shot["t0"] + shot["t1"]) / 2, shot["t1"] - .05]
    with fm.Page(html) as p:
        ref = p.pg.evaluate(js, ["auto_eye_level_nana_in_139", ts])
        got = p.pg.evaluate(js, [shot["camera"], ts])
    assert ref, "the eye-level front camera is no longer made for this shot: re-pin the test"
    assert got >= .9 * ref, (shot["camera"], round(got, 4), "in_139", round(ref, 4))


SHOTS_ORDER = """title: Leo waves while Nana walks in
set: park
cast:
  leo: {from: leo, at: pond.edge_l}
  nana: {from: nana-rose}
  pip: {from: pip, at: tree1.top}
action:
  - {who: nana, do: enter, from: right, to: bench.front}
  - {who: pip, do: fly, to: rock.top, at: 4.5}
  - {who: leo, do: wave, to: pip, at: 8.5}
cameras:
  wide: {preset: master}
edits:
  cut: {auto: true, seed: 1}
"""


def test_every_action_gets_its_shot_in_time_order(tmp_path, cat):
    """(E11) park-day: Nana's long walk asked for its later shots (the second half of the walk, the arrival) before the
    beats that started in between were cut, so Pip flying in and Leo pointing were dropped as "too soon" and never got a
    shot. Every beat's shot request is cut in time order: Pip's flight and Leo's wave each have a shot of their own,
    and the shots run forward in time."""
    _, _, probs, ex, steps = _film_page(tmp_path, cat, SHOTS_ORDER)
    assert probs == [], probs
    shots = ex["cut"]
    nana_walk = next(s for s in steps if s["who"] == "nana" and s["do"] == "enter")
    assert nana_walk["end"] - nana_walk["start"] > 6.5, "the walk is too short to ask for shots ahead of its start: the test proves nothing"
    beats = [s.get("beat") or "" for s in shots]
    assert any("(pip fly)" in b for b in beats), [(s["t0"], s["beat"]) for s in shots]
    assert any("(leo wave)" in b for b in beats), [(s["t0"], s["beat"]) for s in shots]
    assert all(a["t0"] < b["t0"] for a, b in zip(shots, shots[1:])), [(s["t0"], s["beat"]) for s in shots]


ACTION_SHOWN = """title: Leo points at the bird
set: park
cast:
  leo: {from: leo, at: pond.edge_l}
  pip: {from: pip, at: tree1.top}
action:
  - {who: pip, do: fly, to: rock.top, at: .5}
  - {who: leo, do: point, at: pip, after: prev, dur: 2.5}
  - {who: leo, do: wave, to: pip}
  - {who: pip, do: nod, after: prev}
cameras:
  wide: {preset: master}
  near: {preset: medium, who: leo, distance: 14}
edits:
  cut: {auto: true, seed: 1}
"""
ACTS = {"point": "point", "wave": "wave", "nod": "nod", "jump": "jump"}


def _action_misses(p, steps, shots, clip="cut"):
    """Every moment of an action (point, wave, nod, jump while its pose plays; fly throughout) where the doer or the one
    it is aimed at is not wholly in the frame: [(t, camera, who)]."""
    bad = []
    for t, s in _cut_times(shots):
        for st in steps:
            if st["do"] not in (*ACTS, "fly") or not (st["start"] <= t <= st["end"]):
                continue
            fr = p.pg.evaluate(FRAME_JS, [clip, t])
            a = fr["actors"].get(st["who"])
            if a is None or (st["do"] in ACTS and (a[ACTS[st["do"]]] < .3 if st["do"] != "jump" else a["jump"] < .05 * a["H"])):
                continue                                                   # the gesture is not playing at this moment
            for who in [st["who"], st.get("target")]:
                if who and who in fr["actors"] and not _in_frame(fr["actors"][who]["rect"], fr["vb"]):
                    bad.append((t, fr["camera"], f"{who} out of frame during {st['who']} {st['do']}"))
    return bad


def _targets(steps, spec):
    acts = [a for a in spec["action"]]
    for st in steps:                                                      # the step's own `to:` or `at:` (a place), when it is an actor
        raw = acts[st["i"]] if isinstance(st.get("i"), int) and st["i"] < len(acts) else {}
        tg = raw.get("to") if isinstance(raw.get("to"), str) else raw.get("at") if isinstance(raw.get("at"), str) else None
        st["target"] = tg.split(".")[0] if tg and tg.split(".")[0] in spec["cast"] and tg.split(".")[0] != st["who"] else None
    return steps


def test_an_action_is_filmed_with_its_doer_and_its_target(tmp_path, cat):
    """(P22) park-day 12-21 s: Leo pointed at Pip and waved to him, Pip nodded and flew off, and the cut showed Leo alone
    (side on, arms down) or Nana: the action happened out of shot. During an action (point, wave, nod, jump, fly) every
    shot shows whoever does it and whoever it is aimed at, wholly in the frame, at every moment the gesture plays. The
    film offers its own medium shot of Leo, which leaves Pip out (checked first)."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, ACTION_SHOWN)
    assert probs == [], probs
    steps = _targets(steps, spec)
    html = fm.page_html("a", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        pt = next(s for s in steps if s["do"] == "point")
        fr = p.pg.evaluate(FRAME_JS, ["cam:near", (pt["start"] + pt["end"]) / 2])
        assert not _in_frame(fr["actors"]["pip"]["rect"], fr["vb"]), "the film's own close camera shows Pip: the test proves nothing"
        bad = _action_misses(p, steps, ex["cut"])
    assert bad == [], bad[:8]


def _split(fr, pair):
    """A prop nearer the camera than the farther of the two, standing between them across most of their height."""
    A, vb = fr["actors"], fr["vb"]
    if not all(i in A for i in pair):
        return None
    (la, L), (rb_, R) = sorted(((i, A[i]["rect"]) for i in pair), key=lambda x: x[1][0] + x[1][2])
    gx0, gx1, by0, by1 = L[2], R[0], min(L[1], R[1]), max(L[3], R[3])
    if gx1 - gx0 < vb[2] * .01:
        return None
    far = min(A[i]["depth"] for i in pair)
    for pr in fr["props"]:
        r = pr["rect"]
        if pr["depth"] > far + 2 and min(r[2], gx1) - max(r[0], gx0) > vb[2] * .01 and (min(r[3], by1) - max(r[1], by0)) / (by1 - by0) > .6:
            return pr["id"]
    return None


SPLIT = """title: Nana on the bench, Leo by the pond
set: park
cast:
  nana: {from: nana-rose, at: bench.front}
  leo: {from: leo, at: [185, 118], h: 180}
action:
  - {who: nana, do: sit, on: bench.seat}
  - {who: nana, do: say, text: "Come and sit with me.", to: leo, at: 3.5}
  - {who: leo, do: say, text: "In a minute, Nana!", to: nana}
cameras:
  wide: {preset: master, yaw: 300}
  two: {preset: two_shot, who: [nana, leo], yaw: 13}
edits:
  cut: {auto: true, seed: 1}
"""


def test_a_near_prop_never_splits_a_two_shot(tmp_path, cat):
    """(P24) park-day 14-16.6 s: a tree in front, trunk and canopy, stood between Nana and Leo and cut the two-shot in
    two. No shot of two people has a prop nearer the camera than the farther of them standing between them across most
    of their height. The film offers its own two-shot with the tree between them (checked first)."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, SPLIT)
    assert probs == [], probs
    html = fm.page_html("t", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        first = next(s for s in steps if s["do"] == "say")
        assert _split(p.pg.evaluate(FRAME_JS, ["cam:two", first["start"] + .5]), ("nana", "leo")), "the film's own two-shot is not split by the tree: the test proves nothing"
        bad = [(t, s["camera"], x) for t, s in _cut_times(ex["cut"]) if " + " in (s["subject"] or "")
               for x in [_split(p.pg.evaluate(FRAME_JS, ["cut", t]), tuple(s["subject"].split(" + ")))] if x]
    assert bad == [], bad[:6]


def _back_fills(fr, share=.1):
    """People with their back to us (head over 110 degrees from the camera) whose body takes up more than `share` of the frame."""
    A, vb, out = fr["actors"], fr["vb"], []
    for i, a in A.items():
        if not a["person"] or a["fade"] < .5 or a["facing"] <= 110:
            continue
        r = a["rect"]
        w = max(0, min(r[2], vb[0] + vb[2]) - max(r[0], vb[0]))
        h = max(0, min(r[3], vb[1] + vb[3]) - max(r[1], vb[1]))
        if w * h / (vb[2] * vb[3]) > share:
            out.append((i, round(w * h / (vb[2] * vb[3]), 2)))
    return out


BACK = """title: Nana in front of Leo
set: park
cast:
  leo: {from: leo, at: [150, 175], h: 90}
  nana: {from: nana-rose, at: [139, 189], h: 270}
action:
  - {who: leo, do: wave, at: 3}
  - {who: leo, do: nod, at: 6.5}
cameras:
  wide: {preset: master}
  past: {preset: medium, who: leo, yaw: 90, turn: 0, pitch: 8, distance: 50}
edits:
  cut: {auto: true, seed: 1}
"""


def test_nobody_s_back_fills_the_frame(tmp_path, cat):
    """(P25) park-day 2.4-6.8 s: the shot of Leo held Nana's back, a third of the frame, for over 4 s, while nobody faced
    us; the back-of-the-head rule looks only at the subject and the speaker. No shot holds a person with their back to
    us taking up more than a tenth of the frame for two of its three moments (start, middle, end). The film offers its
    own camera on Leo over Nana's back (checked first)."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, BACK)
    assert probs == [], probs
    html = fm.page_html("n", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        assert [b for b in _back_fills(p.pg.evaluate(FRAME_JS, ["cam:past", 4])) if b[0] == "nana"], "the film's own camera does not hold Nana's back: the test proves nothing"
        bad = []
        for s in ex["cut"]:
            if s["idiom"] == "establish":
                continue
            seen = [b for t in (s["t0"] + .05, (s["t0"] + s["t1"]) / 2, s["t1"] - .05) for b in _back_fills(p.pg.evaluate(FRAME_JS, ["cut", t]))]
            for who in {b[0] for b in seen}:
                if sum(b[0] == who for b in seen) >= 2:
                    bad.append((s["t0"], s["camera"], who, max(b[1] for b in seen if b[0] == who)))
    assert bad == [], bad


def _on_water(fr):
    """Standing people whose feet are inside a pond's outline on screen, or beyond it within a fifth of their height."""
    out = []
    for i, a in fr["actors"].items():
        if a["sit"] > .05 or a["alt"] > 1 or a["fade"] < .5:
            continue
        x, y = a["feet"][:2]
        vb = fr["vb"]
        if not (vb[0] < x < vb[0] + vb[2] and vb[1] < y < vb[1] + vb[3]):
            continue
        h = abs(a["feet"][1] - a["head"][1])
        for g in fr["ponds"]:
            o = g["oval"]
            inside, d = False, 1e9
            for k in range(len(o)):
                (ax, ay), (bx, by) = o[k][:2], o[(k + 1) % len(o)][:2]
                L2 = (bx - ax) ** 2 + (by - ay) ** 2 or 1e-9
                u = min(1, max(0, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / L2))
                d = min(d, math.hypot(ax + u * (bx - ax) - x, ay + u * (by - ay) - y))
                if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
                    inside = not inside
            cy = sum(q[1] for q in o) / len(o)
            if inside or (d < .2 * h and y < cy):                         # beyond the water (in front of it with the legs hidden: the engine only)
                out.append((i, g["id"]))
    return out


WATER = """title: Leo across the pond
set: park
cast:
  leo: {from: leo, at: pond.edge_r, h: 90}
action:
  - {who: leo, do: wave, at: 3}
  - {who: leo, do: nod, at: 6.5}
cameras:
  wide: {preset: master}
  across: {preset: medium, who: leo, yaw: 90, turn: 0, pitch: 12, distance: 40}
edits:
  cut: {auto: true, seed: 1}
"""


def test_nobody_reads_as_standing_in_the_pond(tmp_path, cat):
    """(S20) park-day 12 s: Nana walked behind the bench with the pond's ring round her, and Leo stood on its far stones:
    both read as standing in the pond, whatever the gap on the ground, because the pond is drawn flat with the ground and
    nothing covers its far side. No shot shows a standing person's feet inside, or within a fifth of their height of,
    a pond's outline on screen. Leo stands on the grass past the pond (pond.edge_r, clear of it on the ground) and the
    film offers its own low camera across the water, where his feet sit on the far stones (checked first)."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, WATER)
    assert probs == [], probs
    html = fm.page_html("w", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        assert ("leo", "pond") in _on_water(p.pg.evaluate(FRAME_JS, ["cam:across", 4])), "the film's own camera does not put Leo's feet on the pond: the test proves nothing"
        bad = [(t, s["camera"], x) for t, s in _cut_times(ex["cut"]) for x in _on_water(p.pg.evaluate(FRAME_JS, ["cut", t]))]
    assert bad == [], bad[:6]


def test_someone_standing_in_the_pond_is_judged_on_a_pinned_shot(tmp_path, cat):
    """(S20) mutation 37 was MISSED at 1563497: the film's own low camera across the water, where Leo's feet sit on the far
    stones, is turned down by a newer rule as well (the fence touching his head), so switching the pond rule off changed
    no cut. Pinned over the wave, the camera is judged by every rule: at the shot's moments where the frame puts his
    feet on the pond's outline (measured), the pinned shot's faults say so."""
    film, spec, steps, sh = _pinned_shot(tmp_path, cat, WATER, "{at: 3, camera: across, dur: 2.5}")
    assert sh["camera"] == "across", sh
    html = fm.page_html("wp", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        seen = [round(t, 2) for t in (sh["t0"] + .05, (sh["t0"] + sh["t1"]) / 2, sh["t1"] - .05)
                if ("leo", "pond") in _on_water(p.pg.evaluate(FRAME_JS, ["cut", round(t, 3)]))]
    assert seen, "the pinned camera never puts Leo's feet on the pond: the test proves nothing"
    assert any(re.search(r"\bleo looks as if standing in pond", f) for f in sh["faults"]), \
        f"the frame puts Leo's feet on the pond at {seen}, but the pinned shot's faults do not say so: {sh['faults']}"


def test_park_day_point_plays_with_the_line_and_is_in_shot(cat):
    """(P22) park-day: "Look, Nana! A bird!" is said while Leo points at Pip: his point pose is on in the middle of the
    line, his pointing hand is out in front of him, nearer Pip than his shoulder is; and every action of the film is in
    shot with its doer and its target."""
    film = fm.Film(ROOT / "films" / "park-day.yaml")
    spec, probs, ex, steps = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    steps = _targets(steps, spec)
    line = next(s for s in steps if s["do"] == "say" and s["who"] == "leo")
    t = (line["start"] + line["end"]) / 2
    html = fm.page_html("k", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        r = p.pg.evaluate("""(t) => { const W = window.__COMPILED.world, q = W.pose('leo', t), an = W.actors.leo.ch.anchors(q, { base: W.base }), pip = W.pos('pip', t, .5);
          const d = a => Math.hypot(a[0] - pip[0], a[1] - pip[1]);
          return { point: q.point || 0, hand: d(an.hand_r), shoulder: d(an.chest), reach: Math.hypot(an.hand_r[0] - an.chest[0], an.hand_r[1] - an.chest[1]), H: W.actors.leo.H }; }""", t)
        bad = _action_misses(p, steps, ex["cut"])
    assert r["point"] > .9, f"leo is not pointing during his line: {r}"
    assert r["hand"] < r["shoulder"] - .2 * r["H"] and r["reach"] > .25 * r["H"], f"the pointing hand is not out toward pip: {r}"
    assert bad == [], bad[:8]


def _top_at(corners, x):
    """The top of a box's outline on screen at x (screen y grows downward): the highest crossing of x by any segment
    between two of its 8 projected corners (the hull's upper edge there), or None."""
    ys = [ay + (x - ax) / (bx - ax) * (by - ay) for i, (ax, ay) in enumerate(corners) for (bx, by) in corners[i + 1:]
          if ax != bx and (ax - x) * (bx - x) <= 0]
    return min(ys) if ys else None


def _feet_touch(fr):
    """Standing people whose feet touch an outline on screen: within a tenth of their height of a pond's outline, or within
    0.06 of their height of the top edge of a solid prop nearer the camera than they are, or, behind a part's drawn
    outline (a roof), hidden up to 0.15 of it below that edge (only the shoes hidden: Bo on the house's roof line,
    demo-chars 1.2 s, P66; a table's box is open under its top). The top edge is the drawn
    outline's (a part's `outline` points: a gable roof, not its box) and
    is the outline's own top at the feet (a long fence's, not its far end's: P59, Nana's shoes along the fence top, park
    2.4-5.4 s on 954ee37), and "nearer" is judged at the prop's point nearest them on the ground (stricter than the edit,
    which judges its middle: no film has needed more, mutation 56b MISSED at 04a431b)."""
    out, vb = [], fr["vb"]
    for i, a in fr["actors"].items():
        if a["sit"] > .05 or a["alt"] > 1 or a["fade"] < .5:
            continue
        x, y = a["feet"][:2]
        if not (vb[0] < x < vb[0] + vb[2] and vb[1] < y < vb[1] + vb[3]):
            continue
        h = abs(a["feet"][1] - a["head"][1])
        for g in fr["ponds"]:
            o = g["oval"]
            d = 1e9
            for k in range(len(o)):
                (ax, ay), (bx, by) = o[k][:2], o[(k + 1) % len(o)][:2]
                L2 = (bx - ax) ** 2 + (by - ay) ** 2 or 1e-9
                u = min(1, max(0, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / L2))
                d = min(d, math.hypot(ax + u * (bx - ax) - x, ay + u * (by - ay) - y))
            if d < .1 * h:
                out.append((i, g["id"]))
        for pr in fr["props"]:
            r, (lo, hi), V, m = pr["rect"], pr["box"], fr["V"], a["mid"]
            if hi[2] - lo[2] < 1.5:
                continue
            near = [min(max(m[0], lo[0]), hi[0]), min(max(m[1], lo[1]), hi[1]), (lo[2] + hi[2]) / 2]
            top = _top_at(pr["corners"], x)
            if sum(v * n for v, n in zip(V, near)) > sum(v * n for v, n in zip(V, m)) and r[0] < x < r[2] and top is not None and -.06 * h < y - top < (.15 if pr.get("outlined") else .06) * h:
                out.append((i, pr["id"]))
    return out



def test_demo_chars_nobody_reads_as_standing_on_the_house_roof(cat):
    """(P66) demo-chars 1.2 s (rounds 1 and 2): in the measured cut's opening wide (auto_master_210) Bo, behind the
    house, had his shoes hidden 2.5 units (0.075 of his drawn height) under the gable's slope on screen: he read as
    standing on the roof. The feet rule judged the roof's box (its top far above the slope) and only a band of 0.06 of
    the height either side. Every 0.25 s of every shot of the measured cut, the opening too: no standing person's feet
    on, or hidden just under, the drawn top edge of a nearer prop. The fault's own camera shows it (the test can see it)."""
    film = fm.Film(ROOT / "films" / "demo-chars.yaml")
    spec, probs, ex, steps = fm.check_film(film, cat=cat)
    assert probs == [], probs
    html = fm.page_html("r", fm.plugin_files(film.plugins), film.library, spec, True)
    times = [(round(s["t0"] + .1 + .25 * k, 2), s) for s in ex["cut"] for k in range(int((s["t1"] - s["t0"] - .2) / .25) + 1)]
    with fm.Page(html) as p:
        assert ("bo", "house") in _feet_touch(p.pg.evaluate(FRAME_JS, ["cam:auto_master_210", 1.2])), "the fault's camera does not show Bo on the roof: the test proves nothing"
        bad = [(t, s["camera"], x) for t, s in times for x in _feet_touch(p.pg.evaluate(FRAME_JS, ["cut", t]))]
    assert bad == [], bad[:6]


TOUCH = """title: Leo by the rock and the pond
set: park
cast:
  leo: {from: leo, at: PLACE, h: FACE}
action:
  - {who: leo, do: wave, at: 3}
  - {who: leo, do: nod, at: 6.5}
cameras:
  wide: {preset: master}
  edge: {preset: medium, who: leo, yaw: YAW, turn: 0, pitch: PITCH, distance: 50}
edits:
  cut: {auto: true, seed: 1}
"""


@pytest.mark.parametrize("place,face,yaw,pitch,prop", [("[118, 194]", 270, 270, 35, "rock"), ("[145, 147]", 90, 90, 8, "pond"),
                                                      ("[150, -4]", 90, 140, 35, "fence")], ids=["rock-top", "pond-near-rim", "fence-near-top"])
def test_feet_never_touch_an_outline_on_screen(tmp_path, cat, place, face, yaw, pitch, prop):
    """(S25) park-day 24-26 s: from a low camera Leo, on the grass in front of the pond, stood with his shoes on its near
    stones on screen; 14 s: his shoes sat on the bin's lid in front of him; street: Sam on the bench's back rail. No shot
    shows a standing person's feet within a tenth of their height of a pond's outline, or within 0.06 of their height of
    the top edge of a solid prop nearer the camera. The film offers its own camera where Leo's feet meet the outline
    (checked first): behind the rock, and in front of the pond; and behind the long fence, looking along it, where the
    feet sit 0.06 of Leo's height under the fence's top edge at the feet but 1.67 under its outline's top (its far end:
    P59)."""
    text = TOUCH.replace("PLACE", place).replace("FACE", str(face)).replace("YAW", str(yaw)).replace("PITCH", str(pitch))
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, text)
    assert probs == [], probs
    html = fm.page_html("g", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        assert ("leo", prop) in _feet_touch(p.pg.evaluate(FRAME_JS, ["cam:edge", 4])), "the film's own camera does not put Leo's feet on the outline: the test proves nothing"
        bad = [(t, s["camera"], x) for t, s in _cut_times(ex["cut"]) for x in _feet_touch(p.pg.evaluate(FRAME_JS, ["cut", t]))]
    assert bad == [], bad[:6]


WAVE = """title: Two waves
set: park
cast:
  nana: {from: nana-rose, at: bench.front}
  leo: {from: leo, at: [150, 175], h: 180}
action:
  - {who: nana, do: sit, on: bench.seat}
  - {who: nana, do: wave, to: leo, at: 4}
  - {who: leo, do: wave, to: nana, at: 4}
cameras:
  wide: {preset: master}
edits:
  cut: {auto: true, seed: 1}
"""


def test_a_wave_holds_the_hand_out_to_the_side_not_on_the_head(tmp_path, cat):
    """(P31) park 24 s: Nana's wave from the bench read as a hand on her head (a salute): the side swing brought the hand
    in to the head. While a wave is fully on, for a seated grown-up and a standing child, the waving hand stays at
    least 1.8 head radii from the middle of the head (it was 2.1 and 1.4) and above the chest. Round 3 (park 30 s: from a
    wide shot the hand held at the shoulder read as a hand by her face): the hand is higher than the middle of the head
    and sweeps from side to side by at least 0.55 head radii (it held still within 0.31 for Leo, and below the head:
    -0.48; the 2.2 floor of round 2 is now 1.8, as a hand raised above a child's big head comes closer to it)."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, WAVE)
    assert probs == [], probs
    html = fm.page_html("v", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        r = p.pg.evaluate("""() => { const W = window.__COMPILED.world, out = {};
          for (const id of ['nana', 'leo']){ const s = W.steps.find(s => s.who === id && s.r.do === 'wave'); let d = 1e9, up = 1e9, n = 0;
            let hi = 1e9; const lat = [];
            for (let t = s.start; t <= s.end; t += .02){ const q = W.pose(id, t); if ((q.wave || 0) < .9) continue; n++;
              const an = W.actors[id].ch.anchors(q, { base: W.base }), hr = (an.top[2] - an.head[2]) / 1.25, h = an.hand_l;
              d = Math.min(d, Math.hypot(h[0] - an.head[0], h[1] - an.head[1], h[2] - an.head[2]) / hr); up = Math.min(up, h[2] - an.chest[2]);
              hi = Math.min(hi, (h[2] - an.head[2]) / hr); lat.push(((h[0] - an.head[0]) * -Math.sin(q.h) + (h[1] - an.head[1]) * Math.cos(q.h)) / hr); }
            out[id] = { d, up, n, sit: W.pose(id, s.start + 1).sit || 0, hi, sweep: Math.max(...lat) - Math.min(...lat) }; }
          return out; }""")
    assert r["nana"]["sit"] > .9 and r["nana"]["n"] > 5 and r["leo"]["n"] > 5, r
    assert all(v["d"] >= 1.8 and v["up"] > 0 and v["hi"] >= 0 and v["sweep"] >= .55 for v in r.values()), r



HAND_FACE_JS = """([clip, t]) => { const C = window.__COMPILED, W = C.world, f = PM.film;
  const name = clip.startsWith('cam:') ? clip.slice(4) : (() => { let n = null; for (const [t0, c] of C.cfg.edits[clip]) if (t >= t0 - 1e-9) n = c; return n; })();
  const c = C.cams[name].at(t), out = [];
  return f.inView(c, vb => { for (const a of Object.keys(W.actors)){ const q = W.pose(a, t); if (q.off || !f.HAS_FACE.includes(W.actors[a].ch.kind)) continue;
      const g = (q.wave || 0) >= .9 ? 'wave' : (q.point || 0) >= .9 ? 'point' : null; if (!g) continue; const an = W.actors[a].ch.anchors(q, { base: W.base });
      const h = P(...(g === 'wave' ? (q.waveHand === 'r' ? an.hand_r : an.hand_l) : an.hand_r));
      if (!(h[0] > vb[0] && h[0] < vb[0] + vb[2] && h[1] > vb[1] && h[1] < vb[1] + vb[3])) continue;
      for (const b of Object.keys(W.actors)){ if (b === a) continue; const qb = W.pose(b, t); if (qb.off || (qb.fade != null && qb.fade < .5) || !f.HAS_FACE.includes(W.actors[b].ch.kind)) continue;
        const bn = W.actors[b].ch.anchors(qb, { base: W.base }), r = (bn.top[2] - bn.head[2]) / 1.25, hd = P(...bn.head);
        const rs = Math.max(...[[r, 0, 0], [0, r, 0], [0, 0, r]].map(d => { const e = P(bn.head[0] + d[0], bn.head[1] + d[1], bn.head[2] + d[2]); return Math.hypot(e[0] - hd[0], e[1] - hd[1]); }));
        out.push({ camera: name, who: a, face: b, d: Math.hypot(h[0] - hd[0], h[1] - hd[1]) / rs }); } }
    return out; }); }"""


def _hands_at_faces(p, steps, clip, floor=3.0):
    """Every 0.1 s of every wave and point by a person, fully on (0.9: the arm on its way up sweeps past): the gesturing hand (the one the wave went up with) on screen
    closer than `floor` of another person's head radii to the middle of their head. -> [(t, camera, who, face, d)]."""
    bad = []
    for st in steps:
        if st["do"] not in ("wave", "point"):
            continue
        t = st["start"] + .05
        while t < st["end"]:
            bad += [(round(t, 2), r["camera"], r["who"], r["face"], round(r["d"], 2)) for r in p.pg.evaluate(HAND_FACE_JS, [clip, t]) if r["d"] < floor]
            t += .1
    return bad


def test_a_wave_goes_up_with_the_hand_away_from_a_person_beside(cat):
    """(P65) demo-cams `hand` edit 13.5 s (round 1): Mira waved to Rex with her left hand, and Sam stood close on her
    left: in the wide her hand went up over his face while he spoke (2.3 of his head radii from its middle on screen).
    The wave takes the hand away from a person close on the waving side: every 0.1 s of the wave, in the author's own
    cameras, the waving hand stays at least 3 head radii from another face; and she faces Rex, whom she waves to
    (her body within 30 degrees of him while the wave is fully on)."""
    film = fm.Film(ROOT / "films" / "demo-cams.yaml")
    spec, probs, ex, steps = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    html = fm.page_html("w", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        steps = p.pg.evaluate("() => window.__COMPILED.world.steps.map(s => ({ do: s.r.do, who: s.who, start: s.start, end: s.end }))")
        bad = _hands_at_faces(p, steps, "hand")
        off = p.pg.evaluate("""() => { const W = window.__COMPILED.world, s = W.steps.find(s => s.who === 'mira' && s.r.do === 'wave'); let m = 0;
          for (let t = s.start; t <= s.end; t += .05){ const q = W.pose('mira', t); if ((q.wave || 0) < .9) continue; const r = W.pose('rex', t), a = Math.atan2(r.y - q.y, r.x - q.x) - q.h;
            m = Math.max(m, Math.abs(Math.atan2(Math.sin(a), Math.cos(a))) * 180 / Math.PI); } return m; }""")
    assert bad == [], bad[:8]
    assert off < 30, f"Mira faces {off:.0f} degrees away from Rex while she waves to him"


def test_demo_street_no_hand_is_drawn_at_a_face(cat):
    """(P65) demo-street 13.5 s (round 1): seated Sam's wave to Ada, who stood right in front of him, was filmed from an
    eye-level camera with his fist by her face (1.4 of her head radii from its middle). The edit turns down a camera
    that draws a waving or pointing hand within 3 head radii of another face: every 0.1 s of the wave, in the measured
    cut."""
    film = fm.Film(ROOT / "films" / "demo-street.yaml")
    spec, probs, ex, steps = fm.check_film(film, cat=cat)
    assert probs == [], probs
    html = fm.page_html("s", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        steps = p.pg.evaluate("() => window.__COMPILED.world.steps.map(s => ({ do: s.r.do, who: s.who, start: s.start, end: s.end }))")
        bad = _hands_at_faces(p, steps, "cut")
    assert bad == [], bad[:8]


HAND_AT_FACE = """title: Sam waves to Mira in front of him
set: park
cast:
  sam: {from: sam, at: [150, 175], h: 0}
  mira: {from: mira, at: [166, 175], h: 180}
action:
  - {who: mira, do: say, text: "There you are, Sam!", to: sam, at: 1}
  - {who: sam, do: wave, to: mira, after: prev}
  - {who: mira, do: nod, after: prev}
cameras:
  wide: {preset: master}
  behind: {preset: medium, who: sam, yaw: 135, turn: 0, pitch: 12, distance: 70}
edits:
  cut: {auto: true, seed: 1}
"""


def test_the_cut_never_draws_a_waving_hand_at_another_face(tmp_path, cat):
    """(P65) A wave to someone standing close in front: from behind the waver's shoulder his raised hand is drawn on her
    face (the film's own camera `behind`, 0.3 of her head radii from its middle; checked first). The automatic cut takes an angle that keeps the hand at least 3 of her
    head radii from the middle of her face, every 0.1 s of the wave."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, HAND_AT_FACE)
    assert probs == [], probs
    html = fm.page_html("hf", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        steps = p.pg.evaluate("() => window.__COMPILED.world.steps.map(s => ({ do: s.r.do, who: s.who, start: s.start, end: s.end }))")
        assert _hands_at_faces(p, steps, "cam:behind"), "the film's own camera does not draw the hand at her face: the test proves nothing"
        bad = _hands_at_faces(p, steps, "cut")
    assert bad == [], bad[:8]


RESTS_JS = """([clip, t]) => { const C = window.__COMPILED, W = C.world, f = PM.film;
  const name = clip.startsWith('cam:') ? clip.slice(4) : (() => { let n = null; for (const [t0, c] of C.cfg.edits[clip]) if (t >= t0 - 1e-9) n = c; return n; })();
  const c = C.cams[name].at(t), out = [];
  return f.inView(c, vb => { const V = camBasis(c.yaw, Math.max(.5, Math.min(89.5, c.pitch))).V, F = W.at(t), dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
    for (const id of Object.keys(W.actors)){ const q = W.pose(id, t); if (q.off || (q.fade != null && q.fade < .5) || !f.HAS_FACE.includes(W.actors[id].ch.kind)) continue;
      const an = W.actors[id].ch.anchors(q, { base: W.base }), r = (an.top[2] - an.head[2]) / 1.25;
      const hp = [[r, 0, 0], [-r, 0, 0], [0, r, 0], [0, -r, 0], [0, 0, r], [0, 0, -r]].map(d => P(an.head[0] + d[0], an.head[1] + d[1], an.head[2] + d[2]));
      const hb = [Math.min(...hp.map(v => v[0])), Math.min(...hp.map(v => v[1])), Math.max(...hp.map(v => v[0])), Math.max(...hp.map(v => v[1]))];
      if (hb[2] < vb[0] || hb[0] > vb[0] + vb[2] || hb[3] < vb[1] || hb[1] > vb[1] + vb[3]) continue;
      for (const inst of Object.values(W.props)){ if (inst.cutaway) continue; const b0 = inst.build(F.states[inst.id], { base: W.base, view: { yaw: YAW, pitch: PITCH }, t });
        for (const p of b0.parts || []){ if (!p.box || p.flat) continue;
          for (const b of (p.pieces && p.pieces.length ? p.pieces : [p.box])){ const mid = [0, 1, 2].map(k => (b[0][k] + b[1][k]) / 2); if (b[0][2] - W.base < 2 || dot(V, mid) >= dot(V, an.head)) continue;
            const pts = []; for (const x of [0, 1]) for (const y of [0, 1]) for (const z of [0, 1]) pts.push(P(b[x][0], b[y][1], b[z][2]));
            const x0 = Math.min(...pts.map(v => v[0])), x1 = Math.max(...pts.map(v => v[0])), bot = Math.max(...pts.map(v => v[1]));
            const ov = (Math.min(x1, hb[2]) - Math.max(x0, hb[0])) / (hb[2] - hb[0]), gap = (bot - hb[1]) / (hb[3] - hb[1]);
            if (x1 - x0 >= .6 * (hb[2] - hb[0]) && x1 - x0 <= 2.5 * (hb[2] - hb[0]) && ov >= .3 && Math.abs(gap) < .25) out.push([name, id, inst.id, +gap.toFixed(2)]); } } } }
    return out; }); }"""


def test_nothing_raised_is_drawn_resting_on_a_head_in_demo_cams(cat):
    """(P67) demo-cams 7.5 s (round 1): in the pinned over-the-shoulder (sam_ots, turn 30) the swing's red seat sat right
    on Mira's head (its bottom 0.02 of her head's drawn height from its top), and the fence's rail on Sam's. A raised
    piece behind a head (2 or more off the ground) whose bottom edge on screen is within 0.25 of the head's height of
    its top, across 0.3 of its width, reads as resting on it. (i) The rule sees it: the same film with the old pin
    (turn 30) carries the objection "swing drawn resting on mira's head" (a piece 0.6 to 2.5 head widths wide: a post, the
    fence's long rail and a shop's front are left to the other rules; judging them left street-corner one cut for every
    seed); (ii) demo-cams itself (turn 36): every 0.25 s
    of the automatic cut, the pin too, nothing rests on a head. (The fence's pickets still touch Sam's head in the pin, as
    in round 1: open in docs/gaps.md P67; from turn 40 to 45 the seat sat behind Sam's head, from 46 his face was lost.)"""
    film = fm.Film(ROOT / "films" / "demo-cams.yaml")
    old = (ROOT / "films" / "demo-cams.yaml").read_text().replace("side: 1, turn: 36, pitch: 18,", "side: 1, turn: 30,")   # round 1's pin (pitch 12)
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "demo-cams.yaml"
        f.write_text(old)
        _, probs0, ex0, _ = fm.check_film(fm.Film(f), cat=cat, measure=False)
    assert probs0 == [], probs0
    pin = next(s for s in ex0["cut"] if s.get("pinned"))
    assert any("swing drawn resting on mira's head" in x for x in pin.get("faults") or []), pin
    spec, probs, ex, steps = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    html = fm.page_html("rh", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        bad = [(clip, t, x) for clip in ("cut",) for t in [round(.1 + .25 * k, 2) for k in range(int(film.duration / .25))]
               for x in p.pg.evaluate(RESTS_JS, [clip, t])]
    assert bad == [], bad[:8]

JUMP = """title: Leo jumps by the pond
set: park
cast:
  leo: {from: leo, at: [145, 147], h: 90}   # 8.4 past the stones, as pond.edge_l was
action:
  - {who: leo, do: jump, at: 3, height: 9, dur: 1}
  - {who: leo, do: nod, at: 5}
  - {who: leo, do: jump, at: 7, height: 9, dur: 1}
cameras:
  wide: {preset: master}
  above: {preset: low, who: leo, yaw: 90, turn: 0, pitch: 35, distance: 45}
edits:
  cut: {auto: true, seed: 1}
"""


def _peak_faults(p, steps, shots, clip="cut"):
    """At each action's start, peak and end inside the cut (a jump's top, a gesture at full stretch), the screen
    tangencies the frame tests read: feet on or by a pond's outline, feet on a prop's top edge."""
    bad = []
    for st in steps:
        if st["do"] not in (*ACTS, "fly"):
            continue
        for t in (st["start"] + .1, (st["start"] + st["end"]) / 2, st["end"] - .1):
            s = next((s for s in shots if s["t0"] <= t < s["t1"]), None)
            if not s or s["idiom"] == "establish":
                continue
            fr = p.pg.evaluate(FRAME_JS, [clip, round(t, 3)])
            bad += [(round(t, 2), fr["camera"], x) for x in _on_water(fr) + _feet_touch(fr)]
    return bad


def test_an_action_is_judged_at_its_peak_not_only_at_the_shot_s_ends(tmp_path, cat):
    """(P30) park 22.7 s: Leo's jump, from high above, was drawn inside the pond's rim; the edit judged the shot only
    at its start, middle and end, and the jump fell between them. Leo stands on the grass by the pond and jumps twice;
    the film offers its own high camera, which is clean while he stands and puts his feet over the water at the top
    of each jump (checked first). At every action's start, peak and end, no shot of the cut shows feet on the water's
    outline or on a prop's top edge."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, JUMP)
    assert probs == [], probs
    html = fm.page_html("j", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        j = next(s for s in steps if s["do"] == "jump")
        mid = (j["start"] + j["end"]) / 2
        assert ("leo", "pond") in _on_water(p.pg.evaluate(FRAME_JS, ["cam:above", mid])) + _feet_touch(p.pg.evaluate(FRAME_JS, ["cam:above", mid])), "the film's own camera does not put the jump over the pond: the test proves nothing"
        assert not _on_water(p.pg.evaluate(FRAME_JS, ["cam:above", j["start"] - .5])) and not _feet_touch(p.pg.evaluate(FRAME_JS, ["cam:above", j["start"] - .5])), "the film's own camera is bad while he stands: other rules turn it down"
        bad = _peak_faults(p, steps, ex["cut"])
    assert bad == [], (bad[:6], [(s["t0"], s["camera"]) for s in ex["cut"]])


def test_an_action_judged_at_its_peak_on_a_pinned_shot(tmp_path, cat):
    """(P30) mutation 40 was MISSED at 1563497: feet touching an outline are now judged every 0.125 s of a shot (P54), and
    the film's own high camera is turned down by that rule too, so dropping the actions' own moments changed no cut. The
    feet-on-the-water rule still looks only at the shot's three moments and each action's start, peak and end. The high
    camera is pinned from 1.9 s to 3.9 s: its three moments (1.95, 2.9, 3.85 s) show Leo's feet clear of the water and
    the jump's peak (3.5 s) puts them on it (both measured on the frame); the pinned shot's faults name him standing in
    the pond."""
    film, spec, steps, sh = _pinned_shot(tmp_path, cat, JUMP, "{at: 1.9, camera: above, dur: 2}")
    assert sh["camera"] == "above", sh
    j = next(s for s in steps if s["do"] == "jump")
    peak = (j["start"] + j["end"]) / 2
    ts = [sh["t0"] + .05, (sh["t0"] + sh["t1"]) / 2, sh["t1"] - .05]
    assert sh["t0"] < peak < sh["t1"], (sh, peak)
    html = fm.page_html("jp", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        at_ts = [(round(t, 2), _on_water(p.pg.evaluate(FRAME_JS, ["cut", round(t, 3)]))) for t in ts]
        at_peak = _on_water(p.pg.evaluate(FRAME_JS, ["cut", peak]))
    assert all(not w for _, w in at_ts), f"the pinned shot's own moments already show the feet on the water: {at_ts}"
    assert ("leo", "pond") in at_peak, "the jump's peak does not put his feet on the water: the test proves nothing"
    assert any(re.search(r"\bleo looks as if standing in pond", f) for f in sh["faults"]), \
        f"the jump's peak ({peak:.2f} s) puts Leo's feet on the pond, but the pinned shot's faults do not say so: {sh['faults']}"


def test_pond_places_are_a_body_width_off_the_stones(tmp_path, cat):
    """(P30) park 22.7 s: Leo at pond.edge_l stood 8.4 past the stones, less than his own body width (9.2), so any jump or
    low angle drew him on the rim. Every named place round the pond (front, edge_l, edge_r) is at least one body width
    (the widest of a child and a grown-up, from their own drawings) past the stones: 3.6 past the water."""
    text = "title: P\nset: park\ncast:\n  leo: {from: leo}\n  nana: {from: nana-rose}\naction:\n  - {who: leo, do: wave, at: 1}\ncameras:\n  wide: {preset: master}\nedits:\n  cut: {auto: true, seed: 1}\n"
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, text)
    html = fm.page_html("w", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        r = p.pg.evaluate("""() => { const W = window.__COMPILED.world, f = PM.film, pond = W.props.pond, a = pond.params.length / 2 + 3.6, b = pond.params.width / 2 + 3.6;
          const body = Math.max(...['leo', 'nana'].map(id => 2 * f.extent(W, id).W));
          return { body, gaps: ['front', 'edge_l', 'edge_r'].map(k => { const q = W.point('pond.' + k, 0), dx = Math.abs(q[0] - pond.at[0]) - a, dy = Math.abs(q[1] - pond.at[1]) - b;
            return [k, +Math.max(dx, dy).toFixed(2)]; }) }; }""")
    assert all(g >= r["body"] for _, g in r["gaps"]), r


DRAWN_JS = """([clip, t]) => { const C = window.__COMPILED, W = C.world, f = PM.film;
  const name = clip.startsWith('cam:') ? clip.slice(4) : (() => { let n = null; for (const [t0, c] of C.cfg.edits[clip]) if (t >= t0 - 1e-9) n = c; return n; })();
  const c = C.cams[name].at(t), F = W.at(t);
  return f.inView(c, vb => { const out = { camera: name, vb, actors: {}, tops: [], flies: W.steps.filter(s => s.r.do === 'fly').map(s => [s.who, s.start, s.end, (s.plan || {}).p0, (s.plan || {}).p1]) };
    for (const id of Object.keys(W.actors)){ const q = W.pose(id, t); if (q.off) continue;
      out.actors[id] = { rect: f.bodyRect(W, id, t), feet3: W.pos(id, t, 0), feet: P(...W.pos(id, t, 0)), H: W.actors[id].H, alt: q.alt || 0,
        fade: q.fade == null ? 1 : q.fade, person: f.HAS_FACE.includes(W.actors[id].ch.kind) }; }
    for (const inst of Object.values(W.props)){ if (inst.cutaway) continue; const b = inst.build(F.states[inst.id], { base: W.base, view: { yaw: YAW, pitch: PITCH }, t });
      for (const p of b.parts || []){ if (!p.box || p.flat) continue; const [[x0, y0, z0], [x1, y1, z1]] = p.box; if (z1 - z0 < 1.5) continue;
        out.tops.push({ id: inst.id, box: p.box, poly: [x0, x1].flatMap(x => [y0, y1].flatMap(y => [z0, z1].map(z => P(x, y, z)))) }); } }
    return out; }); }"""



def _in_hull(q, pts):
    pts = sorted(set(map(tuple, pts)))
    cr = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) > 1 and cr(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) > 1 and cr(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    h = lo[:-1] + up[:-1]
    return len(h) > 2 and all(cr(h[k], h[(k + 1) % len(h)], q) >= 0 for k in range(len(h)))


def _drawn_on(fr, t):
    """A small (under 0.6 of the tallest person) or flying actor drawn over the middle of a person's body (over a
    quarter of its own box), or with its feet drawn on the silhouette of a solid prop it does not rest on (nor lands on or
    takes off from: within 0.8 s of a flight's end that is on that prop)."""
    A, vb, out = fr["actors"], fr["vb"], []
    tallest = max([a["H"] for a in A.values() if a["person"]] or [0])
    inF = lambda r: r[2] > vb[0] and r[0] < vb[0] + vb[2] and r[3] > vb[1] and r[1] < vb[1] + vb[3]
    for i, a in A.items():
        if a["fade"] < .5 or not (a["H"] < .6 * tallest or a["alt"] > 1) or not inF(a["rect"]):
            continue
        ra = a["rect"]
        area = max(1e-6, (ra[2] - ra[0]) * (ra[3] - ra[1]))
        for j, b in A.items():
            if j == i or not b["person"] or b["fade"] < .5:
                continue
            rb = b["rect"]
            cx, hw = (rb[0] + rb[2]) / 2, (rb[2] - rb[0]) * .3
            w, h = min(ra[2], cx + hw) - max(ra[0], cx - hw), min(ra[3], rb[3]) - max(ra[1], rb[1])
            if w > 0 and h > 0 and w * h / area > .25:
                out.append((i, j))
        x, y, z = a["feet3"]
        sx, sy = a["feet"][:2]
        for p in fr["tops"]:
            (x0, y0, z0), (x1, y1, z1) = p["box"]
            over = x0 - 2 < x < x1 + 2 and y0 - 2 < y < y1 + 2
            on = lambda q: q and x0 - 2 < q[0] < x1 + 2 and y0 - 2 < q[1] < y1 + 2
            landing = any(w == i and ((abs(t - s) < .8 and on(a0)) or (abs(t - e) < .8 and on(a1))) for w, s, e, a0, a1 in fr["flies"])   # onto or off this prop
            if over and (abs(z - z1) < 2.5 or landing or z < z1 - 1):
                continue
            if _in_hull((sx, sy), [q[:2] for q in p["poly"]]):        # feet drawn on the prop's silhouette (its 8 corners)
                out.append((i, p["id"]))
    return out


DRAWN = {
    "bird-on-bin": """title: Pip behind the bin
set: park
cast:
  pip: {from: pip, at: PIPAT}
action:
  - {who: pip, do: nod, at: 3}
  - {who: pip, do: nod, at: 6}
cameras:
  wide: {preset: master}
  look: {preset: medium, who: pip, yaw: 180, turn: 0, pitch: PITCH, distance: 30}
edits:
  cut: {auto: true, seed: 1}
""",
    "bird-lands-by-the-bin": """title: Pip lands on the rock, the bin behind
set: park
cast:
  pip: {from: pip, at: tree3.top}
action:
  - {who: pip, do: fly, to: rock.top, at: 1}
  - {who: pip, do: nod, after: prev}
cameras:
  wide: {preset: master}
  look: {preset: medium, who: pip, yaw: 30, turn: 0, pitch: 20, distance: 40, avoid: false}
edits:
  cut: {auto: true, seed: 1}
""",
    "bird-over-leo": """title: Pip in front of Leo
set: park
cast:
  leo: {from: leo, at: [118, 196], h: 270}
  pip: {from: pip, at: rock.top}
action:
  - {who: leo, do: wave, to: pip, at: 3}
  - {who: pip, do: nod, at: 6}
cameras:
  wide: {preset: master}
  look: {preset: medium, who: leo, yaw: 270, turn: 0, pitch: 35, distance: 40}
edits:
  cut: {auto: true, seed: 1}
""",
}


@pytest.mark.parametrize("case", sorted(DRAWN))
def test_a_small_or_flying_one_is_never_drawn_on_what_it_does_not_rest_on(tmp_path, cat, case):
    """(P29) park 8 s: Pip in flight was drawn on the bin's lid and read as sitting on it; 19.2 s: Pip on the rock was
    drawn over Leo's legs and hand and read as held. No shot shows a small or flying actor over the middle of a person's
    body, or with its feet inside the drawn top of a prop it does not rest on. The film offers its own camera that does
    exactly that, and nothing else wrong (checked first): Pip hovering just in front of the bin, level with its lid, seen
    from in front; Pip on the rock in front of Leo, seen low past the rock; Pip landing on the rock, drawn on the bin
    behind it for the last half second (the edit turns that camera down for other reasons too: extra coverage only)."""
    text = DRAWN[case].replace("PIPAT", "[64, 146, 23.4]").replace("PITCH", "30")
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, text)
    assert probs == [], probs
    html = fm.page_html("o", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        fl = next((s for s in steps if s["do"] == "fly"), None)
        t0 = fl["end"] - .45 if fl else next(s for s in steps if s["do"] != "fly")["start"] + .8    # landing: on the way down, beside the rock
        assert _drawn_on(p.pg.evaluate(DRAWN_JS, ["cam:look", t0]), t0), "the film's own camera draws nobody on anything: the test proves nothing"
        bad = [(t, s["camera"], x) for t, s in _cut_times(ex["cut"]) for x in _drawn_on(p.pg.evaluate(DRAWN_JS, ["cut", t]), t)]
    assert bad == [], (bad[:6], [(s["t0"], s["camera"]) for s in ex["cut"]])


OPENING_BEAT = """title: Leo runs in, Nana walks in
set: park
cast:
  leo: {from: leo}
  nana: {from: nana-rose}
action:
  - {who: leo, do: enter, from: left, to: pond.edge_l, speed: 36}
  - {who: nana, do: enter, from: right, to: bench.front, after: prev}
cameras:
  wide: {preset: master}
edits:
  cut: {auto: true, seed: 1}
"""


def test_a_beat_over_before_the_opening_ends_asks_for_no_shot(tmp_path, cat):
    """(E11, park round 2) Leo's run is over by 1.6 s, inside the 2.4 s opening; its shot request was moved to 2.4 s and
    took the first shot (Leo standing still while Nana walked in, cut by the edge), so Nana's walk lost its first shot.
    A walk or run that ends inside the opening gets no shot (something taken in hand there still does: tea-time's
    mug): the first shot after the opening is Nana's walk."""
    _, _, probs, ex, steps = _film_page(tmp_path, cat, OPENING_BEAT)
    assert probs == [], probs
    run = next(s for s in steps if s["who"] == "leo" and s["do"] == "enter")
    assert run["end"] < 2.4 - .3, f"leo's run is not over inside the opening: the test proves nothing ({run})"
    first = ex["cut"][1]
    assert "(nana enter)" in (first["beat"] or "") and first["t0"] <= 2.41, [(s["t0"], s["beat"]) for s in ex["cut"]]



def _drawn_on_held(p, t, clip="cut"):
    """_drawn_on, but a bird in flight over a prop counts only when it is still drawn on it 0.2 s before and after (a
    moment's pass in front of a lamp post is flying past it); on a person it counts at once."""
    now = _drawn_on(p.pg.evaluate(DRAWN_JS, [clip, t]), t)
    fr = p.pg.evaluate(DRAWN_JS, [clip, t])
    out = []
    for a, b in now:
        if fr["actors"][a]["alt"] <= 1 or b in fr["actors"]:
            out.append((a, b))
        elif all((a, b) in _drawn_on(p.pg.evaluate(DRAWN_JS, [clip, round(t + d, 3)]), t + d) for d in (-.2, .2)):
            out.append((a, b))
    return out

def test_park_day_draws_nobody_on_what_they_do_not_rest_on(cat):
    """(P29, park round 2, 18 s): Pip flying down to the rock was drawn on the flower bed it passed. Every moment of
    park-day's cut: nobody small or flying drawn on a prop it does not rest on or land on (a bird in flight held there
    0.2 s either side; round 3: a moment's pass in front of the lamp post is flying past it), nor over a person's body."""
    film = fm.Film(ROOT / "films" / "park-day.yaml")
    spec, probs, ex, steps = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    html = fm.page_html("q", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        bad = [(t, s["camera"], x) for t, s in _cut_times(ex["cut"]) for x in _drawn_on_held(p, t)]
    assert bad == [], bad[:8]


FLY_PAST = """title: Pip flies past Leo
set: park
cast:
  leo: {from: leo, at: [118, 76], facing: pond}
  pip: {from: pip, at: [100, 85]}
action:
  - {who: pip, do: fly, to: [165, 80], cruise: 6, at: 3}
cameras:
  wide: {preset: master, yaw: 35}
  bird: {preset: closeup, who: pip}
  leo: {preset: medium, who: leo}
edits:
  cut: {auto: true, seed: 1}
"""


def test_park_day_draws_nobody_on_a_person_a_flight_passes(tmp_path, cat):
    """(P29) a flight is judged all along, every 0.05 s, not only at its start, middle and end: Pip flies low past Leo,
    a quarter of the way along, so from some angles it is drawn across his body from 3.7 s, between those
    moments. park-day's own cut did not change when the flight was judged only at its ends and middle (mutation 41c,
    MISSED at cdc6a6d); here the edit then took such an angle. Every 0.05 s of the flight in the cut: nobody drawn on
    anyone (_drawn_on_held)."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, FLY_PAST)
    assert probs == [], probs
    sh = next(s for s in ex["cut"] if s["t0"] < 3.8 < s["t1"])
    assert any(re.search(r"(drawn on|perched on) leo", r["why"]) for r in sh.get("rejected", [])), \
        "no angle of the flight shot draws Pip on Leo: the test proves nothing"
    html = fm.page_html("fp", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        t0, t1 = p.pg.evaluate("() => window.__COMPILED.world.steps.filter(s => s.r.do === 'fly').map(s => [s.start, s.end])[0]")
        bad = [(round(t, 2), x) for t in [t0 + .05 * k for k in range(1, int((t1 - t0) / .05))] for x in _drawn_on_held(p, round(t, 3))]
    assert bad == [], bad[:8]


HAND = """title: Nana waves from the bench
set: park
cast:
  nana: {from: nana-rose, at: bench.front}
  leo: {from: leo, at: [130, 150], h: 180}
action:
  - {who: nana, do: sit, on: bench.seat}
  - {who: nana, do: wave, to: leo, at: 4, dur: 2.5}
  - {who: nana, do: nod, at: 8}
cameras:
  wide: {preset: master}
  side: {preset: low, who: nana, turn: 70}
edits:
  cut: {auto: true, seed: 1}
"""


def _hand_on_head(p, clip, t, who):
    return p.pg.evaluate("""([clip, t, id]) => { const C = window.__COMPILED, W = C.world, f = PM.film;
      const name = clip.startsWith('cam:') ? clip.slice(4) : (() => { let n = null; for (const [t0, c] of C.cfg.edits[clip]) if (t >= t0 - 1e-9) n = c; return n; })();
      const q = W.pose(id, t), an = W.actors[id].ch.anchors(q, { base: W.base }), hr = (an.top[2] - an.head[2]) / 1.25;
      return f.inView(C.cams[name].at(t), () => { const h = P(...an.hand_l), hd = P(...an.head), up = P(an.head[0], an.head[1], an.head[2] + hr);
        return [name, q.wave || 0, Math.hypot(h[0] - hd[0], h[1] - hd[1]) / Math.hypot(up[0] - hd[0], up[1] - hd[1])]; }); }""", [clip, t, who])


def test_a_waving_hand_is_never_drawn_on_the_head(tmp_path, cat):
    """(P31, park round 2, 30 s) Even with the hand out to the side (cad72ff), seen low and from the side seated Nana's
    waving hand was drawn on her face (0.5 head radii from its middle on screen). While a wave is fully on, every shot of
    the cut draws the hand at least 1.5 head radii from the middle of the head. The film offers its own low side camera,
    which draws it on her face (checked first)."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, HAND)
    assert probs == [], probs
    w = next(s for s in steps if s["do"] == "wave")
    html = fm.page_html("h", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        mid = (w["start"] + w["end"]) / 2
        assert _hand_on_head(p, "cam:side", mid, "nana")[2] < 1.5, "the film's own camera does not draw the hand on her head: the test proves nothing"
        bad = []
        t = w["start"]
        while t < w["end"]:
            name, wave, r = _hand_on_head(p, "cut", round(t, 2), "nana")
            if wave > .9 and r < 1.5:
                bad.append((round(t, 2), name, round(r, 2)))
            t += .1
    assert bad == [], bad[:6]


def _pinned_shot(tmp_path, cat, text, pin):
    """The film with `pin` (one pin, YAML flow text) in its automatic edit -> (film, spec, steps, the pinned shot's
    explain row). A pinned shot is never changed by the edit, and its row lists every rule the camera breaks
    (`faults`): so a rule that other rules mask in the edit's own choice is still measured on the camera it judges."""
    if "exact:" not in pin and pin.strip().endswith("}"):
        pin = pin.strip()[:-1] + ", exact: true}"
    text = re.sub(r"  cut: \{auto: true, seed: (\d+)\}", lambda m: "  cut: {auto: true, seed: " + m.group(1) + ", pin: [" + pin + "]}", text, count=1)
    assert "pin: [" in text, "the film has no `cut: {auto: true, seed: N}` edit to pin into"
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, text)
    assert probs == [], probs
    return film, spec, steps, next(s for s in ex["cut"] if s.get("pinned"))


def test_the_hand_never_drawn_on_the_head_is_judged_on_a_pinned_shot(tmp_path, cat):
    """(P31) mutation 43 was MISSED at 1563497: the film's own low side camera, which draws the waving hand on Nana's face,
    is turned down by newer rules as well (her face shown 0% of the shot, the fence behind her head), so switching the
    hand rule off changed no cut. Pinned over the wave, the same camera is judged by every rule: wherever the frame
    draws the hand within 1.5 head radii of the middle of her head while the wave is full (measured every 0.1 s), the
    pinned shot's faults name her waving hand on the head."""
    film, spec, steps, sh = _pinned_shot(tmp_path, cat, HAND, "{at: 4, camera: side, dur: 2.5}")
    assert sh["camera"] == "side", sh
    w = next(s for s in steps if s["do"] == "wave")
    html = fm.page_html("hp", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        on_head = []
        t = max(w["start"], sh["t0"]) + .05
        while t < min(w["end"], sh["t1"]):
            name, wave, r = _hand_on_head(p, "cut", round(t, 2), "nana")
            if name == "side" and wave > .9 and r < 1.5:
                on_head.append((round(t, 2), round(r, 2)))
            t += .1
    assert on_head, "the pinned camera never draws the hand on her head: the test proves nothing"
    assert any(re.search(r"\bnana's waving hand is drawn on the head", f) for f in sh["faults"]), \
        f"the frame draws the hand on her head at {on_head[:4]}, but the pinned shot's faults do not say so: {sh['faults']}"


def test_someone_coming_out_of_a_door_starts_a_step_out_of_it(tmp_path, cat):
    """(P27) street 0.5 s: Sam entered from bakery.door flush with the shop front, half his body inside the wall, so he read
    as painted on it. Coming out of a door starts with the whole body in front of the wall: at the first moment he is on
    the set, his body's box is clear of the shop's footprint."""
    text = BASE[:BASE.index("cast:\n")] + """cast:
  sam: {from: sam}
action:
  - {who: sam, do: enter, from: bakery.door, to: bench.front, at: 0.5}
cameras:
  wide: {preset: master}
edits:
  cut: {auto: true, seed: 1}
"""
    probs, film, _, steps = check_text(tmp_path, text, cat)
    html = fm.page_html("d", fm.plugin_files(film.plugins), film.library, fm.check_film(film, cat=cat, measure=False)[0], True)
    with fm.Page(html) as p:
        r = p.pg.evaluate("""(t) => { const W = window.__COMPILED.world, q = W.pose('sam', t), e = PM.film.extent(W, 'sam'), c = Math.cos(q.h), s = Math.sin(q.h);
          const pts = [[e.F, e.W], [-e.B, e.W], [-e.B, -e.W], [e.F, -e.W]].map(([u, v]) => [q.x + u * c - v * s, q.y + u * s + v * c]);
          const box = PM.film.solids(W).filter(b => b.id === 'bakery' && b.box[0][2] < W.base + 6).map(b => b.box);   // the walls, not the awning overhead
          const inside = pts.filter(p => box.some(b => p[0] > b[0][0] + .5 && p[0] < b[1][0] - .5 && p[1] > b[0][1] + .5 && p[1] < b[1][1] - .5));
          return { off: q.off, inside: inside.length, at: [q.x, q.y].map(v => +v.toFixed(1)) }; }""", steps[0]["start"] + .05)
    assert not r["off"], r
    assert r["inside"] == 0, f"sam starts with {r['inside']} corners of his body inside the shop: {r}"


def test_low_furniture_does_not_split_a_two_shot_but_a_tree_does(tmp_path, cat):
    """(P24, narrowed) The split rule turned down tea's last-line two-shot because chair2, a low chair at the table, stood
    between Nana and the cat on screen, leaving the line with no clear angle; at full size it read naturally. Only a prop
    reaching above the higher eye line of the two, as they are now (seated: the seated one), splits them: park's tree
    still turns the film's own two-shot down, and tea-time's cut has no least-bad shot."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, SPLIT)
    assert probs == [], probs
    assert all(s["camera"] != "two" for s in ex["cut"] if " + " in (s["subject"] or "")), [(s["t0"], s["camera"]) for s in ex["cut"]]
    tea = fm.Film(ROOT / "films" / "tea-time.yaml")
    _, probs, ex, _ = fm.check_film(tea, cat=cat)
    assert probs == [], probs
    least = [(s["t0"], s["why"]) for s in ex["cut"] if s["why"].startswith("nothing passed")]
    assert least == [], least


def test_low_furniture_between_two_is_no_split_on_a_pinned_shot(tmp_path, cat):
    """(P24, narrowed) mutation 35f was MISSED at 1563497: tea-time's last lines now find a clear angle without the
    narrowing, so letting low furniture split a two-shot changed no cut. Tea-time with a two-shot of Nana and the cat
    pinned over their first exchange (Nana standing), from the side where the chair chair1 stands between them on
    screen: measured at the shot's start, middle and end, chair1's drawn box lies across the gap between their bodies
    and its top is below the higher eye line of the two (0.85 of their height); the pinned shot's faults do not say
    chair1 splits them."""
    text = (ROOT / "films" / "tea-time.yaml").read_text()
    assert "  cut: {auto: true, seed: 2}" in text
    f = tmp_path / "tea.yaml"
    f.write_text(text.replace("  cut: {auto: true, seed: 2}", "  cut: {auto: true, seed: 2, pin: [{at: 14.17, preset: two_shot, who: [nana, cat], side: 1, turn: 0, dur: 1.8}]}", 1))
    film = fm.Film(f)
    spec, probs, ex, _ = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    sh = next(s for s in ex["cut"] if s.get("pinned"))
    html = fm.page_html("lf", fm.plugin_files(film.plugins), film.library, spec, True)
    js = """([t, cam]) => { const C = window.__COMPILED, W = C.world, f = PM.film, F = W.at(t), c = C.cams[cam].at(t);
      const ctx = { base: W.base, view: { yaw: YAW, pitch: PITCH }, t }, b = f.placedBuild(W, F, W.props.chair1, ctx) || { parts: [] };
      const boxes = b.parts.filter(p => p.box && !p.flat).map(p => p.box), eye = Math.max(...['nana', 'cat'].map(id => W.pos(id, t, .85)[2]));
      return f.inView(c, () => { const rs = ['nana', 'cat'].map(id => f.bodyRect(W, id, t)).sort((x, y) => (x[0] + x[2]) - (y[0] + y[2])), pts = [];
        for (const [[x0, y0, z0], [x1, y1, z1]] of boxes) for (const x of [x0, x1]) for (const y of [y0, y1]) for (const z of [z0, z1]) pts.push(P(x, y, z));
        const lo = Math.min(...pts.map(q => q[0])), hi = Math.max(...pts.map(q => q[0])), gap = [rs[0][2], rs[1][0]];
        return { between: gap[1] > gap[0] && lo < gap[1] && hi > gap[0], top: Math.max(...boxes.map(q => q[1][2])), eye }; }); }"""
    with fm.Page(html) as p:
        rs = [p.pg.evaluate(js, [t, sh["camera"]]) for t in (sh["t0"] + .05, (sh["t0"] + sh["t1"]) / 2, sh["t1"] - .05)]
    assert any(r["between"] for r in rs) and all(r["top"] < r["eye"] for r in rs), \
        f"chair1 is not low furniture between them on screen: the test proves nothing: {rs}"
    assert not any(re.search(r"\bchair1 splits the frame", x) for x in sh["faults"]), (rs, sh["faults"])


def _bodies_overlap(fr, skip=()):
    """Pairs of actors whose bodies (the middle 60% of each box on screen) overlap by more than a quarter of the smaller."""
    A, vb, out = fr["actors"], fr["vb"], []
    inF = lambda r: r[2] > vb[0] and r[0] < vb[0] + vb[2] and r[3] > vb[1] and r[1] < vb[1] + vb[3]
    core = lambda r: [(r[0] + r[2]) / 2 - (r[2] - r[0]) * .3, r[1], (r[0] + r[2]) / 2 + (r[2] - r[0]) * .3, r[3]]
    ids = [i for i in A if i not in skip and A[i]["fade"] >= .5 and inF(core(A[i]["rect"]))]
    for x in range(len(ids)):
        for y in range(x + 1, len(ids)):
            P, Q = core(A[ids[x]]["rect"]), core(A[ids[y]]["rect"])
            w, h = min(P[2], Q[2]) - max(P[0], Q[0]), min(P[3], Q[3]) - max(P[1], Q[1])
            if w > 0 and h > 0 and w * h / min((P[2] - P[0]) * (P[3] - P[1]), (Q[2] - Q[0]) * (Q[3] - Q[1])) > .25:
                out.append((ids[x], ids[y]))
    return out


PASSING = """title: Nana just behind Leo
set: park
cast:
  leo: {from: leo, at: [112, 150], h: 0}
  nana: {from: nana-rose, at: [98, 153], h: 0}
action:
  - {who: leo, do: wave, at: 3}
  - {who: leo, do: nod, at: 6}
cameras:
  wide: {preset: master}
  along: {preset: medium, who: leo, yaw: 0, turn: 0, pitch: 14, distance: 70, avoid: false}
edits:
  cut: {auto: true, seed: 1}
"""


def test_two_bodies_are_never_drawn_over_each_other(tmp_path, cat):
    """(P36, park round 3, 8 s) Nana walked right past Leo by the pond and her body was drawn over his: they read as
    bumping and neither face was clear. No shot of the cut draws two actors' bodies (the middle 60% of each box) over
    each other by more than a quarter of the smaller one, except the shoulder of an over-the-shoulder shot. Nana stands
    just behind Leo, who waves and nods; the film offers its own camera in front of Leo, where her body is drawn behind
    his and nothing else is wrong (without the rule the edit takes it for the wave: checked first)."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, PASSING)
    assert probs == [], probs
    html = fm.page_html("x", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        hits = [t for t in (3.5, 4.5, 6.5) if _bodies_overlap(p.pg.evaluate(FRAME_JS, ["cam:along", t]))]
        assert hits, "the film's own camera never draws them over each other: the test proves nothing"
        bad = []
        for t, s in _cut_times(ex["cut"], .1):
            fr = p.pg.evaluate(FRAME_JS, ["cut", t])
            bad += [(t, s["camera"], x) for x in _bodies_overlap(fr) if fr["preset"] != "over_shoulder"]
    assert bad == [], (bad[:6], [(s["t0"], s["camera"]) for s in ex["cut"]])


LANDMARK_JS = """([clip, t, who]) => { const C = window.__COMPILED, W = C.world, f = PM.film;
  const name = clip.startsWith('cam:') ? clip.slice(4) : (() => { let n = null; for (const [t0, c] of C.cfg.edits[clip]) if (t >= t0 - 1e-9) n = c; return n; })();
  const st = W.steps.find(s => s.who === who && s.r.do === 'fly' && t >= s.start && t <= s.end), q = W.pose(who, t);
  if (!st || (q.alt || 0) <= 1) return null;
  return f.inView(C.cams[name].at(t), vb => { const inF = (x, y, k) => x > vb[0] + k * vb[2] && x < vb[0] + (1 - k) * vb[2] && y > vb[1] + k * vb[3] && y < vb[1] + (1 - k) * vb[3];
    const d = st.plan.p1, dq = P(d[0], d[1], W.base + d[2]); if (inF(dq[0], dq[1], 0)) return [name, 'destination'];
    for (const inst of Object.values(W.props)){ if (inst.cutaway) continue; const b = inst.build(W.at(t).states[inst.id], { base: W.base, view: { yaw: YAW, pitch: PITCH }, t });
      for (const p of b.parts || []){ if (!p.box) continue;
        for (const bx of [p.box, ...(p.pieces || [])]){ const pts = []; for (const x of [0, 1]) for (const y of [0, 1]) for (const z of [0, 1]) pts.push(P(bx[x][0], bx[y][1], bx[z][2]));
          const w = Math.min(Math.max(...pts.map(v => v[0])), vb[0] + vb[2]) - Math.max(Math.min(...pts.map(v => v[0])), vb[0]);
          const h = Math.min(Math.max(...pts.map(v => v[1])), vb[1] + vb[3]) - Math.max(Math.min(...pts.map(v => v[1])), vb[1]);
          if (!(w > 0 && h > 0 && w * h * .6 >= .02 * vb[2] * vb[3])) continue;
          const F = [.25, .5, .75], at = (k, f) => bx[0][k] + f * (bx[1][k] - bx[0][k]);   // the box's core, not one middle point (Z6)
          if (F.some(fx => F.some(fy => F.some(fz => { const m = P(at(0, fx), at(1, fy), at(2, fz)); return inF(m[0], m[1], .05); })))) return [name, inst.id]; } } }
    return [name, null]; }); }"""

FLIGHT = """title: Pip flies across the park
set: park
cast:
  pip: {from: pip, at: tree3.top}
action:
  - {who: pip, do: fly, to: tree2.top, at: 1, speed: 30}
  - {who: pip, do: nod, after: prev}
cameras:
  wide: {preset: master}
  sky: {preset: follow, who: pip, pitch: 80, distance: 12, avoid: false}
edits:
  cut: {auto: true, seed: 1}
"""


def test_a_flight_is_filmed_with_a_landmark_in_frame(tmp_path, cat):
    """(P33, park round 3, 16 s) Pip flew across plain grass for about 3 s with nothing else in the frame: it read as
    nowhere. While someone flies, every moment of the cut holds where they fly to, or a prop whose middle is in the frame
    and takes up at least 2% of it. The film offers its own camera right above Pip, which sees only grass mid-flight
    (checked first)."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, FLIGHT)
    assert probs == [], probs
    fl = next(s for s in steps if s["do"] == "fly")
    html = fm.page_html("y", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        mid = (fl["start"] + fl["end"]) / 2
        assert p.pg.evaluate(LANDMARK_JS, ["cam:sky", mid, "pip"])[1] is None, "the film's own camera sees a landmark mid-flight: the test proves nothing"
        bad = [(t, r[0]) for t, s in _cut_times(ex["cut"], .2) for r in [p.pg.evaluate(LANDMARK_JS, ["cut", t, "pip"])] if r and r[1] is None]
    assert bad == [], (bad[:6], [(s["t0"], s["camera"]) for s in ex["cut"]])


SMALL_FLIER = """title: Pip flies off the rock
set: park
cast:
  pip: {from: pip, at: rock.top%s}
action:
  - {id: go, who: pip, do: fly, to: tree2.top, at: 1, speed: 30}
  - {who: pip, do: nod, after: prev}
cameras:
  wide: {preset: master}
  close: {preset: %s, who: pip, yaw: %s, pitch: %s, distance: %s, avoid: false}
edits:
  cut: {auto: true, seed: 1, pin: [{at: go, camera: close}]}
"""


def test_a_small_flier_close_up_reads_against_the_tree_it_flies_past(tmp_path, cat):
    """(docs/gaps.md Z5 cause (c), Z6) park-day 20.2 s: every close camera on Pip leaving the rock read as "flies against
    nothing" while tree2's canopy filled 38-60% of the frame, because the landmark measure asked for the WHOLE tree's
    middle (half way up its trunk) inside the frame, and a close shot of a small bird is too small to hold it; the shot
    settled for least bad. The measure now asks for the core of the prop's box or of one of its drawn pieces (the
    canopy). Made case: the same camera pinned on the flight (yaw 90, pitch 38) with Pip at size 1 (a small flier, the
    pond and tree2 in frame) and at size 3 (a large flier: a wider frame that holds the tree's middle, a pass before the
    fix too); neither is judged against nothing. A camera straight above Pip over open grass still is."""
    def fly_faults(size, preset, yaw, pitch, dist):
        film, spec, probs, ex, steps = _film_page(tmp_path, cat, SMALL_FLIER % (size, preset, yaw, pitch, dist))
        assert probs == [], probs
        pin = [s for s in ex["cut"] if s.get("pinned")]
        assert len(pin) == 1 and pin[0]["camera"] == "close", [(s["t0"], s["camera"]) for s in ex["cut"]]
        return [x for x in pin[0]["faults"] if "flies against nothing" in x]
    assert fly_faults("", "medium", 90, 38, 24) == [], "a small flier with tree2 and the pond in frame read as flying against nothing"
    assert fly_faults(", size: 3", "medium", 90, 38, 24) == [], "a large flier, same camera"
    assert fly_faults("", "follow", 0, 80, 12), "a flier over open grass (nothing in frame) is no longer flagged"


def test_park_day_flights_hold_a_landmark(cat):
    """(P33) park-day: Pip's two flights, every moment of the cut, hold the destination or a landmark."""
    film = fm.Film(ROOT / "films" / "park-day.yaml")
    spec, probs, ex, steps = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    html = fm.page_html("z", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        bad = [(t, r[0]) for t, s in _cut_times(ex["cut"], .2) for r in [p.pg.evaluate(LANDMARK_JS, ["cut", t, "pip"])] if r and r[1] is None]
    assert bad == [], bad[:6]


def test_park_day_never_draws_two_bodies_over_each_other(cat):
    """(P36, park round 3 render 914d86de, 7.5-8.5 s) Nana still walked right over Leo on screen: the rule judged the
    shot only at its start, middle and end, and she passed him between them. Every 0.25 s of park-day's cut, no two
    bodies overlap by more than a quarter of the smaller (over-the-shoulder shots excepted)."""
    film = fm.Film(ROOT / "films" / "park-day.yaml")
    spec, probs, ex, steps = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    talk = [(s["start"] - .3, s["end"] + .5) for s in steps if s["do"] == "say"]
    html = fm.page_html("v", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        bad = []
        for t, s in _cut_times(ex["cut"]):
            fr = p.pg.evaluate(FRAME_JS, ["cut", t])
            if fr["preset"] == "over_shoulder" or any(a <= t <= b for a, b in talk):
                continue
            seated = {i for i, a in fr["actors"].items() if a["sit"] > .5}
            bad += [(t, s["camera"], x) for x in _bodies_overlap(fr) if not set(x) <= seated]
    assert bad == [], bad[:8]



HAND_JS = """([clip, who, kind]) => { const C = window.__COMPILED, W = C.world, f = PM.film;
  const st = W.steps.find(s => s.who === who && s.r.do === kind); let t = st.start;
  while (t < st.end && (W.pose(who, t)[kind] || 0) < .99) t += .02;                 // the gesture at full stretch
  const name = clip.startsWith('cam:') ? clip.slice(4) : (() => { let n = null; for (const [t0, c] of C.cfg.edits[clip]) if (t >= t0 - 1e-9) n = c; return n; })();
  const an = W.actors[who].ch.anchors(W.pose(who, t), { base: W.base }), hand = kind === 'wave' ? an.hand_l : an.hand_r;
  return [+t.toFixed(2), name, f.inView(C.cams[name].at(t), vb => { const h = P(...hand), c = P(...an.chest); return Math.hypot(h[0] - c[0], h[1] - c[1]) / vb[3]; })]; }"""
HAND_MIN = .15     # the hand's reach from the chest, a share of the frame height: Leo's wave in the 28 s medium of 65e55d0b read well at .23


WAVE_FAR = """title: Leo waves to Nana as Pip flies over
set: park
cast:
  nana: {from: nana-rose, at: bench.front}
  leo: {from: leo, at: [104, 140], h: 200}
  pip: {from: pip, at: tree3.top}
action:
  - {who: nana, do: sit, on: bench.seat}
  - {who: pip, do: fly, to: tree1.top, at: 4}
  - {who: leo, do: wave, to: nana, with: prev, dur: 3}
cameras:
  wide: {preset: master}
edits:
  cut: {auto: true, seed: 1}
"""


def test_a_gesture_too_small_to_read_gets_an_insert(tmp_path, cat):
    """(P31, park 32 s on 65e55d0b) Nana's wave, in the wide closing shot that had to hold Pip flying off, was a small
    hand by her face (its reach .07 of the frame height). Leo waves to Nana on the bench while Pip flies over the park:
    the shot that holds Pip's flight draws his hand at .08. At the wave's full stretch the cut draws the hand at least .15
    of the frame height from the chest (an insert on Leo and Nana, cut out of the wide one), with no least-bad shot.
    (Round 4: the first fixture, Leo waving off a bird flying away from him, left no clean angle once the lane-film rules
    joined: a camera holding the bird sees the back of his head.)"""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, WAVE_FAR)
    assert probs == [], probs
    html = fm.page_html("w", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        t, cam, reach = p.pg.evaluate(HAND_JS, ["cut", "leo", "wave"])
    assert reach >= HAND_MIN, (t, cam, round(reach, 3), [(s["t0"], s["idiom"], s["camera"]) for s in ex["cut"]])
    assert not [s for s in ex["cut"] if s["why"].startswith("nothing passed")], [(s["t0"], s["why"][:80]) for s in ex["cut"]]



def test_park_day_gestures_read_at_full_stretch(cat):
    """(P31) park-day: every wave and point that is not inside a line (a line owns its shot) draws the hand at least .15
    of the frame height from the chest at full stretch; 65e55d0b drew Nana's wave at .07 (32 s)."""
    film = fm.Film(ROOT / "films" / "park-day.yaml")
    spec, probs, ex, steps = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    lines = [(s["start"], s["end"]) for s in steps if s["do"] == "say"]
    html = fm.page_html("g", fm.plugin_files(film.plugins), film.library, spec, True)
    bad = []
    with fm.Page(html) as p:
        for st in steps:
            if st["do"] not in ("wave", "point"):
                continue
            t, cam, reach = p.pg.evaluate(HAND_JS, ["cut", st["who"], st["do"]])
            if not any(a <= t <= b for a, b in lines) and reach < HAND_MIN:
                bad.append((st["who"], st["do"], t, cam, round(reach, 3)))
    assert bad == [], bad



# a flier's feet within .4 of its own drawn height of the top of a solid prop's drawn silhouette, outside it, over its top half,
# at every 0.05 s of every flight; the prop it takes off from or lands on is excused for 1.2 s round the flight's ends
SKIM_JS = """(args) => { const C = window.__COMPILED, W = C.world, f = PM.film, out = [], clip = args && args.clip || 'cut';
  const camAt = t => { if (clip.startsWith('cam:')) return clip.slice(4); let n = null; for (const [t0, c] of C.cfg.edits.cut) if (t >= t0 - 1e-9) n = c; return n; };
  const cr = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
  const hullOf = pts => { const h = [...pts].sort((a, b) => a[0] - b[0] || a[1] - b[1]), lo = [], up = [];
    for (const p of h){ while (lo.length > 1 && cr(lo[lo.length - 2], lo[lo.length - 1], p) <= 0) lo.pop(); lo.push(p); }
    for (const p of [...h].reverse()){ while (up.length > 1 && cr(up[up.length - 2], up[up.length - 1], p) <= 0) up.pop(); up.push(p); }
    return lo.slice(0, -1).concat(up.slice(0, -1)); };
  for (const st of W.steps.filter(s => s.r.do === 'fly')){ const who = st.who;
    for (let t = st.start + .05; t < st.end; t += .05){ const q = W.pose(who, t); if ((q.alt || 0) <= 1) continue; const name = camAt(t), c = C.cams[name].at(t);
      const near = (b, tt) => { const [[x0, y0], [x1, y1]] = b, on = p => p && p[0] > x0 - 2 && p[0] < x1 + 2 && p[1] > y0 - 2 && p[1] < y1 + 2; return (tt - st.start < 1.2 && on(st.plan.p0)) || (st.end - tt < 1.2 && on(st.plan.p1)); };
      f.inView(c, vb => { const ft = P(...W.pos(who, t, 0)), hd = P(...W.pos(who, t, 1)), hb = Math.abs(ft[1] - hd[1]);
        if (!(ft[0] > vb[0] && ft[0] < vb[0] + vb[2] && ft[1] > vb[1] && ft[1] < vb[1] + vb[3])) return;
        for (const inst of Object.values(W.props)){ if (inst.cutaway) continue; const b = inst.build(W.at(t).states[inst.id], { base: W.base, view: { yaw: YAW, pitch: PITCH }, t });
          for (const p of b.parts || []){ if (!p.box || p.flat || near(p.box, t)) continue; const pcs = p.pieces && p.pieces.length ? p.pieces : [p.box];
          for (const bx of pcs){ const [[x0, y0, z0], [x1, y1, z1]] = bx; if (z1 - z0 < 1.5 && pcs.length === 1) continue;
            const H = hullOf([x0, x1].flatMap(x => [y0, y1].flatMap(y => [z0, z1].map(z => P(x, y, z)))));
            const inside = H.every((a, k) => cr(a, H[(k + 1) % H.length], ft) >= 0);
            let d = 1e9, top = 1e9; for (let k = 0; k < H.length; k++){ const A = H[k], B = H[(k + 1) % H.length], ab = [B[0] - A[0], B[1] - A[1]], L2 = ab[0] ** 2 + ab[1] ** 2 || 1e-9;
              const u = Math.max(0, Math.min(1, ((ft[0] - A[0]) * ab[0] + (ft[1] - A[1]) * ab[1]) / L2)); d = Math.min(d, Math.hypot(A[0] + u * ab[0] - ft[0], A[1] + u * ab[1] - ft[1])); top = Math.min(top, A[1]); }
            const xs = H.map(v => v[0]);
            if (!inside && d < .4 * hb && ft[0] > Math.min(...xs) && ft[0] < Math.max(...xs) && ft[1] < top + .5 * (Math.max(...H.map(v => v[1])) - top)) out.push([+t.toFixed(2), name, inst.id, +(d / hb).toFixed(2)]); } } } }); } }
  return out; }"""


FLY_LOW = """title: Pip flies low over the park
set: park
cast:
  leo: {from: leo, at: [150, 150], h: 180}
  pip: {from: pip, at: tree1.top}
action:
  - {who: leo, do: nod, at: 2.5}
  - {who: pip, do: fly, to: rock.top, at: 4, cruise: 2, speed: 30}
  - {who: leo, do: wave, to: pip, after: prev}
cameras:
  wide: {preset: master}
edits:
  cut: {auto: true, seed: 1}
"""


def test_a_flier_never_skims_the_top_of_a_prop(tmp_path, cat):
    """(P57, park 18 s on 65e55d0b) Pip flying low was drawn along the fence top by the gate and read as perching on it.
    Pip flies low from tree1 to the rock: without the rule the cut's wide shot draws him on the fence top at 6.4-6.5 s.
    No moment of any flight in the cut has the flier's feet skimming a prop's drawn top, except the prop it rises off
    or comes down onto."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, FLY_LOW)
    assert probs == [], probs
    html = fm.page_html("k", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        bad = p.pg.evaluate(SKIM_JS, {"clip": "cut"})
    assert bad == [], bad[:6]


def test_park_day_flights_never_skim_a_prop(cat):
    """(P57) park-day: no moment of Pip's flights in the cut skims a prop's drawn top (65e55d0b: the fence at 17.8-18.1 s)."""
    film = fm.Film(ROOT / "films" / "park-day.yaml")
    spec, probs, ex, steps = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    html = fm.page_html("q", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        bad = p.pg.evaluate(SKIM_JS, {"clip": "cut"})
    assert bad == [], bad[:6]


def test_park_day_draws_no_pole_through_a_head(cat):
    """(P48, park 20 s on 65e55d0b) the lamp post was drawn straight through the back of seated Nana's head. Every 0.25 s
    of park-day's cut: the lamp post is never drawn touching or through a head (THIN_AT_FACE_JS, the head rule of
    c5b0568). Without that rule the cut puts it at Nana's head at 13.2-14.4 s. (The same helper also lists the fence
    behind a head and the bench a person sits on: the first is P58, the second the seat the edit lets off.)"""
    film = fm.Film(ROOT / "films" / "park-day.yaml")
    spec, probs, ex, steps = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    html = fm.page_html("lp", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        bad = [(t, s["camera"], x) for t, s in _cut_times(ex["cut"]) for x in p.pg.evaluate(THIN_AT_FACE_JS, ["cut", t]) if x[0] == "lamp"]
    assert bad == [], bad[:6]


BEHIND_SPEAKER = """title: Nana walks behind Leo while he talks
set: garden
cast:
  leo: {from: leo, at: [150, 100], h: 0}
  nana: {from: nana-rose, at: [125, 70], h: 90}
action:
  - {who: leo, do: say, text: "Hello little bird, you are very small and very blue, and I would like to be your friend today in the garden.", at: 3}
  - {who: nana, do: walk, to: [125, 130], at: 3.6, avoid: false}
cameras:
  wide: {preset: master}
edits:
  cut: {auto: true, seed: 1}
"""


def test_someone_walking_behind_a_speaker_is_never_drawn_over_him(tmp_path, cat):
    """(P36, 45b; park round 5) Leo talks for 10 s (one shot: nothing cuts into a line) while Nana walks behind him in
    the garden. The overlap rule must look all through the shot: judged only at its start, middle and end the cut draws
    them over each other from 4.7 s. Every 0.1 s of the cut, Nana and Leo are not drawn over each other, and no shot is
    least-bad."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, BEHIND_SPEAKER)
    assert probs == [], probs
    html = fm.page_html("bs", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        bad = [(t, s["camera"], x) for t, s in _cut_times(ex["cut"], .1) for x in _bodies_overlap(p.pg.evaluate(FRAME_JS, ["cut", t])) if set(x) == {"leo", "nana"}]
    assert bad == [], (bad[:6], [(s["t0"], s["camera"]) for s in ex["cut"]])
    assert not [s for s in ex["cut"] if s["why"].startswith("nothing passed")], [(s["t0"], s["why"][:80]) for s in ex["cut"]]


def test_park_day_walking_feet_never_touch_a_prop_top(cat):
    """(P54, park 10 s on 537ba0bc) as Nana walked behind the bench her shoe was drawn on its back rail: she read as
    stepping on the bench. The feet-touch rule (S25) looked only at a shot's start, middle and end. Every 0.25 s of
    park-day's cut, no walking or standing person's feet are drawn on the top edge of a nearer solid prop, nor at a
    pond's rim (_feet_touch)."""
    film = fm.Film(ROOT / "films" / "park-day.yaml")
    spec, probs, ex, steps = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    html = fm.page_html("wf", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        bad = [(t, s["camera"], x) for t, s in _cut_times(ex["cut"]) for x in _feet_touch(p.pg.evaluate(FRAME_JS, ["cut", t]))]
    assert bad == [], bad[:8]


def test_park_day_walking_feet_never_touch_a_prop_top_with_the_line_free(tmp_path, cat):
    """(P54) feet are judged all through a shot, every 0.125 s, not only at its start, middle and end. park-day's own cut
    did not change when they were not (mutation 50, MISSED at cdc6a6d): the angles that showed Nana's shoe on the bench
    there were turned down for crossing the line as well. With cross_line: true the line no longer turns them down, and
    the edit took one (11.47 s, her feet on the bench from 11.95 s). Every 0.05 s of that cut: no feet on a prop top."""
    text = (ROOT / "films" / "park-day.yaml").read_text()
    assert text.count("  cut: {auto: true, seed: 3}") == 1
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, text.replace("  cut: {auto: true, seed: 3}", "  cut: {auto: true, seed: 3, cross_line: true}"))
    assert probs == [], probs
    html = fm.page_html("wl", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        bad = [(t, s["camera"], x) for t, s in _cut_times(ex["cut"], .05) for x in _feet_touch(p.pg.evaluate(FRAME_JS, ["cut", t]))]
    assert bad == [], bad[:8]


LOW_JS = """([clip]) => { const C = window.__COMPILED, W = C.world, f = PM.film, out = [];
  const camAt = t => { let n = null; for (const [t0, c] of C.cfg.edits[clip]) if (t >= t0 - 1e-9) n = c; return n; };
  for (const st of W.steps.filter(s => s.r.do === 'fly')) for (let t = st.start + 1.2; t < st.end - 1.2; t += .1){ const q = W.pose(st.who, t), name = camAt(t);
    const r = f.inView(C.cams[name].at(t), vb => { const ft = P(...W.pos(st.who, t, 0)), g = P(q.x, q.y, W.base), hb = Math.abs(ft[1] - P(...W.pos(st.who, t, 1))[1]);
      return (ft[0] > vb[0] && ft[0] < vb[0] + vb[2] && ft[1] > vb[1] && ft[1] < vb[1] + vb[3]) ? Math.abs(g[1] - ft[1]) / hb : null; });
    if (r != null && r < 1) out.push([+t.toFixed(2), name, +r.toFixed(2)]); }
  return out; }"""


FLY_OVER_POND = """title: Pip flies low past the pond
set: park
cast:
  nana: {from: nana-rose, at: bench.front}
  pip: {from: pip, at: rock.top}
action:
  - {who: nana, do: sit, on: bench.seat}
  - {who: pip, do: fly, to: [100, 60], at: 4, cruise: 2, speed: 30}
  - {who: nana, do: nod, after: prev}
cameras:
  wide: {preset: master}
edits:
  cut: {auto: true, seed: 1}
"""


def test_a_flight_keeps_twice_its_height_off_the_ground(tmp_path, cat):
    """(P55, park 20 s on 537ba0bc) Pip flying low over the pond read as swimming in it. Pip asked to fly from the rock
    with a cruise of 2: mid-flight he keeps at least twice his own height off the ground, so every 0.1 s away from
    take-off and landing (1.2 s round the ends) the cut draws his feet at least his own drawn height above the ground
    under him, and no shot settles for a least-bad angle. Without the floor the cut draws him 0.87 of his height off the
    ground at 5.2 s."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, FLY_OVER_POND)
    assert probs == [], probs
    least = [(s["t0"], s["why"][:90]) for s in ex["cut"] if s["why"].startswith("nothing passed")]
    html = fm.page_html("lo", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        bad = p.pg.evaluate(LOW_JS, ["cut"])
    assert (least, bad) == ([], []), (least, bad[:6])


FLY_PAST_LAMP = """title: Pip flies past the lamp
set: park
cast:
  nana: {from: nana-rose, at: bench.front}
  pip: {from: pip, at: tree1.top}
action:
  - {who: nana, do: sit, on: bench.seat}
  - {who: pip, do: fly, to: bin.top, at: 4}
  - {who: nana, do: nod, after: prev}
cameras:
  wide: {preset: master}
edits:
  cut: {auto: true, seed: 1}
"""


def test_a_flier_is_judged_against_a_pole_s_lantern_every_0_05_s(tmp_path, cat):
    """(P55, park 18 s on 537ba0bc) Pip drawn on the lamp's lantern read as perched. The skim rule judges a prop with
    pieces (the lamp's pole, arm and lantern) piece by piece, and a flight every 0.05 s (a brush past the lantern lasts
    about 0.1 s). Pip flies from tree1 past the lamp to the bin: no moment of the cut skims a prop's top, and no shot is
    least-bad. Judged by the lamp's whole box (a column from the ground to the lantern) the flight's shots were least-bad
    ('pip skims the top of bed1 at 6.4 s'); sampled every 0.1 s the cut drew him on the lantern at 5.9 s."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, FLY_PAST_LAMP)
    assert probs == [], probs
    least = [(s["t0"], s["why"][:90]) for s in ex["cut"] if s["why"].startswith("nothing passed")]
    html = fm.page_html("lp", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        bad = p.pg.evaluate(SKIM_JS, {"clip": "cut"})
    assert (least, bad) == ([], []), (least, bad[:6])


# the closing shot, every 0.25 s: its person's face at least three-quarter on (within 60 degrees of the camera), and no
# tall narrow piece (a trunk, a pole; a tree's trunk taken from its foot and top, not from the pieces it gives the
# edit) running past the head on screen within 0.35 of the head's width (P56)
CLOSE_JS = """([clip, t, ids]) => { const C = window.__COMPILED, W = C.world, f = PM.film; window.__seek(clip, t);
  const name = clip.startsWith('cam:') ? clip.slice(4) : (() => { let n = null; for (const [t0, c] of C.cfg.edits[clip]) if (t >= t0 - 1e-9) n = c; return n; })();
  const c = C.cams[name].at(t), out = [];
  for (const id of ids) if (!W.pose(id, t).off && !f.faceToward(W, id, t, c.yaw, 60)) out.push(['profile', id]);
  return out.concat(f.inView(c, vb => { const res = [], F = W.at(t), ctx = { base: W.base, view: { yaw: YAW, pitch: PITCH }, t };
    const tall = b => { const d = [0, 1, 2].map(k => b[1][k] - b[0][k]); return d[2] >= 12 && d[2] >= 3 * Math.max(d[0], d[1]); };
    const drawn = new Set(window.__SHOWNP.filter(q => !q.actor && q.owner).map(q => q.owner));
    for (const id of ids){ const q = W.pose(id, t); if (q.off) continue;
      const an = W.actors[id].ch.anchors(q, { base: W.base }), r = (an.top[2] - an.head[2]) / 1.25;
      const fp = [[r, 0, 0], [-r, 0, 0], [0, r, 0], [0, -r, 0], [0, 0, r], [0, 0, -r]].map(d => [an.head[0] + d[0], an.head[1] + d[1], an.head[2] + d[2]]).concat([an.eye, an.mouth].filter(Boolean)).map(v => P(...v));
      const xs = fp.map(v => v[0]), ys = fp.map(v => v[1]), m = .05 * (Math.max(...ys) - Math.min(...ys));
      const fb = [Math.min(...xs) - m, Math.min(...ys) - m, Math.max(...xs) + m, Math.max(...ys) + m], mg = .35 * (fb[2] - fb[0]);
      for (const o of drawn){ const inst = W.props[o]; if (inst.cutaway) continue;
        // a tree's trunk as the picture shows it, from the tree's foot half way up to its top (the canopy above), whatever
        // pieces the tree gives the edit (so a tree without pieces is still judged by its trunk: mutation 55b)
        const tp = inst.type === 'tree' ? (inst.anchors(inst.state0 || {}) || {}).top : null;
        const trunk = tp ? [[[tp[0] - 1, tp[1] - 1, W.base], [tp[0] + 1, tp[1] + 1, W.base + .5 * (tp[2] - W.base)]]] : [];
        for (const b of [...trunk, ...(f.placedBuild(W, F, inst, ctx) || { parts: [] }).parts.filter(p => p.box && !p.flat).flatMap(p => p.pieces && p.pieces.length ? p.pieces : [p.box])].filter(tall)){
          const pts = []; for (const x of [0, 1]) for (const y of [0, 1]) for (const z of [0, 1]) pts.push(P(b[x][0], b[y][1], b[z][2]));
          const sx = pts.map(v => v[0]), sy = pts.map(v => v[1]);
          if (Math.min(...sx) < fb[2] + mg && Math.max(...sx) > fb[0] - mg && Math.min(...sy) < fb[1] && Math.max(...sy) > fb[3]) { res.push(['tall', o, id]); break; } } } }
    return res; })); }"""


def _closing(film, spec, ex, ids=None):
    """-> [(t, problem)] over the cut's last shot, every 0.25 s, for its subject (or ids)."""
    last = ex["cut"][-1]; ids = ids or [x for x in (last["subject"] or "").split(" + ") if x]
    html = fm.page_html("cl", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        D = p.pg.evaluate("() => window.__COMPILED.world.duration")
        ts = [round(last["t0"] + .05 + .25 * k, 2) for k in range(int((D - last["t0"] - .1) / .25) + 1)]
        return [(t, x) for t in ts for x in p.pg.evaluate(CLOSE_JS, ["cut", t, ids])]


def test_park_day_closes_on_nana_three_quarter_with_nothing_tall_behind_her_head(cat):
    """(P56, park 34-36 s on 537ba0bc) the closing close of Nana was a profile (her glasses one dark lens at the face's
    edge) with tree1's trunk straight up behind her head. park-day's last shot is Nana, her face within 60 degrees of
    the camera and no trunk or pole past her head within 0.35 of its width, every 0.25 s. At c712560 (before P56) the
    cut closed on auto_closeup_nana_60_inc: profile and tree1 behind her head at 33.97-35.97 s."""
    film = fm.Film(ROOT / "films" / "park-day.yaml")
    spec, probs, ex, steps = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    assert ex["cut"][-1]["subject"] == "nana", ex["cut"][-1]
    bad = _closing(film, spec, ex)
    assert bad == [], bad[:6]


CLOSE_BY_TREE = """title: Nana answers
set: park
cast:
  nana: {from: nana-rose, at: bench.front}
  leo: {from: leo, at: pond.front}
action:
  - {who: nana, do: sit, on: bench.seat}
  - {who: leo, do: say, text: "Can we feed the ducks?", after: prev}
  - {who: nana, do: nod, after: prev}
cameras:
  wide: {preset: master}
edits:
  cut: {auto: true, seed: 1}
"""


def test_nothing_tall_stands_straight_up_behind_a_head(tmp_path, cat):
    """(P56) a tree trunk or a pole drawn straight up behind a head reads as growing out of it. Nana on the bench nods
    to close the film: the closing shot draws no tall narrow piece past her head within 0.35 of its width, and no
    shot is least-bad. Without the rule the cut closes on auto_eye_level_nana_55 with tree1's trunk behind her head
    (4.27-6.27 s)."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, CLOSE_BY_TREE)
    assert probs == [], probs
    least = [(s["t0"], s["why"][:90]) for s in ex["cut"] if s["why"].startswith("nothing passed")]
    bad = [x for x in _closing(film, spec, ex) if x[1][0] == "tall"]
    assert (least, bad) == ([], []), (least, bad[:6])


def test_the_closing_shot_shows_its_person_three_quarter_not_in_profile(tmp_path, cat):
    """(P56) park-day with tree1 moved to the far corner (so no trunk is behind Nana): the closing shot still showed
    her in profile without the rule (auto_closeup_nana_60_inc, 32.64 s on). The person the film ends on faces within
    60 degrees of the camera through the closing shot, every 0.25 s."""
    text = (ROOT / "films" / "park-day.yaml").read_text().replace("\ncameras:", "\nprops:\n  - {id: tree1, at: [12, 190]}\ncameras:", 1)
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, text)
    assert probs == [], probs
    bad = [x for x in _closing(film, spec, ex) if x[1][0] == "profile"]
    assert bad == [], bad[:6]


def test_park_day_closes_on_nana_three_quarter_not_in_profile_or_the_edit_says_so(tmp_path, cat):
    """(P56; mutations 54 and 55c, MISSED at cdc6a6d) in park-day every closing angle that shows Nana in profile also
    shows her face for under half the shot (P50) and the face-best pick (P64) passes it by, so the closing rules could be
    switched off unseen. Here the author pins the closing shot on a side-on camera: the edit keeps it, and must still
    report what the closing shot shows. Measured every 0.25 s (_closing): she is in profile and the lamp stands straight
    up behind her head; the pinned shot's faults name both."""
    text = (ROOT / "films" / "park-day.yaml").read_text().replace("\ncameras:", "\nprops:\n  - {id: tree1, at: [12, 190]}\ncameras:", 1)
    assert text.count("  rise: {preset: crane, who: leo}\n") == 1 and text.count("  cut: {auto: true, seed: 3}") == 1
    text = text.replace("  rise: {preset: crane, who: leo}\n", "  rise: {preset: crane, who: leo}\n  side: {preset: medium, who: nana, turn: 80}\n")
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, text.replace("  cut: {auto: true, seed: 3}", "  cut: {auto: true, seed: 3, pin: [[32.2, side]]}"))
    assert probs == [], probs
    last = ex["cut"][-1]
    assert last["camera"] == "side" and last["subject"] == "nana", (last["t0"], last["camera"], last["subject"])
    seen = {x[1][0] for x in _closing(film, spec, ex)}
    assert {"profile", "tall"} <= seen, f"the pinned side-on close is not measured in profile with the lamp behind her: {seen}: the test proves nothing"
    faults = last.get("faults") or []
    assert any("nana in profile" in f for f in faults), faults
    assert any("stands straight up behind nana's head" in f for f in faults), faults


ENDS_AFTER_A_TALK = """title: Leo and Nana by the bench
set: park
cast:
  nana: {from: nana-rose, at: bench.front}
  leo: {from: leo, at: [100, 140], facing: nana}
  pip: {from: pip, at: rock.top}
action:
  - {who: nana, do: sit, on: bench.seat}
  - {who: nana, do: say, text: "What is that, Leo?", after: prev}
  - {who: leo, do: say, text: "Look, a bird on the rock!", after: prev}
  - {who: pip, do: nod, after: prev}
cameras:
  wide: {preset: master}
edits:
  cut: {auto: true, seed: 1}
"""


def test_a_merged_last_shot_holds_the_film_s_ending_person(tmp_path, cat):
    """(P12, P56; mutation 44) the film ends on Pip's nod, so the last shot is given to the person of the final line,
    Leo; its only clear angles were too close to the shot before, so the edit films both with one camera. That merged
    shot must say it ends on Leo and hold him: its subject is 'leo' and Leo's head is in frame every 0.25 s of it.
    Without the rule the merged row kept the shot before's subject ('nana + leo')."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, ENDS_AFTER_A_TALK)
    assert probs == [], probs
    last = ex["cut"][-1]
    assert "one camera through" in last["why"], last["why"]
    assert last["subject"] == "leo", (last["t0"], last["subject"])
    html = fm.page_html("me", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        D = p.pg.evaluate("() => window.__COMPILED.world.duration")
        out = [round(last["t0"] + .05 + .25 * k, 2) for k in range(int((D - last["t0"] - .1) / .25) + 1)]
        frs = [(t, p.pg.evaluate(FRAME_JS, ["cut", t])) for t in out]
        out = [t for t, fr in frs if not _in_frame(fr["actors"]["leo"]["head"] * 2, fr["vb"])]
    assert out == [], out[:6]


# ---------- life and looks (lane L: src/life/, src/looks/, src/ease.js; docs/architecture.md "Life and looks") ----------
LIFE_REF = FIX / "life-unchanged.json"
LIFE_TIMES = {"tea-time": [1, 5, 9.7, 14, 19.3], "park-day": [2, 9, 18], "street-corner": [3, 12, 24], "miras-letter": [2, 7, 11]}


def _picture_hashes(film_path: Path, cat, times, clips=("cut",)) -> dict:
    """sha256 of exactly what each frame draws (the art SVG and the overlay HTML) at these times of these clips."""
    film = fm.Film(film_path)
    spec, probs, _, _ = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    html = fm.page_html("h", fm.plugin_files(film.plugins), film.library, spec, True)
    out = {}
    with fm.Page(html) as p:
        for clip in clips:
            for t in times:
                s = p.pg.evaluate("""([n, t]) => { window.__seek(n, t); const o = document.getElementById('pm-over');
                  return document.getElementById('fdefs').innerHTML + document.getElementById('art').innerHTML + '|' + (o ? o.innerHTML : ''); }""", [clip, t])
                out[f"{clip}@{t}"] = hashlib.sha256(s.encode()).hexdigest()
        assert not p.errors, p.errors
    return out


def test_old_films_draw_the_same_picture_without_life_or_look(cat):
    """(L0) Life and looks change nothing unless a film asks: the four example films draw byte-identical frames (the SVG
    and the overlay) to the ones recorded at ff33ee8 (re-recorded on integrate at 1619c8b, the tree before the life merge, after lane-park changed these films on purpose), before src/life, src/looks and src/ease.js existed. LIFE_REFS=1
    rewrites tests/films/life-unchanged.json (only after looking at the frames: another lane may change a picture)."""
    import os
    got = {name: _picture_hashes(ROOT / "films" / f"{name}.yaml", cat, ts) for name, ts in LIFE_TIMES.items()}
    if os.environ.get("LIFE_REFS") == "1" or not LIFE_REF.is_file():
        LIFE_REF.write_text(json.dumps(got, indent=1) + "\n")
        pytest.skip("written tests/films/life-unchanged.json")
    ref = json.loads(LIFE_REF.read_text())
    diff = [(n, k) for n in ref for k in ref[n] if got.get(n, {}).get(k) != ref[n][k]]
    assert diff == [], f"frames changed with no life:/look: in the film: {diff}"


def _life_page(tmp_path, text, cat=None):
    """check a film written from text (cat=None: the catalogue includes the film's own plugins) -> (film, Page)."""
    f = tmp_path / "film.yaml"
    f.write_text(text)
    film = fm.Film(f)
    spec, probs, _, _ = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    return film, fm.Page(fm.page_html("life", fm.plugin_files(film.plugins), film.library, spec, True))


def _with_life(life_yaml: str, base: str = None) -> str:
    base = base or BASE
    return base.replace("cast:\n", f"life: {life_yaml}\ncast:\n", 1)


# the times each blink starts (pose.blink rising from 0), how long each lasts, and the eyes drawn shut / open
BLINKS_JS = """(id) => { const W = window.__COMPILED.world, out = []; let on = null;
  for (let t = 0; t <= W.duration; t += .01){ const b = W.pose(id, +t.toFixed(2)).blink || 0;
    if (b > 0 && on == null) on = t; if (b === 0 && on != null){ out.push([+on.toFixed(2), +(t - on).toFixed(2)]); on = null; } }
  return out; }"""


def test_life_blink_is_seeded_short_and_shuts_the_eyes(tmp_path, cat):
    """(L1) life blink: one blink every 2-5 s (seeded per actor: the same film blinks the same way every time, two actors
    differently), each under 0.16 s; the face draws the eyes squashed, then as a lid line, and open again after."""
    film, page = _life_page(tmp_path, _with_life("{blink: {every: [2, 5], on_turn: 0}}"), cat)
    with page as p:
        a = p.pg.evaluate(BLINKS_JS, "ana")
        b = p.pg.evaluate(BLINKS_JS, "ben")
        a2 = p.pg.evaluate("() => { window.__COMPILED.world._memo.clear(); return 0; }") or p.pg.evaluate(BLINKS_JS, "ana")
        eyes = p.pg.evaluate("""() => { const W = window.__COMPILED.world, a = W.actors.ana; let tb = null;
          for (let t = 1; t < W.duration; t += .01){ if ((W.pose('ana', +t.toFixed(2)).blink || 0) > .9){ tb = +t.toFixed(2); break; } }
          const count = (t, yaw) => { setView(yaw, 15); const d = a.ch.draw(W.pose('ana', t), { base: W.base, t });
            return [(d.svg.match(/<circle [^>]*fill="#231e16"/g) || []).length, (d.svg.match(/fill="none" stroke="#231e16" style="stroke-width:/g) || []).length]; };
          let yaw = 0; for (let y = 0; y < 360; y += 10) if (count(tb - .3, y)[0] > count(tb - .3, yaw)[0]) yaw = y;   // the view that sees most of her eyes
          return { tb, yaw, out: [[tb - .3, 'open'], [tb, 'shut'], [tb + .3, 'open again']].map(([t, n]) => [n, ...count(t, yaw)]) }; }""")
    assert len(a) >= 2, f"ana blinked {len(a)} times in {film.duration:.1f} s"
    gaps = [round(y[0] - x[0], 2) for x, y in zip(a, a[1:])]
    assert all(1.95 <= g <= 5.05 for g in gaps), gaps
    assert all(d <= .16 for _, d in a + b), a + b
    assert a == a2, "the same film blinked differently the second time"
    assert [x[0] for x in a] != [x[0] for x in b], "two actors blink at the same moments"
    rows = {n: (c, l) for n, c, l in eyes["out"]}
    assert rows["open"][0] >= 1 and rows["open again"][0] == rows["open"][0], eyes
    assert rows["shut"][0] == 0 and rows["shut"][1] == rows["open"][0], f"at the height of a blink the eyes are not lids: {eyes}"
    assert rows["open"][1] == 0, eyes


def test_life_blink_on_a_head_turn(tmp_path, cat):
    """(L1) blink on_turn: a head turning more than on_turn degrees blinks once more, as it turns; with on_turn 0 those
    extra blinks are gone and only the seeded ones stay."""
    _, page = _life_page(tmp_path, _with_life("{blink: {every: [9, 9], on_turn: 30}}"), cat)
    with page as p:
        turn = p.pg.evaluate(BLINKS_JS, "ana")
        dirs = p.pg.evaluate("""(ts) => { const W = window.__COMPILED.world, d = t => { const p = W.pose('ana', t);
            return p.lookAt ? Math.atan2(p.lookAt[1] - p.y, p.lookAt[0] - p.x) : p.h; };
          return ts.map(t => { let m = 0; for (let k = 0; k <= 8; k++){ const a = d(t - .1 + k * .05), b = d(t - .1 + k * .05 + .25);
            m = Math.max(m, Math.abs(Math.atan2(Math.sin(a - b), Math.cos(a - b))) * 180 / Math.PI); } return +m.toFixed(1); }); }""", [x[0] for x in turn])
    _, page = _life_page(tmp_path, _with_life("{blink: {every: [9, 9], on_turn: 0}}"), cat)
    with page as p:
        plain = p.pg.evaluate(BLINKS_JS, "ana")
    extra = [x for x in turn if x not in plain]
    assert extra, f"no blink on any turn: {turn} vs {plain}"
    assert all(dirs[turn.index(x)] > 30 for x in extra), list(zip(turn, dirs))


def test_life_breathe_lifts_the_chest_and_no_life_stays_still(tmp_path, cat):
    """(L2) life breathe: standing still, the head rises and falls with each breath (the torso honours pose.breathe);
    the same film with no life holds the head at one height."""
    probe = """() => { const W = window.__COMPILED.world, a = W.actors.ben, zs = [];
      for (let t = 4; t < 7.6; t += .1){ const q = W.pose('ben', t); zs.push(a.ch.anchors(q, { base: W.base }).head[2]); }
      return zs; }"""
    _, page = _life_page(tmp_path, _with_life("{breathe: .5}"), cat)
    with page as p:
        live = p.pg.evaluate(probe)
    _, page = _life_page(tmp_path, BASE, cat)
    with page as p:
        still = p.pg.evaluate(probe)
    d = [x - y for x, y in zip(live, still)]               # what breathing adds to the head's height, over one breath
    assert max(d) > .05 and min(d) < -.05 and max(d) - min(d) < .8, [round(x, 3) for x in d]
    _, page = _life_page(tmp_path, _with_life("{breathe: .5}").replace("  ben: {from: leo}", "  ben: {from: leo, life: false}"), cat)
    with page as p:
        assert p.pg.evaluate(probe) == still, "life: false on a cast member still breathes"


def test_life_one_more_life_plugin_is_one_file(tmp_path):
    """(L3) Adding a life motion needs one file: a plugin dropped in through the film's plugins: list is listed, takes its
    scalar from YAML, and runs every frame; a wrong life name is an error naming the valid ones."""
    (tmp_path / "sway.js").write_text("""PM.define('life', 'sway', { doc: 'nods a little', params: { amount: .2 }, scalar: 'amount',
      apply(c, pose, t){ pose.nod = c.amount; } });""")
    text = BASE.replace("title: Two friends", "title: Two friends\nplugins: [sway.js]", 1).replace("  ana: {from: ada}", "  ana: {from: ada, life: {sway: .4}}", 1)
    _, page = _life_page(tmp_path, text)
    with page as p:
        r = p.pg.evaluate("() => [window.__COMPILED.world.pose('ana', 3).nod, window.__COMPILED.world.pose('ben', 3).nod, PM.list('life')]")
    assert r[0] == .4 and r[1] == 0 and "sway" in r[2], r
    f = tmp_path / "bad.yaml"
    f.write_text(BASE.replace("  ana: {from: ada}", "  ana: {from: ada, life: {blnk: true}}", 1))
    film = fm.Film(f)
    _, probs, _, _ = fm.check_film(film, measure=False)
    assert probs and "blnk" in probs[0] and "blink" in probs[0], probs


MOOD_FILM = BASE.replace('{who: ana, do: say, text: "Morning!", to: ben}', '{id: hi, who: ana, do: say, text: "Morning!", to: ben, mood: surprised, mood_in: .6}', 1)


def test_life_mood_blends_into_and_out_of_a_line(tmp_path, cat):
    """(L4/L5) A say with mood_in: switches the speaker's mood blending on by itself: the face's weights move from her own
    mood to the line's over mood_in seconds (halfway in the middle, never a snap), hold, and blend back after the line;
    the face is drawn from the weights (a 50/50 face's brows sit between the two moods'), and one-hot weights draw the
    very same face as the plain mood."""
    _, page = _life_page(tmp_path, MOOD_FILM, cat)
    with page as p:
        r = p.pg.evaluate("""() => { const W = window.__COMPILED.world, s = W.steps.find(x => x.r.id === 'hi'), w = t => (W.pose('ana', t).moodW || {}).surprised;
          return { t0: s.start, t1: s.start + s.dur, before: w(s.start - .1), q: w(s.start + .15), mid: w(s.start + .3), late: w(s.start + .45), full: w(s.start + .7),
                   end: w(s.start + s.dur - .05), back: w(s.start + s.dur + .7), mood: W.pose('ana', s.start + .7).mood, ben: W.pose('ben', s.start + .7).moodW || null,
                   drawn: (() => { const q = W.pose('ana', s.start + .7), a = W.actors.ana, d = x => a.ch.draw(x, { base: W.base, t: q.t }).svg;
                     let n = 0; for (let y = 0; y < 360; y += 30){ setView(y, 15); if (d(q) !== d(Object.assign({}, q, { moodW: undefined, mood: undefined }))) n++; } return n; })() }; }""")
        face = p.pg.evaluate("""() => { setView(45, 20); const HB = CAST.basis(Math.PI / 4, 0), hc = [0, 0, 30], f = o => CAST.face(hc, HB, 4, o);
          const brow = svg => { const m = [...svg.matchAll(/<path d="M([-\\d.]+) ([-\\d.]+)[LQ][^"]*" fill="none" stroke="#2a1d16"/g)]; return m.length ? +m[0][2] : null; };
          const one = m => ({ happy: 0, neutral: 0, sad: 0, surprised: 0, [m]: 1 });
          return { same: f({ mood: 'happy' }) === f({ mood: 'happy', moodW: one('happy') }) && f({ mood: 'sad' }) === f({ mood: 'happy', moodW: one('sad') }),
                   happy: brow(f({ mood: 'happy', browCol: '#2a1d16' })), sur: brow(f({ mood: 'surprised', browCol: '#2a1d16' })),
                   half: brow(f({ mood: 'happy', browCol: '#2a1d16', moodW: { happy: .5, neutral: 0, sad: 0, surprised: .5 } })) }; }""")
    assert r["before"] == 0 and r["full"] == 1 and r["end"] == 1 and r["back"] == 0, r
    assert 0 < r["q"] < r["mid"] < r["late"] < 1 and .35 < r["mid"] < .65, r
    assert r["mood"] == "surprised" and r["ben"] is None, r
    assert r["drawn"], "the drawn face ignores the mood weights"
    assert face["same"], "one-hot weights draw a different face from the plain mood"
    assert face["happy"] != face["sur"] and abs(face["half"] - (face["happy"] + face["sur"]) / 2) < .15, face


FACE_MEASURE_JS = fmz.FACE_MEASURE_JS          # bin/film_measure.py: shared with the gate (src/checks/brow_mood.py)


def test_faces_do_not_frown_on_happy_or_neutral_lines(tmp_path, cat):
    """(F1) A happy or neutral face never reads as a frown, from any camera the films use (yaw all round, eye level to the
    47 degree high two-shot), talking or not: measured on the drawn face in its own screen frame (the head's up as
    drawn). Each brow's inner end (nearer the nose) is not below its outer end (the resting brow read as angry: Mira
    "Hello, Sam!", Nana "Listen to that rain.", Ada "Fresh bread for the bench!", Bo "Then we are ready for anything!"),
    and the mouth's corners are not below its middle (the open talking mouth of a happy line turned its corners down).
    A sad brow is raised at the inner end (worried), never pulled down (angry)."""
    _, page = _life_page(tmp_path, BASE, cat)
    with page as p:
        fmz.install(p.pg)
        m = p.pg.evaluate(FACE_MEASURE_JS, {"moods": ["happy", "neutral", "sad"]})
    for k in ("happy", "neutral", "happy:talk", "neutral:talk"):
        assert m[k]["n"] > 100, (k, m[k])
        assert m[k]["brow"] >= fmz.BROW_MIN, f"{k}: a brow's inner end drops below its outer end (reads angry): {m[k]}"
        # on the screen too (round 9, fk3): a three-quarter face from a high camera drew the inner end lower there
        assert m[k]["browScreen"] >= fmz.BROW_MIN, f"{k}: a brow's inner end is lower on the screen (reads angry): {m[k]}"
        # with a margin: its small inner lift holds on the screen from every view (face frame only: happy +0.003, neutral -0.03)
        assert m[k]["browScreen"] > .03, f"{k}: the brow's inner lift is lost on the screen: {m[k]}"
        # and arched (the middle up): a straight bar low on the eye read stern at film size (round 9: six frown lines)
        assert m[k]["arch"] > .03, f"{k}: the brow is not arched (a level bar reads stern): {m[k]}"
        assert m[k]["mouth"] >= fmz.MOUTH_MIN, f"{k}: the mouth's corners turn down (reads as a frown): {m[k]}"
    assert m["happy"]["mouth"] > .03, f"a happy closed mouth does not smile: {m['happy']}"
    assert m["happy:talk"]["mouth"] > .005, f"a happy talking mouth does not lift its corners: {m['happy:talk']}"
    for k in ("sad", "sad:talk"):
        assert m[k]["brow"] > .1, f"{k}: a sad brow is not raised at its inner end (worried): {m[k]}"


def test_say_mood_reaches_the_face_without_life(tmp_path, cat):
    """(fk3, round 9) A say's mood: reaches the drawn face with no life: block: human.js drew look.mood only, so a line
    said sad or surprised drew the cast member's resting mood. During the line the face is the line's mood; after it the
    resting one again."""
    text = BASE.replace('text: "Morning!", to: ben}', 'text: "Morning!", to: ben, mood: sad}')
    _, page = _life_page(tmp_path, text, cat)
    with page as p:
        r = p.pg.evaluate("""() => { const W = window.__COMPILED.world, s = W.steps.find(x => x.r.who === 'ana' && x.def.__name === 'say');
          const a = W.actors.ana, drawn = q => { let m = null; window.__FACE_TAP = (hc, HB, r, o) => { m = m || o.mood; };
            try { a.ch.draw(q, { base: W.base, t: q.t }); } finally { window.__FACE_TAP = null; } return m; };
          setView(0, 20); const mid = W.pose('ana', s.start + s.dur / 2), after = W.pose('ana', s.start + s.dur + 1);
          return { mood: mid.mood, line: drawn(mid), back: drawn(after) }; }""")
    assert r["mood"] == "sad", r
    assert r["line"] == "sad", f"the line's mood does not reach the face: {r}"
    assert r["back"] == "happy", r


def test_life_mood_follows_every_line_with_life_on(tmp_path, cat):
    """(L4) With life: {mood: ...} the face follows a line's mood: (blended over blend seconds); without life the old
    films keep drawing look.mood (docs/gaps.md L4: the lead decides whether to switch it on everywhere)."""
    text = _with_life("{mood: .2}", BASE.replace('text: "Shall we sit?", to: ana', 'text: "Shall we sit?", to: ana, mood: sad', 1))
    _, page = _life_page(tmp_path, text, cat)
    with page as p:
        r = p.pg.evaluate("""() => { const W = window.__COMPILED.world, s = W.steps.find(x => x.who === 'ben' && x.r.do === 'say');
          return [W.pose('ben', s.start + .1).moodW.sad, W.pose('ben', s.start + .5).moodW.sad, W.pose('ben', s.start - .5).moodW.sad]; }""")
    assert 0 < r[0] < 1 and r[1] == 1 and r[2] == 0, r


def test_ease_every_name_starts_at_0_ends_at_1_and_has_its_shape(cat):
    """(L6) src/ease.js: every named ease starts at 0 and ends at exactly 1; linear, smooth and cubic never pass 1; back
    and spring do (overshoot) and the spring is at rest by the end; cubic-bezier(0, 0, 1, 1) is linear; a wrong name is
    an error that lists the right ones."""
    with fm.Page(fm.page_html("ease", fm.plugin_files(), {}, None, False)) as p:
        r = p.pg.evaluate("""() => { const out = {}; for (const n of [...PM.EASES, 'cubic-bezier(0, 0, 1, 1)', 'cubic-bezier(.3, 1.6, .6, 1)']){
            const f = PM.film.easeOf(n), ks = Array.from({ length: 101 }, (_, i) => i / 100), v = ks.map(f);
            out[n] = { f0: f(0), f1: f(1), max: Math.max(...v), min: Math.min(...v), mono: v.every((x, i) => !i || x >= v[i - 1] - 1e-12),
                       tail: Math.max(...v.slice(90).map(x => Math.abs(x - 1))), half: f(.5) }; }
          let err = ''; try { PM.film.easeOf('sprng'); } catch (e) { err = e.message; }
          return { out, err, same: PM.film.easeOf(null)(.3) === ease(.3) }; }""")
    o = r["out"]
    assert all(v["f0"] == 0 and v["f1"] == 1 for v in o.values()), o
    for n in ("linear", "smooth", "cubic", "cubic-in", "cubic-out"):
        assert o[n]["mono"] and o[n]["max"] <= 1, (n, o[n])
    assert o["back"]["max"] > 1.05 and o["spring"]["max"] > 1.1 and o["spring"]["tail"] < .05, (o["back"], o["spring"])
    assert o["spring"]["min"] >= 0 and not o["spring"]["mono"], o["spring"]
    assert abs(o["cubic-bezier(0, 0, 1, 1)"]["half"] - .5) < 1e-6 and o["cubic-bezier(.3, 1.6, .6, 1)"]["max"] > 1, o
    assert "sprng" in r["err"] and "did you mean 'spring'" in r["err"] and "cubic-bezier" in r["err"], r["err"]
    assert r["same"], "no ease must be the engine's own in-out"


EASED = BASE.replace("  - {who: ana, do: wave, to: ben}", """  - {id: tw, who: ana, do: turn, to: 0, ease: back, dur: 1}
  - {id: wv, who: ana, do: wave, ease: spring}
  - {id: lk, who: ben, do: look, at: stop, ease: linear, dur: 1}
  - {id: aw, do: set, what: bakery.awning, to: 0, dur: 1, ease: linear, after: tw}""", 1).replace(
    "  close: {preset: closeup, who: ana}", "  close: {preset: closeup, who: ana}\n  hand: {keys: [{t: 0, yaw: 20, pitch: 30, c: bench.front, e: 60}, {t: 4, yaw: 100, pitch: 30, c: bench.front, e: 60, ease: linear}]}", 1)


def test_ease_on_turn_wave_look_set_and_camera_keys(tmp_path, cat):
    """(L6) ease: on an action or a camera key changes how it moves: a turn with back passes its heading and comes back;
    a wave with spring raises the arm past full and settles; a look with an ease moves the gaze over dur instead of at
    once; a set with linear is exactly a quarter of the way at a quarter of its time, and so is a camera key with linear
    (the default in-out is at 1/8 there; at half time both are at 1/2, which proved nothing: mutations L7d, L7e MISSED)."""
    _, page = _life_page(tmp_path, EASED, cat)
    with page as p:
        r = p.pg.evaluate("""() => { const W = window.__COMPILED.world, S = id => W.steps.find(x => x.r.id === id), d = Math.PI / 180;
          const tw = S('tw'), wv = S('wv'), lk = S('lk'), aw = S('aw'), h1 = 0;
          const hs = Array.from({ length: 41 }, (_, i) => Math.atan2(Math.sin(W.pose('ana', tw.start + i * tw.dur / 40).h - h1), Math.cos(W.pose('ana', tw.start + i * tw.dur / 40).h - h1)) / d);
          const h0 = hs[0], past = hs.some(h => Math.sign(h) !== Math.sign(h0) && Math.abs(h) > 1);
          const waves = Array.from({ length: 40 }, (_, i) => W.pose('ana', wv.start + wv.dur * i / 40).wave);
          const head = t => { const q = W.pose('ben', t); return q.lookAt; }, end = head(lk.start + 1.2), mid = head(lk.start + .5), st = head(lk.start + .02);
          const cam = window.__COMPILED.cams.hand.at(1).yaw;
          return { past, end: hs[40], wmax: Math.max(...waves), wend: W.pose('ana', wv.start + wv.dur).wave,
                   look: [mid && end ? Math.hypot(mid[0] - end[0], mid[1] - end[1]) : null, st && end ? Math.hypot(st[0] - end[0], st[1] - end[1]) : null],
                   quarter: W.state('bakery', aw.start + .25).awning, cam }; }""")
    assert r["past"] and abs(r["end"]) < .5, r
    assert r["wmax"] > 1.05 and r["wend"] < .01, r
    assert r["look"][0] > 1 and r["look"][1] > r["look"][0], r
    assert abs(r["quarter"] - .75) < 1e-9, r          # linear: a quarter of the way (the default in-out: 0.875)
    assert abs(r["cam"] - 40) < 1e-6, r              # linear: a quarter of 20 -> 100 degrees (in-out: 30)


def test_ease_a_wrong_name_is_a_check_error_naming_the_right_ones(tmp_path, cat):
    probs, *_ = check_text(tmp_path, BASE.replace("{who: ana, do: wave, to: ben}", "{who: ana, do: wave, to: ben, ease: bonce}", 1), cat)
    assert probs and "bonce" in probs[0] and "spring" in probs[0] and "back" in probs[0], probs


JUMPY = BASE.replace("  - {who: ana, do: wave, to: ben}", """  - {who: ana, do: walk, to: stop.front}
  - {id: plain, who: ana, do: jump, height: 8}
  - {id: hop, who: ana, do: jump, height: 8, anticipate: .3, squash: .6, settle: spring}
  - {id: sits, who: ben, do: sit, on: bench.seat, dip: true, after: prev}""", 1)


def test_jump_anticipates_squashes_and_settles_and_sit_dips(tmp_path, cat):
    """(L8) jump with anticipate:, squash:, settle: crouches first (the hips drop, still on the ground), springs up, lands
    squashed and settles through a stretch back to standing, in anticipate + air + 0.6 s; a jump without them is the
    plain arc of the same length as before. sit with dip: sinks into the seat as it lands, then comes back up."""
    _, page = _life_page(tmp_path, JUMPY, cat)
    with page as p:
        r = p.pg.evaluate("""() => { const W = window.__COMPILED.world, S = id => W.steps.find(x => x.r.id === id), a = W.actors.ana;
          const hip = (id, t) => W.actors[id].ch.anchors(W.pose(id, t), { base: W.base }).hip[2], pl = S('plain'), hp = S('hop'), si = S('sits');
          const stand = hip('ana', hp.end + .5), q = t => W.pose('ana', t).squash || 0;
          const land = hp.start + .3 + .7, sq = Array.from({ length: 31 }, (_, i) => q(land + i * .02));
          const seat = hip('ben', si.end - .72), dips = Array.from({ length: 36 }, (_, i) => hip('ben', si.end - .7 + i * .02));
          return { plainDur: pl.dur, plainSq: Array.from({ length: 15 }, (_, i) => q(pl.start + i * .05)).some(v => v !== 0), dur: hp.dur,
                   crouchJump: W.pose('ana', hp.start + .28).jump, crouchDrop: stand - hip('ana', hp.start + .28), air: W.pose('ana', hp.start + .3 + .35).jump,
                   landSq: q(land + .001), minSq: Math.min(...sq), endSq: q(hp.end + .01), standAgain: Math.abs(hip('ana', hp.end + .01) - hip('ana', hp.end + .5)),
                   seatDip: seat - Math.min(...dips), seatBack: Math.abs(hip('ben', si.end + .01) - seat) }; }""")
    assert r["plainDur"] == .7 and not r["plainSq"], r
    assert abs(r["dur"] - (.3 + .7 + .6)) < 1e-9, r
    assert r["crouchJump"] == 0 and r["crouchDrop"] > 1, r
    assert r["air"] > 7, r
    assert r["landSq"] > .5 and r["minSq"] < -.05 and r["endSq"] == 0 and r["standAgain"] < 1e-6, r
    assert r["seatDip"] > .3 and r["seatBack"] < 1e-3, r          # leo is a child: 0.3 x 0.22 x his leg = 0.5 units


LOOKS = BASE.replace("title: Two friends", "title: Two friends\nlook: storybook", 1)
ART_JS = """([n, t]) => { window.__seek(n, t); return [document.getElementById('art').innerHTML, document.getElementById('fig').getAttribute('viewBox'),
  document.querySelector('#hand feTurbulence').getAttribute('seed'), document.querySelector('#hand feDisplacementMap').getAttribute('scale')]; }"""


def _art(p, clip, t) -> dict:
    """one frame, summed up small: the drawn SVG's hash and colours, the view box, the hand filter's seed and bend. A
    failing assert on the whole SVG (hundreds of kB) made pytest diff it for over 90 minutes (mutation L11 VOID twice)."""
    svg, vb, seed, scale = p.pg.evaluate(ART_JS, [clip, t])
    return {"sha": hashlib.sha256(svg.encode()).hexdigest()[:16], "cols": set(c.lower() for c in re.findall(r"#[0-9a-fA-F]{6}\b", svg)),
            "vb": vb, "seed": seed, "scale": scale}


def test_look_storybook_draws_on_twos_boils_and_repaints(tmp_path, cat):
    """(L9-L11) look: storybook: everything that moves holds each drawing for 1/12 s (two frames at 24) while a moving
    camera stays smooth; the hand filter's noise changes every 3 frames (boil) and bends lines further (wobble); the
    engine's ink and shadow colours are replaced by the look's. The same film without look: moves every frame."""
    _, page = _life_page(tmp_path, LOOKS, cat)
    with page as p:
        a, b, c = (_art(p, "cam:wide", t) for t in (1.0, 1.04, 1.09))
        m1, m2 = (_art(p, "cam:close", t) for t in (1.0, 1.04))
        seeds = [_art(p, "cam:wide", t)["seed"] for t in (1.0, 1.04, 1.13, 1.17, 1.25)]
    _, page = _life_page(tmp_path, BASE, cat)
    with page as p:
        x, y = (_art(p, "cam:wide", t) for t in (1.0, 1.04))
    assert x["sha"] != y["sha"], "the test film does not move at 1.0-1.04 s: it proves nothing"
    assert a["sha"] == b["sha"] and b["sha"] != c["sha"], "storybook does not hold a drawing for two frames"
    assert m1["vb"] != m2["vb"], "the camera stepped with the drawings (a following camera must stay smooth)"
    assert seeds[0] == seeds[1] != seeds[2] == seeds[3] != seeds[4], seeds
    assert float(a["scale"]) > float(x["scale"]) * 1.5, (a["scale"], x["scale"])
    repainted = "#231e16" not in a["cols"] and "#41538f" not in a["cols"] and "#4a2f1f" in a["cols"]
    assert repainted, "the ink and shadow were not repainted"
    assert "#231e16" in x["cols"] and "#41538f" in x["cols"]


def test_look_on_twos_shows_a_line_s_bubble_from_its_first_frame(tmp_path, cat):
    """(docs/gaps.md V3) demo-life had no bubble for Mira's "What news?" at 12.58 s: the line starts at 12.53 s, and a
    look on twos handed the overlay the held drawing's time (12.5 s), before the line. A bubble belongs to the line's
    own time: in a storybook film a line starting between two drawings shows its bubble 0.02 s in."""
    text = LOOKS.replace('{who: ana, do: say, text: "Morning!", to: ben}', '{who: ana, do: say, text: "Morning!", to: ben, delay: .03}', 1)
    assert text != LOOKS
    _, page = _life_page(tmp_path, text, cat)
    with page as p:
        lines = p.pg.evaluate("() => window.__COMPILED.world.lines.map(l => [l.who, l.t0])")
        off = [(w, t0) for w, t0 in lines if math.floor((t0 + .02) * 12 + 1e-6) / 12 < t0]
        assert off, ("no line starts between two drawings: the test proves nothing", lines)
        missing = []
        for who, t0 in off:
            p.pg.evaluate("([n, t]) => window.__seek(n, t)", ["cut", t0 + .02])
            shown = p.pg.evaluate("() => [...document.querySelectorAll('#pm-over .pm-b')].map(b => b.dataset.who)")
            if who not in shown:
                missing.append((who, round(t0, 3), shown))
    assert missing == [], missing


def test_look_one_more_look_is_one_file_and_a_wrong_name_lists_the_looks(tmp_path):
    """(L12) A look is one file: a plugin through plugins: with a full grey tint turns every colour of the frame grey;
    look: {preset: crisp, twos: 12} changes a preset's setting; a wrong name is an error naming the looks."""
    (tmp_path / "grey.js").write_text("PM.define('look', 'grey', { doc: 'all grey', params: { twos: 0, boil: 0, fps: 24, wobble: 1, palette: { tint: ['#808080', 1] } } });")
    text = BASE.replace("title: Two friends", "title: Two friends\nplugins: [grey.js]\nlook: grey", 1)
    _, page = _life_page(tmp_path, text)
    with page as p:
        cols = _art(p, "cam:wide", 3)["cols"]
    assert cols == {"#808080"}, sorted(cols)[:8]
    _, page = _life_page(tmp_path, BASE.replace("title: Two friends", "title: Two friends\nlook: {preset: crisp, twos: 12}", 1))
    with page as p:
        a, b = (_art(p, "cam:wide", t)["sha"] for t in (1.0, 1.04))
    assert a == b, "look: {preset: crisp, twos: 12} did not draw on twos"
    f = tmp_path / "bad.yaml"
    f.write_text(BASE.replace("title: Two friends", "title: Two friends\nlook: storybok", 1))
    _, probs, _, _ = fm.check_film(fm.Film(f), measure=False)
    assert probs and "storybok" in probs[0] and "storybook" in probs[0] and "crisp" in probs[0], probs


KEYED = BASE.replace("  - {who: ana, do: wave, to: ben}", """  - {who: ana, do: wave, to: ben}
  - {id: kn, who: ana, do: keys, track: {nod: [[0, 0], [.4, 1, linear], [1, 0, back]], squash: [[0, 0], [.5, .4]]}}""", 1)


def test_keys_action_keys_a_pose_with_an_ease_per_key(tmp_path, cat):
    """(L13) do: keys is the escape hatch for a motion no action has: track: {POSE_KEY: [[t, value, ease?], ...]} moves
    each pose key from key to key along the ease of the key it moves into (default smooth); the step lasts until its last
    key, and the last value holds after it. The drawn body follows (a keyed squash drops the hips). A key that is not a
    keyable pose key, or times that go backwards, are check errors naming the right ones."""
    _, page = _life_page(tmp_path, KEYED, cat)
    with page as p:
        r = p.pg.evaluate("""() => { const W = window.__COMPILED.world, s = W.steps.find(x => x.r.id === 'kn'), q = t => W.pose('ana', s.start + t);
          const hip = t => W.actors.ana.ch.anchors(q(t), { base: W.base }).hip[2];
          const back = Array.from({ length: 31 }, (_, i) => q(.4 + i * .02).nod);
          return { dur: s.dur, n0: q(0).nod, n2: q(.2).nod, n4: q(.4).nod, nmin: Math.min(...back), nend: q(1).nod, nafter: q(1.5).nod,
                   sq: q(.125).squash, sqend: q(.5).squash, sqafter: q(2).squash, before: W.pose('ana', s.start - .05).squash || 0,
                   drop: hip(-.05) - hip(.5) }; }""")
    assert abs(r["dur"] - 1) < 1e-9, r
    assert r["n0"] == 0 and abs(r["n2"] - .5) < 1e-9 and abs(r["n4"] - 1) < 1e-9, r      # linear into the .4 key: half way at .2
    assert r["nmin"] < -.02 and abs(r["nend"]) < 1e-9 and abs(r["nafter"]) < 1e-9, r     # back into the last key: past 0, then on it
    assert abs(r["sq"] - .4 * .125) < 1e-9, r                                            # smooth (core ease, the default) at a quarter: 0.125
    assert abs(r["sqend"] - .4) < 1e-9 and abs(r["sqafter"] - .4) < 1e-9 and r["before"] == 0, r
    assert r["drop"] > .3, r
    for old, new, words in (("nod: [[0, 0]", "nodd: [[0, 0]", ["'nodd'", "nod", "squash"]),
                            ("[.4, 1, linear]", "[1.2, 1, linear]", ["backwards"]),
                            ("[.4, 1, linear]", "[.4, 1, bonce]", ["bonce", "spring"])):
        probs, *_ = check_text(tmp_path, KEYED.replace(old, new, 1), cat)
        assert probs and all(w in probs[0] for w in words), (words, probs)


def test_demo_life_shows_every_feature(cat):
    """(L0-L13) films/demo-life.yaml is the demo of lane L: it checks clean, and each feature is live in it, measured on
    the compiled world and the drawn frame: both blink, both breathe (the head moves while standing), Mira's face blends
    into surprise over her first line, Leo's spring wave overshoots, his jump crouches first and lands squashed, Mira's
    hand-keyed bob nods, and the frame is drawn in the storybook look (warm ink, held on twos)."""
    film = fm.Film(ROOT / "films" / "demo-life.yaml")
    spec, probs, _, _ = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    with fm.Page(fm.page_html("demo", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        r = p.pg.evaluate("""(BL) => { const W = window.__COMPILED.world, S = id => W.steps.find(x => x.r.id === id), q = (id, t) => W.pose(id, t);
          const blinks = id => eval(BL)(id).length, hi = S('hi'), wv = S('wave'), jp = S('jump'), kb = W.steps.find(x => x.r.do === 'keys');
          const range = (id, t0, t1) => { const v = []; for (let t = t0; t < t1; t += .1) v.push(q(id, t).breathe || 0); return Math.max(...v) - Math.min(...v); };
          return { blinks: [blinks('mira'), blinks('leo')], breathe: [range('mira', 0, 3), range('leo', jp.end + .1, jp.end + 3)],
                   mood: [(q('mira', hi.start - .05).moodW || {}).surprised || 0, q('mira', hi.start + .3).moodW.surprised, q('mira', hi.start + .7).moodW.surprised],
                   wave: Math.max(...Array.from({ length: 40 }, (_, i) => q('leo', wv.start + wv.dur * i / 40).wave || 0)),
                   crouch: q('leo', jp.start + .25).squash, jumpAt: q('leo', jp.start + .25).jump, land: q('leo', jp.start + .3 + .7 + .01).squash,
                   bob: Math.max(...Array.from({ length: 10 }, (_, i) => q('mira', kb.start + i * .1).nod || 0)) }; }""", BLINKS_JS)
        a, b = (_art(p, "cam:wide", t) for t in (1.0, 1.04))
    assert all(n >= 2 for n in r["blinks"]), r
    assert all(x > .1 for x in r["breathe"]), r
    assert r["mood"][0] == 0 and 0 < r["mood"][1] < 1 and r["mood"][2] == 1, r
    assert r["wave"] > 1.02, r
    assert r["crouch"] > .3 and r["jumpAt"] == 0 and r["land"] > .4, r
    assert r["bob"] > .9, r
    storybook = a["sha"] == b["sha"] and "#4a2f1f" in a["cols"] and "#231e16" not in a["cols"]
    assert storybook, "demo-life is not drawn in the storybook look"


# ---------- characters lane (H): palettes, proportions, outfits, parts as plugins, crowds ----------
CHARS_REF = ROOT / "tests" / "chars_reference.json"
CHARS_FILMS = ["tea-time", "park-day", "street-corner", "miras-letter"]
CHARS_DRAW_JS = """() => { const out = {}, L = window.__LIBRARY.characters, H = [.3, 1.9, 3.4, 5.0];
  const poses = [{}, {walk: 1, phase: 1.3}, {sit: 1, seatZ: 9}, {wave: 1, t: .7}, {hold: 1, held: 'mug', talk: 1, t: 1.1}];
  const specs = [...Object.keys(L).map(n => [n, Object.assign({}, L[n], {name: n})]),
    ...Array.from({length: 24}, (_, i) => ['human#' + (i + 1), {kind: 'human', seed: i + 1}]),
    ...['dog', 'cat'].flatMap(k => Array.from({length: 5}, (_, i) => [k + '#' + (i + 1), {kind: k, seed: i + 1}]))];
  for (const [n, sp] of specs){ const a = PM.character(sp); let s = JSON.stringify(Object.assign({}, a.look, {proportions: undefined}));   // (a param added later, null)
    for (const [yaw, pitch] of [[45, 35], [230, 22]]){ setView(yaw, pitch);
      for (const h of H) for (const p of poses) s += a.draw(Object.assign({x: 0, y: 0, h, t: 0}, p), {base: 0, t: 0, drawHeld: () => '<g/>'}).svg; }
    out[n] = s; }
  return out; }"""


def _chars_sha(s):
    return hashlib.sha256(s.encode()).hexdigest()[:16]


def _chars_pictures(cat):
    """sha256 of every frame's drawing (#art) for the example films (each edit and camera at 7 times, the edit by its
    geometry) and of every library character, seeded people and animals drawn at 4 headings x 5 poses x 2 views."""
    got = {}
    for name in CHARS_FILMS:
        film = fm.Film(ROOT / "films" / f"{name}.yaml")
        spec, probs, _, _ = fm.check_film(film, cat=cat, measure=False)
        assert probs == [], probs
        with fm.Page(fm.page_html(name, fm.plugin_files(film.plugins), film.library, spec, True)) as p:
            clips = p.pg.evaluate("() => Object.keys(window.__clips)")
            dur = p.pg.evaluate("() => window.__COMPILED.world.duration")
            for clip in clips:
                for k in range(7):
                    t = round(dur * (k + .5) / 7, 2)
                    p.pg.evaluate("([n, t]) => window.__seek(n, t)", [clip, t])
                    got[f"{name}|{clip}|{t}"] = _chars_sha(p.pg.evaluate("() => document.getElementById('art').innerHTML"))
            assert not p.errors, p.errors
    film = fm.Film(ROOT / "films" / "tea-time.yaml")
    with fm.Page(fm.page_html("draw", fm.plugin_files(), film.library, None, False)) as p:
        for n, s in p.pg.evaluate(CHARS_DRAW_JS).items():
            got[f"draw|{n}"] = _chars_sha(s)
        assert not p.errors, p.errors
    return got


def test_chars_old_films_draw_the_same_pictures(cat):
    """The example films and every library character, seeded person and animal draw exactly as they did before the
    characters lane (lane-film ff33ee8; re-recorded on integrate after measuring that d6f9079, the tree before the
    ideas-chars merge, and the merged tree draw every one of these identically): tests/chars_reference.json holds the sha256 of each frame's SVG and each drawing.
    A film that uses none of the new keys must not change by a single path."""
    import json as _json
    got = _chars_pictures(cat)
    if __import__("os").environ.get("CHARS_UPDATE_REF"):
        CHARS_REF.write_text(_json.dumps(got, indent=0, sort_keys=True) + "\n")
    want = _json.loads(CHARS_REF.read_text())
    assert set(want) <= set(got), sorted(set(want) - set(got))[:6]          # (a character added later is new, not changed)
    bad = [k for k in want if got[k] != want[k]]
    assert bad == [], f"{len(bad)} of {len(want)} pictures changed: {bad[:8]}"


CHARS_CAST = """title: Colours
set: garden
cast:
  mira: {from: mira, at: [90, 80]}
  ada: {from: ada, at: [120, 80]%s}
action:
  - {who: mira, do: wave, dur: 1}
%s"""


def _chars_actor_svg(tmp_path, cat, text, who, t=.5):
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, text)
    if probs:
        return probs, None
    with fm.Page(fm.page_html("c", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        svg = p.pg.evaluate("([id, t]) => { const W = window.__COMPILED.world; return W.actors[id].ch.draw(W.pose(id, t), {base: W.base, t}).svg; }", [who, t])
        assert not p.errors, p.errors
    return [], svg


def test_chars_palette_names_skin_tones_and_a_theme(tmp_path, cat):
    """library/palettes: skin: monk-07 is the Monk Skin Tone Scale's tone 7 (#825c43, credited CC BY 4.0 in the file);
    navy is a library colour; theme: remaps colour names for the whole film (Mira's blush t-shirt turns #c58fb8 under
    theme: dusk, and under a map); a wrong name says what there is."""
    import yaml as _yaml
    monk = _yaml.safe_load((ROOT / "library" / "palettes" / "monk.yaml").read_text())
    assert "CC BY 4.0" in monk["credit"] and "Monk" in monk["credit"] and len(monk["colors"]) == 10
    probs, svg = _chars_actor_svg(tmp_path, cat, CHARS_CAST % (", skin: monk-07, bottom: {style: trousers, color: navy}", ""), "ada")
    assert probs == [], probs
    assert "#825c43" in svg and "#2f3a52" in svg, "monk-07 / navy not drawn"
    probs, plain = _chars_actor_svg(tmp_path, cat, CHARS_CAST % ("", ""), "mira")
    assert probs == [] and "#f3a6bb" in plain and "#c58fb8" not in plain
    for theme in ("theme: dusk", "theme: {blush: '#c58fb8'}", "theme: {from: winter, blush: '#c58fb8'}"):
        probs, svg = _chars_actor_svg(tmp_path, cat, CHARS_CAST % ("", theme + "\n"), "mira")
        assert probs == [], (theme, probs)
        assert "#c58fb8" in svg and "#f3a6bb" not in svg, theme
    probs, _ = _chars_actor_svg(tmp_path, cat, CHARS_CAST % (", skin: monk-11", ""), "ada")
    assert any("monk-10" in m for m in probs), probs
    probs, _ = _chars_actor_svg(tmp_path, cat, CHARS_CAST % ("", "theme: dsuk\n"), "mira")
    assert any("did you mean 'dusk'" in m for m in probs), probs
    probs, _ = _chars_actor_svg(tmp_path, cat, CHARS_CAST % ("", "theme: {blush: purpel}\n"), "mira")
    assert any("theme.blush" in m and "not a colour" in m for m in probs), probs


def test_chars_a_palette_colour_reaches_props_too(tmp_path, cat):
    """A prop's colour may be a library name (pkMat): a mailbox in navy is drawn navy, and a theme remaps a prop's colour."""
    text = CHARS_CAST % ("", "") + "props:\n  - {id: box, type: mailbox, at: [160, 120], color: navy}\n"
    film, spec, probs, _, _ = _film_page(tmp_path, cat, text)
    assert probs == [], probs
    with fm.Page(fm.page_html("c", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        p.pg.evaluate("() => window.__seek('cut', .5)")
        art = p.pg.evaluate("() => document.getElementById('art').innerHTML")
    assert "#2f3a52" in art


CHARS_ONE = """title: One
set: garden
cast:
%s
action:
  - {who: a, do: wave, dur: 1}
"""
CHARS_MEASURE_JS = """() => { const W = window.__COMPILED.world, out = {};
  for (const [id, a] of Object.entries(W.actors)){ const q = Object.assign({}, W.pose(id, 0), {x: 0, y: 0, h: 0, walk: 0, wave: 0, t: 0}), n = a.ch.anchors(q, {base: 0});
    out[id] = {height: a.ch.height, head: n.top[2] - n.head[2], hip: n.hip[2], stride: a.ch.stride, look: a.ch.look, kind: a.ch.kind}; }
  return out; }"""


def _chars_one(cast):
    """CHARS_ONE with each cast line given its own place (side by side, clear of the garden's props)."""
    lines = [ln[:ln.rindex("}")] + f", at: [{-10 + 28 * i}, 85]}}" if ln.rstrip().endswith("}") else ln for i, ln in enumerate(cast.split("\n"))]
    return CHARS_ONE % "\n".join(lines)


def _chars_measure(tmp_path, cat, cast):
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, _chars_one(cast))
    if probs:
        return probs, None
    with fm.Page(fm.page_html("m", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        got = p.pg.evaluate(CHARS_MEASURE_JS)
        assert not p.errors, p.errors
    return [], got


def test_chars_proportions_and_body_styles(tmp_path, cat):
    """proportions: {head, leg, torso, arm, width} replace the age's own (1 = an adult's): a head of 1.5 is 1.5 times an
    adult's; style: chibi is a file of them (a big head on short legs), lanky the other way; a dog takes the same keys
    (multipliers on its own body); a wrong key or value says what is allowed."""
    probs, m = _chars_measure(tmp_path, cat, "  a: {from: mira}\n  b: {from: mira, proportions: {head: 1.5}}\n  c: {from: mira, style: chibi}\n"
                              "  d: {from: mira, style: lanky}\n  e: {from: rex}\n  f: {from: rex, proportions: {head: 1.4, leg: .7}}\n"
                              "  g: {from: leo, proportions: {head: 1}}")
    assert probs == [], probs
    a, b, c, d, e, f, g = (m[k] for k in "abcdefg")
    assert abs(b["head"] / a["head"] - 1.5) < .01, (a["head"], b["head"])
    assert abs(c["head"] / a["head"] - 1.75) < .01 and c["hip"] < a["hip"] * .75 and c["height"] < a["height"]
    assert d["hip"] > a["hip"] * 1.15 and d["height"] > a["height"] * 1.07 and d["head"] < a["head"]
    assert abs(f["head"] / e["head"] - 1.4) < .02 and f["hip"] < e["hip"] * .8 and f["stride"] < e["stride"]
    assert abs(g["head"] / m["a"]["head"] / .62 - 1) < .02, "a child's head of 1 is an adult's head at the child's size"
    for cast, words in (("  a: {from: mira, style: chibbi}", "did you mean 'chibi'"), ("  a: {from: mira, proportions: {heda: 1}}", "keys: head, leg"),
                        ("  a: {from: mira, proportions: {head: 9}}", "from 0.2 to 4")):
        probs, _ = _chars_measure(tmp_path, cat, cast)
        assert any(words in p for p in probs), (cast, probs)


def test_chars_outfits_layer_and_variants(tmp_path, cat):
    """wear: [outfits] layer over from: in order, lists adding up (Ada keeps her glasses and bag and gains the coat's
    scarf and beanie); the entry's own keys still win; from: mira/winter is a variant from mira's own file; wrong names
    list the choices."""
    probs, m = _chars_measure(tmp_path, cat, "  a: {from: ada, wear: [winter-coat]}\n  b: {from: mira, wear: [winter-coat, backpacker], top: {color: tomato}}\n"
                              "  c: {from: mira/winter}\n  d: {from: mira}")
    assert probs == [], probs
    a, b, c, d = (m[k]["look"] for k in "abcd")
    names = lambda L: [e if isinstance(e, str) else e["type"] for e in L["extras"]]
    assert names(a) == ["glasses", "bag", "scarf", "beanie"] and a["top"]["style"] == "coat", a
    assert names(b) == ["scarf", "beanie", "backpack"] and b["top"]["style"] == "hoodie" and b["top"]["color"] == "tomato", b
    assert c["top"]["style"] == "coat" and "beanie" in names(c) and c["hair"] == d["hair"] and c != d, c
    for cast, words in (("  a: {from: mira, wear: [winter-cot]}", "did you mean 'winter-coat'"), ("  a: {from: mira/wintr}", "mira/winter"),
                        ("  a: {from: mirra/winter}", "did you mean 'mira")):
        probs, _ = _chars_measure(tmp_path, cat, cast)
        assert any(words in p for p in probs), (cast, probs)


CHARS_PLUGIN = """/* a part from a film's own plugins: list (one file, nothing else) */
PM.define('part', 'halo', { socket: 'crown', layer: 'wear', fits: ['human'], params: { color: '#fffa00' }, doc: 'a test halo',
  draw(F, look, ctx){ return ball(F.at(0, 0, .8), .3*F.s, CAST.mat(ctx.params.color), .5) + '<g id="halo-drawn"/>'; } });
PM.define('part', 'spiky', { role: 'hair', socket: 'head', layer: 'hair', fits: ['human'], doc: 'test spikes',
  draw(F, look){ return '<g id="spiky-drawn"/>' + ball(F.at(0, 0, .9), .4*F.s, CAST.mat(look.hair.color), .5); } });
"""


def test_chars_parts_are_plugins_one_file_each(tmp_path, cat):
    """Hairstyles and accessories are 'part' plugins: the catalogue lists the old ones and the new ones (beanie,
    round_glasses, umbrella, afro, bob); a part dropped into a film's plugins: is a valid extra or hairstyle at once and
    is drawn; a wrong name lists the parts; parts that exclude each other, or a part on the wrong body, are refused."""
    names = {p["name"] for p in cat["part"]}
    assert {"short", "long", "bun", "ponytail", "curly", "bald", "glasses", "beard", "moustache", "cap", "hat", "backpack", "scarf", "bag",
            "beanie", "round_glasses", "umbrella", "afro", "bob"} <= names, names
    assert all(p["doc"] for p in cat["part"])
    (tmp_path / "halo.js").write_text(CHARS_PLUGIN)
    text = "plugins: [halo.js]\n" + CHARS_ONE % "  a: {from: mira, extras: [halo, beanie], hair: {style: spiky}}"
    probs, svg = _chars_actor_svg(tmp_path, cat, text, "a")
    assert probs == [], probs
    assert 'id="halo-drawn"' in svg and 'id="spiky-drawn"' in svg
    for cast, words in (("  a: {from: mira, extras: [umbrela]}", "umbrella"), ("  a: {from: mira, extras: [cap, beanie]}", "do not go together"),
                        ("  a: {from: mira, extras: [{type: cap, colour: mint}]}", "keys: type, color"), ("  a: {from: mira, hair: {style: afroo}}", "afro"),
                        ("  a: {from: mira, extras: [afro]}", "is not one of")):
        probs, _ = _chars_actor_svg(tmp_path, cat, CHARS_ONE % cast, "a")
        assert any(words in p for p in probs), (cast, probs)


def test_chars_new_parts_draw_and_the_umbrella_is_held_up(tmp_path, cat):
    """The new parts draw where they belong: the beanie over the crown (and a bun is pressed under it), round glasses on
    the face, an afro and a bob as hair, the umbrella's canopy above the head with the left hand carried at the chest."""
    probs, m = _chars_measure(tmp_path, cat, "  a: {from: mira}\n  b: {from: mira, extras: [umbrella]}")
    assert probs == [], probs
    film, spec, probs, _, _ = _film_page(tmp_path, cat, CHARS_ONE % ("  a: {from: mira}\n  b: {from: mira, extras: [umbrella, beanie, round_glasses]}\n"
                                                                     "  c: {from: mira, hair: {style: afro}}\n  d: {from: mira, hair: {style: bob}}"))
    assert probs == [], probs
    with fm.Page(fm.page_html("u", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        r = p.pg.evaluate("""() => { const W = window.__COMPILED.world, q = {x: 0, y: 0, h: 0, t: 0}, out = {};
          setView(45, 30);
          for (const id of ['a', 'b', 'c', 'd']){ const a = W.actors[id].ch, n = a.anchors(q, {base: 0}), d = a.draw(q, {base: 0, t: 0});
            out[id] = {hand_l: n.hand_l[2], chest: n.chest[2], top: n.top[2], paths: (d.svg.match(/<path/g) || []).length, box: d.box[1][2], svg: d.svg.length}; }
          return out; }""")
        assert not p.errors, p.errors
    a, b, c, d = r["a"], r["b"], r["c"], r["d"]
    assert b["hand_l"] > a["hand_l"] + 5 and abs(b["hand_l"] - b["chest"]) < 6, (a, b)
    assert b["paths"] > a["paths"] + 20, "umbrella, beanie and glasses add drawing"
    assert c["svg"] != a["svg"] and d["svg"] != a["svg"]


def test_chars_seed_pools_are_data(tmp_path, cat):
    """seed: N draws from library/pools/<kind>.yaml (the old seeded looks are kept: chars_old_films_draw_the_same_pictures
    holds people 1-24 and dogs and cats 1-5): change the pool on the page and the same seed gives what the pool says; a
    kind with no pool says so."""
    film, spec, probs, _, _ = _film_page(tmp_path, cat, _chars_one("  a: {kind: human, seed: 3}"))
    assert probs == [], probs
    with fm.Page(fm.page_html("s", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        r = p.pg.evaluate("""() => { const L = window.__LIBRARY.pools, before = PM.character({kind: 'human', seed: 3}).look;
          L.human = {slots: [{set: 'hair.style', pick: ['afro']}, {set: 'skin', weights: {'monk-09': 1}}, {set: 'extras', chance: {umbrella: 1, beanie: 1, cap: 1}, max: 3}]};
          const after = PM.character({kind: 'human', seed: 3}).look; let err = '';
          delete L.robot; try { PM.character({kind: 'robot', seed: 2}); } catch (e) { err = e.message; }
          return {before: before.hair.style, after: [after.hair.style, after.skin, after.extras], err}; }""")
    assert r["after"] == ["afro", "monk-09", ["umbrella", "beanie"]], r      # cap excludes... beanie excludes cap: skipped
    assert "library/pools/robot.yaml" in r["err"], r


CHARS_CROWD = """title: Crowd
set: park
cast:
  leo: {from: leo, at: [100, 150]}
action:
  - {who: leo, do: walk, to: bench.front}
  - {who: leo, do: wave, dur: 2}
%s"""


def test_chars_a_seeded_crowd_spreads_out_and_wanders_in_the_background(tmp_path, cat):
    """crowd: {count: 8, seed, area, gap, do: wander} is 8 cast entries crowd1..crowd8, each a different seeded look,
    at least `gap` apart at the start, inside the area; they walk about until the film's own last step ends, the film is
    no longer for them and the automatic edit never makes one its subject; idle ones stand still. Wrong values are
    refused with the choices."""
    film0, spec0, probs, ex0, _ = _film_page(tmp_path, cat, CHARS_CROWD % "")
    assert probs == [], probs
    crowd = "crowd: {count: 8, seed: 40, area: [20, 20, 200, 90], gap: 18, do: wander}\n"
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, CHARS_CROWD % crowd)
    assert probs == [], probs
    ids = [f"crowd{i}" for i in range(1, 9)]
    assert all(i in spec["cast"] for i in ids), list(spec["cast"])
    pts = [spec["cast"][i]["at"] for i in ids]
    assert min(math.dist(a, b) for k, a in enumerate(pts) for b in pts[k + 1:]) >= 18
    assert all(20 <= x <= 200 and 20 <= y <= 90 for x, y in pts)
    with fm.Page(fm.page_html("w", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        r = p.pg.evaluate("""(ids) => { const W = window.__COMPILED.world, D = W.duration;
          return {D, looks: new Set(ids.map(i => JSON.stringify(W.actors[i].ch.look))).size,
            moved: ids.map(i => { let d = 0; for (let t = 0; t < D; t += .5){ const a = W.pose(i, t), b = W.pose(i, t + .5); d += Math.hypot(b.x - a.x, b.y - a.y); } return d; })}; }""", ids)
        assert not p.errors, p.errors
    D0 = film0.duration if film0.duration else None
    assert r["looks"] == 8, r
    assert sum(d > 10 for d in r["moved"]) >= 6, r["moved"]
    with fm.Page(fm.page_html("w0", fm.plugin_files(film0.plugins), film0.library, spec0, True)) as p:
        d0 = p.pg.evaluate("() => window.__COMPILED.world.duration")
    assert abs(r["D"] - d0) < .05, (r["D"], d0, D0)
    assert not any("crowd" in (s.get("subject") or "") for s in ex["cut"]), [(s["t0"], s["subject"]) for s in ex["cut"]]
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, CHARS_CROWD % crowd.replace("wander", "idle"))
    assert probs == [] and not any(s["who"].startswith("crowd") for s in spec["action"] if s.get("who"))
    for bad, words in (("crowd: {count: 8, do: dance}", "wander, idle"), ("crowd: {count: 40, area: [20, 20, 60, 40], gap: 20}", "fit in area"),
                       ("crowd: {count: 3, with: {wear: [winter-cot]}}", "winter-coat")):
        probs, *_ = check_text(tmp_path, CHARS_CROWD % (bad + "\n"), cat)
        assert any(words in m for m in probs), (bad, probs)


def test_chars_a_new_animal_is_one_yaml_file(tmp_path, cat):
    """kind: quad, species: fox draws a four-legged animal from library/species/fox.yaml alone (its colours, its size,
    its pointed ears): a fox and a rabbit differ in height and colour; a cast colour wins over the species'; it takes
    proportions like any animal; it walks with planted feet like a dog (the shared rig); a wrong species lists them."""
    probs, m = _chars_measure(tmp_path, cat, "  a: {kind: quad, species: fox}\n  b: {kind: quad, species: rabbit}\n"
                              "  c: {kind: quad, species: fox, color: '#3d3935', proportions: {head: 1.3}}")
    assert probs == [], probs
    a, b, c = m["a"], m["b"], m["c"]
    assert a["height"] > b["height"] * 1.3, (a["height"], b["height"])
    assert abs(c["head"] / a["head"] - 1.3) < .02
    probs, svg = _chars_actor_svg(tmp_path, cat, _chars_one("  a: {kind: quad, species: fox}\n  b: {kind: quad, species: fox, color: '#3d3935'}"), "a")
    assert probs == [] and "#d9692f" in svg, probs
    probs, svg = _chars_actor_svg(tmp_path, cat, _chars_one("  a: {kind: quad, species: fox}\n  b: {kind: quad, species: fox, color: '#3d3935'}"), "b")
    assert "#3d3935" in svg and "#d9692f" not in svg
    probs, _ = _chars_measure(tmp_path, cat, "  a: {kind: quad, species: foxx}")
    assert any("fox, rabbit" in p for p in probs), probs


@pytest.mark.parametrize("seed", [40, 3, 11])
def test_chars_a_hemmed_in_wanderer_steps_aside_and_nobody_walks_through_anybody(tmp_path, cat, seed):
    """A dense wandering crowd (8 people, 18 apart, in a 100 x 50 area) plans with no overlap: a member with nowhere
    clear to stroll to and no clear spot to stand steps aside (a short hop) instead of standing where another walks
    (demo-chars: crowd4 stood still from 1.2 s and crowd1 walked into it at 11.5 s). Measured on the planned poses.
    The film runs ~18 s (leo waves for 15 s) so the crowd takes enough turns to get hemmed in: with a 2 s wave
    (a 4.9 s film) the wait-and-retry alone kept every seed clear and the step-aside was never measured (mutation
    H16 MISSED); at 18 s seed 11 has crowd3 and crowd8 0.7 apart at 8.9 s without the step-aside."""
    crowd = f"crowd: {{count: 8, seed: {seed}, area: [100, -5, 200, 45], gap: 18, do: wander}}\n"
    text = (CHARS_CROWD % crowd).replace("do: wave, dur: 2}", "do: wave, dur: 15}")
    assert "do: wave, dur: 15}" in text, text
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, text)
    assert not [m for m in probs if "overlap" in m], probs
    ids = [f"crowd{i}" for i in range(1, 9)]
    with fm.Page(fm.page_html("w", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        close = p.pg.evaluate("""(ids) => { const W = window.__COMPILED.world; let m = 1e9;
          for (let t = 0; t <= W.duration; t += .1) for (let i = 0; i < ids.length; i++) for (let j = i + 1; j < ids.length; j++){
            const a = W.pose(ids[i], t), b = W.pose(ids[j], t); m = Math.min(m, Math.hypot(a.x - b.x, a.y - b.y)); }
          return [m, W.duration]; }""", ids)
        assert not p.errors, p.errors
    close, dur = close
    assert dur > 15, dur
    assert close > 4, close


def _sheet_rows(png):
    """A character sheet's rows of figures (horizontal bands of drawing taller than 150 px), each with how many cells
    hold a figure: the label under each cell (a run of text at least 40 px from the next) marks the cell, and the cell
    counts when the band above it has drawing within 60 px of the label's centre (a fox's tail may touch its
    neighbour, so figures are not counted by gaps)."""
    from PIL import Image
    im = Image.open(png).convert("RGB")
    W, H = im.size
    px, bg = im.load(), im.getpixel((5, 5))
    ink = lambda x, y: sum(abs(a - b) for a, b in zip(px[x, y], bg)) > 60
    bands, start = [], None
    for y in range(H + 1):
        on = y < H and sum(ink(x, y) for x in range(0, W, 3)) > 3
        if on and start is None:
            start = y
        elif not on and start is not None:
            bands.append((start, y))
            start = None
    out = []
    for k, (y0, y1) in enumerate(bands):
        if y1 - y0 <= 150 or k + 1 >= len(bands) or bands[k + 1][1] - bands[k + 1][0] > 60:
            continue
        l0, l1 = bands[k + 1]
        runs, cur = [], None
        for x in range(W):
            if any(ink(x, y) for y in range(l0, l1)):
                cur = [x, x] if cur is None or x - cur[1] >= 40 else [cur[0], x]
                if not runs or runs[-1][0] != cur[0]:
                    runs.append(cur)
                else:
                    runs[-1] = cur
        filled = sum(sum(ink(x, y) for x in range(max(0, (a + b) // 2 - 60), min(W, (a + b) // 2 + 60), 3) for y in range(y0, y1, 3)) > 50
                     for a, b in runs)
        out.append((y0, y1, filled))
    return im, out


def test_chars_bin_film_character_draws_one_still_sheet(tmp_path):
    """bin/film character NAME writes one PNG: a person with moods is 6 rows of 8 figures (4 moods, sitting, walking),
    and the happy and sad rows are different pictures; an animal without moods is 3 rows (standing, sitting, walking);
    a YAML map ('{from: ada, style: lanky}') and --film F --who ID work; a wrong name says what there is."""
    film = [sys.executable, str(ROOT / "bin" / "film"), "character"]
    for args, n_rows in ((["mira"], 6), (["rusty"], 3), (["{from: ada, style: lanky, extras: [umbrella]}"], 6),
                         (["--film", "films/demo-chars.yaml", "--who", "bo"], 6)):
        out = tmp_path / f"{len(args)}-{n_rows}.png"
        r = subprocess.run(film + args + ["--out", str(out)], cwd=ROOT, capture_output=True, text=True, timeout=600)
        assert r.returncode == 0, (args, r.stdout, r.stderr)
        im, rows = _sheet_rows(out)
        assert im.size == (2400, 1800)
        assert [n for *_, n in rows] == [8] * n_rows, (args, rows)
        assert ("happy" in r.stdout) == (n_rows == 6), r.stdout
        if n_rows == 6:
            (a0, a1, _), (b0, b1, _) = rows[0], rows[2]
            h = min(a1 - a0, b1 - b0)
            ra, rb = im.crop((0, a0, 2400, a0 + h)), im.crop((0, b0, 2400, b0 + h))
            from PIL import ImageChops
            assert ImageChops.difference(ra, rb).getbbox() is not None, args
    r = subprocess.run(film + ["mirra", "--out", str(tmp_path / "x.png")], cwd=ROOT, capture_output=True, text=True, timeout=600)
    assert r.returncode != 0 and "mira" in (r.stdout + r.stderr), (r.stdout, r.stderr)


def _face_on_head_paper(png, frac=.35):
    """On a character sheet, the first figure (face-on, happy): the share of paper-coloured pixels between the leftmost
    and rightmost drawing of each pixel row over the top `frac` of the figure (the hair and the head)."""
    from PIL import Image
    im, rows = _sheet_rows(png)
    px, bg = im.load(), im.getpixel((5, 5))
    d = lambda x, y: sum(abs(a - b) for a, b in zip(px[x, y], bg))
    y0, y1, _ = rows[0]
    xs = [x for x in range(im.size[0]) if any(d(x, y) > 60 for y in range(y0, y1, 2))]
    x0 = x1 = xs[0]
    for x in xs[1:]:
        if x - x1 >= 40:
            break
        x1 = x
    dark = [(x, y) for y in range(y0, y1) for x in range(x0, x1 + 1, 2) if sum(px[x, y]) < 200]
    top, bottom = min(y for _, y in dark), max(y for _, y in dark)
    n = tot = 0
    for y in range(top, top + int((bottom - top) * frac)):
        row = [x for x in range(x0, x1 + 1) if d(x, y) > 60]
        for x in range(row[0], row[-1] + 1) if len(row) > 1 else ():
            tot += 1
            n += d(x, y) < 30
    return n / max(tot, 1)


def test_chars_an_afro_is_solid_hair_seen_from_the_front(tmp_path):
    """Seen face-on an afro is one mass of hair round the face, not a helmet with two thin crescents and paper between
    them and the cheeks (bin/film character bo, 18 Nov): measured on the sheet's face-on figure, an afro leaves no more
    paper inside the head's outline than the hair Mira is drawn with."""
    film = [sys.executable, str(ROOT / "bin" / "film"), "character"]
    got = {}
    for name, what in (("own", "mira"), ("afro", "{from: mira, hair: {style: afro}}"), ("chibi", "{kind: human, style: chibi, hair: {style: afro}}")):
        out = tmp_path / f"{name}.png"
        r = subprocess.run(film + [what, "--out", str(out)], cwd=ROOT, capture_output=True, text=True, timeout=600)
        assert r.returncode == 0, r.stderr
        got[name] = _face_on_head_paper(out)
    assert got["own"] < .005, got
    assert got["afro"] < .005 and got["chibi"] < .005, got


BUBBLE_TAILS_JS = fmz.BUBBLE_TAILS_JS


def _bubble_tails(f):
    film = fm.Film(f)
    spec, probs, _, _ = fm.check_film(film, measure=False)
    html = fm.page_html("b", fm.plugin_files(film.plugins), film.library, spec, True)
    rows = []
    with fm.Page(html) as p:
        times = fmz.line_times(p.pg)
        for clip in p.pg.evaluate("() => Object.keys(window.__clips).filter(c => !c.startsWith('cam:'))"):
            rows += [{**r, "clip": clip} for r in p.pg.evaluate(BUBBLE_TAILS_JS, [clip, times])]
    return rows


@pytest.mark.parametrize("f", EXAMPLES, ids=lambda p: p.stem)
def test_a_speech_bubble_tail_is_a_short_wedge_to_the_speakers_face(f):
    """C10 + round-1 films: whenever the speaker's face is on screen, the bubble points at it with a tail (or, when it
    has to sit far away, names the speaker instead). A tail is a wedge seen face-on (its base at least 16 px across the
    tail's own direction at 1080p, never an edge-on hairline), ends on the speaker's face, and is short: at most 220 px,
    never a line across the frame. Measured on the drawn tail's path, at the start, middle and end of every line, in
    every edit of every bundled film."""
    bad = fmz.bubble_faults(_bubble_tails(f))
    assert bad == [], bad[:12]


ROAD_JS = fmz.ROAD_JS


def _has_zebra(e: Path) -> bool:
    """The film draws a zebra crossing: named in its own text, or brought in by its library set (street-corner's
    crossing comes from library/sets/street_corner.yaml, so the old text filter never ran it: docs/gaps.md G1)."""
    import yaml
    text = e.read_text()
    if "crossing" in text:
        return True
    s = (yaml.safe_load(text) or {}).get("set")
    f = ROOT / "library" / "sets" / f"{s}.yaml" if isinstance(s, str) else None
    return bool(f and f.is_file() and "zebra_crossing" in f.read_text())


@pytest.mark.parametrize("f", [e for e in EXAMPLES if _has_zebra(e)], ids=lambda p: p.stem)
def test_walkers_cross_a_street_on_the_zebra_on_green(f):
    """demo-street round 1 (4.5 s): Ada crossed the road beside the zebra crossing on a red light. Anyone between the
    kerbs is on the crossing's bars, and only while its traffic light is green. Measured on the planned positions and
    the light's state every 0.1 s. Every film with a crossing, its own or its set's (street-corner: Sam stood on the
    road 24 from the crossing at 18.1-23.5 s, gaps G1)."""
    film = fm.Film(f)
    spec, probs, _, _ = fm.check_film(film, measure=False)
    assert probs == []
    html = fm.page_html("b", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        bad = p.pg.evaluate(ROAD_JS)
    assert bad == [], bad[:8]


_lab = fmz.lab


def test_every_monk_skin_tone_is_drawn_as_warm_as_its_published_colour(tmp_path):
    """demo-chars round 1: Lin's monk-03 skin read grey-white in daylight (the shaded bands were the tone mixed with
    black, which keeps the hue but loses colour). Each of the ten Monk tones on a face in a close-up, daylight, drawn
    alone on magenta: the lower half of the face box (cheeks and chin, below the hair), median colour in CIE Lab, has
    at least 95% of the published tone's chroma (black shading kept 79-93%), a hue within 20 degrees of it, and is no lighter than it (2 L at most)."""
    import io
    from PIL import Image
    cast = "\n".join(f"  p{i}: {{from: leo, skin: monk-{i:02d}, at: [{30 + 14 * i}, 100], facing: [{30 + 14 * i}, 200]}}" for i in range(1, 11))
    cams = "\n".join(f"  c{i}: {{preset: closeup, who: p{i}}}" for i in range(1, 11))
    f = tmp_path / "skin.yaml"
    f.write_text(f"title: Skin\nset: {{bounds: [0, 0, 200, 200], props: []}}\ncast:\n{cast}\naction:\n  - {{who: p1, do: wait, dur: 2}}\ncameras:\n{cams}\n")
    film = fm.Film(f)
    spec, probs, _, _ = fm.check_film(film, measure=False)
    assert probs == []
    pal = film.library["palettes"]["monk"]["colors"]
    html = fm.page_html("b", fm.plugin_files(film.plugins), film.library, spec, True)
    bad, seen = [], 0
    with fm.Page(html) as p:
        p.pg.evaluate("() => { for (const el of [document.documentElement, document.body]) el.style.background = '#ff00ff'; }")
        for i in range(1, 11):
            clip, who = f"cam:c{i}", f"p{i}"
            box = next(b for b in p.pg.evaluate("([n, t]) => window.__faceBoxes(n, t)", [clip, 1.0]) if b["id"] == who)["box"]
            p.pg.evaluate("([n, t, id]) => { window.__SOLO = id; window.__seek(n, t); }", [clip, 1.0, who])
            im = Image.open(io.BytesIO(p.pg.screenshot())).convert("RGB")
            x0, y0, x1, y1 = box
            px = [q for q in im.crop((x0, (y0 + y1) // 2, x1, y1)).getdata() if not (q[0] > 200 and q[1] < 80 and q[2] > 200)]
            assert len(px) > 400, (who, len(px))
            seen += 1
            why = fmz.skin_fault(px, pal[f"monk-{i:02d}"])
            if why:
                bad.append((f"monk-{i:02d}", why))
    assert seen == 10
    assert bad == [], bad


CROWD_JS = """() => { const W = window.__COMPILED.world, D = W.duration, out = {};
  for (const s of W.steps.filter(s => s.r.do === 'wander')){ let L = 0, prev = null; const xs = [], ys = [];
    for (let t = 0; t <= D + 1e-9; t += .25){ const q = W.pos(s.who, t, 0); if (prev) L += Math.hypot(q[0] - prev[0], q[1] - prev[1]); prev = q; xs.push(q[0]); ys.push(q[1]); }
    out[s.who] = { walked: L, x0: Math.min(...xs), x1: Math.max(...xs), y0: Math.min(...ys), y1: Math.max(...ys) }; }
  return out; }"""


CROWD_CASES = [(e, None) for e in EXAMPLES if re.search(r"^crowd:.*wander", e.read_text(), re.M)] + \
    [(ROOT / "films" / "demo-chars.yaml", "[-20, -5, 40, 125]")]   # the far side of the garden: seeded 18 apart, three members stood all film before H14


@pytest.mark.parametrize("f,area", CROWD_CASES, ids=[f.stem + ("+" + a if a else "") for f, a in CROWD_CASES])
def test_a_wandering_crowd_strolls_and_spreads_out(tmp_path, f, area):
    """demo-chars round 1: the crowd of six stood in one clump by the house, and four of the six never took a step
    (seeded 18 apart, closer than two bodies' reach, so every leg and every stay was 'not clear' from the first
    moment). Measured on the planned positions every 0.25 s: every wanderer walks at least 20 units over the film, and
    the crowd's tracks span at least four gaps (72 units) on their longer side, not one clump. Also demo-chars with
    its crowd moved to the far side of the garden, where members seeded closer than two bodies' reach froze."""
    if area:
        g = tmp_path / f.name
        g.write_text(re.sub(r"(^crowd:.*?area: )\[[^\]]*\]", lambda m: m.group(1) + area, f.read_text(), count=1, flags=re.M))
        f = g
    film = fm.Film(f)
    spec, probs, _, _ = fm.check_film(film, measure=False)
    assert probs == []
    html = fm.page_html("b", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        m = p.pg.evaluate(CROWD_JS)
    assert len(m) >= 3, m
    still = {k: round(v["walked"], 1) for k, v in m.items() if v["walked"] < 20}
    assert still == {}, still
    span = max(max(v["x1"] for v in m.values()) - min(v["x0"] for v in m.values()), max(v["y1"] for v in m.values()) - min(v["y0"] for v in m.values()))
    assert span >= 72, round(span, 1)


def _legs_hidden(pg, clip, t, who):
    """(legs, rest): the share of an actor's lower body (the bottom 35% of its own drawing) and of the rest of it that
    something else is drawn over: the frame drawn with the actor alone on magenta, then the whole frame, compared."""
    import io
    from PIL import Image, ImageChops
    pg.evaluate("() => { for (const el of [document.documentElement, document.body]) el.style.background = '#ff00ff';"
                " const o = document.getElementById('pm-over'); if (o) o.style.visibility = 'hidden'; }")
    pg.evaluate("([n, t, id]) => { window.__SOLO = id; window.__seek(n, t); }", [clip, t, who])
    solo = Image.open(io.BytesIO(pg.screenshot())).convert("RGB")
    pg.evaluate("([n, t]) => { window.__SOLO = null; window.__seek(n, t); }", [clip, t])
    full = Image.open(io.BytesIO(pg.screenshot())).convert("RGB")
    w, h = solo.size[0] // 4, solo.size[1] // 4
    s, d = solo.resize((w, h)).load(), ImageChops.difference(solo, full).resize((w, h)).load()
    mine = [(x, y) for x in range(w) for y in range(h) if abs(s[x, y][0] - 255) + s[x, y][1] + abs(s[x, y][2] - 255) > 150]
    if len(mine) < 30:
        return None
    y0, y1 = min(y for _, y in mine), max(y for _, y in mine)
    cut = y1 - .35 * (y1 - y0)
    low, high = [(x, y) for x, y in mine if y >= cut], [(x, y) for x, y in mine if y < cut]
    hid = lambda pts: sum(1 for x, y in pts if sum(d[x, y]) > 90) / max(1, len(pts))
    return hid(low), hid(high)


@pytest.mark.parametrize("f", [e for e in EXAMPLES if re.search(r"^  \w+: \[\[", e.read_text(), re.M)], ids=lambda p: p.stem)
def test_an_animal_in_a_hand_edit_never_reads_as_standing_inside_a_prop(f):
    """demo-cams hand edit round 1 (10.3 s, rex_low): Rex landed behind the planter and read as standing in the flower
    box, his legs hidden by the flowers. Every hand-written edit of a bundled film, every 0.5 s: no animal on screen and
    standing (not jumping) has more than half of its legs (the bottom 35% of its drawing) drawn over by something while
    most of the rest of it shows (an animal wholly behind something is out of sight, not standing in it)."""
    film = fm.Film(f)
    spec, probs, _, _ = fm.check_film(film, measure=False)
    assert probs == []
    hand = [k for k, v in (film.data.get("edits") or {}).items() if isinstance(v, list)]
    html = fm.page_html("b", fm.plugin_files(film.plugins), film.library, spec, True)
    bad = []
    with fm.Page(html) as p:
        animals = p.pg.evaluate("() => { const W = window.__COMPILED.world; return Object.keys(W.actors).filter(id => !window.PM.film.HAS_FACE.includes(W.actors[id].ch.kind)); }")
        if not animals:
            pytest.skip("no animal in this film: nothing to measure")
        D = p.pg.evaluate("() => window.__COMPILED.world.duration")
        for clip in hand:
            for k in range(int(D / .5) + 1):
                t = round(k * .5, 2)
                for a in animals:
                    if p.pg.evaluate("([id, t]) => (window.__COMPILED.world.pose(id, t).alt || 0) > 1", [a, t]):
                        continue
                    sh = _legs_hidden(p.pg, clip, t, a)
                    if sh is not None and sh[0] > .5 and sh[1] < .5:      # legs gone, the body in view: standing in it
                        bad.append((clip, t, a, f"{sh[0]:.0%} of the legs hidden, {sh[1]:.0%} of the rest"))


TWO_SHOT_FACES_JS = """([cam, t, ids]) => { const C = window.__COMPILED, W = C.world, c = C.cams[cam], at = c.at(t);
  return ids.filter(id => W.actors[id] && PM.film.HAS_FACE.includes(W.actors[id].ch.kind)).map(id => { const q = W.pose(id, t);
    return { id, on: !q.off && !(q.fade < .5), inF: PM.film.faceInFrame(W, at, id, t), share: PM.film.faceShare(W, id, t, at),
             shoulder: c.preset === 'over_shoulder' && [].concat(c.who || []).includes(id) }; }); }"""


@pytest.mark.parametrize("name", ["demo-life", "park-day"])
def test_a_conversation_two_shot_shows_both_faces(cat, name):
    """(E16) round-1 films: the automatic cut opened conversations on high two-shots that showed the LISTENER's back
    (Leo's back while Mira said "Leo! You came!", demo-life 5.6 s; Nana's back while Leo said "Look, Nana! A bird!",
    park-day 20.1 s): only the speaker's face was judged. In a conversation shot, every person of the pair whose head
    is in the frame shows their face at least side-on, measured as the face share (the cosine between where the face
    points and the lens, pitch included) at the shot's start, middle and end; the one exception is the shoulder of an
    over-the-shoulder shot, and then the edit's explain row says why (no two-shot showed both faces), and a shot where no
    camera passing every other rule shows both faces, or where both faces left a later shot with no clean angle (the
    retry of E15): then too the explain row says so."""
    film = fm.Film(ROOT / "films" / f"{name}.yaml")
    spec, probs, ex, steps = fm.check_film(film, cat=cat)
    assert probs == [], probs
    clip = auto_clip(film, ex)
    shots = [s for s in ex[clip] if s["idiom"] == "conversation" and " + " in (s["subject"] or "")]
    assert shots, "no conversation shot: the test proves nothing"
    html = fm.page_html("ts", fm.plugin_files(film.plugins), film.library, spec, True)
    bad = []
    with fm.Page(html) as p:
        for s in shots:
            pair = s["subject"].split(" + ")
            for t in (s["t0"] + .25, (s["t0"] + s["t1"]) / 2, s["t1"] - .25):
                for a in p.pg.evaluate(TWO_SHOT_FACES_JS, [s["camera"], t, pair]):
                    if not a["on"] or not a["inF"]:
                        continue
                    if a["shoulder"]:
                        if not re.search(rf"over {a['id']}'s shoulder: no two-shot showed both faces", s["why"]):
                            bad.append((round(t, 2), s["camera"], f"{a['id']}'s back over the shoulder, no reason given: {s['why'][:80]}"))
                    elif a["share"] < -.03 and not re.search(rf"shows {a['id']}'s back in a two-shot \(face share [-0-9.]+\): (no camera showed both faces|both faces left a later shot with no clean angle)", s["why"]):
                        bad.append((round(t, 2), s["camera"], f"{a['id']}'s face share {a['share']:.2f}: the back of the head"))
    assert bad == [], bad[:8]


@pytest.mark.parametrize("f", [e for e in EXAMPLES if re.search(r"^  \w+: \{.*\bhide: \[", e.read_text(), re.M)], ids=lambda p: p.stem)
def test_a_prop_hidden_from_a_camera_casts_no_shadow_there(f):
    """demo-cams hand edit (10.5 s, rex_low): bed2 was cheated out of the camera with `hide:` but its cast shadow was still
    drawn, a planter's shadow on empty grass. Every camera of a bundled film that hides props, every 0.5 s: the frame is
    the same, pixel for pixel, as the frame drawn with those props' shadows dropped (window.__DROPSHADOWS)."""
    import io
    from PIL import Image, ImageChops
    film = fm.Film(f)
    spec, probs, _, _ = fm.check_film(film, measure=False)
    assert probs == []
    cams = {k: v["hide"] for k, v in (film.data.get("cameras") or {}).items() if isinstance(v, dict) and v.get("hide")}
    assert cams, "no camera hides a prop: the test proves nothing"
    html = fm.page_html("b", fm.plugin_files(film.plugins), film.library, spec, True)
    bad, seen = [], 0
    with fm.Page(html) as p:
        p.pg.evaluate("() => { const o = document.getElementById('pm-over'); if (o) o.style.visibility = 'hidden'; }")
        D = p.pg.evaluate("() => window.__COMPILED.world.duration")
        for cam, ids in cams.items():
            for k in range(int(D / .5) + 1):
                t = round(k * .5, 2)
                shot = lambda drop: (p.pg.evaluate("([n, t, d]) => { window.__DROPSHADOWS = d; window.__seek(n, t); }", [f"cam:{cam}", t, drop]),
                                     Image.open(io.BytesIO(p.pg.screenshot())).convert("RGB"))[1]
                a, b = shot([]), shot(ids)
                n = sum(1 for v in ImageChops.difference(a, b).convert("L").getdata() if v > 12)
                seen += 1
                if n > 40:
                    bad.append((cam, t, f"{n} pixels of a hidden prop's shadow ({', '.join(ids)})"))
        p.pg.evaluate("() => { window.__DROPSHADOWS = []; }")
    assert seen
    assert bad == [], bad[:8]


def _behind_head(pg, clip, t, prop):
    """[(who, above, below, behind)]: for each face on screen, the pixels of `prop` (drawn alone on magenta) in a band
    0.35 of the head's width each side of it, in the strips 0.3 of its height just above and just below the head, and
    inside the head box where the full frame draws something else over the prop (the head in front of it)."""
    import io
    from PIL import Image
    boxes = [b for b in pg.evaluate("([n, t]) => window.__faceBoxes(n, t)", [clip, t]) if b["person"] and b["faceIn"]]
    if not boxes:
        return []
    pg.evaluate("() => { for (const el of [document.documentElement, document.body]) el.style.background = '#ff00ff';"
                " const o = document.getElementById('pm-over'); if (o) o.style.visibility = 'hidden'; }")
    pg.evaluate("([n, t, id]) => { window.__SOLOPROP = id; window.__seek(n, t); }", [clip, t, prop])
    solo = Image.open(io.BytesIO(pg.screenshot())).convert("RGB")
    pg.evaluate("([n, t]) => { window.__SOLOPROP = null; window.__seek(n, t); }", [clip, t])
    full = Image.open(io.BytesIO(pg.screenshot())).convert("RGB")
    s, fl = solo.load(), full.load()
    W, H = solo.size
    mine = lambda x, y: 0 <= x < W and 0 <= y < H and abs(s[x, y][0] - 255) + s[x, y][1] + abs(s[x, y][2] - 255) > 150
    out = []
    for b in boxes:
        x0, y0, x1, y1 = b["box"]
        w, h = x1 - x0, y1 - y0
        m = int(.35 * w)
        band = range(x0 - m, x1 + m + 1)
        above = sum(1 for x in band for y in range(int(y0 - .3 * h), y0) if mine(x, y))
        below = sum(1 for x in band for y in range(y1 + 1, int(y1 + .3 * h) + 1) if mine(x, y))
        behind = sum(1 for x in range(x0, x1 + 1) for y in range(y0, y1 + 1) if mine(x, y) and sum(abs(a - c) for a, c in zip(s[x, y], fl[x, y])) > 90)
        out.append((b["id"], above, below, behind))
    return out


@pytest.mark.parametrize("name", [pytest.param("park-day", marks=pytest.mark.xfail(strict=True, reason="P61 open: the swing's legs pass behind Nana's head at 5.93, 9.45 and 9.7 s; judged densely, no clean angle is left for her walk (2-4 least-bad shots), docs/gaps.md P61")), "demo-cams"])
def test_no_swing_leg_runs_up_behind_a_head(cat, name):
    """(P61) park-day 9.15-11.47 s (render 954ee37): the swing's front leg, a slanted rod, was drawn straight down behind
    Nana's head in the wide shot, as if it grew out of it; the tall-behind-a-head rule (P56) judged upright pieces only.
    Every shot of the automatic cut, every 0.25 s, with the swing drawn alone and then in the full frame: no face has
    the swing showing both just above and just below the head (within 0.35 of the head's width each side) while the
    head is drawn over it."""
    film = fm.Film(ROOT / "films" / f"{name}.yaml")
    spec, probs, ex, steps = fm.check_film(film, cat=cat)
    assert probs == [], probs
    html = fm.page_html("sw", fm.plugin_files(film.plugins), film.library, spec, True)
    bad, seen = [], 0
    with fm.Page(html) as p:
        sw = p.pg.evaluate("() => Object.entries(window.__COMPILED.world.props).filter(([id, q]) => q.type === 'swing').map(([id]) => id)")
        assert sw, "no swing: the test proves nothing"
        for s in ex["cut"]:
            for k in range(int((s["t1"] - s["t0"] - .1) / .25) + 1):
                t = round(s["t0"] + .05 + .25 * k, 2)
                for prop in sw:
                    for who, above, below, behind in _behind_head(p.pg, "cut", t, prop):
                        seen += 1
                        if above >= 12 and below >= 12 and behind >= 12:
                            bad.append((t, s["camera"], who, prop, above, below, behind))
    assert seen
    assert bad == [], bad[:8]


def test_a_bubble_s_name_tag_shows_the_speaker_s_display_name(cat):
    """demo-chars round 2: a bubble too far from its speaker carries a name tag, and the tag read "mira", the cast id in
    lower case. The automatic cut, every 0.25 s: every name tag drawn on a bubble is the cast member's `name:` when set,
    else the id with a capital first letter; at least one tag is drawn (otherwise the test proves nothing)."""
    film = fm.Film(ROOT / "films" / "demo-chars.yaml")
    spec, probs, ex, steps = fm.check_film(film, cat=cat)                   # measured: the cut the render draws
    assert probs == [], probs
    want = {k: (v or {}).get("name") or k[:1].upper() + k[1:] for k, v in (film.data.get("cast") or {}).items()}
    html = fm.page_html("nt", fm.plugin_files(film.plugins), film.library, spec, True)
    seen, bad = 0, []
    with fm.Page(html) as p:
        D = p.pg.evaluate("() => window.__COMPILED.world.duration")
        for k in range(int(D / .25) + 1):
            t = round(k * .25, 2)
            tags = p.pg.evaluate("([n, t]) => { window.__seek(n, t); return [...document.querySelectorAll('.pm-b')].filter(b => b.querySelector('b')).map(b => [b.dataset.who, b.querySelector('b').textContent]); }", ["cut", t])
            for who, tag in tags:
                seen += 1
                if who in want and tag != want[who]:
                    bad.append((t, who, tag, want[who]))
    assert seen, "no bubble carried a name tag: the test proves nothing"
    assert bad == [], bad[:6]


SURPRISE_FILM = """title: Brows
set: {bounds: [0, 0, 200, 200], props: []}
cast:
  mira: {from: mira, at: [100, 100], facing: [100, 200], mood: MOOD}
action:
  - {who: mira, do: wait, dur: 2}
cameras:
  c0: {preset: closeup, who: mira, turn: 0, pitch: 10}
  c1: {preset: closeup, who: mira, turn: 35, pitch: 20}
  c2: {preset: closeup, who: mira, turn: -30, pitch: 35}
  c3: {preset: closeup, who: mira, turn: 15, pitch: 47}
"""


def test_raised_surprised_brows_show_over_the_fringe(tmp_path):
    """(F2) demo-life 5.6 s and Mira's sheet: the raised brows of a surprised face sat under the fringe and the front
    hair hid them, so surprised read only as round eyes (they could rise only 0.04 of the head's height before the
    fringe covered them). Mira in close-ups from eye level to the 47 degree high two-shot, drawn alone with the brows
    painted pure green (window.__BROWCOL): in every view the surprised brows show at least 60% of the pixels the happy
    brows show (and 20 or more), and sit higher by at least 0.07 of the face box's height."""
    import io
    from PIL import Image
    seen = {}
    for mood in ("happy", "surprised"):
        f = tmp_path / f"{mood}.yaml"
        f.write_text(SURPRISE_FILM.replace("MOOD", mood))
        film = fm.Film(f)
        spec, probs, _, _ = fm.check_film(film, measure=False)
        assert probs == [], probs
        html = fm.page_html("br", fm.plugin_files(film.plugins), film.library, spec, True)
        with fm.Page(html) as p:
            p.pg.evaluate("() => { window.__BROWCOL = '#00ff00'; const o = document.getElementById('pm-over'); if (o) o.style.visibility = 'hidden'; }")
            for c in ("c0", "c1", "c2", "c3"):
                box = next(b for b in p.pg.evaluate("([n, t]) => window.__faceBoxes(n, t)", [f"cam:{c}", 1.0]) if b["id"] == "mira")["box"]
                p.pg.evaluate("([n, t]) => { window.__SOLO = 'mira'; window.__seek(n, t); }", [f"cam:{c}", 1.0])
                im = Image.open(io.BytesIO(p.pg.screenshot())).convert("RGB")
                w, px = im.size[0], im.load()
                ys = [y for y in range(im.size[1]) for x in range(w) if px[x, y][1] > 200 and px[x, y][0] < 60 and px[x, y][2] < 60]
                seen[(mood, c)] = (len(ys), (sum(ys) / len(ys) - box[1]) / (box[3] - box[1]) if ys else None)
    views = ("c0", "c1", "c2", "c3")
    assert all(seen[("happy", c)][0] > 20 for c in views), seen
    bad = [(c, seen[("happy", c)], seen[("surprised", c)]) for c in views
           if seen[("surprised", c)][0] < max(20, .6 * seen[("happy", c)][0]) or seen[("happy", c)][1] - seen[("surprised", c)][1] < .07]
    assert bad == [], (bad, seen)


@pytest.mark.parametrize("light_at", ["1.0", "4.0", "8.0"])
def test_a_walker_whose_way_crosses_a_road_goes_over_the_zebra_on_green(tmp_path, light_at):
    """(S32 in the engine) demo-street with Ada sent straight to Sam (no via:): a walk whose way crosses a road goes
    over the nearest zebra crossing, from its near kerb to its far one, and steps onto it only while the light is green
    (the light turned green at 1.0 s, before she reaches the kerb, and at 4.0 and 8.0 s: then she waits at the kerb).
    Measured as ROAD_JS: anyone between the kerbs is on the bars and the light is green, every 0.1 s; and she reaches Sam."""
    text = (ROOT / "films" / "demo-street.yaml").read_text()
    old = "  - {who: ada, do: walk, to: crossing.end, via: [crossing.start], at: 0.5}"
    assert text.count(old) == 1 and text.count("dur: 0.4, at: 1.0}") == 1
    text = text.replace(old, "  - {who: ada, do: walk, to: sam, at: 0.5}").replace("dur: 0.4, at: 1.0}", f"dur: 0.4, at: {light_at}}}")
    text = text.replace("  - {who: ada, do: walk, to: [170, 125], after: prev}\n", "")
    f = tmp_path / "street.yaml"
    f.write_text(text)
    film = fm.Film(f)
    spec, probs, _, _ = fm.check_film(film, measure=False)
    assert probs == [], probs
    html = fm.page_html("b", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        bad = p.pg.evaluate(ROAD_JS)
        crossed, near = p.pg.evaluate("""() => { const W = window.__COMPILED.world, s = W.steps.find(x => x.who === 'ada' && x.r.do === 'walk'), D = W.duration;
          const a = W.pose('ada', s.start), b = W.pose('ada', s.start + s.dur), q = W.pose('sam', s.start + s.dur);
          const z = Object.keys(W.props).find(id => W.props[id].type === 'zebra_crossing'), m = W.point(z + '.start', 0), n = W.point(z + '.end', 0);
          const side = v => Math.sign((n[0] - m[0]) * (v.x - m[0]) + (n[1] - m[1]) * (v.y - m[1]) - .5 * ((n[0] - m[0]) ** 2 + (n[1] - m[1]) ** 2));
          return [side(a) !== side(b), Math.hypot(b.x - q.x, b.y - q.y)]; }""")
    assert crossed, "she never crossed the road: the test proves nothing"
    assert near < 30, near
    assert bad == [], bad[:8]


@pytest.mark.parametrize("time", ["dusk", "night"])
def test_skin_keeps_its_warmth_under_the_dusk_and_night_grades(tmp_path, time):
    """demo-chars round 2 (dusk): Lin's monk-03 skin still read pale grey, though daylight skin is warm (H13): the
    outdoor grade (dusk: tint .84/.70/.82) pulled the skin's hue to grey-violet. Each of the ten Monk tones on a face in a
    close-up, outdoors under the time's grade, drawn alone on magenta (graded as in the full frame): the lower half of the
    face box, median colour in CIE Lab, keeps at least 80% of the published tone's chroma for its lightness (C/L: a grade
    may darken skin, not grey it) and a hue within 30 degrees of it. Before the body key light: hue 84-92 degrees off for
    monk-01 to monk-04 at dusk."""
    import io
    from PIL import Image
    cast = "\n".join(f"  p{i}: {{from: leo, skin: monk-{i:02d}, at: [{30 + 14 * i}, 100], facing: [{30 + 14 * i}, 200]}}" for i in range(1, 11))
    cams = "\n".join(f"  c{i}: {{preset: closeup, who: p{i}}}" for i in range(1, 11))
    f = tmp_path / "skin.yaml"
    f.write_text(f"title: Skin\nset: {{bounds: [0, 0, 200, 200], props: []}}\nenv: {{time: {time}}}\ncast:\n{cast}\naction:\n  - {{who: p1, do: wait, dur: 2}}\ncameras:\n{cams}\n")
    film = fm.Film(f)
    spec, probs, _, _ = fm.check_film(film, measure=False)
    assert probs == []
    pal = film.library["palettes"]["monk"]["colors"]
    html = fm.page_html("b", fm.plugin_files(film.plugins), film.library, spec, True)
    hue = lambda v: math.degrees(math.atan2(v[2], v[1]))
    bad, seen, rows = [], 0, []
    with fm.Page(html) as p:
        p.pg.evaluate("() => { for (const el of [document.documentElement, document.body]) el.style.background = '#ff00ff'; }")
        for i in range(1, 11):
            clip, who = f"cam:c{i}", f"p{i}"
            box = next(b for b in p.pg.evaluate("([n, t]) => window.__faceBoxes(n, t)", [clip, 1.0]) if b["id"] == who)["box"]
            p.pg.evaluate("([n, t, id]) => { window.__SOLO = id; window.__seek(n, t); }", [clip, 1.0, who])
            im = Image.open(io.BytesIO(p.pg.screenshot())).convert("RGB")
            x0, y0, x1, y1 = box
            px = [q for q in im.crop((x0, (y0 + y1) // 2, x1, y1)).getdata() if not (q[0] > 200 and q[1] < 80 and q[2] > 200)]
            assert len(px) > 400, (who, len(px))
            seen += 1
            labs = [_lab(q) for q in px]
            med = [sorted(v[k] for v in labs)[len(labs) // 2] for k in range(3)]
            pub = _lab(tuple(int(pal[f"monk-{i:02d}"][k:k + 2], 16) for k in (1, 3, 5)))
            c, cp = math.hypot(med[1], med[2]), math.hypot(pub[1], pub[2])
            dh = abs((hue(med) - hue(pub) + 180) % 360 - 180)
            sat = (c / max(med[0], 1)) / (cp / pub[0])          # colourfulness for its lightness: a darker grade darkens, it must not grey
            rows.append((f"monk-{i:02d}", round(sat, 2), round(dh), round(med[0]), round(pub[0])))
            if sat < .8 or dh > 30:
                bad.append(rows[-1])
    print("SKIN", time, rows)
    assert seen == 10
    assert bad == [], bad


V_TALK = """title: Two in a V
set: {bounds: [0, 0, 200, 200], props: []}
cast:
  ben: {from: leo, at: [100, 100], facing: [132.4, 76.5]}
  ana: {from: ada, at: [132.4, 76.5], facing: [120.3, 125]}
action:
  - {who: ben, do: wait, dur: 2.5}
  - {who: ben, do: say, text: "Have you seen the new bakery on the corner?", to: ana}
  - {who: ana, do: wait, dur: 1}
edits:
  cut: {auto: true, seed: 1}
"""


V_CASES = {"v": V_TALK,
           "mirror": V_TALK.replace("at: [100, 100], facing: [132.4, 76.5]", "at: [100, 100], facing: [67.6, 76.5]").replace("at: [132.4, 76.5], facing: [120.3, 125]", "at: [67.6, 76.5], facing: [79.7, 125]")}


@pytest.mark.parametrize("case", list(V_CASES))
def test_a_conversation_opens_on_both_faces_where_one_angle_shows_them(tmp_path, cat, case):
    """(E16) a both-faces two-shot exists only in a narrow band of angles when the pair stands almost face to face: the
    speaker's face must read (share at least cos 63 degrees) and the listener's at least side-on (share -0.03 or more). Ben
    speaks to Ana, who stands turned 40 degrees off him: the band is about 10 degrees wide and falls between the edit's
    15-degree search steps and its stock two-shot angles, so the cut went over Ana's shoulder. Measured on the page: some
    yaw shows both faces (the test proves something), and the cut's conversation shot shows the speaker's face at
    cos 63 degrees or more and the listener's at -0.03 or more, at its start, middle and end; also mirrored."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, V_CASES[case])
    assert probs == [], probs
    shots = [s for s in ex["cut"] if s["idiom"] == "conversation"]
    assert shots, [(s["t0"], s["idiom"], s["camera"]) for s in ex["cut"]]
    s = shots[0]
    html = fm.page_html("vt", fm.plugin_files(film.plugins), film.library, spec, True)
    with fm.Page(html) as p:
        r = p.pg.evaluate("""([cam, t0, t1]) => { const C = window.__COMPILED, W = C.world, f = PM.film, SP = Math.cos(63 * f.DEG);
          const ts = [t0 + .25, (t0 + t1) / 2, t1 - .25], share = (id, t, c) => f.faceShare(W, id, t, c);
          let any = 0; for (let y = 0; y < 360; y += .5) if (ts.every(t => { const c = { yaw: y, pitch: 14 }; return share('ben', t, c) >= SP && share('ana', t, c) >= -.03; })) any++;
          return { any, got: ts.map(t => { const c = C.cams[cam].at(t); return [+share('ben', t, c).toFixed(2), +share('ana', t, c).toFixed(2)]; }) }; }""", [s["camera"], s["t0"], s["t1"]])
    assert r["any"] >= 4, f"no angle shows both faces: the test proves nothing ({r})"
    assert all(b >= math.cos(math.radians(63)) - 1e-6 and a >= -.03 for b, a in r["got"]), (s["camera"], s["why"][:120], r)


BACK_SHARE = math.cos(math.radians(110))   # turned further away than this: a back of head, not a three-quarter back
HEADS_JS = """([cam, t]) => { const W = window.__COMPILED.world, film = PM.film, c = window.__film.camAt(cam, t);
  return film.inView(c, vb => Object.values(W.actors).filter(a => film.HAS_FACE.includes(a.ch.kind)).flatMap(a => {
    const q = W.pose(a.id, t); if (q.off || (q.fade == null ? 1 : q.fade) < .5) return [];
    let an; try { an = a.ch.anchors(q, { base: W.base }); } catch (e) { return []; }
    const r = (an.top[2] - an.head[2]) / 1.25, pts = [[r, 0, 0], [-r, 0, 0], [0, r, 0], [0, -r, 0], [0, 0, r], [0, 0, -r]].map(d => P(an.head[0] + d[0], an.head[1] + d[1], an.head[2] + d[2]));
    const xs = pts.map(v => (v[0] - vb[0]) / vb[2]), ys = pts.map(v => (v[1] - vb[1]) / vb[3]);
    return [{ id: a.id, share: film.faceShare(W, a.id, t, c), box: [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)] }]; })); }"""


def _area(b):
    return max(0, b[2] - b[0]) * max(0, b[3] - b[1])


def _clip(b, o=(0, 0, 1, 1)):
    return [max(b[0], o[0]), max(b[1], o[1]), min(b[2], o[2]), min(b[3], o[3])]


@pytest.mark.parametrize("name", ["demo-chars", "demo-cams", "demo-life", "demo-street"])
def test_a_back_of_head_never_fills_the_frame_or_covers_the_speaker(cat, name):
    """(review of f13feda, gap 1) demo-chars 2.8-5.2 s: Bo's back of head, drawn about 4x Mira's head beside it, took the
    frame and half hid her while she spoke; the shoulder of an over-the-shoulder shot was let off whatever its size. In
    every shot of the measured cut, at two of its start, middle and end, a person turned further away than 110 degrees
    (face share under cos 110) has a head, as drawn (the head's anchor and radius on screen), filling at most 15% of the
    frame, covering under a third of the speaker's head and drawn at most twice the speaker's head. A three-quarter back
    is fine."""
    film = fm.Film(ROOT / "films" / f"{name}.yaml")
    spec, probs, ex, steps = fm.check_film(film, cat=cat)
    assert probs == [], probs
    says = [st for st in steps if st["do"] == "say"]
    bad = []
    with fm.Page(fm.page_html("bh", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        for s in ex["cut"]:
            if s["idiom"] == "establish":
                continue
            hits = {}
            for t in (s["t0"] + .25, (s["t0"] + s["t1"]) / 2, s["t1"] - .25):
                sp = next((st["who"] for st in says if st["start"] <= t < st["end"]), None)
                heads = {h["id"]: h for h in p.pg.evaluate(HEADS_JS, [s["camera"], t])}
                spb = _clip(heads[sp]["box"]) if sp in heads and _area(_clip(heads[sp]["box"])) > 0 else None
                for i, h in heads.items():
                    if i == sp or h["share"] >= BACK_SHARE:
                        continue
                    b = h["box"]
                    fill = _area(_clip(b))
                    cover = _area(_clip(b, spb)) / _area(spb) if spb else 0
                    big = _area(_clip(b)) / _area(spb) if spb else 0
                    if fill > .15 or cover > .33 or big > 2:
                        hits.setdefault(i, []).append((round(t, 2), round(fill, 2), round(cover, 2), round(big, 1)))
            bad += [(s["t0"], s["camera"], i, v) for i, v in hits.items() if len(v) >= 2]
    assert bad == [], bad[:8]


def test_bubble_tail_check_refuses_an_on_screen_speaker_without_a_tail():
    """(gap G8, review of f13feda) demo-chars 2.8-5.2 s at f13feda: Mira, on screen, spoke from a corner box naming her,
    with no tail, and the bubble_tail check passed it (a name was allowed instead of a tail). The check's rows are only
    for a speaker whose face is on screen (BUBBLE_TAILS_JS): there a name never stands in for a tail."""
    named = {"clip": "cut", "t": 4.0, "who": "mira", "named": True, "tail": None}
    bare = dict(named, named=False)
    ok = dict(named, named=False, tail={"len": 80.0, "base": 26.0, "toFace": .6})
    assert [f[3] for f in fmz.bubble_faults([named])] == ["on screen, no tail (named only)"]
    assert [f[3] for f in fmz.bubble_faults([bare])] == ["on screen, no tail and no name"]
    assert fmz.bubble_faults([ok]) == []


SPEAKER_FACE = .07   # brow to chin of a speaker, of the frame height: at 5.8% (Sam's head about 8%) the line played on a wide


@pytest.mark.parametrize("name", ["demo-cams", "tea-time"])
def test_a_line_never_plays_on_a_wide(cat, name):
    """(review of f13feda, gap 3) demo-cams 12.76-15.92 s: the 'speaker' shot on Sam was a high wide, his face 5.8% of
    the frame height (head about 8%); tea-time: both lines played on wides with Nana's head at 6-8%. The floor was 5%.
    Every line's speaker, 0.3 s in and at its middle, has a face (brow to chin) at least 7% of the frame height in the
    measured cut."""
    film = fm.Film(ROOT / "films" / f"{name}.yaml")
    spec, probs, ex, steps = fm.check_film(film, cat=cat)
    assert probs == [], probs
    shots, bad = ex["cut"], []
    with fm.Page(fm.page_html("lw", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        for st in (st for st in steps if st["do"] == "say"):
            for t in (st["start"] + .3, (st["start"] + st["end"]) / 2):
                s = next(s for s in shots if s["t0"] <= t < s["t1"])
                f = p.pg.evaluate("([cam, id, t]) => { const C = window.__COMPILED; return PM.film.faceSize(C.world, C.cams[cam].at(t), id, t); }", [s["camera"], st["who"], t])
                if f < SPEAKER_FACE:
                    bad.append((round(t, 2), s["camera"], st["who"], round(f, 3)))
    assert bad == [], bad[:8]


LISTEN_SEEN = .08   # a listener's face share floor: a true profile scores 0.00; Sam at 0.05 read three-quarter back (only a beard edge and one eye)


@pytest.mark.parametrize("name", ["demo-cams", "demo-life"])
def test_a_two_shot_shows_the_listener_more_than_in_profile(cat, name):
    """(review of f13feda, items 0a and 0h) the both-faces two-shot let a profile pass: demo-cams 2.8-6.06 s showed Sam
    three-quarter back, only his beard edge and one eye (share 0.05), while Mira greeted him; demo-life 5.13-6.53 s showed
    Leo in profile or back while Mira greeted him. In every conversation two-shot of the measured cut, each of the pair
    whose head is in frame scores a face share of at least 0.08 (a profile, with a margin: the measured share of a true
    profile is 0.00, Sam's was 0.05) at the shot's start, middle and end; only the shoulder of an over-the-shoulder shot
    is let off."""
    film = fm.Film(ROOT / "films" / f"{name}.yaml")
    spec, probs, ex, _ = fm.check_film(film, cat=cat)
    assert probs == [], probs
    shots = [s for s in ex["cut"] if s["idiom"] == "conversation" and " + " in (s["subject"] or "")]
    assert shots, "no conversation shot: the test proves nothing"
    bad = []
    with fm.Page(fm.page_html("ls", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        for s in shots:
            for t in (s["t0"] + .25, (s["t0"] + s["t1"]) / 2, s["t1"] - .25):
                for a in p.pg.evaluate(TWO_SHOT_FACES_JS, [s["camera"], t, s["subject"].split(" + ")]):
                    if a["on"] and a["inF"] and not a["shoulder"] and a["share"] < LISTEN_SEEN:
                        bad.append((s["t0"], round(t, 2), s["camera"], a["id"], round(a["share"], 2)))
    assert bad == [], bad[:8]


@pytest.mark.parametrize("name", ["demo-life", "demo-cams"])
def test_restaged_conversations_open_on_both_faces(cat, name):
    """(docs/gaps.md E16b, E16c, E16e) the restaged films: every conversation two-shot of the measured cut shows each of
    the pair whose head is in frame at least side-on (face share >= -0.03 at the shot's start, middle and end), with no
    exception taken; only the shoulder of an over-the-shoulder shot is let off. demo-life 4.97 s showed Leo's back (-0.23)
    until Leo turned out of the line on Mira's first line (the stage cheat); demo-cams
    showed Sam's back at 2.4 s (-0.41) and 9.5 s (-0.19) until he faced out of the line from the start and again after his
    line (to Mira for it)."""
    film = fm.Film(ROOT / "films" / f"{name}.yaml")
    spec, probs, ex, _ = fm.check_film(film, cat=cat)
    assert probs == [], probs
    shots = [s for s in ex["cut"] if s["idiom"] == "conversation" and " + " in (s["subject"] or "")]
    assert shots, "no conversation shot: the test proves nothing"
    bad = []
    with fm.Page(fm.page_html("rb", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        for s in shots:
            for t in (s["t0"] + .25, (s["t0"] + s["t1"]) / 2, s["t1"] - .25):
                for a in p.pg.evaluate(TWO_SHOT_FACES_JS, [s["camera"], t, s["subject"].split(" + ")]):
                    if a["on"] and a["inF"] and not a["shoulder"] and a["share"] < -.03:
                        bad.append((s["t0"], round(t, 2), s["camera"], a["id"], round(a["share"], 2)))
    assert bad == [], bad[:8]


BENT_WALK = """title: A bent walk to the mailbox
set: garden
cast:
  mira: {from: mira, facing: path.mid}
action:
  - {do: open, what: house.door, at: 0.5, dur: 1.2}
  - {who: mira, do: enter, from: house.door, at: 1.25, fade: 0.35}
  - {who: mira, do: walk, along: path, at: 2.2, speed: 21}
  - {who: mira, do: turn, to: box}
  - {who: mira, do: open, what: box.door, dur: 0.7}
  - {who: mira, do: take, what: box.letter, dur: 1.8}
  - {do: set, what: box.flag, to: 0, with: prev, dur: 0.6}
  - {who: mira, do: walk, to: [154, 54]}
  - {who: mira, do: turn, to: "cam:main", dur: 0.8}
  - {who: mira, do: wave, dur: 2.6}
cameras:
  main:
    keys:
      - {t: 0,    yaw: 28, pitch: 30, c: [100, 110, 30], e: 118}
      - {t: 2.2,  yaw: 36, pitch: 30, c: [92, 128, 28],  e: 92}
      - {t: 5.0,  yaw: 52, pitch: 28, c: follow, e: 62}
      - {t: 8.4,  yaw: 64, pitch: 26, c: follow, e: 50}
      - {t: 11.6, yaw: 70, pitch: 26, c: box.front, e: 40, lift: 17}
      - {t: 15.4, yaw: 64, pitch: 26, c: box.front, e: 40, lift: 16}
      - {t: 18,   yaw: 30, pitch: 30, c: [100, 105, 30], e: 116}
    who: mira
  wide: {preset: master, yaw: 30, pitch: 32, distance: 120}
  low: {keys: [{t: 0, yaw: 95, pitch: 9, c: follow, e: 52, lift: 4}, {t: 18, yaw: 115, pitch: 9, c: follow, e: 52, lift: 4}], who: mira}
  eye: {preset: eye_level, who: mira, yaw: 80, distance: 48, avoid: false}
  top: {preset: top, who: mira, yaw: 45, distance: 60}
  reverse: {preset: reverse, who: mira, yaw: 215, pitch: 26, distance: 55, avoid: false}
  ots: {preset: over_shoulder, who: mira, at: box}
  path_side: {preset: wide, who: mira, yaw: 315, pitch: 16, distance: 33}
  at_box: {preset: medium, who: mira, yaw: 225, pitch: 16, distance: 50}
  wave: {preset: medium, who: mira, yaw: 35, pitch: 16, distance: 44, avoid: false}
edits:
  auto: {auto: true, seed: 1}
"""


def test_a_bent_walk_holds_the_side_of_the_line_as_it_is_at_the_cut(tmp_path, cat):
    """(RS6c) Mira walks the garden's stepping stones (first leg east, last leg south past the mailbox, 90 degrees round)
    and arrives at the box. The edit kept the side of a walk's line as a sign taken against the walk's FIRST leg, so on
    the last leg it named the other half of the set: every clean angle of the arrival (the face, the box clear of it)
    read as 'crosses the line' and the arriving shot settled for a least-bad camera (miras-letter 8.82 s). The held side
    is the side the shot before stands on, against the walk's way now: the auto cut has no least-bad shot."""
    film, spec, probs, ex, steps = _film_page(tmp_path, cat, BENT_WALK)
    assert probs == [], probs
    walk = next(s for s in ex["auto"] if s["idiom"] == "arriving")
    assert (walk["line"] or "").startswith("travel:mira"), "no arriving shot on the walk's line: the test proves nothing"
    least = [(s["t0"], s["why"]) for s in ex["auto"] if s["why"].startswith("nothing passed")]
    assert least == [], least


def test_a_walk_s_side_is_not_re_taken_from_a_least_bad_shot(cat):
    """(RS6c) tea-time: Nana's walk bends after the 2.4 s shot, which settled for a least-bad camera. Re-taking the held
    side from that forced compromise turned the next shot of the walk (4.78 s) least bad for crossing alone; the side
    stays the one the last clean shot set. No shot of the cut is least bad for crossing a walk's line alone."""
    film = fm.Film(ROOT / "films" / "tea-time.yaml")
    spec, probs, ex, steps = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    alone = [(s["t0"], s["why"]) for shots in ex.values() for s in shots if s["why"].startswith("nothing passed")
             and all(w.startswith("crosses the line (travel:") for w in s["why"].split("least bad: ", 1)[1].split("; held on")[0].split("; "))]
    assert alone == [], alone
