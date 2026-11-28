#!/usr/bin/env python3
"""Guarded runner: every job longer than 2 minutes goes through here (docs/next-round.md "Running long jobs").

    tools/run.py --host mac|dgxspark|massedcomputemain --timeout SEC --name NAME [--light] -- CMD ...
    bin/film run ...                                  (the same)

Why (21 Nov 2026): runs started with nohup/& or a plain ssh had no timeout and hung 2-5 h unseen; lanes sat idle
waiting for them; one host ran 25 load. So a run here:
  - has a hard timeout, on the far side too (`timeout -k 30 SEC` runs the remote command; it holds if this Mac dies);
  - is killed and marked `stalled` when it prints nothing and uses under stall_cpu % CPU for stall_minutes;
  - is refused (exit 3) when the host's 5-minute load + the cpus of runs it started in the last 5 minutes + --cpus would pass max_load (--host auto: the freest host; --wait: queue);
    (tools/hosts.yaml); --light runs do not count as heavy;
  - writes out/runs/NAME.json (host, pids, start, last output, state running/done/failed/timeout/stalled) and its
    output to out/runs/NAME.log; ~/.film-runs/NAME.json points at it so tools/runs.py sees every worktree's runs.
A remote run first syncs this checkout: rsync -a --delete --exclude .git --exclude out . HOST:~/film-check/NAME/,
then runs CMD there in the venv ~/film-check/venv. Exit code: CMD's, 124 timeout, 125 stalled, 3 refused.
"""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import collections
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
HOSTS_FILE = Path(os.environ.get("FILM_HOSTS", ROOT / "tools" / "hosts.yaml"))
RUNS = Path(os.environ.get("FILM_RUNS_DIR", ROOT / "out" / "runs"))
INDEX = Path(os.environ.get("FILM_RUNS_INDEX", Path.home() / ".film-runs"))
REFUSED, TIMEOUT_RC, STALLED_RC = 3, 124, 125
# A runner that is told to stop (SIGTERM/INT/HUP) kills its remote job first, within REMOTE_KILL_S, then exits; a parent
# killing a tree that holds a runner waits up to CHILD_GRACE for it before KILL (22 Nov, P1: the parent's KILL came 3 s
# after its TERM, before the child's ssh kill ran, and the remote jobs ran on as orphans).
REMOTE_KILL_S, CHILD_GRACE = 12, 20
LOAD_TTL = 8           # seconds a remote host's measured load is reused by other runners (INDEX/.load/HOST)
RUNNER_ARG = re.compile(r"(^|/)tools/run\.py(\s|$)")


def load_hosts(path: Path = None) -> tuple[dict, dict]:
    d = yaml.safe_load(Path(path or HOSTS_FILE).read_text())
    base = d.get("defaults") or {}
    return base, {n: {**base, **(c or {}), "name": n} for n, c in (d.get("hosts") or {}).items()}


def sh(cfg: dict, script: str, timeout: float = 30) -> subprocess.CompletedProcess:
    """Run a short shell script on the host (never a job: that is run())."""
    # bash on the far side too: massedcomputemain's login shell is zsh, which does not split an unquoted $P, so the
    # kill scripts' `kill -- -$R $P` killed only the group, never the listed descendants
    cmd = ["bash", "-c", script] if not cfg.get("ssh") else \
        ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", cfg["ssh"], f"bash -c {shlex.quote(script)}"]
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def load5(cfg: dict) -> float:
    fake = os.environ.get("FILM_LOAD_OVERRIDE")              # tests: {"host": load} instead of measuring
    if fake:
        return float(json.loads(fake)[cfg["name"]])
    # the 1-minute load: the 5-minute one stayed at 16 for minutes after a suite ended on a host at 5 (22 Nov, J9b).
    # Runs we start are counted by reserved() until the load shows them, so the shorter average is safe.
    if not cfg.get("ssh"):
        return os.getloadavg()[0]
    # one ssh per host per LOAD_TTL seconds, shared by every waiting runner (P2: 30 queued runs polling every few
    # seconds would each open an ssh to every host); recently started runs are counted by reserved() meanwhile
    f = INDEX / ".load" / cfg["name"]
    try:
        if time.time() - f.stat().st_mtime < LOAD_TTL:
            return float(f.read_text())
    except (OSError, ValueError):
        pass
    r = sh(cfg, "cat /proc/loadavg")
    ld = float(r.stdout.split()[0])
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(f".{os.getpid()}")
        tmp.write_text(str(ld))
        tmp.replace(f)
    except OSError:
        pass
    return ld


def secs(t: str) -> float:
    """ps time/etime: [[dd-]hh:]mm:ss[.xx] -> seconds."""
    days, _, t = t.strip().rpartition("-")
    parts = [float(p) for p in t.split(":")]
    s = sum(v * 60 ** i for i, v in enumerate(reversed(parts)))
    return s + (int(days) * 86400 if days else 0)


PS = "ps -eo pid=,ppid=,pgid=,etime=,time=,pcpu=,args="


def parse_ps(text: str) -> list[dict]:
    rows = []
    for line in text.splitlines():
        f = line.split(None, 6)
        if len(f) < 6 or not f[0].isdigit():
            continue
        rows.append({"pid": int(f[0]), "ppid": int(f[1]), "pgid": int(f[2]), "age": secs(f[3]), "cpu_s": secs(f[4]),
                     "pcpu": float(f[5]), "args": f[6] if len(f) > 6 else ""})
    return rows


def run_cpu(rows, root, seen):
    """CPU seconds of every process the run has had, each at the most it was seen with: a child that exits keeps its
    seconds. A sum over the live processes only fell when xdist's test processes ended (-516 %), and a busy suite read
    as idle and was killed as stalled (22 Nov, gaps J7). `seen` (pid -> seconds) carries over between samples."""
    for r in tree(rows, root):
        seen[r["pid"]] = max(seen.get(r["pid"], 0.0), r["cpu_s"])
    return sum(seen.values())


def ps(cfg: dict) -> list[dict]:
    return parse_ps(sh(cfg, PS).stdout)


def tree(rows: list[dict], root: int) -> list[dict]:
    """root's process and all its descendants (by parent, so a browser in its own process group still counts)."""
    kids = collections.defaultdict(list)
    for r in rows:
        kids[r["ppid"]].append(r)
    out, todo = [], [r for r in rows if r["pid"] == root]
    while todo:
        r = todo.pop()
        out.append(r)
        todo += kids[r["pid"]]
    return out


def alive(pid) -> bool:
    try:
        os.kill(int(pid), 0)
        return True
    except (OSError, TypeError, ValueError):
        return False


def records() -> list[dict]:
    """Every run record this Mac knows (the shared index, plus this checkout's out/runs)."""
    seen, out = set(), []
    for d in (INDEX, RUNS):
        for p in sorted(d.glob("*.json")) if d.is_dir() else ():
            try:
                rp = p.resolve(strict=True)
            except OSError:
                p.unlink(missing_ok=True)          # a dangling pointer: its worktree is gone
                continue
            if rp in seen:
                continue
            seen.add(rp)
            try:
                out.append(json.loads(rp.read_text()) | {"_file": str(rp)})
            except (OSError, ValueError):
                pass
    return out


def is_live(rec: dict) -> bool:
    return rec.get("state") == "running" and alive(rec.get("runner_pid"))


@contextlib.contextmanager
def admit_lock():
    """One admission at a time across every worktree on this machine: choosing a host and recording the reservation are
    one step. 22 Nov: stage 2 started 9 jobs in the same second; each saw dgxspark free before any had written its
    record, so all 9 went there (load 53 on 20 cores). J9c"""
    INDEX.mkdir(parents=True, exist_ok=True)
    with open(INDEX / ".admit.lock", "w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def write(rec: dict):
    RUNS.mkdir(parents=True, exist_ok=True)
    f = RUNS / f"{rec['name']}.json"
    tmp = f.with_suffix(f".{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps({k: v for k, v in rec.items() if not k.startswith("_")}, indent=1))
    tmp.replace(f)
    try:
        INDEX.mkdir(parents=True, exist_ok=True)
        link = INDEX / f.name
        if not (link.is_symlink() and link.resolve() == f.resolve()):
            link.unlink(missing_ok=True)
            link.symlink_to(f.resolve())
    except OSError:
        pass


def reserved(cfg: dict) -> float:
    """CPUs promised to our live runs that started under 5 minutes ago: the 5-minute load does not show them yet, so
    three runs admitted in the same minute no longer all see the same idle host (22 Nov: every host at its cap)."""
    now = time.time()
    return sum(float(r.get("cpus", 2)) for r in records()
               if r.get("host") == cfg["name"] and is_live(r) and now - float(r.get("start", now)) < 300)


def free(cfg: dict) -> float:
    """CPUs left under max_load: cap - 5-minute load - reserved. Raises when the load cannot be read."""
    return float(cfg["max_load"]) - load5(cfg) - reserved(cfg)


def refuse(cfg: dict, name: str, heavy: bool, cpus: float = 2) -> str | None:
    """Why this run may not start now, or None. A run is admitted by the CPUs it asks for (--cpus), not by a count:
    a 20-core host at load 8 was refusing runs because two were live (22 Nov)."""
    for r in records():
        if r.get("name") == name and is_live(r):
            return f"a run named {name} is live (runner pid {r['runner_pid']}, {r.get('_file')})"
    try:
        ld = load5(cfg)
        left = float(cfg["max_load"]) - ld - reserved(cfg)
    except Exception as e:                                  # noqa: BLE001  a load we cannot read is not a pass
        return f"could not read {cfg['name']}'s load (NOT VERIFIED): {e}"
    cap = float(cfg["max_load"])
    if not heavy:
        # a light run (--light: the runner's own bookkeeping, a parent waiting on children) has its own, higher cap:
        # a Mac at load 15 refused `bin/film preflight` itself, though it uses no CPU (P4)
        cap = float(cfg.get("max_load_light", cap))
        left += cap - float(cfg["max_load"])
    if ld > cap:
        return (f"{cfg['name']}'s 5-minute load is {ld:.1f}, over its {'light ' if not heavy else ''}cap {cap:g} "
                f"(tools/hosts.yaml): wait or use another host")
    if cpus > left:
        return (f"{cfg['name']} has {left:.1f} cpus free under its cap {cfg['max_load']} (load {ld:.1f} + recently started runs); "
                f"this run asks for {cpus:g} (--cpus): use --host auto, --wait, or fewer workers")
    if heavy:
        live = [r["name"] for r in records() if r.get("host") == cfg["name"] and r.get("heavy", True) and is_live(r)]
        if len(live) >= int(cfg["max_heavy"]):
            return f"{cfg['name']} already has {len(live)} heavy runs ({', '.join(live)}); its cap is {cfg['max_heavy']}"
    return None


def kill_tree(cfg: dict, root: int, grace: float = 3, child_grace: float | None = None, timeout: float | None = None):
    """TERM then KILL root's process group and every descendant (local or over ssh). Locally, a guarded runner
    (tools/run.py) in the tree gets up to child_grace (CHILD_GRACE) after the TERM to kill its own remote job before the
    KILL: killing it after `grace` (3 s) left its far-side job running (P1). Remote: the ssh call is bounded by
    `timeout` (default 30 + grace)."""
    if not cfg.get("ssh"):
        rows = tree(parse_ps(subprocess.run(PS.split(), capture_output=True, text=True).stdout), root)
        pids = [r["pid"] for r in rows]
        runners = [r["pid"] for r in rows if r["pid"] != os.getpid() and RUNNER_ARG.search(r["args"])]
        for sig in (signal.SIGTERM, signal.SIGKILL):
            for fn, arg in [(os.killpg, root)] + [(os.kill, p) for p in pids]:
                try:
                    fn(arg, sig)
                except OSError:
                    pass
            if sig == signal.SIGTERM:
                time.sleep(grace)
                end = time.time() + max(0.0, (CHILD_GRACE if child_grace is None else child_grace) - grace)
                while runners and time.time() < end and any(alive(p) for p in runners):
                    time.sleep(0.1)
        return
    # membership by `in`, never by reading s[x]: reading s[x] in awk creates the element, so the old test put every
    # parent pid (1, 0, sshd, login shells, other lanes' parents) in the kill list (22 Nov, P1b: it killed sessions)
    script = (f"R={root}; P=$(ps -eo pid=,ppid= | awk -v r=$R 'BEGIN{{s[r]=1}} {{p[$1]=$2}} END{{c=1; while(c){{c=0; "
              f"for(i in p) if((p[i] in s) && !(i in s)){{s[i]=1;c=1}}}} for(i in s) print i}}'); "
              f"kill -TERM -- -$R $P 2>/dev/null; sleep {grace}; kill -KILL -- -$R $P 2>/dev/null; true")
    try:
        sh(cfg, script, timeout=timeout or 30 + grace)
    except Exception:                                       # noqa: BLE001
        pass


PRIORITY_POLL = 4      # seconds between admission tries of a --priority run (a plain run: 30)
QUEUE_MAX_AGE = 7200   # a queue entry older than this is ignored (its runner should have left it)


def queue_dir() -> Path:
    return INDEX / ".queue"


def queue_join(a):
    """Say this run is waiting, with its priority (INDEX/.queue/NAME.json): a lower-priority run lets it start first."""
    try:
        queue_dir().mkdir(parents=True, exist_ok=True)
        f = queue_dir() / f"{a.name}.json"
        if not f.exists():
            f.write_text(json.dumps({"name": a.name, "pid": os.getpid(), "priority": a.priority, "host": a.host,
                                     "since": time.time()}))
    except OSError:
        pass


def queue_leave(name: str):
    try:
        (queue_dir() / f"{name}.json").unlink(missing_ok=True)
    except OSError:
        pass


def ahead(a) -> str | None:
    """Why this run must let others go first: live queued runs of a higher --priority that could take the same host.
    22 Nov (P2): preflight's one-minute checks queued 2850 s in all behind other lanes' 15-40 minute jobs; with a
    priority they take the next free cpus, within the same caps."""
    if not queue_dir().is_dir():
        return None
    now, first = time.time(), []
    for f in queue_dir().glob("*.json"):
        try:
            q = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        if q.get("name") == a.name or now - float(q.get("since", 0)) > QUEUE_MAX_AGE or not alive(q.get("pid")):
            continue
        if float(q.get("priority", 0)) <= a.priority:
            continue
        if a.host != "auto" and q.get("host") not in ("auto", a.host):
            continue
        first.append(q["name"])
    if not first:
        return None
    return f"{len(first)} higher-priority runs queued ({', '.join(sorted(first)[:4])}): they start first"


def kill_dir_script(rd: str, grace: float = 1) -> str:
    """A far-side script that kills every process group with a process working in, or started for, the run folder rd
    (Linux /proc): the remote job of a run whose process group is unknown (its runner died before the header came) or
    whose runner is gone (tools/runs.py --kill-stale). Only rd's processes: rd is <remote_root>/<run name>; never the
    script's own group."""
    return (f'D="{rd}"; B="${{D##*/}}"; ME=$(ps -o pgid= -p $$ | tr -d " "); G=""; '
            'for p in /proc/[0-9]*; do i=${p#/proc/}; c=$(readlink $p/cwd 2>/dev/null); '
            'a=$(cat $p/cmdline 2>/dev/null | tr "\\0" " "); '
            'case "$c/" in "$D"/*) ;; *) case "$a" in *"/$B\\""*|*"/$B/"*|*"/$B") ;; *) continue;; esac;; esac; '
            'g=$(ps -o pgid= -p $i 2>/dev/null | tr -d " "); [ -n "$g" ] && [ "$g" != "$ME" ] && G="$G $g"; done; '
            'G=$(echo $G | tr " " "\\n" | sort -u); echo "KILLED_GROUPS $G"; '
            f'for g in $G; do kill -TERM -- -$g 2>/dev/null; done; [ -n "$G" ] && sleep {grace}; '
            'for g in $G; do kill -KILL -- -$g 2>/dev/null; done; true')


def kill_remote(cfg: dict, rec: dict) -> str:
    """Kill a remote run's far-side job, bounded by REMOTE_KILL_S: by its process group when known, else by its folder."""
    if rec.get("pgid"):
        kill_tree(cfg, rec["pgid"], grace=1, timeout=REMOTE_KILL_S)
        return f"group {rec['pgid']}"
    if rec.get("remote_dir"):
        try:
            sh(cfg, kill_dir_script(rec["remote_dir"]), timeout=REMOTE_KILL_S)
        except Exception:                                   # noqa: BLE001
            pass
        return f"folder {rec['remote_dir']}"
    return "nothing started"


def remote_inner(cfg: dict, rd: str, timeout: float, cmd: str) -> str:
    """The far side of a remote run: its checkout, the venv, the host's shared film cache, the far-side timeout."""
    venv = cfg["remote_venv"].replace("~", "$HOME", 1)
    # one film cache per host, shared by every run there (keys are content hashes, writes are atomic): a run's own
    # synced checkout always started cold, so every remote test job paid each film's full boot again (22 Nov, J9d)
    cache = f'{cfg["remote_root"]}/film-cache'.replace("~", "$HOME", 1)
    return (f'echo __PGID__ $$; cd "{rd}" && . "{venv}/bin/activate" && export FILM_CACHE_DIR="${{FILM_CACHE_DIR:-{cache}}}" && '
            f"exec timeout -k 30 {int(timeout)} bash -c {shlex.quote(cmd)}")


def local_env(cfg: dict) -> dict:
    """A local run's environment: the host's shared film cache (hosts.yaml `cache_dir`) unless FILM_CACHE_DIR is set.
    Each worktree's out/film-cache started cold, so a preflight from a new worktree measured every film's cut again on
    the Mac (park-day's measured cut: minutes), while the remote hosts already share one cache per host (J9d, P2)."""
    env = dict(os.environ)
    if not cfg.get("ssh") and cfg.get("cache_dir") and not env.get("FILM_CACHE_DIR"):
        env["FILM_CACHE_DIR"] = os.path.expanduser(str(cfg["cache_dir"]))
    return env


def uncommitted(root: Path) -> list:
    """The checkout's tracked files with changes not committed, as the run is about to read them ([] outside git).
    A run reads the files as they are when it STARTS (the rsync, or the local command), which with --wait can be minutes
    after it was asked for: lane lbcasc's least-bad run synced src/edit.js while the lane had it switched off by hand for
    a 20-second mutation check, and measured that (22 Nov, docs/gaps.md CK3). The list goes in the run's record and on stderr."""
    try:
        r = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no"],
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return []
    return sorted(line[3:] for line in r.stdout.splitlines() if line.strip()) if r.returncode == 0 else []


def remote_dir(cfg: dict, name: str) -> str:
    return f"{cfg['remote_root']}/{name}".replace("~", "$HOME", 1)


class PgidStripper:
    """Strip the remote runner's `__PGID__ <pid>\\n` header from a byte stream without losing any output line,
    even when chunks split inside the header, an SSH notice precedes it, or EOF arrives without a trailing newline
    (docs/gaps.md P-B3)."""

    PREFIX = b"__PGID__ "

    def __init__(self, on_pgid):
        self._on_pgid = on_pgid
        self._done = False
        self._buf = b""

    def feed(self, chunk: bytes) -> bytes:
        if self._done or not chunk:
            return chunk
        data = self._buf + chunk
        self._buf = b""
        out = []
        while data:
            if self._done:
                out.append(data)
                break
            nl = data.find(b"\n")
            if nl != -1:
                line, data = data[:nl + 1], data[nl + 1:]
                if line.startswith(self.PREFIX):
                    parts = line.split()
                    if len(parts) >= 2 and parts[1].isdigit():
                        self._done = True
                        self._on_pgid(int(parts[1]))
                        continue
                out.append(line)
            else:
                # Hold a partial line only while it could still be `__PGID__ <pid>\n` (so progress dots stream live).
                if (self.PREFIX.startswith(data) or data.startswith(self.PREFIX)) and len(data) < 200:
                    self._buf = data
                else:
                    out.append(data)
                break
        return b"".join(out)

    def flush(self) -> bytes:
        rem, self._buf = self._buf, b""
        return rem


def run(a) -> int:
    _, hosts = load_hosts()
    cpus = 0.0 if a.light else float(a.cpus)
    if a.host != "auto" and a.host not in hosts:
        print(f"unknown host {a.host}: one of {', '.join(hosts)} (tools/hosts.yaml)", file=sys.stderr)
        return REFUSED
    if not re.fullmatch(r"[A-Za-z0-9._-]+", a.name):
        print(f"--name {a.name!r}: letters, digits, . _ - only", file=sys.stderr)
        return REFUSED
    t_start = time.time()
    deadline = t_start + float(a.wait or 0)
    # a priority run (preflight's short checks) asks again every few seconds; a plain one every 30 s
    poll = float(os.environ.get("FILM_WAIT_POLL") or (PRIORITY_POLL if a.priority > 0 else 30))
    prefer = a.prefer if a.prefer in hosts else None
    RUNS.mkdir(parents=True, exist_ok=True)
    try:
        while True:
            with admit_lock():
                first = ahead(a)
                if first:
                    host, why = None, first
                elif a.host == "auto":                       # the host with the most free cpus that admits the run
                    why, cands = {}, []
                    only = prefer if prefer and time.time() - t_start < float(a.prefer_wait) else None
                    for h, c in hosts.items():
                        if only and h != only:
                            why[h] = f"waiting up to {a.prefer_wait:g}s for {only} (--prefer: its cache is warm)"
                            continue
                        why[h] = refuse(c, a.name, not a.light, cpus)
                        if why[h] is None:
                            cands.append((h == prefer, free(c), h))
                    host = max(cands)[2] if cands else None
                    why = None if host else "no host admits it: " + "; ".join(f"{h}: {w}" for h, w in why.items())
                else:
                    host, why = a.host, refuse(hosts[a.host], a.name, not a.light, cpus)
                if not why:                                  # the reservation, written before the lock is let go
                    write({"name": a.name, "host": host, "runner_pid": os.getpid(), "heavy": not a.light, "cpus": cpus,
                           "start": time.time(), "last_output": time.time(), "state": "running", "state_note": "admitted",
                           "timeout": a.timeout, "priority": a.priority})
                    queue_leave(a.name)
                elif time.time() + poll <= deadline:
                    queue_join(a)                            # seen by lower-priority runs, which let it go first
            if not why or time.time() + poll > deadline:
                break
            print(f"waiting: {why}", file=sys.stderr, flush=True)
            time.sleep(poll)
    finally:
        queue_leave(a.name)
    if why:
        print(f"REFUSED: {why}" + (f" (waited {a.wait:g}s)" if a.wait else ""), file=sys.stderr)
        return REFUSED
    a.host, cfg = host, hosts[host]
    # several words are quoted one by one (a path with a space, /Volumes/Mervin Praison, was split in two: 22 Nov, J9e);
    # one word is taken as a whole shell command line, as before
    cmd = shlex.join(a.cmd) if len(a.cmd) > 1 else a.cmd[0]
    stall_s = float(a.stall_minutes if a.stall_minutes is not None else cfg["stall_minutes"]) * 60
    stall_cpu = float(cfg["stall_cpu"])
    RUNS.mkdir(parents=True, exist_ok=True)
    log = RUNS / f"{a.name}.log"
    rec = {"name": a.name, "host": a.host, "cmd": cmd, "worktree": str(ROOT), "runner_pid": os.getpid(), "heavy": not a.light, "cpus": cpus,
           "timeout": a.timeout, "stall_minutes": stall_s / 60, "start": time.time(), "last_output": time.time(),
           "state": "running", "log": str(log)}
    dirty = uncommitted(Path(a.cwd or ROOT) if not cfg.get("ssh") else ROOT)
    if dirty:                                                # what the run reads is not a commit: say so where it is read back
        rec["uncommitted"] = dirty
        note = (f"WARNING: run {a.name} reads uncommitted changes in {', '.join(dirty[:8])}"
                f"{' ...' if len(dirty) > 8 else ''} (not a commit: an edit in progress is measured too)\n")
        print(note, end="", file=sys.stderr, flush=True)    # not in the log: the log is the command's own output
    if cfg.get("ssh"):
        rd = remote_dir(cfg, a.name)
        rec["remote_dir"] = rd
        rec["state_note"] = "syncing"
        write(rec)
        # retry transient SSH handshake resets (MaxStartups burst when many parallel jobs sync at once)
        _TRANSIENT = ("kex_exchange_identification", "Connection reset", "unexpected end of file", "Connection closed by remote host")
        for attempt in range(3):
            mk = sh(cfg, f'mkdir -p "{rd}"')
            sync = subprocess.run(["rsync", "-a", "--delete", "--exclude", ".git", "--exclude", "out", f"{ROOT}/",
                                   f"{cfg['ssh']}:{rd.replace('$HOME/', '')}/"], capture_output=True, text=True, timeout=600) if mk.returncode == 0 else None
            err_txt = (mk.stderr + (sync.stderr if sync else ""))
            if mk.returncode == 0 and sync.returncode == 0:
                break
            if attempt < 2 and any(tok in err_txt for tok in _TRANSIENT):
                time.sleep(0.6 * (attempt + 1) + (os.getpid() % 5) * 0.15)
                continue
            rec.update(state="failed", end=time.time(), rc=REFUSED, state_note=f"sync failed: {err_txt[-300:]}")
            write(rec)
            print(f"FAILED: {rec['state_note']}", file=sys.stderr)
            return REFUSED
        inner = remote_inner(cfg, rd, a.timeout, cmd)
        argv = ["ssh", "-o", "BatchMode=yes", "-o", "ServerAliveInterval=30", "-o", "ServerAliveCountMax=4", cfg["ssh"],
                f"setsid -w bash -c {shlex.quote(inner)}"]
        cwd = ROOT
    else:
        argv, cwd = ["bash", "-c", cmd], Path(a.cwd or ROOT)
    rec.pop("state_note", None)
    proc = subprocess.Popen(argv, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True,
                            env=local_env(cfg))
    rec["pid"] = proc.pid
    if not cfg.get("ssh"):
        rec["pgid"] = proc.pid
    write(rec)
    print(f"run {a.name} on {a.host}: pid {proc.pid}, timeout {a.timeout}s, stall {stall_s / 60:g} min, log {log}", flush=True)

    last = {"t": time.time()}

    def pump():
        # any bytes count as output, not only whole lines: pytest -q prints a line of 72 dots, which can take longer
        # than stall_minutes to complete (a busy suite was killed as stalled that way, 22 Nov, gaps J7)
        fd = proc.stdout.fileno()

        def got_pgid(pid: int):
            rec["pgid"] = pid
            write(rec)                           # at once: a runner killed before its next poll still left it

        stripper = None if "pgid" in rec else PgidStripper(got_pgid)

        def emit(fh, data: bytes):
            if not data:
                return
            last["t"] = time.time()
            fh.write(data)
            fh.flush()
            sys.stdout.buffer.write(data)
            sys.stdout.flush()

        with log.open("ab") as fh:
            while True:
                chunk = os.read(fd, 65536)
                if not chunk:
                    if stripper is not None:
                        emit(fh, stripper.flush())
                    break
                if stripper is not None:
                    chunk = stripper.feed(chunk)
                emit(fh, chunk)

    th = threading.Thread(target=pump, daemon=True)
    th.start()
    stop = {"why": None, "remote_killed": None}

    def on_signal(sig, frame):
        # the far side first, here, before anything else: the parent that sent this TERM also TERMs our ssh client
        # (it is our descendant), so the loop below may only see ssh exit; and its KILL follows (P1)
        stop["why"] = stop["why"] or f"runner got signal {sig}"
        if cfg.get("ssh") and stop["remote_killed"] is None:
            stop["remote_killed"] = "killing"
            stop["remote_killed"] = kill_remote(cfg, rec)

    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(s, on_signal)

    samples = collections.deque()           # (time, cpu seconds of the run's tree)
    seen = {}                               # pid -> the most CPU seconds seen for it
    poll = a.poll if a.poll else (30.0 if cfg.get("ssh") else 2.0)
    next_poll = 0.0
    state, rc = None, None
    while True:
        rc = proc.poll()
        if rc is not None:
            break
        now = time.time()
        if stop["why"]:
            state = "failed"
        elif now - rec["start"] > a.timeout + (60 if cfg.get("ssh") else 0):
            state = "timeout"                # remote: its own `timeout` should have fired first; this is the backstop
        elif now >= next_poll:
            next_poll = now + poll
            root = rec.get("pgid")
            try:
                rows = ps(cfg) if cfg.get("ssh") else parse_ps(subprocess.run(PS.split(), capture_output=True, text=True).stdout)
                cpu = run_cpu(rows, root, seen) if root else None
            except Exception:                # noqa: BLE001  a missed sample is not a stall
                cpu = None
            if cpu is not None:
                samples.append((now, cpu))
                rec["cpu_s"] = cpu
            while len(samples) > 1 and samples[1][0] <= now - stall_s:
                samples.popleft()
            rec["last_output"] = last["t"]
            write(rec)
            if now - last["t"] >= stall_s and len(samples) > 1 and samples[0][0] <= now - stall_s + poll:
                t0, c0 = samples[0]
                pct = 100 * (samples[-1][1] - c0) / max(now - t0, 1e-6)
                if pct < stall_cpu:
                    state = "stalled"
                    rec["stall_cpu_pct"] = round(pct, 2)
        if state:
            if cfg.get("ssh") and stop["remote_killed"] is None:
                stop["remote_killed"] = kill_remote(cfg, rec)   # the far side first: killing ssh alone leaves it running
            kill_tree({"name": "mac"}, proc.pid)
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                pass
            break
        time.sleep(0.2)
    th.join(timeout=5)
    rc = proc.returncode if proc.returncode is not None else -9
    if state is None:
        state = "done" if rc == 0 else ("timeout" if rc == TIMEOUT_RC and cfg.get("ssh") else "failed")
    rec.update(state=state, rc=rc, end=time.time(), last_output=last["t"])
    if stop["why"]:
        rec["state_note"] = stop["why"] + (f"; remote job killed ({stop['remote_killed']})" if stop["remote_killed"] else "")
    write(rec)
    print(f"run {a.name}: {state} (rc {rc}) after {rec['end'] - rec['start']:.0f}s", flush=True)
    return {"done": 0, "timeout": TIMEOUT_RC, "stalled": STALLED_RC}.get(state, rc if rc else 1)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--host", required=True, help="a host in tools/hosts.yaml, or auto: the one with the most free cpus")
    ap.add_argument("--cpus", type=float, default=2, help="cpus the run needs (pytest -n N: about N); admitted only "
                    "when the host's load + recently started runs + this stays under max_load")
    ap.add_argument("--wait", type=float, default=0, help="seconds to keep retrying a refused start (queue, not a retry loop)")
    ap.add_argument("--timeout", type=float, required=True, help="seconds; the run is killed after this")
    ap.add_argument("--name", required=True, help="the run's name: out/runs/NAME.json, remote ~/film-check/NAME")
    ap.add_argument("--stall-minutes", type=float, help="override the host's stall_minutes")
    ap.add_argument("--light", action="store_true", help="not a heavy run (does not count against max_heavy; judged "
                    "against the host's max_load_light)")
    ap.add_argument("--priority", type=float, default=0, help="queued runs of a higher priority start first (preflight's "
                    "short checks: 10); a priority run also asks every few seconds instead of every 30")
    ap.add_argument("--prefer", help="with --host auto: the host to take when it admits the run (its cache is warm)")
    ap.add_argument("--prefer-wait", type=float, default=0, help="seconds to wait for --prefer's host before any other")
    ap.add_argument("--cwd", help="local runs: the folder to run in (default: this checkout)")
    ap.add_argument("--poll", type=float, help="seconds between CPU samples (default 2 local, 30 remote)")
    ap.add_argument("cmd", nargs=argparse.REMAINDER)
    a = ap.parse_args(argv)
    if a.cmd and a.cmd[0] == "--":
        a.cmd = a.cmd[1:]
    if not a.cmd:
        ap.error("give the command after --")
    return run(a)


if __name__ == "__main__":
    sys.exit(main())
