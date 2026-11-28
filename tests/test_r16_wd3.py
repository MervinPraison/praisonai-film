"""WD3 (Round 16): tea-time clean two-shot (both Nana and Cat's faces at 14.17 s) and zero least-bad shots (2.40 s walk).
Shared fixes:
- src/standards/listener_open.js: cap listener open angle against speaker on the opposite side of master (SPREAD: 80).
- src/edit.js: a solo shot before a conversation never pre-locks the pair's 180-deg line; a solo prop-use shot (using)
  has no pair line; a >60 deg corner turn in a walk starts a new travel leg; fine search refines top non-grid idiom
  seeds (follow/tracking) as well as static grid seeds.
Mutations: tools/mutations/r16_wd3.yaml."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_film import ROOT, cat, fm, _film_page  # noqa: E402,F401

OPPOSITE_SIDES = """title: Opposite sides of master
set: kitchen
cast:
  nana: {from: nana-rose, at: [30, 45], facing: [95, 24]}
  cat: {from: marmalade, at: [95, 24], facing: [88, 50]}
action:
  - {who: nana, do: say, text: "Nearly ready.", to: cat, at: 1.0}
cameras:
  wide: {preset: master, yaw: 40}
edits:
  cut: {auto: true, seed: 1}
"""


def test_listener_open_caps_spread_against_speaker_on_opposite_side_of_master(tmp_path, cat):
    """(WD3) When the speaker faces to one side of the master (nana at -18 deg, master 40) and the listener wants to
    look from the opposite side (+162 deg), listener_open caps the listener's offset so speaker-to-listener spread stays
    within SPREAD (80 deg), leaving a clear front two-shot window."""
    film, spec, probs, _, _ = _film_page(tmp_path, cat, OPPOSITE_SIDES)
    assert probs == [], probs
    with fm.Page(fm.page_html("wd3_spread", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        res = p.pg.evaluate("""() => {
            const r = PM.compile(window.__SPEC), W = r.world;
            const nFd = PM.film.faceDir(W, 'nana', 1.8) * 180 / Math.PI;
            const cFd = PM.film.faceDir(W, 'cat', 1.8) * 180 / Math.PI;
            const diff = Math.abs(Math.atan2(Math.sin((cFd - nFd) * PM.film.DEG), Math.cos((cFd - nFd) * PM.film.DEG))) / PM.film.DEG;
            return { nFd: Math.round(nFd), cFd: Math.round(cFd), diff: Math.round(diff) };
        }""")
    assert res["diff"] <= 85, res


def test_tea_time_shows_both_faces_at_nearly_ready_and_has_zero_least_bad_shots(cat):
    """(WD3) films/tea-time.yaml has 0 least-bad shots (2.40 s walk refined cleanly, 4.78 s new corner leg, 15.97 s solo
    prop-use not bound to pair line) and the 14.17 s conversation shot shows both Nana's and Cat's faces."""
    film = fm.Film(ROOT / "films" / "tea-time.yaml")
    spec, probs, ex_all, _ = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    rows = ex_all["cut"]
    bad = [r for r in rows if r.get("why", "").startswith("nothing passed")]
    assert bad == [], bad
    conv = next(r for r in rows if r["idiom"] == "conversation")
    assert "back in a two-shot" not in conv["why"], conv
    with fm.Page(fm.page_html("wd3_tea", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        shares = p.pg.evaluate("""([camName, t0, t1]) => {
            const r = PM.compile(window.__SPEC), W = r.world, c = r.cams[camName];
            const tm = (t0 + t1) / 2;
            return {
                nana: +PM.film.faceShare(W, 'nana', tm, c.at(tm)).toFixed(3),
                cat: +PM.film.faceShare(W, 'cat', tm, c.at(tm)).toFixed(3),
            };
        }""", [conv["camera"], conv["t0"], conv["t1"]])
    assert shares["nana"] >= 0.45 and shares["cat"] >= 0.15, (conv, shares)
