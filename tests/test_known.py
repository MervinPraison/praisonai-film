"""Known failures are data (tests/known/<film>.yaml, docs/gaps.md): the loader reads every file, and a listed test is a
strict xfail, so one that now passes fails the run (XPASS(strict)) until its line goes."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import conftest  # noqa: E402

CONF = '''import importlib.util, sys
spec = importlib.util.spec_from_file_location("film_conftest", {path!r})
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
pytest_collection_modifyitems = m.pytest_collection_modifyitems
'''


def _run(tmp_path, known: dict):
    (tmp_path / "known").mkdir()
    (tmp_path / "known" / "f.yaml").write_text("".join(f'"{k}": {v}\n' for k, v in known.items()))
    (tmp_path / "conftest.py").write_text(CONF.format(path=str(ROOT / "tests" / "conftest.py")))
    (tmp_path / "test_film.py").write_text("def test_passes():\n    pass\n\ndef test_fails():\n    assert 0\n")
    (tmp_path / "test_other.py").write_text("def test_passes():\n    pass\n")
    env = {**__import__("os").environ, "FILM_KNOWN_DIR": str(tmp_path / "known")}
    return subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "no:xdist", "-rxX", str(tmp_path)],
                          capture_output=True, text=True, env=env, cwd=tmp_path, timeout=120)


def test_a_listed_test_that_passes_fails_the_run_strict(tmp_path):
    r = _run(tmp_path, {"test_passes": "V9"})
    assert r.returncode != 0, r.stdout
    assert "XPASS(strict)" in r.stdout and "V9" in r.stdout, r.stdout


def test_a_listed_test_that_fails_is_an_xfail_and_another_file_needs_its_name(tmp_path):
    r = _run(tmp_path, {"test_fails": "V9", "test_other.py::test_passes": "V8"})
    assert "1 xfailed" in r.stdout and "XPASS(strict)" in r.stdout and "V8" in r.stdout, r.stdout


def test_every_known_file_loads_with_a_gap_per_id():
    known = conftest.load_known()
    assert len(known) >= 5            # every file read (32 at the split; down to 7 as films were fixed)
    films = {p.stem for p in (ROOT / "films").glob("*.yaml")} | {"_engine"}
    assert {p.stem for p in (ROOT / "tests" / "known").glob("*.yaml")} <= films
    assert all(gap for gap, _ in known.values())


def test_a_test_id_listed_in_two_files_is_an_error(tmp_path):
    (tmp_path / "a.yaml").write_text('"test_x": V1\n')
    (tmp_path / "b.yaml").write_text('"test_x": V2\n')
    with pytest.raises(pytest.UsageError, match="already listed"):
        conftest.load_known(tmp_path)
