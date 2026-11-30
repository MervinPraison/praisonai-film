"""bin/film gate: fail fast before any render (docs/films.md "Gate").

    bin/film gate FILM.yaml [--edit NAME] [--json]      (every edit by default)

Runs the tiers in src/checks/_tiers.yaml in order and stops at the first tier with a problem (`bin/film gate --help`
prints them from that file: their names live there only, docs/gaps.md M8).

Every check is a plugin: src/checks/NAME.py (NAME, KIND = "check", TIER, DOC, run(ctx) -> [problem, ...]); a film's
own .py plugin with KIND = "check" joins too. A pass writes a stamp keyed by the film, its plugins and the engine
(out/films/.gate/<key>.json); `bin/film render` refuses a film without one for that edit (--skip-gate REASON renders
anyway and logs it to out/films/gate-overrides.log).
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CHECKS = ROOT / "src" / "checks"
STAMPS = ROOT / "out" / "films" / ".gate"
OVERRIDES = ROOT / "out" / "films" / "gate-overrides.log"
sys.path.insert(0, str(Path(__file__).resolve().parent))
import film_measure as measure                 # noqa: E402
import filmcache as cache                      # noqa: E402  src/load.yaml engine: (M7)


# ---------- the checks: plugins, by folder ----------
def load_checks(fm, film=None) -> dict:
    """NAME -> module: every src/checks/*.py, then the film's own .py plugins with KIND = "check" (src/layout/worlds.py's
    plugin loader, as for src/dress and src/generators)."""
    return fm._worlds()._plugin_mods("checks", film, "check")


def tiers(checks: dict) -> list:
    """[{tier, name, doc, checks: [NAME, ...]}] from src/checks/_tiers.yaml, with every check not listed added to its
    own TIER (a new tier at the end when the file names one the list does not have)."""
    rows = [dict(r, checks=list(r.get("checks") or [])) for r in yaml.safe_load((CHECKS / "_tiers.yaml").read_text())]
    by = {r["tier"]: r for r in rows}
    for n, m in checks.items():
        t = getattr(m, "TIER", None)
        if not t:
            raise ValueError(f"check {n} ({m.__file__}) has no TIER")
        if t not in by:
            by[t] = {"tier": t, "name": t, "doc": "", "checks": []}
            rows.append(by[t])
        if n not in by[t]["checks"]:
            by[t]["checks"].append(n)
    for r in rows:
        for n in r["checks"]:
            if n not in checks:
                raise ValueError(f"src/checks/_tiers.yaml: tier {r['tier']} lists '{n}', but there is no src/checks/{n}.py")
    return rows


_FRAME: dict = {}


def frame_checks(fm) -> list:
    """The frame tier's checks, in order (the measured edit's picture faults)."""
    if "rows" not in _FRAME:
        cs = load_checks(fm)
        _FRAME["rows"] = [cs[n] for r in tiers(cs) if r["tier"] == "frame" for n in r["checks"]]
    return _FRAME["rows"]


class _Frame:
    def __init__(self, m, subject, faces_only):
        self.m, self.subject, self.faces_only = m, tuple(subject or ()), faces_only


def picture_faults(fm, measured: list, subject=(), faces_only=False) -> list:
    """What a viewer would see wrong in one measured frame (fm.measure_frame rows), by the frame-tier checks."""
    out = []
    for m in measured:
        if m["shoulder"]:                 # the shoulder of an over-the-shoulder shot is meant to be cut
            continue
        ctx = _Frame(m, subject, faces_only)
        for c in frame_checks(fm):
            out += c.run(ctx)
    return out


# ---------- sorting check's problems into tiers ----------
LINT = re.compile(r"unknown key|did you mean|is not in the cast|is no step id|\bno (action|place|camera|preset|library|plugin|prop|set|look|style|"
                  r"mark|step|kind|part|palette)\b|is not one of|needs |every step needs|give (kind|type|preset|from)|write |must be|loops back|"
                  r"page error|compile failed|did not start|expected|not allowed|is required|too (few|many) items")


def tier_of(msg: str, tiers: dict | None = None) -> str:
    """lint (G0), sim (G1) or shot (G2) for one `bin/film check` problem ('file:line: path: message'): the tier its raiser
    gave it (Film.tiers, from the page's {path, msg, tier}), else read from its words and path below (docs/gaps.md M6)."""
    if tiers and msg in tiers:
        return tiers[msg]
    parts = msg.split(": ", 2)
    path, text = (parts[1], parts[2]) if len(parts) == 3 else ("", msg)
    if "until that is fixed" in text:
        return "sim"
    if LINT.search(text):
        return "lint"
    if path.startswith(("action", "set.marks")) or re.match(r"cast\.[^.]+\.at", path):
        return "sim"
    if path.startswith(("edits", "cameras")):
        return "shot"
    return "lint"


# ---------- what a check gets ----------
QUARTER = 4


def camera_subject(cam, cast) -> tuple:
    """The actors a hand edit's camera is framed on, as the automatic edit names a shot's subject: who: (not the
    shoulder of an over-the-shoulder shot), at: and look: when they are actors. A close or medium shot's subject may run
    off the bottom (cut_by_frame_edge); with no subject, a hand edit's over-the-shoulder shot of Sam was refused for the
    legs its framing leaves out (demo-cams sam_ots, frames .6-1.02; cams2)."""
    if not isinstance(cam, dict):
        return ()
    who = cam.get("who")
    who = [who] if isinstance(who, str) else list(who or [])
    if cam.get("preset") == "over_shoulder":
        who = []
    out = [*who, *(cam.get(k) for k in ("at", "look") if isinstance(cam.get(k), str))]
    return tuple(dict.fromkeys(a for a in out if a in (cast or {})))


class Ctx:
    """One film through the gate. Each stage is computed once, when a check first asks for it:
    problems(kind)  bin/film check's problems of one tier (unmeasured compile for lint/sim; measured for shot)
    plan_page()     the compiled page (no measured edit), for the planned action
    shots()         the gated edit's shots: t0, t1, camera, subject, faults (pinned), auto, fill
    page()          the page with the measured edit at a quarter size; keyframes(), seek(t), still(t), faces(t), solo(t, id)
    """

    def __init__(self, fm, path: Path, edit: str, style: str | None = None, step_durations: dict | None = None):
        self.fm, self.path, self.edit, self.measure, self.style = fm, Path(path), edit, measure, style
        self.step_durations = step_durations or {}
        self._pre = self._post = None
        self._pages: dict = {}
        self._stills: dict = {}
        self.checks: dict = {}
        self.spec: dict = {}
        self.warnings: list = []                  # ctx.warn(msg): printed and reported, never stops the gate

    def _load_film(self):
        film = self.fm.Film(self.path, style_override=self.style)
        if self.step_durations:
            action = [dict(st) if isinstance(st, dict) else st for st in (film.data.get("action") or [])]
            for idx, dur in self.step_durations.items():
                if 0 <= idx < len(action) and isinstance(action[idx], dict):
                    action[idx]["dur"] = dur
            film.data["action"] = action
        return film

    # bin/film check
    def pre(self):
        if self._pre is None:
            film = self._load_film()
            spec, probs, ex, steps = self.fm.check_film(film, measure=False)
            self._pre = (film, spec, probs)
            self._pre_ex = ex or {}
            self.spec = spec
        return self._pre

    def warn(self, msg: str):
        self.warnings.append(msg)

    def pre_explain(self) -> dict:
        """The automatic edits' explain rows as staged, judged by the rules without the measured render (the edit's own
        candidate cameras and rules: every shot's verdict, 'nothing passed every rule' when none passed)."""
        self.pre()
        return self._pre_ex

    def post(self):
        if self._post is None:
            film = self._load_film()
            spec, probs, ex, steps = self.fm.check_film(film, measure=True)
            self._post = (film, spec, probs, ex)
            self.spec = spec
        return self._post

    def problems(self, kind: str) -> list:
        film, _, probs = (self.post()[:3] if kind == "shot" else self.pre())
        return [m for m in probs if tier_of(m, film.tiers) == kind]

    def _page(self, key, spec, size):
        if key not in self._pages:
            film = self.pre()[0]
            html = self.fm.page_html(spec.get("title", film.name), self.fm.plugin_files(film.plugins), film.library, spec, True)
            p = self.fm.Page(html, size)
            p.__enter__()
            measure.install(p.pg)
            self._pages[key] = p
        return self._pages[key].pg

    def size(self):
        return self.fm.SIZES.get(str(self.spec.get("size", "16x9")), self.fm.SIZES["16x9"])

    def plan_page(self):
        return self._page("plan", self.pre()[1], (480, 270))

    def full_page(self):
        return self._page("full", self.post()[1], self.size())

    def page(self):
        W, H = self.size()
        return self._page("quarter", self.post()[1], (W // QUARTER, H // QUARTER))

    def close(self):
        for p in self._pages.values():
            try:
                p.__exit__(None, None, None)
            except Exception:
                pass
        self._pages.clear()

    # the gated edit
    def shots(self) -> list:
        film, spec, probs, ex = self.post()
        dur = film.duration or 0
        if self.edit.startswith("cam:"):
            return [{"t0": 0, "t1": dur, "camera": self.edit[4:], "subject": (), "auto": False}]
        if self.edit in ex:
            return [dict(r, auto=not r.get("pinned"), subject=tuple((r.get("subject") or "").split(" + "))) for r in ex[self.edit]]
        rows = (film.edits or {}).get(self.edit)
        if not rows:
            raise GateError(f"{film.rel}: no edit '{self.edit}' (edits: {', '.join(film.edits or {}) or 'none'}; or cam:NAME)")
        rows = sorted(rows, key=lambda r: r[0])
        cams, cast = spec.get("cameras") or {}, spec.get("cast")
        given = sorted((r for r in ((film.data.get("edits") or {}).get(self.edit) or []) if isinstance(r, list) and len(r) > 1), key=lambda r: r[0])

        def subject(t, name):   # a blend row names its blend camera: its subject is the cameras it blends between
            k = next((j for j, r in enumerate(given) if abs(r[0] - t) < 1e-6), None)
            names = [name] if name in cams else [given[j][1] for j in ((k - 1, k) if k else (k,) if k == 0 else ()) if j >= 0]
            return tuple(dict.fromkeys(a for n in names for a in camera_subject(cams.get(n), cast)))
        return [{"t0": r[0], "t1": rows[i + 1][0] if i + 1 < len(rows) else dur, "camera": r[1], "subject": subject(r[0], r[1]),
                 "auto": False}
                for i, r in enumerate(rows) if (rows[i + 1][0] if i + 1 < len(rows) else dur) > r[0]]

    def keyframes(self) -> list:
        """2-3 moments per shot: its start, middle and end (0.25 s in); a shot under 1.2 s gets its middle only."""
        out = []
        for s in self.shots():
            t0, t1 = s["t0"], s["t1"]
            if t1 - t0 >= 2:
                out += [t0 + .25, (t0 + t1) / 2, t1 - .25]
            elif t1 - t0 >= 1.2:
                out += [t0 + .25, t1 - .25]
            else:
                out.append((t0 + t1) / 2)
        return sorted({round(t, 2) for t in out})

    def seek(self, t):
        self.page().evaluate("([n, t]) => window.__seek(n, t)", [self.edit, t])

    def still(self, t):
        k = (self.edit, t)
        if k not in self._stills:
            from PIL import Image
            import film_chromium
            self.seek(t)
            self._stills[k] = Image.open(io.BytesIO(film_chromium.screenshot(self.page()))).convert("RGB")
        return self._stills[k]

    def taps(self, t) -> list:
        """Every face drawn in the frame at t, caught as it is drawn (CAST.face -> window.__FACE_TAP) and measured
        (__faceSlopes): [{who, kind: happy|neutral|other, mood, m: {brow, mouth, n}}]. m.mouth is None for a face seen
        from behind."""
        k = ("taps", self.edit, t)
        if k not in self._stills:
            pg = self.page()
            pg.evaluate(TAP)
            try:
                self.seek(t)
                taps = pg.evaluate("() => window.__TAPS")
            finally:
                pg.evaluate("() => { window.__FACE_TAP = null; }")
            who = pg.evaluate(WHO, [t, taps]) if taps else []
            self._stills[k] = [dict(f, who=w) for f, w in zip(taps, who)]
        return self._stills[k]

    def front(self, t) -> set:
        """The actors whose face is drawn from the front at t (a mouth on it)."""
        return {f["who"] for f in self.taps(t) if f["m"]["mouth"] is not None}

    def face_crops(self, t, min_h=24, solo=False):
        """[(face box row, PIL crop)] for each person whose face is in the frame, seen from the front and at least min_h
        px tall, cut from the FULL-size frame (a quarter-size face is a few pixels: its eyes and ink blur into the
        skin). solo: the actor drawn alone on magenta (the measured face check's way)."""
        from PIL import Image
        pg, out, front = self.full_page(), [], self.front(t)
        boxes = pg.evaluate("([n, t]) => window.__faceBoxes(n, t)", [self.edit, t])
        W, H = self.size()
        for f in boxes:
            x0, y0, x1, y1 = f["box"]
            x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
            if not (f["person"] and f["faceIn"] and f["id"] in front and y1 - y0 >= min_h and x1 - x0 >= 8):
                continue
            clip = {"x": x0, "y": y0, "width": x1 - x0, "height": y1 - y0}
            if solo:
                pg.evaluate("""([n, t, id]) => { window.__PAPER_PROBE = true; document.documentElement.dataset.paperProbe = '1';
                  for (const el of [document.documentElement, document.body]) el.style.background = '#ff00ff';
                  const o = document.getElementById('pm-over'); if (o) o.style.visibility = 'hidden'; window.__SOLO = id; window.__seek(n, t); }""", [self.edit, t, f["id"]])
            else:
                pg.evaluate("""([n, t]) => { const o = document.getElementById('pm-over'); if (o) o.style.visibility = 'hidden'; window.__seek(n, t); }""", [self.edit, t])
            try:
                import film_chromium
                out.append((f, Image.open(io.BytesIO(film_chromium.screenshot(pg, clip=clip))).convert("RGB")))
            finally:
                pg.evaluate("""([n, t]) => { window.__PAPER_PROBE = false; delete document.documentElement.dataset.paperProbe;
                  for (const el of [document.documentElement, document.body]) el.style.background = '';
                  const o = document.getElementById('pm-over'); if (o) o.style.visibility = ''; window.__SOLO = null; }""", [self.edit, t])
        return out

    def faces(self, t):
        return self.page().evaluate("([n, t]) => window.__faceBoxes(n, t)", [self.edit, t])

    def solo(self, t, who):
        """The frame with only `who` drawn, on magenta (the measured face check's way)."""
        from PIL import Image
        import film_chromium
        pg = self.page()
        pg.evaluate("""([n, t, id]) => { window.__PAPER_PROBE = true; document.documentElement.dataset.paperProbe = '1';
          for (const el of [document.documentElement, document.body]) el.style.background = '#ff00ff';
          const o = document.getElementById('pm-over'); if (o) o.style.visibility = 'hidden'; window.__SOLO = id; window.__seek(n, t); }""", [self.edit, t, who])
        try:
            return Image.open(io.BytesIO(film_chromium.screenshot(pg))).convert("RGB")
        finally:
            pg.evaluate("""([n, t]) => { window.__PAPER_PROBE = false; delete document.documentElement.dataset.paperProbe;
              for (const el of [document.documentElement, document.body]) el.style.background = '';
              const o = document.getElementById('pm-over'); if (o) o.style.visibility = ''; window.__SOLO = null; window.__seek(n, t); }""", [self.edit, t])


TAP = """() => { window.__TAPS = []; window.__FACE_TAP = (hc, HB, r, o, svg) => {
  const col = o.browCol || (window.PM && PM.draw ? PM.draw.inkColor() : '#231e16'), s = o.blink > .02 ? CAST.moodFace(hc, HB, r, Object.assign({}, o, { blink: 0 })) : svg;   // a lid is no brow
  const w = o.moodW, kind = w ? ((w.happy || 0) + (w.neutral || 0) > .5 ? 'happy' : 'other') : (['happy', 'neutral'].includes(o.mood || 'happy') ? (o.mood || 'happy') : 'other');
  window.__TAPS.push({ hc: [...hc], kind, mood: w ? Object.entries(w).sort((a, b) => b[1] - a[1])[0][0] : (o.mood || 'happy'), m: window.__faceSlopes(hc, HB, r, s, col) }); }; }"""
WHO = """([t, taps]) => { const W = window.__COMPILED.world; return taps.map(f => { let best = null, d0 = 1e9;
  for (const id of Object.keys(W.actors)){ let h; try { h = W.point(id + '.head', t); } catch (e) { continue; }
    const d = Math.hypot(h[0] - f.hc[0], h[1] - f.hc[1], h[2] - f.hc[2]); if (d < d0){ d0 = d; best = id; } } return best; }); }"""


class GateError(Exception):
    pass


# ---------- the stamp ----------


def engine_hash() -> str:
    h = hashlib.sha256()
    files = sorted({p for g in cache.engine_globs(ROOT) for p in ROOT.glob(g) if p.is_file() and "__pycache__" not in p.parts})   # src/load.yaml engine: (M7)
    for p in files:
        h.update(str(p.relative_to(ROOT)).encode() + b"\0" + p.read_bytes() + b"\0")
    return h.hexdigest()


def film_hash(fm, path: Path, style_override: str | None = None) -> str:
    film = fm.Film(path, style_override=style_override)
    h = hashlib.sha256(Path(path).read_bytes())
    if style_override:
        h.update(b"\0style_override:" + str(style_override).encode() + b"\0")
    for f in sorted(film.plugins + film.py_plugins):
        h.update(f.read_bytes())
    if getattr(film, "style_packs", None):
        h.update(b"\0style_packs:" + fm.pack_hash(film.style_packs).encode() + b"\0")
    return h.hexdigest()


def stamp_key(fm, path: Path, style_override: str | None = None) -> tuple:
    f, e = film_hash(fm, path, style_override=style_override), engine_hash()
    return hashlib.sha256((f + e).encode()).hexdigest()[:32], f, e


def _safe_relpath(path, start) -> str:
    try:
        return os.path.relpath(path, start)
    except ValueError:
        return str(path)


def write_stamp(fm, path: Path, edits: list, report: dict, style_override: str | None = None):
    key, f, e = stamp_key(fm, path, style_override=style_override)
    STAMPS.mkdir(parents=True, exist_ok=True)
    s = STAMPS / f"{key}.json"
    old = json.loads(s.read_text()) if s.is_file() else {}
    edits = sorted(set(old.get("edits", [])) | set(edits))
    s.write_text(json.dumps({"film": _safe_relpath(Path(path).resolve(), ROOT), "film_sha": f, "engine_sha": e, "edits": edits,
                             "style": style_override,
                             "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "tiers": report["tiers"]}, indent=1) + "\n")
    return s


def require(fm, film, edit: str, skip_reason: str | None):
    """bin/film render: refuse a film (spec + plugins + engine) that has not passed the gate for this edit."""
    style_override = getattr(film, "style_override", None)
    key, f, e = stamp_key(fm, film.path, style_override=style_override)
    s = STAMPS / f"{key}.json"
    ok = s.is_file() and edit in json.loads(s.read_text()).get("edits", [])
    if ok:
        return
    if skip_reason:
        OVERRIDES.parent.mkdir(parents=True, exist_ok=True)
        with OVERRIDES.open("a") as fh:
            fh.write(json.dumps({"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "film": film.rel, "edit": edit,
                                 "key": key, "reason": skip_reason, "user": os.environ.get("USER", "")}) + "\n")
        print(f"gate skipped ({skip_reason}): logged to {os.path.relpath(OVERRIDES, Path.cwd())}", file=sys.stderr)
        return
    style_hint = f" --style {style_override}" if style_override else ""
    raise fm.FilmError(f"{film.rel}: this film (as it is now, on this engine) has not passed the gate for edit '{edit}': "
                       f"run `bin/film gate {film.rel} --edit {edit}{style_hint}` first (or render with --skip-gate REASON, which is logged)")


# ---------- the run ----------
def run(fm, path: Path, edit: str | None = None, stamp: bool = True, out=print, style: str | None = None,
        step_durations: dict | None = None) -> dict:
    """-> {ok, stopped, edits, tiers: [{tier, name, seconds, problems: {check: [...]}}]}; stops at the first tier with a
    problem. A tier marked per_edit (G2, G3) runs on every edit of the film (edit=None: the automatic cut and every
    hand-written one alike), or on the one edit (or cam:NAME) given; each problem names its edit."""
    ctx = Ctx(fm, path, edit or "cut", style=style, step_durations=step_durations)
    report = {"film": str(path), "edits": [edit] if edit else None, "ok": True, "stopped": None, "tiers": []}
    t_all = time.monotonic()
    try:
        film0 = fm.Film(path, style_override=style)
        ctx.checks = load_checks(fm, film0)
        rows = tiers(ctx.checks)
        stages = [r for r in rows if r["tier"] != "frame" and r.get("gate", True)]   # judge: bin/film judge only
        for r in stages:
            t0 = time.monotonic()
            found = {}
            edits = [None]
            if r.get("per_edit"):
                if report["edits"] is None:
                    report["edits"] = list(ctx.post()[0].edits or {}) or ["cut"]
                edits = report["edits"]
            for e in edits:
                if e:
                    ctx.edit = e
                for n in r["checks"]:
                    got = ctx.checks[n].run(ctx)
                    if got:
                        found.setdefault(n, []).extend(m if (not e or m.startswith(f"edit {e} ")) else f"edit {e}: {m}" for m in got)
            sec = round(time.monotonic() - t0, 1)
            warned, ctx.warnings = ctx.warnings, []
            report["tiers"].append({"tier": r["tier"], "name": r["name"], "seconds": sec, "problems": found, "warnings": warned})
            for m in warned:
                out(f"  WARN {r['tier']}: {m}")
            on = f" on {', '.join(edits)}" if edits != [None] else ""
            if found:
                report["ok"], report["stopped"] = False, r["tier"]
                out(f"{r['tier']} {r['name']}{on}: {sum(map(len, found.values()))} problem(s) ({sec} s)")
                for n, ms in found.items():
                    for m in ms:
                        out(f"  [{n}] {m}")
                rest = [x["tier"] for x in stages[stages.index(r) + 1:]]
                out(f"gate: stopped at {r['tier']}" + (f"; {', '.join(rest)} not run" if rest else ""))
                break
            out(f"{r['tier']} {r['name']}{on}: ok ({sec} s; {', '.join(r['checks'])})")
    except GateError as e:
        report["ok"], report["stopped"] = False, "setup"
        out(str(e))
    finally:
        ctx.close()
    report["seconds"] = round(time.monotonic() - t_all, 1)
    if report["ok"]:
        s = write_stamp(fm, path, report["edits"] or [edit or "cut"], report, style_override=style) if stamp else None
        out(f"gate: passed in {report['seconds']} s" + (f"; stamp {os.path.relpath(s, Path.cwd())}" if s else ""))
    return report


def cmd(fm, a) -> int:
    rep = run(fm, a.film, a.edit, out=(lambda *x: None) if a.json else print, style=getattr(a, "style", None))
    if a.json:
        print(json.dumps(rep, indent=1))
    return 0 if rep["ok"] else 1


def tier_line() -> str:
    """The gate's stages as one line, from src/checks/_tiers.yaml (never retyped in a help text: M8)."""
    rows = yaml.safe_load((CHECKS / "_tiers.yaml").read_text())
    return ", ".join(f"{r['tier']} {r['name']}" for r in rows if r["tier"] != "frame" and r.get("gate", True))


def add_parser(sub):
    s = sub.add_parser("gate", help="fail fast before a render: " + tier_line(),
                       description="Fail fast before a render. Stages, in order (src/checks/_tiers.yaml): " + tier_line())
    s.add_argument("film", type=Path)
    s.add_argument("--edit", help="gate only this edit (or cam:NAME); default: every edit of the film")
    s.add_argument("--style", help="override visual style pack (name, local path, or '{preset: NAME, ...}')")
    s.add_argument("--json", action="store_true", help="the report as JSON")
    return s
