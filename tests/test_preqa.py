"""bin/film preqa (tools/preqa/_core.py and its predictors): predictors are plugins (a file + a line), errors come first and
exit 1, the round score never reports a missing review as 0, stale xfails and rule agreement read the film data."""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "preqa"))
import _core as P  # noqa: E402
import labels as L  # noqa: E402


def _args(**kw):
    a = dict(films=[], json=False, jobs=1, only=None, run_known=False, fail_fast=False, verbose=False, score=False, film_timeout=60)
    a.update(kw)
    return argparse.Namespace(**a)


@pytest.fixture
def preds(tmp_path, monkeypatch):
    d = tmp_path / "preqa"
    d.mkdir()
    monkeypatch.setattr(P, "PRED_DIR", d)
    monkeypatch.setattr(P, "OUT", tmp_path / "out")
    return d


def test_a_new_predictor_is_a_file_and_a_line_and_an_error_exits_1_first(preds, capsys):
    (preds / "always.py").write_text("def run(pc):\n    return [dict(rule='x', severity='warn', what='a warning'),"
                                     " dict(rule='y', severity='error', what='the error')]\n")
    (preds / "_predictors.yaml").write_text("- {name: always, scope: static}\n")
    assert P.run(_args(films=["demo-chars"], only="always")) == 1
    lines = [ln for ln in capsys.readouterr().out.splitlines() if ln.startswith(("ERROR", "WARN"))]
    assert lines[0].startswith("ERROR") and "the error" in lines[0], lines
    rep = yaml.safe_load((P.OUT / "issues.yaml").read_text())
    assert rep["issues"][0]["severity"] == "error" and set(P.FIELDS) <= set(rep["issues"][0])


def test_no_error_exits_0_and_a_listed_predictor_with_no_file_is_refused(preds):
    (preds / "quiet.py").write_text("def run(pc):\n    return [dict(rule='x', severity='warn', what='w')]\n")
    (preds / "_predictors.yaml").write_text("- {name: quiet, scope: static}\n")
    assert P.run(_args(films=["demo-chars"], only="quiet")) == 0
    (preds / "_predictors.yaml").write_text("- {name: quiet, scope: static}\n- {name: gone, scope: static}\n")
    with pytest.raises(SystemExit, match="no .*gone.py"):
        P.predictors()


def test_a_predictor_that_breaks_is_an_error_never_a_pass(preds):
    (preds / "broken.py").write_text("def run(pc):\n    raise ValueError('boom')\n")
    (preds / "_predictors.yaml").write_text("- {name: broken, scope: global}\n")
    assert P.run(_args(films=["demo-chars"], only="broken")) == 1


def test_the_shipped_registry_loads_and_every_file_is_listed():
    names = [p["name"] for p in P.predictors()]
    files = {f.stem for f in (ROOT / "tools" / "preqa").glob("[!_]*.py")} - {"labels"}
    assert files == set(names), (files, names)


def test_the_round_score_says_not_measured_for_a_missing_review(tmp_path, capsys):
    (tmp_path / "r9").mkdir()
    (tmp_path / "r8" / "demo-cams").mkdir(parents=True)
    (tmp_path / "r8" / "demo-cams" / "review.md").write_text("- render: 1 s wall, 393 frames, 30.0 s.\n"
                                                              "problem: Sam seen from behind; time: 2.80-6.06s\n")
    P.score([str(tmp_path / "r9"), str(tmp_path / "r8")])
    out = capsys.readouterr().out
    assert "r9: NOT MEASURED" in out and " 0.0 " not in out.split("r8")[0], out
    assert "r8: 2.0 reviewer faults per minute" in out and "NOT MEASURED: " in out.split("r8")[1], out


def test_labels_map_review_words_to_rules():
    assert L.classify("Sam seen from behind in the two-shot") == ("back of head", ["back_of_head"])
    assert L.classify("frame mostly empty grass")[1] == ["empty_frame"]
    assert L.classify("cat's tail is a straight vertical stick")[1] == []


def test_stale_xfail_flags_a_known_rule_test_whose_rule_finds_nothing(tmp_path, monkeypatch):
    import stale_xfail as S
    root = tmp_path
    (root / "tests" / "known").mkdir(parents=True)
    (root / "tests" / "known" / "f.yaml").write_text('"test_rules_g.py::test_a_frame_is_never_mostly_empty_ground[f]": RS-f-G4\n'
                                                     '"test_rules_g.py::test_no_head_or_major_prop_is_cut_by_the_frame_edge[f]": RS-f-G5\n')
    films = {"f": {"rule_verdicts": {"edits": {"cut": [{"rule": "empty_frame", "bad": [], "t0": 0},
                                                       {"rule": "edge_crop", "bad": ["head cut"], "t0": 1.0}]}}}}
    rows = S.run(P.PC(root=root, films=films, args=_args()))
    err = [r for r in rows if r["severity"] == "error"]
    assert len(err) == 1 and "mostly_empty_ground" in err[0]["what"], rows


def test_rule_agreement_counts_caught_faults_and_flagged_ok_frames():
    import rule_agreement as A
    lv = {"faults": [{"t0": 1, "t1": 2, "class": "back of head", "rules": ["back_of_head"], "text": "a",
                      "judged": [{"camera": "c", "flags": {"back_of_head": ["x"]}}]},
                     {"t0": 3, "t1": 4, "class": "drawing fault", "rules": [], "text": "b", "judged": [{"camera": "c", "flags": {}}]}],
          "ok": [{"camera": "c", "flags": {"back_of_head": ["y"]}}, {"camera": "c", "flags": {}}]}
    pc = P.PC(films={"f": {"label_verdicts": lv}})
    rows = A.run(pc)
    got = {k: pc.agreement["rules"]["back_of_head"][k] for k in ("faults", "caught", "ok", "ok_flagged")}
    assert got == {"faults": 1, "caught": 1, "ok": 2, "ok_flagged": 1}
    assert any("missing rule" in r["what"] and r["severity"] == "warn" for r in rows), rows
