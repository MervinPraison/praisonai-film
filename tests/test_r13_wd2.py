"""Lane r13-wd2 (docs/gaps.md WD2): standard gesture_open keeps a person waving or pointing at a target behind the
audience half angled open to the held half (within TURN degrees of the master's way), so they never turn their back
on the cameras and stay facing backward for subsequent shots (park-day 30.5 s and 36.5 s Leo's back after waving to Pip)."""
from __future__ import annotations

import pytest

from test_standards import cat, fm, staged  # noqa: F401


@pytest.fixture(scope="module", autouse=True)
def _one_browser_per_module():
    yield
    fm.close_browser()


GESTURE_JS = """([who, yaw]) => { const W = window.__COMPILED.world, D = Math.PI / 180, F = PM.film;
  const wv = W.steps.find(s => s.r.do === 'wave' && s.who === who);
  const tMid = wv.start + wv.dur * .6, tAfter = wv.end + .5;
  return {
    mid: +Math.cos(yaw * D - F.faceDir(W, who, tMid)).toFixed(3),
    after: +Math.cos(yaw * D - F.faceDir(W, who, tAfter)).toFixed(3),
    hAfter: Math.round(W.pose(who, tAfter).h / D),
    log: (W.standardLog || []).map(l => l.standard + ': ' + l.msg),
  }; }"""

# Leo at [145, 153] waves to Pip at [118, 178] (heading 137 deg, 102 deg off master 35 -> back to the held half).
# Mirrors park-day step 8 -> 30.5 s / 36.5 s.
WAVE_BACK = """title: wave toward back of set
set: park
cast:
  leo: {from: leo, at: [145, 153], facing: [145, 190]}
  pip: {from: pip, at: rock.top}
action:
  - {who: leo, do: wave, to: pip}
  - {who: pip, do: nod, after: prev, dur: 2.0}
cameras:
  wide: {preset: master, yaw: 35}
edits:
  cut: {auto: true, seed: 1}
"""


def test_wave_to_target_behind_held_half_keeps_face_open(tmp_path, cat):
    """(WD2) Waving to a target outside the audience half turns the actor toward the target only as far as the held
    half allows (facing >= 0.25 vs master), so neither the wave nor the shots after it show their back."""
    probs, _, r = staged(tmp_path, WAVE_BACK, GESTURE_JS, ["leo", 35])
    assert probs == [], probs
    assert r["mid"] >= 0.25, r
    assert r["after"] >= 0.25, r
    assert any(s.startswith("gesture_open:") for s in r["log"]), r["log"]


WAVE_RECIPIENT = """title: wave recipient opens to front
set: park
cast:
  nana: {from: nana-rose, at: bench.front, facing: [145, 153]}
  leo:  {from: leo, at: [145, 153], facing: [145, 220]}
action:
  - {who: nana, do: wave, to: leo, dur: 1.6}
cameras:
  wide: {preset: master, yaw: 35}
edits:
  cut: {auto: true, seed: 1}
"""

RECIPIENT_JS = """([who, yaw]) => { const W = window.__COMPILED.world, D = Math.PI / 180, F = PM.film;
  const wv = W.steps.find(s => s.r.do === 'wave');
  const t = wv.start + wv.dur * .6;
  return {
    share335: +F.faceShare(W, who, t, {yaw: 335, pitch: 38}).toFixed(3),
    fd: Math.round(F.faceDir(W, who, t) / D),
    log: (W.standardLog || []).map(l => l.standard + ': ' + l.msg),
  }; }"""


def test_wave_recipient_opposite_master_opens_face_to_held_half(tmp_path, cat):
    """(WD2) When Nana waves to Leo who stands nearly opposite the master direction (>135 deg off master 35),
    listener_open turns Leo's head to the master (35 deg) so cameras on either side of the held half (e.g. yaw 335)
    see Leo's face clearly (>= 0.25) instead of the back of his head (-0.27)."""
    probs, _, r = staged(tmp_path, WAVE_RECIPIENT, RECIPIENT_JS, ["leo", 35])
    assert probs == [], probs
    assert r["share335"] >= 0.25, r
    assert any(s.startswith("listener_open: leo listens toward the front") for s in r["log"]), r["log"]
