"""bin/film preqa (tools/preqa/_core.py; kept out of bin/ so editing it never changes the measuring code's cache key): predict every issue BEFORE any render, fail fast (docs/gaps.md "P").

    bin/film preqa [FILM ...] [--json] [--jobs N] [--only NAME,...] [--run-known] [--fail-fast]
    bin/film preqa --score [ROUND_DIR ...]

No frame is rendered to a file. Every predictor is a plugin: tools/preqa/NAME.py with run(pc) -> [issue], listed in
tools/preqa/_predictors.yaml with its scope (film: once per film, in a worker process of its own, films in parallel;
global: once, after the films, with every film's rows in pc.films). Adding one is a file and a line.

An issue is {film, time_s, shot, rule, gap, severity: error|warn|info, measured, bar, fix: restage|engine|
rule-calibration|modularity, predictor, what}. Written to out/preqa/issues.yaml (and out/preqa/films/<film>.json, the
raw per-film data); errors are printed first, the first error first, and any error exits 1.
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
PRED_DIR = ROOT / "tools" / "preqa"
OUT = ROOT / "out" / "preqa"
TMP = Path(os.environ.get("FILM_REVIEW_ROOT", "/Volumes/Mervin Praison/praisonai-motion-tmp"))
SEV = {"error": 0, "warn": 1, "info": 2}
FIELDS = ("film", "time_s", "shot", "rule", "gap", "severity", "measured", "bar", "fix", "lane", "predictor", "what")
_LANES: dict = {}


def predictors() -> list:
    """[{name, scope, doc, module}] in the file's order (cheap first); a listed name with no file is an error."""
    rows = yaml.safe_load((PRED_DIR / "_predictors.yaml").read_text()) or []
    if str(PRED_DIR) not in sys.path:
        sys.path.insert(0, str(PRED_DIR))            # a predictor may import another's helpers (label_verdicts: AT_JS)
    out = []
    for r in rows:
        f = PRED_DIR / f"{r['name']}.py"
        if not f.is_file():
            raise SystemExit(f"tools/preqa/_predictors.yaml lists '{r['name']}', but there is no {os.path.relpath(f, ROOT)}")
        spec = importlib.util.spec_from_file_location(f"preqa_{r['name']}", f)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        out.append(dict(r, module=m))
    return out


def films(names) -> list:
    """Every film in films/ and examples/ (or the ones named: a name or a path)."""
    every = sorted(p for d in ("films", "examples") for p in (ROOT / d).glob("*.yaml"))
    if not names:
        return every
    out = []
    for n in names:
        p = Path(n)
        hit = p if p.is_file() else next((f for f in every if f.stem == n), None)
        if not hit:
            raise SystemExit(f"preqa: no film '{n}' (films: {', '.join(f.stem for f in every)})")
        out.append(hit.resolve())
    return out


def issue(**kw) -> dict:
    row = {k: kw.get(k) for k in FIELDS}
    row["severity"] = row["severity"] or "warn"
    if not row["lane"]:
        if not _LANES:
            _LANES.update(yaml.safe_load((Path(__file__).parent / "_lanes.yaml").read_text()))
        row["lane"] = (_LANES["by_rule"].get(row["rule"]) or _LANES["by_rule"].get(row["predictor"])
                       or _LANES["by_fix"].get(row["fix"]) or _LANES["default"])
    for k in ("time_s", "measured", "bar"):
        if isinstance(row[k], float):
            row[k] = round(row[k], 4) if abs(row[k]) >= 1e-3 else float(f"{row[k]:.3g}")   # 1e-14 stays 1e-14, never 0.0
    return row


class PC:
    """What a predictor gets. Film scope: fm (bin/film), gate (bin/film_gate), path, film (its name), ctx (the gate's Ctx
    on the automatic cut: post() measured once, page() at a quarter size), data (rows other film predictors left, by
    predictor name). Global scope: films ({film: {predictor: data}}), issues (every film's issues so far), args."""

    def __init__(self, **kw):
        self.__dict__.update(kw)
        self.data = kw.get("data", {})


# ---------- one film, in a worker process ----------
CALLS: dict = {}


def count_page_calls():
    """Count every Playwright page round trip (evaluate, screenshot, goto, set_content) in this process: CALLS[name]
    (the profile table in docs/gaps.md P; a predictor reads CALLS before and after a step)."""
    from playwright.sync_api import Page as _Pg
    for n in ("evaluate", "screenshot", "goto", "set_content", "wait_for_function"):
        f = getattr(_Pg, n, None)
        if f is None or getattr(f, "_counted", False):
            continue
        def wrap(*a, _f=f, _n=n, **k):
            CALLS[_n] = CALLS.get(_n, 0) + 1
            return _f(*a, **k)
        wrap._counted = True
        setattr(_Pg, n, wrap)


def worker(path: Path, only, args) -> dict:
    count_page_calls()
    remote = Path.home() / "film-check"
    if not os.environ.get("FILM_CACHE_DIR") and remote in ROOT.parents:
        # a remote run's checkout is a new ~/film-check/NAME with no out/: its own cache would always be cold, so every
        # preqa run on that host shares one (keys carry the engine, film and browser, so sharing is safe)
        os.environ["FILM_CACHE_DIR"] = str(remote / "film-cache")
    sys.path.insert(0, str(ROOT / "bin"))
    import film_gate as gate
    from importlib.machinery import SourceFileLoader
    loader = SourceFileLoader("film_cli_preqa", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_cli_preqa", loader)
    fm = importlib.util.module_from_spec(spec)
    loader.exec_module(fm)
    ctx = gate.Ctx(fm, path, "cut")
    pc = PC(fm=fm, gate=gate, path=Path(path), film=Path(path).stem, ctx=ctx, args=args, data={}, calls=CALLS)
    per = {}
    rows, timing = [], {}
    try:
        for p in predictors():
            if p.get("scope", "film") != "film" or (only and p["name"] not in only):
                continue
            if getattr(pc, "stop", None):
                rows.append(issue(film=pc.film, rule=p["name"], severity="info", predictor=p["name"],
                                  what=f"not run (--fast): stopped at {pc.stop}"))
                continue
            t0, c0 = time.monotonic(), dict(CALLS)
            try:
                got = p["module"].run(pc) or []
            except Exception as e:             # a predictor that breaks is an issue, never a silent pass
                got = [issue(rule=p["name"], severity="error", fix="engine", what=f"predictor {p['name']} failed: {type(e).__name__}: {e}")]
            for r in got:
                r.setdefault("predictor", p["name"])
                r["film"] = r.get("film") or pc.film
                rows.append(issue(**r))
            timing[p["name"]] = round(time.monotonic() - t0, 1)
            per[p["name"]] = {k: CALLS.get(k, 0) - c0.get(k, 0) for k in CALLS if CALLS.get(k, 0) - c0.get(k, 0)}
    finally:
        ctx.close()
    pc.data["calls"] = per
    return {"film": pc.film, "issues": rows, "data": pc.data, "seconds": timing}


def _run_film(path: Path, only, args, log) -> dict:
    out = OUT / "films" / f"{path.stem}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, str(ROOT / "bin" / "film"), "preqa", "--worker", str(path), "--worker-out", str(out)]
    if only:
        cmd += ["--only", ",".join(only)]
    if args.run_known:
        cmd.append("--run-known")
    if getattr(args, "fast", False):
        cmd.append("--fast")
    t0 = time.monotonic()
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=args.film_timeout)
    sec = round(time.monotonic() - t0, 1)
    if r.returncode != 0 or not out.is_file():
        return {"film": path.stem, "seconds": {"total": sec}, "data": {}, "issues": [issue(
            film=path.stem, rule="preqa", severity="error", fix="engine", predictor="preqa",
            what=f"the film's worker failed (exit {r.returncode}): {(r.stderr or r.stdout).strip().splitlines()[-1:] or ['no output']}")]}
    res = json.loads(out.read_text())
    res["seconds"]["total"] = sec
    errs = [i for i in res["issues"] if i["severity"] == "error"]
    log(f"  {path.stem}: {len(res['issues'])} issue(s), {len(errs)} error(s) in {sec} s"
        + (f"; first: {errs[0]['what']}" if errs else ""))
    return res


def run(args) -> int:
    t_all = time.monotonic()
    only = set(args.only.split(",")) if args.only else None
    fs = films(args.films)
    log = (lambda *x: print(*x, file=sys.stderr)) if args.json else print
    preds = predictors()
    log(f"preqa: {len(fs)} film(s), {len(preds)} predictor(s), {args.jobs} at a time; no render")
    static = []
    pc0 = PC(root=ROOT, args=args)
    for p in preds:
        if p.get("scope") == "static" and (not only or p["name"] in only):
            for r in p["module"].run(pc0) or []:
                r.setdefault("predictor", p["name"])
                static.append(issue(**r))
    for i in static:
        if i["severity"] == "error":
            log(f"ERROR {i['rule']}: {i['what']}")
    if args.fail_fast and any(i["severity"] == "error" for i in static):
        fs = []
    results = {}
    if getattr(args, "from_films", None):           # merge: per-film runs (one host each) wrote films/<film>.json
        for f in fs:
            j = Path(args.from_films) / f"{f.stem}.json"
            if j.is_file():
                results[f.stem] = json.loads(j.read_text())
                results[f.stem]["issues"] = [issue(**i) for i in results[f.stem]["issues"]]   # an older row gets today's columns
            else:
                results[f.stem] = {"film": f.stem, "seconds": {}, "data": {}, "issues": [issue(
                    film=f.stem, rule="preqa", severity="error", fix="engine", predictor="preqa",
                    what=f"NOT MEASURED: no {j} (its per-film run did not finish)")]}
        fs = []
    if fs and any(p.get("scope", "film") == "film" and (not only or p["name"] in only) for p in preds):
        with ThreadPoolExecutor(max_workers=args.jobs) as ex:
            futs = {ex.submit(_run_film, f, only, args, log): f for f in fs}
            for fu in futs:
                r = fu.result()
                results[r["film"]] = r
                if args.fail_fast and any(i["severity"] == "error" for i in r["issues"]):
                    for other in futs:
                        other.cancel()
    issues = static + [i for r in results.values() for i in r["issues"]]
    pc = PC(films={k: v["data"] for k, v in results.items()}, issues=issues, args=args, film_paths=films(args.films), root=ROOT)
    for p in preds:
        if p.get("scope") != "global" or (only and p["name"] not in only):
            continue
        try:
            got = p["module"].run(pc) or []
        except Exception as e:
            got = [issue(rule=p["name"], severity="error", fix="engine", what=f"predictor {p['name']} failed: {type(e).__name__}: {e}")]
        for r in got:
            r.setdefault("predictor", p["name"])
            issues.append(issue(**r))
    issues.sort(key=lambda i: (SEV.get(i["severity"], 3), i["film"] or "~", i["time_s"] if i["time_s"] is not None else -1, i["rule"] or ""))
    OUT.mkdir(parents=True, exist_ok=True)
    counts = {}
    for i in issues:
        counts[i["severity"]] = counts.get(i["severity"], 0) + 1
    report = {"films": sorted(results), "seconds": round(time.monotonic() - t_all, 1),
              "film_seconds": {k: v["seconds"] for k, v in results.items()}, "counts": counts,
              "data": {"agreement": pc.__dict__.get("agreement")}, "issues": issues}
    (OUT / "issues.yaml").write_text("# bin/film preqa (tools/preqa/_core.py): every predicted issue, errors first\n"
                                     + yaml.safe_dump(report, sort_keys=False, width=160, allow_unicode=True))
    if args.json:
        print(json.dumps(report, indent=1, default=str))
    else:
        for i in issues:
            if i["severity"] == "info" and not args.verbose:
                continue
            at = f" {i['time_s']:.2f} s" if isinstance(i["time_s"], (int, float)) else ""
            mv = f" [{i['measured']} vs {i['bar']}]" if i["measured"] is not None or i["bar"] is not None else ""
            print(f"{i['severity'].upper():5} {i['film'] or '-'}{at} {i['rule']}{mv}: {i['what']} ({i['fix']}; lane {i['lane']})")
        secs = ", ".join(f"{k} {v.get('total') or round(sum(x for x in v.values() if isinstance(x, (int, float))), 1)}"
                         for k, v in report["film_seconds"].items())
        print(f"film seconds: {secs}")
        print(f"preqa: {', '.join(f'{v} {k}' for k, v in sorted(counts.items(), key=lambda x: SEV.get(x[0], 3))) or 'no issues'}"
              f" in {report['seconds']} s; out/preqa/issues.yaml")
    return 1 if counts.get("error") else 0


# ---------- the round score (reviewer faults per minute) ----------
def score(rounds) -> int:
    sys.path.insert(0, str(PRED_DIR))
    import labels
    dirs = [Path(r) for r in rounds] or sorted(set(TMP.glob("examples-r[0-9]*")) | {TMP / f"examples-r{n}" for n in (3, 4, 5)})
    names = sorted({p.stem for p in (ROOT / "films").glob("*.yaml")})
    for d in dirs:
        if not d.is_dir():
            print(f"{d.name}: NOT MEASURED (no folder {d})")
            continue
        faults, minutes, measured, missing = 0, 0.0, [], []
        for n in names:
            rv = d / n / "review.md"
            if not rv.is_file():
                missing.append(n)
                continue
            r = labels.parse(rv)
            lines = len({f["text"] for f in r["faults"]})
            if r["duration_s"] is None:
                missing.append(f"{n} (review.md has no duration)")
                continue
            faults += lines
            minutes += r["duration_s"] / 60
            measured.append(f"{n} {lines} in {r['duration_s']:.1f} s")
        if not measured:
            print(f"{d.name}: NOT MEASURED (no review.md with a duration; {len(missing)} film(s) without one)")
            continue
        print(f"{d.name}: {faults / minutes:.1f} reviewer faults per minute of film ({faults} faults, {minutes:.2f} min, "
              f"{len(measured)} film(s)); NOT MEASURED: {', '.join(missing) or 'none'}")
        for m in measured:
            print(f"  {m}")
    return 0


def add_parser(sub):
    s = sub.add_parser("preqa", help="predict every issue before any render: gate tiers, rules per shot, determinism, "
                                     "unproven rules, stale xfails, review faults no rule catches (tools/preqa)")
    s.add_argument("films", nargs="*", help="film names or paths (default: every film in films/ and examples/)")
    s.add_argument("--json", action="store_true")
    s.add_argument("--jobs", type=int, default=int(os.environ.get("FILM_PREQA_JOBS", "5")))
    s.add_argument("--only", help="only these predictors (comma-separated names from tools/preqa/_predictors.yaml)")
    s.add_argument("--run-known", action="store_true", help="also run every tests/known id's test (slow) to find stale xfails")
    s.add_argument("--fail-fast", action="store_true", help="stop starting films after the first film with an error")
    s.add_argument("--fast", action="store_true", help="per film, stop at the first gate tier with a problem (no later predictors)")
    s.add_argument("--verbose", action="store_true", help="print info rows too")
    s.add_argument("--score", action="store_true", help="reviewer faults per minute of film per round folder (review.md)")
    s.add_argument("--from-films", type=Path, help="merge per-film results (DIR/<film>.json) instead of running the films")
    s.add_argument("--film-timeout", type=float, default=1800)
    s.add_argument("--worker", type=Path, help=argparse_hidden())
    s.add_argument("--worker-out", type=Path, help=argparse_hidden())
    return s


def argparse_hidden():
    import argparse
    return argparse.SUPPRESS


def cmd(a) -> int:
    if a.score:
        return score(a.films)
    if a.worker:
        only = set(a.only.split(",")) if a.only else None
        res = worker(a.worker.resolve(), only, a)
        a.worker_out.parent.mkdir(parents=True, exist_ok=True)
        a.worker_out.write_text(json.dumps(res, default=str))
        return 0
    return run(a)
