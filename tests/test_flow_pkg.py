"""praisonai_motion.flow (the DAG runner behind bin/film flow) and praisonai_motion.preflight (bin/film preflight):
fake shell commands and hooks, no browser, no host. docs/next-round.md "How a round runs"."""
from __future__ import annotations

import os
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from praisonai_motion.flow import Flow, LocalExecutor, RunPyExecutor  # noqa: E402
from praisonai_motion.preflight import Preflight, table  # noqa: E402


def _flow(tmp_path, nodes, items=None, **kw):
    return Flow.load({"items": items or {}, "nodes": nodes, **kw}, root=tmp_path)


def test_independent_nodes_start_at_once(tmp_path):
    # three 1 s sleeps with no needs: together about 1 s, not 3 (they ran in parallel)
    fl = _flow(tmp_path, [{"id": f"n{i}", "cmd": f"sleep 1; date +%s.%N > s{i}"} for i in range(3)])
    t0 = time.monotonic()
    s = fl.run(executor=LocalExecutor(tmp_path), say=lambda *a: None)
    assert s.ok and time.monotonic() - t0 < 2.5, s.lines()


def test_per_item_fan_out_and_needs_of_the_same_item(tmp_path):
    fl = _flow(tmp_path, [{"id": "a", "per": "films", "cmd": "echo {film} > a-{film}"},
                          {"id": "b", "per": "films", "needs": ["a"], "cmd": "cat a-{film} > b-{item}"},
                          {"id": "all", "needs": ["b"], "cmd": "cat b-* > all"}],
               items={"films": ["x", "y"]})
    ts = {t.id: t.needs for t in fl.tasks()}
    assert ts["b[x]"] == ["a[x]"] and ts["all"] == ["b[x]", "b[y]"], ts
    s = fl.run(executor=LocalExecutor(tmp_path), say=lambda *a: None)
    assert s.ok and (tmp_path / "all").read_text().split() == ["x", "y"]


def test_a_failure_skips_only_its_dependants(tmp_path):
    fl = _flow(tmp_path, [{"id": "a", "per": "films", "cmd": "test {film} != bad"},
                          {"id": "b", "per": "films", "needs": ["a"], "cmd": "touch b-{film}"},
                          {"id": "c", "needs": ["b"], "cmd": "touch c"},
                          {"id": "free", "cmd": "touch free"}],
               items={"films": ["good", "bad"]})
    s = fl.run(executor=LocalExecutor(tmp_path), say=lambda *a: None)
    st = {t: r.state for t, r in s.results.items()}
    assert st == {"a[good]": "ok", "a[bad]": "failed", "b[good]": "ok", "b[bad]": "skipped", "c": "skipped",
                  "free": "ok"}, st
    assert (tmp_path / "b-good").exists() and not (tmp_path / "b-bad").exists() and (tmp_path / "free").exists()
    assert "needs a[bad]" in s.results["b[bad]"].why and not s.ok


def test_after_waits_for_an_end_whatever_its_state(tmp_path):
    fl = _flow(tmp_path, [{"id": "a", "cmd": "sleep 1; touch a-ended; exit 1"}, {"id": "z", "after": ["a"], "cmd": "test -e a-ended"}])
    s = fl.run(executor=LocalExecutor(tmp_path), say=lambda *a: None)
    assert s.results["z"].state == "ok" and s.results["a"].state == "failed"


def test_resume_skips_a_node_whose_outputs_are_newer_than_its_inputs(tmp_path):
    (tmp_path / "in.txt").write_text("1")
    nodes = [{"id": "make", "cmd": "cat in.txt >> out.txt", "inputs": ["in.txt"], "outputs": ["out.txt"]}]
    _flow(tmp_path, nodes).run(executor=LocalExecutor(tmp_path), say=lambda *a: None)
    s = _flow(tmp_path, nodes).run(executor=LocalExecutor(tmp_path), resume=True, say=lambda *a: None)
    assert s.results["make"].state == "fresh" and (tmp_path / "out.txt").read_text() == "1"
    os.utime(tmp_path / "in.txt", (time.time() + 5, time.time() + 5))       # the input changed after the output
    s = _flow(tmp_path, nodes).run(executor=LocalExecutor(tmp_path), resume=True, say=lambda *a: None)
    assert s.results["make"].state == "ok" and (tmp_path / "out.txt").read_text() == "11"


def test_a_new_node_is_yaml_only_and_dry_run_runs_nothing(tmp_path):
    f = tmp_path / "f.yaml"
    f.write_text(textwrap.dedent("""\
        items: {films: {glob: "films/*.yaml"}}
        nodes:
          - {id: one, per: films, cmd: "touch one-{film}"}
          - {id: added, needs: [one], cmd: "ls one-* | wc -l > added"}
        """))
    (tmp_path / "films").mkdir()
    for n in ("p", "q"):
        (tmp_path / "films" / f"{n}.yaml").write_text("x: 1")
    lines = []
    Flow.load(f, root=tmp_path).run(dry_run=True, say=lines.append)
    assert not list(tmp_path.glob("one-*")) and any("added" in l and "one[p], one[q]" in l for l in lines), lines
    r = subprocess.run([sys.executable, "-m", "praisonai_motion.flow", str(f), "--root", str(tmp_path)],
                       cwd=ROOT, capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(ROOT)})
    assert r.returncode == 0 and (tmp_path / "added").read_text().strip() == "2", r.stdout + r.stderr


def test_a_bad_need_or_a_cycle_is_refused(tmp_path):
    import pytest
    with pytest.raises(ValueError, match="needs 'nope'"):
        _flow(tmp_path, [{"id": "a", "cmd": "true", "needs": ["nope"]}])
    s = _flow(tmp_path, [{"id": "a", "cmd": "true", "needs": ["b"]}, {"id": "b", "cmd": "true", "needs": ["a"]}]).run(
        executor=LocalExecutor(tmp_path), say=lambda *a: None)
    assert {r.state for r in s.results.values()} == {"skipped"}


def test_the_guarded_executor_passes_host_cpus_wait_and_timeout(tmp_path):
    fl = _flow(tmp_path, [{"id": "a", "per": "films", "cmd": "echo {film}", "host": "auto", "cpus": 0, "wait": 60,
                           "timeout": 300}], items={"films": ["x"]})
    t = fl.tasks()[0]
    argv = RunPyExecutor(tmp_path, run_py="tools/run.py").argv(t)
    i = argv.index("--")
    head = argv[:i]
    assert head[head.index("--host") + 1] == "auto" and "--light" in head and head[head.index("--wait") + 1] == "60"
    assert head[head.index("--timeout") + 1] == "300" and argv[i + 1:] == ["echo x"]


# ---------- preflight ----------
HOOKS = '''
def warn_each(ctx):
    return [dict(severity="warn", what=f"looked at {ctx.item or 'all'}")]
def lines_are_errors(o, ctx):
    return [dict(severity="error", what=l) for l in o.output.split() if l.startswith("bad")]
def area(i):
    return "lane-" + i["step"]
'''


def _pf(tmp_path, steps, **kw):
    (tmp_path / "hooks.py").write_text(HOOKS)
    d = {"items": {"films": ["a", "b"]}, "hooks": "hooks.py", "areas": "area", "executor": {"kind": "local"},
         "register": "out/issues.yaml", "steps": steps, **kw}
    (tmp_path / "pf.yaml").write_text(yaml.safe_dump(d))
    return Preflight.load(tmp_path / "pf.yaml", root=tmp_path)


def test_preflight_runs_hooks_and_commands_into_one_register(tmp_path):
    pf = _pf(tmp_path, [{"id": "cheap", "tier": 0, "hook": "warn_each"},
                        {"id": "compile", "tier": 1, "per": "films", "run": "test {film} = a || (echo bad-{film}; exit 1)",
                         "parse": "lines_are_errors"},
                        {"id": "gate", "tier": 2, "per": "films", "needs": ["compile"], "run": "echo fine"}])
    rep = pf.run(say=lambda *a: None)
    got = sorted((i["severity"], i["step"], i["item"], i["what"]) for i in rep["issues"])
    assert ("error", "compile", "b", "bad-b") in got and ("warn", "cheap", None, "looked at all") in got, got
    assert rep["steps"]["gate[a]"]["state"] == "ok" and rep["steps"]["gate[b]"]["state"] == "skipped"
    assert rep["failed"] and all(i["area"] == "lane-" + i["step"] for i in rep["issues"])
    reg = yaml.safe_load((tmp_path / "out" / "issues.yaml").read_text())
    assert reg["counts"]["error"] == 1 and reg["issues"][0]["severity"] == "error"
    assert any("bad-b" in l and "lane-compi" in l for l in table(rep))


def test_a_failing_command_without_a_parser_is_one_error(tmp_path):
    rep = _pf(tmp_path, [{"id": "x", "run": "echo boom; exit 3"}]).run(say=lambda *a: None)
    assert [(i["severity"], i["what"]) for i in rep["issues"]] == [("error", "exit 3: boom")]


def test_fast_stops_after_the_first_tier_with_an_error(tmp_path):
    pf = _pf(tmp_path, [{"id": "t0", "tier": 0, "run": "exit 1"}, {"id": "t1", "tier": 1, "run": "touch ran"}])
    rep = pf.run(fast=True, say=lambda *a: None)
    assert not (tmp_path / "ran").exists() and rep["stopped_at_tier"] == 0
    assert any(i["step"] == "t1" and "not run" in i["what"] for i in rep["issues"])
    rep = pf.run(fast=False, say=lambda *a: None)
    assert (tmp_path / "ran").exists()


def test_a_new_preflight_step_is_one_yaml_entry(tmp_path):
    steps = [{"id": "cheap", "hook": "warn_each"}]
    assert {i["step"] for i in _pf(tmp_path, steps).run(say=lambda *a: None)["issues"]} == {"cheap"}
    steps.append({"id": "brand_new", "tier": 5, "per": "films", "hook": "warn_each"})
    rep = _pf(tmp_path, steps).run(say=lambda *a: None)
    assert sorted(i["what"] for i in rep["issues"] if i["step"] == "brand_new") == ["looked at a", "looked at b"]


def test_preflight_cli_exits_non_zero_on_errors(tmp_path):
    _pf(tmp_path, [{"id": "x", "run": "exit 1"}])
    r = subprocess.run([sys.executable, "-m", "praisonai_motion.preflight", str(tmp_path / "pf.yaml"), "--root", str(tmp_path)],
                       cwd=ROOT, capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(ROOT)})
    assert r.returncode == 1 and "1 error" in r.stdout, r.stdout + r.stderr


# ---------- the film steps (tools/preflight_hooks.py) ----------
def _hooks():
    import importlib.util
    spec = importlib.util.spec_from_file_location("pf_hooks", ROOT / "tools" / "preflight_hooks.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class _Ctx:
    def __init__(self, root, item=None, **opts):
        from praisonai_motion.preflight import Step
        self.root, self.item, self.items, self.step = Path(root), item, {}, Step(id="t", options=opts)


def test_known_ids_finds_a_test_that_no_longer_exists(tmp_path):
    (tmp_path / "tests" / "known").mkdir(parents=True)
    (tmp_path / "films").mkdir()
    (tmp_path / "films" / "park.yaml").write_text("x: 1")
    (tmp_path / "tests" / "test_film.py").write_text("def test_here(film):\n    pass\n")
    (tmp_path / "tests" / "known" / "park.yaml").write_text(yaml.safe_dump(
        {"test_here[park]": "G1", "test_gone[park]": "G2", "test_here[nofilm]": "G3", "test_x.py::test_y": "G4"}))
    got = {(i["severity"], i["what"].split(": ")[1]) for i in _hooks().known_ids(_Ctx(tmp_path))}
    assert got == {("error", "test_gone[park]"), ("warn", "test_here[nofilm]"), ("error", "test_x.py::test_y")}, got


def test_mutations_flags_an_id_used_twice_and_a_name_without_an_id(tmp_path):
    (tmp_path / "tools" / "mutations").mkdir(parents=True)
    (tmp_path / "tools" / "mutate.py").write_text("print('2 mutations, 0 patterns not found exactly once')")
    (tmp_path / "tools" / "mutations" / "a.yaml").write_text(yaml.safe_dump([{"name": "Q1 one"}, {"name": "HANDa valid alpha id"}, {"name": "no id here"}]))
    (tmp_path / "tools" / "mutations" / "b.yaml").write_text(yaml.safe_dump([{"name": "Q1 again"}]))
    issues = _hooks().mutations(_Ctx(tmp_path))
    got = {i["rule"] for i in issues}
    assert got == {"mutation_id_twice", "mutation_no_id"}, got
    assert not any("HANDa" in i["what"] for i in issues), issues


def test_ref_freshness_judges_a_page_reference_by_what_the_page_loads(tmp_path):
    """tests/reference.json holds frames of one built page (scenes/miras-letter): a commit to a drawing file the page
    does not load leaves it fresh; a commit to a script it loads makes it stale (it was flagged 134 commits old while
    its five frames were byte-identical: none of the commits touched what the page loads)."""
    g = lambda *a: subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True)
    g("init", "-q"); g("config", "user.email", "t@t"); g("config", "user.name", "t")
    (tmp_path / "src").mkdir(); (tmp_path / "scenes" / "s").mkdir(parents=True); (tmp_path / "tests").mkdir()
    (tmp_path / "src" / "used.js").write_text("1"); (tmp_path / "src" / "other.js").write_text("1")
    (tmp_path / "scenes" / "s" / "s.html").write_text('<script src="../../src/used.js"></script>')
    (tmp_path / "tests" / "ref.json").write_text("{}")
    g("add", "-A"); g("commit", "-qm", "ref")
    ctx = _Ctx(tmp_path, refs=["tests/ref.json"], pages={"tests/ref.json": "scenes/s/s.html"})
    (tmp_path / "src" / "other.js").write_text("2"); g("commit", "-qam", "other")
    assert [i["severity"] for i in _hooks().ref_freshness(ctx)] == ["info"]
    (tmp_path / "src" / "used.js").write_text("2"); g("commit", "-qam", "used")
    (i,) = _hooks().ref_freshness(ctx)
    assert i["severity"] == "warn" and "1 commit" in i["what"], i


def test_film_parsers_read_check_and_least_bad_output():
    from praisonai_motion.flow import Outcome
    h = _hooks()
    o = Outcome(1, "run pf-x on dgxspark: pid 1, timeout 9s, log l\nfilms/x.yaml: camera 'zz' unknown\n1 problem\nrun pf-x: failed (rc 1) after 3s")
    assert [i["what"] for i in h.parse_check(o, None)] == ["films/x.yaml: camera 'zz' unknown"]
    o = Outcome(0, '{"root": "r", "film": "x", "shots": 9, "least_bad": 2, "cite_empty_ground": 0, "rows": [["cut", 1.5, "nothing passed"], ["cut", 4.0, "nothing passed"]]}')
    (i,) = h.parse_least_bad(o, None)
    assert i["severity"] == "warn" and i["measured"] == 2 and "cut@1.5" in i["what"]


def test_every_preflight_step_has_an_owner_area():
    d = yaml.safe_load((ROOT / "tools" / "preflight.yaml").read_text())
    lanes = yaml.safe_load((ROOT / "tools" / "preqa" / "_lanes.yaml").read_text())
    assert {s["id"] for s in d["steps"]} <= set(lanes["by_step"]), "add the step to tools/preqa/_lanes.yaml by_step"
    Preflight.load(ROOT / "tools" / "preflight.yaml", root=ROOT)           # every hook and parser resolves
    Flow.load(ROOT / "tools" / "flows" / "round.yaml", root=ROOT).tasks()   # the round's needs resolve


# ---------- a parent is never silent while its children queue or work (22 Nov: 10 min of silence was flagged) ----------
FAKE_RUNNER = '''import sys, time
cmd = sys.argv[sys.argv.index("--") + 1]
print("waiting: fakehost has 0.0 cpus free", flush=True)
time.sleep(0.6)
print("run x on fakehost: pid 1, timeout 9s", flush=True)
time.sleep(0.8)
print("child says " + cmd, flush=True)
print("run x: done (rc 0) after 1s", flush=True)
'''


def test_the_guarded_executor_says_queued_started_and_beats_while_children_work(tmp_path):
    (tmp_path / "fake_run.py").write_text(FAKE_RUNNER)
    fl = _flow(tmp_path, [{"id": "a", "per": "films", "cmd": "work {film}"}], items={"films": ["x", "y"]})
    said = []
    s = fl.run(executor=RunPyExecutor(tmp_path, run_py="fake_run.py"), say=said.append, heartbeat=0.3)
    assert s.ok, s.lines()
    text = "\n".join(said)
    assert "queue a[x]: fakehost has 0.0 cpus free" in text and "run   a[y] on fakehost (queued" in text, text
    beats = [l for l in said if l.startswith("alive ")]
    assert beats and any("queued (fakehost" in l for l in beats) and any("running on fakehost" in l for l in beats), said
    q = s.results["a[x]"].data["queued_s"]
    assert 0.5 <= q < 1.4 and s.results["a[x]"].host == "fakehost" and "child says work x" in s.results["a[x]"].output


def test_preflight_reports_how_long_children_queued(tmp_path):
    (tmp_path / "fake_run.py").write_text(FAKE_RUNNER)
    pf = _pf(tmp_path, [{"id": "c", "per": "films", "run": "work {film}"}],
             executor={"kind": "runpy", "run_py": "fake_run.py"})
    rep = pf.run(say=lambda *a: None)
    assert 1.0 <= rep["queue"]["sum_s"] < 3 and rep["queue"]["longest"] in ("c[a]", "c[b]"), rep["queue"]
    assert rep["steps"]["c[a]"]["queued_s"] >= 0.5
    assert any(l.startswith("queued for a host:") for l in table(rep))


def test_a_broken_parser_is_an_error_issue_not_a_lost_step(tmp_path):
    (tmp_path / "hooks.py").write_text(HOOKS + "\ndef broken(o, ctx):\n    return {}.items()[0]\n")
    d = {"items": {}, "hooks": "hooks.py", "executor": {"kind": "local"}, "register": "out/i.yaml",
         "steps": [{"id": "g", "run": "echo hi", "parse": "broken"}]}
    rep = Preflight.load(d, root=tmp_path).run(say=lambda *a: None)
    assert [(i["severity"], i["step"]) for i in rep["issues"]] == [("error", "g")] and "parser of step g failed" in rep["issues"][0]["what"]


def test_gate_parser_reads_warnings_as_a_list():
    from praisonai_motion.flow import Outcome
    rep = '{"ok": false, "stopped": "G3", "tiers": [{"tier": "G1", "problems": {}, "warnings": ["[no_clean_camera] shot 2.4 s"]}, {"tier": "G3", "problems": {"brow_mood": ["frown at 4 s"]}, "warnings": []}]}'
    got = {(i["severity"], i["rule"]) for i in _hooks().parse_gate(Outcome(1, rep), None)}
    assert got == {("warn", "G1:no_clean_camera"), ("error", "G3:brow_mood")}, got


# ---------- P2 (22 Nov, pfix): preflight in 300 s ----------
def test_preflight_skips_a_step_whose_inputs_did_not_change(tmp_path):
    """P2: a pass re-ran every film's compile, gate and preqa though nothing they read had changed. A step that names
    its inputs is skipped when their hash is the last pass's, its output parsed again; a changed input runs it."""
    (tmp_path / "films").mkdir()
    for f in ("a", "b"):
        (tmp_path / "films" / f"{f}.yaml").write_text(f"name: {f}\n")
    (tmp_path / "eng.yaml").write_text("engine: [src/*.js]\n")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "x.js").write_text("1")
    steps = [{"id": "compile", "per": "films", "run": "echo ran >> runs-{film}.txt; echo bad-{film}",
              "parse": "lines_are_errors", "inputs": ["films/{film}.yaml"], "inputs_from": {"yaml": "eng.yaml", "key": "engine"}}]
    runs = lambda f: len((tmp_path / f"runs-{f}.txt").read_text().split()) if (tmp_path / f"runs-{f}.txt").exists() else 0
    rep = _pf(tmp_path, steps).run(say=lambda *a: None)
    assert (runs("a"), runs("b")) == (1, 1)
    rep = _pf(tmp_path, steps).run(say=lambda *a: None)
    assert (runs("a"), runs("b")) == (1, 1), "unchanged inputs ran again"
    assert rep["steps"]["compile[a]"].get("cached") and any(i["what"] == "bad-a" for i in rep["issues"]), rep
    (tmp_path / "films" / "b.yaml").write_text("name: b2\n")
    _pf(tmp_path, steps).run(say=lambda *a: None)
    assert (runs("a"), runs("b")) == (1, 2), "a changed film did not run again"
    (tmp_path / "src" / "x.js").write_text("2")
    _pf(tmp_path, steps).run(say=lambda *a: None)
    assert (runs("a"), runs("b")) == (2, 3), "a changed engine file did not run every film again"
    (tmp_path / "src" / "x.js").write_text("3")
    _pf(tmp_path, steps).run(say=lambda *a: None, resume=False)
    assert (runs("a"), runs("b")) == (3, 4), "resume=False skipped"
    _pf(tmp_path, steps).run(say=lambda *a: None)
    assert (runs("a"), runs("b")) == (3, 4), "a resume=False pass did not store its results for the next pass"


def test_a_failed_step_is_not_kept_for_resume(tmp_path):
    (tmp_path / "in.txt").write_text("x")
    steps = [{"id": "c", "run": "echo ran >> runs.txt; exit 3", "inputs": ["in.txt"]}]
    for _ in range(2):
        _pf(tmp_path, steps).run(say=lambda *a: None)
    assert len((tmp_path / "runs.txt").read_text().split()) == 2


def test_the_guarded_executor_passes_priority_and_the_warm_host(tmp_path):
    """P2: preflight's jobs ask for priority; a film's gate asks for the host its compile ran on (warm cache)."""
    fl = _flow(tmp_path, [{"id": "compile", "per": "films", "cmd": "c {film}", "host": "auto"},
                          {"id": "gate", "per": "films", "cmd": "g {film}", "host": "auto", "needs": ["compile"],
                           "affinity": ["compile"]}], items={"films": ["x", "y"]})
    ex = RunPyExecutor(tmp_path, run_py="tools/run.py", priority=10, prefer_wait=90)
    ex.hosts["compile[x]"] = "dgxspark"
    ts = {t.id: t for t in fl.tasks()}
    a = ex.argv(ts["gate[x]"])
    assert a[a.index("--priority") + 1] == "10" and a[a.index("--prefer") + 1] == "dgxspark", a
    assert a[a.index("--prefer-wait") + 1] == "90"
    assert "--prefer" not in ex.argv(ts["gate[y]"]) and "--prefer" not in ex.argv(ts["compile[x]"])


def test_the_film_preflight_gives_its_film_steps_inputs_priority_and_affinity():
    pf = Preflight.load(ROOT / "tools" / "preflight.yaml", root=ROOT)
    by = {s.id: s for s in pf.steps}
    assert float(pf.executor_spec.get("priority", 0)) > 0
    for sid in ("compile", "gate", "least_bad", "preqa"):
        assert by[sid].inputs and "films/{film}.yaml" in by[sid].inputs and "src/**/*" in by[sid].inputs, sid
    assert by["gate"].options.get("affinity") == ["compile"]


# ---------- ops (22 Nov): preflight's cold critical path ----------
PREFER_RUNNER = '''import sys, time
a = sys.argv
cmd = a[a.index("--") + 1]
film = cmd.split()[-1]
pref = a[a.index("--prefer") + 1] if "--prefer" in a else "none"
print(f"run x on host-{film}: pid 1", flush=True)
time.sleep(0.9 if film == "b" else 0.2)
print(f"bad:prefer={pref}", flush=True)
'''


def test_preflight_sends_a_step_to_its_last_host_and_starts_the_slowest_item_first(tmp_path):
    """ops: compile[demo-life] measured its cut cold on massedcomputemain for 244 s while its cache was warm on
    dgxspark (4 s there), and the slowest film started last. A step with affinity on itself asks for the host it ran
    on last time (out/.../last.json), and per-film steps start the slowest film of the last pass first."""
    (tmp_path / "fake_run.py").write_text(PREFER_RUNNER)
    steps = [{"id": "compile", "per": "films", "run": "work {film}", "affinity": ["compile"], "prefer_wait": 30,
              "parse": "lines_are_errors"}]
    ex = {"kind": "runpy", "run_py": "fake_run.py"}
    said = []
    rep = _pf(tmp_path, steps, executor=ex).run(say=said.append)
    assert {i["what"] for i in rep["issues"]} == {"bad:prefer=none"}, rep["issues"]
    starts = [l.split()[1].rstrip(":") for l in said if l.startswith("start ")]
    assert starts == ["compile[a]", "compile[b]"], starts            # nothing measured yet: file order
    said.clear()
    rep = _pf(tmp_path, steps, executor=ex).run(say=said.append)
    whats = {i["item"]: i["what"] for i in rep["issues"]}
    assert whats == {"a": "bad:prefer=host-a", "b": "bad:prefer=host-b"}, rep["issues"]
    starts = [l.split()[1].rstrip(":") for l in said if l.startswith("start ")]
    assert starts == ["compile[b]", "compile[a]"], starts            # b took longest last time


def test_the_film_compile_prefers_its_last_host():
    pf = Preflight.load(ROOT / "tools" / "preflight.yaml", root=ROOT)
    by = {s.id: s for s in pf.steps}
    assert by["compile"].options.get("affinity") == ["compile"] and 0 < float(by["compile"].options["prefer_wait"]) <= 180
    assert 0 < float(pf.executor_spec.get("prefer_wait", 999)) <= 60


def test_preflight_drops_stale_host_affinity_when_shared_engine_inputs_change(tmp_path):
    """WD15: when shared engine files (inputs_from) change, every host's film cache is cold, so compile drops stale
    last-host affinity and spreads across all hosts instead of queuing behind one host; a film-only change keeps
    its warm-host affinity."""
    (tmp_path / "fake_run.py").write_text(PREFER_RUNNER)
    (tmp_path / "films").mkdir()
    for f in ("a", "b"):
        (tmp_path / "films" / f"{f}.yaml").write_text(f"name: {f}\n")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "x.js").write_text("v1")
    (tmp_path / "eng.yaml").write_text("engine: [src/*.js]\n")
    steps = [{"id": "compile", "per": "films", "run": "work {film}", "affinity": ["compile"], "prefer_wait": 30,
              "inputs": ["films/{film}.yaml"], "inputs_from": {"yaml": "eng.yaml", "key": "engine"},
              "parse": "lines_are_errors"}]
    ex = {"kind": "runpy", "run_py": "fake_run.py"}
    # Pass 1: cold, records host-a and host-b + shared hash v1
    rep1 = _pf(tmp_path, steps, executor=ex).run(say=lambda *a: None)
    assert {i["what"] for i in rep1["issues"]} == {"bad:prefer=none"}, rep1["issues"]
    # Pass 2: only film a changes -> shared engine unchanged -> film a keeps warm-host affinity (host-a)
    (tmp_path / "films" / "a.yaml").write_text("name: a2\n")
    rep2 = _pf(tmp_path, steps, executor=ex).run(say=lambda *a: None)
    whats2 = {i["item"]: i["what"] for i in rep2["issues"]}
    assert whats2["a"] == "bad:prefer=host-a", whats2
    # Pass 3: shared engine changes -> every host is cold -> drops stale affinity (prefer=none)
    (tmp_path / "src" / "x.js").write_text("v2")
    rep3 = _pf(tmp_path, steps, executor=ex).run(say=lambda *a: None)
    whats3 = {i["item"]: i["what"] for i in rep3["issues"]}
    assert whats3 == {"a": "bad:prefer=none", "b": "bad:prefer=none"}, whats3
