"""bin/film test (tools/stagetest.py, tools/pytest_stream.py): the suite in stages, each failure's reason printed the
moment it happens, the first failing film stops the others, a stage that ran nothing is not a pass, a failing stage
stops the run (docs/next-round.md §5b "Tests in stages"). Fake commands and tiny pytest files; no browser."""
from __future__ import annotations

import os
import subprocess
import sys
import textwrap
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import stagetest as S  # noqa: E402

FILMS = ["demo-cams", "park-day", "street-corner"]


def _stage(**kw):
    base = {"id": 1, "name": "x", "select": "fast", "host": "mac", "cpus": 2, "timeout": 60, "wait": 0, "maxfail": 0,
            "stop_on_first": False, "fast_max_seconds": 5, "impact_max": 60, "pytest": ["-v"],
            "mac_only": ["test_pixels_match"]}
    return base | kw


IDS = ["tests/test_a.py::test_unit", "tests/test_a.py::test_slow_unit", "tests/test_a.py::test_opens_a_page",
       "tests/test_a.py::test_never_measured", "tests/test_a.py::test_changed",
       "tests/test_f.py::test_rule[demo-cams]", "tests/test_f.py::test_rule[park-day+far]",
       "tests/test_f.py::test_rule[starter-street_corner]", "tests/test_f.py::test_pixels_match[park-day]"]
TIMES = {"tests/test_a.py::test_unit": {"s": 0.2, "page": False},
         "tests/test_a.py::test_slow_unit": {"s": 40, "page": False},
         "tests/test_a.py::test_opens_a_page": {"s": 1.0, "page": True}}


def test_stage_1_takes_measured_fast_tests_without_a_page_and_the_changed_ones():
    jobs, _ = S.plan(_stage(), IDS, FILMS, TIMES, set(), impact_sel=["tests/test_a.py::test_changed",
                                                                       "tests/test_f.py::test_rule[demo-cams]"])
    assert [j["ids"] for j in jobs] == [["tests/test_a.py::test_changed", "tests/test_a.py::test_unit"]]


def test_stage_2_is_one_job_per_film_without_the_mac_only_pixel_tests():
    jobs, notes = S.plan(_stage(id=2, select="film"), IDS, FILMS, TIMES, set())
    got = {j["film"]: j["ids"] for j in jobs}
    assert got == {"demo-cams": ["tests/test_f.py::test_rule[demo-cams]"],
                   "park-day": ["tests/test_f.py::test_rule[park-day+far]"]}, got
    assert any("street-corner" in n for n in notes)          # starter-street_corner is not the film street-corner


def test_stage_3_runs_what_is_left_and_the_pixel_tests_on_the_mac():
    done = {"tests/test_a.py::test_unit", "tests/test_f.py::test_rule[demo-cams]", "tests/test_f.py::test_rule[park-day+far]"}
    jobs, _ = S.plan(_stage(id=3, select="rest", host="auto"), IDS, FILMS, TIMES, done)
    hosts = {j["name"].split("-s3-")[1]: j["host"] for j in jobs}
    assert hosts["mac-only"] == "mac" and hosts["a"] == "auto", hosts
    ran = sorted(i for j in jobs for i in j["ids"])
    assert ran == sorted(set(IDS) - done)


def test_a_job_command_streams_times_and_stops_at_the_first_failure():
    cmd = S.pytest_cmd({"cpus": 2, "maxfail": 1, "pytest": ["-v"], "ids": ["tests/x.py::t[a b]"]})
    assert "FILM_TEST_TIMES=1" in cmd and "PYTHONUNBUFFERED=1" in cmd and " -n 2 -x " in cmd and "'tests/x.py::t[a b]'" in cmd


def _fake(script):
    return lambda job: ["bash", "-c", script[job["name"]]]


def test_the_first_failing_film_stops_the_others_and_prints_its_reason():
    jobs = [{"name": "a"}, {"name": "b"}]
    script = {"a": "echo 'run a on dgxspark: pid 1'; sleep 0.3; echo 'FAILED tests/f.py::t[a] (call): assert 1 == 2'; exit 1",
              "b": "echo 'run b on mac: pid 2'; for i in $(seq 60); do echo tick; sleep 0.5; done"}
    said = []
    t0 = time.time()
    res = S.run_jobs(jobs, True, say=said.append, argv_of=_fake(script))
    assert time.time() - t0 < 15, "the other film was not stopped"
    assert res["killed"] == ["b"] and res["first"] == "a", res
    assert any("assert 1 == 2" in s for s in said), said
    ok, _ = S.stage_ok(res)
    assert not ok


def test_a_job_that_ran_no_test_is_not_a_pass():
    res = S.run_jobs([{"name": "a"}], False, say=lambda m: None,
                     argv_of=_fake({"a": "echo 'run a on mac: pid 1'; echo 'no tests ran'; exit 0"}))
    ok, why = S.stage_ok(res)
    assert not ok and "NOT VERIFIED" in why[0], why


def test_a_refused_job_fails_the_stage():
    res = S.run_jobs([{"name": "a"}], False, say=lambda m: None,
                     argv_of=_fake({"a": "echo 'REFUSED: mac is busy'; exit 3"}))
    ok, why = S.stage_ok(res)
    assert not ok and "refused" in why[0], why


def test_a_failing_stage_stops_the_run(monkeypatch, tmp_path):
    stages = tmp_path / "stages.yaml"
    stages.write_text("defaults: {timeout: 60, wait: 0, cpus: 1, maxfail: 0, stop_on_first: false, fast_max_seconds: 5,"
                      " impact_max: 60, pytest: [-v]}\nstages:\n"
                      "  - {id: 1, name: one, select: rest, host: mac}\n  - {id: 2, name: two, select: rest, host: mac}\n")
    monkeypatch.setattr(S, "STAGES", stages)
    monkeypatch.setattr(S, "collect", lambda *a: ["tests/test_a.py::test_x"])
    monkeypatch.setattr(S, "learn", lambda *a, **k: 0)
    ran = []

    def fake_run(jobs, stop, say=print, argv_of=None, **kw):
        ran.append(jobs[0]["name"])
        return {"tests": 1, "failures": {"t": "t (call): boom"}, "hosts": {"mac": 1}, "killed": [], "first": "x",
                "jobs": {jobs[0]["name"]: {"rc": 1, "tests": 1, "failed": 1, "tail": [], "lines": []}}}

    monkeypatch.setattr(S, "run_jobs", fake_run)
    assert S.main(["--since", "HEAD"]) == 1
    assert len(ran) == 1 and "-s1-" in ran[0], ran


def test_learn_keeps_the_newest_time_and_a_page_once_seen(tmp_path):
    f = tmp_path / "t.json"
    S.learn(["TIME 1.50 page=1 tests/a.py::t", "TIME 0.20 page=0 tests/a.py::u", "TIME 0.1 page=0 tests/a.py::v[a b]"], f)
    S.learn(["TIME 0.30 page=0 tests/a.py::t"], f)
    import json
    got = json.loads(f.read_text())
    assert got["tests/a.py::t"] == {"s": 0.3, "page": True} and got["tests/a.py::u"]["page"] is False
    assert "tests/a.py::v[a b]" in got                       # an id with a space in its param


def _pytest_in(tmp_path, body, extra=()):
    (tmp_path / "test_x.py").write_text(textwrap.dedent(body))
    env = {**os.environ, "PYTHONPATH": str(ROOT / "tools"), "FILM_TEST_TIMES": "1", "PYTHONUNBUFFERED": "1"}
    return subprocess.Popen([sys.executable, "-m", "pytest", "-p", "pytest_stream", "-p", "no:cacheprovider", "-v",
                             "-rfE", "--tb=line", *extra, "test_x.py"], cwd=tmp_path, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True)


def test_a_failure_s_reason_is_printed_at_once_even_when_the_run_is_then_killed(tmp_path):
    p = _pytest_in(tmp_path, """
        import time
        def test_a():
            assert 1 == 2, "the bubble has no tail"
        def test_b():
            time.sleep(60)
    """)
    got, t0 = [], time.time()
    for ln in p.stdout:                       # test_b sleeps 60 s: the reason must come before it ends
        got.append(ln)
        if ln.startswith("FAILED ") or time.time() - t0 > 40:
            break
    took = time.time() - t0
    p.kill()
    p.wait()
    out = "".join(got)
    assert "FAILED test_x.py::test_a (call): AssertionError: the bubble has no tail" in out, out
    assert took < 40, took


def test_each_test_s_time_and_page_use_are_streamed(tmp_path):
    p = _pytest_in(tmp_path, """
        def test_unit():
            pass
        def test_page():
            from playwright.sync_api import Browser
            try:
                Browser.new_page(object())
            except Exception:
                pass
    """)
    out = p.communicate(timeout=60)[0]
    lines = {ln.split()[-1]: ln for ln in out.splitlines() if ln.startswith("TIME ")}
    assert "page=0" in lines["test_x.py::test_unit"] and "page=1" in lines["test_x.py::test_page"], out


def test_a_light_stage_runs_its_jobs_without_a_cpu_reservation():
    """22 Nov: a 62 s stage 1 queued about 3 min behind heavy jobs for cpus; a stage marked light passes --light."""
    import stagetest as ST
    job = {"name": "x", "host": "auto", "cpus": 2, "wait": 300, "timeout": 300, "ids": ["tests/t.py::a"], "maxfail": 0, "light": True, "pytest": ["-v"]}
    assert "--light" in ST.run_argv(job)
    assert "--light" not in ST.run_argv({**job, "light": False})


def test_a_page_that_did_not_load_is_infra_and_stops_no_other_film():
    """docs/gaps.md P-B4: park-day's page timeout on a loaded host is the machine, not a verdict; it must not kill the
    other films' jobs (stop_on_first) and must be reported as INFRA, distinct from a test failure."""
    jobs = [{"name": "a"}, {"name": "b"}]
    script = {"a": "echo 'run a on massedcomputemain: pid 1'; sleep 0.3; echo 'FAILED tests/f.py::t[park-day] (setup): "
                   "PageLoadTimeout: the film page did not load in 120 s (FILM_PAGE_TIMEOUT_MS; INFRA, not a test failure)'; exit 1",
              "b": "echo 'run b on mac: pid 2'; sleep 2; echo 'TIME 0.1 page=1 tests/f.py::t[demo-cams]'; exit 0"}
    said = []
    res = S.run_jobs(jobs, True, say=said.append, argv_of=_fake(script))
    assert res["killed"] == [] and res["first"] is None, res
    assert res["jobs"]["b"]["rc"] == 0 and res["jobs"]["b"]["tests"] == 1
    assert not res["failures"] and list(res["infra"]) == ["tests/f.py::t[park-day]"], res
    assert any(s.startswith("[a] INFRA") for s in said), said
    ok, why = S.stage_ok(res)
    assert not ok and any("INFRA" in w for w in why), why


def test_a_real_failure_after_infra_still_stops_the_others():
    jobs = [{"name": "a"}, {"name": "b"}]
    script = {"a": "echo 'FAILED tests/f.py::t[x] (call): Page.goto: Timeout 120000ms exceeded.'; "
                   "echo 'FAILED tests/f.py::t[y] (call): assert 1 == 2'; exit 1",
              "b": "for i in $(seq 60); do echo tick; sleep 0.5; done"}
    t0 = time.time()
    res = S.run_jobs(jobs, True, say=lambda m: None, argv_of=_fake(script))
    assert time.time() - t0 < 15 and res["killed"] == ["b"], res
    assert list(res["failures"]) == ["tests/f.py::t[y]"] and list(res["infra"]) == ["tests/f.py::t[x]"], res


def test_a_stage_s_always_list_runs_however_slow_the_test():
    """22 Nov: stage 1 took only fast tests, so no film was compiled there and a broken staging passed it."""
    import stagetest as ST
    stage = {"id": 1, "select": "fast", "host": "auto", "cpus": 2, "timeout": 300, "wait": 300, "maxfail": 0, "pytest": ["-v"],
             "fast_max_seconds": 5, "impact_max": 60, "mac_only": [], "always": ["tests/test_compile.py::*"]}
    ids = ["tests/test_a.py::fast", "tests/test_compile.py::test_every_film_compiles[x]"]
    times = {"tests/test_a.py::fast": {"s": 0.1, "page": False}, "tests/test_compile.py::test_every_film_compiles[x]": {"s": 40, "page": True}}
    jobs, _ = ST.plan(stage, ids, [], times, set())
    assert "tests/test_compile.py::test_every_film_compiles[x]" in jobs[0]["ids"], jobs
