"""Lane r12 (docs/gaps.md RN12a, RN12b). A walk to open a prop ends beside the opening, facing the held half and clear
of its swing, also for someone a hand edit's cameras are framed on (approach_to_open); a pin marked exact: true is
the author's camera with its faults accepted, so the gate warns and never stops on it (owner, 22 Nov 2026)."""
from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

import pytest

from test_standards import cat, fm, staged  # noqa: F401  (one browser per module there; fixtures shared)

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module", autouse=True)
def _one_browser_per_module():
    yield
    fm.close_browser()


OPEN_JS = """([who, yaw]) => { const W = window.__COMPILED.world, D = Math.PI / 180, F = PM.film;
  const op = W.steps.find(s => s.r.do === 'open' && s.who === who), t = op.start + op.dur * .5, q = W.pose(who, t);
  return { t, x: q.x, y: q.y, facing: +Math.cos(yaw * D - F.faceDir(W, who, t)).toFixed(3),
           log: (W.standardLog || []).map(l => l.standard + ': ' + l.msg) }; }"""

# Mira walks to the mailbox's front to open it (garden: the box's door faces +x, the master at yaw 30). As written she
# stands square in front of the door, her back to the held half (facing -0.5, miras-letter 9.7-12.9 s). The hand edit's
# camera follows her (who: mira), so she is someone a hand edit is framed on: every other standard leaves her as written.
OPEN = """title: a mailbox opened
set: garden
cast:
  mira: {from: mira, at: [175, 70], facing: box}
action:
  - {who: mira, do: walk, to: box.front}
  - {who: mira, do: turn, to: box}
  - {who: mira, do: open, what: box.door, dur: 0.7}
  - {who: mira, do: take, what: box.letter, dur: 1.2}
cameras:
  wide: {preset: master, yaw: 30}
  near: {preset: medium, who: mira, yaw: 30}
edits:
  cut: [[0, wide], [1.0, near]]
"""


def test_a_walk_to_open_a_prop_ends_beside_the_opening_facing_the_held_half(tmp_path, cat):
    """(RN12a, miras-letter 9.7-12.9 s) While she opens the mailbox Mira faces within ~70 degrees of the master's way
    (facing above 0.3), standing on the opening's side of the box and clear of the door's swing (the open door stands
    out 11 units at her chest: never within half the box's width + her body of where it swings)."""
    probs, _, r = staged(tmp_path, OPEN, OPEN_JS, ["mira", 30])
    assert probs == [], probs
    assert r["facing"] > .3, r
    assert any(s.startswith("approach_to_open: stops beside box.door") for s in r["log"]), r["log"]
    # the door's swing (the mailbox at [145, 40], h 0: hinge x 152.3, out to x ~161 at y 40): she is clear of it
    d = math.hypot(max(0.0, max(152.3 - r["x"], r["x"] - 161.4)), r["y"] - 40)
    assert d >= 6 + 3, r
    assert r["x"] >= 153 - 1e-6, r          # on the opening's side of the box's front face (a hand never through its wall)


def _shot_geometry():
    spec = importlib.util.spec_from_file_location("sg_r12", ROOT / "src" / "checks" / "shot_geometry.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class _Ctx:
    edit = "hand"
    fm = None

    def __init__(self, rows):
        self.rows, self.warnings = rows, []

    def problems(self, kind):
        return []

    def shots(self):
        return self.rows

    def warn(self, msg):
        self.warnings.append(msg)

    def full_page(self):          # an exact pin is never measured on the frame: asking for the page is a failure here
        raise AssertionError("an exact pin was measured on the frame")


def test_an_exact_pin_s_faults_are_accepted_by_the_gate_as_a_warning():
    """(RN12b, R11b owner decision) demo-cams' pair pin with only the flower bed cut by the frame edge, marked exact:
    true: shot_geometry (G2) reports no error for it, only a warning naming the accepted fault. The same row without
    exact stays an error."""
    sg = _shot_geometry()
    row = {"t0": 10.6, "t1": 12.8, "camera": "pair", "subject": ("sam",), "auto": False, "pinned": True,
           "faults": ["the flower bed bed2 cut by the frame edge"]}
    ctx = _Ctx([dict(row, exact=True)])
    assert sg.run(ctx) == []
    assert any("bed2" in w and "accepted" in w for w in ctx.warnings), ctx.warnings
    loud = _Ctx([dict(row, exact=False, auto=True)])      # auto: no frame measure, the pinned fault alone
    assert any("pinned, but the flower bed bed2" in o for o in sg.run(loud))
