"""The film steps of `bin/film preflight` (tools/preflight.yaml names them; the runner is the generic
praisonai_motion.preflight). A hook is fn(ctx) -> [issue]; a parser is fn(outcome, ctx) -> [issue]. An issue is a dict:
severity (error|warn|info), what, and optionally rule, time_s, gap, area. Add a step: a function here (or any module)
and one entry in tools/preflight.yaml."""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
RUNPY_LINE = re.compile(r"^(run \S+ on \S+:|run \S+: \w+ \(rc|waiting: |REFUSED: )")


def _lines(o) -> list[str]:
    """The command's own output lines (the guarded runner's lines removed)."""
    return [l for l in (o.output or "").splitlines() if l.strip() and not RUNPY_LINE.match(l)]


def _opt(ctx, key, default):
    return ctx.step.options.get(key, default)


# ---------- tier 0: the machines and the repo ----------
def host_health(ctx) -> list:
    """Per host in tools/hosts.yaml: reachable, the venv (remote), free disk, load against its cap; then our stale runs
    and orphans (tools/runs.py's view). Hosts in parallel; a host that does not answer in 20 s is an error."""
    sys.path.insert(0, str(ctx.root / "tools"))
    import run as R
    _, hosts = R.load_hosts(ctx.root / "tools" / "hosts.yaml")
    min_gb = float(_opt(ctx, "min_free_gb", 8))

    def one(name, cfg):
        out = []
        venv = cfg["remote_venv"].replace("~", "$HOME", 1)
        disk = '"$HOME"' if cfg.get("ssh") else "/"
        script = (f"cat /proc/loadavg 2>/dev/null || sysctl -n vm.loadavg; "
                  + (f'test -x "{venv}/bin/python" && echo VENV_OK || echo VENV_MISSING; ' if cfg.get("ssh") else "")
                  + f"df -Pk {disk} | tail -1")
        try:
            r = R.sh(cfg, script, timeout=float(_opt(ctx, "ssh_timeout", 20)))
        except Exception as e:                                     # noqa: BLE001
            return [dict(severity="error", item=name, rule="unreachable", what=f"{name}: no answer ({type(e).__name__}: {e})")]
        if r.returncode not in (0, 1) or not r.stdout.strip():
            return [dict(severity="error", item=name, rule="unreachable", what=f"{name}: {(r.stderr or 'no output').strip()[-200:]}")]
        lines = r.stdout.strip().splitlines()
        load = float(re.findall(r"[\d.]+", lines[0])[0])
        if "VENV_MISSING" in r.stdout:
            out.append(dict(severity="error", item=name, rule="venv", what=f"{name}: no venv at {cfg['remote_venv']}"))
        free_gb = int(lines[-1].split()[3]) / 1024 / 1024
        if free_gb < min_gb:
            out.append(dict(severity="warn", item=name, rule="disk", what=f"{name}: {free_gb:.1f} GB free on {disk.strip(chr(34))} (under {min_gb:g})"))
        if load > float(cfg["max_load"]):
            out.append(dict(severity="warn", item=name, rule="load", what=f"{name}: load {load:.1f} over its cap {cfg['max_load']}"))
        out.append(dict(severity="info", item=name, rule="host", what=f"{name}: load {load:.1f}/{cfg['max_load']}, {free_gb:.0f} GB free"))
        return out

    with ThreadPoolExecutor(len(hosts)) as ex:
        res = [i for got in ex.map(lambda kv: one(*kv), hosts.items()) for i in got]
    r = subprocess.run([sys.executable, str(ctx.root / "tools" / "runs.py"), "--json"], cwd=ctx.root, capture_output=True,
                       text=True, timeout=120)
    try:
        d = json.loads(r.stdout)
    except ValueError:
        return res + [dict(severity="warn", rule="runs", what=f"tools/runs.py --json gave no JSON (NOT VERIFIED): {r.stderr[-200:]}")]
    for run in d["runs"]:
        if run["state"] == "overdue" or (run["state"] == "lost" and run["live_tree"]):
            res.append(dict(severity="warn", item=run["host"], rule="stale_run",
                            what=f"run {run['name']} is {run['state']} ({run['file']}): bin/film ps --kill-stale"))
    for o in d["orphans"]:
        res.append(dict(severity="warn", item=o["host"], rule="orphan", what=f"orphan pid {o['pid']}: {o['args'][:80]}"))
    for j in d.get("runnerless") or []:
        res.append(dict(severity="warn", item=j["host"], rule="runnerless",
                        what=f"remote job {j['name']} runs with no runner ({len(j['pids'])} processes): bin/film ps --kill-stale"))
    for h, p in (d.get("problems") or {}).items():
        res.append(dict(severity="warn", item=h, rule="runs", what=p))
    return res


def mutations(ctx) -> list:
    """tools/mutate.py --check (every pattern found exactly once) and mutation ids used twice."""
    out = []
    r = subprocess.run([sys.executable, str(ctx.root / "tools" / "mutate.py"), "--check"], cwd=ctx.root, capture_output=True,
                       text=True, timeout=120)
    for l in (r.stdout + r.stderr).splitlines():
        if l.strip() and not re.match(r"^\d+ mutations, 0 patterns", l):
            out.append(dict(severity="error", rule="mutate_check", what=l.strip()[:300]))
    if r.returncode and not out:
        out.append(dict(severity="error", rule="mutate_check", what=f"tools/mutate.py --check exit {r.returncode}"))
    seen = {}
    for f in sorted((ctx.root / "tools" / "mutations").glob("*.yaml")):
        for row in yaml.safe_load(f.read_text()) or []:
            name = str(row.get("name") or "")
            mid = name.split()[0] if name else ""
            if not (re.search(r"\d", mid) or re.match(r"^[A-Z]{2,}[a-z]+$", mid)):
                out.append(dict(severity="warn", rule="mutation_no_id",
                                what=f"tools/mutations/{f.name}: {name[:60]!r} has no id first (`tools/mutate.py ID` cannot pick it alone)"))
                continue
            seen.setdefault(mid, []).append(f.name)
    for mid, files in seen.items():
        if len(files) > 1:
            out.append(dict(severity="warn", rule="mutation_id_twice",
                            what=f"mutation id {mid} used {len(files)} times ({', '.join(sorted(set(files)))}): `tools/mutate.py {mid}` runs them all"))
    return out


def known_ids(ctx) -> list:
    """Every tests/known id still names a test function that exists, and a [film] parameter names a film."""
    out, films = [], {p.stem for d in ("films", "examples") for p in (ctx.root / d).glob("*.yaml")}
    src = {}
    for f in sorted((ctx.root / "tests" / "known").glob("*.yaml")):
        for k in (yaml.safe_load(f.read_text()) or {}):
            fname, _, tid = str(k).rpartition("::")
            fname = fname or "test_film.py"
            base, _, param = tid.partition("[")
            if fname not in src:
                p = ctx.root / "tests" / fname
                src[fname] = p.read_text() if p.is_file() else None
            if src[fname] is None:
                out.append(dict(severity="error", rule="known_id", item=f.stem, what=f"tests/known/{f.name}: {k}: no tests/{fname}"))
            elif not re.search(rf"^\s*(async\s+)?def {re.escape(base)}\(", src[fname], re.M):
                out.append(dict(severity="error", rule="known_id", item=f.stem,
                                what=f"tests/known/{f.name}: {k}: no test {base} in tests/{fname} (renamed or removed: drop or rename the line)"))
            elif param and f.stem != "_engine":
                film = param.rstrip("]").split("+")[0]
                if film not in films:
                    out.append(dict(severity="warn", rule="known_id", item=f.stem,
                                    what=f"tests/known/{f.name}: {k}: parameter {film!r} is no film"))
    return out


def _git_time(root, paths) -> tuple[float, str]:
    r = subprocess.run(["git", "log", "-1", "--format=%ct %h", "--", *paths], cwd=root, capture_output=True, text=True)
    if not r.stdout.strip():
        return 0.0, ""
    t, h = r.stdout.split()
    return float(t), h


def _page_inputs(root: Path, page: str) -> list:
    """The files a built page draws with: the page itself and every local script it loads (src="..."), as repo paths."""
    import re
    f = root / page
    out = [page]
    for src in re.findall(r'<script[^>]*\ssrc="([^"]+)"', f.read_text(errors="replace")):
        if "://" in src:
            continue
        q = (f.parent / src).resolve()
        try:
            out.append(str(q.relative_to(root.resolve())))
        except ValueError:
            pass
    return out


def ref_freshness(ctx) -> list:
    """Pixel references older than a later commit to the drawing code: the Mac-only pixel tests may fail or, worse,
    the references were never re-recorded after a deliberate change. Options: refs, drawing (path lists), pages
    ({ref: page}): a reference of one built page is judged against what that page loads (its scripts, the fonts and
    the browser setup), not every drawing file: tests/reference.json (the miras-letter scene page) was flagged as 134
    commits old while only 3 of them touched what the page loads (fonts/, bin/film_chromium.py) and its five frames were
    byte-identical (eng). verified ({ref: sha}): the commit at which the frames were last measured identical on the Mac,
    counted from instead of the reference's own commit (a re-record of identical bytes makes no commit)."""
    refs = _opt(ctx, "refs", ["tests/reference.json", "tests/reference_cams.json", "tests/chars_reference.json"])
    drawing0 = _opt(ctx, "drawing", ["src", "library", "fonts", "bin/film_chromium.py"])
    pages = _opt(ctx, "pages", {"tests/reference.json": "scenes/miras-letter/miras-letter.html"})
    out = []
    for ref in refs:
        drawing = drawing0
        if ref in pages and (ctx.root / pages[ref]).is_file():
            drawing = _page_inputs(ctx.root, pages[ref]) + [d for d in drawing0 if d in ("fonts", "bin/film_chromium.py")]
        if not (ctx.root / ref).exists():
            out.append(dict(severity="warn", rule="pixel_ref", what=f"{ref}: missing"))
            continue
        rt, rh = _git_time(ctx.root, [ref])
        rh = _opt(ctx, "verified", {}).get(ref) or rh    # a later commit at which the Mac's frames were measured byte-identical
        r = subprocess.run(["git", "rev-list", "--count", f"{rh}..HEAD", "--", *drawing], cwd=ctx.root, capture_output=True,
                           text=True) if rh else None
        n = int(r.stdout.strip() or 0) if r and r.returncode == 0 else 0
        if n:
            dt, dh = _git_time(ctx.root, drawing)
            out.append(dict(severity="warn", rule="pixel_ref",
                            what=f"{ref} (recorded {rh}) is older than {n} commit(s) to the drawing code (newest {dh}): "
                                 "run the Mac pixel tests; re-record only after proving the change was meant"))
        else:
            out.append(dict(severity="info", rule="pixel_ref", what=f"{ref}: fresh (no drawing commit since {rh})"))
    return out


# ---------- per film: parsers of the guarded commands ----------
def parse_check(o, ctx) -> list:
    """bin/film check: each problem line is an error (the count line and the runner's lines left out)."""
    if o.rc == 0:
        return []
    return [dict(severity="error", rule="compile", what=l.strip()[:300]) for l in _lines(o)
            if not re.match(r"^\d+ problems?$", l.strip())][:40]


def parse_gate(o, ctx) -> list:
    """bin/film gate --json: every problem of the tier it stopped at; the tier in `rule`."""
    text = "\n".join(_lines(o))
    a, b = text.find("{"), text.rfind("}")
    if a < 0 or b < a:
        return [] if o.rc == 0 else [dict(severity="error", rule="gate", what=f"no gate report (exit {o.rc}): {' | '.join(_lines(o)[-3:])}")]
    rep = json.loads(text[a:b + 1])
    out = []
    for t in rep.get("tiers", []):
        for check, ms in (t.get("problems") or {}).items():
            for msg in ms:
                out.append(dict(severity="error", rule=f"{t['tier']}:{check}", what=str(msg)[:300]))
        warned = t.get("warnings") or []
        for check, ms in (warned.items() if isinstance(warned, dict) else [("", warned)]):
            for msg in ms:
                m = re.match(r"^\[(\w+)\] ", str(msg))
                out.append(dict(severity="warn", rule=f"{t['tier']}:{check or (m.group(1) if m else 'warning')}",
                                what=str(msg)[:300]))
    if not rep.get("ok") and not out:
        out.append(dict(severity="error", rule="gate", what=f"gate stopped at {rep.get('stopped')}"))
    return out


MARK = "@@PREFLIGHT_JSON@@"


def parse_preqa(o, ctx) -> list:
    """bin/film preqa --worker: the film's rows (rules + predictors). The worker's JSON is kept in
    out/preflight/preqa/<film>.json for the global merge (preqa --from-films)."""
    text = "\n".join(_lines(o))
    if MARK not in text:
        return [dict(severity="error", rule="preqa", what=f"no worker result (exit {o.rc}): {' | '.join(_lines(o)[-3:])}")]
    res = json.loads(text.split(MARK, 1)[1].strip().splitlines()[0])
    d = ctx.root / "out" / "preflight" / "preqa"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{ctx.item}.json").write_text(json.dumps(res))
    return [_from_preqa(i) for i in res["issues"]]


def _from_preqa(i: dict) -> dict:
    return dict(severity=i.get("severity") or "warn", rule=i.get("rule"), time_s=i.get("time_s"), gap=i.get("gap"),
                area=i.get("lane"), predictor=i.get("predictor"), what=str(i.get("what"))[:300], fix=i.get("fix"))


def preqa_global(ctx) -> list:
    """The static and global preqa predictors (unproven rules, inline rules, stale strict xfails, rule agreement) over
    the per-film results the preqa step kept: `bin/film preqa --from-films`. Films whose worker did not finish are
    NOT MEASURED rows (preqa says so itself)."""
    films = ctx.items.get("films") or sorted(p.stem for p in (ctx.root / "out" / "preflight" / "preqa").glob("*.json"))
    preds = _opt(ctx, "predictors", ["inline_rules", "unproven_rules", "stale_xfail", "rule_agreement"])
    cmd = [sys.executable, str(ctx.root / "bin" / "film"), "preqa", *films, "--from-films",
           str(ctx.root / "out" / "preflight" / "preqa"), "--only", ",".join(preds), "--json"]
    r = subprocess.run(cmd, cwd=ctx.root, capture_output=True, text=True, timeout=float(_opt(ctx, "timeout", 600)))
    try:
        rep = json.loads(r.stdout)
    except ValueError:
        return [dict(severity="error", rule="preqa_global", what=f"no JSON from preqa --from-films (exit {r.returncode}): {r.stderr[-300:]}")]
    keep = set(preds)
    return [dict(_from_preqa(i), item=i.get("film")) for i in rep["issues"] if i.get("predictor") in keep]


def parse_least_bad(o, ctx) -> list:
    """tools/preqa/_least_bad.py FILM: shots of the automatic cut that settled for a least-bad camera."""
    rows = [json.loads(l) for l in _lines(o) if l.startswith("{")]
    if not rows:
        return [dict(severity="error", rule="least_bad", what=f"no result (exit {o.rc}): {' | '.join(_lines(o)[-3:])}")]
    out = []
    for r in rows:
        if r["least_bad"]:
            times = ", ".join(f"{e}@{t}" for e, t, _ in r["rows"][:6])
            out.append(dict(severity="warn", rule="least_bad", measured=r["least_bad"],
                            what=f"{r['least_bad']} of {r['shots']} shots settle for a least-bad camera ({times}); "
                                 "why: python3 tools/preqa/_lb_why.py"))
        else:
            out.append(dict(severity="info", rule="least_bad", measured=0, what=f"0 of {r['shots']} shots least-bad"))
    return out


# ---------- the owner area of an issue ----------
_LANES: dict = {}


def area_of(issue: dict) -> str:
    """tools/preqa/_lanes.yaml: by_step (preflight steps), by_rule, by_fix, default."""
    if not _LANES:
        _LANES.update(yaml.safe_load((ROOT / "tools" / "preqa" / "_lanes.yaml").read_text()))
    return ((_LANES.get("by_rule") or {}).get(issue.get("rule"))
            or (_LANES.get("by_rule") or {}).get(issue.get("predictor"))
            or (_LANES.get("by_fix") or {}).get(issue.get("fix"))
            or (_LANES.get("by_step") or {}).get(issue.get("step"))
            or _LANES.get("default", "lead"))
