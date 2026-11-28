"""The speed tools: the shared frame and measurement cache (bin/filmcache.py), test impact (tools/impact.py) and the
recorder it reads (bin/filmrecord.py). Behaviour, not source text."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "films"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


impact = _load("impact_tool", ROOT / "tools" / "impact.py")


# ---------- the cache (a real page) ----------
@pytest.fixture(scope="module")
def fm():
    pytest.importorskip("playwright.sync_api")
    import importlib.machinery
    loader = importlib.machinery.SourceFileLoader("film_cli_speed", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_cli_speed", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    yield mod
    mod.close_browser()


@pytest.fixture(scope="module")
def base_page(fm, tmp_path_factory):
    f = tmp_path_factory.mktemp("base") / "film.yaml"
    f.write_text((FIX / "base.yaml").read_text())
    film = fm.Film(f)
    spec, probs, ex, _ = fm.check_film(film, measure=False)
    assert probs == [], probs
    html = fm.page_html("speed", fm.plugin_files(film.plugins), film.library, spec, True)
    return film, spec, html, next(iter(ex))


def _fresh(fm, pg, clip, t):
    pg.evaluate("([n, t]) => window.__seek(n, t)", [clip, t])
    return pg.screenshot()


def test_the_cache_gives_the_same_pixels_and_a_changed_page_misses(fm, base_page, film_cache, monkeypatch):
    monkeypatch.setenv("FILM_EDIT_CACHE", "0")  # count frame-cache operations in isolation
    film, spec, html, clip = base_page
    with fm.Page(html) as p:
        a = fm.frame(p.pg, clip, 2.0)
        assert film_cache.STATS == {"hit": 0, "miss": 1, "put": 1}
        b = fm.frame(p.pg, clip, 2.0)
        assert film_cache.STATS["hit"] == 1
        c = _fresh(fm, p.pg, clip, 2.0)
        later = fm.frame(p.pg, clip, 3.0)                       # another time is another frame
    assert a == b == c
    assert later != a and film_cache.STATS["miss"] == 2
    # the same film with one src/ file changed (a comment): a new built page, so nothing is read from the old one
    changed = html.replace("PM.boot(window.__SPEC);", "PM.boot(window.__SPEC); /* changed */")
    assert changed != html
    with fm.Page(changed) as p:
        d = fm.frame(p.pg, clip, 2.0)
    assert film_cache.STATS["miss"] == 3 and film_cache.STATS["hit"] == 1
    assert d == a                                               # the comment draws nothing: the same picture, measured again


STATE_JS = """() => [document.body.style.background, (document.getElementById('pm-over') || {style: {}}).style.visibility, window.__SOLO]"""


def test_measurements_from_the_cache_equal_fresh_ones_and_leave_the_page_alike(fm, base_page, film_cache, monkeypatch):
    monkeypatch.setenv("FILM_EDIT_CACHE", "0")  # opening a page has its own edit-cache counters
    _, _, html, clip = base_page
    with fm.Page(html) as p:                                    # a fresh page: measured
        m1 = fm.measure_frame(p.pg, clip, 2.0)
        st1, shot1 = p.pg.evaluate(STATE_JS), p.pg.screenshot()
        s1 = fm.paper_share(p.pg, clip, 2.5)
        raw = fm._measure_frame(p.pg, clip, 2.0)
    with fm.Page(html) as p:                                    # another fresh page of the same film: read from the cache
        m2 = fm.measure_frame(p.pg, clip, 2.0)
        st2, shot2 = p.pg.evaluate(STATE_JS), p.pg.screenshot()
        s2 = fm.paper_share(p.pg, clip, 2.5)
    assert film_cache.STATS["hit"] == 2
    assert m1 == m2 == raw and m1, m1
    assert s1 == s2
    assert st1 == st2 and shot1 == shot2, (st1, st2)            # the page is left as measuring it leaves it
    monkeypatch.setenv("FILM_CACHE_VERIFY", "1")                # every hit recomputed and compared: still equal
    with fm.Page(html) as p:
        assert fm.measure_frame(p.pg, clip, 2.0) == m1


def test_the_measured_edit_is_shared_across_processes_and_a_code_change_misses(fm, film_cache, tmp_path, monkeypatch):
    f = tmp_path / "film.yaml"
    f.write_text((FIX / "base.yaml").read_text())
    fm._MEASURED.clear()
    s1, p1, ex1, _ = fm.check_film(fm.Film(f))
    assert p1 == []
    n = film_cache.STATS["miss"]
    fm._MEASURED.clear()                                        # a new process: only the disk cache is left
    s2, p2, ex2, _ = fm.check_film(fm.Film(f))
    assert film_cache.STATS["hit"] >= 1 and film_cache.STATS["miss"] == n
    assert s2.get("edits") == s1.get("edits") and ex2 == ex1
    # the measuring code changed (bin/film edited): its key changes, so the edit is measured again
    other = tmp_path / "film-edited"
    other.write_text((ROOT / "bin" / "film").read_text() + "\n# edited\n")
    monkeypatch.setattr(film_cache, "CODE_FILES", [other, *film_cache.CODE_FILES[1:]])
    fm._MEASURED.clear()
    s3, _, ex3, _ = fm.check_film(fm.Film(f))
    assert film_cache.STATS["miss"] > n and ex3 == ex1


# ---------- the recorder ----------
def test_the_recorder_sees_which_js_functions_a_page_ran(fm, tmp_path, monkeypatch):
    import filmrecord
    js = tmp_path / "lib.js"
    js.write_text("function used(){ return 1; }\nfunction unused(){ return 2; }\nwindow.x = used();\n")
    monkeypatch.setattr(filmrecord, "ROOT", tmp_path)
    monkeypatch.setattr(filmrecord, "ACTIVE", True)
    monkeypatch.setattr(filmrecord, "_REL", {})
    monkeypatch.setattr(filmrecord, "_LINES", {})
    sink = filmrecord.new_sink()
    old = filmrecord.switch(sink)
    try:
        html = fm.page_html("rec", [js], {}, None, False)
        with fm.Page(html, (200, 200)) as p:
            assert p.pg.evaluate("() => window.x") == 1
    finally:
        filmrecord.switch(old)
    lines = {(a, b) for f, a, b in sink["js"] if f == "lib.js"}
    assert (1, 1) in lines, sink["js"]                          # used() ran
    assert (2, 2) not in lines, sink["js"]                      # unused() did not
    assert any(a == 1 and b >= 3 for a, b in lines)             # the file's top level (loading it)


# ---------- impact (a seeded record) ----------
def _rec():
    """Two tests that load src/x.js: A runs f (lines 10-20), B runs g (30-40); C opens films/park-day.yaml; D runs
    bin/film's measure (5-9) and starts a subprocess; E is the smoke test."""
    units = [["src/x.js", 1, 100], ["src/x.js", 10, 20], ["src/x.js", 30, 40], ["bin/film", 1, 50], ["bin/film", 5, 9]]
    T = lambda u, f=(), sub=False: {"u": list(u), "f": list(f), "sub": sub}
    tests = {"tests/test_film.py::test_a": T([0, 1]), "tests/test_film.py::test_b": T([0, 2]),
             "tests/test_film.py::test_c[park-day]": T([], ["films/park-day.yaml", "library/sets/garden.yaml"]),
             "tests/test_film.py::test_d": T([3, 4], sub=True), impact.SMOKE[0]: T([0])}
    return {"files": {"src/x.js": "S", "bin/film": "B"}, "units": units, "tests": tests}


def test_impact_picks_the_tests_that_ran_the_changed_function():
    rec = _rec()
    sel, _ = impact.select(rec, {"src/x.js": [(35, 36)]}, {"src/x.js": "S"})
    assert sel == sorted(["tests/test_film.py::test_b", "tests/test_film.py::test_d", impact.SMOKE[0]])   # D: a subprocess
    sel, _ = impact.select(rec, {"src/x.js": [(12, 12)]}, {"src/x.js": "S"})
    assert "tests/test_film.py::test_a" in sel and "tests/test_film.py::test_b" not in sel
    sel, _ = impact.select(rec, {"src/x.js": [(3, 3)]}, {"src/x.js": "S"})                  # top level: whoever loaded it
    assert {"tests/test_film.py::test_a", "tests/test_film.py::test_b"} <= set(sel)
    sel, _ = impact.select(rec, {"src/x.js": [(20.5, 20.5)]}, {"src/x.js": "S"})            # a line added after f's end
    assert "tests/test_film.py::test_a" in sel                                              # (the top level holds it)


def test_impact_falls_back_safely():
    rec = _rec()
    sel, _ = impact.select(rec, {"src/x.js": [(35, 36)]}, {"src/x.js": "changed since"})   # the file is not the recorded one
    assert {"tests/test_film.py::test_a", "tests/test_film.py::test_b"} <= set(sel)
    assert impact.select(rec, {"src/new.js": []}, {"src/new.js": None})[0] is impact.FULL   # unknown: everything
    assert impact.select(rec, {"pytest.ini": [(1, 1)]}, {})[0] is impact.FULL
    sel, _ = impact.select(rec, {"films/park-day.yaml": [(4, 4)]}, {})
    assert "tests/test_film.py::test_c[park-day]" in sel and "tests/test_film.py::test_a" not in sel
    sel, _ = impact.select(rec, {"docs/next-round.md": [(1, 1)]}, {})
    assert sel == []
    sel, _ = impact.select(rec, {"tests/test_cast.py": [(1, 1)]}, {})
    assert sel == ["tests/test_cast.py"]


def test_impact_skips_a_python_def_no_test_ran():
    rec = _rec()
    rec["tests"]["tests/test_film.py::test_d"]["sub"] = False
    text = "\n".join(["x = 1"] * 4 + ["def measure():", "    a = 1", "    def inner():", "        return 2", "    return a"] + ["y = 2"] * 41)
    sel, _ = impact.select(rec, {"bin/film": [(8, 8)]}, {"bin/film": "B"}, lambda f: text)  # inside inner(), never called
    assert sel == []
    sel2, _ = impact.select(rec, {"bin/film": [(6, 6)]}, {"bin/film": "B"}, lambda f: text)
    assert sel2 == ["tests/test_film.py::test_d"]


def test_hunks_reads_the_old_side_of_a_git_diff():
    diff = ("diff --git a/src/x.js b/src/x.js\n--- a/src/x.js\n+++ b/src/x.js\n@@ -12 +12 @@\n-a\n+b\n"
            "@@ -20,0 +21,2 @@\n+c\n+d\n@@ -30,3 +32,0 @@\n-e\n-f\n-g\n"
            "diff --git a/src/n.js b/src/n.js\nnew file mode 100644\n--- /dev/null\n+++ b/src/n.js\n@@ -0,0 +1 @@\n+x\n")
    assert impact.hunks(diff) == {"src/x.js": [(12, 12), (20.5, 20.5), (30, 32)], "src/n.js": []}


# ---------- the measured cut is computed once per host (docs/gaps.md FIN1) ----------
_MEASURE_ONCE = r'''
import importlib.machinery, importlib.util, sys, time
from pathlib import Path
root, film_yaml, count = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
sys.path.insert(0, str(root / "bin"))
ld = importlib.machinery.SourceFileLoader("film_measure_once", str(root / "bin" / "film"))
spec = importlib.util.spec_from_loader("film_measure_once", ld); fm = importlib.util.module_from_spec(spec); ld.exec_module(fm)
def slow(film, spec, size, rounds=10):        # the measured cut, minutes long on a real film: a counted, slow stand-in
    with count.open("a") as fh:
        fh.write("x")
    time.sleep(2.5)
    film.paper_px = {("cut", "2.40"): .1}
    film.face_px = {}
    spec["edits"] = {"cut": {"auto": True, "exclude": {"2.40": ["cam_a"]}}}
fm._measure_paper = slow
film = fm.Film(Path(film_yaml))
sp = film.expand()
fm.measure_paper(film, sp, (1920, 1080))
print(sp["edits"]["cut"]["exclude"]["2.40"][0], film.paper_px[("cut", "2.40")])
'''


def test_two_processes_measuring_the_same_cut_compute_it_once(film_cache, tmp_path):
    """FIN1: park-day's stage-2 job timed out (923 s of 900) because both of its pytest-xdist workers asked for the
    measured cut at once, missed the shared cache, and each computed it (~740 s). The second must wait for the first
    and read its stored result: two processes started together, one computation, both get the same edits."""
    import subprocess
    import sys
    script = tmp_path / "measure_once.py"
    script.write_text(_MEASURE_ONCE)
    count = tmp_path / "count"
    count.write_text("")
    film = ROOT / "films" / "demo-cams.yaml"
    procs = [subprocess.Popen([sys.executable, str(script), str(ROOT), str(film), str(count)],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(2)]
    outs = [p.communicate(timeout=120) for p in procs]
    for p, (o, e) in zip(procs, outs):
        assert p.returncode == 0, e[-2000:]
        assert o.split() == ["cam_a", "0.1"], o
    assert count.read_text() == "x", f"the measured cut was computed {len(count.read_text())} times for one key"


def test_the_measured_cut_measures_an_unchanged_shot_once_and_cuts_the_same(fm, monkeypatch):
    """(FIN1) The measured cut renders the edit again after turning a camera down; a shot measured clean in an earlier
    round, with the same camera, times and neighbouring cameras, draws the same frames and is not measured again
    (park-day: 3 rounds of 230-280 s on massedcomputemain, every shot measured each round). The page is a stand-in that
    cuts five shots, then, with camera c turned down, cuts c2 in its place: shots b and d (neighbours of the change) are
    measured again, a and e are not. Same turned-down cameras, measured paper and faces as with FILM_MEASURE_MEMO=0."""
    def rows(excl):
        cams = ["a", "b", "c2" if "c" in excl.get("6.00", []) else "c", "d", "e"]
        return {"cut": [{"t0": 3.0 * k, "t1": 3.0 * k + 3, "camera": c, "idiom": "establish" if k == 0 else "speaker",
                         "subject": "ana", "alternates": []} for k, c in enumerate(cams)]}

    class FakePage:
        def __init__(self, html, size=None, keep=None):
            self.excl = json.loads(html)

        def __enter__(self):
            fp = self
            self.pg = type("Pg", (), {"evaluate": lambda _s, js, *a: rows(fp.excl)})()
            return self

        def __exit__(self, *a):
            return False

    measured = []

    def faults(pg, clip, t, subject=(), faces_only=False):
        cam = next(r["camera"] for r in rows(pg_excl[0])["cut"] if r["t0"] <= t <= r["t1"])
        measured.append((cam, t))
        return ["c's frame shows a fault"] if cam == "c" else []

    pg_excl = [{}]
    monkeypatch.setattr(fm, "Page", FakePage)
    monkeypatch.setattr(fm, "page_html", lambda title, files, lib, spec, boot: (pg_excl.__setitem__(0, dict(spec["edits"]["cut"].get("exclude") or {})), json.dumps(pg_excl[0]))[1])
    monkeypatch.setattr(fm, "plugin_files", lambda plugins: [])
    monkeypatch.setattr(fm, "picture_faults", faults)
    monkeypatch.setattr(fm, "paper_share", lambda pg, clip, t: .1)
    got = {}
    for memo in ("0", "1"):
        monkeypatch.setenv("FILM_MEASURE_MEMO", memo)
        measured.clear()
        film = type("F", (), {"name": "f", "plugins": [], "library": {}})()
        spec = {"edits": {"cut": {"auto": True}}}
        fm._measure_paper(film, spec, (1920, 1080))
        got[memo] = (spec["edits"], sorted(film.paper_px.items()), sorted(film.face_px.items()), dict(fm.MEASURE_STATS),
                     sorted({c for c, _ in measured}), [c for c, _ in measured])
    off, on = got["0"], got["1"]
    assert off[3]["rounds"] == 2 and off[0]["cut"]["exclude"] == {"6.00": ["c"]}, off
    assert on[:3] == off[:3], (on, off)
    assert off[3]["reused"] == 0 and on[3]["reused"] == 2, (on[3], off[3])            # a and e, round 2
    assert on[5].count("a") + on[5].count("e") < off[5].count("a") + off[5].count("e"), (on[5], off[5])
    assert on[5].count("b") == off[5].count("b") and on[5].count("d") == off[5].count("d"), (on[5], off[5])
