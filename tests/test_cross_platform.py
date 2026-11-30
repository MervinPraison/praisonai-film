"""Cross-platform (Windows/macOS/Linux) file-lock and CLI parity regression tests."""
from __future__ import annotations

import os
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bin"))
import filmcache  # noqa: E402


def test_filmcache_msvcrt_lock_path_handles_contention_and_unlock(tmp_path, monkeypatch):
    """Simulate Windows (no fcntl, msvcrt present) including transient lock contention."""
    monkeypatch.setenv("FILM_CACHE_DIR", str(tmp_path))
    monkeypatch.setenv("FILM_CACHE", "1")

    calls = []
    attempts = {"n": 0}

    def fake_locking(fd, mode, nbytes):
        calls.append((mode, nbytes))
        if mode == 2:  # LK_NBLCK
            attempts["n"] += 1
            if attempts["n"] == 1:
                raise OSError("busy")

    fake_msvcrt = SimpleNamespace(LK_NBLCK=2, LK_UNLCK=0, locking=fake_locking)
    monkeypatch.setattr(filmcache, "_fcntl", None)
    monkeypatch.setattr(filmcache, "_msvcrt", fake_msvcrt)

    with filmcache.locked("measure_paper", "abcd1234"):
        lock_file = filmcache._path("measure_paper", "abcd1234", ".lock")
        assert lock_file.is_file()
        assert lock_file.stat().st_size >= 1

    assert calls == [(2, 1), (2, 1), (0, 1)]


def test_filmcache_atomic_lockfile_fallback_blocks_and_releases(tmp_path, monkeypatch):
    """Simulate an OS with neither fcntl nor msvcrt; second contender waits until first releases."""
    monkeypatch.setenv("FILM_CACHE_DIR", str(tmp_path))
    monkeypatch.setenv("FILM_CACHE", "1")
    monkeypatch.setattr(filmcache, "_fcntl", None)
    monkeypatch.setattr(filmcache, "_msvcrt", None)

    order = []

    def holder():
        with filmcache.locked("measure_paper", "ef567890"):
            order.append("holder-in")
            time.sleep(0.15)
            order.append("holder-out")

    t = threading.Thread(target=holder)
    t.start()
    time.sleep(0.03)
    with filmcache.locked("measure_paper", "ef567890"):
        order.append("waiter-in")
    t.join()

    assert order == ["holder-in", "holder-out", "waiter-in"]
    assert not filmcache._path("measure_paper", "ef567890", ".lock").exists()


def test_filmcache_atomic_fallback_recovers_stale_lock(tmp_path, monkeypatch):
    monkeypatch.setenv("FILM_CACHE_DIR", str(tmp_path))
    monkeypatch.setenv("FILM_CACHE", "1")
    monkeypatch.setattr(filmcache, "_fcntl", None)
    monkeypatch.setattr(filmcache, "_msvcrt", None)

    lock_file = filmcache._path("measure_paper", "deadbeef", ".lock")
    lock_file.parent.mkdir(parents=True, exist_ok=True)
    lock_file.write_text("99999\n")
    stale_time = time.time() - 7200
    os.utime(lock_file, (stale_time, stale_time))

    with filmcache.locked("measure_paper", "deadbeef"):
        assert lock_file.is_file()
    assert not lock_file.exists()


def test_final_gate_runs_cleanly_without_fcntl(tmp_path, monkeypatch):
    """Regression test for Windows --final crash: gate G0-G3 + measure_paper with fcntl blocked."""
    monkeypatch.setenv("FILM_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setenv("FILM_CACHE", "1")
    monkeypatch.setattr(filmcache, "_fcntl", None)
    monkeypatch.setattr(filmcache, "_msvcrt", None)

    import runpy
    fm = runpy.run_path(str(ROOT / "bin" / "film"))["_Here"]()
    # Ensure the loaded film module uses our patched filmcache
    fm.cache._fcntl = None
    fm.cache._msvcrt = None

    film_yaml = tmp_path / "win_final.yaml"
    film_yaml.write_text(
        """title: Windows Final Check
card: false
set: garden
cast:
  mira: {from: mira, at: mark.A}
action:
  - {who: mira, do: wave, at: 0, dur: 1.0}
cameras:
  cam: {preset: medium, who: mira}
edits:
  cut: [[0, cam]]
""",
        encoding="utf-8",
    )
    try:
        report = fm.gate.run(fm, film_yaml, edit="cut", stamp=False, out=lambda *a: None)
        assert report["ok"], report
    finally:
        fm.close_browser()
