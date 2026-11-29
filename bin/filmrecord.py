"""What each test ran, recorded for tools/impact.py (off unless FILM_IMPACT_RECORD names a folder).

Three inputs per test, gathered into the current "sink" (a test, a fixture's setup or a test module's import; the
pytest plugin in tests/conftest.py switches sinks):

    js     every src/ (and vendor/) function a page ran: Chromium's precise coverage (CDP Profiler, function level),
           taken from every open page whenever the sink changes, as (file, first line, last line)
    py     every bin/ and tools/ function Python ran (sys.monitoring PY_START, reported once per sink)
    files  every repo file opened (an audit hook): films, library, fixtures
    sub    the test started a subprocess (bin/film or bin/render run as a command: its inputs are not seen here)

Record with the cache off (FILM_CACHE=0): a value read from the cache runs none of the code that made it.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parents[1]
ACTIVE = bool(os.environ.get("FILM_IMPACT_RECORD"))
TOOL_ID = 4
_LIVE: dict = {}          # id(page) -> (page, cdp session)
_LINES: dict = {}         # rel -> [offset of each line start]
_REL: dict = {}
SINK: dict | None = None
_STARTED = False
SKIP_PARTS = ("out/", ".git/", "__pycache__/")


def new_sink() -> dict:
    return {"js": set(), "py": set(), "files": set(), "sub": False}


def rel(path) -> str | None:
    """The repo-relative path of a file or file:// URL inside the repo, else None."""
    if path in _REL:
        return _REL[path]
    r = None
    try:
        s = path if isinstance(path, str) else os.fsdecode(path)
        if s.startswith("file://"):
            s = unquote(urlparse(s).path)
        p = Path(s)
        if p.is_absolute():
            x = p.resolve().relative_to(ROOT).as_posix()
            r = None if x.startswith(SKIP_PARTS) else x
    except (ValueError, TypeError, OSError):
        r = None
    _REL[path] = r
    return r


def _line_of(rel_path: str, offset: int) -> int:
    """The 1-based line in the file of an offset into its <script> text ("\\n" + the file + "\\n//# sourceURL=...")."""
    if rel_path not in _LINES:
        text = (ROOT / rel_path).read_text().replace("</script", "<\\/script")
        starts = [0]
        for i, ch in enumerate(text):
            if ch == "\n":
                starts.append(i + 1)
        _LINES[rel_path] = starts
    import bisect
    starts = _LINES[rel_path]
    return max(1, min(len(starts), bisect.bisect_right(starts, max(0, offset - 1))))


def page_open(pg):
    if not ACTIVE:
        return
    try:
        cdp = pg.context.new_cdp_session(pg)
        cdp.send("Profiler.enable")
        cdp.send("Profiler.startPreciseCoverage", {"callCount": False, "detailed": False})
    except Exception:                       # a closed browser, another engine: nothing recorded for this page
        return
    _LIVE[id(pg)] = (pg, cdp)


def _take(cdp):
    try:
        res = cdp.send("Profiler.takePreciseCoverage")
    except Exception:
        return
    if SINK is None:
        return
    for sc in res.get("result", []):
        r = rel(sc.get("url") or "")
        if not r or not (ROOT / r).is_file():
            continue
        for fn in sc.get("functions", []):
            rg = fn["ranges"][0]
            if rg.get("count", 0) > 0:
                SINK["js"].add((r, _line_of(r, rg["startOffset"]), _line_of(r, max(rg["startOffset"], rg["endOffset"] - 1))))


def page_close(pg):
    x = _LIVE.pop(id(pg), None)
    if x:
        _take(x[1])


def flush():
    for pg, cdp in list(_LIVE.values()):
        _take(cdp)


def switch(sink: dict | None) -> dict | None:
    """Everything run so far goes to the current sink; from now on to `sink`. -> the sink before."""
    global SINK
    if not ACTIVE:
        return None
    flush()
    old, SINK = SINK, sink
    try:
        sys.monitoring.restart_events()
    except Exception:
        pass
    return old


def _last_line(code) -> int:
    return max((ln for _, _, ln in code.co_lines() if ln), default=code.co_firstlineno)


def _on_start(code, offset):
    if SINK is not None:
        r = rel(code.co_filename)
        if r and r.startswith(("bin/", "tools/", "src/")) and not r.startswith("bin/filmrecord"):
            SINK["py"].add((r, code.co_firstlineno, _last_line(code)))
    return sys.monitoring.DISABLE


def _audit(event, args):
    if SINK is None:
        return
    if event == "open" and args and isinstance(args[0], (str, bytes)):
        r = rel(args[0])
        if r:
            SINK["files"].add(r)
    elif event == "subprocess.Popen":            # our own commands (bin/film, bin/render), not the browser's driver
        argv = args[1] if len(args) > 1 and isinstance(args[1], (list, tuple)) else [args[1] if len(args) > 1 else ""]
        if any(str(ROOT) in str(a) or "bin/" in str(a) for a in argv):
            SINK["sub"] = True


def start():
    """Turn recording on in this process (once)."""
    global _STARTED
    if not ACTIVE or _STARTED:
        return
    _STARTED = True
    sys.addaudithook(_audit)
    m = sys.monitoring
    m.use_tool_id(TOOL_ID, "filmrecord")
    m.register_callback(TOOL_ID, m.events.PY_START, _on_start)
    m.set_events(TOOL_ID, m.events.PY_START)


def as_json(sink: dict) -> dict:
    return {"js": sorted(sink["js"]), "py": sorted(sink["py"]), "files": sorted(sink["files"]), "sub": sink["sub"]}
