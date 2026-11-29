"""Shared test plumbing.

The film cache (bin/filmcache.py): every test and every xdist worker reads and writes the same folder (out/film-cache,
or FILM_CACHE_DIR), so a frame or measurement made once is reused by later tests and later runs; FILM_CACHE=0 turns it
off. The `film_cache` fixture gives a test its own empty cache folder.

Recording what each test ran (tools/impact.py): FILM_IMPACT_RECORD=DIR (with FILM_CACHE=0) writes one JSON line per
test to DIR/rec-<worker>-<pid>.jsonl; `python3 tools/impact.py --merge DIR` makes the record impact selects from.
"""
from __future__ import annotations

import faulthandler
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bin"))
import filmcache  # noqa: E402
import filmrecord  # noqa: E402

sys.path.insert(0, str(ROOT / "tools"))
# each failure's reason printed the moment it happens, and each test's time + page use (bin/film test, tools/stagetest.py)
from pytest_stream import (pytest_runtest_logreport, pytest_runtest_makereport,  # noqa: E402,F401
                           pytest_runtest_setup)
from pytest_stream import pytest_configure as _stream_configure  # noqa: E402

_FIXTURE_SINKS: dict = {}
_MODULE_SINKS: dict = {}
_OUT = {}


@pytest.fixture
def film_cache(tmp_path, monkeypatch):
    """An empty cache folder of this test's own, switched on; -> filmcache (STATS reset)."""
    monkeypatch.setenv("FILM_CACHE_DIR", str(tmp_path / "film-cache"))
    monkeypatch.setenv("FILM_CACHE", "1")
    monkeypatch.delenv("FILM_CACHE_VERIFY", raising=False)
    for k in filmcache.STATS:
        filmcache.STATS[k] = 0
    return filmcache


def pytest_configure(config):
    _stream_configure(config)
    if filmrecord.ACTIVE:
        if filmcache.enabled():
            raise pytest.UsageError("FILM_IMPACT_RECORD needs FILM_CACHE=0: a cached value runs none of the code that made it")
        filmrecord.start()
        d = Path(os.environ["FILM_IMPACT_RECORD"])
        d.mkdir(parents=True, exist_ok=True)
        wid = os.environ.get("PYTEST_XDIST_WORKER", "main")
        _OUT["fh"] = (d / f"rec-{wid}-{os.getpid()}.jsonl").open("a")


def _merge(into: dict, s: dict | None):
    if s:
        into["js"] |= s["js"]
        into["py"] |= s["py"]
        into["files"] |= s["files"]
        into["sub"] = into["sub"] or s["sub"]


@pytest.hookimpl(hookwrapper=True)
def pytest_pycollect_makemodule(module_path, parent):
    """A test module's import (its top level reads fixtures, loads bin/film): counted for each of its tests."""
    if not filmrecord.ACTIVE:
        yield
        return
    sink = filmrecord.new_sink()
    old = filmrecord.switch(sink)
    out = yield
    mod = out.get_result()
    if mod is not None:
        try:                                      # import now, inside this sink (pytest would import it lazily)
            mod.obj
        except Exception:
            pass
    filmrecord.switch(old)
    _MODULE_SINKS[Path(module_path).resolve().relative_to(ROOT).as_posix()] = sink


@pytest.hookimpl(hookwrapper=True)
def pytest_fixture_setup(fixturedef, request):
    if not filmrecord.ACTIVE:
        yield
        return
    sink = filmrecord.new_sink()
    old = filmrecord.switch(sink)
    yield
    filmrecord.switch(old)
    _FIXTURE_SINKS[id(fixturedef)] = sink


TEST_TIMEOUT = float(os.environ.get("FILM_TEST_TIMEOUT", "10800"))   # seconds; the slowest test took 73 min cold on the Spark, over 90 under load


@pytest.hookimpl(hookwrapper=True, tryfirst=True)
def pytest_runtest_protocol(item, nextitem):
    """A watchdog: a test still running after FILM_TEST_TIMEOUT seconds (0: none) prints every thread's stack and ends
    its worker, which xdist reports as a crash of that test and replaces; a hung page never stalls the run for hours."""
    if TEST_TIMEOUT > 0:
        if "log" not in _OUT:                 # pytest captures stderr, so the stacks go to a file: out/test-timeouts.log
            (ROOT / "out").mkdir(exist_ok=True)
            _OUT["log"] = (ROOT / "out" / "test-timeouts.log").open("a")
        _OUT["log"].write(f"start {item.nodeid} (pid {os.getpid()}, timeout {TEST_TIMEOUT:g} s)\n")
        _OUT["log"].flush()
        faulthandler.dump_traceback_later(TEST_TIMEOUT, exit=True, file=_OUT["log"])
    try:
        yield from _record(item)
    finally:
        if TEST_TIMEOUT > 0:
            faulthandler.cancel_dump_traceback_later()


def _record(item):
    if not filmrecord.ACTIVE:
        yield
        return
    sink = filmrecord.new_sink()
    old = filmrecord.switch(sink)
    yield
    filmrecord.switch(old)
    whole = filmrecord.new_sink()
    _merge(whole, sink)
    _merge(whole, _MODULE_SINKS.get(item.nodeid.split("::")[0]))
    for name in item.fixturenames:                 # a module fixture set up once (the 'every' film) counts for each test using it
        defs = item._fixtureinfo.name2fixturedefs.get(name) or ()
        for fd in defs:
            _merge(whole, _FIXTURE_SINKS.get(id(fd)))
    _OUT["fh"].write(json.dumps({"test": item.nodeid, **filmrecord.as_json(whole)}) + "\n")
    _OUT["fh"].flush()


def shared_browser():
    """bin/film's one Chromium per process (R4-10). A test's own sync_playwright started in an xdist worker where
    bin/film's is already open fails with "Sync API inside the asyncio loop" (docs/gaps.md R4-10b)."""
    pytest.importorskip("playwright.sync_api")
    import importlib.machinery
    import importlib.util
    loader = importlib.machinery.SourceFileLoader("film_cli_shared", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_cli_shared", loader)
    film = importlib.util.module_from_spec(spec)
    loader.exec_module(film)
    return film._browser()


# Known failures, each with its gap (docs/gaps.md): one YAML file per film in tests/known/<film>.yaml (and
# tests/known/_engine.yaml for those of no one film), test id -> gap id. A bare id is a test in tests/test_film.py; one in
# another file is written FILE.py::test_id. Strict, so a fix shows up as XPASS and the entry must go.
KNOWN_DIR = Path(os.environ.get("FILM_KNOWN_DIR") or ROOT / "tests" / "known")


def load_known(folder: Path = None) -> dict:
    """{(file name, test id): (gap, yaml file)} from every tests/known/*.yaml; a test id listed twice is an error."""
    import yaml
    out: dict = {}
    for f in sorted(Path(folder or KNOWN_DIR).glob("*.yaml")):
        for k, gap in (yaml.safe_load(f.read_text()) or {}).items():
            fname, _, tid = k.rpartition("::")
            key = (fname or "test_film.py", tid)
            if key in out:
                raise pytest.UsageError(f"{f.name}: {k} is already listed in {out[key][1]}")
            if not gap:
                raise pytest.UsageError(f"{f.name}: {k} has no gap id")
            out[key] = (str(gap), f.name)
    return out


KNOWN_FAILURES = {tid: gap for (_, tid), (gap, _) in load_known().items()}   # the old name, for tools that read it


def pytest_collection_modifyitems(config, items):
    known = load_known()
    for item in items:
        hit = known.get((item.path.name, item.name))
        if hit:
            item.add_marker(pytest.mark.xfail(strict=True, reason=f"known failure, docs/gaps.md {hit[0]} (tests/known/{hit[1]})"))
