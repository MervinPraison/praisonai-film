"""Round 14 P-B3 & R11:
- P-B3: tools/run.py stream pump never drops the first output line or a partial tail at EOF when stripping __PGID__.
- R11: bin/film_chromium.screenshot retries on TimeoutError, used by bin/film, bin/film_gate, bin/film_judge, bin/render.
"""
from __future__ import annotations

import importlib.machinery
import importlib.util
import io
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "bin"))
import run as R  # noqa: E402
import film_chromium  # noqa: E402


def _load_script(name: str, path: Path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


def test_pb3_stream_pump_keeps_first_line_across_split_chunks_and_eof():
    """P-B3: splitting __PGID__ across chunks (even 1 byte) or ending on a short __ prefix never loses output."""
    assert hasattr(R, "PgidStripper"), "tools/run.py must expose PgidStripper for streaming __PGID__ parsing"
    # Case 1: __PGID__ arrives split 1 byte at a time, followed by the first output line in the same chunk
    got_pgids = []
    st = R.PgidStripper(on_pgid=got_pgids.append)
    out = b"".join(st.feed(c) for c in [b"_", b"_PGID__ 4242\nFIRST_LINE\n", b"SECOND_LINE\n"]) + st.flush()
    assert got_pgids == [4242], got_pgids
    assert out == b"FIRST_LINE\nSECOND_LINE\n", out

    # Case 2: output starts with a real prefix of "__PGID__ " and hits EOF without newline — must be flushed, never dropped
    got_pgids2 = []
    st2 = R.PgidStripper(on_pgid=got_pgids2.append)
    out2 = st2.feed(b"__PGI") + st2.flush()
    assert got_pgids2 == [], got_pgids2
    assert out2 == b"__PGI", out2

    # Case 3: ssh warning before __PGID__ line — warning and command output both preserved, __PGID__ captured & stripped
    got_pgids3 = []
    st3 = R.PgidStripper(on_pgid=got_pgids3.append)
    out3 = st3.feed(b"Warning: Permanently added host\n__PGID__ 777\nA_LINE\nB_LINE\n") + st3.flush()
    assert got_pgids3 == [777], got_pgids3
    assert out3 == b"Warning: Permanently added host\nA_LINE\nB_LINE\n", out3


class _FakeTimeout(Exception):
    pass


def test_r11_screenshot_retries_on_transient_wait(monkeypatch):
    """R11: film_chromium.screenshot retries on a transient wait error, and bin/film.frame uses it."""
    assert hasattr(film_chromium, "screenshot"), "bin/film_chromium.py must define screenshot() retry helper"

    # Tiny valid 1x1 PNG bytes
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (2, 2), (10, 20, 30)).save(buf, format="PNG")
    png = buf.getvalue()

    calls = {"n": 0}

    class FakePage:
        def evaluate(self, *a, **k):
            return None

        def screenshot(self, **kw):
            calls["n"] += 1
            if calls["n"] == 1:
                raise _FakeTimeout("synthetic retry probe")
            return png

    pg = FakePage()
    fm = _load_script("film_cli_r11", ROOT / "bin" / "film")
    try:
        got = fm.frame(pg, "cut", 0.5)
    except _FakeTimeout:
        pytest.fail("bin/film.frame did not retry after transient screenshot error")
    assert got == png and calls["n"] == 2, (calls["n"], len(got))

    # Also verify non-timeout errors are not retried
    calls2 = {"n": 0}

    class BadPage:
        def screenshot(self, **kw):
            calls2["n"] += 1
            raise RuntimeError("boom")

    with pytest.raises(RuntimeError, match="boom"):
        film_chromium.screenshot(BadPage(), tries=3)
    assert calls2["n"] == 1
