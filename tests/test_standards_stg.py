"""Lane stg's staging standards (docs/gaps.md FK2, rs3): backs of heads caused by staging. Each has a made case that
fails without its standard: a turn goes round by the front (turn_front), the listener of a line looks toward the
speaker only as far as the audience half allows (listener_open)."""
from __future__ import annotations

import math

import pytest

from test_standards import cat, fm, staged  # noqa: F401  (one browser per module there; fixtures shared)


@pytest.fixture(scope="module", autouse=True)
def _one_browser_per_module():
    yield
    fm.close_browser()


FACING_JS = """([who, t0, t1, yaw]) => { const W = window.__COMPILED.world, D = Math.PI / 180, out = [];
  for (let t = t0; t <= t1 + 1e-9; t += .05) out.push(+Math.cos(yaw * D - PM.film.faceDir(W, who, t)).toFixed(3));
  return { facing: out, steps: W.steps.map(s => [s.r.do, s.start, s.end, s.standards || []]), log: (W.standardLog || []).map(l => l.standard + ': ' + l.msg) }; }"""

TURN = """title: a turn
set: garden
cast:
  mira: {from: mira, at: [100, 100]}
action:
  - {who: mira, do: turn, to: 120, dur: .3}
  - {who: mira, do: turn, to: 285, dur: 1.2}
cameras:
  wide: {preset: master, yaw: 30}
edits:
  cut: [[0, wide]]
"""


def test_a_turn_goes_round_by_the_front_never_by_the_back(tmp_path, cat):
    """(FK2, demo-life 12.5 s) Mira turns from 120 to 285 degrees with the master at 30: the short way (+165) swings
    her face through 210 degrees, her back square to every held camera. Round by the front, her face never turns
    more than ~105 degrees from the master's way (facing above -0.3) through the turn."""
    probs, _, r = staged(tmp_path, TURN, FACING_JS, ["mira", 0.3, 1.5, 30])
    assert probs == [], probs
    assert min(r["facing"]) > -.3, r
    assert any("turn_front" in s for s in r["log"]), r["log"]


LISTEN = """title: a listener
set: garden
cast:
  mira: {from: mira, at: [100, 80], facing: [111.5, 60]}
  leo: {from: leo, at: [111.5, 60], facing: [100, 80]}
action:
  - {who: leo, do: say, text: "A letter for you, Mira!", to: mira}
cameras:
  wide: {preset: master, yaw: 30}
edits:
  cut: [[0, wide]]
"""


def test_the_listener_looks_toward_the_front_while_spoken_to(tmp_path, cat):
    """(FK2, demo-life 14.39 s) Leo speaks to Mira; she looks straight at him, 90 degrees off the master (face -60,
    master 30), so a camera that sees his face sees the back of her head. While he speaks she turns her head toward him
    only as far as the audience half allows: mid-line her face is within ~55 degrees of the master's way (facing
    above 0.5); after the line it goes back to him."""
    probs, _, r = staged(tmp_path, LISTEN, FACING_JS, ["mira", 0, 3.0, 30])
    assert probs == [], probs
    say = next(s for s in r["steps"] if s[0] == "say")
    mid = [f for i, f in enumerate(r["facing"]) if say[1] + .5 <= i * .05 <= say[2] - .5]
    assert mid and min(mid) > .5, (mid, r["log"])


ANIMAL = """title: a dog turned away
set: garden
cast:
  rex: {from: rex, at: [100, 100], facing: [100, 140]}
action:
  - {who: rex, do: wait, dur: 2}
cameras:
  wide: {preset: medium, who: rex, yaw: 270}
edits:
  cut: [[0, wide]]
"""

ANIMAL_JS = """() => { const R = window.__COMPILED, W = R.world, c = R.cams.wide.at(1);
  return { share: PM.film.faceShare(W, 'rex', 1, c), kinds: PM.film.ANIMAL_FACE,
           subject: PM.get('rule', 'back_of_head').at(W, 1, null, null, c, null, [], ['rex']),
           other: PM.get('rule', 'back_of_head').at(W, 1, null, null, c, null, [], []) }; }"""


def test_an_animal_subject_s_back_is_judged_like_a_person_s(tmp_path, cat):
    """(FK2: street-corner Rex, tea-time's cat, park-day Pip) A dog standing still with its back to the camera, the
    shot's subject: back_of_head finds the back of its head as it would a person's. Not the subject: not judged."""
    probs, _, r = staged(tmp_path, ANIMAL, ANIMAL_JS)
    assert probs == [], probs
    assert {"dog", "cat", "bird"} <= set(r["kinds"]), r
    assert r["share"] < 0, r
    assert any("rex" in w for w in r["subject"]), r
    assert r["other"] == [], r
