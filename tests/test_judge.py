"""bin/film judge (bin/film_judge.py, src/checks/judge_*.py, docs/gaps.md PJ): screen-space checks counted on id-pass
stills, each with a made case it must catch and a clean one it must pass; and the automatic edit never consults them.

Needs Playwright + Chromium. Each film is tests/films/gate/ok.yaml with one thing changed, judged at a few times (--at),
so no test renders a film."""
from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GFX = ROOT / "tests" / "films"


def _film_module():
    loader = importlib.machinery.SourceFileLoader("film_cli_judge", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_cli_judge", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


fm = _film_module()
sys.path.insert(0, str(ROOT / "bin"))
import film_gate as gate                       # noqa: E402
import film_judge as judge                     # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def _one_browser_per_module():
    yield
    fm.close_browser()


OK = (GFX / "gate" / "ok.yaml").read_text()


def _seed(old, new, text):
    assert old in text, old
    return text.replace(old, new, 1)


# ana says "Morning!" at 1 s; `near` is a medium on her from the front, `back` the same from behind her, `high` a
# close-up lifted so the frame cuts the top of her head
CAMS = OK.replace("  wide: {preset: master}", "  wide: {preset: master}\n  near: {preset: medium, who: ana}\n"
                  "  back: {preset: medium, who: ana, turn: 200}\n  high: {preset: closeup, who: ana, lift: -9}", 1)
CAMS = CAMS.replace("  cut: [[0, wide]]", "  cut: [[0, near, {exact: true}]]\n  back: [[0, back, {exact: true}]]\n  high: [[0, high, {exact: true}]]\n  far: [[0, near, {exact: true}], [0.5, wide, {exact: true}]]", 1)
# ana and ben standing still, ben 12 units in front of her (the nearest the simulation lets two people stand), or apart
STILL = _seed("  - {who: ben, do: walk, to: ana}\n", "", _seed("  ana: {from: ada, at: bench.front, facing: [40, 128], mood: happy}",
              "  ana: {from: ada, at: [40, 128], facing: [40, 160], mood: happy}", CAMS))
APART = _seed("  ben: {from: leo, at: [40, 128], mood: happy}", "  ben: {from: leo, at: [64, 128], facing: [40, 128], mood: happy}", STILL)
INTO = _seed("  ben: {from: leo, at: [40, 128], mood: happy}", "  ben: {from: leo, at: [40, 140], facing: [40, 128], mood: happy}", STILL)


def _judge(tmp_path, text, edit, at=(1.0,), name="film.yaml"):
    f = tmp_path / name
    f.write_text(text)
    return judge.run(fm, f, edit, at=list(at), out=lambda *a: None)["problems"]


def _has(probs, check, *words):
    return any(all(w in m for w in words) for m in probs.get(check, []))


def test_a_speaker_seen_from_behind_is_judged_turned_away_and_from_the_front_is_not(tmp_path):
    assert not _has(_judge(tmp_path, CAMS, "cut"), "judge_face_hidden", "ana"), "front medium: ana's face is seen"
    p = _judge(tmp_path, CAMS, "back")
    assert _has(p, "judge_face_hidden", "ana's face", "turned away"), p


def test_a_face_covered_by_another_body_is_judged_covered(tmp_path):
    """ben speaks at 3 s from behind ana's body: ana is directly in front of his face."""
    cov = _seed("  ana: {from: ada, at: [40, 128], facing: [40, 160], mood: happy}",
                "  ana: {from: ada, at: [64, 140], facing: [64, 160], mood: happy}", STILL)
    cov = _seed("  ben: {from: leo, at: [40, 128], mood: happy}",
                "  ben: {from: leo, at: [64, 126], facing: [64, 160], mood: happy}", cov)
    cov = _seed("  near: {preset: medium, who: ana}",
                "  near: {keys: [{t: 0, yaw: 90, pitch: 6, c: [64, 133, 18], e: 46}]}", cov)
    p = _judge(tmp_path, cov, "cut", at=(3.0,))
    assert _has(p, "judge_face_hidden", "ben's face", "covered by ana"), p


def test_a_head_cut_by_the_frame_edge_is_judged_on_its_pixels(tmp_path):
    assert not _has(_judge(tmp_path, CAMS, "cut"), "judge_edge_cut", "ana's head")
    p = _judge(tmp_path, CAMS, "high")
    assert _has(p, "judge_edge_cut", "ana's head cut by the frame edge"), p


def test_two_bodies_drawn_into_each_other_on_screen_are_judged(tmp_path):
    assert not _judge(tmp_path, APART, "cut").get("judge_draw_through")
    p = _judge(tmp_path, INTO, "cut")
    assert _has(p, "judge_draw_through", "ana and ben drawn into each other"), p


def test_a_tiny_subject_or_an_empty_frame_is_judged(tmp_path):
    """The master wide of the bus stop after the opening shot: ana is a few percent of the frame's height; the front
    medium is not small. (The opening shot, the establishing wide, is not judged.)"""
    assert not _judge(tmp_path, CAMS, "cut").get("judge_subject_small")
    assert not _judge(tmp_path, OK, "cut").get("judge_subject_small"), "the opening wide is not judged"
    p = _judge(tmp_path, CAMS, "far")
    assert _has(p, "judge_subject_small", "ana", "of the frame's height"), p


def test_the_id_pass_counts_the_frame_it_shows(tmp_path):
    """The id pass is the drawn frame: the zoomed pass's middle is the camera's frame (face boxes land on the face's
    own pixels), and a see-through shape (ada's glasses) is not painted over the eyes."""
    f = tmp_path / "film.yaml"
    f.write_text(CAMS)
    ctx = gate.Ctx(fm, f, "cut")
    try:
        fr = judge.JudgeCtx(ctx).frame(1.0)
        b = fr.face_box("ana")["box"]
        own = judge.both(judge.eq(fr.faces_ids, fr.idx("ana")), fr.inside)
        bb = own.getbbox()
        tol = 8                                            # a stroke's width past the face points' box
        assert bb and b[0] - tol <= bb[0] and bb[2] <= b[2] + tol and b[1] - tol <= bb[1] and bb[3] <= b[3] + tol, (b, bb)
        seen = judge.count(judge.both(judge.eq(fr.full, fr.idx("ana")), fr.face))
        assert seen > .9 * judge.count(own), "the glasses' lenses painted over ana's eyes"
    finally:
        ctx.close()


def test_the_judge_is_not_a_gate_stage_and_the_edit_never_consults_it(tmp_path, monkeypatch):
    """The judge is a referee: the automatic edit (bin/film check's measured cut) must make the same cut with the
    judge's checks registered and without them, and never call one. Otherwise the edit would be steered by the numbers
    that grade it."""
    cs = gate.load_checks(fm)
    jn = [n for n, m in cs.items() if getattr(m, "TIER", "") == "judge"]
    assert {"judge_face_hidden", "judge_edge_cut", "judge_draw_through", "judge_subject_small"} <= set(jn)
    rows = gate.tiers(cs)
    assert [r for r in rows if r["tier"] == "judge"][0].get("gate") is False
    assert "judge" not in gate.tier_line()
    monkeypatch.setenv("FILM_CACHE", "0")
    calls = []
    for n in jn:
        monkeypatch.setattr(cs[n], "run", lambda ctx, n=n: calls.append(n) or [])

    def cut(load):
        monkeypatch.setattr(gate, "load_checks", load)
        gate._FRAME.clear()
        fm._MEASURED.clear()
        f = tmp_path / "base.yaml"
        f.write_text((GFX / "base.yaml").read_text())
        film = fm.Film(f)
        spec, probs, ex, _ = fm.check_film(film, measure=True)
        return json.dumps({"edits": spec.get("edits"), "shots": ex.get("cut")}, sort_keys=True, default=str)

    real, real_tiers = gate.load_checks, gate.tiers
    with_judge = cut(lambda fm_, film=None: {**real(fm_, film), **{n: cs[n] for n in jn}})
    # off: no judge check files and no judge tier
    monkeypatch.setattr(gate, "tiers", lambda checks: [r for r in real_tiers({**checks, **{n: cs[n] for n in jn}}) if r["tier"] != "judge"])
    without = cut(lambda fm_, film=None: {k: v for k, v in real(fm_, film).items() if getattr(v, "TIER", "") != "judge"})
    assert with_judge == without
    assert not calls, f"the edit called the judge's checks: {sorted(set(calls))}"
    assert '"camera"' in with_judge                      # a real measured cut was compared, not two empty ones
