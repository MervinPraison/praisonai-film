#!/usr/bin/env python3
"""Test impact: the tests a change can affect, from what each test ran (the record), as a pytest selection.

    python3 tools/impact.py --since REV                    # the tests (pytest node ids) for every change since REV
    python3 tools/impact.py --since REV --explain          # and why each file selects what it does
    python3 tools/impact.py --since REV --run -- -n 12     # run them (extra pytest arguments after --)
    python3 tools/impact.py --since REV --out sel.txt && python3 -m pytest @sel.txt -n 12   # the same, by a file
    FILM_CACHE=0 FILM_IMPACT_RECORD=out/impact/raw python3 -m pytest tests -n 12   # record (the full suite, cache off)
    python3 tools/impact.py --merge out/impact/raw         # -> tests/impact-record.json.gz (the record impact reads)

Changed files are `git diff REV` (committed and not) plus untracked files. Each changed file selects:

    src/*.js, vendor/*.js, bin/*, tools/*.py   the tests that ran the innermost function holding each changed hunk
                                (Chromium coverage for JS, sys.monitoring for Python), when the file at REV is the one
                                recorded; a hunk outside every function selects every test that loaded the file; a file
                                that changed since the record selects every test that touched it
    films/NAME.yaml, library/*, tests/films/*   the tests that opened the file, and tests with NAME in their id
    tests/test_*.py             that whole test file
    docs/, *.md, .gitignore     nothing
    anything else, or a file no recorded test touched   THE FULL SUITE (unknown means everything)

Tests that started a subprocess (bin/film, bin/render run as commands; their inputs are not seen) are selected by any
change to src/, bin/, library/, films/, vendor/ or schema/. Any JS change also selects SMOKE (a page with every plugin:
a syntax error in a function no test runs still breaks every page).
"""
from __future__ import annotations

import argparse
import ast
import gzip
import hashlib
import json
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT / "tests" / "impact-record.json.gz"
FULL = None
SMOKE = ["tests/test_film.py::test_the_base_fixture_is_clean"]
IGNORE = re.compile(r"^(docs/|out/)|^tests/impact-record\.json\.gz$|^tools/test_times\.json$|\.md$|^\.gitignore$|^LICENSE")
ENGINE = tuple(dict.fromkeys([g.split("/")[0] + "/" for g in yaml.safe_load((ROOT / "src" / "load.yaml").read_text())["engine"]]
                              + ["films/"]))   # src/load.yaml engine: (M7), and the films a command reads
LINE_LEVEL = re.compile(r"^(src/.*\.(js|py)|vendor/.*\.js|bin/[^/]+|tools/[^/]+\.py)$")
FILE_LEVEL = re.compile(r"^(films/|library/|tests/films/|schema/|scenes/)")


def git(*args) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout


# ---------- the record ----------
def merge(raw: Path, out: Path = RECORD) -> dict:
    """Every worker's JSON lines -> one record: units (file, first, last line) shared, each test a list of unit ids."""
    units, index, tests, touched = [], {}, {}, set()
    for f in sorted(raw.glob("rec-*.jsonl")):
        for line in f.read_text().splitlines():
            r = json.loads(line)
            ids = set()
            for kind in ("js", "py"):
                for u in r[kind]:
                    u = tuple(u)
                    if u not in index:
                        index[u] = len(units)
                        units.append(list(u))
                    ids.add(index[u])
                    touched.add(u[0])
            touched |= set(r["files"])
            t = tests.setdefault(r["test"], {"u": set(), "f": set(), "sub": False})
            t["u"] |= ids
            t["f"] |= set(r["files"])
            t["sub"] = t["sub"] or r["sub"]
    files = {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in sorted(touched) if (ROOT / f).is_file()}
    rec = {"commit": git("rev-parse", "HEAD").strip(), "dirty": bool(git("status", "--porcelain", "--", *ENGINE).strip()),
           "made": time.strftime("%Y-%m-%d %H:%M:%S"), "files": files, "units": units,
           "tests": {k: {"u": sorted(v["u"]), "f": sorted(v["f"]), "sub": v["sub"]} for k, v in sorted(tests.items())}}
    out.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(out, "wt") as fh:
        json.dump(rec, fh, separators=(",", ":"))
    return rec


def load(path: Path = RECORD) -> dict:
    with gzip.open(path, "rt") as fh:
        return json.load(fh)


# ---------- the change ----------
def hunks(diff: str) -> dict:
    """`git diff -U0` text -> {file: [(lo, hi)]} on the OLD side; an insertion between lines a and a+1 is (a+.5, a+.5);
    a new file is [] (no old side)."""
    out, cur = {}, None
    for line in diff.splitlines():
        if line.startswith("--- "):
            old = line[4:].strip()
            cur = None if old == "/dev/null" else old[2:] if old.startswith("a/") else old
        elif line.startswith("+++ "):
            new = line[4:].strip()
            new = new[2:] if new.startswith("b/") else new
            if cur is None:                       # an added file
                out.setdefault(new, [])
                cur = None
            else:
                out.setdefault(cur, [])
        elif line.startswith("@@") and cur is not None:
            m = re.match(r"@@ -(\d+)(?:,(\d+))? ", line)
            a, n = int(m.group(1)), int(m.group(2) if m.group(2) is not None else 1)
            out[cur].append((a + .5, a + .5) if n == 0 else (a, a + n - 1))
    return out


def changes_since(rev: str) -> tuple[dict, dict]:
    """-> ({file: old-side hunks}, {file: sha256 at REV or None})."""
    ch = hunks(git("diff", "-U0", "--no-color", "--no-ext-diff", rev))
    for f in git("diff", "--name-only", rev).split():         # renames and binary files have no @@ lines
        ch.setdefault(f, [])
    for f in git("ls-files", "--others", "--exclude-standard").split():
        ch.setdefault(f, [])
    at_rev = {}
    for f in ch:
        r = subprocess.run(["git", "show", f"{rev}:{f}"], cwd=ROOT, capture_output=True)
        at_rev[f] = hashlib.sha256(r.stdout).hexdigest() if r.returncode == 0 else None
    return ch, at_rev


def _py_defs(text: str) -> list:
    """(first line with decorators, body's first line, last line) of every def in a Python file."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return []
    return [(min([d.lineno for d in n.decorator_list] + [n.lineno]), n.body[0].lineno, n.end_lineno) for n in ast.walk(tree)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.body]


_SRC: dict = {}


def _runs_a_command(nodeid: str) -> bool:
    """The test's own code starts one of our commands (records before the recorder told the browser's driver apart)."""
    f, _, name = nodeid.partition("::")
    name = name.split("[")[0]
    if f not in _SRC:
        try:
            text = (ROOT / f).read_text()
            tree = ast.parse(text)
            _SRC[f] = {n.name: ast.get_source_segment(text, n) or "" for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
        except (OSError, SyntaxError):
            _SRC[f] = None
    src = _SRC[f]
    if src is None or name not in src:
        return True
    body = src[name]
    helpers = [h for h in src if h.startswith("_") and h + "(" in body]
    return any(re.search(r"subprocess|_render_module|bin\" ?/|\"bin\"|fm\.main\(", src[h]) for h in [name, *helpers])


# ---------- the selection ----------
def select(rec: dict, changed: dict, at_rev: dict, rev_text=None):
    """-> (sorted node ids, or FULL; [(file, why, n tests)]). rev_text(file) gives a Python file's text at REV."""
    units = rec["units"]
    tests = rec["tests"]
    by_unit: dict = {}
    for name, t in tests.items():
        for u in t["u"]:
            by_unit.setdefault(u, set()).add(name)
    units_in: dict = {}
    for i, (f, a, b) in enumerate(units):
        units_in.setdefault(f, []).append((a, b, i))
    opened: dict = {}
    for name, t in tests.items():
        for f in t["f"]:
            opened.setdefault(f, set()).add(name)
    touching = lambda f: set().union(*(by_unit.get(i, set()) for _, _, i in units_in.get(f, []))) | opened.get(f, set())
    sub = {n for n, t in tests.items() if t["sub"] and _runs_a_command(n)}
    picked, why, extra_paths = set(), [], []
    engine = False
    for f, hs in sorted(changed.items()):
        if IGNORE.search(f):
            why.append((f, "not code: no tests", 0))
            continue
        if re.match(r"^tests/test_[^/]+\.py$", f):
            extra_paths.append(f)
            why.append((f, "a test file: all of it", sum(1 for n in tests if n.startswith(f + "::"))))
            continue
        if f.startswith(ENGINE):
            engine = True
        hit = touching(f)
        if not hit:
            return FULL, why + [(f, "no recorded test touched it (new or unknown): the full suite", -1)]
        if LINE_LEVEL.match(f) and f in rec["files"] and at_rev.get(f) == rec["files"][f] and hs:
            sel = set()
            defs = _py_defs(rev_text(f)) if rev_text and not f.endswith(".js") else []
            for lo, hi in hs:
                inside = [(b - a, a, i) for a, b, i in units_in.get(f, []) if a <= lo and hi <= b]
                if not inside:                                  # past every function: whatever loaded the file
                    sel |= hit
                    continue
                _, head, i = min(inside)
                # in the body of a def inside that function that no test ran (its signature runs when the outer one does)
                if any(h > head and b0 <= lo and hi <= b1 for h, b0, b1 in defs):
                    continue
                sel |= by_unit.get(i, set())
            if f.endswith(".js"):
                sel |= set(SMOKE) & set(tests)
            why.append((f, f"{len(hs)} hunk(s), by the functions the tests ran", len(sel)))
            picked |= sel
        elif LINE_LEVEL.match(f) or FILE_LEVEL.match(f):
            sel = set(hit)
            if f.startswith("films/") and f.endswith(".yaml"):
                stem = Path(f).stem
                sel |= {n for n in tests if re.search(rf"[\[\-_/]{re.escape(stem)}[\]\-_]", n)}
            note = "changed since the record: every test that touched it" if LINE_LEVEL.match(f) else "every test that opened it"
            why.append((f, note, len(sel)))
            picked |= sel
        else:
            return FULL, why + [(f, "not a file impact knows: the full suite", -1)]
    if engine:
        picked |= sub
    return sorted(picked) + sorted(extra_paths), why


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--since", help="the revision to compare with (the working tree, untracked files included)")
    ap.add_argument("--record", type=Path, default=RECORD)
    ap.add_argument("--merge", type=Path, help="make the record from a FILM_IMPACT_RECORD folder")
    ap.add_argument("--explain", action="store_true")
    ap.add_argument("--out", type=Path, help="write the selection one per line, for `pytest @FILE` (no shell quoting)")
    ap.add_argument("--run", action="store_true", help="run pytest on the selection (arguments after -- go to pytest)")
    ap.add_argument("rest", nargs="*")
    a = ap.parse_args(argv)
    if a.merge:
        rec = merge(a.merge, a.record)
        print(f"record {a.record.relative_to(ROOT) if a.record.is_relative_to(ROOT) else a.record}: {len(rec['tests'])} tests, "
              f"{len(rec['units'])} functions, {len(rec['files'])} files, at {rec['commit'][:9]}{' (dirty)' if rec['dirty'] else ''}")
        return 0
    if not a.since:
        ap.error("--since REV (or --merge DIR)")
    rec = load(a.record)
    changed, at_rev = changes_since(a.since)
    rev_text = lambda f: subprocess.run(["git", "show", f"{a.since}:{f}"], cwd=ROOT, capture_output=True, text=True).stdout
    sel, why = select(rec, changed, at_rev, rev_text)
    if a.explain or a.run:
        for f, w, n in why:
            print(f"  {f}: {w}" + (f" ({n} tests)" if n >= 0 else ""), file=sys.stderr)
    args = ["tests"] if sel is FULL else sel
    if sel is FULL:
        print("impact: the full suite", file=sys.stderr)
    else:
        print(f"impact: {len(sel)} of {len(rec['tests'])} recorded tests", file=sys.stderr)
    if a.run:
        if sel == []:
            print("impact: no tests affected", file=sys.stderr)
            return 0
        return subprocess.run([sys.executable, "-m", "pytest", *args, *a.rest], cwd=ROOT).returncode
    if a.out:
        a.out.write_text("\n".join(args) + "\n")
    print(" ".join(shlex.quote(x) for x in args))
    return 0


if __name__ == "__main__":
    sys.exit(main())
