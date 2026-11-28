"""Calibration probe (lane calib, docs/gaps.md "Calibration"): what back_of_head, interpenetration and action_seen
compute at the reviewer's labelled times, on the camera the reviewer SAW (examples-r3/<film>/shots.txt, when the
current page still has it) and on today's cut camera. Raw numbers per actor / joint, not verdicts.

    python3 tools/preqa/_calib_probe.py FILM [FILM ...] --out out/calib/      (one JSON per film)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
import labels as L  # noqa: E402

PROBE_JS = r"""([cam, t, who, subj, idiom]) => { const C = window.__COMPILED, W = C.world, film = PM.film;
  let c; try { c = window.__film.camAt(cam, t); } catch (e) { return {missing: String(e)}; }
  if (!c) return {missing: 'no camera'};
  const built = PM.autoEdit.builtAt(t), out = {cam, yaw: c.yaw, pitch: c.pitch, heads: [], bodies: [], joints: [], acts: []};
  const cc = (C.cams || {})[cam] || window.__film.cfg.cameras[cam] || {};   // an over-the-shoulder camera: preset + who (its shoulder)
  out.preset = cc.preset || (cc.spec || {}).preset || null; out.cwho = [].concat(cc.who || (cc.spec || {}).who || []);
  const ids = Object.keys(W.actors).filter(id => { const q = W.pose(id, t); return !q.off && !(q.fade != null && q.fade < .5); });
  film.inView(c, vb => {
    const A = vb[2] * vb[3], RS = film.ruleScreen;
    const clip = b => [Math.max(b[0], vb[0]), Math.max(b[1], vb[1]), Math.min(b[2], vb[0] + vb[2]), Math.min(b[3], vb[1] + vb[3])];
    const area = b => Math.max(0, b[2] - b[0]) * Math.max(0, b[3] - b[1]);
    const sw = (W.steps.find(s => s.r && s.r.do === 'say' && s.start != null && s.start <= t && t < Math.max(s.end, s.start + .3)) || {}).who;
    const sp = sw && W.actors[sw] && film.HAS_FACE.includes(W.actors[sw].ch.kind) ? RS.headBox(W, sw, t) : null;
    for (const id of ids){ const k = W.actors[id].ch.kind, hb = RS.headBox(W, id, t), br = film.bodyRect(W, id, t);
      const ang = Math.acos(Math.max(-1, Math.min(1, Math.cos(c.yaw * Math.PI / 180 - film.faceDir(W, id, t))))) * 180 / Math.PI;
      const cl = hb ? clip(hb) : null;
      out.heads.push({id, kind: k, face: film.HAS_FACE.includes(k), angle: +ang.toFixed(1), share: +film.faceShare(W, id, t, c).toFixed(3),
        fill: hb ? +(area(cl) / A).toFixed(4) : null, inframe: hb ? +(area(cl) / (area(hb) || 1)).toFixed(3) : null,
        cover: hb && sp && id !== sw ? +(area(clip([Math.max(hb[0], sp[0]), Math.max(hb[1], sp[1]), Math.min(hb[2], sp[2]), Math.min(hb[3], sp[3])])) / (area(sp) || 1)).toFixed(3) : null,
        big: hb && sp && id !== sw ? +(area(hb) / (area(sp) || 1)).toFixed(3) : null,
        body_fill: +(area(clip(br)) / A).toFixed(4), body_in: +(area(clip(br)) / (area(br) || 1)).toFixed(3),
        hb: hb && hb.map(v => +v.toFixed(1)), br: br.map(v => +v.toFixed(1)), vb: vb.map(v => +v.toFixed(1))}); }
    // screen overlap of every pair of bodies and every body with every prop piece (share of the smaller)
    for (let i = 0; i < ids.length; i++) for (let j = i + 1; j < ids.length; j++){ const a = film.bodyRect(W, ids[i], t), b = film.bodyRect(W, ids[j], t);
      const o = area([Math.max(a[0], b[0]), Math.max(a[1], b[1]), Math.min(a[2], b[2]), Math.min(a[3], b[3])]) / Math.max(1e-9, Math.min(area(a), area(b)));
      const qa = W.pose(ids[i], t), qb = W.pose(ids[j], t);
      out.bodies.push({a: ids[i], b: ids[j], screen: +o.toFixed(3), ground: +Math.hypot(qa.x - qb.x, qa.y - qb.y).toFixed(1)}); }
  });
  for (const id of ids){ const A = W.actors[id];
    let an; try { an = A.ch.anchors(W.pose(id, t), { base: W.base }); } catch (e) { continue; }
    const mid = (a, b) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2];
    const J = A.ch.kind === 'human' ? { head: an.head, chest: an.chest, hip: an.hip, knee_l: mid(an.hip, an.foot_l), knee_r: mid(an.hip, an.foot_r), ankle_l: an.foot_l, ankle_r: an.foot_r, hand_l: an.hand_l, hand_r: an.hand_r }
      : { head: an.head, chest: an.chest, hip: an.hip };
    for (const { inst, parts } of built){ if (inst.cutaway) continue;
      const pcs = parts.filter(p => p.box && !p.flat).flatMap(p => p.pieces && p.pieces.length ? p.pieces : [p.box]);
      for (const [j, p] of Object.entries(J)){ if (!p) continue;
        const dd = pcs.reduce((m, b) => Math.max(m, Math.min(p[0] - b[0][0], b[1][0] - p[0], p[1] - b[0][1], b[1][1] - p[1], p[2] - b[0][2], b[1][2] - p[2])), -1e9);
        if (dd > -.05 * A.H) out.joints.push({id, joint: j, prop: inst.id, type: inst.type, furniture: !!(inst.def && inst.def.furniture), depth: +(dd / A.H).toFixed(3)}); } } }
  const R = PM.get('rule', 'action_seen');
  for (const u of R.under(W, t)){ const a = {who: u.who, act: u.act, thing: u.thing, said: !!u.said, start: u.s.start, end: u.s.end};
    if (W.actors[u.who]){ const A = W.actors[u.who], q = W.pose(u.who, t);
      film.inView(c, vb => { const br = film.bodyRect(W, u.who, t), cl = [Math.max(br[0], vb[0]), Math.max(br[1], vb[1]), Math.min(br[2], vb[0] + vb[2]), Math.min(br[3], vb[1] + vb[3])];
        a.body_h = +(Math.max(0, cl[3] - cl[1]) / vb[3]).toFixed(3);
        a.body_in = +((Math.max(0, cl[2] - cl[0]) * Math.max(0, cl[3] - cl[1])) / Math.max(1e-9, (br[2] - br[0]) * (br[3] - br[1]))).toFixed(3);
        try { const an = A.ch.anchors(q, { base: W.base }), ins = p => { const v = P(...p); return v[0] >= vb[0] && v[0] <= vb[0] + vb[2] && v[1] >= vb[1] && v[1] <= vb[1] + vb[3]; };
          a.hands_in = [an.hand_l, an.hand_r].filter(Boolean).filter(ins).length; } catch (e) {}
        if (u.thing && W.props[u.thing]){ const b = built.find(x => x.inst.id === u.thing);
          if (b){ const pcs = b.parts.filter(p => p.box && !p.flat).map(p => p.box), xs = [], ys = [];
            for (const bx of pcs) for (const i of [0, 1]) for (const j of [0, 1]) for (const k of [0, 1]){ const v = P(bx[i][0], bx[j][1], bx[k][2]); xs.push(v[0]); ys.push(v[1]); }
            if (xs.length){ const r = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)], w = Math.max(0, Math.min(r[2], vb[0] + vb[2]) - Math.max(r[0], vb[0])), h = Math.max(0, Math.min(r[3], vb[1] + vb[3]) - Math.max(r[1], vb[1]));
              a.thing_in = +(w * h / Math.max(1e-9, (r[2] - r[0]) * (r[3] - r[1]))).toFixed(3); } } } });
      let jm = 0, sm = 0; for (let k = 0; k <= 24; k++){ const qq = W.pose(u.who, u.s.start + (Math.max(u.s.end, u.s.start + .3) - u.s.start) * k / 24); jm = Math.max(jm, qq.jump || 0); sm = Math.max(sm, qq.sit || 0); }
      a.jump_h = +(jm / A.H).toFixed(3); a.sit_max = +sm.toFixed(3); }
    out.acts.push(a); }
  const say = W.steps.find(s => s.r && s.r.do === 'say' && s.start != null && s.start <= t && t < Math.max(s.end, s.start + .3));
  out.sayer = say ? say.who : null;
  out.rules = {}; const seen = ids;
  for (const r of ['back_of_head', 'interpenetration', 'action_seen']){ const RR = PM.get('rule', r); out.rules[r] = !RR.at ? 'no at' : r === 'back_of_head' ? RR.at(W, t, built, seen, c, out.sayer, out.preset === 'over_shoulder' ? out.cwho : [], [...(subj || []), ...(out.preset === 'over_shoulder' ? [] : out.cwho)]) : r === 'action_seen' ? RR.at(W, t, built, seen, c, idiom) : RR.at(W, t, built, seen, c, who); }
  return out; }"""


def reviewed_shots(film):
    p = L.TMP / "examples-r3" / film / "shots.txt"
    rows = []
    if p.is_file():
        for line in p.read_text().splitlines():
            m = re.match(r"\s*([\d.]+)-\s*([\d.]+)\s+(\S+)\s+(\S+)\s+(.*)", line)
            h = re.match(r"\s*([\d.]+)-\s*([\d.]+)\s+(\S+)\s*$", line)     # a hand edit: the camera only
            if h:
                rows.append({"t0": float(h.group(1)), "t1": float(h.group(2)), "idiom": None, "camera": h.group(3), "subject": ""})
            elif m:
                rest = m.group(5)
                subj = rest.split("[")[0].strip()
                rows.append({"t0": float(m.group(1)), "t1": float(m.group(2)), "idiom": m.group(3), "camera": m.group(4), "subject": subj})
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("films", nargs="+")
    ap.add_argument("--out", type=Path, default=ROOT / "out" / "calib")
    ap.add_argument("--root", type=Path, default=ROOT, help="the checkout whose films, cut and world are measured (the "
                    "reviewed render's commit, f13feda: its cut is the picture the reviewer saw)")
    ap.add_argument("--inject", action="store_true", help="load THIS checkout's src/rules/_screen.js and the three rules "
                    "into that page first (today's measures on the reviewed picture)")
    a = ap.parse_args(argv)
    here = ROOT
    globals()["ROOT"] = a.root.resolve()
    sys.path.insert(0, str(ROOT / "bin"))
    import film_gate as gate
    from importlib.machinery import SourceFileLoader
    import importlib.util
    loader = SourceFileLoader("film_cli_probe", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_cli_probe", loader)
    fm = importlib.util.module_from_spec(spec)
    loader.exec_module(fm)
    a.out.mkdir(parents=True, exist_ok=True)
    labs = L.load()
    for name in a.films:
        lab = labs.get(name) or {}
        ctx = gate.Ctx(fm, ROOT / "films" / f"{name}.yaml", "cut")
        try:
            film, spec_, probs, ex = ctx.post()
            shots = ex.get("cut") or next(iter(ex.values()), [])
            pg = ctx.page()
            if a.inject:
                # an older page's props lack today's `furniture: true` (bench, table, chair, counter, mailbox, sofa, desk,
                # shelf): set it, so the injected interpenetration judges the same props it does today
                pg.evaluate("""() => { for (const n of ['bench', 'table', 'chair', 'counter', 'mailbox', 'sofa', 'desk', 'shelf']){
                  try { const d = PM.get('prop', n); if (d) d.furniture = true; } catch (e) {} }
                  for (const n of ['jump', 'sit', 'put', 'take', 'give', 'keys']){   // and today's action flags (edit.seen: action_seen)
                  try { const d = PM.get('action', n); if (d) d.edit = Object.assign({}, d.edit || {}, {seen: true}); } catch (e) {} } }""")
                for f in ("_screen.js", "back_of_head.js", "interpenetration.js", "action_seen.js"):
                    pg.evaluate("src => { (0, eval)(src); }", (here / "src" / "rules" / f).read_text())
            rev = lab.get("reviewed_shots") or reviewed_shots(name)
            def at(rows, t):
                return next((s for s in rows if s["t0"] <= t < s["t1"]), rows[-1] if rows else None)
            times = set()
            for f in lab.get("faults") or []:
                times |= {f["t0"], round((f["t0"] + f["t1"]) / 2, 3), f["t1"]}
            times |= set(lab.get("ok") or [])
            stills = lab.get("stills") or []
            times |= set(stills)
            res = {"film": name, "cut": [{k: s.get(k) for k in ("t0", "t1", "camera", "subject", "idiom")} for s in shots],
                   "reviewed": rev, "stills": stills, "at": {}}
            for t in sorted(times):
                row = {}
                for kind, rows in (("now", shots), ("rev", rev)):
                    s = at(rows, t)
                    if not s:
                        continue
                    who = (s.get("subject") or "").split(" + ")[0].strip() or None
                    subj = [x.strip() for x in (s.get("subject") or "").split(" + ") if x.strip()]
                    row[kind] = pg.evaluate(PROBE_JS, [s["camera"], t, who, subj, s.get("idiom")])
                    row[kind]["who"] = who
                res["at"][str(round(t, 3))] = row
            (a.out / f"{name}.json").write_text(json.dumps(res, indent=1))
            print(name, "ok", len(times), "times", flush=True)
        finally:
            ctx.close()


if __name__ == "__main__":
    main()
