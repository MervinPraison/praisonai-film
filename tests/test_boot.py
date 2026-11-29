"""The film page's boot (PM.boot: compile + automatic edit) gives the same cut whatever its world memo keeps: the cut is
a function of the film, never of which times were asked first (preqa, docs/gaps.md P boot). miras-letter's cut was
three different cuts with the memo keyed on toFixed(4) and capped at 400, capped at 40000, and with no memo."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_film import ROOT, cat, fm  # noqa: E402,F401

MEMO = "let F = W._memo.get(k); if (F) return F;"
FP = """() => JSON.stringify({edits: window.__COMPILED.cfg.edits, explain: window.__EXPLAIN, problems: (window.__PROBLEMS || []).map(p => p.msg)})"""


@pytest.mark.parametrize("name", ["miras-letter", "demo-cams"])   # demo-cams: facings set from memoised stale poses while the cast was placed (P-B2, cams2)
def test_the_automatic_cut_is_the_same_with_the_world_memo_off(cat, name):
    film = fm.Film(ROOT / "films" / f"{name}.yaml")
    spec, probs, ex, _ = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    html = fm.page_html("bm", fm.plugin_files(film.plugins), film.library, spec, True)
    assert html.count(MEMO) == 1, "the W.at memo line moved: update MEMO"
    got = []
    for h in (html, html.replace(MEMO, "let F = null;")):
        with fm.Page(h, (480, 270)) as p:
            got.append(json.loads(p.pg.evaluate(FP)))
    assert got[0]["edits"] == got[1]["edits"], (got[0]["edits"], got[1]["edits"])
    assert got[0]["explain"] == got[1]["explain"]


# ---------- boot speed (docs/gaps.md P-B4) ----------
CAMS = """() => { const C = window.__COMPILED.cams, ts = [0, 1.3, 2.6, 5.05, 7.77, 11.2];
  return Object.keys(C).map(n => [n, C[n].preset, !!C[n].auto, ts.map(t => { const c = C[n].at(t); return [c.yaw, c.pitch, c.e, c.c]; })]); }"""


def _page_html(cat, name, title="bt"):
    film = fm.Film(ROOT / "films" / f"{name}.yaml")
    spec, probs, ex, _ = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    return fm.page_html(title, fm.plugin_files(film.plugins), film.library, spec, True)


def _boot(html, size=(480, 270)):
    with fm.Page(html, size) as p:
        return {"fp": p.pg.evaluate(FP), "cams": p.pg.evaluate(CAMS),
                "hit": p.pg.evaluate("() => !!window.__EDIT_CACHE"), "rec": p.pg.evaluate("() => !!window.__EDIT_REC"),
                "built": p.pg.evaluate("() => PM.autoEdit.builtAt(3.1).map(x => [x.inst.id, x.parts.map(q => q.box)])")}


@pytest.mark.parametrize("name", ["demo-life"])
def test_a_second_page_of_a_film_replays_the_same_cut_and_cameras_from_the_edit_cache(cat, name, tmp_path, monkeypatch):
    """The edit cache (bin/film Page): a second Page of the same film takes the automatic edit from disk and gives the
    same cut, explain rows, camera list (names, order, presets) and every camera's view, as judging it fresh does."""
    monkeypatch.setenv("FILM_CACHE_DIR", str(tmp_path))
    monkeypatch.setenv("FILM_CACHE", "1")
    monkeypatch.delenv("FILM_CACHE_VERIFY", raising=False)
    monkeypatch.delenv("FILM_EDIT_CACHE", raising=False)
    html = _page_html(cat, name)
    a = _boot(html)
    assert not a["hit"] and a["rec"], "the first page judged the edit and recorded it"
    assert list(tmp_path.glob("autoedit/*/*.json")), "nothing stored in the edit cache"
    b = _boot(html)
    assert b["hit"] and not b["rec"], "the second page did not replay the edit cache"
    monkeypatch.setenv("FILM_EDIT_CACHE", "0")
    c = _boot(html)
    assert not c["hit"]
    for x in (b, c):
        assert x["fp"] == a["fp"], "the replayed edit differs (as JSON text: key order included) from the judged one"
        assert x["cams"] == a["cams"]
        assert x["built"] == a["built"]


def test_a_change_to_the_page_s_code_is_a_new_edit_cache_key(cat, tmp_path, monkeypatch):
    """Any change to a src/ file is a new page, so a new key: the edit is judged again, never read stale (a change that
    alters the cut here: the shortest shot 1.6 -> 3.2 s)."""
    monkeypatch.setenv("FILM_CACHE_DIR", str(tmp_path))
    monkeypatch.setenv("FILM_CACHE", "1")
    monkeypatch.delenv("FILM_EDIT_CACHE", raising=False)
    monkeypatch.delenv("FILM_CACHE_VERIFY", raising=False)
    html = _page_html(cat, "demo-life")
    old = "min_shot: 1.6, establish"
    assert html.count(old) == 1, "src/edit.js's defaults moved: update the test"
    a = _boot(html)
    changed = html.replace(old, "min_shot: 3.2, establish")
    b = _boot(changed)
    assert not b["hit"] and b["rec"], "a changed src file read the old edit from the cache"
    assert json.loads(b["fp"])["edits"] != json.loads(a["fp"])["edits"], "the change did not change the cut: pick another"
    c = _boot(changed)
    assert c["hit"] and c["fp"] == b["fp"]


BUILDS = """() => { const W = window.__COMPILED.world, ts = Array.from({length: 120}, (_, k) => +(k * W.duration / 120).toFixed(3));
  const memo = PM.autoEdit.builtFor(W), fresh = PM.autoEdit.builtFor(W, true);
  let n = 0; const real = PM.film.placedBuild; PM.film.placedBuild = function(){ n++; return real.apply(this, arguments); };
  const strip = b => b.map(x => [x.inst.id, x.parts.map(q => [q.id || null, q.box || null, !!q.flat, !!q.blocks, q.pieces || null, q.normal || null])]);
  const a = ts.map(t => JSON.stringify(strip(memo(t)))); const builds = n;
  const b = ts.map(t => JSON.stringify(strip(fresh(t)))); PM.film.placedBuild = real;
  return { same: a.every((x, i) => x === b[i]), differ: ts.filter((t, i) => a[i] !== b[i]).slice(0, 3), builds, perTime: n - builds,
           steam: b.some(x => /steam/.test(x)), moving: new Set(b.map(x => x)).size }; }"""


@pytest.mark.parametrize("name", ["tea-time"])
def test_props_are_built_once_per_state_and_still_match_a_build_at_every_time(cat, name, monkeypatch):
    """builtAt (src/edit.js builtFor): a prop whose build reads neither ctx.t nor ctx.view is built once per state, not
    once per time (park-day: 550 times x every prop was 11 of 23 s of boot). tea-time's kettle and mug steam read ctx.t
    (puffs that move): those must still be built per time, so every part box equals a build at that very time."""
    monkeypatch.setenv("FILM_EDIT_CACHE", "0")
    with fm.Page(_page_html(cat, name), (480, 270)) as p:
        r = p.pg.evaluate(BUILDS)
    assert r["steam"], "no steam drawn in tea-time: the test no longer covers a build that reads the time"
    assert r["same"], f"a prop built once per state differs from its build at the time: {r['differ']}"
    assert r["builds"] * 3 < r["perTime"], f"props still built at every time: {r['builds']} builds vs {r['perTime']} per time"


@pytest.fixture(scope="module")
def park_prof(cat):
    """park-day booted once with FILM_PROFILE (window.__PROF) and the edit cache off: the counts the boot3 tests read."""
    import os
    old = {k: os.environ.get(k) for k in ("FILM_EDIT_CACHE", "FILM_PROFILE")}
    os.environ.update(FILM_EDIT_CACHE="0", FILM_PROFILE="1")
    try:
        with fm.Page(_page_html(cat, "park-day"), (480, 270)) as p:
            prof = p.pg.evaluate("() => window.__PROF")
            anchors = p.pg.evaluate(ANCHORS)
            boxes = p.pg.evaluate(NEARBOX)
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    return {"prof": prof, "anchors": anchors, "nearbox": boxes}


def _n(prof, k):
    return prof.get(k, {"n": 0})["n"]


def test_skims_tests_the_corner_box_before_building_a_hull(park_prof):
    """skims (src/edit.js; 5.4 of park-day's 12 s once props were built per state, 16 of 45 s on massedcomputemain): a
    piece the flier's feet are beside or below is passed over on its screen box, worked out from its middle (P is
    affine), before its eight corners are projected and a hull is sorted. Counted in the profile, park-day: Pip flies."""
    prof = park_prof["prof"]
    boxes, pieces, hulls = _n(prof, "measure: skims boxes"), _n(prof, "measure: skims pieces"), _n(prof, "measure: skims hulls")
    assert boxes > 1000, boxes
    assert hulls <= pieces and pieces * 10 < boxes, f"{pieces} pieces projected for {boxes} boxes"


def test_overlaps_and_feet_touch_pass_over_a_prop_off_its_screen_box(park_prof):
    """overlapsAt and feetTouch (src/edit.js, boot3): a part whose screen box the feet are well off is passed over before
    its corners are projected (the hull of overlapsAt, the top edge of feetTouch)."""
    prof = park_prof["prof"]
    ob, oh = _n(prof, "measure: overlapsAt boxes"), _n(prof, "measure: overlapsAt hulls")
    fb, fe = _n(prof, "measure: feetTouch boxes"), _n(prof, "measure: feetTouch edges")
    assert ob > 1000 and fb > 1000, (ob, fb)
    assert oh * 4 < ob, f"overlapsAt: {oh} hulls for {ob} boxes"
    assert fe * 4 < fb, f"feetTouch: {fe} edge tests for {fb} boxes"


def test_a_camera_track_is_smoothed_once_per_actor_and_time(park_prof):
    """W.smoothBy (src/stage.js, boot3): the edit's candidate cameras on one actor smooth the same track; it is worked
    out once per (what, width, exact time) and handed to the others."""
    prof = park_prof["prof"]
    calls, made = _n(prof, "measure: smoothBy"), _n(prof, "measure: smoothBy worked out")
    assert calls > 1000, calls
    assert made * 5 < calls, f"{made} smoothings worked out for {calls} asked"


def test_props_footprints_are_worked_out_once_per_world(cat, monkeypatch):
    """footprints (src/stage.js feetOf, boot3): planAction hands each step a view of the world (Object.create(W)); the
    footprints were stored on that view, so every walk worked them out again (demo-chars: 1.5 of 1.8 s of planning).
    Once per world now: at most once for each of the two plan passes."""
    monkeypatch.setenv("FILM_EDIT_CACHE", "0")
    monkeypatch.setenv("FILM_PROFILE", "1")
    with fm.Page(_page_html(cat, "demo-chars"), (480, 270)) as p:
        prof = p.pg.evaluate("() => window.__PROF")
    assert 1 <= _n(prof, "plan: footprints") <= 2, _n(prof, "plan: footprints")


ANCHORS = """() => { const out = []; const C = window.__COMPILED, W = C && (C.W || C.world);
  if (!W) return { error: 'no world on window.__COMPILED: ' + Object.keys(C || {}).join(',') };
  for (const id of Object.keys(W.actors)) for (const t of [1, 7.5, 15.25]){ const q = W.pose(id, t), ch = W.actors[id].ch;
    const a = ch.anchors(q, { base: W.base }), b = ch.anchors(q, { base: W.base });
    const c = Object.assign({}, q), f1 = ch.anchors(c, { base: W.base }), f2 = ch.anchors(c, { base: W.base });
    out.push({ id, t, kept: a === b, freshKept: f1 === f2, same: JSON.stringify(a) === JSON.stringify(f1) }); }
  return out; }"""

NEARBOX = """() => { let bad = 0, n = 0, out = 0; const r = (() => { let s = 7; return () => (s = (s * 16807) % 2147483647) / 2147483647; })();
  const y0 = YAW, p0 = PITCH;
  try { for (let k = 0; k < 400; k++){ setView(r() * 360, 1 + r() * 85);
    const x0 = r() * 200 - 100, yy0 = r() * 200 - 100, z0 = r() * 40, b = [x0, yy0, z0, x0 + r() * 40, yy0 + r() * 40, z0 + r() * 40];
    const pts = []; for (const x of [b[0], b[3]]) for (const y of [b[1], b[4]]) for (const z of [b[2], b[5]]) pts.push(P(x, y, z));
    const xs = pts.map(v => v[0]), ys = pts.map(v => v[1]);
    for (let j = 0; j < 20; j++){ const q = [Math.min(...xs) - 50 + r() * (Math.max(...xs) - Math.min(...xs) + 100), Math.min(...ys) - 50 + r() * (Math.max(...ys) - Math.min(...ys) + 100)];
      const inBox = q[0] >= Math.min(...xs) && q[0] <= Math.max(...xs) && q[1] >= Math.min(...ys) && q[1] <= Math.max(...ys), near = PM.nearBox(q, ...b); n++;
      if (inBox && !near) bad++; if (!inBox && near) out++; } } } finally { setView(y0, p0); }
  return { n, bad, loose: out }; }"""


def test_settled_poses_keep_their_anchors_and_others_do_not(park_prof):
    """src/kinds/_cast.js (boot3): a pose W.at has folded (PM.settledPoses) keeps its anchors (asked twice: the same
    object); a pose made elsewhere (a copy) is worked out each time, and both give the same anchors."""
    rows = park_prof["anchors"]
    assert isinstance(rows, list) and rows, rows
    assert all(r["kept"] for r in rows), [r for r in rows if not r["kept"]][:3]
    assert not any(r["freshKept"] for r in rows), "a pose the world never folded had its anchors kept"
    assert all(r["same"] for r in rows), [r for r in rows if not r["same"]][:3]


def test_near_box_holds_every_point_in_the_corners_screen_box(park_prof):
    """PM.nearBox (src/edit.js, boot3): never says no to a point inside the eight corners' screen box (else a skim, a
    drawn-on or a feet-touch verdict could be lost), and is not loose by more than its rounding margin."""
    r = park_prof["nearbox"]
    assert r["n"] == 8000 and r["bad"] == 0, r
    assert r["loose"] == 0, r


def test_a_page_that_does_not_load_in_time_is_a_page_load_timeout(monkeypatch):
    """A film page whose boot outlasts FILM_PAGE_TIMEOUT_MS raises bin/film's PageLoadTimeout (its message says INFRA),
    which tools/stagetest.py reports as INFRA and never as a test failure that stops the other films (P-B4)."""
    monkeypatch.setenv("FILM_PAGE_TIMEOUT_MS", "1500")
    html = "<!doctype html><html><body><script>const t0 = Date.now(); while (Date.now() - t0 < 6000) {}</script></body></html>"
    with pytest.raises(fm.PageLoadTimeout) as e:
        with fm.Page(html, (320, 200)):
            pass
    assert "INFRA" in str(e.value)
    sys.path.insert(0, str(ROOT / "tools"))
    import stagetest
    assert stagetest.INFRA_RE.search(f"{type(e.value).__name__}: {e.value}")
