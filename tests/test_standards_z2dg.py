"""The staging standards (src/standards/*.js, docs/gaps.md Z2d-Z2g): applied while a film is staged, so the edit is not
left to settle for a least-bad camera. Each test is a made film that breaks the standard as written, and checks the
staging moved it: without the standard (tools/mutations.yaml) the stop stays where it was written and the test fails."""
from __future__ import annotations

import importlib.machinery
import importlib.util
import math
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _film_module():
    loader = importlib.machinery.SourceFileLoader("film_cli_std", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_cli_std", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


fm = _film_module()


@pytest.fixture(scope="module", autouse=True)
def _one_browser_per_module():
    yield
    fm.close_browser()


def _world(tmp_path, text, js):
    """Stage a made film and evaluate js with W (the world), S (PM.film.std) and X(name) (a standard) in scope."""
    pytest.importorskip("playwright.sync_api")
    f = tmp_path / "film.yaml"
    f.write_text(text)
    film = fm.Film(f)
    assert not film.problems, film.problems
    html = fm.page_html("z", fm.plugin_files(film.plugins), film.library, film.expand(), True)
    with fm.Page(html) as p:
        out = p.pg.evaluate("() => { const W = window.__COMPILED.world, S = PM.film.std, X = n => PM.get('standard', n); " + js + " }")
        assert not p.errors, p.errors
    return out


SIGHTLINE = """title: Stop behind the tree
set: park
cast:
  leo: {from: leo, at: [130, 140]}
action:
  - {who: leo, do: walk, to: [172, 168], face: [200, 188]}
  - {who: leo, do: say, text: "Look at the ducks!"}
cameras:
  wide: {preset: master, yaw: 35}
"""


def test_a_stop_moves_off_a_tree_across_the_face(tmp_path):
    """(Z2d) Leo walks to a spot by tree2 and says a line there, facing the audience: the tree crosses his face from
    most of the views the edit will try for him (park-day 13.17 s, tree2 across Leo's face). Staged, he stops at the
    nearest spot where it does not, within reach of the written spot."""
    r = _world(tmp_path, SIGHTLINE, """
      const C = X('clear_sightline'), w = W.steps.find(s => s.r.do === 'say'), q = W.pose('leo', w.start + .1), was = [172, 168];
      const h = Math.atan2(188 - q.y, 200 - q.x), hw = Math.atan2(188 - was[1], 200 - was[0]);
      return { before: C.fault(W, 'leo', was, hw, new Set()), after: C.fault(W, 'leo', [q.x, q.y], h, new Set()), log: W.standardLog.map(x => x.msg),
               moved: Math.hypot(q.x - was[0], q.y - was[1]), H: W.actors.leo.H };""")
    assert r["before"] > 0, f"the written spot is clear already: the test proves nothing ({r})"
    assert r["after"] == 0, r
    assert 0 < r["moved"] <= .9 * r["H"] + 1e-6, r


PASSING = """title: Walking past someone
set: street_corner
cast:
  ana: {from: ada, at: [30, 60]}
  sam: {from: sam, at: [42, 100], h: 0}
action:
  - {who: ana, do: walk, to: [52, 150]}
"""


def test_a_walker_passes_with_a_body_width_gap(tmp_path):
    """(Z2e) Ana walks past Sam, who stands near her straight line (street-corner 15.6 s, rs6: Priya through Sam). The
    route keeps a body width (two half-widths of the walker) between their footprints all the way, not just her
    radius."""
    r = _world(tmp_path, PASSING, """
      const w = W.steps[0], e = PM.film.extent(W, 'ana'), out = { gap: 1e9, width: 2 * e.W };
      const rect = (id, q) => PM.film.rectOf(id, q);
      for (let t = w.start; t <= w.end; t += .05){ const a = W.pose('ana', t), b = W.pose('sam', t);
        const A = rect('ana', a), B = rect('sam', b), bx = r => [Math.min(...r.map(p => p[0])), Math.min(...r.map(p => p[1])), Math.max(...r.map(p => p[0])), Math.max(...r.map(p => p[1]))];
        const p = bx(A), q = bx(B), g = Math.max(q[0] - p[2], p[0] - q[2], q[1] - p[3], p[1] - q[3]);
        out.gap = Math.min(out.gap, g); }
      const straight = (() => { const a = [30, 60], b = [52, 150], s = [42, 100], d = [b[0] - a[0], b[1] - a[1]], n = Math.hypot(...d);
        return Math.abs((s[0] - a[0]) * d[1] - (s[1] - a[1]) * d[0]) / n; })();
      out.straight = straight; return out;""")
    assert r["straight"] < r["width"] * 2, f"Sam is not near her line: the test proves nothing ({r})"
    assert r["gap"] >= r["width"] * .9, r


ANIMAL = """title: The cat by the counter
set: kitchen
cast:
  nana: {from: nana-rose, at: [88, 50]}
  cat: {from: marmalade, at: [60, 45]}
action:
  - {who: cat, do: walk, to: [32, 45]}
  - {who: nana, do: say, text: "Hello, puss.", to: cat}
cameras:
  wide: {preset: master, yaw: 40}
"""


def test_a_small_animal_does_not_stop_where_it_is_drawn_on_a_top(tmp_path):
    """(Z2f) The cat walks up to the counter (tea-time 2.4 s, the cat by the table): from most of the edit's views of it
    its feet are drawn inside the counter's outline, so it reads as standing on the counter. Staged, it stops at the nearest spot
    where no view draws it on a top it does not stand on (or, with none in reach, where it was told, noted)."""
    r = _world(tmp_path, ANIMAL, """
      const A = X('small_animal_off_tops'), w = W.steps.find(s => s.r.do === 'walk'), q = W.pose('cat', w.end), h0 = Math.PI, h1 = Math.atan2(q.y - 45, q.x - 60);
      return { before: A.onTops(W, [32, 45], h0), after: A.onTops(W, [q.x, q.y], h1), moved: Math.hypot(q.x - 32, q.y - 45), z: q.alt || 0, log: W.standardLog.map(x => x.msg) };""")
    assert r["before"] > 0, f"the written spot draws clear already: the test proves nothing ({r})"
    assert r["after"] == 0, r
    assert 0 < r["moved"] < 30 and r["z"] == 0, r


def test_an_animal_put_up_on_a_top_by_the_action_stays_there(tmp_path):
    """(Z2f) 'unless the action says so': a walk to table.top (a place above the floor) is not moved."""
    ctx_js = """const V = Object.create(W); V.start = 0; V.who = 'cat'; V.actor = W.actors.cat; V.pose = W.pose('cat', 0);
      const top = W.point('table.top', 0); return { r: PM.get('standard', 'small_animal_off_tops').applies({ do: 'walk', params: { to: 'table.top' } }, V), z: top[2] - W.base };"""
    r = _world(tmp_path, ANIMAL, ctx_js)
    assert r["z"] > 1 and r["r"] is False, r


PAIR = """title: Talking across the park
set: park
cast:
  nana: {from: nana-rose, at: [96, 140]}
  leo: {from: leo, at: [20, 110]}
action:
  - {id: sits, who: nana, do: sit, on: bench.seat}
  - {who: leo, do: walk, to: [68, 92], after: sits}
  - {who: nana, do: say, text: "Come and sit by me.", to: leo, after: prev}
cameras:
  wide: {preset: master, yaw: 35}
"""


def test_a_pair_is_not_split_by_a_prop(tmp_path):
    """(Z2g) Nana sits on the bench and talks to Leo, who has walked over behind the lamp post: in most of the views the edit
    tries for the pair a prop stands between them (tea-time 22.44 s, the fridge between Nana and the cat). Staged, he stops at the nearest spot where nothing splits the
    pair, on the line between them or on screen."""
    r = _world(tmp_path, PAIR, """
      const P = X('pair_line'), w = W.steps.find(s => s.r.do === 'say'), n = W.pose('nana', w.start + .1), c = W.pose('leo', w.start + .1);
      return { before: P.splits(W, 'leo', [68, 92], 'nana', n), after: P.splits(W, 'leo', [c.x, c.y], 'nana', n), log: W.standardLog.map(x => x.msg),
               moved: Math.hypot(c.x - 68, c.y - 92), sit: n.sit };""")
    assert r["sit"] > .5, r
    assert r["before"] > 0, f"the written spot is not split: the test proves nothing ({r})"
    assert r["after"] == 0, r
    assert 0 < r["moved"] < 30, r
    assert any("split the pair" in m for m in r["log"]), r


MEETING = """title: Walking up beside someone
set: street_corner
cast:
  ana: {from: ada, at: [30, 60]}
  sam: {from: sam, at: [42, 100], h: 0}
action:
  - {who: ana, do: walk, to: [56, 104]}
"""


def test_a_walk_up_beside_someone_does_not_go_through_them(tmp_path):
    """(Z2e) Ana walks up to a spot beside Sam (within the passing gap of him): the gap is for people passed, so Sam
    is not padded and her way does not go through him (demo-cams 2.1 s: padding Sam, whom Mira walks up to, sent her
    through him: 'sam and mira overlap')."""
    r = _world(tmp_path, MEETING, """
      const w = W.steps[0], out = { hits: 0 };
      for (let t = w.start; t <= w.end; t += .05){ if (PM.film.overlap(PM.film.rectOf('ana', W.pose('ana', t)), PM.film.rectOf('sam', W.pose('sam', t)))) out.hits++; }
      const q = W.pose('ana', w.end); out.end = [q.x, q.y]; return out;""")
    assert r["hits"] == 0, r


def test_every_standard_is_a_plugin_with_a_doc():
    """The standards are plugins (src/standards/*.js, PM.define('standard')): one file each, found by folder."""
    names = {p.stem for p in (ROOT / "src" / "standards").glob("*.js") if not p.stem.startswith("_")}
    assert {"clear_sightline", "passing_gap", "small_animal_off_tops", "pair_line"} <= names, names
    for n in names:
        txt = (ROOT / "src" / "standards" / f"{n}.js").read_text()
        assert f"PM.define('standard', '{n}'" in txt and "doc:" in txt, n
