"""Stream each test's result as it happens (bin/film test; docs/next-round.md "Tests in stages").

Loaded by tests/conftest.py. In the process that reports (the xdist controller, or pytest without -n) it prints, at once
and flushed, so a killed run still leaves them in its log:

    FAILED <nodeid> (<phase>): <one-line reason>      every failure or error, the moment its report arrives
    TIME <seconds> page=<0|1> <nodeid>                after each test (FILM_TEST_TIMES=1 only): setup+call+teardown
                                                      seconds, and whether it opened a browser page (tools/stagetest.py
                                                      learns which tests are fast from these lines)

Why (22 Nov 2026): a 60-minute -q run was killed at 73 % and printed no reasons; -rfE only prints at the end.
"""
from __future__ import annotations

import os

_PAGES = {"n": 0}
_SUM: dict = {}


def reason(report) -> str:
    """The failure's one line: the crash message (assert ...), else the longrepr's last non-empty line."""
    lr = report.longrepr
    msg = None
    crash = getattr(lr, "reprcrash", None)
    if crash is not None and getattr(crash, "message", None):
        msg = f"{crash.message} ({os.path.basename(str(crash.path))}:{crash.lineno})"
    if msg is None:
        if isinstance(lr, tuple) and len(lr) == 3:                 # a skip-style (path, line, message)
            msg = str(lr[2])
        else:
            lines = [ln for ln in str(lr or "").splitlines() if ln.strip()]
            msg = lines[-1] if lines else "no reason given"
    msg = " ".join(msg.split())
    return msg if len(msg) <= 400 else msg[:397] + "..."


def _count_pages():
    """Wrap playwright's new_page so each test can say whether it opened a page (no playwright: nothing to count)."""
    try:
        from playwright.sync_api import Browser, BrowserContext
    except Exception:                                              # noqa: BLE001
        return
    for cls in (Browser, BrowserContext):
        orig = cls.new_page
        if getattr(orig, "_film_counted", False):
            continue

        def new_page(self, *a, __orig=orig, **k):
            _PAGES["n"] += 1
            return __orig(self, *a, **k)

        new_page._film_counted = True
        cls.new_page = new_page


def _out(config, line: str):
    tr = config.pluginmanager.get_plugin("terminalreporter")
    if tr is None:
        os.write(1, (line + "\n").encode())
        return
    tr.ensure_newline()
    tr.write_line(line)
    try:
        tr._tw.flush()
    except Exception:                                              # noqa: BLE001
        pass


def pytest_configure(config):
    _count_pages()
    _SUM["config"] = config


def pytest_runtest_setup(item):
    item._film_pages0 = _PAGES["n"]


def pytest_runtest_makereport(item, call):
    # report.user_properties travel from an xdist worker to the controller; add the page count on teardown
    if call.when == "teardown":
        item.user_properties.append(("film_pages", _PAGES["n"] - getattr(item, "_film_pages0", _PAGES["n"])))


def pytest_runtest_logreport(report):
    config = _SUM.get("config")
    if config is None or hasattr(config, "workerinput"):          # an xdist worker: the controller prints
        return
    if report.failed:
        _out(config, f"FAILED {report.nodeid} ({report.when}): {reason(report)}")
    if os.environ.get("FILM_TEST_TIMES") != "1":
        return
    s = _SUM.setdefault(report.nodeid, 0.0) + float(report.duration or 0)
    _SUM[report.nodeid] = s
    if report.when == "teardown":
        pages = dict(report.user_properties).get("film_pages", 0)
        _out(config, f"TIME {_SUM.pop(report.nodeid):.2f} page={1 if pages else 0} {report.nodeid}")
