"""A small DAG runner: nodes with needs, fanned out per item, run in parallel through a pluggable executor.

Generic: nothing here knows about films, hosts or tests. A flow is YAML (or a dict):

    items:                      # named lists a node can fan out over
      films: {glob: films/*.yaml}         # file stems; or a plain list [a, b]; or {cmd: "ls ..."} (one per line)
    vars: {hosts: "mac,dgxspark:3"}       # {name} in a cmd is replaced (only known names; other braces stay)
    executor: {kind: local}               # or runpy (tools/run.py), or "package.module:Class"; options beside kind
    nodes:
      - id: build
        cmd: make {film}
        per: films                        # one task per item: build[demo-cams] ...; {item} and {film} in cmd
        as: film                          # the item's name in cmd (default: the list name without a trailing s)
        needs: [prep]                     # a per node needing a per node of the same list: the same item only
        host: auto                        # executor hints
        cpus: 2
        timeout: 1800
        inputs: [films/{film}.yaml, src]  # --resume: skipped when every output is newer than every input
        outputs: [out/{film}.mp4]
        on_fail: "read out/preflight/issues.yaml, fix, then run again"
      - id: merge
        per: branches
        chain: test                       # merge[b2] also needs test[b1]: the items one after another, in list order
    items:
      branches: {args: true}             # the command line's names (python3 -m praisonai_motion.flow F.yaml a b)

Independent tasks start at once; a failing task stops only the tasks that need it (directly or not); the rest run on.
Run order among ready tasks: `priority` (lower first), then file order.
"""
from __future__ import annotations

import glob as _glob
import importlib
import os
import re
import subprocess
import sys
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import yaml

OK, FAILED, SKIPPED, FRESH, PLANNED = "ok", "failed", "skipped", "fresh", "planned"
_VAR = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")


def fill(text: str, values: dict) -> str:
    """{name} -> values[name] for known names only: a shell `{}` or awk `{print}` stays as written."""
    return _VAR.sub(lambda m: str(values[m.group(1)]) if m.group(1) in values else m.group(0), str(text))


@dataclass
class Node:
    id: str
    cmd: str | None = None
    fn: Callable | None = None          # a python callable instead of a command: fn(task) -> int | Outcome
    needs: list = field(default_factory=list)
    after: list = field(default_factory=list)   # order only: wait for these to end, whatever their state
    per: str | None = None
    as_: str | None = None
    host: str | None = None
    cpus: float | None = None
    timeout: float = 3600
    inputs: list = field(default_factory=list)
    outputs: list = field(default_factory=list)
    env: dict = field(default_factory=dict)
    priority: float = 0
    on_fail: str | None = None
    extra: dict = field(default_factory=dict)   # any other key from the YAML, for executors and wrappers

    KEYS = {"id", "cmd", "fn", "needs", "after", "per", "as", "host", "cpus", "timeout", "inputs", "outputs", "env", "priority",
            "on_fail"}

    @classmethod
    def from_dict(cls, d: dict) -> "Node":
        if "id" not in d:
            raise ValueError(f"a node has no id: {d}")
        if not d.get("cmd") and not d.get("fn"):
            raise ValueError(f"node {d['id']}: give cmd (a shell command) or fn (module:function)")
        fn = d.get("fn")
        if isinstance(fn, str):
            fn = load_object(fn)
        needs, after = d.get("needs") or [], d.get("after") or []
        return cls(id=str(d["id"]), cmd=d.get("cmd"), fn=fn, needs=[needs] if isinstance(needs, str) else list(needs),
                   after=[after] if isinstance(after, str) else list(after),
                   per=d.get("per"), as_=d.get("as"), host=d.get("host"), cpus=d.get("cpus"),
                   timeout=float(d.get("timeout", 3600)), inputs=list(d.get("inputs") or []),
                   outputs=list(d.get("outputs") or []), env=dict(d.get("env") or {}), priority=float(d.get("priority", 0)),
                   on_fail=d.get("on_fail"), extra={k: v for k, v in d.items() if k not in cls.KEYS})


@dataclass
class Task:
    id: str
    node: Node
    item: str | None
    cmd: str | None
    needs: list
    values: dict
    inputs: list
    outputs: list
    cwd: Path
    after: list = field(default_factory=list)

    @property
    def host(self):
        return self.node.host

    @property
    def cpus(self):
        return self.node.cpus

    @property
    def timeout(self):
        return self.node.timeout


@dataclass
class Outcome:
    rc: int
    output: str = ""
    seconds: float = 0.0
    host: str | None = None
    data: Any = None


@dataclass
class Result:
    task: str
    state: str
    rc: int | None = None
    seconds: float = 0.0
    why: str = ""
    output: str = ""
    host: str | None = None
    data: Any = None


class Summary:
    def __init__(self, results: dict, order: list, seconds: float):
        self.results, self.order, self.seconds = results, order, seconds

    def by_state(self, state):
        return [t for t in self.order if self.results[t].state == state]

    @property
    def ok(self) -> bool:
        return not self.by_state(FAILED) and not self.by_state(SKIPPED)

    def lines(self) -> list[str]:
        out = []
        for t in self.order:
            r = self.results[t]
            extra = f" ({r.why})" if r.why else ""
            host = f" on {r.host}" if r.host else ""
            out.append(f"  {r.state:8} {t}{host} {r.seconds:.0f}s{extra}")
        counts = {s: len(self.by_state(s)) for s in (OK, FRESH, FAILED, SKIPPED, PLANNED)}
        out.append("flow: " + ", ".join(f"{v} {k}" for k, v in counts.items() if v) + f" in {self.seconds:.0f} s")
        return out


def load_object(spec: str, root: Path | None = None):
    """'package.module:name' or 'path/to/file.py:name' -> the object."""
    mod, _, name = spec.rpartition(":")
    if not mod:
        raise ValueError(f"{spec!r}: write module:name")
    if mod.endswith(".py"):
        p = Path(mod)
        if not p.is_absolute() and root:
            p = Path(root) / p
        spec_ = importlib.util.spec_from_file_location(f"_pm_{p.stem}_{abs(hash(str(p)))}", p)
        m = importlib.util.module_from_spec(spec_)
        sys.modules[spec_.name] = m
        spec_.loader.exec_module(m)
    else:
        if root and str(root) not in sys.path:
            sys.path.insert(0, str(root))
        m = importlib.import_module(mod)
    return getattr(m, name)


def resolve_items(spec, root: Path) -> list[str]:
    if isinstance(spec, list):
        return [str(x) for x in spec]
    if isinstance(spec, dict) and "glob" in spec:
        return sorted(Path(p).stem for p in _glob.glob(str(root / spec["glob"])))
    if isinstance(spec, dict) and "args" in spec:
        return [str(x) for x in (spec.get("value") or [])]          # filled from the command line (Flow.load args=)
    if isinstance(spec, dict) and "cmd" in spec:
        r = subprocess.run(["bash", "-c", spec["cmd"]], cwd=root, capture_output=True, text=True, timeout=120)
        return [l.strip() for l in r.stdout.splitlines() if l.strip()]
    raise ValueError(f"items: a list, {{glob: ...}} or {{cmd: ...}}, not {spec!r}")


def _newest(paths: list, root: Path) -> float | None:
    """The newest mtime over files and folders (walked); None when nothing exists."""
    best = None
    for p in paths:
        for hit in _glob.glob(str(root / p), recursive=True) or []:
            hp = Path(hit)
            files = [hp] if hp.is_file() else [f for f in hp.rglob("*") if f.is_file()]
            for f in files:
                m = f.stat().st_mtime
                best = m if best is None or m > best else best
    return best


def fresh(task: Task) -> bool:
    """Every output exists and is newer than every input (no outputs declared: never fresh)."""
    if not task.outputs:
        return False
    oldest_out = None
    for o in task.outputs:
        hits = _glob.glob(str(task.cwd / o), recursive=True)
        if not hits:
            return False
        for h in hits:
            m = Path(h).stat().st_mtime
            oldest_out = m if oldest_out is None or m < oldest_out else oldest_out
    newest_in = _newest(task.inputs, task.cwd)
    return newest_in is None or oldest_out >= newest_in


class Flow:
    def __init__(self, nodes: list[Node], items: dict | None = None, vars: dict | None = None, root: Path | None = None,
                 executor: dict | None = None, name: str = "flow"):
        self.nodes, self.items_spec, self.vars = nodes, dict(items or {}), dict(vars or {})
        self.root, self.executor_spec, self.name = Path(root or os.getcwd()), executor or {"kind": "local"}, name
        ids = [n.id for n in nodes]
        dup = {i for i in ids if ids.count(i) > 1}
        if dup:
            raise ValueError(f"node ids used twice: {sorted(dup)}")
        for n in nodes:
            for need in n.needs + n.after:
                if need not in ids:
                    raise ValueError(f"node {n.id} needs {need!r}, which is no node (nodes: {', '.join(ids)})")
            if n.per and n.per not in self.items_spec:
                raise ValueError(f"node {n.id}: per {n.per!r} is no list in items ({', '.join(self.items_spec) or 'none'})")
            ch = n.extra.get("chain")
            if ch is not None:
                ch = n.id if ch is True else ch
                dep = next((m for m in nodes if m.id == ch), None)
                if not n.per or dep is None or dep.per != n.per:
                    raise ValueError(f"node {n.id}: chain {ch!r} must be a node of the same per list ({n.per})")

    @classmethod
    def load(cls, src, root: Path | None = None, vars: dict | None = None, args: list | None = None) -> "Flow":
        """A flow from a YAML file path, YAML text or a dict. root: where commands run and globs resolve (default: the
        folder holding the file's `root:` key, else the current folder). args: the names for a list `{args: true}`."""
        if isinstance(src, dict):
            d, base = src, None
        elif isinstance(src, Path) or (isinstance(src, str) and "\n" not in src and Path(src).is_file()):
            d, base = yaml.safe_load(Path(src).read_text()) or {}, Path(src)
        else:
            d, base = yaml.safe_load(src) or {}, None
        r = root or (Path(d["root"]) if d.get("root") else Path.cwd())
        items = dict(d.get("items") or {})
        for k, spec in items.items():
            if isinstance(spec, dict) and spec.get("args"):
                if not args:
                    raise ValueError(f"items {k}: give the names on the command line")
                items[k] = {"args": True, "value": list(args)}
        d = {**d, "items": items}
        return cls([Node.from_dict(n) for n in d.get("nodes") or []], d.get("items"), {**(d.get("vars") or {}), **(vars or {})},
                   r, d.get("executor"), d.get("name") or (base.stem if base else "flow"))

    # ---------- the plan ----------
    def tasks(self, only_items: dict | None = None) -> list[Task]:
        lists = {}
        for k, spec in self.items_spec.items():
            got = resolve_items(spec, self.root)
            if only_items and k in only_items:
                missing = [x for x in only_items[k] if x not in got]
                if missing:
                    raise ValueError(f"items {k}: no {', '.join(missing)} (has {', '.join(got)})")
                got = [x for x in got if x in only_items[k]]
            lists[k] = got
        by_node, out = {}, []
        for n in self.nodes:
            items = lists[n.per] if n.per else [None]
            alias = n.as_ or (n.per[:-1] if n.per and n.per.endswith("s") else n.per)
            for it in items:
                tid = f"{n.id}[{it}]" if n.per else n.id
                # {<list>}: the whole list, space-separated (a summary node names every branch); vars win
                vals = {**{k: " ".join(v) for k, v in lists.items()}, **self.vars, "root": str(self.root), "task": tid,
                        "node": n.id}
                if n.per:
                    vals.update(item=it, **{alias: it})
                out.append(Task(tid, n, it, fill(n.cmd, vals) if n.cmd else None, [], vals,
                                [fill(p, vals) for p in n.inputs], [fill(p, vals) for p in n.outputs], self.root))
                by_node.setdefault(n.id, []).append(out[-1])
        nodes = {n.id: n for n in self.nodes}
        for t in out:
            for attr in ("needs", "after"):
                for need in getattr(t.node, attr):
                    dep = nodes[need]
                    if t.node.per and dep.per == t.node.per:
                        getattr(t, attr).extend(d.id for d in by_node[need] if d.item == t.item)
                    else:
                        getattr(t, attr).extend(d.id for d in by_node[need])
        for n in self.nodes:                      # chain: item i also needs item i-1 of the chained node
            ch = n.extra.get("chain")
            if ch is None:
                continue
            prev = by_node[n.id if ch is True else ch]
            for i, t in enumerate(by_node[n.id]):
                if i:
                    t.needs.append(prev[i - 1].id)
        return out

    def plan_lines(self, only_items=None) -> list[str]:
        ts = self.tasks(only_items)
        depth = {}

        def d(tid, seen=()):
            if tid in depth:
                return depth[tid]
            t = next(x for x in ts if x.id == tid)
            if tid in seen:
                raise ValueError(f"a cycle through {tid}")
            depth[tid] = 1 + max((d(n, seen + (tid,)) for n in t.needs + t.after), default=-1)
            return depth[tid]

        lines = []
        for t in sorted(ts, key=lambda t: (d(t.id), t.node.priority)):
            hint = " ".join(f"{k}={v}" for k, v in (("host", t.host), ("cpus", t.cpus)) if v is not None)
            lines.append(f"  step {d(t.id)}: {t.id}{' ' + hint if hint else ''}"
                         f"{' after ' + ', '.join(t.needs) if t.needs else ''}\n      {t.cmd or getattr(t.node.fn, '__name__', 'fn')}")
        return lines

    # ---------- the run ----------
    def run(self, executor=None, resume: bool = False, dry_run: bool = False, only_items: dict | None = None,
            say: Callable = print, max_parallel: int = 64, fail_fast: bool = False, done: dict | None = None,
            heartbeat: float = 60) -> Summary:
        """Run every task; independent ones at once. `done` (task id -> Result) are results from before (another
        tier): a task needing a failed or skipped one is skipped."""
        t_all = time.monotonic()
        ts = self.tasks(only_items)
        order = [t.id for t in ts]
        if dry_run:
            for line in self.plan_lines(only_items):
                say(line)
            return Summary({t.id: Result(t.id, PLANNED) for t in ts}, order, 0.0)
        ex = executor or make_executor(self.executor_spec, self.root)
        try:
            ex.say = say                                  # an executor that streams its children says what they do
        except AttributeError:
            pass
        results: dict[str, Result] = {}
        prior = dict(done or {})
        known = set(order) | set(prior)
        for t in ts:
            for n in t.needs + t.after:
                if n not in known:
                    raise ValueError(f"{t.id} needs {n}, which is not in the flow")
        lock = threading.Lock()
        pending = sorted(ts, key=lambda t: (t.node.priority, order.index(t.id)))
        running = {}
        stopped = {"why": None}

        def state_of(tid):
            r = results.get(tid) or prior.get(tid)
            return r.state if r else None

        def one(t: Task) -> Result:
            t0 = time.monotonic()
            try:
                if t.node.fn:
                    got = t.node.fn(t)
                    o = got if isinstance(got, Outcome) else Outcome(int(got or 0))
                else:
                    o = ex.run(t)
            except Exception as e:                       # noqa: BLE001  a task that breaks is a failure, never a pass
                o = Outcome(1, f"{type(e).__name__}: {e}")
            sec = o.seconds or (time.monotonic() - t0)
            return Result(t.id, OK if o.rc == 0 else FAILED, o.rc, sec, "" if o.rc == 0 else f"exit {o.rc}",
                          o.output, o.host, o.data)

        with ThreadPoolExecutor(max_workers=max_parallel) as pool:
            while pending or running:
                progressed = True
                while progressed:
                    progressed = False
                    for t in list(pending):
                        sts = [state_of(n) for n in t.needs]
                        bad = [n for n, s in zip(t.needs, sts) if s in (FAILED, SKIPPED)]
                        if bad or stopped["why"]:
                            why = f"needs {', '.join(bad)}" if bad else stopped["why"]
                            results[t.id] = Result(t.id, SKIPPED, why=why)
                            say(f"skip  {t.id}: {why}")
                            pending.remove(t)
                            progressed = True
                        elif all(s in (OK, FRESH) for s in sts) and all(state_of(n) for n in t.after):
                            pending.remove(t)
                            progressed = True
                            if resume and fresh(t):
                                results[t.id] = Result(t.id, FRESH, why="outputs newer than inputs")
                                say(f"fresh {t.id}")
                                continue
                            say(f"start {t.id}" + (f": {t.cmd}" if t.cmd else ""))
                            running[pool.submit(one, t)] = t
                if not running:
                    if pending:                           # needs that can never be met (a cycle)
                        for t in pending:
                            results[t.id] = Result(t.id, SKIPPED, why="needs never met (cycle?)")
                        pending = []
                    break
                fin, _ = wait(list(running), return_when=FIRST_COMPLETED, timeout=heartbeat)
                if not fin:                               # nothing ended: say what is running and what is queued
                    st = getattr(ex, "status", {}) or {}
                    say(f"alive {time.monotonic() - t_all:.0f}s: " + "; ".join(
                        f"{t.id} {st.get(t.id, 'running')}" for t in running.values()))
                    continue
                for fu in fin:
                    t = running.pop(fu)
                    r = fu.result()
                    with lock:
                        results[t.id] = r
                    tail = "" if r.state == OK else f" ({r.why}){': ' + t.node.on_fail if t.node.on_fail else ''}"
                    say(f"{r.state:5} {t.id} {r.seconds:.0f}s{tail}")
                    if r.state == FAILED and fail_fast:
                        stopped["why"] = f"stopped: {t.id} failed (--fail-fast)"
        return Summary(results, order, time.monotonic() - t_all)


# ---------- executors (plugins: a class with run(task) -> Outcome) ----------
class LocalExecutor:
    """Runs each command here with bash, a timeout, output captured (and kept in log_dir/<task>.log when given)."""

    def __init__(self, root: Path | None = None, log_dir: str | None = None, **_):
        self.root = Path(root or os.getcwd())
        self.log_dir = Path(self.root, log_dir) if log_dir else None

    def run(self, task: Task) -> Outcome:
        t0 = time.monotonic()
        env = {**os.environ, **{k: str(v) for k, v in task.node.env.items()}}
        try:
            r = subprocess.run(["bash", "-c", task.cmd], cwd=task.cwd, env=env, capture_output=True, text=True,
                               timeout=task.timeout)
            rc, out = r.returncode, r.stdout + r.stderr
        except subprocess.TimeoutExpired as e:
            rc, out = 124, f"timeout after {task.timeout:g}s\n{(e.stdout or b'')[-2000:]!r}"
        if self.log_dir:
            self.log_dir.mkdir(parents=True, exist_ok=True)
            (self.log_dir / f"{safe_name(task.id)}.log").write_text(out)
        return Outcome(rc, out, time.monotonic() - t0, "local")


class RunPyExecutor:
    """Each command as a guarded run (a runner with tools/run.py's flags: --host, --cpus, --wait, --timeout, --name,
    --light): host admission by cpus, hard timeout, stall kill. The runner's own path is an option, so the package
    holds no repo path."""

    def __init__(self, root: Path | None = None, run_py: str = "tools/run.py", wait: float = 900, prefix: str = "flow",
                 host: str = "auto", cpus: float = 2, python: str | None = None, priority: float = 0,
                 child_grace: float = 25, prefer_wait: float = 0, **_):
        self.root = Path(root or os.getcwd())
        self.run_py, self.wait, self.host, self.cpus = Path(self.root, run_py), wait, host, cpus
        self.prefix = f"{prefix}-{time.strftime('%H%M%S')}"
        self.python = python or sys.executable
        self.priority, self.child_grace, self.prefer_wait = priority, child_grace, prefer_wait
        self.status = {}          # task id -> "queued (why)" | "running on HOST": the flow's heartbeat reads it
        self.hosts = {}           # task id -> the host it ran on: `affinity` sends a later task of the item there

    def argv(self, task: Task) -> list[str]:
        """The runner's flags. Per node (YAML keys beside cmd): wait, priority (queued runs of a higher one start first),
        affinity: [node, ...] (with host auto: prefer the host the same item's task of that node ran on, waiting up to
        prefer_wait for it, so its cache is warm: the gate reuses the measured cut its compile stored there)."""
        cpus = self.cpus if task.cpus is None else task.cpus
        x = task.node.extra
        a = [self.python, str(self.run_py), "--host", str(task.host or self.host), "--timeout", str(int(task.timeout)),
             "--name", f"{self.prefix}-{safe_name(task.id)}"[:120], "--wait", str(int(x.get("wait", self.wait)))]
        a += ["--light"] if float(cpus) <= 0 else ["--cpus", str(cpus)]
        pr = x.get("priority", self.priority)
        if pr:
            a += ["--priority", str(pr)]
        aff = x.get("affinity") or []
        for n in [aff] if isinstance(aff, str) else aff:
            h = self.hosts.get(f"{n}[{task.item}]" if task.item is not None else n)
            if h and str(task.host or self.host) == "auto":
                a += ["--prefer", h, "--prefer-wait", str(int(x.get("prefer_wait", self.prefer_wait)))]
                break
        return a + ["--", task.cmd]

    def run(self, task: Task) -> Outcome:
        """Streams the runner's lines: a parent is never silent while a child queues or works. Each state change is
        said (queued with the runner's `waiting:` reason, started on HOST, done/failed in N s); the time spent queued
        is Outcome.data["queued_s"]."""
        t0 = time.monotonic()
        say = getattr(self, "say", None) or (lambda *a: None)
        self.status[task.id] = "queued"
        proc = subprocess.Popen(self.argv(task), cwd=task.cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, bufsize=1, errors="replace")
        lines, host, started, last_wait = [], None, None, None
        deadline = time.monotonic() + task.timeout + 600 + float(task.node.extra.get("wait", self.wait))
        for line in proc.stdout:
            lines.append(line)
            if line.startswith(("waiting: ", "REFUSED: ")) and started is None:
                why = line.split(": ", 1)[1].strip()
                self.status[task.id] = f"queued ({why[:120]})"
                if why != last_wait:
                    say(f"queue {task.id}: {why[:200]}")
                    last_wait = why
            m = re.match(r"^run \S+ on (\S+):", line)
            if m and started is None:
                host, started = m.group(1), time.monotonic()
                self.status[task.id] = f"running on {host}"
                say(f"run   {task.id} on {host} (queued {started - t0:.0f}s)")
            if time.monotonic() > deadline:
                break
        if proc.poll() is None:
            # TERM first, and time for the runner to kill its remote job; a KILL alone left it running (P1)
            proc.terminate()
            try:
                proc.wait(timeout=self.child_grace)
            except subprocess.TimeoutExpired:
                proc.kill()
        rc = proc.wait()
        if host:
            self.hosts[task.id] = host
        self.status.pop(task.id, None)
        queued = (started or time.monotonic()) - t0
        return Outcome(rc, "".join(lines), time.monotonic() - t0, host, {"queued_s": round(queued, 1)})


EXECUTORS = {"local": LocalExecutor, "runpy": RunPyExecutor}


def make_executor(spec, root: Path):
    """{kind: local|runpy|module:Class, ...options} -> an executor."""
    spec = {"kind": spec} if isinstance(spec, str) else dict(spec or {"kind": "local"})
    kind = spec.pop("kind", "local")
    cls = EXECUTORS.get(kind) or load_object(kind, root)
    return cls(root=root, **spec)


def safe_name(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", s).strip("-")
