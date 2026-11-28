#!/usr/bin/env python3
"""The steps of tools/flows/merge.yaml (bin/film flow tools/flows/merge.yaml BRANCH...): lane branches merged into main
one after another in a merge worktree, each checked before the next; main pushed only when every branch passed.

    python3 tools/merge_step.py prepare --wt DIR [--base origin/main]   fetch; DIR = a detached worktree at the base
    python3 tools/merge_step.py merge BRANCH --wt DIR      merge it (no-ff); a conflict aborts, except the union files
    python3 tools/merge_step.py check BRANCH --wt DIR -- CMD    run CMD in DIR, record pass/fail for BRANCH
    python3 tools/merge_step.py push --wt DIR --remotes origin,gitlab [--to main]
    python3 tools/merge_step.py summary BRANCH... --wt DIR      one line per branch, from the records

Conflicts: never resolved in code. Only files matching UNION (tools/mutations/*.yaml, docs/gaps.md: lists of entries
that lanes append to) are resolved by keeping both sides (git merge-file --union), then checked: a mutation YAML must
parse and use no name or id twice; docs/gaps.md must use no section heading or table row id twice within a section.
Any other conflicted file: `git merge --abort`, the files are reported, the step fails (the branch's lane fixes it).
Records: <wt>/.merge-run/<branch>.json (git-ignored folder inside the merge worktree).
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import subprocess
import sys
import time
from pathlib import Path

import yaml

UNION = ["tools/mutations/*.yaml", "docs/gaps.md"]


def git(wt, *a, check=True) -> subprocess.CompletedProcess:
    r = subprocess.run(["git", "-C", str(wt), *a], capture_output=True, text=True)
    if check and r.returncode:
        raise SystemExit(f"git {' '.join(a)}: {(r.stderr or r.stdout).strip()}")
    return r


def safe(b: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", b)


def rec_dir(wt) -> Path:
    d = Path(wt) / ".merge-run"
    d.mkdir(exist_ok=True)
    return d


def record(wt, branch, **kw):
    p = rec_dir(wt) / f"{safe(branch)}.json"
    d = json.loads(p.read_text()) if p.exists() else {}
    d.update(kw)
    p.write_text(json.dumps(d))


def read(wt, branch) -> dict:
    p = Path(wt) / ".merge-run" / f"{safe(branch)}.json"
    return json.loads(p.read_text()) if p.exists() else {}


# ---------- duplicate checks on a union-merged file ----------
def dup_mutations(text: str) -> list[str]:
    try:
        rows = yaml.safe_load(text) or []
    except yaml.YAMLError as e:
        return [f"not YAML after the union: {str(e).splitlines()[0]}"]
    names = [str(r.get("name", "")) for r in rows if isinstance(r, dict)]
    ids = [n.split()[0] for n in names if n]
    out = [f"name used twice: {n}" for n in sorted({n for n in names if names.count(n) > 1})]
    out += [f"id used twice: {i}" for i in sorted({i for i in ids if ids.count(i) > 1})]
    return out


def dup_gaps(text: str) -> list[str]:
    out, heads, section, rows = [], [], None, set()
    for line in text.splitlines():
        if line.startswith("#"):
            if line in heads:
                out.append(f"heading twice: {line.strip()}")
            heads.append(line)
            section, rows = line, set()
            continue
        m = re.match(r"^\|\s*([^|]+?)\s*\|", line)
        if m and section and not set(m.group(1)) <= set("-: ") and m.group(1) not in ("id", "#"):
            if m.group(1) in rows:
                out.append(f"row id {m.group(1)} twice in {section.strip()}")
            rows.add(m.group(1))
    return out


def union_conflicts(wt, files) -> tuple[list, list]:
    """Resolve each union file by keeping both sides; -> (resolved files, problems)."""
    done, probs = [], []
    for f in files:
        base = git(wt, "show", f":1:{f}", check=False).stdout
        ours = git(wt, "show", f":2:{f}", check=False).stdout
        theirs = git(wt, "show", f":3:{f}", check=False).stdout
        tmp = Path(wt) / ".merge-run"
        tmp.mkdir(exist_ok=True)
        paths = []
        for n, t in (("ours", ours), ("base", base), ("theirs", theirs)):
            p = tmp / f"u-{n}"
            p.write_text(t)
            paths.append(str(p))
        subprocess.run(["git", "merge-file", "--union", *paths], capture_output=True)
        merged = Path(paths[0]).read_text()
        check = dup_mutations if f.startswith("tools/mutations/") else dup_gaps
        # only duplicates the union made: a docs table that names a film in several rows already did on each side
        # (22 Nov: cal2 was refused for docs/gaps.md rows that repeat a film name within one run's table)
        had = set(check(ours)) | set(check(theirs))
        bad = [b for b in check(merged) if b not in had]
        if bad:
            probs += [f"{f}: {b}" for b in bad]
            continue
        (Path(wt) / f).write_text(merged)
        git(wt, "add", f)
        done.append(f)
    return done, probs


# ---------- steps ----------
def cmd_prepare(a) -> int:
    wt = Path(a.wt).expanduser()
    repo = Path(a.repo).resolve()
    git(repo, "fetch", "--quiet", a.remote)
    if not (wt / ".git").exists():
        wt.parent.mkdir(parents=True, exist_ok=True)
        git(repo, "worktree", "add", "--detach", str(wt), a.base)
    else:
        git(wt, "merge", "--abort", check=False)
        git(wt, "checkout", "--detach", "--quiet", a.base)
        git(wt, "reset", "--hard", "--quiet", a.base)
        git(wt, "clean", "-fdq", "-e", ".merge-run")
    for p in (wt / ".merge-run").glob("*") if (wt / ".merge-run").exists() else []:
        p.unlink()
    rec_dir(wt)
    ex = Path(git(wt, "rev-parse", "--git-path", "info/exclude").stdout.strip())
    ex = ex if ex.is_absolute() else wt / ex
    if ".merge-run" not in (ex.read_text() if ex.exists() else ""):
        ex.parent.mkdir(parents=True, exist_ok=True)
        with ex.open("a") as fh:
            fh.write("\n.merge-run/\n")
    print(f"merge worktree {wt} at {a.base} {git(wt, 'rev-parse', '--short', 'HEAD').stdout.strip()}")
    return 0


def cmd_merge(a) -> int:
    wt, b = Path(a.wt).expanduser(), a.branch
    git(wt, "fetch", "--quiet", a.remote, check=False)
    ref = b if git(wt, "rev-parse", "--verify", "--quiet", f"refs/heads/{b}", check=False).returncode == 0 else f"{a.remote}/{b}"
    if git(wt, "rev-parse", "--verify", "--quiet", ref, check=False).returncode:
        record(wt, b, merge="failed", why=f"no branch {b} (local or {a.remote})")
        print(f"no branch {b}")
        return 1
    before = git(wt, "rev-parse", "HEAD").stdout.strip()
    r = git(wt, "merge", "--no-ff", "--no-edit", "-m", f"merge {b}", ref, check=False)
    if r.returncode:
        conf = [l for l in git(wt, "diff", "--name-only", "--diff-filter=U").stdout.split() if l]
        other = [f for f in conf if not any(fnmatch.fnmatch(f, g) for g in UNION)]
        if not conf or other:
            git(wt, "merge", "--abort", check=False)
            why = f"conflict in {', '.join(other)}" if other else (r.stderr or r.stdout).strip().splitlines()[-1]
            record(wt, b, merge="conflict", why=why + " (merge aborted; nothing auto-resolved)")
            print(why)
            return 1
        done, probs = union_conflicts(wt, conf)
        if probs:
            git(wt, "merge", "--abort", check=False)
            record(wt, b, merge="conflict", why="union refused: " + "; ".join(probs))
            print("\n".join(probs))
            return 1
        git(wt, "commit", "--no-edit", "--quiet")
        record(wt, b, union=done)
    after = git(wt, "rev-parse", "--short", "HEAD").stdout.strip()
    n = git(wt, "rev-list", "--count", f"{before}..{ref}").stdout.strip()
    record(wt, b, merge="ok", sha=after, base=before, commits=int(n or 0))
    print(f"merged {b} ({n} commits) at {after}")
    return 0


def cmd_check(a) -> int:
    wt, b = Path(a.wt).expanduser(), a.branch
    t0 = time.monotonic()
    r = subprocess.run(["bash", "-c", a.cmd_], cwd=wt, capture_output=True, text=True)
    out = (r.stdout + r.stderr).strip()
    print(out[-4000:])
    tail = " | ".join([l for l in out.splitlines() if l.strip()][-2:])[:300]
    record(wt, b, **{a.name: "ok" if r.returncode == 0 else "failed", f"{a.name}_why": "" if r.returncode == 0 else
                     f"exit {r.returncode}: {tail}", f"{a.name}_s": round(time.monotonic() - t0, 1)})
    return r.returncode


def cmd_push(a) -> int:
    wt = Path(a.wt).expanduser()
    sha = git(wt, "rev-parse", "--short", "HEAD").stdout.strip()
    rc = 0
    for rem in [x for x in a.remotes.split(",") if x]:
        r = git(wt, "push", rem, f"HEAD:refs/heads/{a.to}", check=False)
        print(f"push {rem} {a.to} {sha}: {'ok' if r.returncode == 0 else (r.stderr or r.stdout).strip()}")
        rc = rc or r.returncode
    (rec_dir(wt) / "_push.json").write_text(json.dumps({"sha": sha, "ok": rc == 0, "remotes": a.remotes}))
    return rc


def cmd_summary(a) -> int:
    wt = Path(a.wt).expanduser()
    bad = False
    for b in a.branches:
        d = read(wt, b)
        if not d:
            line, bad = "not tried (an earlier branch failed)", True
        elif d.get("merge") != "ok":
            line, bad = f"NOT MERGED: {d.get('why')}", True
        else:
            line = f"merged at {d['sha']} ({d.get('commits')} commits" + (f"; union {', '.join(d['union'])}" if d.get("union") else "") + ")"
            for k in a.checks.split(","):
                if d.get(k) == "ok":
                    line += f", {k} ok ({d.get(k + '_s')} s)"
                elif d.get(k) == "failed":
                    line, bad = line + f", {k} FAILED: {d.get(k + '_why')}", True
                else:
                    line, bad = line + f", {k} not run", True
        print(f"{b}: {line}")
    p = Path(wt) / ".merge-run" / "_push.json"
    if p.exists():
        d = json.loads(p.read_text())
        print(f"main: {'pushed' if d['ok'] else 'PUSH FAILED'} {d['sha']} to {d['remotes']}")
    else:
        print("main: not pushed (" + ("a branch failed" if bad else "push did not run") + ")")
    return 1 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("prepare")
    s.add_argument("--wt", required=True)
    s.add_argument("--repo", default=".")
    s.add_argument("--base", default="origin/main")
    s.add_argument("--remote", default="origin")
    s = sub.add_parser("merge")
    s.add_argument("branch")
    s.add_argument("--wt", required=True)
    s.add_argument("--remote", default="origin")
    s = sub.add_parser("check")
    s.add_argument("branch")
    s.add_argument("--wt", required=True)
    s.add_argument("--name", required=True, help="the record key (mutate, stage1)")
    s.add_argument("cmd_", metavar="CMD")
    s = sub.add_parser("push")
    s.add_argument("--wt", required=True)
    s.add_argument("--remotes", default="origin,gitlab")
    s.add_argument("--to", default="main")
    s = sub.add_parser("summary")
    s.add_argument("branches", nargs="+")
    s.add_argument("--wt", required=True)
    s.add_argument("--checks", default="mutate,stage1")
    a = ap.parse_args(argv)
    return {"prepare": cmd_prepare, "merge": cmd_merge, "check": cmd_check, "push": cmd_push,
            "summary": cmd_summary}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
