#!/usr/bin/env python3
"""The test suite in stages, like the films: a few seconds first, then film by film, then the rest.

    bin/film test [--stage 1|2|3] [--since REF] [--dry-run] [FILM ...]
    python3 tools/stagetest.py ...                    (the same)

Stages are declared in tools/test_stages.yaml (one entry each). Stage 1: the fast tests (measured: under
fast_max_seconds, no browser page) + the tests tools/impact.py maps to the files changed since REF (default: the
merge-base with main), on the freest host. Stage 2: one guarded job per film (tools/run.py --host auto --cpus 2 --wait), spread
over the hosts, each -x; the first failing film kills the others and prints its reason. Stage 3: the rest, only when 1
and 2 are green. Each job streams `-v` lines, `FAILED <id> (<phase>): <reason>` at once and `TIME <s> page=<0|1> <id>`
(tools/pytest_stream.py) into out/runs/NAME.log; the TIME lines are kept in out/test-times.json so the next stage 1
knows which tests are fast. A summary line per stage: stage, tests run, failures, seconds, hosts.
Exit: 0 every stage green, 1 a stage failed, 3 a job was refused or never ran a test or only hit INFRA (a film page
that did not load in the page timeout: printed `INFRA`, never stops the other jobs), 2 bad arguments.

Why (22 Nov 2026): the full suite (-n 12) ran 60 min, was killed at 73 % and printed no reasons.
"""
from __future__ import annotations

import argparse
import collections
import fnmatch
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
STAGES = Path(os.environ.get("FILM_TEST_STAGES", ROOT / "tools" / "test_stages.yaml"))
SEED_TIMES = ROOT / "tools" / "test_times.json"
TIMES = Path(os.environ.get("FILM_TEST_TIMES_FILE", ROOT / "out" / "test-times.json"))
FAILED_RE = re.compile(r"^FAILED (.+?) \((setup|call|teardown)\): (.*)$")   # ids may hold spaces
TIME_RE = re.compile(r"^TIME ([\d.]+) page=([01]) (.+)$")
# a failure whose reason is the machine, not the code: the film page did not finish loading (PM.boot) in the page timeout
# (bin/film PageLoadTimeout; Playwright's own goto timeout). Reported as INFRA, never stops the other films' jobs
# (22 Nov: park-day's 120 s page timeout on a loaded host killed every film's job in stage 2; docs/gaps.md P-B4)
INFRA_RE = re.compile(r"PageLoadTimeout|did not load in \d+ s|Page\.goto: Timeout|goto: Timeout \d+ms exceeded")


def load(path: Path = None) -> tuple[dict, list[dict]]:
    d = yaml.safe_load(Path(path or STAGES).read_text())
    base = d.get("defaults") or {}
    stages = [{**base, **s} for s in d["stages"]]
    for s in stages:
        s["mac_only"] = d.get("mac_only") or []
    return d, stages


# ---------- what each test is ----------
def load_times() -> dict:
    """{nodeid: {"s": seconds, "page": bool}}: the seed (committed) under this checkout's measured lines."""
    out = {}
    for f in (SEED_TIMES, TIMES):
        try:
            out.update(json.loads(f.read_text()))
        except (OSError, ValueError):
            pass
    return out


def learn(lines, times_file: Path = None) -> int:
    """Keep each TIME line: the newest seconds; a test that ever opened a page stays a page test."""
    f = Path(times_file or TIMES)
    try:
        known = json.loads(f.read_text())
    except (OSError, ValueError):
        known = {}
    n = 0
    for ln in lines:
        m = TIME_RE.match(ln.strip())
        if m:
            s, page, nid = float(m.group(1)), m.group(2) == "1", m.group(3)
            known[nid] = {"s": s, "page": page or bool(known.get(nid, {}).get("page"))}
            n += 1
    if n:
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(known, indent=0, sort_keys=True))
        tmp.replace(f)
    return n


def film_of(nodeid: str, films: list[str]) -> str | None:
    """The film a test is parametrised by: the film's name as a whole word in the [param] (demo-cams, film-demo-cams,
    park-day+far), never inside another name (starter-street_corner is not street-corner)."""
    m = re.search(r"\[([^\]]*)\]$", nodeid)
    if not m:
        return None
    for f in sorted(films, key=len, reverse=True):
        if re.search(rf"(?<!\w){re.escape(f)}(?!\w)", m.group(1)):
            return f
    return None


def mac_only(nodeid: str, pats: list[str]) -> bool:
    name = nodeid.split("::")[-1]
    return any(re.search(p, name) for p in pats)


def is_fast(nodeid: str, times: dict, limit: float) -> bool:
    t = times.get(nodeid)
    return bool(t) and not t.get("page") and float(t.get("s", 1e9)) <= limit


def impacted(since: str) -> tuple[list | None, str]:
    """tools/impact.py's selection since REV -> (node ids or file paths, or None for 'the full suite'; a note)."""
    sys.path.insert(0, str(ROOT / "tools"))
    import impact as I  # noqa: E402
    try:
        rec = I.load()
        changed, at_rev = I.changes_since(since)
    except Exception as e:                                          # noqa: BLE001
        return None, f"impact NOT VERIFIED ({e}): stage 1 runs only the fast tests"
    rev_text = lambda f: subprocess.run(["git", "show", f"{since}:{f}"], cwd=ROOT, capture_output=True, text=True).stdout
    sel, why = I.select(rec, changed, at_rev, rev_text)
    if sel is I.FULL:
        culprit = next((f for f, w, n in why if n == -1), "?")
        return None, f"impact: the full suite ({culprit}); stages 2-3 cover it, stage 1 runs the fast tests"
    return sel, f"impact: {len(sel)} tests for {len(changed)} changed files since {since[:9]}"


def expand(sel: list[str], ids: list[str]) -> set[str]:
    """impact's selection (node ids, or whole test files) -> the collected node ids it names."""
    out = set()
    for s in sel:
        out |= {i for i in ids if i == s or i.startswith(s + "::") or i.startswith(s + "[")}
    return out


# ---------- the plan ----------
def plan(stage: dict, ids: list[str], films: list[str], times: dict, done: set, impact_sel=None,
         only_films=None, stamp="x") -> tuple[list[dict], list[str]]:
    """-> (jobs, notes). A job: {name, host, cpus, ids, timeout, maxfail}. `done`: ids earlier stages planned."""
    notes, jobs = [], []
    pats = stage["mac_only"]
    sid = stage["id"]

    def job(suffix, sel, host=None):
        return {"name": f"st{stamp}-s{sid}-{suffix}", "host": host or stage["host"], "cpus": stage["cpus"], "light": bool(stage.get("light")),
                "ids": sorted(sel), "timeout": stage["timeout"], "wait": stage["wait"], "maxfail": stage["maxfail"],
                "pytest": stage["pytest"], "film": suffix if stage["select"] == "film" else None}

    if stage["select"] == "fast":
        fast = {i for i in ids if is_fast(i, times, float(stage["fast_max_seconds"]))}
        extra = set()
        if impact_sel is not None:
            extra = {i for i in expand(impact_sel, ids) if not film_of(i, films)} - fast
            if len(extra) > int(stage["impact_max"]):
                notes.append(f"impact named {len(extra)} slow tests, over impact_max {stage['impact_max']}: left to stage 3")
                extra = set()
        # always: tests every stage-1 run includes however long they take (each film compiles: 22 Nov, a drawing change
        # broke demo-chars' staging and stage 1 passed because no fast test compiles a film)
        pats_always = stage.get("always") or []
        always = {i for i in ids if any(fnmatch.fnmatch(i, p) for p in pats_always)} - fast - extra
        sel = fast | extra | always
        notes.append(f"{len(fast)} fast tests (measured, no page) + {len(extra)} changed-file tests + {len(always)} always")
        if sel:
            jobs.append(job("fast", sel))
    elif stage["select"] == "film":
        want = only_films or films
        by = collections.defaultdict(set)
        for i in ids:
            f = film_of(i, films)
            if f in want and i not in done and not mac_only(i, pats):
                by[f].add(i)
        # slowest film first (sum of known test times) so the heaviest film (park-day) gets the fastest free host first
        order = sorted(want, key=lambda f: (-sum(float((times.get(i) or {}).get("s", 0)) for i in by.get(f, ())), f))
        for f in order:
            if by.get(f):
                jobs.append(job(f, by[f]))
            else:
                notes.append(f"{f}: no tests parametrised by it")
    elif stage["select"] == "rest":
        rest = [i for i in ids if i not in done]
        mac = {i for i in rest if mac_only(i, pats)}
        if mac:
            jobs.append(job("mac-only", mac, host="mac"))
        by = collections.defaultdict(list)
        for i in rest:
            if i not in mac:
                by[i.split("::")[0]].append(i)
        n = int(stage.get("chunk") or 10 ** 9)
        for f, sel in sorted(by.items()):
            stem = Path(f).stem.replace("test_", "")
            for k in range(0, len(sel), n):
                jobs.append(job(stem + (f"-{k // n + 1}" if len(sel) > n else ""), sel[k:k + n]))
    else:
        raise ValueError(f"stage {sid}: unknown select {stage['select']!r} (fast, film or rest)")
    return jobs, notes


def pytest_cmd(job: dict) -> str:
    cpus = float(job["cpus"])
    args = ["python3", "-m", "pytest", *job["pytest"]]
    if cpus > 1:
        args += ["-n", str(int(cpus))]
    if int(job["maxfail"] or 0) == 1:
        args += ["-x"]
    elif int(job["maxfail"] or 0) > 1:
        args += [f"--maxfail={int(job['maxfail'])}"]
    return "PYTHONUNBUFFERED=1 FILM_TEST_TIMES=1 " + " ".join(shlex.quote(a) for a in args + job["ids"])


def run_argv(job: dict) -> list[str]:
    """The guarded run of a job (tools/run.py: timeout, stall kill, host caps, its log in out/runs/NAME.log)."""
    # light: a short job (stage 1, about a minute) takes no cpu reservation, so it never queues behind heavy jobs; the
    # host's hard load cap still applies (22 Nov: a 62 s stage 1 waited about 3 min for cpus)
    return [sys.executable, str(ROOT / "tools" / "run.py"), "--host", job["host"], "--cpus", str(job["cpus"]),
            *(["--light"] if job.get("light") else []),
            "--wait", str(job["wait"]), "--timeout", str(job["timeout"]), "--name", job["name"], "--", pytest_cmd(job)]


# ---------- running ----------
def run_jobs(jobs: list[dict], stop_on_first: bool, say=print, argv_of=run_argv, max_parallel: int | None = None) -> dict:
    """Start every job (up to max_parallel at once when set, so large stages do not starve queued runs past --wait),
    stream their lines with the job's name in front, print each failure's reason the moment it comes.
    stop_on_first: the first failing job kills the others and skips any not yet started."""
    lock = threading.Lock()
    res = {"tests": 0, "failures": {}, "infra": {}, "hosts": collections.Counter(), "jobs": {}, "killed": [], "first": None}
    procs: dict[str, subprocess.Popen] = {}
    for j in jobs:
        res["jobs"][j["name"]] = {"rc": None, "tests": 0, "host": None, "tail": collections.deque(maxlen=8), "lines": [],
                                  "failed": 0, "infra": 0}
    stop_ev = threading.Event()

    def stop_others(cause):
        stop_ev.set()
        for n, p in list(procs.items()):
            if n != cause and p.poll() is None:
                if n not in res["killed"]:
                    res["killed"].append(n)
                try:
                    p.send_signal(signal.SIGTERM)                 # tools/run.py kills its tree (remote side first)
                except OSError:
                    pass

    def pump(name, p):
        r = res["jobs"][name]
        for ln in p.stdout:
            ln = ln.rstrip("\n")
            m_run = re.match(rf"run {re.escape(name)} on (\S+):", ln)
            with lock:
                r["tail"].append(ln)
                if m_run:
                    r["host"] = m_run.group(1)
                    res["hosts"][r["host"]] += 1
                t = TIME_RE.match(ln)
                if t:
                    r["tests"] += 1
                    res["tests"] += 1
                    r["lines"].append(ln)
                    continue                                       # in the log; too many for the screen
                f = FAILED_RE.match(ln)
                if f and INFRA_RE.search(f.group(3)):            # the page did not load: INFRA, the other jobs go on
                    if f.group(1) not in res["infra"]:
                        r["infra"] += 1
                        res["infra"][f.group(1)] = f"{f.group(1)} ({f.group(2)}): {f.group(3)}"
                        say(f"[{name}] INFRA (page did not load; not a test failure) {res['infra'][f.group(1)]}")
                    continue
                if f and f.group(1) not in res["failures"]:
                    r["failed"] += 1
                    res["failures"][f.group(1)] = f"{f.group(1)} ({f.group(2)}): {f.group(3)}"
                    say(f"[{name}] FAILED {res['failures'][f.group(1)]}")
                    if res["first"] is None:
                        res["first"] = name
                        if stop_on_first:
                            say(f"[{name}] first failure: stopping the stage's other jobs")
                            stop_others(name)
                    continue
                if not ln.strip() or ln.startswith("tests/") or re.search(r"\b(PASSED|XFAIL|SKIPPED|FAILED|ERROR|XPASS) tests/", ln):
                    continue                                       # -v lines stay in the run log
                say(f"[{name}] {ln}")

    limit = int(max_parallel) if max_parallel and int(max_parallel) > 0 else max(1, len(jobs))
    sem = threading.Semaphore(limit)

    def run_one(j):
        name = j["name"]
        with sem:
            with lock:
                if stop_on_first and stop_ev.is_set():
                    if name not in res["killed"]:
                        res["killed"].append(name)
                    return
                p = subprocess.Popen(argv_of(j), cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     text=True, bufsize=1, start_new_session=True)
                procs[name] = p
            t = threading.Thread(target=pump, args=(name, p), daemon=True)
            t.start()
            rc = p.wait()
            t.join(timeout=10)
            with lock:
                res["jobs"][name]["rc"] = rc
                if rc != 0 and stop_on_first and res["first"] is None and name not in res["killed"] \
                        and not (res["jobs"][name]["infra"] and not res["jobs"][name]["failed"]):     # an INFRA-only job stops nobody
                    res["first"] = name
                    stop_others(name)

    workers = [threading.Thread(target=run_one, args=(j,), daemon=True) for j in jobs]
    for w in workers:
        w.start()
    for w in workers:
        w.join()
    return res


def stage_ok(res: dict) -> tuple[bool, list[str]]:
    """Green only when every job ended 0 and named no failure; a job that ran no test is NOT VERIFIED, not a pass."""
    why = []
    for n, r in res["jobs"].items():
        if n in res["killed"]:
            continue
        if r["rc"] == 3:
            why.append(f"{n}: refused or never started (rc 3): " + " | ".join(list(r["tail"])[-2:]))
        elif r["rc"] != 0 and r.get("infra") and not r["failed"]:
            why.append(f"{n}: INFRA: {r['infra']} test(s) whose film page did not load (not a test failure; NOT VERIFIED)")
        elif r["rc"] != 0 and not r["failed"]:
            why.append(f"{n}: exit {r['rc']} with no test failure reported: " + " | ".join(list(r["tail"])[-3:]))
        elif r["rc"] == 0 and r["tests"] == 0:
            why.append(f"{n}: exit 0 but ran no test (NOT VERIFIED)")
    return not res["failures"] and not res.get("infra") and not why, why


def merge_base() -> str:
    for ref in ("main", "origin/main"):
        r = subprocess.run(["git", "merge-base", "HEAD", ref], cwd=ROOT, capture_output=True, text=True)
        if r.returncode == 0:
            return r.stdout.strip()
    return "HEAD"


def collect(paths=("tests",)) -> list[str]:
    r = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", *paths],
                       cwd=ROOT, capture_output=True, text=True)
    ids = [ln.strip() for ln in r.stdout.splitlines() if "::" in ln and not ln.startswith(("=", " "))]
    if r.returncode not in (0, 5) or not ids:
        raise SystemExit(f"collection failed (exit {r.returncode}):\n{(r.stdout + r.stderr)[-2000:]}")
    return ids


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="bin/film test", description=__doc__.split("\n\n")[0])
    ap.add_argument("--stage", type=int, action="append", help="run only this stage (repeatable); default: all, in order")
    ap.add_argument("--since", help="impact base for stage 1 (default: the merge-base with main)")
    ap.add_argument("--dry-run", action="store_true", help="print the jobs and their commands; run nothing")
    ap.add_argument("films", nargs="*", help="stage 2: only these films (films/NAME.yaml)")
    a = ap.parse_args(argv)
    _, stages = load()
    films = sorted(p.stem for p in (ROOT / "films").glob("*.yaml"))
    bad = [f for f in a.films if f not in films]
    if bad:
        print(f"unknown film {', '.join(bad)}: one of {', '.join(films)}", file=sys.stderr)
        return 2
    t0 = time.time()
    ids = collect()
    times = load_times()
    since = a.since or merge_base()
    print(f"collected {len(ids)} tests in {time.time() - t0:.1f}s; stages from {STAGES}", flush=True)
    stamp = time.strftime("%H%M%S")
    done: set = set()
    summary = []
    for st in stages:
        if a.stage and st["id"] not in a.stage:
            continue
        sel_note = None
        isel = None
        if st["select"] == "fast":
            isel, sel_note = impacted(since)
        jobs, notes = plan(st, ids, films, times, done, isel, a.films or None, stamp)
        if sel_note:
            notes.insert(0, sel_note)
        print(f"\n== stage {st['id']} {st['name']}: {len(jobs)} job(s), "
              f"{sum(len(j['ids']) for j in jobs)} tests" + "".join(f"\n   {n}" for n in notes), flush=True)
        for j in jobs:
            done |= set(j["ids"])
        if a.dry_run:
            for j in jobs:
                print(f"   {j['name']} ({len(j['ids'])} tests): {' '.join(shlex.quote(x) for x in run_argv(j)[:12])} -- "
                      f"{pytest_cmd(j)[:160]}{'...' if len(pytest_cmd(j)) > 160 else ''}")
            continue
        if not jobs:
            continue
        s0 = time.time()
        res = run_jobs(jobs, bool(st["stop_on_first"]), say=lambda m: print(m, flush=True), max_parallel=st.get("max_parallel"))
        learned = learn(ln for r in res["jobs"].values() for ln in r["lines"])
        ok, why = stage_ok(res)
        line = (f"STAGE {st['id']} {st['name']}: {'PASSED' if ok else 'FAILED'}, {res['tests']} tests run, "
                f"{len(res['failures'])} failed, {len(res.get('infra') or {})} INFRA (page did not load), {time.time() - s0:.0f}s, hosts "
                + (", ".join(f"{h} x{n}" for h, n in sorted(res['hosts'].items())) or "none")
                + (f", {len(res['killed'])} job(s) stopped" if res["killed"] else ""))
        print(line, flush=True)
        for w in why:
            print(f"   {w}", flush=True)
        for r in res["failures"].values():
            print(f"   FAILED {r}", flush=True)
        for r in (res.get("infra") or {}).values():
            print(f"   INFRA {r}", flush=True)
        summary.append(line)
        _ = learned
        if not ok:
            print(f"stopped at stage {st['id']}: later stages not run", flush=True)
            return 3 if not res["failures"] and (res.get("infra") or any(r["rc"] == 3 for r in res["jobs"].values())) else 1
    if summary:
        print("\n" + "\n".join(summary), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
