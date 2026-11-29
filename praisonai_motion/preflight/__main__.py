"""python3 -m praisonai_motion.preflight CONFIG.yaml [ITEM ...] [--fast] [--only a,b] [--items LIST=a,b]
[--executor local|runpy] [--root DIR] [--json] [--verbose] [--dry-run]: run every step, write the register, print the
table. Exit 1 when any issue is an error or a step failed."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ..flow.core import make_executor
from .core import Preflight, table


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="pm-preflight", description=__doc__)
    ap.add_argument("config", type=Path)
    ap.add_argument("names", nargs="*", help="only these items of every per-item list (e.g. film names)")
    ap.add_argument("--root", type=Path)
    ap.add_argument("--fast", action="store_true", help="tier by tier; stop after the first tier with an error")
    ap.add_argument("--only", help="only these steps (comma-separated ids)")
    ap.add_argument("--items", action="append", help="LIST=a,b: only these items of one list")
    ap.add_argument("--executor", help="local, runpy or module:Class (default: the config's executor:)")
    ap.add_argument("--opt", action="append", default=[], help="k=v, passed to hooks as ctx.options")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--verbose", action="store_true", help="print info rows too")
    ap.add_argument("--dry-run", action="store_true", help="print the plan only")
    ap.add_argument("--no-resume", action="store_true", help="run every step, even one whose inputs did not change")
    a = ap.parse_args(argv)
    pf = Preflight.load(a.config, root=a.root)
    only_items = {}
    for v in a.items or []:
        k, _, rest = v.partition("=")
        only_items.setdefault(k, []).extend(x for x in rest.split(",") if x)
    if a.names:
        for k in pf.items:
            only_items.setdefault(k, list(a.names))
    ex = None
    if not a.dry_run:
        spec = dict(pf.executor_spec)
        if a.executor:
            spec = {**{k: v for k, v in spec.items() if k != "kind"}, "kind": a.executor}
        ex = make_executor(spec, pf.root)
    say = (lambda *x: print(*x, file=sys.stderr, flush=True)) if a.json else (lambda *x: print(*x, flush=True))
    rep = pf.run(executor=ex, fast=a.fast, only=a.only.split(",") if a.only else None, only_items=only_items,
                 options=dict(o.split("=", 1) for o in a.opt), say=say, dry_run=a.dry_run,
                 resume=not a.no_resume)
    if a.json:
        print(json.dumps(rep, indent=1, default=str))
    elif not a.dry_run:
        for line in table(rep, a.verbose):
            print(line)
        print(f"register: {pf.root / pf.register}")
    return 1 if rep["failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
