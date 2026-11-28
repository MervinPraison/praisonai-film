#!/usr/bin/env python3
"""Every run across the hosts in one table, and the orphans (docs/next-round.md "Running long jobs").

    tools/runs.py                 # bin/film ps: runs (age, CPU, last output, state) + orphans
    tools/runs.py --kill-stale    # kill orphans, and runs whose runner died or that are past their timeout
    tools/runs.py --json

An orphan is one of OUR processes (film-check / pytest / headless_shell / bin/film, whose command line or working
folder is under ~/film-check or a praisonai-motion checkout) that belongs to no live run record and is older than the
host's orphan_seconds. Nothing else is ever touched: other users' and other projects' processes (the Spark's
llama-server) are not even listed.

A runnerless job is a remote job in <remote_root>/<run name> (its command line or working folder) whose run has no live
runner on this Mac (no live record, no tools/run.py --name NAME process): its runner was killed before it could kill
the far side (P1). It is listed at once (not after orphan_seconds) and --kill-stale kills it by its folder.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run as R  # noqa: E402

OURS_CMD = re.compile(r"film-check|pytest|headless_shell|bin/film|tools/run\.py|chrome-headless|chromium")
OURS_PATH = re.compile(r"/film-check(/|$)|/praisonai-motion[^/\s]*(/|$)")


def snapshot(cfg: dict) -> list[dict]:
    """ps rows of the host, each with its working folder when it looks like ours (Linux /proc, macOS lsof)."""
    if cfg.get("ssh"):
        out = R.sh(cfg, R.PS + "; echo __C\"\"WD__; for p in $(pgrep -f 'film-check|pytest|headless_shell|bin/film|chrom'); do "
                        "echo \"$p $(readlink /proc/$p/cwd 2>/dev/null)\"; done", timeout=60).stdout
        text, _, cw = out.partition("__CWD__")
        rows = R.parse_ps(text)
        cwd = {int(l.split()[0]): (l.split(None, 1) + [""])[1] for l in cw.splitlines() if l.strip()}
    else:
        rows = R.parse_ps(subprocess.run(R.PS.split(), capture_output=True, text=True).stdout)
        cand = [str(r["pid"]) for r in rows if OURS_CMD.search(r["args"])]
        cwd = {}
        if cand:
            o = subprocess.run(["lsof", "-a", "-d", "cwd", "-p", ",".join(cand), "-Fpn"], capture_output=True, text=True).stdout
            pid = None
            for l in o.splitlines():
                if l.startswith("p"):
                    pid = int(l[1:])
                elif l.startswith("n") and pid:
                    cwd[pid] = l[1:]
    for r in rows:
        r["cwd"] = cwd.get(r["pid"], "")
    return rows


def ours(r: dict) -> bool:
    return bool(OURS_CMD.search(r["args"]) and (OURS_PATH.search(r["args"]) or OURS_PATH.search(r["cwd"])))


RUNNERLESS_MIN_AGE = 60   # seconds: a job younger than this may belong to a runner still writing its record
NOT_RUNS = {"venv", "film-cache"}


def run_name(cfg: dict, r: dict) -> str | None:
    """The run a remote process belongs to: NAME of <remote_root>/NAME in its working folder or command line."""
    base = re.escape(str(cfg.get("remote_root", "~/film-check")).rstrip("/").rsplit("/", 1)[-1])
    for text in (r.get("cwd") or "", r.get("args") or ""):
        m = re.search(rf"/{base}/([A-Za-z0-9._-]+)(?=[/\"'\s]|$)", text)
        if m and m.group(1) not in NOT_RUNS:
            return m.group(1)
    return None


def local_runner_names() -> set:
    """--name of every tools/run.py process alive on this Mac (a runner whose record file was removed still counts)."""
    rows = R.parse_ps(subprocess.run(R.PS.split(), capture_output=True, text=True).stdout)
    out = set()
    for r in rows:
        if R.RUNNER_ARG.search(r["args"]):
            m = re.search(r"--name[ =](\S+)", r["args"])
            if m:
                out.add(m.group(1))
    return out


def runnerless(hosts: dict, snaps: dict, recs: list, live_names: set | None = None) -> list[dict]:
    """Remote jobs in <remote_root>/<name> with no live runner (P1): one row per (host, name)."""
    live = {r.get("name") for r in recs if R.is_live(r)} | (local_runner_names() if live_names is None else live_names)
    found = {}
    for h, rows in snaps.items():
        cfg = hosts[h]
        if not cfg.get("ssh"):
            continue
        for r in rows:
            n = run_name(cfg, r)
            if not n or n in live or "tools/runs.py" in r["args"]:
                continue
            row = found.setdefault((h, n), {"host": h, "name": n, "pids": [], "age": 0.0, "args": r["args"]})
            row["pids"].append(r["pid"])
            row["age"] = max(row["age"], r["age"])
    return [v for v in found.values() if v["age"] >= RUNNERLESS_MIN_AGE]


def gather(hosts: dict, with_runnerless: bool = False):
    """-> (run rows, orphan rows, problems by host) [+ runnerless remote jobs when with_runnerless]."""
    recs = R.records()
    snaps, problems = {}, {}
    for name, cfg in hosts.items():
        try:
            snaps[name] = snapshot(cfg)
        except Exception as e:                  # noqa: BLE001
            problems[name] = f"NOT VERIFIED: could not list processes ({e})"
    now, runs, claimed = time.time(), [], {n: set() for n in hosts}
    for rec in recs:
        h = rec.get("host")
        rows = snaps.get(h)
        root = rec.get("pgid")
        state = rec.get("state")
        tr = R.tree(rows, root) if rows is not None and root else []
        if state == "running":
            if not R.alive(rec.get("runner_pid")):
                state = "lost"                  # the runner died: its job may still run
            elif now - rec["start"] > rec.get("timeout", 0) + 120:
                state = "overdue"
        if state in ("running", "overdue") or tr:
            claimed.setdefault(h, set()).update(r["pid"] for r in tr)
        runs.append({"name": rec.get("name"), "host": h, "state": state, "age": now - rec.get("start", now),
                     "cpu": sum(r["pcpu"] for r in tr) if tr else None, "procs": len(tr),
                     "last_output": now - rec.get("last_output", now), "timeout": rec.get("timeout"),
                     "pgid": root, "file": rec.get("_file"), "live_tree": bool(tr)})
    orphans = []
    for h, rows in snaps.items():
        cap = float(hosts[h].get("orphan_seconds", 7200))
        mine = {r["pid"] for r in rows if "tools/run.py" in r["args"] or "tools/runs.py" in r["args"]}
        for r in rows:
            if r["pid"] in claimed.get(h, ()) or r["pid"] in mine or not ours(r):
                continue
            if r["age"] >= cap:
                orphans.append({"host": h, **{k: r[k] for k in ("pid", "pgid", "age", "pcpu", "args", "cwd")}})
    if with_runnerless:
        return runs, orphans, problems, runnerless(hosts, snaps, recs)
    return runs, orphans, problems


def fmt_age(s) -> str:
    if s is None:
        return "-"
    s = int(s)
    return f"{s // 3600}h{s % 3600 // 60:02d}" if s >= 3600 else f"{s // 60}m{s % 60:02d}"


def kill_stale(hosts: dict, runs: list[dict], orphans: list[dict], loose: list[dict] = ()) -> list[str]:
    done = []
    for j in loose:                              # remote jobs whose runner is gone: by their run folder, ours only
        cfg = hosts[j["host"]]
        try:
            out = R.sh(cfg, R.kill_dir_script(R.remote_dir(cfg, j["name"])), timeout=R.REMOTE_KILL_S + 10).stdout
        except Exception as e:                   # noqa: BLE001
            out = f"NOT VERIFIED: {e}"
        done.append(f"{j['host']}: runnerless job {j['name']} killed ({' '.join(out.split())[:80]})")
    for r in runs:
        if r["state"] in ("lost", "overdue") and r["pgid"]:
            R.kill_tree(hosts[r["host"]], r["pgid"])
            try:
                f = Path(r["file"])
                rec = json.loads(f.read_text())
                rec.update(state="timeout" if r["state"] == "overdue" else "failed", end=time.time(),
                           state_note=f"killed by tools/runs.py --kill-stale ({r['state']})")
                f.write_text(json.dumps(rec, indent=1))
            except (OSError, ValueError, TypeError):
                pass
            done.append(f"{r['host']}: run {r['name']} ({r['state']}) killed")
    for o in orphans:
        R.kill_tree(hosts[o["host"]], o["pid"], grace=1)
        done.append(f"{o['host']}: orphan pid {o['pid']} killed ({o['args'][:80]})")
    return done


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--kill-stale", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--host", action="append", help="only these hosts (default: all in tools/hosts.yaml)")
    a = ap.parse_args(argv)
    _, hosts = R.load_hosts()
    if a.host:
        hosts = {k: v for k, v in hosts.items() if k in a.host}
    runs, orphans, problems, loose = gather(hosts, with_runnerless=True)
    killed = kill_stale(hosts, runs, orphans, loose) if a.kill_stale else []
    if a.json:
        print(json.dumps({"runs": runs, "orphans": orphans, "runnerless": loose, "problems": problems, "killed": killed},
                         indent=1))
    else:
        print(f"{'NAME':28s} {'HOST':18s} {'STATE':9s} {'AGE':>6s} {'CPU%':>6s} {'LASTOUT':>7s} {'TIMEOUT':>7s}")
        for r in sorted(runs, key=lambda r: -r["age"]):
            if r["state"] in ("done", "failed", "timeout", "stalled") and r["age"] > 86400:
                continue
            cpu = f"{r['cpu']:.0f}" if r["cpu"] is not None else "-"
            print(f"{(r['name'] or '?')[:28]:28s} {r['host'] or '?':18s} {r['state']:9s} {fmt_age(r['age']):>6s} {cpu:>6s} "
                  f"{fmt_age(r['last_output']):>7s} {fmt_age(r['timeout']):>7s}")
        for o in orphans:
            print(f"ORPHAN {o['host']}: pid {o['pid']} age {fmt_age(o['age'])} cpu {o['pcpu']:.0f}% {o['args'][:90]}")
        for j in loose:
            print(f"RUNNERLESS {j['host']}: {j['name']} ({len(j['pids'])} processes, age {fmt_age(j['age'])}): its runner is gone")
        for h, p in problems.items():
            print(f"{h}: {p}")
        for k in killed:
            print(k)
        if (orphans or loose) and not a.kill_stale:
            print(f"{len(orphans)} orphans, {len(loose)} runnerless jobs: tools/runs.py --kill-stale kills them (ours only)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
