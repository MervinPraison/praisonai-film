"""tools/mutate.py's verdicts, on pytest output as the runner sees it (no browser)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("mutate_tool", ROOT / "tools" / "mutate.py")
mutate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mutate)

LONG = "test_chars_a_hemmed_in_wanderer_steps_aside_and_nobody_walks_through_anybody"


def _report(param, body):
    return [f"_ {LONG}[{param}] _", "", "tmp_path = PosixPath('/x')", *body, ""]


TIMEOUT = ["E           playwright._impl._errors.TimeoutError: Page.goto: Timeout 30000ms exceeded.",
           "E           Call log:", "E             - navigating to \"file:///x.html\", waiting until \"load\""]
OVERLAP = ["E       AssertionError: ['film.yaml:9: crowd3 and crowd8 overlap at 8.9 s']"]


def _out(reports, summary):
    return "\n".join(["F.F", "=" * 30 + " FAILURES " + "=" * 30, *sum(reports, []),
                      "=" * 20 + " short test summary info " + "=" * 20, *summary, "2 failed, 1 passed in 130.70s"])


def test_a_browser_timeout_is_void_even_when_the_summary_line_has_no_room_for_the_reason():
    """pytest cuts a summary line to the terminal's width; a long test id leaves no reason on it. The verdict reads each
    failed test's own report, so two Page.goto timeouts are VOID (H16 at 9d1d624 was recorded CAUGHT on them)."""
    out = _out([_report(3, TIMEOUT), _report(11, TIMEOUT)],
               [f"FAILED tests/test_film.py::{LONG}[3]", f"FAILED tests/test_film.py::{LONG}[11]"])
    verdict, why = mutate.judge(1, out)
    assert verdict == "VOID", (verdict, why)


def test_a_real_failure_next_to_a_timeout_is_caught_and_its_reason_is_kept():
    out = _out([_report(3, TIMEOUT), _report(11, OVERLAP)],
               [f"FAILED tests/test_film.py::{LONG}[3]", f"FAILED tests/test_film.py::{LONG}[11]"])
    verdict, why = mutate.judge(1, out)
    assert verdict == "CAUGHT", (verdict, why)
    assert why[0].endswith("[11]") and len(why) == 2 and "overlap" in why[1], why


def test_a_reason_on_the_summary_line_still_counts():
    out = _out([], [f"FAILED tests/test_film.py::test_x[1] - playwright._impl._errors.TimeoutError: Timeout 30000ms exceeded."])
    assert mutate.judge(1, out)[0] == "VOID"
    out = _out([], ["FAILED tests/test_film.py::test_x[1] - AssertionError: 0.7"])
    assert mutate.judge(1, out)[0] == "CAUGHT"
    assert mutate.judge(0, "3 passed in 1s")[0] == "MISSED"


def test_a_full_disk_is_void_not_caught():
    """H7 at 231268c was recorded CAUGHT on 'OSError: [Errno 28] No space left on device': the machine failed, not the rule."""
    enospc = ["E               OSError: [Errno 28] No space left on device: '/var/folders/x/T/tmpab.png'"]
    out = _out([["_ test_chars_old_films_draw_the_same _", *enospc]], ["FAILED tests/test_film.py::test_chars_old_films_draw_the_same"])
    assert mutate.judge(1, out)[0] == "VOID"


def test_changed_since_keeps_only_mutations_with_a_pattern_in_a_changed_file():
    picked = mutate.by_change(mutate.MUTATIONS, {"src/props/pond.js"})
    assert picked and all(any(f == "src/props/pond.js" for f, _, _ in m[2]) for m in picked)
    assert len(picked) == sum(1 for m in mutate.MUTATIONS if any(f == "src/props/pond.js" for f, _, _ in m[2]))
    assert mutate.by_change(mutate.MUTATIONS, {"docs/next-round.md", "tests/test_film.py"}) == []
    assert len(mutate.by_change(mutate.MUTATIONS, {"src/edit.js", "bin/film"})) < len(mutate.MUTATIONS)


def test_every_mutation_in_the_yaml_finds_its_pattern_exactly_once():
    """tools/mutations.yaml is data: an entry whose pattern moved (1b, 32f moved into src/checks) is SKIP, not a check."""
    bad = [(name, f) for name, _, reps, _ in mutate.load_mutations() for f, old, _ in reps
           if (ROOT / f).read_text().count(old) != 1]
    assert not bad, bad


def test_a_new_area_file_in_tools_mutations_is_picked_up(tmp_path):
    """tools/mutations/ is one file per area (lanes no longer conflict on one shared file): every *.yaml is loaded, as one list."""
    (tmp_path / "a.yaml").write_text("- name: A1 one\n  gaps: A1\n  k: x\n  edits:\n  - {file: src/edit.js, old: a, new: b}\n")
    (tmp_path / "zz-new.yaml").write_text("- name: Z9 new lane\n  gaps: Z9\n  k: y or z\n  edits:\n  - {file: bin/film, old: c, new: d}\n")
    (tmp_path / "notes.txt").write_text("- name: ignored\n")
    got = mutate.load_mutations(tmp_path)
    assert [m[0] for m in got] == ["A1 one", "Z9 new lane"]
    assert got[1] == ("Z9 new lane", "Z9", [("bin/film", "c", "d")], "y or z")
    assert len(mutate.MUTATIONS) == len(mutate.load_mutations()) > 250   # the real folder: every area file


def test_a_mutation_is_undone_without_git_and_a_left_edit_stops_the_run(tmp_path, monkeypatch):
    """(M12) a remote run's synced copy has no .git: the undo writes back the bytes saved before the edit, not `git
    checkout` (which failed silently there and left B4m's edit in place for B4n); a target that differs from the run's
    start is reported, so the next mutation never starts from a mutated file."""
    monkeypatch.setattr(mutate, "ROOT", tmp_path)                # not a git repo
    (tmp_path / "src").mkdir()
    f = tmp_path / "src" / "rule.js"
    orig = b"const a = 1;\r\nif (bad) why.push('x');\n\xe2\x80\x94 end\n"   # CRLF and UTF-8: restored byte for byte
    f.write_bytes(orig)
    m = ("Z1 test", "Z1", [("src/rule.js", "if (bad)", "if (false)")], "k")
    snap = mutate.snapshot([m])
    saved, problem = mutate.apply(m[2])
    assert problem is None and b"if (false)" in f.read_bytes()
    assert mutate.drifted(snap) == ["src/rule.js"]               # an edit left in place is seen
    assert mutate.restore(saved) == []
    assert f.read_bytes() == orig
    assert mutate.drifted(snap) == []
