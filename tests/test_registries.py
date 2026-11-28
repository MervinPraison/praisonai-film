"""(docs/gaps.md M11) What the core used to hard-code is the plugins' own data: which actions make which idiom and shot
sizes, cut on action and are checked as seen (an action's `edit: {idiom, shots, cut_on, seen}`), which camera presets
compose thirds (a preset's `thirds: true`) and the least-bad pick's reason weights (library/edit/weights.yaml). Each test
changes only that data, from a film's own plugin file, and the edit follows: a new entry needs no edit of src/edit.js
or src/rules/action_seen.js."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_film import ROOT, cat, fm  # noqa: E402,F401

BASE = (ROOT / "tests" / "films" / "base.yaml").read_text()


def _check(tmp_path, cat, js=None, edit="  cut: {auto: true, seed: 1}"):
    text = BASE.replace("  cut: {auto: true, seed: 1}", edit, 1)
    if js:
        (tmp_path / "data.js").write_text(js)
        text = text.replace("cast:", "plugins: [data.js]\ncast:", 1)
    f = tmp_path / "film.yaml"
    f.write_text(text)
    film = fm.Film(f)
    spec, probs, ex, _ = fm.check_film(film, cat=cat, measure=False)
    return probs, ex["cut"]


def _walks(rows):
    return [r for r in rows if r["beat"] and "ana walk" in str(r["beat"])]


def test_an_actions_idiom_is_its_own_data(tmp_path, cat):
    """Ana's walk to the bench gets a shot; the same action marked `edit: {idiom: skip}` (as wait and follow are) is no beat."""
    probs, rows = _check(tmp_path, cat)
    assert probs == [], probs
    assert _walks(rows), [(r["idiom"], r["beat"]) for r in rows]
    (tmp_path / "b").mkdir()
    probs, rows = _check(tmp_path / "b", cat, "PM.get('action', 'walk').edit = { idiom: 'skip' };\n")
    assert probs == [], probs
    assert not _walks(rows), [(r["idiom"], r["beat"]) for r in rows]


def test_cut_on_action_is_the_actions_own_flag(tmp_path, cat):
    """cut_on_action moves a cut into a movement only for actions flagged `cut_on: true`: walk is not, until its data says so."""
    opt = "  cut: {auto: true, seed: 1, cut_on_action: 0.3}"
    probs, rows = _check(tmp_path, cat, edit=opt)
    assert probs == [], probs
    assert not any("cut on action" in r["why"] for r in _walks(rows)), _walks(rows)
    (tmp_path / "b").mkdir()
    probs, rows = _check(tmp_path / "b", cat, "PM.get('action', 'walk').edit = Object.assign({}, PM.get('action', 'walk').edit, { cut_on: true });\n", edit=opt)
    assert probs == [], probs
    assert any("cut on action" in r["why"] for r in _walks(rows)), [(r["t0"], r["why"]) for r in _walks(rows)]


def test_a_presets_thirds_is_its_own_flag(tmp_path, cat):
    """thirds: true composes on a third only the presets flagged `thirds: true` (their made cameras end _th); flag one more
    (two_shot) and its made cameras are composed too."""
    opt = "  cut: {auto: true, seed: 1, thirds: true}"
    names = lambda rows: {n for r in rows for n in [r["camera"], *(x["camera"] for x in r["rejected"])]}
    probs, rows = _check(tmp_path, cat, edit=opt)
    assert probs == [], probs
    before = names(rows)
    assert any(n.endswith("_th") for n in before), sorted(before)[:20]
    assert not any(n.startswith("auto_two_shot_") and n.endswith("_th") for n in before), sorted(before)
    (tmp_path / "b").mkdir()
    probs, rows = _check(tmp_path / "b", cat, "PM.get('camera', 'two_shot').thirds = true;\n", edit=opt)
    assert probs == [], probs
    assert any(n.startswith("auto_two_shot_") and n.endswith("_th") for n in names(rows)), sorted(names(rows))


def test_the_least_bad_weights_are_library_data(tmp_path, cat):
    """the least-bad pick weighs reasons by library/edit/weights.yaml: without it the edit says so rather than guess."""
    f = tmp_path / "film.yaml"
    f.write_text(BASE)
    film = fm.Film(f)
    film.library.pop("edit", None)
    _, probs, ex, _ = fm.check_film(film, cat=cat, measure=False)
    assert "cut" not in ex and any("library/edit/weights.yaml" in p for p in probs), probs
    w = fm.load_library()["edit"]["weights"]["reasons"]
    assert [r["weight"] for r in w] == [20, 7, 6, 2], w


SEEN_JS = """() => { const W = window.__COMPILED.world, s = W.steps.find(x => x.r && x.r.do === 'wave'), t = (s.start + s.end) / 2;
  const c = {yaw: 210, pitch: 60, c: [20, 20, 0], e: 10};
  const built = Object.values(W.props).map(inst => ({inst, parts: (PM.film.placedBuild(W, W.at(t), inst, {base: W.base, view: {yaw: c.yaw, pitch: c.pitch}, t}) || {parts: []}).parts}));
  return PM.get('rule', 'action_seen').at(W, t, built, null, c); }"""
MADE = """title: Made
set: garden
cast:
  mira: {from: mira, at: [90, 80]}
  ada: {from: ada, at: [120, 80]}
props:
  - {id: b1, type: bench, at: [105, 100]}
action:
  - {who: mira, do: wave, dur: 1}
"""


@pytest.mark.parametrize("flag", [False, True], ids=["wave", "wave-seen"])
def test_the_actions_action_seen_checks_are_their_own_flag(tmp_path, cat, flag):
    """action_seen checks the actions flagged `seen: true` (sit, jump, put, ...): a wave out of frame is no fault until the
    wave's own data says it must be seen."""
    from test_film import _film_page
    text = MADE
    if flag:
        (tmp_path / "data.js").write_text("PM.get('action', 'wave').edit = Object.assign({}, PM.get('action', 'wave').edit, { seen: true });\n")
        text = text.replace("cast:", "plugins: [data.js]\ncast:", 1)
    film, spec, probs, _, _ = _film_page(tmp_path, cat, text)
    assert probs == [], probs
    with fm.Page(fm.page_html("seen", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        got = p.pg.evaluate(SEEN_JS)
    assert ("mira does wave out of frame" in got) == flag, got
