"""tools/run.py and tools/runs.py: a hung run is killed at its timeout, a silent idle one is marked stalled, a busy
host refuses a run (docs/next-round.md "Running long jobs"). Fake commands on this machine; no browser."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import run as R  # noqa: E402
import runs as RS  # noqa: E402


def _env(tmp_path, max_load=1000, max_heavy=2):
    hosts = tmp_path / "hosts.yaml"
    hosts.write_text(f"defaults: {{stall_minutes: 10, stall_cpu: 2, max_heavy: {max_heavy}, orphan_seconds: 7200}}\n"
                     f"hosts:\n  mac: {{ssh: null, max_load: {max_load}}}\n")
    return {**os.environ, "FILM_HOSTS": str(hosts), "FILM_RUNS_DIR": str(tmp_path / "runs"),
            "FILM_RUNS_INDEX": str(tmp_path / "index")}


def _run(env, *args, limit=40):
    t0 = time.time()
    p = subprocess.run([sys.executable, str(ROOT / "tools" / "run.py"), "--host", "mac", *args],
                       capture_output=True, text=True, env=env, timeout=limit)
    return p, time.time() - t0


def _rec(tmp_path, name):
    return json.loads((tmp_path / "runs" / f"{name}.json").read_text())


def _gone(pgid):
    try:
        os.killpg(pgid, 0)
        return False
    except OSError:
        return True


def test_a_hung_run_is_killed_at_its_timeout(tmp_path):
    p, took = _run(_env(tmp_path), "--timeout", "2", "--name", "hang", "--", "sleep 300")
    rec = _rec(tmp_path, "hang")
    assert p.returncode == R.TIMEOUT_RC and rec["state"] == "timeout", (p.returncode, rec, p.stderr)
    assert took < 15, took
    assert _gone(rec["pgid"]), "the hung command is still running"


def test_a_silent_idle_run_is_marked_stalled_and_killed(tmp_path):
    p, took = _run(_env(tmp_path), "--timeout", "120", "--stall-minutes", "0.04", "--name", "quiet", "--",
                   "echo started; sleep 300")
    rec = _rec(tmp_path, "quiet")
    assert p.returncode == R.STALLED_RC and rec["state"] == "stalled", (p.returncode, rec, p.stderr)
    assert took < 30 and _gone(rec["pgid"]), took
    assert "started" in Path(rec["log"]).read_text()


def test_a_silent_busy_run_is_not_stalled(tmp_path):
    busy = f"{sys.executable} -c 'import time; t=time.time()\nwhile time.time()-t<6: pass'"
    p, _ = _run(_env(tmp_path), "--timeout", "60", "--stall-minutes", "0.04", "--name", "busy", "--", busy)
    assert p.returncode == 0 and _rec(tmp_path, "busy")["state"] == "done", (p.returncode, p.stdout, p.stderr)


def test_output_without_a_newline_is_not_silence(tmp_path):
    """(J7) pytest -q prints its dots on one line: a run printing a dot every 0.5 s and idle otherwise is not stalled."""
    dots = "for i in $(seq 14); do printf .; sleep 0.5; done; echo"
    p, _ = _run(_env(tmp_path), "--timeout", "60", "--stall-minutes", "0.04", "--name", "dots", "--", dots)
    assert p.returncode == 0 and _rec(tmp_path, "dots")["state"] == "done", (p.returncode, p.stdout, p.stderr)


def test_the_run_s_cpu_keeps_the_seconds_of_children_that_exited():
    """(J7) xdist's test processes come and go: the run's CPU must not fall when a busy child exits (a sum over live
    processes read -516 % and killed a busy suite as stalled)."""
    seen = {}
    row = lambda pid, ppid, cpu: {"pid": pid, "ppid": ppid, "pgid": 1, "age": 9, "cpu_s": cpu, "pcpu": 0, "args": "x"}
    a = R.run_cpu([row(1, 0, 1), row(10, 1, 50)], 1, seen)
    b = R.run_cpu([row(1, 0, 1), row(11, 1, 5)], 1, seen)
    assert b >= a and b == 56, (a, b)


def test_a_host_over_its_load_cap_refuses_the_run(tmp_path):
    p, _ = _run(_env(tmp_path, max_load=0), "--timeout", "30", "--name", "busyhost", "--", "echo ran")
    assert p.returncode == R.REFUSED and "REFUSED" in p.stderr and "over its cap" in p.stderr, (p.returncode, p.stderr)
    assert "ran" not in p.stdout and not (tmp_path / "runs" / "busyhost.json").exists()


def test_a_host_with_two_live_heavy_runs_refuses_a_third(tmp_path):
    env = _env(tmp_path)
    (tmp_path / "runs").mkdir()
    for n in ("a", "b"):    # live: their runner (this test) is alive
        (tmp_path / "runs" / f"{n}.json").write_text(json.dumps(
            {"name": n, "host": "mac", "state": "running", "runner_pid": os.getpid(), "heavy": True, "start": time.time()}))
    p, _ = _run(env, "--timeout", "30", "--name", "third", "--", "echo ran")
    assert p.returncode == R.REFUSED and "heavy" in p.stderr, (p.returncode, p.stderr)
    p, _ = _run(env, "--timeout", "30", "--name", "small", "--light", "--", "echo ran")
    assert p.returncode == 0 and "ran" in p.stdout, p.stderr


def test_a_finished_run_is_done_and_its_output_is_logged(tmp_path):
    p, _ = _run(_env(tmp_path), "--timeout", "30", "--name", "ok", "--", "echo one; echo two")
    rec = _rec(tmp_path, "ok")
    assert p.returncode == 0 and rec["state"] == "done" and rec["rc"] == 0
    assert Path(rec["log"]).read_text().split() == ["one", "two"]
    assert (tmp_path / "index" / "ok.json").resolve() == (tmp_path / "runs" / "ok.json").resolve()


def test_runs_lists_a_run_whose_runner_died_as_lost(tmp_path, monkeypatch):
    env = _env(tmp_path)
    for k in ("FILM_HOSTS", "FILM_RUNS_DIR", "FILM_RUNS_INDEX"):
        monkeypatch.setattr(R, {"FILM_HOSTS": "HOSTS_FILE", "FILM_RUNS_DIR": "RUNS", "FILM_RUNS_INDEX": "INDEX"}[k], Path(env[k]))
    dead = subprocess.Popen(["true"])
    dead.wait()
    R.write({"name": "gone", "host": "mac", "state": "running", "runner_pid": dead.pid, "start": time.time() - 50, "timeout": 99})
    runs, _, _ = RS.gather(R.load_hosts()[1])
    assert [r["state"] for r in runs if r["name"] == "gone"] == ["lost"]


@pytest.mark.parametrize("args,cwd,mine", [
    ("/home/u/.cache/ms-playwright/headless_shell --type=renderer", "/home/u/film-check/int3", True),
    ("python -m pytest tests -n 8", "/Users/u/praisonai-motion-wt/guard", True),
    ("/opt/llama/llama-server -m model.gguf", "/home/other", False),
    ("python -m pytest tests", "/Users/u/other-project", False),
    ("ffmpeg -i /home/u/render/x.mp3", "/home/u/render", False),
])
def test_only_our_processes_can_be_orphans(args, cwd, mine):
    assert RS.ours({"args": args, "cwd": cwd}) is mine


def test_a_shot_render_host_obeys_the_runner_caps(tmp_path, monkeypatch):
    """J6: bin/film render --hosts skips a remote host the guarded runner would refuse (tools/hosts.yaml: one registry
    of caps), and a host the file does not list; before, a shot render went straight over ssh at any load."""
    import sys
    sys.path.insert(0, str(ROOT))
    from render.base import SshHost
    (tmp_path / "hosts.yaml").write_text("defaults: {max_heavy: 2}\nhosts:\n  busybox: {ssh: null, max_load: -1}\n")
    monkeypatch.setenv("FILM_HOSTS", str(tmp_path / "hosts.yaml"))
    calls = []
    monkeypatch.setattr("subprocess.run", lambda *a, **k: calls.append(a) or (_ for _ in ()).throw(AssertionError("ssh reached")))
    why = SshHost("busybox").available()
    assert why and "load" in why and "cap" in why, why
    why = SshHost("nowhere").available()
    assert why and "tools/hosts.yaml" in why, why
    assert not calls, calls


def _page_timeout_set(monkeypatch, env):
    """The timeout bin/film's Page gives its page, with a stand-in browser (no Chromium started)."""
    import importlib.machinery, importlib.util
    loader = importlib.machinery.SourceFileLoader("film_cli_pt", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_cli_pt", loader)
    fm = importlib.util.module_from_spec(spec)
    loader.exec_module(fm)
    got = []

    class Stop(Exception):
        pass

    class Pg:
        def set_default_timeout(self, ms):
            got.append(ms)
            raise Stop

    class B:
        def new_page(self, **k):
            return Pg()
    monkeypatch.setattr(fm, "_browser", lambda: B())
    monkeypatch.setattr(fm, "_browser_id", lambda: "x")
    monkeypatch.setattr(fm.filmrecord, "page_open", lambda pg: None)
    if env is None:
        monkeypatch.delenv("FILM_PAGE_TIMEOUT_MS", raising=False)
    else:
        monkeypatch.setenv("FILM_PAGE_TIMEOUT_MS", env)
    with pytest.raises(Stop):
        fm.Page("<html></html>").__enter__()
    return got[0]


def test_a_film_page_waits_120_s_by_default_and_the_variable_still_overrides(monkeypatch):
    """park-day did not open in 30 s on a loaded host (docs/gaps.md G, run fix7-parkday-gate needed FILM_PAGE_TIMEOUT_MS=240000):
    a page's default timeout is 120 s, and FILM_PAGE_TIMEOUT_MS, when set, wins."""
    assert _page_timeout_set(monkeypatch, None) == 120000
    assert _page_timeout_set(monkeypatch, "240000") == 240000


def _env2(tmp_path, loads, caps):
    hosts = tmp_path / "hosts.yaml"
    hosts.write_text("defaults: {stall_minutes: 10, stall_cpu: 2, max_heavy: 8, orphan_seconds: 7200}\nhosts:\n"
                     + "".join(f"  {h}: {{ssh: null, max_load: {c}}}\n" for h, c in caps.items()))
    return {**os.environ, "FILM_HOSTS": str(hosts), "FILM_RUNS_DIR": str(tmp_path / "runs"),
            "FILM_RUNS_INDEX": str(tmp_path / "index"), "FILM_LOAD_OVERRIDE": json.dumps(loads), "FILM_WAIT_POLL": "1"}


def _run2(env, *args, limit=40):
    return subprocess.run([sys.executable, str(ROOT / "tools" / "run.py"), *args], capture_output=True, text=True,
                          env=env, timeout=limit)


def test_a_run_is_admitted_by_the_cpus_it_asks_for_not_by_a_count(tmp_path):
    """22 Nov: dgxspark (20 cores) sat at load 8 while refusing runs because two were live. Admission is by cpus."""
    env = _env2(tmp_path, {"mac": 10}, {"mac": 14})
    p = _run2(env, "--host", "mac", "--cpus", "6", "--timeout", "30", "--name", "big", "--", "echo ran")
    assert p.returncode == R.REFUSED and "cpus" in p.stderr, (p.returncode, p.stderr)
    (tmp_path / "runs").mkdir(exist_ok=True)
    for n in ("a", "b", "c"):    # three live runs started long ago: already inside the 5-minute load, not reserved
        (tmp_path / "runs" / f"{n}.json").write_text(json.dumps(
            {"name": n, "host": "mac", "state": "running", "runner_pid": os.getpid(), "heavy": True, "cpus": 2,
             "start": time.time() - 600}))
    p = _run2(env, "--host", "mac", "--cpus", "3", "--timeout", "30", "--name", "fits", "--", "echo ran")
    assert p.returncode == 0 and "ran" in p.stdout, p.stderr


def test_runs_started_in_the_last_minutes_count_before_the_load_shows_them(tmp_path):
    env = _env2(tmp_path, {"mac": 10}, {"mac": 14})
    (tmp_path / "runs").mkdir()
    (tmp_path / "runs" / "fresh.json").write_text(json.dumps(
        {"name": "fresh", "host": "mac", "state": "running", "runner_pid": os.getpid(), "heavy": True, "cpus": 3,
         "start": time.time()}))
    p = _run2(env, "--host", "mac", "--cpus", "2", "--timeout", "30", "--name", "next", "--", "echo ran")
    assert p.returncode == R.REFUSED and "cpus" in p.stderr, (p.returncode, p.stderr)


def test_host_auto_picks_the_host_with_the_most_free_cpus(tmp_path):
    env = _env2(tmp_path, {"busy": 13, "idle": 2}, {"busy": 14, "idle": 14})
    p = _run2(env, "--host", "auto", "--cpus", "4", "--timeout", "30", "--name", "spread", "--", "echo ran")
    assert p.returncode == 0 and "ran" in p.stdout, p.stderr
    assert _rec(tmp_path, "spread")["host"] == "idle"


def test_wait_queues_a_refused_run_then_reports_how_long_it_waited(tmp_path):
    env = _env2(tmp_path, {"mac": 20}, {"mac": 14})
    t0 = time.time()
    p = _run2(env, "--host", "mac", "--wait", "3", "--timeout", "30", "--name", "queued", "--", "echo ran")
    assert p.returncode == R.REFUSED and "waited 3s" in p.stderr and "waiting:" in p.stderr, p.stderr
    assert 2 <= time.time() - t0 < 15


def test_admission_reads_the_one_minute_load_so_a_host_frees_as_soon_as_a_run_ends(monkeypatch, tmp_path):
    """J9b: a host at 1-minute load 5 kept refusing runs because its 5-minute load still read 16 after a suite ended."""
    monkeypatch.delenv("FILM_LOAD_OVERRIDE", raising=False)
    monkeypatch.setattr(R, "INDEX", tmp_path / "index")      # no shared load reading from another run (LOAD_TTL)
    monkeypatch.setattr(R, "sh", lambda cfg, cmd, timeout=None: subprocess.CompletedProcess(cmd, 0, "5.04 16.09 20.32 2/730 1\n", ""))
    assert R.load5({"name": "far", "ssh": "far"}) == 5.04
    monkeypatch.setattr(R.os, "getloadavg", lambda: (3.0, 12.0, 14.0))
    assert R.load5({"name": "mac", "ssh": None}) == 3.0


def test_runs_started_together_never_overbook_one_host(tmp_path):
    """J9c: 9 jobs started in the same second all saw dgxspark free and all went there (load 53 on 20 cores). Choosing a
    host and writing the reservation is one locked step, so the 4th run of 4 cpus each spills to the other host."""
    env = _env2(tmp_path, {"idle": 2, "busy": 10}, {"idle": 14, "busy": 14})
    procs = [subprocess.Popen([sys.executable, str(ROOT / "tools" / "run.py"), "--host", "auto", "--cpus", "4",
                               "--timeout", "30", "--name", f"burst{i}", "--", "sleep 3"],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env) for i in range(4)]
    for p in procs:
        p.wait(timeout=60)
    hosts = [_rec(tmp_path, f"burst{i}")["host"] for i in range(4)]
    assert hosts.count("idle") == 3 and hosts.count("busy") == 1, hosts


def test_a_remote_run_shares_the_host_s_film_cache():
    """J9d: each remote run synced a fresh checkout whose out/film-cache was empty, so every job paid every film's cold
    boot (park-day 39 s on massedcomputemain) instead of the cached 1.6 s. Runs on one host share one cache."""
    cfg = {"remote_root": "~/film-check", "remote_venv": "~/film-check/venv"}
    inner = R.remote_inner(cfg, "$HOME/film-check/job1", 60, "pytest -q")
    assert 'export FILM_CACHE_DIR="${FILM_CACHE_DIR:-$HOME/film-check/film-cache}"' in inner, inner
    out = subprocess.run(["bash", "-c", inner.replace(". \"$HOME/film-check/venv/bin/activate\" && ", "")
                          .replace('cd "$HOME/film-check/job1" && ', "").replace("pytest -q", "echo $FILM_CACHE_DIR")],
                         capture_output=True, text=True, env={k: v for k, v in os.environ.items() if k != "FILM_CACHE_DIR"} | {"HOME": "/h"})
    assert out.stdout.split()[-1] == "/h/film-check/film-cache", out


def test_a_command_word_with_a_space_stays_one_word(tmp_path):
    """J9e: the runner joined argv with spaces, so a path like /Volumes/Mervin Praison split into two words."""
    d = tmp_path / "with space"
    d.mkdir()
    (d / "f.txt").write_text("found")
    p, _ = _run(_env(tmp_path), "--timeout", "30", "--name", "spacey", "--", "cat", str(d / "f.txt"))
    assert p.returncode == 0 and "found" in p.stdout, (p.returncode, p.stdout, p.stderr)


# ---------- P1-P4 (22 Nov, pfix): orphan remote jobs, preflight priority, light cap ----------
def _fake_remote(tmp_path, name="far", max_load=1000, extra=""):
    """A host reached through a fake ssh on PATH that runs the far side's script here (with setsid and rsync stand-ins),
    so a 'remote' run's job lives in its own session exactly as on a real host: killing the ssh client leaves it."""
    home, bins = tmp_path / "home", tmp_path / "bin"
    (home / "film-check" / "venv" / "bin").mkdir(parents=True)
    (home / "film-check" / "venv" / "bin" / "activate").write_text("")
    bins.mkdir()
    (bins / "ssh").write_text(f"#!{sys.executable}\nimport os, sys\nopen({str(tmp_path / 'ssh.log')!r}, 'a').write(sys.argv[-1] + '\\n')\n"
                              "os.execvp('bash', ['bash', '-c', sys.argv[-1]])\n")
    (bins / "rsync").write_text("#!/bin/sh\nexit 0\n")
    # setsid -w: the job is its own session, and (as on a real far side) NOT a descendant of this Mac's ssh client: a
    # double fork reparents it, so a parent killing its local tree cannot reach it; -w waits for it to end
    (bins / "setsid").write_text(f"#!{sys.executable}\n" + textwrap.dedent("""\
        import os, sys, time
        args = [a for a in sys.argv[1:] if a != '-w']
        r, w = os.pipe()
        a = os.fork()
        if a == 0:
            b = os.fork()
            if b == 0:
                os.close(r); os.close(w); os.setsid(); os.execvp(args[0], args)
            os.write(w, str(b).encode()); os._exit(0)
        os.close(w); os.waitpid(a, 0); b = int(os.read(r, 32))
        while True:
            try:
                os.kill(b, 0)
            except OSError:
                break
            time.sleep(0.2)
        """))
    for b in ("ssh", "rsync", "setsid"):
        (bins / b).chmod(0o755)
    hosts = tmp_path / "hosts.yaml"
    hosts.write_text("defaults: {stall_minutes: 10, stall_cpu: 2, max_heavy: 8, orphan_seconds: 7200, "
                     "remote_root: ~/film-check, remote_venv: ~/film-check/venv}\n"
                     f"hosts:\n  {name}: {{ssh: fakehost, max_load: {max_load}{extra}}}\n")
    env = {**os.environ, "FILM_HOSTS": str(hosts), "FILM_RUNS_DIR": str(tmp_path / "runs"),
           "FILM_RUNS_INDEX": str(tmp_path / "index"), "HOME": str(home), "PATH": f"{bins}:{os.environ['PATH']}",
           "FILM_LOAD_OVERRIDE": json.dumps({name: 0})}
    return env


def _pids_with(marker: str) -> list[int]:
    out = subprocess.run(["ps", "-eo", "pid=,args="], capture_output=True, text=True).stdout
    return [int(l.split()[0]) for l in out.splitlines() if marker in l and "ps -eo" not in l]


def test_a_killed_runner_kills_its_remote_job_before_its_parent_kills_it(tmp_path):
    """P1: a parent killing its tree (TERM, then KILL 3 s later) also TERMs the child runner's ssh client; the runner saw
    ssh exit and never killed the far side, so the remote job ran on, with no runner. Now the runner kills the far side
    first on TERM, and the parent waits for a runner in its tree before the KILL."""
    env = _fake_remote(tmp_path)
    marker = f"sleep 31{os.getpid() % 1000:03d}"
    runner = subprocess.Popen([sys.executable, str(ROOT / "tools" / "run.py"), "--host", "far", "--timeout", "120",
                               "--name", "orph", "--", f"{marker}"], env=env, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, start_new_session=True)
    try:
        t0 = time.time()
        while not _pids_with(marker) and time.time() - t0 < 20:
            time.sleep(0.2)
        assert _pids_with(marker), "the remote job never started"
        rec = _rec(tmp_path, "orph")
        while "pgid" not in rec and time.time() - t0 < 20:
            time.sleep(0.2)
            rec = _rec(tmp_path, "orph")
        threading.Thread(target=runner.wait, daemon=True).start()    # reap it, so it is not alive as a zombie
        R.kill_tree({"name": "mac"}, runner.pid)                       # the parent: TERM all, then KILL
        t1 = time.time()
        while _pids_with(marker) and time.time() - t1 < 10:
            time.sleep(0.2)
        assert not _pids_with(marker), "the remote job outlived its killed runner"
    finally:
        for p in _pids_with(marker):
            os.kill(p, 9)


def test_kill_stale_finds_a_remote_job_whose_runner_is_gone(tmp_path, monkeypatch):
    """P1: a remote job in ~/film-check/NAME whose runner is gone is listed at once (not after 2 h) and killed by its
    folder; a job whose runner lives, the venv, other folders and young jobs are left."""
    cfg = {"name": "far", "ssh": "far", "remote_root": "~/film-check", "orphan_seconds": 7200}
    row = lambda pid, args, cwd="", age=300: {"pid": pid, "ppid": 1, "pgid": pid, "age": age, "cpu_s": 1, "pcpu": 0,
                                               "args": args, "cwd": cwd}
    rows = [row(1, 'bash -c echo __PGID__ $$; cd "$HOME/film-check/pf-1-gate-a" && exec timeout -k 30 900 bash -c x'),
            row(2, "python3 bin/film gate films/a.yaml --json", "/home/u/film-check/pf-1-gate-a"),
            row(3, "python3 bin/film gate films/b.yaml --json", "/home/u/film-check/live-run"),
            row(4, "/home/u/film-check/venv/bin/python -m pip list", "/home/u"),
            row(5, "/opt/llama/llama-server -m x", "/home/other"),
            row(6, "python3 bin/film check films/c.yaml", "/home/u/film-check/pf-1-compile-c", age=5)]
    recs = [{"name": "live-run", "host": "far", "state": "running", "runner_pid": os.getpid()}]
    got = RS.runnerless({"far": cfg}, {"far": rows}, recs, live_names=set())
    assert [(j["name"], sorted(j["pids"])) for j in got] == [("pf-1-gate-a", [1, 2])], got
    sent = []
    monkeypatch.setattr(R, "sh", lambda c, script, timeout=None: sent.append(script) or subprocess.CompletedProcess(script, 0, "KILLED_GROUPS 1", ""))
    done = RS.kill_stale({"far": cfg}, [], [], got)
    assert len(sent) == 1 and 'D="$HOME/film-check/pf-1-gate-a"' in sent[0] and "runnerless job pf-1-gate-a" in done[0], (sent, done)


def test_a_light_run_is_admitted_up_to_the_light_cap(tmp_path):
    """P4: the Mac at load 15 (cap 14) refused `bin/film preflight` itself, a light run that only waits on its children.
    A light run is judged against max_load_light; a heavy one still against max_load."""
    hosts = tmp_path / "hosts.yaml"
    hosts.write_text("defaults: {stall_minutes: 10, stall_cpu: 2, max_heavy: 8, orphan_seconds: 7200}\n"
                     "hosts:\n  mac: {ssh: null, max_load: 14, max_load_light: 24}\n")
    env = {**os.environ, "FILM_HOSTS": str(hosts), "FILM_RUNS_DIR": str(tmp_path / "runs"),
           "FILM_RUNS_INDEX": str(tmp_path / "index"), "FILM_LOAD_OVERRIDE": json.dumps({"mac": 15})}
    p = _run2(env, "--host", "mac", "--light", "--timeout", "30", "--name", "lite", "--", "echo ran")
    assert p.returncode == 0 and "ran" in p.stdout, (p.returncode, p.stderr)
    p = _run2(env, "--host", "mac", "--cpus", "1", "--timeout", "30", "--name", "heavy", "--", "echo ran")
    assert p.returncode == R.REFUSED and "cap 14" in p.stderr, (p.returncode, p.stderr)
    env["FILM_LOAD_OVERRIDE"] = json.dumps({"mac": 25})
    p = _run2(env, "--host", "mac", "--light", "--timeout", "30", "--name", "lite2", "--", "echo ran")
    assert p.returncode == R.REFUSED and "light cap 24" in p.stderr, (p.returncode, p.stderr)


def test_a_queued_higher_priority_run_starts_first(tmp_path):
    """P2: preflight's short checks queued 2850 s behind other lanes' long jobs. A run lets a live queued run of a
    higher --priority go first; with none queued it starts as before."""
    env = _env2(tmp_path, {"mac": 0}, {"mac": 14})
    q = tmp_path / "index" / ".queue"
    q.mkdir(parents=True)
    (q / "pf-x.json").write_text(json.dumps({"name": "pf-x", "pid": os.getpid(), "priority": 10, "host": "auto",
                                             "since": time.time()}))
    p = _run2(env, "--host", "mac", "--timeout", "30", "--name", "low", "--", "echo ran")
    assert p.returncode == R.REFUSED and "higher-priority" in p.stderr and "pf-x" in p.stderr, (p.returncode, p.stderr)
    p = _run2(env, "--host", "mac", "--priority", "10", "--timeout", "30", "--name", "same", "--", "echo ran")
    assert p.returncode == 0 and "ran" in p.stdout, p.stderr
    (q / "pf-x.json").unlink()
    p = _run2(env, "--host", "mac", "--timeout", "30", "--name", "low2", "--", "echo ran")
    assert p.returncode == 0 and "ran" in p.stdout, p.stderr


def test_a_priority_run_waiting_is_seen_in_the_queue_and_leaves_it(tmp_path):
    env = _env2(tmp_path, {"mac": 20}, {"mac": 14})
    proc = subprocess.Popen([sys.executable, str(ROOT / "tools" / "run.py"), "--host", "mac", "--priority", "10",
                             "--wait", "4", "--timeout", "30", "--name", "pq", "--", "echo ran"], env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    f = tmp_path / "index" / ".queue" / "pq.json"
    t0 = time.time()
    while not f.exists() and time.time() - t0 < 5:
        time.sleep(0.1)
    assert f.exists() and json.loads(f.read_text())["priority"] == 10
    proc.wait(timeout=30)
    assert not f.exists()


def test_prefer_takes_the_warm_host_and_waits_for_it(tmp_path):
    """P2: the gate re-measured each film's cut on another host than its compile (minutes for park-day); with --prefer
    the run goes to the host whose cache is warm, even when another has more free cpus, and waits for it."""
    env = _env2(tmp_path, {"warm": 8, "idle": 0}, {"warm": 14, "idle": 14})
    p = _run2(env, "--host", "auto", "--prefer", "warm", "--timeout", "30", "--name", "pref", "--", "echo ran")
    assert p.returncode == 0 and _rec(tmp_path, "pref")["host"] == "warm", p.stderr
    env["FILM_LOAD_OVERRIDE"] = json.dumps({"warm": 14, "idle": 0})
    p = _run2(env, "--host", "auto", "--prefer", "warm", "--prefer-wait", "60", "--wait", "2", "--timeout", "30",
              "--name", "pref2", "--", "echo ran")
    assert p.returncode == R.REFUSED and "--prefer" in p.stderr, p.stderr
    p = _run2(env, "--host", "auto", "--prefer", "warm", "--timeout", "30", "--name", "pref3", "--", "echo ran")
    assert p.returncode == 0 and _rec(tmp_path, "pref3")["host"] == "idle", p.stderr


def test_a_local_run_shares_the_host_s_film_cache(tmp_path):
    """P2: each worktree's out/film-cache started cold on the Mac; hosts.yaml cache_dir gives local runs one cache."""
    env = {k: v for k, v in _env2(tmp_path, {"mac": 0}, {"mac": 14}).items() if k != "FILM_CACHE_DIR"}
    Path(env["FILM_HOSTS"]).write_text("defaults: {stall_minutes: 10, stall_cpu: 2, max_heavy: 8}\n"
                                       f"hosts:\n  mac: {{ssh: null, max_load: 14, cache_dir: {tmp_path}/fc}}\n")
    p = _run2(env, "--host", "mac", "--timeout", "30", "--name", "fc", "--", "echo cache=$FILM_CACHE_DIR")
    assert f"cache={tmp_path}/fc" in p.stdout, p.stdout


def test_a_remote_load_is_read_once_per_ttl_for_every_waiting_runner(monkeypatch, tmp_path):
    """P2: queued priority runs ask every few seconds; one ssh per host per LOAD_TTL serves them all."""
    monkeypatch.delenv("FILM_LOAD_OVERRIDE", raising=False)
    monkeypatch.setattr(R, "INDEX", tmp_path / "index")
    calls = []
    monkeypatch.setattr(R, "sh", lambda cfg, cmd, timeout=None: calls.append(cmd) or subprocess.CompletedProcess(cmd, 0, "3.5 1 1 1/1 1\n", ""))
    assert [R.load5({"name": "far", "ssh": "far"}) for _ in range(3)] == [3.5] * 3 and len(calls) == 1


def test_the_far_side_kill_lists_only_the_run_s_own_descendants(monkeypatch):
    """P1b, 22 Nov: the remote kill script's awk read s[p[i]], which creates the element, so every parent pid (1, 0,
    sshd, login shells, other lanes' parents) joined the list and got TERM+KILL. Runs the script's awk on a fake ps."""
    import re as _re
    sent = []
    monkeypatch.setattr(R, "sh", lambda cfg, cmd, timeout=None: sent.append(cmd) or subprocess.CompletedProcess(cmd, 0, "", ""))
    R.kill_tree({"name": "far", "ssh": "far"}, 300, grace=0)
    awk = _re.search(r"awk -v r=\$R '(.*?)'\)", sent[0], _re.S).group(1)
    ps = "1 0\n100 1\n200 100\n300 200\n301 300\n302 301\n400 1\n500 400\n"
    out = subprocess.run(["awk", "-v", "r=300", awk], input=ps, capture_output=True, text=True).stdout.split()
    assert sorted(map(int, out)) == [300, 301, 302], out


def test_a_run_says_when_it_reads_uncommitted_changes(tmp_path):
    """CK3, 22 Nov: lane lbcasc's least-bad run started (after --wait) while the lane had src/edit.js switched off by hand
    for a 20-second check; the run synced that file and measured it, and the result looked like a cache collision. A run
    now records the checkout's uncommitted tracked files when it starts and prints a WARNING."""
    repo = tmp_path / "wt"
    repo.mkdir()
    git = lambda *a: subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)
    git("init", "-q")
    (repo / "edit.js").write_text("const LOOK = 2;\n")
    (repo / "clean.js").write_text("ok\n")
    git("add", ".")
    git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "x")
    env = _env(tmp_path)
    p, _ = _run(env, "--timeout", "30", "--cwd", str(repo), "--name", "clean", "--", "true")
    assert p.returncode == 0 and "uncommitted" not in _rec(tmp_path, "clean"), (p.stderr, _rec(tmp_path, "clean"))
    (repo / "edit.js").write_text("const LOOK = 0;\n")                  # switched off by hand, not committed
    p, _ = _run(env, "--timeout", "30", "--cwd", str(repo), "--name", "dirty", "--", "true")
    assert p.returncode == 0, p.stderr
    assert _rec(tmp_path, "dirty")["uncommitted"] == ["edit.js"]
    assert "WARNING: run dirty reads uncommitted changes in edit.js" in p.stderr


def test_remote_sync_retries_transient_ssh_reset(tmp_path):
    """When parallel jobs burst SSH MaxStartups and hit kex_exchange_identification / Connection reset by peer
    during rsync, tools/run.py retries the transient handshake error instead of failing the run."""
    env = _fake_remote(tmp_path)
    bins = tmp_path / "bin"
    marker = tmp_path / "rsync_calls"
    (bins / "rsync").write_text(f"""#!{sys.executable}
from pathlib import Path
import sys
p = Path({str(marker)!r})
n = int(p.read_text()) if p.exists() else 0
p.write_text(str(n + 1))
if n == 0:
    sys.stderr.write("kex_exchange_identification: read: Connection reset by peer\\n")
    sys.exit(255)
sys.exit(0)
""")
    (bins / "rsync").chmod(0o755)
    p = _run2(env, "--host", "far", "--timeout", "30", "--name", "sshretry", "--", "echo ok_after_retry")
    assert p.returncode == 0 and "ok_after_retry" in p.stdout, (p.returncode, p.stdout, p.stderr)
    assert int(marker.read_text()) == 2
