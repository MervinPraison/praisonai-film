"""Lane stg (analysis only): at given film times, each actor's pose (x, y, heading, where the face points, seated),
the audience (the master's yaw, src/stage.js film.audience), the step each actor is in, the cut's camera then and the
face share from it; and per actor the best face share any camera on the held half (yaw within 90 degrees of the
master's, pitch 16) could get. JSON lines.

    python3 tools/preqa/_stg_probe.py [ROOT] FILM:T[,T...] [FILM:T ...]"""
import importlib.util
import json
import sys
from importlib.machinery import SourceFileLoader
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 and Path(sys.argv[1]).is_dir() else Path(__file__).resolve().parents[2]
args = [a for a in sys.argv[1:] if not Path(a).is_dir()]
sys.path.insert(0, str(ROOT / "bin"))
loader = SourceFileLoader("film_cli_stg", str(ROOT / "bin" / "film"))
spec = importlib.util.spec_from_loader("film_cli_stg", loader)
fm = importlib.util.module_from_spec(spec)
loader.exec_module(fm)

PROBE = r"""([t, edit, spec]) => {
  const R = window.__COMPILED, W = R.world, cams = R.cams, E = R.cfg.edits[edit] || [], F = PM.film, D = F.DEG;
  let name = null; for (const [t0, n] of E) if (t0 <= t + 1e-6) name = n;
  const cam = cams[name], c = cam ? cam.at(t) : null;
  const A = F.audience(W, spec);
  const actors = Object.keys(W.actors).filter(id => !W.pose(id, t).off).map(id => {
    const q = W.pose(id, t), st = W.steps.filter(s => s.who === id && s.start <= t && t < s.start + s.dur).map(s => s.r.do + (s.r.to ? '>' + JSON.stringify(s.r.to) : ''));
    let best = -2, bestYaw = null; for (let y = A.yaw - 90; y <= A.yaw + 90; y += 5){ const f = F.faceShare(W, id, t, {yaw: y, pitch: 16}); if (f > best){ best = f; bestYaw = y; } }
    return {id, kind: W.actors[id].ch.kind, x: +q.x.toFixed(1), y: +q.y.toFixed(1), h: Math.round(q.h / D), face: Math.round(F.faceDir(W, id, t) / D),
            sit: +(q.sit || 0).toFixed(2), facing: +A.facing(F.faceDir(W, id, t)).toFixed(2), steps: st,
            share: c ? +F.faceShare(W, id, t, c).toFixed(3) : null, bestHeld: +best.toFixed(2), bestYaw}; });
  const say = W.steps.find(s => s.r && s.r.do === 'say' && s.start <= t && t < s.end);
  return {camera: name, yaw: c ? +c.yaw.toFixed(1) : null, pitch: c ? +c.pitch.toFixed(1) : null, master: A.yaw, says: say ? say.who : null, to: say ? say.params.to : null, actors,
          log: (W.standardLog || []).map(l => `${l.i} ${l.standard}: ${l.msg}`).slice(0, 40)};
}"""

want = {}
for a in args:
    f, ts = a.split(":")
    want[f] = [float(x) for x in ts.split(",")]
cat = fm.catalog()
for name, ts in want.items():
    film = fm.Film(ROOT / "films" / f"{name}.yaml")
    sp, probs, ex, _ = fm.check_film(film, cat=cat, measure=False)
    html = fm.page_html(sp.get("title", film.name), fm.plugin_files(film.plugins), film.library, sp, True)
    W, H = fm.SIZES.get(str(sp.get("size", "16x9")), fm.SIZES["16x9"])
    rows = ex.get("cut") or []
    with fm.Page(html, (W, H)) as p:
        for t in ts:
            r = next((x for x in rows if x["t0"] <= t < x["t1"]), None)
            m = p.pg.evaluate(PROBE, [t, "cut", {"cameras": sp.get("cameras") or {}}])
            print(json.dumps({"film": name, "t": t, "shot": r and {k: r[k] for k in ("t0", "t1", "idiom", "subject")}, "why": r and r["why"][:200], **m}), flush=True)
