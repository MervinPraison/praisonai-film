"""praisonai-motion sets lane: every prop, ground and library set draws, from every side, deterministically; state
keys, the cutaway, anchors and the error listings behave as docs/architecture.md §2.2, §2.3, §2.7 say.
Behaviour only: each test drives the real page (scenes/set-sheet/set-sheet.html, which loads every plugin file).
Needs Playwright + Chromium (`python3 -m playwright install chromium`)."""
from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bin"))
from film_chromium import FONTS_READY_JS  # noqa: E402
SHEET = ROOT / "scenes" / "set-sheet" / "set-sheet.html"
YAWS = [30, 120, 210, 300]


@pytest.fixture(scope="module")
def page():
    from conftest import shared_browser  # bin/film's Chromium: a second sync_playwright fails under xdist (R4-10b)
    # Chrome's partial raster re-rasters only the changed part of a tile; with the hand-drawn noise filter a few
    # pixels at that boundary then depend on the PREVIOUS frame (measured: 120 px of 518k). Full raster makes a
    # frame a pure function of t, which is what is being tested here.
    b = shared_browser()
    pg = b.new_page(viewport={"width": 960, "height": 540})
    errs: list[str] = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto(SHEET.as_uri())
    pg.evaluate(FONTS_READY_JS)
    pg.wait_for_timeout(400)
    assert not errs, errs
    pg.errs = errs
    yield pg
    pg.close()


# draws a set from four yaws (cutaway applied) and returns, per yaw, any bad token found in the SVG
DRAW_ALL = """([spec, yaws]) => { const set = PM.buildSet(spec); const out = [];
  for (const yaw of yaws){ setView(yaw, 30); worldLight(105);
    const view = {yaw, pitch: 30}, svg = set.render(set.state0(), {view, t: .7, hide: set.cutaway(view, null)});
    const bad = ['NaN', 'undefined', 'Infinity', 'null'].filter(w => svg.includes(w));
    out.push([yaw, bad, svg.length]); }
  return out; }"""


def _check_draws(page, spec):
    for yaw, bad, n in page.evaluate(DRAW_ALL, [spec, YAWS]):
        assert not bad, f"{spec}: yaw {yaw}: SVG contains {bad}"
        assert n > 500, f"{spec}: yaw {yaw}: almost nothing drawn ({n} chars)"


def test_the_sheet_is_generated_from_the_current_files():
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "build_set_sheet.py"), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr


def test_the_kits_are_all_there(page):
    props = set(page.evaluate("() => PM.list('prop')"))
    want = {"house", "tree", "bush", "mailbox", "stepping_stones", "road", "pavement", "zebra_crossing", "lamp_post", "car",
            "bus_stop", "shop_front", "bench", "bin", "traffic_light", "pond", "fence", "flower_bed", "picnic_table", "swing",
            "rock", "room", "table", "chair", "sofa", "bed", "rug", "lamp", "shelf", "plant", "tv", "window", "counter",
            "fridge", "stove", "kettle", "mug", "desk", "monitor", "laptop", "office_chair", "whiteboard"}
    assert want <= props, want - props
    assert set(page.evaluate("() => PM.list('ground')")) >= {"grass", "street", "floor", "sand", "plain"}
    assert set(page.evaluate("() => Object.keys(window.__LIBRARY.sets)")) >= {"garden", "street_corner", "park", "living_room", "kitchen", "office", "cafe"}


@pytest.mark.parametrize("h", [0, 90, 180, 270, 37])
def test_every_prop_draws_at_every_heading_from_every_side(page, h):
    for name in page.evaluate("() => PM.list('prop')"):
        _check_draws(page, {"ground": "plain", "bounds": [-90, -90, 90, 90], "props": [{"id": "p", "type": name, "at": [0, 0], "h": h}]})
    assert not page.errs, page.errs


def test_every_ground_draws(page):
    for g in page.evaluate("() => PM.list('ground')"):
        _check_draws(page, {"ground": g, "bounds": [0, 0, 120, 100], "props": []})
    _check_draws(page, {"ground": {"type": "floor", "kind": "tile"}, "bounds": [0, 0, 120, 100]})
    _check_draws(page, {"ground": {"type": "floor", "kind": "carpet"}, "bounds": [0, 0, 120, 100]})
    _check_draws(page, {"ground": {"type": "street", "pavements": [[0, 0, 30, 100]]}, "bounds": [0, 0, 120, 100]})


def test_every_library_set_draws_from_every_side(page):
    for name in page.evaluate("() => Object.keys(window.__LIBRARY.sets)"):
        _check_draws(page, name)
    assert not page.errs, page.errs


def test_the_same_time_renders_the_same_pixels(page):
    shots = []
    for clip, t in (("set:living_room", 3.3), ("set:living_room", 7.9), ("set:living_room", 3.3), ("prop:car", 2.0), ("prop:car", 2.0)):
        page.evaluate("([n, t]) => window.__seek(n, t)", [clip, t])
        shots.append(hashlib.sha256(page.screenshot()).hexdigest())
    assert shots[0] == shots[2] != shots[1]
    assert shots[3] == shots[4]


# every state key of every prop: drawn at its default and at the other end of its range, from four sides;
# returns the keys whose drawing never changed
STATE_KEYS = """() => { const dead = [];
  for (const name of PM.list('prop')){ const def = PM.get('prop', name), keys = Object.keys(def.state || {});
    if (!keys.length) continue;
    const set = PM.buildSet({ground: 'plain', bounds: [-90, -90, 90, 90], props: [{id: 'p', type: name, at: [0, 0]}]}), inst = set.props[0];
    for (const k of keys){ const [lo, hi] = (def.ranges && def.ranges[k]) || [0, 1], v0 = def.state[k];
      const other = Object.assign({}, def.state, {[k]: v0 === hi ? lo : hi});
      let changed = false;
      for (const yaw of [30, 120, 210, 300]){ setView(yaw, 30); worldLight(105);
        const ctx = {view: {yaw, pitch: 30}, t: .4};
        const a = inst.build(def.state, ctx).parts.map(p => p.svg).join(''), b = inst.build(other, ctx).parts.map(p => p.svg).join('');
        if (a !== b){ changed = true; break; } }
      if (!changed) dead.push(name + '.' + k); } }
  return dead; }"""


def test_every_declared_state_key_changes_the_drawing(page):
    assert page.evaluate(STATE_KEYS) == []
    n = page.evaluate("() => PM.list('prop').reduce((s, n) => s + Object.keys(PM.get('prop', n).state || {}).length, 0)")
    assert n >= 25, n                                      # the kits declare at least this many animatable keys


def test_cutaway_hides_the_walls_facing_the_camera_from_opposite_sides(page):
    cut = page.evaluate("""() => { const set = PM.buildSet('living_room'), out = {};
        for (const yaw of [45, 225, 135, 315]) out[yaw] = [...set.cutaway({yaw, pitch: 30}, null)].sort();
        return out; }""")
    assert {"room.wall_front", "room.wall_left"} <= set(cut["45"]) and not {"room.wall_back", "room.wall_right"} & set(cut["45"]), cut
    assert {"room.wall_back", "room.wall_right"} <= set(cut["225"]) and not {"room.wall_front", "room.wall_left"} & set(cut["225"]), cut
    assert {"room.wall_back", "room.wall_left"} <= set(cut["135"]) and {"room.wall_front", "room.wall_right"} <= set(cut["315"]), cut
    assert "window" in cut["225"] and "window" not in cut["45"], cut      # the curtained window goes with its back wall


def test_cutaway_hides_a_wall_between_the_camera_and_the_focus(page):
    """From yaw 0 the camera looks along -x: the back wall (normal -x) faces away and stays when the focus is inside
    the room, but is hidden when the focus stands behind it (outside the room), because it is then in the way."""
    got = page.evaluate("""() => { const set = PM.buildSet('living_room'), view = {yaw: 0, pitch: 25};
        return {inside: [...set.cutaway(view, [65, 70, 10])], behind: [...set.cutaway(view, [5, 70, 10])],
                byName: [...set.cutaway(view, 'sofa')]}; }""")
    assert "room.wall_front" in got["inside"] and "room.wall_back" not in got["inside"], got
    assert "room.wall_back" in got["behind"], got
    assert "room.wall_back" not in got["byName"] and "room.wall_front" in got["byName"], got


def test_a_hidden_wall_is_drawn_as_its_low_stub(page):
    got = page.evaluate("""() => { setView(45, 30); const set = PM.buildSet('living_room'), view = {yaw: 45, pitch: 30};
        const all = set.draw(set.state0(), {view}).parts, cut = set.draw(set.state0(), {view, hide: set.cutaway(view)}).parts;
        const w = ps => ps.find(p => p.id === 'room.wall_front');
        return {full: w(all).box[1][2], stub: w(cut).box[1][2], base: set.base, n: all.length, m: cut.length}; }""")
    assert got["stub"] - got["base"] <= 3.01 < got["full"] - got["base"], got


def test_anchors_are_finite_and_inside_the_set(page):
    bad = page.evaluate("""() => { const bad = [];
        for (const name of Object.keys(window.__LIBRARY.sets)){ const set = PM.buildSet(name), [x0, y0, x1, y1] = set.bounds;
          const a = set.anchors(set.state0());
          if (Object.keys(a).length < set.props.length) bad.push(name + ': too few anchors');
          for (const [k, v] of Object.entries(a)){
            if (!Array.isArray(v) || v.length !== 3 || !v.every(Number.isFinite)) bad.push(`${name} ${k} not finite: ${v}`);
            else if (v[0] < x0 || v[0] > x1 || v[1] < y0 || v[1] > y1 || v[2] < set.base - .01) bad.push(`${name} ${k} outside: ${v.map(q => q.toFixed(1))}`); } }
        return bad; }""")
    assert bad == [], bad


def test_every_prop_has_a_front_or_named_anchor_and_anchors_turn_with_the_heading(page):
    got = page.evaluate("""() => { const out = [];
        for (const name of PM.list('prop')){
          const at = h => PM.buildSet({ground: 'plain', bounds: [-90, -90, 90, 90], base: 3, props: [{id: 'p', type: name, at: [10, 20], h}]}).anchors();
          const a0 = at(0), a90 = at(90);
          if (!Object.keys(a0).length) out.push(name + ': no anchors');
          for (const k of Object.keys(a0)){ const [x, y, z] = a0[k], r = a90[k];       // turning 90 deg about (10, 20)
            const want = [10 - (y - 20), 20 + (x - 10), z];
            if (name !== 'stepping_stones' && r.some((v, i) => Math.abs(v - want[i]) > 1e-6)) out.push(`${name}.${k}: ${r} != ${want}`); } }
        return out; }""")
    assert got == [], got


def test_atop_puts_a_prop_on_its_hosts_top(page):
    got = page.evaluate("""() => { const set = PM.buildSet({ground: 'plain', bounds: [0, 0, 100, 100], base: 3,
          props: [{id: 't', type: 'table', at: [50, 50], height: 13.5}, {id: 'm', type: 'mug', atop: 't', at: [52, 50]}]});
        const a = set.anchors(); return {table: a['t.top'][2], mugBase: set.props[1].build({}, {}).parts[0].box[0][2]}; }""")
    assert got["mugBase"] == pytest.approx(got["table"]), got


@pytest.mark.parametrize("js,needle", [
    ("PM.buildSet({ground: 'lava', bounds: [0, 0, 10, 10]})", "no ground 'lava' (known: floor, grass, plain, sand, street"),
    ("PM.buildSet({ground: 'grass', props: [{id: 'x', type: 'spaceship', at: [0, 0]}]})", "no prop 'spaceship' (known: bed, bench, bin,"),
    ("PM.buildSet('moon')", "no set 'moon' (known: cafe, garden, kitchen, living_room, office, park, street_corner"),
    ("PM.buildSet({ground: 'grass', props: [{id: 'm', type: 'mug', atop: 'nothing'}]})", "names no earlier prop"),
])
def test_unknown_names_throw_listing_the_known_ones(page, js, needle):
    msg = page.evaluate(f"() => {{ try {{ {js}; return 'no error'; }} catch (e) {{ return e.message; }} }}")
    assert needle in msg, msg
