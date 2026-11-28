"""python3 -m praisonai_motion.flow FLOW.yaml [NAME ...] [--dry-run] [--resume] [--items films=a,b] [--executor local|runpy]
[--fail-fast] [--root DIR] [--var k=v]: run a flow, print what ran, failed, was skipped. Exit 0 all ok, 1 otherwise."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .core import Flow, make_executor


def parse_items(vals) -> dict:
    out = {}
    for v in vals or []:
        k, _, rest = v.partition("=")
        out.setdefault(k, []).extend(x for x in rest.split(",") if x)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="pm-flow", description=__doc__)
    ap.add_argument("flow", type=Path)
    ap.add_argument("names", nargs="*", help="the names for the flow's list `{args: true}` (e.g. branches), in order")
    ap.add_argument("--root", type=Path, help="where commands run (default: the current folder)")
    ap.add_argument("--dry-run", action="store_true", help="print the plan, run nothing")
    ap.add_argument("--resume", action="store_true", help="skip tasks whose outputs are newer than their inputs")
    ap.add_argument("--items", action="append", help="only these items: LIST=a,b (repeatable)")
    ap.add_argument("--var", action="append", default=[], help="k=v, overrides the flow's vars")
    ap.add_argument("--executor", help="local, runpy or module:Class (default: the flow's executor:)")
    ap.add_argument("--fail-fast", action="store_true", help="stop starting tasks after the first failure")
    a = ap.parse_args(argv)
    vars_ = dict(v.split("=", 1) for v in a.var)
    fl = Flow.load(a.flow, root=a.root, vars=vars_, args=a.names)
    ex = None
    if not a.dry_run:
        spec = dict(fl.executor_spec)
        if a.executor:
            spec = {**spec, "kind": a.executor} if a.executor == spec.get("kind") else {"kind": a.executor,
                    **{k: v for k, v in spec.items() if k != "kind"}}
        ex = make_executor(spec, fl.root)
    s = fl.run(executor=ex, resume=a.resume, dry_run=a.dry_run, only_items=parse_items(a.items), fail_fast=a.fail_fast,
               say=lambda *x: print(*x, flush=True))
    if a.dry_run:
        return 0
    for line in s.lines():
        print(line)
    shown = {n.id for n in fl.nodes if n.extra.get("show")}       # a node with `show: true`: its output, whole
    for t in s.order:
        r = s.results[t]
        if t.split("[")[0] in shown and r.output:
            print(r.output.rstrip())
    for t in s.by_state("failed"):
        r = s.results[t]
        tail = [l for l in r.output.strip().splitlines() if l.strip()][-3:]
        print(f"FAILED {t}: " + " | ".join(tail))
    return 0 if s.ok else 1


if __name__ == "__main__":
    sys.exit(main())
