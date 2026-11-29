"""Preflight: every cheap check before the real work, as plugins in one YAML, run cheapest tier first, items in
parallel, into ONE issue register. Generic: the checks themselves live in the YAML and the hook modules it names.

    items: {films: {glob: films/*.yaml}}
    executor: {kind: runpy, run_py: tools/run.py, wait: 600}   # how command steps run (praisonai_motion.flow executors)
    hooks: tools/preflight_hooks.py          # where a bare hook/parse name is looked up (module or file.py)
    areas: area_of                           # issue -> owner area (a hook name); optional
    register: out/preflight/issues.yaml
    steps:
      - id: host_health                      # a python hook: fn(ctx) -> [issue]
        tier: 0
        hook: host_health
      - id: compile                          # a command: run per item through the executor
        tier: 1
        per: films
        run: python3 bin/film check films/{film}.yaml
        parse: parse_check                   # fn(outcome, ctx) -> [issue]; default: exit != 0 is one error issue
        host: auto
        cpus: 1
        timeout: 600
      - id: gate
        tier: 2
        per: films
        needs: [compile]                     # same item: gate[demo-cams] waits for compile[demo-cams]; skipped if it failed
        run: ...

Resume by input hash: a command step that names its inputs is skipped when they did not change since the last pass,
and its output from then is parsed again (out/preflight/cache.json beside the register; `resume=False` / --no-resume runs all):

      - id: compile
        inputs: [films/{film}.yaml]          # globs ({film}/{item} filled); with
        inputs_from: {yaml: src/load.yaml, key: engine}   # more globs read from a YAML list (one list, not two)

    The key is the command line + every input file's sha256; only a run whose exit is in ok_rc is kept (a refused,
    timed-out or crashed run is run again next time).

An issue: {step, item, severity: error|warn|info, what, area, rule, time_s, gap} (missing keys are None).
A step blocks what needs it when its command exits non-zero (or a hook raises). `fast=True` runs tier by tier and
stops after the first tier with an error; otherwise every step starts as soon as its needs are met (tier = start order).
"""
from __future__ import annotations

import glob as _glob
import hashlib
import json
import os
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import yaml

from ..flow.core import FAILED, SKIPPED, Flow, Node, Outcome, fill, load_object, make_executor, resolve_items

SEV = {"error": 0, "warn": 1, "info": 2}
FIELDS = ("severity", "item", "step", "area", "rule", "time_s", "gap", "what")


def issue(**kw) -> dict:
    row = {k: kw.get(k) for k in FIELDS}
    row["severity"] = row["severity"] if row["severity"] in SEV else "error"
    row.update({k: v for k, v in kw.items() if k not in row})
    return row


@dataclass
class Step:
    id: str
    tier: float = 0
    per: str | None = None
    run: str | None = None
    hook: Callable | None = None
    parse: Callable | None = None
    needs: list = field(default_factory=list)
    after: list = field(default_factory=list)
    host: str | None = None
    cpus: float | None = None
    timeout: float = 900
    ok_rc: list = field(default_factory=lambda: [0])
    doc: str = ""
    options: dict = field(default_factory=dict)
    inputs: list | None = None      # globs: the step is resumed by their hash (None: always run)
    shared_inputs: list | None = None  # globs from inputs_from: a change here cools every host's cache (WD15)


@dataclass
class Ctx:
    """What a hook gets: root, the step, its item (None for a global step), every item list, the run's options, the
    issues and outcomes of steps already finished (by task id), and the executor (to run a command the same way)."""
    root: Path
    step: Step
    item: str | None
    items: dict
    options: dict
    issues: list
    outcomes: dict
    executor: Any


class Preflight:
    def __init__(self, steps: list[Step], items: dict | None = None, root: Path | None = None, executor: dict | None = None,
                 register: str = "out/preflight/issues.yaml", area_of: Callable | None = None):
        self.steps, self.items, self.root = steps, dict(items or {}), Path(root or os.getcwd())
        self.executor_spec, self.register, self.area_of = executor or {"kind": "local"}, register, area_of
        ids = [s.id for s in steps]
        for s in steps:
            if not s.run and not s.hook:
                raise ValueError(f"preflight step {s.id}: give run (a command) or hook (a function)")
            for n in s.needs + s.after:
                if n not in ids:
                    raise ValueError(f"preflight step {s.id} needs {n!r}, which is no step")
        if len(set(ids)) != len(ids):
            raise ValueError(f"preflight step ids used twice: {sorted({i for i in ids if ids.count(i) > 1})}")

    @classmethod
    def load(cls, src, root: Path | None = None) -> "Preflight":
        if isinstance(src, dict):
            d = src
        elif isinstance(src, Path) or (isinstance(src, str) and "\n" not in src and Path(src).is_file()):
            d = yaml.safe_load(Path(src).read_text()) or {}
        else:
            d = yaml.safe_load(src) or {}
        root = Path(root or d.get("root") or Path.cwd())
        hooks = d.get("hooks")

        def obj(name):
            if name is None or callable(name):
                return name
            if ":" in name:
                return load_object(name, root)
            if not hooks:
                raise ValueError(f"{name!r}: write module:name, or set hooks: in the preflight YAML")
            return load_object(f"{hooks}:{name}", root)

        steps = []
        for s in d.get("steps") or []:
            if "id" not in s:
                raise ValueError(f"a preflight step has no id: {s}")
            known = {"id", "tier", "per", "run", "hook", "parse", "needs", "after", "host", "cpus", "timeout", "ok_rc", "doc",
                     "inputs", "inputs_from"}
            needs, after = s.get("needs") or [], s.get("after") or []
            steps.append(Step(id=s["id"], tier=float(s.get("tier", 0)), per=s.get("per"), run=s.get("run"),
                              hook=obj(s.get("hook")), parse=obj(s.get("parse")),
                              needs=[needs] if isinstance(needs, str) else list(needs),
                              after=[after] if isinstance(after, str) else list(after), host=s.get("host"), cpus=s.get("cpus"),
                              timeout=float(s.get("timeout", 900)), ok_rc=list(s.get("ok_rc", [0])), doc=s.get("doc", ""),
                              options={k: v for k, v in s.items() if k not in known},
                              inputs=_input_globs(s, root),
                              shared_inputs=_shared_input_globs(s, root)))
        return cls(steps, d.get("items"), root, d.get("executor"), d.get("register", "out/preflight/issues.yaml"),
                   obj(d.get("areas")))

    # ---------- the run ----------
    def run(self, executor=None, fast: bool = False, only: list | None = None, only_items: dict | None = None,
            options: dict | None = None, say: Callable = print, dry_run: bool = False, resume: bool = True) -> dict:
        """Run the steps; returns the report (also written to `register`): {seconds, counts, steps, issues}."""
        t0 = time.monotonic()
        cache = InputCache(self.root / Path(self.register).parent / "cache.json", self.root) if self.register else None
        steps = [s for s in self.steps if not only or s.id in only]
        keep = {s.id for s in steps}
        ex = executor if executor is not None or dry_run else make_executor(self.executor_spec, self.root)
        issues, outcomes, timings = [], {}, {}
        opts = dict(options or {})
        lists = {k: v for k, v in ((k, resolve_items(sp, self.root)) for k, sp in self.items.items())}
        for k, want in (only_items or {}).items():
            if k in lists:
                lists[k] = [x for x in lists[k] if x in want]
        lock = __import__("threading").Lock()
        memo = RunMemory(self.root / Path(self.register).parent / "last.json") if self.register else None
        shared_now = {s.id: cache.key(s.id, s.shared_inputs) for s in steps if cache and s.shared_inputs}
        cold_steps = {sid for sid, h in shared_now.items() if memo and memo.shared.get(sid) and memo.shared.get(sid) != h}
        if memo and ex is not None and isinstance(getattr(ex, "hosts", None), dict):
            for tid, h in memo.hosts.items():     # affinity on a step itself: the host its cache is warm on
                if tid.partition("[")[0] in cold_steps:
                    continue                      # engine changed: every host is cold, spread across all hosts (WD15)
                ex.hosts.setdefault(tid, h)
        if memo:                                  # the slowest item first: it is the run's critical path
            lists = {k: memo.slowest_first(v) for k, v in lists.items()}

        def node(s: Step, names: set) -> Node:
            def fn(task):
                ctx = Ctx(self.root, s, task.item, lists, opts, issues, outcomes, ex)
                base = {"step": s.id, "item": task.item}
                # the key even with resume off: a --no-resume pass still stores its results for the next pass (ops)
                key = cache.key(task.cmd, [fill(g, task.values) for g in s.inputs]) \
                    if (cache and s.run and s.inputs is not None) else None
                hit = cache.get(task.id, key) if key and resume else None
                broke = False
                try:
                    if hit:                       # the last pass's output, parsed again (a parser may keep files)
                        o = Outcome(hit["rc"], hit.get("output", ""), 0.0, hit.get("host"),
                                    {"queued_s": 0.0, "cached": True})
                        say(f"fresh {task.id}: inputs unchanged since {time.strftime('%H:%M', time.localtime(hit['at']))}")
                        got = (s.parse(o, ctx) or []) if s.parse else []
                    elif s.hook:
                        got, o = s.hook(ctx) or [], Outcome(0)
                    else:
                        o = ex.run(task)
                        got = (s.parse(o, ctx) or []) if s.parse else []
                except Exception as e:            # noqa: BLE001  a broken hook or parser is an issue, never lost
                    broke = True
                    o = locals().get("o") or Outcome(1)
                    o = Outcome(1, o.output, o.seconds, o.host, o.data)
                    got = [{"severity": "error", "rule": "preflight",
                            "what": f"{'hook' if s.hook else 'parser'} of step {s.id} failed: {type(e).__name__}: {e}"}]
                if key and not hit and not broke and o.rc in s.ok_rc:
                    cache.put(task.id, key, {"rc": o.rc, "host": o.host, "output": o.output or ""})
                if o.rc not in s.ok_rc and not any((g.get("severity") == "error") for g in got):
                    tail = [l for l in (o.output or "").strip().splitlines() if l.strip()][-3:]
                    got.append({"severity": "error", "what": f"exit {o.rc}: {' | '.join(tail) or 'no output'}"})
                rows = []
                for g in got:
                    r = issue(**{**base, **g})
                    if not r.get("area") and self.area_of:
                        r["area"] = self.area_of(r)
                    rows.append(r)
                with lock:
                    issues.extend(rows)
                    outcomes[task.id] = o
                    timings[task.id] = round(o.seconds, 1) if o.seconds else None
                rc = o.rc if o.rc not in s.ok_rc else 0
                return Outcome(rc, o.output, o.seconds, o.host, o.data)
            return Node(id=s.id, cmd=s.run, fn=fn, needs=[n for n in s.needs if n in names],
                        after=[n for n in s.after if n in names], per=s.per, host=s.host,
                        cpus=s.cpus, timeout=s.timeout, priority=s.tier, extra=dict(s.options))

        tiers = sorted({s.tier for s in steps})
        groups = [[s for s in steps if s.tier == t] for t in tiers] if fast else [steps]
        done, stopped_at = {}, None
        for g in groups:
            names = {s.id for s in g}
            fl = Flow([node(s, names) for s in g], lists, root=self.root)   # earlier tiers arrive through `done`
            # needs on earlier tiers: give the flow those results under this tier's task ids
            pre = {}
            for s in g:
                for need in s.needs:
                    if need not in names and need in keep:
                        for tid, r in done.items():
                            if tid == need or tid.startswith(need + "["):
                                pre[tid] = r
            if pre:
                fl = _with_external_needs(fl, g, pre)
            s_ = fl.run(executor=ex, only_items=only_items, say=say, dry_run=dry_run, done=pre)
            done.update(s_.results)
            if fast and any(i["severity"] == "error" for i in issues):
                stopped_at = g[0].tier
                say(f"preflight --fast: stopped after tier {stopped_at:g} (errors)")
                break
        never = [s.id for s in steps if not any(t == s.id or t.startswith(s.id + "[") for t in done)]
        for sid in never:
            issues.append(issue(step=sid, severity="info", what=f"not run: --fast stopped at tier {stopped_at:g}"))
        for tid, r in done.items():
            if r.state == SKIPPED:
                sid, _, it = tid.partition("[")
                issues.append(issue(step=sid, item=it.rstrip("]") or None, severity="info", what=f"skipped: {r.why}"))
        qs = [(r.data or {}).get("queued_s") or 0 for r in done.values() if isinstance(r.data, dict)]
        queue = {"sum_s": round(sum(qs), 1), "max_s": round(max(qs, default=0), 1),
                 "longest": max(((r.data or {}).get("queued_s") or 0, t) for t, r in done.items()
                                if isinstance(r.data, dict))[1] if qs else None}
        for i in issues:
            if not i.get("area") and self.area_of:
                i["area"] = self.area_of(i)
        issues.sort(key=lambda i: (SEV.get(i["severity"], 3), str(i.get("item") or "~"), str(i["step"])))
        counts = {}
        for i in issues:
            counts[i["severity"]] = counts.get(i["severity"], 0) + 1
        if cache and not dry_run:
            cache.save()
        if memo and not dry_run:
            memo.update(done, shared_now)
            memo.save()
        report = {"seconds": round(time.monotonic() - t0, 1), "counts": counts,
                  "steps": {t: {"state": r.state, "seconds": round(r.seconds, 1), "host": r.host, "why": r.why,
                                "queued_s": (r.data or {}).get("queued_s") if isinstance(r.data, dict) else None,
                                **({"cached": True} if isinstance(r.data, dict) and r.data.get("cached") else {})}
                            for t, r in done.items()},
                  "stopped_at_tier": stopped_at, "queue": queue, "issues": issues}
        if not dry_run and self.register:
            p = self.root / self.register
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("# preflight (praisonai_motion.preflight): every issue found before the work, errors first\n"
                         + yaml.safe_dump(report, sort_keys=False, width=160, allow_unicode=True, default_flow_style=None))
        report["failed"] = bool(counts.get("error")) or any(r.state == FAILED for r in done.values())
        return report


def _shared_input_globs(s: dict, root: Path) -> list | None:
    """Shared input globs from `inputs_from: {yaml, key}` (the engine files shared across all items); None when absent."""
    src = s.get("inputs_from")
    if not src:
        return None
    d = yaml.safe_load((Path(root) / src["yaml"]).read_text()) or {}
    for k in str(src["key"]).split("."):
        d = d[k]
    return list(d)


def _input_globs(s: dict, root: Path) -> list | None:
    """A step's input globs: `inputs:` plus the list `inputs_from: {yaml, key}` names; None when it gives neither."""
    if "inputs" not in s and "inputs_from" not in s:
        return None
    globs = list(s.get("inputs") or [])
    shared = _shared_input_globs(s, root)
    if shared:
        globs += shared
    return globs


class RunMemory:
    """What the last passes measured, per task id: the host it ran on and its working seconds (queue time left out).
    A step with `affinity: [itself]` asks for its last host (that host's film cache is warm: a cold measured cut on
    another host took 244 s where the warm one took 4 s, ops 22 Nov), and per-item lists start their slowest item
    first (the critical path). A cached (resumed) task keeps its old row."""

    def __init__(self, path: Path):
        self.path = Path(path)
        try:
            d = json.loads(self.path.read_text())
        except (OSError, ValueError):
            d = {}
        self.hosts, self.seconds = dict(d.get("hosts") or {}), dict(d.get("seconds") or {})
        self.shared = dict(d.get("shared") or {})

    def slowest_first(self, items: list) -> list:
        def work(it):
            got = [v for t, v in self.seconds.items() if t.endswith(f"[{it}]")]
            return sum(got) if got else float("inf")      # never measured: may be the slowest, so early
        return sorted(items, key=lambda it: -work(it))    # stable: equal ones keep their order

    def update(self, done: dict, shared: dict | None = None):
        for tid, r in done.items():
            d = r.data if isinstance(r.data, dict) else {}
            if d.get("cached") or r.state != "ok" or not r.host:
                continue
            self.hosts[tid] = r.host
            self.seconds[tid] = round(max(0.0, (r.seconds or 0) - (d.get("queued_s") or 0)), 1)
        if shared:
            self.shared.update(shared)

    def save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps({"hosts": self.hosts, "seconds": self.seconds, "shared": self.shared}, indent=1, sort_keys=True))
            tmp.replace(self.path)
        except OSError:
            pass


class InputCache:
    """task id -> {key, rc, host, output, at}: the last pass of each command step that names its inputs. The key is the
    command + the sha256 of every input file (file hashes memoised by size and mtime within a run)."""

    def __init__(self, path: Path, root: Path):
        self.path, self.root, self.lock = Path(path), Path(root), threading.Lock()
        try:
            self.rows = json.loads(self.path.read_text())
        except (OSError, ValueError):
            self.rows = {}
        self._sha: dict = {}

    def _file(self, f: str) -> str:
        p = self.root / f
        st = p.stat()
        k = (f, st.st_size, st.st_mtime_ns)
        with self.lock:
            if k in self._sha:
                return self._sha[k]
        h = hashlib.sha256(p.read_bytes()).hexdigest()
        with self.lock:
            self._sha[k] = h
        return h

    def files(self, globs: list) -> list:
        out = set()
        for g in globs:
            for hit in _glob.glob(str(self.root / g), recursive=True):
                hp = Path(hit)
                if hp.is_file() and "__pycache__" not in hp.parts:
                    out.add(str(hp.relative_to(self.root)))
        return sorted(out)

    def key(self, cmd: str, globs: list) -> str:
        h = hashlib.sha256(str(cmd).encode())
        for f in self.files(globs):
            h.update(f"\0{f}\0{self._file(f)}".encode())
        return h.hexdigest()

    def get(self, tid: str, key: str) -> dict | None:
        r = self.rows.get(tid)
        return r if r and r.get("key") == key else None

    def put(self, tid: str, key: str, row: dict):
        with self.lock:
            self.rows[tid] = {**row, "key": key, "at": time.time()}

    def save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.rows, default=str))
            tmp.replace(self.path)
        except OSError:
            pass


def _with_external_needs(fl: Flow, group: list, pre: dict) -> Flow:
    """Re-attach needs on steps of earlier tiers (already run, in `pre`) so a failed compile still skips its gate."""
    by_id = {s.id: s for s in group}
    orig_tasks = fl.tasks

    def tasks(only_items=None):
        ts = orig_tasks(only_items)
        for t in ts:
            for need in by_id[t.node.id].needs:
                if need in by_id:
                    continue
                if t.item is not None and f"{need}[{t.item}]" in pre:
                    t.needs.append(f"{need}[{t.item}]")
                else:
                    t.needs += [k for k in pre if k == need or k.startswith(need + "[")]
        return ts

    fl.tasks = tasks
    return fl


def table(report: dict, verbose: bool = False, width: int = 110) -> list[str]:
    """Errors (and warnings) one per line; info counted. Columns: severity, item, step, area, what."""
    rows = [i for i in report["issues"] if verbose or i["severity"] != "info"]
    out = [f"{'sev':5} {'item':14} {'step':16} {'area':10} what"]
    for i in rows:
        what = str(i.get("what") or "").replace("\n", " ")
        out.append(f"{i['severity'][:5]:5} {str(i.get('item') or '-')[:14]:14} {str(i['step'])[:16]:16} "
                   f"{str(i.get('area') or '-')[:10]:10} {what[:width]}")
    c = report["counts"]
    out.append(f"preflight: {', '.join(f'{c[k]} {k}' for k in ('error', 'warn', 'info') if c.get(k)) or 'no issues'} "
               f"in {report['seconds']} s")
    q = report.get("queue") or {}
    if q.get("max_s"):
        out.append(f"queued for a host: {q['sum_s']} s in all, longest {q['max_s']} s ({q['longest']})")
    return out
