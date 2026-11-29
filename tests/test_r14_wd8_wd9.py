"""Round 14 WD8 & WD9:
- WD8: judge_draw_through catches a foreground solid prop drawn 100% in front of a person's upper body (not only mixed painter order).
- WD9: action_seen checks the actor who actually performed a named action when someone says a line about it (e.g. "What a jump!" -> jumper in frame),
       and checks that a keyed gesture (do: keys) is seen from a readable face/front angle (not hidden top-down / behind).
"""
from __future__ import annotations

import pytest

from test_judge import APART, CAMS, _has, _judge, _seed, fm as jfm  # noqa: F401
from test_standards import fm as sfm, staged  # noqa: F401


@pytest.fixture(scope="module", autouse=True)
def _close_browsers():
    yield
    jfm.close_browser()
    sfm.close_browser()


def test_wd8_foreground_solid_prop_across_upper_body_is_judged(tmp_path):
    """A traffic light pole standing directly in front of Ana's upper body (100% in front, p_front=1, mix=0) is caught by judge_draw_through."""
    # street_corner has `lights` (traffic_light) at [92, 138]; place Ana just south of it facing north (+y) and shoot from north (+y -> yaw 90).
    with_pole = _seed(
        "  ana: {from: ada, at: [40, 128], facing: [40, 160], mood: happy}",
        "  ana: {from: ada, at: [92, 126], facing: [92, 160], mood: happy}",
        APART,
    )
    with_pole = _seed(
        "  near: {preset: medium, who: ana}",
        "  near: {keys: [{t: 0, yaw: 90, pitch: 10, c: [92, 126, 20], e: 40}]}",
        with_pole,
    )
    assert not _judge(tmp_path, APART, "cut").get("judge_draw_through")
    p = _judge(tmp_path, with_pole, "cut")
    assert _has(p, "judge_draw_through", "lights", "ana"), f"foreground traffic light across Ana was missed: {p}"


REACTION_FILM = """title: reaction_off_frame
set: park
cast:
  mira: {from: mira, at: [140, 150], facing: [170, 150]}
  rex:  {from: rex,  at: [30, 150],  facing: [140, 150]}
action:
  - {id: hop, who: rex, do: jump, dur: 0.8}
  - {who: mira, do: say, text: "What a jump!", after: hop}
cameras:
  wide: {preset: master, yaw: 35}
  mira_only: {preset: medium, who: mira, turn: 20}
  both_wide: {preset: master, yaw: 35}
edits:
  cut: {auto: true, seed: 1}
"""

REACTION_JS = """() => {
  const C = window.__COMPILED, W = C.world, R = PM.get('rule', 'action_seen');
  const say = W.steps.find(s => s.r && s.r.do === 'say');
  const t = (say.start + say.end) / 2;
  const built = PM.autoEdit.builtAt(t);
  return {
    miraOnly: R.at(W, t, built, ['mira'], C.cams.mira_only.at(t), 'speaker'),
    bothWide: R.at(W, t, built, ['mira', 'rex'], C.cams.both_wide.at(t), 'wide'),
  };
}"""


def test_wd9_action_seen_checks_the_actor_who_did_the_named_action(tmp_path):
    """When Mira says 'What a jump!' right after Rex jumps, a shot with Rex off frame is flagged by action_seen."""
    probs, _, res = staged(tmp_path, REACTION_FILM, REACTION_JS)
    assert not probs, probs
    assert any("rex" in w for w in res["miraOnly"]), f"action_seen missed Rex off-frame during 'What a jump!': {res}"
    assert not res["bothWide"], f"wide with both visible should pass: {res['bothWide']}"
