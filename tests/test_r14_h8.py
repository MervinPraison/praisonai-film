"""Round 14 H8: background-only crowd wanderers are ignored by film.edgeCut and the automatic edit's picture rules
(docs/gaps.md H8: src/edit.js skipped background steps for shot requests, but edgeCut and castIds still judged wanderers)."""
from __future__ import annotations

import pytest

from test_standards import fm, staged  # noqa: F401


@pytest.fixture(scope="module", autouse=True)
def _one_browser_per_module():
    yield
    fm.close_browser()


CROWD_EDGE = """title: crowd_background_edge
set: park
cast:
  mira: {from: mira, at: [140, 150], facing: [140, 190]}
  passer: {from: leo, at: [164, 150], facing: [164, 190]}
action:
  - {who: mira, do: say, text: "Nice day in the park!", dur: 2.0}
  - {who: passer, do: wander, area: [158, 145, 172, 155], seed: 1}
cameras:
  wide: {preset: master, yaw: 35}
  tight: {keys: [{t: 0, yaw: 90, pitch: 15, c: [140, 150, 18], e: 26}]}
edits:
  cut: {auto: true, seed: 1}
"""

EDGE_JS = """() => {
  const C = window.__COMPILED, W = C.world, c = C.cams.tight.at(0.5);
  // Check both edgeCut directly and that passer is a background-only actor partly at the edge of `tight`
  const rect = PM.film.inView(c, vb => ({ vb, passer: PM.film.bodyRect(W, 'passer', 0.5) }));
  return { edgeCut: PM.film.edgeCut(W, c, 0.5), rect };
}"""


def test_h8_background_wanderer_is_not_flagged_by_edge_cut(tmp_path):
    """A background-only crowd wanderer crossing the frame edge is never reported by film.edgeCut."""
    probs, _, res = staged(tmp_path, CROWD_EDGE, EDGE_JS)
    assert not probs, probs
    vb, pr = res["rect"]["vb"], res["rect"]["passer"]
    # Sanity check: passer really IS straddling the frame edge in `tight`
    straddles = pr[2] > vb[0] and pr[0] < vb[0] + vb[2] and (pr[0] < vb[0] or pr[2] > vb[0] + vb[2])
    assert straddles, f"fixture must place passer across the edge: {res['rect']}"
    assert "passer" not in res["edgeCut"], f"background wanderer should be ignored by edgeCut: {res['edgeCut']}"
