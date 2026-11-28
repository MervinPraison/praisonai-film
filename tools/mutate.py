#!/usr/bin/env python3
"""Mutation runner: switch one rule of the film engine off, run that rule's own tests, and expect them to fail.

    python3 tools/mutate.py --list                 # every mutation, its gaps row and its tests
    python3 tools/mutate.py --check                # every pattern still found exactly once (no test run)
    python3 tools/mutate.py 1b "6b follow" 7       # run these (an id exactly, or the start of a name with a space)
    python3 tools/mutate.py                        # run them all (hours: picture tests take 5-20 min each)
    python3 tools/mutate.py --changed-since main   # only those whose patterns are in files changed since main

A rule that its test does not catch is a rule that could stop working unseen (docs/gaps.md R1). This file lives in
the repo because the first runner lived in a temporary folder and was lost with it.

Safety (docs/gaps.md R6): one run at a time (the lock file .mutate.lock); refuses to start while src/ or bin/ has
uncommitted changes; each mutation is undone by writing back the exact bytes saved before its edit (not git: a remote
run's synced copy has no .git), and the run stops when a target file's bytes differ from the run's start; restored after
every mutation, on Ctrl-C and on SIGTERM too.

Verdicts: CAUGHT (a test failed for a reason other than a browser timeout), MISSED (every test passed: the rule is not
measured; fix the test so it measures behaviour), VOID (the only failures were browser screenshot timeouts, R5, which
say nothing about the rule: the mutation is re-run once alone with fewer workers, and VOID if it times out again),
SKIP (a pattern is no longer in the source: update the mutation). Results are appended to out/mutate/results.jsonl.
A CAUGHT counts only while the same tests pass unmutated at the same commit (the full suite, or --baseline).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / ".mutate.lock"
LOG = ROOT / "out" / "mutate" / "results.jsonl"
ENGINE = ("src/", "bin/", "tools/", "render/", "praisonai_motion/")   # what a mutation may edit; restored from git after each

MUTATIONS_DIR = ROOT / "tools" / "mutations"


def mutation_rows(folder: Path = MUTATIONS_DIR) -> list:
    """Every entry of every tools/mutations/<area>.yaml, as one list (files by name, entries in file order). One file per
    area (the gaps id prefix: p.yaml, w.yaml ...) so lanes adding mutations no longer conflict on one shared file."""
    rows = []
    for f in sorted(Path(folder).glob("*.yaml")):
        got = yaml.safe_load(f.read_text()) or []
        if not isinstance(got, list):
            raise SystemExit(f"{f}: must be a list of mutations")
        rows += got
    return rows


def load_mutations(folder: Path = MUTATIONS_DIR) -> list:
    """[(name, gaps rows, [(file, old, new)], pytest -k)] from tools/mutations/*.yaml (adding a mutation is a YAML entry)."""
    rows = mutation_rows(folder)
    out = []
    for r in rows:
        name = r["name"]
        out.append((name, str(r.get("gaps", "")), [(e["file"], e["old"], e["new"]) for e in r["edits"]], r["k"]))
    return out


MUTATIONS = load_mutations()

# failures of the machine, not of the rule: a browser timeout (R5) and a full disk (H7 at 231268c was "caught" by
# OSError: [Errno 28] No space left on device)
TIMEOUT_RE = re.compile(r"TimeoutError|Timeout \d+ms exceeded|No space left on device")


def git(*args, **kw):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, **kw)


def head():
    return git("rev-parse", "--short", "HEAD").stdout.strip()


def take_lock():
    try:
        fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        pid = LOCK.read_text().strip()
        alive = pid.isdigit() and subprocess.run(["kill", "-0", pid], capture_output=True).returncode == 0
        if alive:
            sys.exit(f"another mutation run (pid {pid}) holds {LOCK}: wait for it")
        sys.exit(f"{LOCK} is left by pid {pid}, which is not running: check `git status` (src/ and bin/ must be clean), "
                 f"then delete the lock and start again")
    os.write(fd, str(os.getpid()).encode())
    os.close(fd)


def dirty_engine():
    return git("status", "--porcelain", "--", *ENGINE).stdout.strip()


def restore(saved: dict):
    """Put each file back to the exact bytes saved before it was edited (not git: a remote run's synced copy has no .git,
    and `git checkout` there failed silently, leaving one mutation's edit in place for the next; docs/gaps.md M12).
    -> the files that could not be restored (also printed)."""
    bad = []
    for f, data in sorted(saved.items()):
        p = ROOT / f
        try:
            p.write_bytes(data)
            ok = p.read_bytes() == data
        except OSError as e:
            ok = False
            print(f"!! could not restore {f}: {e}", flush=True)
        if not ok:
            bad.append(f)
            print(f"!! {f} is not back to its original bytes", flush=True)
    return bad


def apply(reps):
    """Apply every replacement; -> ({file: original bytes}, problem or None). A pattern must be found exactly once. The
    original bytes are saved before the file's first edit, so restore() undoes exactly this mutation, git or no git."""
    saved = {}
    for f, old, new in reps:
        if not f.startswith(ENGINE) or f == "tools/mutate.py":
            return saved, f"{f}: mutations may only touch {', '.join(ENGINE)} (never tools/mutate.py)"
        p = ROOT / f
        raw = p.read_bytes()
        cur = raw.decode()
        n = cur.count(old)
        if n != 1:
            return saved, f"{f}: pattern found {n} times: {old[:70]}"
        saved.setdefault(f, raw)
        p.write_text(cur.replace(old, new, 1))
    return saved, None


def snapshot(chosen) -> dict:
    """{file: bytes} of every file the chosen mutations edit, at the start of the run."""
    return {f: (ROOT / f).read_bytes() for _, _, reps, _ in chosen for f, _, _ in reps if (ROOT / f).is_file()}


def drifted(snap: dict) -> list:
    """Files whose bytes differ from the run's start: a mutation left in place (or an edit made during the run)."""
    return sorted(f for f, data in snap.items() if not (ROOT / f).is_file() or (ROOT / f).read_bytes() != data)


def run_tests(k, workers, timeout):
    lanes = sorted(str(p.relative_to(ROOT)) for p in (ROOT / "tests").glob("test_film_*.py"))   # a lane's own test file (tests/test_film_cams.py, ...)
    files = ["tests/test_film.py", *lanes]
    if "::" in k and k.split("::")[0].endswith(".py"):     # WT + k: that test file only (tests/test_worlds.py)
        f, k = k.split("::", 1)
        files = [f]
    cmd = [sys.executable, "-m", "pytest", *files, "-q", "-p", "no:cacheprovider", "-rfE", "-k", k]
    if workers > 1:
        cmd += ["-n", str(workers)]
    t0 = time.time()
    proc = subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    try:
        out, _ = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        out, _ = proc.communicate()
        return None, out, time.time() - t0
    return proc.returncode, out, time.time() - t0


def judge(rc, out):
    """-> (verdict, the failing summary lines)."""
    lines = out.splitlines()
    last = next((l for l in reversed(lines) if l.strip()), "?")
    fails = [l for l in lines if l.startswith(("FAILED ", "ERROR "))]
    if rc is None:
        return "VOID", ["the test run hit the runner's own timeout"]
    if rc == 0:
        return "MISSED", [last]
    if rc == 5 or "no tests ran" in last or " deselected" in last and "passed" not in last and "failed" not in last and "error" not in last:
        return "SKIP", [f"no test matched: {last}"]
    # each failed test's own report ("_____ test_name[param] _____" up to the next header): the summary line is cut to
    # the terminal's width, and a long test id leaves no room for the reason, so a browser timeout read off the summary
    # alone was judged CAUGHT (H16 at 9d1d624: both failures were Page.goto timeouts)
    sections, cur = {}, None
    for l in lines:
        h = re.match(r"^_+ (\S.*?) _+$", l)                   # a long name leaves a single "_" each side
        if h:
            cur = h.group(1).split()[-1]                        # "ERROR at setup of test_x[1]" -> test_x[1]
            sections[cur] = []
        elif re.match(r"^={3,}", l):
            cur = None
        elif cur is not None:
            sections[cur].append(l)
    timed_out = lambda l: TIMEOUT_RE.search(l) or any(TIMEOUT_RE.search(x) for x in sections.get(l.split(" - ")[0].split("::")[-1].strip(), ()))
    real = [l for l in fails if not timed_out(l)]
    if fails and not real:
        return "VOID", fails
    first_e = next((l.strip() for l in lines if re.match(r"^E\s+\S", l) and not TIMEOUT_RE.search(l)
                    and not re.match(r"^E\s+(Call log:|- )", l)), "")
    if not fails:                                                          # a failure pytest did not summarise (a crash)
        return "CAUGHT", [last] + ([first_e] if first_e else [])
    return "CAUGHT", real + ([first_e] if first_e else [])


def changed_files(rev: str) -> set:
    """Files changed since rev: committed, staged, unstaged and untracked."""
    out = set(git("diff", "--name-only", rev).stdout.split())
    return out | set(git("ls-files", "--others", "--exclude-standard").stdout.split())


def by_change(chosen: list, changed: set) -> list:
    """The mutations with a pattern in a changed file (a rule's code, or bin/film's measured check of it)."""
    return [m for m in chosen if any(f in changed for f, _, _ in m[2])]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("names", nargs="*", help="mutations to run: an id (1, 1b, 7m) or the start of a name with a space (\"6 follow\"); all when none")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--check", action="store_true", help="only check every pattern is found exactly once")
    ap.add_argument("-n", "--workers", type=int, default=6)
    ap.add_argument("--timeout", type=int, default=5400, help="seconds for one mutation's tests")
    ap.add_argument("-k", dest="k", help="run these tests instead of each mutation's own (a quick look; not a record)")
    ap.add_argument("--baseline", action="store_true", help="first run each mutation's tests unmutated; they must pass")
    ap.add_argument("--changed-since", metavar="REV", help="only mutations whose patterns are in files changed since REV")
    a = ap.parse_args()

    picked = lambda name, n: n == name.split()[0] or (" " in n and name.startswith(n))   # "1" is 1 only; "6 follow" by its start
    chosen = [m for m in MUTATIONS if not a.names or any(picked(m[0], n) for n in a.names)]
    if a.names and not chosen:
        sys.exit(f"no mutation starts with {a.names}: see --list")
    if a.changed_since:
        changed = changed_files(a.changed_since)
        n0, chosen = len(chosen), by_change(chosen, changed)
        print(f"--changed-since {a.changed_since}: {len(chosen)} of {n0} mutations have a pattern in a changed file "
              f"({', '.join(sorted(f for f in changed if f.startswith(('src/', 'bin/')))) or 'no src/ or bin/ file changed'})", flush=True)
        if not chosen:
            return 0
    if a.list:
        for name, rows, reps, k in chosen:
            print(f"{name:48s} {rows:6s} -k {k}   ({', '.join(sorted({f for f, _, _ in reps}))})")
        return 0
    if a.check:
        bad = 0
        for name, rows, reps, k in chosen:
            for f, old, _ in reps:
                n = (ROOT / f).read_text().count(old)
                if n != 1:
                    bad += 1
                    print(f"{name}: {f}: found {n} times: {old[:70]}")
        print(f"{len(chosen)} mutations, {bad} patterns not found exactly once")
        return 1 if bad else 0

    take_lock()
    touched: dict = {}

    def stop(sig, frame):
        raise KeyboardInterrupt(f"signal {sig}")

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGHUP, stop)
    try:
        if dirty_engine():
            sys.exit("src/ or bin/ has uncommitted changes: commit them first (each mutation is undone from git)\n" + dirty_engine())
        commit = head()
        snap = snapshot(chosen)              # each mutation must start from these bytes (a git-less remote copy too)
        LOG.parent.mkdir(parents=True, exist_ok=True)
        results = []
        for name, rows, reps, k in chosen:
            k = a.k or k
            left = drifted(snap)
            if left:
                sys.exit(f"!! {', '.join(left)} differ from the start of the run: a mutation was not undone; stopping before {name}")
            if a.baseline:
                rc, out, secs = run_tests(k, a.workers, a.timeout)
                if rc != 0:
                    print(f"BASELINE FAILS {name} [-k {k}]: the tests fail unmutated, so nothing can be judged", flush=True)
                    results.append((name, rows, "VOID", ["baseline fails"], 0, k))
                    continue
            touched, problem = apply(reps)
            try:
                if problem:
                    verdict, why, secs = "SKIP", [problem], 0
                else:
                    rc, out, secs = run_tests(k, a.workers, a.timeout)
                    verdict, why = judge(rc, out)
                    if verdict == "VOID" and a.workers > 1:                # R5: a timeout is not a catch; once more, alone
                        print(f"  {name}: only browser timeouts; re-running alone with 2 workers", flush=True)
                        rc, out, secs2 = run_tests(k, 2, a.timeout)
                        secs += secs2
                        verdict, why = judge(rc, out)
            finally:
                restore(touched)
                touched = {}
            print(f"{verdict:6s} {name}  [{rows}] [-k {k}]  {secs / 60:.1f} min", flush=True)
            for w in why[:3]:
                print(f"         {w[:300]}", flush=True)
            results.append((name, rows, verdict, why, secs, k))
            with LOG.open("a") as fh:
                fh.write(json.dumps({"commit": commit, "when": time.strftime("%Y-%m-%d %H:%M:%S"), "mutation": name,
                                     "gaps": rows, "k": k, "verdict": verdict, "why": why[:5], "minutes": round(secs / 60, 1)}) + "\n")
        print(f"\nat {commit}:")
        for name, rows, verdict, why, secs, k in results:
            print(f"  {verdict:6s} {name} [{rows}]")
        left = dirty_engine()
        if left:
            print(f"!! src/ or bin/ is not clean after the run:\n{left}")
            return 2
        return 0 if all(r[2] == "CAUGHT" for r in results) else 1
    finally:
        restore(touched)
        LOCK.unlink(missing_ok=True)


if __name__ == "__main__":
    sys.exit(main())
