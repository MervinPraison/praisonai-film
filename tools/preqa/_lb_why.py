"""Why the automatic cut settles for least-bad shots (docs/gaps.md Z5). Analysis only: never changes src/.

Makes a scratch copy of the repo whose src/edit.js re-judges, for every least-bad shot, EVERY camera the edit tried
(the idiom's candidates, their wider/tighter variants and the search grid round the subject) with every rule (no
quick stop), and records per camera: the rules it fails (rule plugin names, plus jump_cut / cross_line / pin_jump /
blend_swing for the edit's own cut checks), its yaw relative to the subject's face, its pitch, its size (e / the
subject's height) and the subject's face share. Then prints one JSON line per film.

Levers, measured in the scratch copy only (a loosened rule is never committed):
    --off RULE[,RULE]   the named rules (or cross_line, jump_cut) are not judged
    --grid dense        the search grid every 7.5 degrees, 6-8 distances, 4 heights (main: 15 degrees, 3-5, 2);
                        or one part of it: yaw, dist, pitch, joined by + (dist+pitch)
    --subst OLD=>NEW    a bar changed in the scratch src/edit.js (e.g. the subject fill), to count its effect

    python3 tools/preqa/_lb_why.py --out OUT.jsonl [--off near_prop] [--grid dense] [FILM ...]
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

RULE_LOOP = "for (const w of [].concat(got)){ why.push(w); if (r.weight) ruleWeight.set(w, r.weight); }"
RULE_HEAD = "for (const r of RULES){ const t0 = PF && performance.now(); if (r.when && !r.when(rc))"
EXPLAIN = "      explain.push({ t0: +s.t0.toFixed(2), t1: +s.t1.toFixed(2), idiom: s.idiom,"
ROW_END = "alternates: note.startsWith('nothing passed') ?"
GRID = "for (const y of [...both, ...Array.from({ length: 24 }, (_, k) => 15 * k)]) for (const d of ds) for (const pitch of [16, 38]){"
DS = "ds = [e0 * .85, e0 * 1.25, e0 * 1.75, ...(pe ? [pe / 1.9, pe * 1.9] : [])];"
CUT_LOOP = "for (const r of CUTS){ if (r.when && !r.when(cc)) continue;"
LINE = "if (!o.cross_line && line && sides[line.key]){ const sd = ts.map(t => sideOf(line, cam.at(t))); if (sd.some(x => x && x !== sides[line.key])) why.push(`crosses the line (${line.key})`); }"
JUMP = "if (a < o.angle && size < (o.size_change || 1.8)) why.push(`only ${a.toFixed(0)} degrees and ${size.toFixed(1)}x the size of the shot before`); }"

FULL = r"""
      const __full = !(window.__LBWHY && note.startsWith('nothing passed')) ? null : [...tried].map(n => cams[n]).filter(Boolean).map(cam => {
        const why = judge(cam, false), rules = why.map((w, i) => (why.rules || [])[i] || '?');
        if (prev && cam !== prev.cam){ const pa = prev.cam.at(s.t0), na = cam.at(s.t0), a = angleBetween(pa, na), size = Math.max(pa.e / na.e, na.e / pa.e);
          if (a < o.angle && size < (o.size_change || 1.8) && !__OFF.has('jump_cut')){ why.push('jump cut'); rules.push('jump_cut'); } }
        if (prev && cam === prev.cam){ why.push('the camera of the shot before'); rules.push('same_camera'); }
        if (!o.cross_line && !__OFF.has('cross_line') && line && sides[line.key]){ const sd = ts.map(t => sideOf(line, cam.at(t))); if (sd.some(x => x && x !== sides[line.key])){ why.push('crosses the line'); rules.push('cross_line'); } }
        if (s.nextPin && !s.nextPin.blend){ const pa = cam.at(s.t1), na = s.nextPin.cam.at(s.t1), a = angleBetween(pa, na), size = Math.max(pa.e / na.e, na.e / pa.e);
          if (a < o.angle && size < (o.size_change || 1.8)){ why.push('jump into the pin after'); rules.push('pin_jump'); } }
        const tm = (s.t0 + s.t1) / 2, c = cam.at(tm), subj = (s.pair || (s.who ? [s.who] : [])).filter(id => W.actors[id] && !W.pose(id, tm).off);
        const geo = subj.map(id => { const hasFace = PM.film.HAS_FACE.includes(W.actors[id].ch.kind), fd = PM.film.faceDir(W, id, tm) / PM.film.DEG;
          return { id, rel: Math.round(((c.yaw - fd) % 360 + 540) % 360 - 180), share: hasFace ? +PM.film.faceShare(W, id, tm, c).toFixed(2) : null, size: +(c.e / W.actors[id].H).toFixed(2) }; });
        return { cam: cam.name, preset: cam.preset, grid: !!cam._grid, yaw: Math.round(c.yaw), pitch: Math.round(c.pitch), why, rules, geo }; });
"""


def scratch(off: list[str], grid: str | None, subst=()) -> Path:
    d = Path(tempfile.mkdtemp(prefix="lbwhy-"))
    shutil.copytree(ROOT, d / "repo", ignore=shutil.ignore_patterns(".git", "out", "node_modules", "__pycache__"), symlinks=True)
    nm = ROOT / "node_modules"
    if nm.exists():
        (d / "repo" / "node_modules").symlink_to(nm)
    p = d / "repo" / "src" / "edit.js"
    js = p.read_text()
    for a in (RULE_LOOP, RULE_HEAD, EXPLAIN, ROW_END, GRID, DS, CUT_LOOP):
        assert js.count(a) == 1, f"src/edit.js changed: anchor not found once: {a[:60]}"
    js = js.replace(RULE_LOOP, "for (const w of [].concat(got)){ why.push(w); (why.rules || (why.rules = [])).push(r.__name); if (r.weight) ruleWeight.set(w, r.weight); }")
    js = js.replace(RULE_HEAD, "for (const r of RULES){ if (__OFF.has(r.__name)) continue; const t0 = PF && performance.now(); if (r.when && !r.when(rc))")
    js = js.replace(EXPLAIN, FULL + EXPLAIN)
    js = js.replace(ROW_END, "lbwhy: __full, " + ROW_END)
    # the cut's own checks are rules in src/cuts/ since eng (crosses_line, jump_before, ...): --off NAME skips one;
    # the old names cross_line / jump_cut still work
    js = js.replace(CUT_LOOP, CUT_LOOP.replace("for (const r of CUTS){ ", "for (const r of CUTS){ if (__OFF.has(r.__name) || __OFF.has({crosses_line: 'cross_line', jump_before: 'jump_cut'}[r.__name])) continue; "))
    parts = {"dense": {"yaw", "dist", "pitch"}}.get(grid, set((grid or "").split("+")) - {""})
    g = GRID
    if "yaw" in parts:
        g = g.replace("length: 24 }, (_, k) => 15 * k", "length: 48 }, (_, k) => 7.5 * k")
    if "pitch" in parts:
        g = g.replace("[16, 38]", "[6, 16, 38, 60]")
    js = js.replace(GRID, g)
    if "dist" in parts:
        js = js.replace(DS, "ds = [e0 * .6, e0 * .85, e0 * 1.1, e0 * 1.25, e0 * 1.75, e0 * 2.4, ...(pe ? [pe / 1.9, pe * 1.9] : [])];")
    for old, new in subst:                     # --subst OLD=>NEW: a bar changed in the scratch copy only, to count its effect
        assert js.count(old) == 1, f"--subst: {old!r} not found once in src/edit.js"
        js = js.replace(old, new)
    # the flag and the switched-off set, at the top of the edit's closure
    js = js.replace("function autoEdit(W, cams, opts, PF){", "function autoEdit(W, cams, opts, PF){ window.__LBWHY = true; const __OFF = new Set(%s);" % json.dumps(off), 1)
    p.write_text(js)
    return d / "repo"


def run(root: Path, films: list[str], out: Path):
    code = r"""
import importlib.util, json, sys
from importlib.machinery import SourceFileLoader
from pathlib import Path
ROOT = Path(sys.argv[1]); names = sys.argv[3:]
sys.path.insert(0, str(ROOT / 'bin'))
ld = SourceFileLoader('film_lbwhy', str(ROOT / 'bin' / 'film')); sp = importlib.util.spec_from_loader('film_lbwhy', ld)
fm = importlib.util.module_from_spec(sp); ld.exec_module(fm); cat = fm.catalog()
with open(sys.argv[2], 'w') as fo:
    for f in sorted((ROOT / 'films').glob('*.yaml')):
        if names and f.stem not in names: continue
        _, probs, ex, _ = fm.check_film(fm.Film(f), cat=cat, measure=False, explain=True)
        rows = [dict(edit=e, **s) for e, shots in ex.items() for s in shots if s['why'].startswith('nothing passed')]
        for r in rows: r.pop('rejected', None)
        fo.write(json.dumps({'film': f.stem, 'shots': sum(map(len, ex.values())), 'problems': len(probs), 'rows': rows}) + '\n'); fo.flush()
        print(f.stem, len(rows), flush=True)
"""
    env = dict(__import__("os").environ, FILM_EDIT_CACHE="0")
    subprocess.run([sys.executable, "-c", code, str(root), str(out), *films], check=True, env=env)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("films", nargs="*")
    ap.add_argument("--out", required=True)
    ap.add_argument("--off", default="")
    ap.add_argument("--grid")
    ap.add_argument("--subst", action="append", default=[], help="OLD=>NEW in the scratch src/edit.js (a bar, to count)")
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args(argv)
    root = scratch([x for x in a.off.split(",") if x], a.grid, [x.split("=>", 1) for x in a.subst])
    try:
        run(root, a.films, Path(a.out).resolve())
    finally:
        if not a.keep:
            shutil.rmtree(root.parent, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
