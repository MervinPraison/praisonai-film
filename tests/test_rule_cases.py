"""Every picture rule of the automatic edit shown to turn a camera down on a made case (docs/gaps.md R1, preflight
`unproven_rules`): the edit's explain rows of one film (unmeasured: what the page judges) hold the rule's reason for at
least one camera it tried. Each rule has a mutation in tools/mutations/r1.yaml that switches it off; this test must then
fail. The films are the bundled examples where the rule already bites (measured 22 Nov, eng).

blank_paper is gone (eng, lead's call): its measure (src/edit.js paperOf) is 0 unless W.world === false, which no film
sets (the world round the set fills every frame); blank paper is guarded on the frame by the gate's paper_at_frame_edge
and the measured cut (measure_paper). test_no_rule_that_can_never_bite checks it stays gone.
loses_subject is counted only on cameras the search round the subject did not make: those take the quick judge, whose
inline early-out writes the same words (src/edit.js judge0), so the plugin would never be shown to be the one writing it."""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_film import ROOT, cat, fm  # noqa: E402,F401

CASES = {
    "loses_subject": ("demo-chars", r"^loses the subject out of frame$"),
    "head_cut": ("demo-chars", r"^cuts \w+'s head off$"),
    "view_blocked": ("tea-time", r"^view blocked by "),
    "near_prop": ("demo-street", r"^a near prop covers \d+% of the frame$"),
    "too_far_out": ("demo-street", r"^too far out \(set \d+% of the width, subject \d+% of the height\)$"),
    "small_hand": ("park-day", r"^\w+'s hand is drawn too small to read$"),
    "flies_against_nothing": ("park-day", r"^\w+ flies against nothing at [\d.]+ s \(no landmark in frame\)$"),
}
_EX = {}


GRID = re.compile(r"_g\d+_\d+_\d+")   # a camera of the search round the subject (src/edit.js gridCam)


def _explain(name):
    if name not in _EX:
        film = fm.Film(ROOT / "films" / f"{name}.yaml")
        spec, probs, ex, _ = fm.check_film(film, explain=True, measure=False)
        assert probs == [], probs
        _EX[name] = ex
    return _EX[name]


@pytest.mark.parametrize("rule", sorted(CASES))
def test_every_picture_rule_turns_a_camera_down_on_a_made_case(rule):
    name, _ = CASES[rule]
    assert (ROOT / "src" / "rules" / f"{rule}.js").is_file()
    ex = _explain(name)
    pat = re.compile(CASES[rule][1])
    hits = [(s["t0"], r["camera"]) for rows in ex.values() for s in rows for r in s.get("rejected") or []
            if any(pat.search(w.strip()) for w in r["why"].split(";")) and not (rule == "loses_subject" and GRID.search(r["camera"]))]
    hits += [(s["t0"], s["camera"]) for rows in ex.values() for s in rows for w in s.get("faults") or [] if pat.search(str(w).strip())]
    assert hits, f"{rule}: no camera of the edit turned down for {pat.pattern!r}"


def test_no_rule_that_can_never_bite():
    """blank_paper could never write its reason (paperOf is 0 while the world fills every frame): a rule that cannot fail
    proves nothing and costs a judge per camera. It was dropped; the edit still reports a shot's paper share (explain fill)."""
    assert not (ROOT / "src" / "rules" / "blank_paper.js").exists()
