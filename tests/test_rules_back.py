"""Backs of heads and hidden faces judged at the moments the reviewer saw (lane fk2, docs/gaps.md "Round 9 score",
fault kind 2: 19 lines in round 9, the reviewer reading one still a second at full size). Each test fails without its
fix (tools/mutations/fk.yaml)."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_film import cat, fm  # noqa: E402,F401

MADE = """title: Made
set: garden
cast:
  mira: {from: mira, at: [90, 80], facing: ada}
  ada: {from: ada, at: [%s], facing: mira}
action:
  - {who: mira, do: wave, dur: 4}
"""

def _page(tmp_path, cat, ada="125, 80"):
    from test_film import _film_page
    film, spec, probs, _, _ = _film_page(tmp_path, cat, MADE % ada)
    assert probs == [], probs
    return fm.Page(fm.page_html("bk", fm.plugin_files(film.plugins), film.library, spec, True))


def _rule_with(rule, ctx_js):
    return "() => { const r = PM.get('rule', '%s'); %s }" % (rule, ctx_js)


SPEAKS_JS = _rule_with("speaks_back", """
  const cam = {at: t => ({t})}, s = {t0: 0, t1: 4, beat: {do: 'say', who: 'ada', t0: 0, t1: 4}};
  // the face turned away from 1.0 to 1.4 s of the line only: the shot's and the line's own moments all see it
  const shown = (c, id, t) => !(t > 1 && t < 1.4);
  return r.judge({cam, s, ts: [.05, 2, 3.95], speaker: 'ada', lineTs: [.3, 2], faceShown: shown}); """)

PAIR_JS = _rule_with("pair_back", """
  const s = {t0: 0, t1: 4, idiom: 'conversation', pair: ['ada', 'mira']};
  const pairBack = (cam, sh, ts) => ts.some(t => t > 1 && t < 1.4) ? ['mira', -.5] : null;
  return r.judge({cam: {}, s, ts: [.05, 2, 3.95], pairBack}); """)


def test_a_speaker_turned_away_inside_the_line_is_a_fault(tmp_path, cat):
    """(fk2) speaks_back looked at the shot's middle and end and the line's start and middle; the reviewer saw the
    speaker's back between them (demo-life 14.5 s, Leo a back under his own line). Every 0.25 s of the line now."""
    with _page(tmp_path, cat) as p:
        got = p.pg.evaluate(SPEAKS_JS)
    assert got == ["ada speaks with their back to us"], got


def test_a_pair_turned_away_between_the_shot_s_moments_is_a_fault(tmp_path, cat):
    """(fk2) pair_back looked at three moments of a two-shot; the reviewer saw one of the pair turned away between them
    (tea-time 14.5-15.3 s). Every 0.25 s now."""
    with _page(tmp_path, cat) as p:
        got = p.pg.evaluate(PAIR_JS)
    assert got and "mira's back in a two-shot" in got[0], got
