"""Staging standards (docs/gaps.md Z1, Z2): src/standards/*.js, PM.define('standard', NAME, {order, applies, adjust,
settle}), applied to every step while the scene is staged, before any camera is searched. Each standard has a made case
here that fails without it."""
from __future__ import annotations

import importlib.machinery
import importlib.util
import math
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
LOAD = yaml.safe_load((ROOT / "src" / "load.yaml").read_text())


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


@pytest.fixture(scope="module")
def cat():
    pytest.importorskip("playwright.sync_api")
    return fm.catalog()


def staged(tmp_path, text, js, arg=None, extra=None):
    """The film written from text, checked (no measured edit), then js evaluated on its compiled page:
    -> (problems, explain, js result)."""
    f = tmp_path / "film.yaml"
    f.write_text(text)
    for name, code in (extra or {}).items():
        (tmp_path / name).write_text(code)
    film = fm.Film(f)
    spec, probs, ex, _ = fm.check_film(film, measure=False)
    with fm.Page(fm.page_html("std", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        out = p.pg.evaluate(js, arg)
    return probs, ex, out


POSE_AT = """([who, t]) => { const W = window.__COMPILED.world, q = W.pose(who, t); return [q.x, q.y, q.h,
  W.steps.map(s => [s.i, s.r.do, s.standards || []]), W.standardLog || []]; }"""


# ---------- the plugin type ----------
NUDGE = """PM.define('standard', 'test_nudge', {
  doc: 'a made standard: every walk of mira ends 20 east of where it was told',
  order: 99,
  applies: (b) => b.do === 'walk' && b.who === 'mira' && Array.isArray(b.params.to),
  adjust(b, W, ctx){ if (!ctx.audience || !ctx.props) throw new Error('no ctx'); b.params = Object.assign({}, b.params, { to: [b.params.to[0] + 20, b.params.to[1]] }); b.note('test_nudge', 'moved'); },
});
"""

ONE_WALK = """title: one walk
set: garden
cast:
  mira: {from: mira, at: [100, 100]}
action:
  - {who: mira, do: walk, to: [130, 100]}
cameras:
  wide: {preset: master, yaw: 30}
edits:
  cut: [[0, wide]]
"""


def test_a_new_standard_is_one_file_and_one_line(tmp_path, cat):
    """A standard is one .js file: in src/standards it is loaded with no other edit (plugin_files finds the folder by
    itself), and a film's own standard is that file plus one line under plugins:. It is applied while the scene is
    staged: the walk ends where the standard sends it, and the step records it."""
    assert "standard" in LOAD["types"]
    files = {p.resolve() for p in fm.plugin_files()}
    for f in (ROOT / "src" / "standards").glob("*.js"):
        assert f.resolve() in files, f
    probs, _, (x, y, h, steps, log) = staged(tmp_path, ONE_WALK, POSE_AT, ["mira", 5])
    assert probs == [], probs
    assert abs(x - 130) < 1.5, x
    probs, _, (x, y, h, steps, log) = staged(tmp_path, ONE_WALK.replace("title: one walk", "title: one walk\nplugins: [nudge.js]"),
                                             POSE_AT, ["mira", 5], {"nudge.js": NUDGE})
    assert probs == [], probs
    assert abs(x - 150) < 1.5, x
    assert ["test_nudge"] == [n for _, d, ns in steps if d == "walk" for n in ns if n == "test_nudge"]
    assert any(r["standard"] == "test_nudge" for r in log)


def test_standards_are_applied_in_their_order(tmp_path, cat):
    """Two standards on one step run by order:, the lower first (the second sees what the first did)."""
    two = NUDGE + NUDGE.replace("test_nudge", "test_double").replace("order: 99", "order: 100").replace(
        "b.params.to[0] + 20", "b.params.to[0] * 1 + (b.params.to[0] === 150 ? 5 : -50)")
    probs, _, (x, *_rest) = staged(tmp_path, ONE_WALK.replace("title: one walk", "title: one walk\nplugins: [two.js]"),
                                   POSE_AT, ["mira", 5], {"two.js": two})
    assert probs == [], probs
    assert abs(x - 155) < 1.5, x


# ---------- the standards, each on a made case that fails without it ----------
FACE_AT = """([who, ts, yaw]) => { const W = window.__COMPILED.world, D = Math.PI / 180;
  return ts.map(t => { const q = W.pose(who, t); return { t, x: q.x, y: q.y, facing: Math.cos(yaw * D - PM.film.faceDir(W, who, t)) }; }); }"""

KITCHEN = """title: at the sink
set: kitchen
cast:
  nana: {from: nana-rose, at: [82, 30]}
action:
  - {who: nana, do: walk, to: counter.front}
  - {who: nana, do: wait, dur: 1.5}
cameras:
  wide: {preset: master, yaw: 40}
edits:
  cut: [[0, wide]]
"""


def _end_of(steps, kind):
    return next(s for s in steps if s["do"] == kind)["end"]


def test_an_approach_to_a_prop_ends_facing_the_audience_half(tmp_path, cat):
    """(Z2a, RS6b) Nana walks from the table to the counter against the back wall (counter.front): she ended with her
    back to the master's half (facing the counter: -0.77 of the way to the master), so no camera on the held side saw
    her face at the walk's end. The approach ends beside the counter, turned to it only as far as the audience half
    allows: her face is toward the master's half when she arrives and while she stands there."""
    f = tmp_path / "film.yaml"
    f.write_text(KITCHEN)
    film = fm.Film(f)
    _, probs, _, steps = fm.check_film(film, measure=False)
    assert probs == [], probs
    t = _end_of(steps, "walk")
    probs, _, rows = staged(tmp_path, KITCHEN, FACE_AT, ["nana", [t + .3, t + 1.2], 40])
    assert probs == [], probs
    assert all(r["facing"] > .3 for r in rows), rows


SINK_LINE = """title: a line at the sink
set: kitchen
cast:
  nana: {from: nana-rose, at: counter.front, h: 180}
action:
  - {who: nana, do: say, text: "Listen to that rain.", at: 0.5}
cameras:
  wide: {preset: master, yaw: 40}
edits:
  cut: [[0, wide]]
"""


def test_a_line_is_said_into_the_audience_half_never_into_the_sink(tmp_path, cat):
    """(Z2b, demo-worlds 5.06 s) Nana at the sink, facing it, says a line to nobody: she said it into the sink (her
    face -0.77 of the way to the master). The line is said to the front: through the line (after the half-second turn)
    her face is in the audience half."""
    probs, _, rows = staged(tmp_path, SINK_LINE, FACE_AT, ["nana", [1.2, 1.8, 2.4], 40])
    assert probs == [], probs
    assert all(r["facing"] > .3 for r in rows), rows


PAIR = """title: a pair talks
set: garden
cast:
  sam: {from: sam, at: [110, 100], h: 0}
  mira: {from: mira, at: [60, 80]}
action:
  - {who: mira, do: walk, to: [130, 112]}
  - {who: mira, do: say, text: "Hello, Sam! Is that your dog?", to: sam}
  - {who: sam, do: say, text: "That is Rex.", to: mira}
cameras:
  wide: {preset: master, yaw: 30}
edits:
  cut: [[0, wide]]
"""

PAIR_JS = """([ts, yaw]) => { const W = window.__COMPILED.world, D = Math.PI / 180, A = [Math.cos(yaw * D), Math.sin(yaw * D)];
  return ts.map(t => { const a = W.pose('mira', t), b = W.pose('sam', t), d = [a.x - b.x, a.y - b.y], n = Math.hypot(...d);
    return { t, depth: Math.abs(d[0] * A[0] + d[1] * A[1]) / n, mira: Math.cos(yaw * D - PM.film.faceDir(W, 'mira', t)),
             sam: Math.cos(yaw * D - PM.film.faceDir(W, 'sam', t)) }; }); }"""


def test_two_people_talking_stand_in_a_v_open_to_the_cameras(tmp_path, cat):
    """(Z2c) Mira walks up to Sam and they talk. She was told to stop between him and the master camera (one in front
    of the other: the pair's line along the view), so from the held side one covered the other. She stops beside him
    across the view (the pair's line under 45 degrees off the across-direction) and, through both lines, neither face
    points out of the audience half."""
    f = tmp_path / "film.yaml"
    f.write_text(PAIR)
    _, probs, _, steps = fm.check_film(fm.Film(f), measure=False)
    assert probs == [], probs
    says = [s for s in steps if s["do"] == "say"]
    ts = [says[0]["start"] + .6, says[0]["end"] - .2, says[1]["start"] + .6, says[1]["end"] - .2]
    probs, _, rows = staged(tmp_path, PAIR, PAIR_JS, [ts, 30])
    assert probs == [], probs
    assert all(r["depth"] < math.sin(math.radians(45)) for r in rows), rows
    assert all(r["mira"] > -.05 and r["sam"] > -.05 for r in rows), rows


BEHIND = """title: behind the box
set: garden
cast:
  mira: {from: mira, at: [100, 20]}
action:
  - {who: mira, do: walk, to: box.front}
  - {who: mira, do: wait, dur: 1.5}
cameras:
  wide: {preset: master, yaw: 210}
edits:
  cut: [[0, wide]]
"""

BEHIND_JS = """([t, yaw]) => { const W = window.__COMPILED.world, D = Math.PI / 180, q = W.pose('mira', t), c = W.focus('box', 0);
  return { side: (q.x - c[0]) * Math.cos(yaw * D) + (q.y - c[1]) * Math.sin(yaw * D),
           facing: Math.cos(yaw * D - PM.film.faceDir(W, 'mira', t)) }; }"""


def test_an_approach_never_ends_with_the_prop_between_the_walker_and_the_audience(tmp_path, cat):
    """(Z2a) Seen from a master at yaw 210 the mailbox's front is on its far side: Mira walked round to it and stood
    with the box between her and the audience (her face toward us, through the box). The stop moves round the box, at
    the same distance, to beside it on the audience's side, and she ends turned to it within the audience half."""
    f = tmp_path / "film.yaml"
    f.write_text(BEHIND)
    _, probs, _, steps = fm.check_film(fm.Film(f), measure=False)
    assert probs == [], probs
    probs, _, r = staged(tmp_path, BEHIND, BEHIND_JS, [_end_of(steps, "walk") + .5, 210])
    assert probs == [], probs
    assert r["side"] > -2 and r["facing"] > .3, r


def test_a_standard_never_restages_someone_a_hand_edit_frames(tmp_path, cat):
    """A hand-written edit's cameras are placed for the staging as written: the standards leave the steps of every actor
    such a camera is framed on (who:, at:, look:; a pinned camera too). demo-cams: conversation_v moved Mira beside Sam
    and speaker_facing turned their lines, so the hand edit's blend glide -> mira_mcu turned 122 degrees a second and the
    automatic cut's pinned shots went least bad (0 -> 2). The same pair as test_two_people_talking..., with a hand edit
    on Mira: she stops where she was told."""
    hand = PAIR.replace("  wide: {preset: master, yaw: 30}", "  wide: {preset: master, yaw: 30}\n  mira_cu: {preset: closeup, who: mira}").replace(
        "  cut: [[0, wide]]", "  cut: [[0, wide]]\n  hand: [[0, wide], [3, mira_cu]]")
    probs, _, (x, y, h, steps, log) = staged(tmp_path, hand, POSE_AT, ["mira", 4])
    assert probs == [], probs
    assert abs(x - 130) < 6 and abs(y - 112) < 6, (x, y, log)   # the walk keeps clear of Sam by itself
    assert not any(ns for _, d, ns in steps if d == "walk"), steps


CROWDED = PAIR.replace("  mira: {from: mira, at: [60, 80]}", "  mira: {from: mira, at: [60, 80]}\n  ada: {from: ada, at: [104, 196]}").replace(
    "  - {who: mira, do: walk, to: [130, 112]}", "  - {who: ada, do: walk, to: [98, 121]}\n  - {who: mira, do: walk, to: [130, 112], at: 0}")


def test_a_moved_stop_never_lands_on_another_actor_s_goal(tmp_path, cat):
    """A standard that moves someone's stop never puts it on another actor, nor on a place another actor is sent to:
    demo-chars (Mira beside Bo, where Lin was walking: overlap at 2.3 s) and park-day (Nana beside the pond, on Leo's
    side: 5.0 s) stopped compiling. Ada walks to the spot across the view from Sam that conversation_v would give Mira:
    the film still has no problem."""
    probs, _, (x, y, h, steps, log) = staged(tmp_path, CROWDED, POSE_AT, ["mira", 5])
    assert probs == [], (probs, log)
