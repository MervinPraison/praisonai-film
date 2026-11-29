"""Round 9's screen-only "body through a prop" lines (lane scr, docs/gaps.md "SCR"). fk1 measured them: none is a world
clash; the camera draws a prop over a person, or the depth sort draws a seat over the person on it. Each test is a made
case that fails without its fix (tools/mutations/scr.yaml)."""
from __future__ import annotations

import importlib.machinery
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _film_module():
    loader = importlib.machinery.SourceFileLoader("film_cli_scr", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_cli_scr", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


fm = _film_module()


@pytest.fixture(scope="module", autouse=True)
def _one_browser_per_module():
    yield
    fm.close_browser()


def _page(tmp_path, text, js, arg=None):
    pytest.importorskip("playwright.sync_api")
    f = tmp_path / "film.yaml"
    f.write_text(text)
    film = fm.Film(f)
    assert not film.problems, film.problems
    html = fm.page_html("scr", fm.plugin_files(film.plugins), film.library, film.expand(), True)
    with fm.Page(html) as p:
        out = p.pg.evaluate(js, arg)
        assert not p.errors, p.errors
    return out


SAT = """title: On the bench
set: street_corner
cast:
  sam: {from: sam}
action:
  - {who: sam, do: sit, on: bench.seat_r}
  - {who: sam, do: wait, dur: 1}
cameras:
  front: {preset: medium, who: sam, yaw: 0, pitch: 14}
  back: {preset: medium, who: sam, yaw: 180, pitch: 14}
"""

_ORDER_JS = """() => { const W = window.__COMPILED.world, t = W.duration - .3, out = { sit: W.pose('sam', t).sit, h: W.pose('sam', t).h };
  for (const n of ['front', 'back']){ window.__seek('cam:' + n, t); const O = window.__ORDER, S = window.__SHOWNP;
    const own = k => (S.find(p => p.key === k) || {});
    out[n] = { sam: O.findIndex(k => own(k).actor && own(k).id === 'sam'), bench: O.map((k, i) => own(k).owner === 'bench' ? i : -1).filter(i => i >= 0) }; }
  return out; }"""


def test_a_seated_person_is_drawn_over_their_seat_from_the_front_and_under_it_from_behind(tmp_path):
    """street-corner 18.5 s (round 9): Sam seated at the bench's far end, the bench drawn over him (one bench part, no
    axis between it and his body, so the depth sort's tie went to the box middles). Seen from the side he faces he is
    drawn after the seat; from behind, before it (its back hides his)."""
    r = _page(tmp_path, SAT, _ORDER_JS)
    assert r["sit"] > .5, r
    assert r["front"]["bench"] and r["back"]["bench"], f"the bench is not drawn: the test proves nothing ({r})"
    assert r["front"]["sam"] > max(r["front"]["bench"]), r
    assert r["back"]["sam"] < min(r["back"]["bench"]), r


POST = """title: By the lamp post
set: street_corner
cast:
  sam: {from: sam, at: [154, 180], h: 90}
action:
  - {who: sam, do: wait, dur: 1}
cameras:
  wide: {preset: master, yaw: 35}
"""

# the camera at yaw Y looks from (cos Y, sin Y): yaw 0 from +x, so lamp2 (x 166) stands between it and Sam (x 154);
# yaw 180 from -x, the post behind him
_JUDGE_JS = """() => { const W = window.__COMPILED.world, R = PM.get('rule', 'interpenetration'), q = W.pose('sam', .5);
  const judge = (yaw, e) => { const c = { yaw, pitch: 12, c: [q.x, q.y, W.base + 15], e };
    return R.judge({ W, cam: { at: () => c }, ts: [.5], s: { t0: .3, t1: .8 }, VW: 1920, VH: 1080,
                     builtAt: t => PM.autoEdit.builtAt(t), withView: (cc, fn) => PM.film.inView(cc, fn) }); };
  return { front: judge(0, 40), behind: judge(180, 40), world: R.at(W, .5, PM.autoEdit.builtAt(.5), ['sam']) }; }"""


def test_a_post_drawn_across_a_body_rejects_the_camera(tmp_path):
    """demo-street 1.5 s, street-corner 0.5-1.5 s (round 9): a lamp post or traffic light clear of the person in the
    world, drawn across their body by the camera. The edit's judge gives the reason for the camera with the post
    in front and none for the one with the post behind."""
    r = _page(tmp_path, POST, _JUDGE_JS)
    assert r["world"] == [], f"the made case is not clear in the world ({r})"
    assert r["front"] and "lamp2 drawn across sam" in r["front"][0], r
    assert r["behind"] == [], r


COUNTER = """title: At the counter
set: kitchen
cast:
  nana: {from: nana-rose, at: counter.front}
action:
  - {who: nana, do: wait, dur: 1}
cameras:
  wide: {preset: master, yaw: 35}
"""


def test_a_counter_in_front_of_the_legs_is_not_drawn_across(tmp_path):
    """Seen from behind the counter, it covers Nana's legs and hips: everything below one line, the usual "behind the
    counter" picture, not a post through her: only posts count (counted, the counter covered 0.51 of her). (Her feet
    behind it are drawnIn's: fk1.)"""
    r = _page(tmp_path, COUNTER, """() => { const W = window.__COMPILED.world, R = PM.get('rule', 'interpenetration'), q = W.pose('nana', .5), built = PM.autoEdit.builtAt(.5);
      const c = { yaw: 180, pitch: 12, c: [q.x, q.y, W.base + 15], e: 40 };
      return { m: PM.film.inView(c, vb => R.overMeasure(W, .5, built, ['nana'], c, new Set(), vb)).filter(x => x.prop === 'counter'),
               why: PM.film.inView(c, vb => R.drawnOver(W, .5, built, ['nana'], c, new Set(), vb)) }; }""")
    assert r["m"] == [] or r["m"][0]["cover"] == 0, r   # not a post: its cover is not counted (0.51 when it was)
    assert r["why"] == [], r
