"""Hand edits and pins judged by the same rules as the automatic edit, and adjusted within the author's intent where a
shot fails (lane hand, docs/gaps.md "Hand edits and pins"). Round 10: miras-letter's hand cut kept five backs of Mira's
head and demo-cams' pins an over-the-shoulder back, because the rules were never asked about an author's camera. Now a
hand edit is a pin per row; a pin that breaks a rule is the same camera turned, raised or pulled in or out, nearest
first (src/cameras/_adjust.js), unless the row or pin says exact: true. Mutations: tools/mutations/hand.yaml."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_film import cat, fm, _film_page  # noqa: E402,F401

# Mira faces +y (to the front); the hand camera `cam` at yaw 270 sees the back of her head (face share -0.79)
MADE = """title: Made
set: garden
cast:
  mira: {from: mira, at: [100, 120], facing: [100, 220]}
action:
  - {who: mira, do: wave, dur: 5}
cameras:
  wide: {preset: master, yaw: 30}
  cam: {preset: medium, who: mira, yaw: 270, avoid: false}
edits:
  cut: [[0, wide], [2.4, cam%s]]
"""

ROWS_JS = """() => {
  return (window.__EXPLAIN.cut || []).map(r => ({t0: r.t0, camera: r.camera, preset: r.preset, faults: r.faults, adjusted: r.adjusted || null})); }"""

SHARE_JS = """(name) => { const r = PM.compile(window.__SPEC), cam = r.cams[name], W = r.world;
  return [3, 4.5, 6].map(t => PM.film.faceShare(W, 'mira', t, cam.at(t))); }"""


def _rows(tmp_path, cat, extra=""):
    film, spec, probs, _, _ = _film_page(tmp_path, cat, MADE % extra)
    assert probs == [], probs
    with fm.Page(fm.page_html("hand", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        rows = p.pg.evaluate(ROWS_JS)
        shares = p.pg.evaluate(SHARE_JS, rows[1]["camera"])
    return rows, shares


def test_a_hand_shot_of_the_back_of_a_head_is_adjusted_to_show_the_face(tmp_path, cat):
    """(hand) The made film's hand row films Mira's back as written; the edit turns the same medium round her until her
    face reads, keeping its time, subject and preset."""
    rows, shares = _rows(tmp_path, cat)
    assert [r["t0"] for r in rows] == [0, 2.4], rows
    shot = rows[1]
    assert shot["adjusted"] and shot["adjusted"]["from"] == "cam", shot
    assert any("back of mira's head" in f for f in shot["adjusted"]["faults"]), shot          # as written: her back
    assert shot["faults"] == [] and shot["preset"] == "medium", shot                          # adjusted: passes, still a medium
    assert min(shares) > .1, shares                                                           # her face reads all through


def test_exact_keeps_the_hand_camera_as_written(tmp_path, cat):
    """(hand) A film that wants its hand camera kept says so: exact: true keeps it, and its faults are listed."""
    rows, shares = _rows(tmp_path, cat, ", {exact: true}")
    shot = rows[1]
    assert shot["camera"] == "cam" and shot["adjusted"] is None, shot
    assert any("back of mira's head" in f for f in shot["faults"]), shot
    assert max(shares) < 0, shares


SPLIT_TURN = """title: Pin across 180 turn
set: garden
duration: 4.35
cast:
  mira: {from: mira, at: [150, 180], facing: [150, 280]}
action:
  - {who: mira, do: wait, at: 0.5, dur: 1.88}
  - {who: mira, do: turn, to: [150, 80], dur: 0.02}
  - {who: mira, do: wait, dur: 1.95}
cameras:
  wide: {preset: master, yaw: 30}
  cam: {preset: medium, who: mira, yaw: 270, avoid: false}
edits:
  cut: [[0, wide], [0.5, cam]]
"""


def test_a_pin_across_a_subject_reversal_splits_and_adjusts_each_half(tmp_path, cat):
    """(WD4/WD7) When a non-exact pin spans a >80 deg turn by its subject and no single camera offset clears every
    rule, the edit splits the pin at the subject's step boundary and adjusts each half independently so both pass."""
    film, spec, probs, _, _ = _film_page(tmp_path, cat, SPLIT_TURN)
    assert probs == [], probs
    with fm.Page(fm.page_html("hand_split", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        rows = p.pg.evaluate(ROWS_JS)
    pin_rows = [r for r in rows if r["t0"] >= 0.5]
    assert len(pin_rows) == 2, rows
    assert all(r["faults"] == [] for r in pin_rows), pin_rows
    assert pin_rows[0]["camera"] != pin_rows[1]["camera"], pin_rows
