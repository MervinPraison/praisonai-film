"""Fault-kind 1 probe (lane fk1, docs/gaps.md "Round 9 score"): at a review line's times, is a body drawn through a
prop IN THE WORLD (a joint or a point along a bone inside one of the prop's drawn pieces), or only ON SCREEN (the prop's
drawn piece covers the body's joints in the cut's camera while standing nearer the camera)?

    python3 tools/preqa/_fk_probe.py FILM:T[,T...] [FILM:T ...] [--out out/fk/probe.json]

Prints one row per (film, t, actor, prop): world depth (share of the actor's height; > 0 = inside a piece) and screen
cover (share of the body's points behind a nearer piece's screen box). Raw numbers, not verdicts.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from importlib.machinery import SourceFileLoader
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

PROBE_JS = r"""([cam, t]) => { const C = window.__COMPILED, W = C.world, film = PM.film;
  let c; try { c = window.__film.camAt(cam, t); } catch (e) { return {missing: String(e)}; }
  const built = PM.autoEdit.builtAt(t), out = {cam, yaw: c.yaw, pitch: c.pitch, rows: []};
  const cy = Math.cos(c.yaw * Math.PI / 180), sy = Math.sin(c.yaw * Math.PI / 180), near = p => p[0] * cy + p[1] * sy;
  const ids = Object.keys(W.actors).filter(id => { const q = W.pose(id, t); return !q.off && !(q.fade != null && q.fade < .5); });
  const lerp = (a, b, k) => [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k];
  const pts = an => { const o = {head: an.head, chest: an.chest, hip: an.hip};
    for (const s of ['l', 'r']){ const f = an['foot_' + s], kn = an['knee_' + s] || lerp(an.hip, f || an.hip, .5); if (f) o['foot_' + s] = f; o['knee_' + s] = kn;
      for (const k of [.5]){ o[`thigh_${s}`] = lerp(an.hip, kn, k); if (f) o[`shin_${s}`] = lerp(kn, f, k); }
      if (an['hand_' + s]) o['hand_' + s] = an['hand_' + s];
      if (an['elbow_' + s]){ o['elbow_' + s] = an['elbow_' + s]; if (an['hand_' + s]) o[`fore_${s}`] = lerp(an['elbow_' + s], an['hand_' + s], .5); } }
    for (const k of Object.keys(o)) if (!o[k]) delete o[k]; return o; };
  const depthIn = (b, p) => Math.min(p[0] - b[0][0], b[1][0] - p[0], p[1] - b[0][1], b[1][1] - p[1], p[2] - b[0][2], b[1][2] - p[2]);
  film.inView(c, vb => {
    const RS = film.ruleScreen;
    for (const id of ids){ const A = W.actors[id]; let an; try { an = A.ch.anchors(W.pose(id, t), { base: W.base }); } catch (e) { continue; }
      const J = pts(an), br = film.bodyRect(W, id, t);
      const inView = br[2] > vb[0] && br[0] < vb[0] + vb[2] && br[3] > vb[1] && br[1] < vb[1] + vb[3];
      for (const { inst, parts } of built){ if (inst.cutaway) continue;
        const pcs = parts.filter(p => p.box && !p.flat && !/steam\d*$/.test(p.id || '')).flatMap(p => p.pieces && p.pieces.length ? p.pieces : [p.box]);
        if (!pcs.length) continue;
        let wd = -1e9, wj = null;
        for (const [j, p] of Object.entries(J)){ const d = pcs.reduce((m, b) => Math.max(m, depthIn(b, p)), -1e9); if (d > wd){ wd = d; wj = j; } }
        let cov = 0, cj = [], bk = 0;
        for (const [j, p] of Object.entries(J)){ const sp = P(...p);
          if (pcs.some(b => { const r = RS.scr(RS.boxPts(b)), cn = [(b[0][0] + b[1][0]) / 2, (b[0][1] + b[1][1]) / 2, (b[0][2] + b[1][2]) / 2];
            return sp[0] > r[0] && sp[0] < r[2] && sp[1] > r[1] && sp[1] < r[3] && near(cn) > near(p) && depthIn(b, p) < 0; })){ cov++; cj.push(j); }
          else if (pcs.some(b => { const r = RS.scr(RS.boxPts(b)); return sp[0] > r[0] && sp[0] < r[2] && sp[1] > r[1] && sp[1] < r[3]; })) bk++; }
        const wdH = wd / A.H, cs = cov / Object.keys(J).length;
        if (wdH > -.03 || cs > 0 || bk > 0) out.rows.push({id, kind: A.ch.kind, inView, prop: inst.id, type: inst.type, furniture: !!(inst.def && inst.def.furniture),
          world: +wdH.toFixed(3), wjoint: wj, screen: +cs.toFixed(2), over: +(bk / Object.keys(J).length).toFixed(2), sjoints: cj.join(' ')}); } }
  });
  const R = PM.get('rule', 'interpenetration');
  out.at = R.at(W, t, built, ids);
  if (R.drawnIn) film.inView(c, vb => { const br = id => film.bodyRect(W, id, t), seen = ids.filter(id => { const r = br(id); return r[2] > vb[0] && r[0] < vb[0] + vb[2] && r[3] > vb[1] && r[1] < vb[1] + vb[3]; });
    const cc = window.__film.cfg.cameras[cam] || {}, hid = new Set(typeof cc.hide === 'function' ? cc.hide(t) : (cc.hide || []));
    out.drawnIn = R.drawnIn(W, t, built, seen, c, hid, vb); });
  for (let i = 0; i < ids.length; i++) for (let j = i + 1; j < ids.length; j++){ const a = W.pose(ids[i], t), b = W.pose(ids[j], t);
    out.rows.push({id: ids[i], prop: ids[j], type: 'actor', world: +Math.hypot(a.x - b.x, a.y - b.y).toFixed(1)}); }
  return out; }"""


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("items", nargs="+", help="FILM:T,T,...")
    ap.add_argument("--edit", default="cut")
    ap.add_argument("--out", type=Path, default=ROOT / "out" / "fk" / "probe.json")
    a = ap.parse_args(argv)
    sys.path.insert(0, str(ROOT / "bin"))
    import film_gate as gate
    loader = SourceFileLoader("film_cli_fk", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_cli_fk", loader)
    fm = importlib.util.module_from_spec(spec)
    loader.exec_module(fm)
    res = {}
    for item in a.items:
        name, ts = item.split(":")
        ctx = gate.Ctx(fm, ROOT / "films" / f"{name}.yaml", a.edit)
        try:
            film, spec_, probs, ex = ctx.post()
            shots = ex.get(a.edit) or next(iter(ex.values()), [])
            pg = ctx.page()
            res[name] = {"cut": [{k: s.get(k) for k in ("t0", "t1", "camera", "subject", "idiom")} for s in shots], "at": {}}
            for t in [float(x) for x in ts.split(",")]:
                s = next((s for s in shots if s["t0"] <= t < s["t1"]), shots[-1])
                r = pg.evaluate(PROBE_JS, [s["camera"], t])
                r["shot"] = f"{s['t0']:.2f}-{s['t1']:.2f} {s.get('idiom')} {s['camera']}"
                res[name]["at"][str(t)] = r
                print(f"{name} {t}s  {r.get('shot')}  world-rule {r.get('at')}  drawn-in {r.get('drawnIn')}", flush=True)
                for row in r.get("rows", []):
                    if row.get("type") == "actor":
                        print(f"    {row['id']}-{row['prop']} ground {row['world']}")
                    else:
                        print(f"    {row['id']:<6} {row['prop']:<12} {row['type']:<10} world {row['world']:+.3f} ({row['wjoint']})"
                              f"  screen {row['screen']:.2f} [{row['sjoints']}] body-over {row['over']:.2f}{'' if row['inView'] else ' OFF'}")
        finally:
            ctx.close()
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
