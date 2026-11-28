"""Round 9's fault kind 1 (docs/gaps.md "Round 9 score", lane fk1): a body drawn through a prop. Measured at the review
lines' times (tools/preqa/_fk_probe.py), nearly all of them were clear in the world and drawn into the prop by the
camera: a nearer piece (plant leaves, fence pickets) over both feet, so the person reads as standing in it. The rule
interpenetration now measures that on the drawn pieces in screen space (drawnIn), so the edit refuses those cameras.
Each test is a made case that fails without the measure (tools/mutations/fk.yaml)."""
from __future__ import annotations

import importlib.machinery
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _film_module():
    loader = importlib.machinery.SourceFileLoader("film_cli_fk1", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_cli_fk1", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


fm = _film_module()


@pytest.fixture(scope="module", autouse=True)
def _one_browser_per_module():
    yield
    fm.close_browser()


def _world(tmp_path, text, js):
    pytest.importorskip("playwright.sync_api")
    f = tmp_path / "film.yaml"
    f.write_text(text)
    film = fm.Film(f)
    assert not film.problems, film.problems
    html = fm.page_html("fk1", fm.plugin_files(film.plugins), film.library, film.expand(), True)
    with fm.Page(html) as p:
        out = p.pg.evaluate("() => { const W = window.__COMPILED.world, R = PM.get('rule', 'interpenetration'); " + js + " }")
        assert not p.errors, p.errors
    return out


BEHIND_FENCE = """title: By the fence
set: park
cast:
  nana: {from: nana-rose, at: [110, 17], h: 90}
action:
  - {who: nana, do: wait, dur: 1}
cameras:
  wide: {preset: master, yaw: 35}
"""

# the camera at yaw Y looks from the direction (cos Y, sin Y): 270 is from outside the fence (y < 8), 90 from the park
_JS = """
  const t = .5, built = PM.autoEdit.builtAt(t), q = W.pose('nana', t);
  const look = yaw => { const c = { yaw, pitch: 16, c: [q.x, q.y, W.base + 15], e: 40 }; return PM.film.inView(c, () => R.drawnIn(W, t, built, ['nana'], c)); };
  return { across: look(270), front: look(90), world: R.at(W, t, built, ['nana']) };
"""


def test_feet_behind_a_nearer_fence_read_as_standing_in_it(tmp_path):
    """Nana stands just inside the park fence, clear of it in the world (the world measure finds nothing). From outside
    the fence its pickets are drawn over both her feet and not her head: she reads as standing in the fence (park-day
    3.5 s, round 9). From the park side nothing covers her feet: no fault."""
    r = _world(tmp_path, BEHIND_FENCE, _JS)
    assert r["world"] == [], f"the made case is not clear in the world: it would prove the old measure, not this one ({r})"
    assert r["across"] and "fence" in r["across"][0], r
    assert r["front"] == [], r


def test_a_seated_body_behind_a_table_is_not_drawn_in(tmp_path):
    """Legs under a table are the table's: a seated person is never judged standing in the prop in front of them
    (Nana on chair1, the kitchen table between her feet and a camera from across the table)."""
    r = _world(tmp_path, """title: At the kitchen table
set: kitchen
cast:
  nana: {from: nana-rose, at: [60, 25]}
action:
  - {who: nana, do: sit, on: chair1.seat, dur: .3}
cameras:
  wide: {preset: master, yaw: 35}
""", """
  const t = W.steps.find(s => s.r.do === 'sit').end + .2, built = PM.autoEdit.builtAt(t), q = W.pose('nana', t), out = {};
  for (const yaw of [0, 90, 180, 270]){ const c = { yaw, pitch: 16, c: [q.x, q.y, W.base + 15], e: 40 };
    out[yaw] = PM.film.inView(c, () => R.drawnIn(W, t, built, ['nana'], c)); }
  return { sit: q.sit, out };
""")
    assert r["sit"] > .5, r
    assert all(v == [] for v in r["out"].values()), r


def test_the_edit_refuses_a_camera_that_draws_feet_in_a_prop(tmp_path):
    """The edit's judge (the rule as the automatic edit calls it, with the camera's own view) gives the drawn-in reason
    for the camera from outside the fence and none from the park side, so the edit takes the clean one."""
    r = _world(tmp_path, BEHIND_FENCE, """
      const q = W.pose('nana', .5), judge = yaw => { const c = { yaw, pitch: 16, c: [q.x, q.y, W.base + 15], e: 40 };
        return R.judge({ W, cam: { at: () => c }, ts: [.5], s: { t0: .3, t1: .8 }, VW: 1920, VH: 1080,
                         builtAt: t => PM.autoEdit.builtAt(t), withView: (cc, fn) => PM.film.inView(cc, fn) }); };
      return { across: judge(270), front: judge(90) };""")
    assert r["across"] and "standing in the fence" in r["across"][0], r
    assert r["front"] == [], r


def test_feet_out_of_the_frame_are_not_drawn_in(tmp_path):
    """A close shot that leaves the feet out of the frame cannot draw them in the fence (demo-cams 12.8 s: Sam's feet
    behind the bin, below a medium's bottom edge): the judge leaves that camera alone."""
    r = _world(tmp_path, BEHIND_FENCE, """
      const q = W.pose('nana', .5), H = W.actors.nana.H, judge = (e, lift) => { const c = { yaw: 270, pitch: 16, c: [q.x, q.y, W.base + lift], e };
        return R.judge({ W, cam: { at: () => c }, ts: [.5], s: { t0: .3, t1: .8 }, VW: 1920, VH: 1080,
                         builtAt: t => PM.autoEdit.builtAt(t), withView: (cc, fn) => PM.film.inView(cc, fn) }); };
      return { whole: judge(40, 15), head: judge(H * .25, H * .85) };""")
    assert r["whole"] and "standing in the fence" in r["whole"][0], r
    assert r["head"] == [], r
