"""Round 15 robustness tests: conversation_v separation & bounds, roofed seat draw order,
preqa rule_verdicts & empty_frame camera hide consistency, action_seen 'keys' stem,
stagetest Stage 2 slowest-first + Stage 3 max_parallel concurrency, and film_chromium tries guard."""
from __future__ import annotations

import os
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tools" / "preqa"))
sys.path.insert(0, str(ROOT / "bin"))

from test_film import fm  # noqa: E402
import stagetest as ST  # noqa: E402
import film_chromium as FC  # noqa: E402


def test_r15_conversation_v_child_next_to_adult_never_overlaps(tmp_path):
    """(R15a) A child (leo) entering to stand beside an adult (ada) uses max(H, partner.H)
    so turning to speak never overlaps the taller adult's footprint (fixes all 7 bin/film new starters)."""
    out = tmp_path / "starter-garden.yaml"
    fm.cmd_new("starter", "garden", out)
    film = fm.Film(out)
    _, probs, _, _ = fm.check_film(film, measure=False)
    assert probs == [], probs


def test_r15_conversation_v_stays_inside_board_bounds(tmp_path):
    """(R15b) conversation_v never places a talk partner outside W.bounds (e.g. y < 0 when partner stands near y = 11)."""
    f = tmp_path / "edge_conv.yaml"
    f.write_text("""title: Edge conversation
set:
  ground: grass
  bounds: [0, 0, 200, 200]
cast:
  ben: {from: leo, at: [80, 11], facing: [80, 100]}
  ana: {from: ada, at: [40, 60], facing: ben}
action:
  - {who: ana, do: walk, to: [85, 5]}
  - {who: ben, do: say, text: "Hello!", to: ana, after: prev}
cameras:
  wide: {preset: master, yaw: 30}
edits:
  cut: {auto: true, seed: 1}
""")
    film = fm.Film(f)
    spec, probs, _, _ = fm.check_film(film, measure=False)
    assert probs == [], probs
    with fm.Page(fm.page_html("r15b", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        pos = p.pg.evaluate("() => { const W = window.__COMPILED.world; return W.pose('ana', W.duration - 0.1); }")
    assert pos["y"] >= 0 and not pos["offBoard"], pos


def test_r15_rule_verdicts_ignores_hidden_props():
    """(R15d) preqa rule_verdicts filters out props in cam.hide just like edge_crop.judge and test_rules_g."""
    import _core as P
    import film_gate as gate
    import rule_verdicts as RV
    ctx = gate.Ctx(fm, ROOT / "films" / "demo-cams.yaml", "cut")
    try:
        pc = P.PC(root=ROOT, film="demo-cams", ctx=ctx, fm=fm, data={})
        issues = RV.run(pc)
    finally:
        ctx.close()
    bad = [i for i in issues if i.get("rule") == "edge_crop" and any(k in i["what"] for k in ("bed2", "bench"))]
    assert bad == [], bad


def test_r15_empty_frame_judge_ignores_hidden_props(tmp_path):
    """(R15e) empty_frame.judge ignores props listed in cam.hide, matching empty_frame.at and test_rules_g."""
    f = tmp_path / "hide_empty.yaml"
    f.write_text("""title: Hide empty ground
set:
  ground: grass
  bounds: [0, 0, 400, 400]
  props:
    - {id: shed1, type: house, at: [200, 200]}
    - {id: shed2, type: house, at: [140, 200]}
    - {id: shed3, type: house, at: [260, 200]}
cast:
  mira: {from: mira, at: [20, 20], facing: [200, 200]}
action:
  - {who: mira, do: wait, dur: 4}
cameras:
  wide: {keys: [{t: 0, yaw: 45, pitch: 55, c: [200, 200, 10], e: 55}], hide: [shed1, shed2, shed3]}
  shown: {keys: [{t: 0, yaw: 45, pitch: 55, c: [200, 200, 10], e: 55}]}
edits:
  cut: {auto: true, seed: 1, pin: [{at: 0, camera: wide, dur: 4, exact: true}]}
""")
    film = fm.Film(f)
    spec, probs, _, _ = fm.check_film(film, measure=False)
    assert probs == [], probs
    with fm.Page(fm.page_html("r15e", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        res = p.pg.evaluate("""() => {
            const C = window.__COMPILED, W = C.world, R = PM.get('rule', 'empty_frame');
            const j = cam => R.judge({ W, cam, ts: [0.5, 2.0, 3.5], builtAt: PM.autoEdit.builtAt, s: { t0: 0, t1: 4, idiom: 'pin' } });
            return { hidden: j(C.cams.wide), shown: j(C.cams.shown), sh_hide: R.share(W, 2.0, PM.autoEdit.builtAt(2.0).filter(b => !['shed1','shed2','shed3'].includes(b.inst.id)), C.cams.wide.at(2.0)), sh_show: R.share(W, 2.0, PM.autoEdit.builtAt(2.0), C.cams.shown.at(2.0)) };
        }""")
    assert res["shown"] == [] and any("empty ground" in w for w in res["hidden"]), res


def test_r15_action_seen_matches_spoken_keys_action(tmp_path):
    """(R15f) action_seen preserves 'keys' (not stemmed to 'key') so a line mentioning keys checks the actor who ran keys."""
    f = tmp_path / "keys_ref.yaml"
    f.write_text("""title: Keys ref
set: park
cast:
  mira: {from: mira, at: [100, 150], facing: [100, 120]}
  sam: {from: sam, at: [10, 170], facing: [100, 150]}
action:
  - {id: k, who: sam, do: keys, track: {nod: [[0, 0], [.5, 1], [1, 0]]}, at: 1}
  - {id: line, who: mira, do: say, text: "Found the keys!", at: 2.2}
cameras:
  mira_only: {preset: closeup, who: mira, yaw: 35, pitch: 18}
edits:
  cut: {auto: true, seed: 1}
""")
    film = fm.Film(f)
    spec, probs, _, _ = fm.check_film(film, measure=False)
    assert probs == [], probs
    with fm.Page(fm.page_html("r15f", fm.plugin_files(film.plugins), film.library, spec, True)) as p:
        faults = p.pg.evaluate("""() => {
            const C = window.__COMPILED, W = C.world, c = window.__film.camAt('mira_only', 2.5);
            return PM.get('rule', 'action_seen').at(W, 2.5, PM.autoEdit.builtAt(2.5), ['mira'], c, 'speaker');
        }""")
    assert any("sam's keys out of frame" in w for w in faults), faults


def test_r15_stagetest_stage2_orders_slowest_film_first():
    """(R15g) Stage 2 plans films slowest-first from measured times so the heaviest film gets the fastest free host first."""
    ids = ["tests/t.py::test_a[alpha]", "tests/t.py::test_a[beta]", "tests/t.py::test_a[gamma]"]
    times = {
        "tests/t.py::test_a[alpha]": {"s": 10.0, "page": True},
        "tests/t.py::test_a[beta]": {"s": 400.0, "page": True},
        "tests/t.py::test_a[gamma]": {"s": 90.0, "page": True},
    }
    stage = {"id": 2, "name": "film", "select": "film", "host": "auto", "cpus": 2, "timeout": 1800,
             "wait": 300, "maxfail": 1, "stop_on_first": True, "pytest": ["-v"], "mac_only": []}
    jobs, _ = ST.plan(stage, ids, ["alpha", "beta", "gamma"], times, set())
    assert [j["film"] for j in jobs] == ["beta", "gamma", "alpha"], [j["film"] for j in jobs]


def test_r15_stagetest_run_jobs_respects_max_parallel(tmp_path):
    """(R15h) run_jobs bounds concurrent subprocesses when max_parallel is set so large stages never starve queued jobs."""
    active_lock = threading.Lock()
    state = {"cur": 0, "peak": 0}
    jobs = [{"name": f"j{i}"} for i in range(5)]

    def fake_argv(j):
        # track overlap by sleeping briefly inside a fast shell command
        return ["python3", "-c", "import time; print('run " + j["name"] + " on mac: pid 1', flush=True); time.sleep(0.15); print('TIME 0.1 page=0 t::" + j["name"] + "', flush=True)"]

    orig_popen = ST.subprocess.Popen

    class CountingPopen:
        def __init__(self, *a, **kw):
            with active_lock:
                state["cur"] += 1
                state["peak"] = max(state["peak"], state["cur"])
            self._p = orig_popen(*a, **kw)
            self.stdout = self._p.stdout

        def wait(self, *a, **kw):
            try:
                return self._p.wait(*a, **kw)
            finally:
                with active_lock:
                    state["cur"] -= 1

        def poll(self):
            return self._p.poll()

        def send_signal(self, sig):
            return self._p.send_signal(sig)

    ST.subprocess.Popen = CountingPopen
    try:
        res = ST.run_jobs(jobs, False, say=lambda m: None, argv_of=fake_argv, max_parallel=2)
    finally:
        ST.subprocess.Popen = orig_popen
    ok, why = ST.stage_ok(res)
    assert ok, why
    assert res["tests"] == 5 and state["peak"] <= 2, (res["tests"], state["peak"])


def test_r15_chromium_screenshot_clamps_non_positive_tries():
    """Defensive guard: screenshot(pg, tries=0) still attempts at least once instead of silently returning None."""
    calls = []

    class FakePg:
        def screenshot(self, **kw):
            calls.append(kw)
            return b"png"

    assert FC.screenshot(FakePg(), tries=0) == b"png"
    assert len(calls) == 1


def test_r15_walk_to_actor_clears_both_corner_radii():
    """(R15i) walkPlan to: actor uses full corner radii for both walker and target so turning at arrival never overlaps
    (fixes tests/films/everything.yaml ana/ben overlap at 8.1 s)."""
    film = fm.Film(ROOT / "tests" / "films" / "everything.yaml")
    _, probs, _, _ = fm.check_film(film, measure=False)
    assert probs == [], probs
