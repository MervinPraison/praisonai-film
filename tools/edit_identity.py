#!/usr/bin/env python3
"""Dump what the automatic edit decided for every example film, to prove a refactor changed nothing (docs/gaps.md M5).

    tools/edit_identity.py OUT.json [--films films/a.yaml ...] [--gate]
    tools/edit_identity.py --diff A.json B.json          exit 1 when they differ, printing each difference

Per film: the problems bin/film check reports, every edit (the automatic cut and each hand-written one) and the
explain rows of the automatic edit (camera chosen per shot, its faults, every rejected camera with the rule verdicts
that turned it down, the alternates). With --gate, the gate's report as well (tiers, problems; timings left out).
"""
from __future__ import annotations

import argparse
import importlib.machinery
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_film():
    loader = importlib.machinery.SourceFileLoader("film_identity", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_identity", loader)
    fm = importlib.util.module_from_spec(spec)
    sys.modules["film_identity"] = fm
    loader.exec_module(fm)
    return fm


def strip(x):
    """Timings out (they vary run to run)."""
    if isinstance(x, dict):
        return {k: strip(v) for k, v in x.items() if k not in ("seconds", "ms", "elapsed")}
    if isinstance(x, list):
        return [strip(v) for v in x]
    return x


def dump(films, gate=False, path=None) -> dict:
    fm = load_film()
    out = {}
    for f in films:
        film = fm.Film(Path(f))
        spec, probs, ex, _steps = fm.check_film(film, explain=True)
        row = {"problems": probs, "edits": film.edits, "explain": ex}
        if gate:
            import importlib
            sys.path.insert(0, str(ROOT / "bin"))
            fg = importlib.import_module("film_gate")
            row["gate"] = strip(fg.run(fm, Path(f), stamp=False, out=lambda *a: None))
        out[str(f)] = strip(row)
        print(f"{f}: {len(probs)} problem(s), {sum(len(v) for v in ex.values())} explain row(s)", flush=True)
        if path:                                   # written after each film: a diff can start before the last one ends
            Path(path).write_text(json.dumps(out, indent=1, sort_keys=True, default=str))
    return out


def diff(a, b, path="") -> list:
    if type(a) is not type(b):
        return [f"{path}: {a!r} != {b!r}"]
    if isinstance(a, dict):
        out = []
        for k in sorted(set(a) | set(b), key=str):
            if k not in a or k not in b:
                out.append(f"{path}/{k}: only in {'B' if k not in a else 'A'}")
            else:
                out += diff(a[k], b[k], f"{path}/{k}")
        return out
    if isinstance(a, list):
        if len(a) != len(b):
            return [f"{path}: {len(a)} items != {len(b)}"] + diff(a[:min(len(a), len(b))], b[:min(len(a), len(b))], path)
        return [d for i, (x, y) in enumerate(zip(a, b)) for d in diff(x, y, f"{path}[{i}]")]
    return [] if a == b else [f"{path}: {a!r} != {b!r}"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", nargs="?")
    ap.add_argument("--films", nargs="*")
    ap.add_argument("--gate", action="store_true")
    ap.add_argument("--diff", nargs=2, metavar=("A", "B"))
    a = ap.parse_args(argv)
    if a.diff:
        A, B = (json.loads(Path(x).read_text()) for x in a.diff)
        both = sorted(set(A) & set(B))                  # a partial dump compares the films it has
        print(f"films compared: {', '.join(both) or 'none'}")
        d = diff({k: A[k] for k in both}, {k: B[k] for k in both}) if both else ["no film in both"]
        for x in d[:200]:
            print(x)
        print(f"{len(d)} difference(s)")
        return 1 if d else 0
    films = a.films or sorted(str(p.relative_to(ROOT)) for p in (ROOT / "films").glob("*.yaml"))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(dump(films, a.gate, a.out), indent=1, sort_keys=True, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
