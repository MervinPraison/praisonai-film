"""Round 14 S17: sit avoids standing actors in front of the seat when picking its approach spot
(docs/gaps.md S17: src/actions/sit.js checked only props, not PM.film.actorFeet)."""
from __future__ import annotations

import pytest

from test_standards import cat, fm, staged  # noqa: F401


@pytest.fixture(scope="module", autouse=True)
def _one_browser_per_module():
    yield
    fm.close_browser()


SIT_OCCUPIED = """title: sit_occupied_front
set: park
cast:
  ben: {from: leo, at: bench.front, facing: [100, 120]}
  ana: {from: nana-rose, at: [60, 100], facing: [100, 100]}
action:
  - {who: ana, do: sit, on: bench.seat}
cameras:
  wide: {preset: master, yaw: 40}
edits:
  cut: {auto: true, seed: 1}
"""

SIT_JS = """() => {
  const W = window.__COMPILED.world;
  const step = W.steps.find(s => s.r && s.r.do === 'sit');
  const t0 = step.start, t1 = step.end;
  let minD = 1e9, minT = t0;
  for (let k = 0; k <= 60; k++){
    const t = t0 + (t1 - t0) * k / 60;
    const a = W.pose('ana', t), b = W.pose('ben', t);
    const d = Math.hypot(a.x - b.x, a.y - b.y);
    if (d < minD){ minD = d; minT = t; }
  }
  const end = W.pose('ana', t1 + 0.1);
  const ben = W.pose('ben', t0);
  const r = PM.film.walkRadius(W, 'ana');
  return { minD, minT, sit: end.sit, ben: [ben.x, ben.y], pad: r };
}"""


def test_sit_approaches_from_a_side_clear_of_a_standing_person(tmp_path):
    """With Ben standing right in front of bench.seat, Ana sits from the clear side without walking into Ben."""
    _, _, res = staged(tmp_path, SIT_OCCUPIED, SIT_JS)
    assert res["sit"] > 0.9, f"Ana did not sit: {res}"
    assert res["minD"] > res["pad"] * 1.1, f"Ana walked right into Ben in front of the bench: {res}"
