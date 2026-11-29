"""Round 9's back-of-head / hidden-face lines (docs/gaps.md "Round 9 score", kind 2), re-measured on today's cut (lane
fk2, analysis only). For each (film, time): the cut's shot then (camera, idiom, its 'why'), and per person in frame the
face share (src/stage.js film.faceShare), whether that person says a line then, and the back_of_head rule's `at`
verdict on that camera at that time. JSON lines.

    python3 tools/preqa/_fk2_probe.py [ROOT] [FILM ...]      (ROOT: a checkout; default this one)"""
import importlib.util
import json
import sys
from importlib.machinery import SourceFileLoader
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 and Path(sys.argv[1]).is_dir() else Path(__file__).resolve().parents[2]
names = [a for a in sys.argv[1:] if not Path(a).is_dir()]
sys.path.insert(0, str(ROOT / "bin"))
loader = SourceFileLoader("film_cli_fk2", str(ROOT / "bin" / "film"))
spec = importlib.util.spec_from_loader("film_cli_fk2", loader)
fm = importlib.util.module_from_spec(spec)
loader.exec_module(fm)

# r9 review lines of this kind: film -> [(time, what)]
LINES = {
    "demo-cams": [(7.5, "OTS: Mira a back of head per line"), (14.5, "OTS: Mira a back of head per line")],
    "demo-life": [(11.5, "Leo's jump top-down, face hidden"), (12.5, "Leo from behind, Mira's face hidden top-down"),
                  (14.5, "OTS: Mira back of head; Leo a back under his own line")],
    "demo-street": [(8.5, "Sam a back of head (bench)"), (10.5, "Sam a back of head"), (12.5, "Sam back / Ada profile"),
                    (14.5, "Sam back / Ada profile"), (9.0, "Ada from behind at her approach")],
    "demo-worlds": [(0.5, "Nana from behind, opening wide"), (1.5, "Nana from behind, opening wide")],
    "miras-letter": [(4.5, "walks away, face hidden"), (5.5, "low behind Mira"), (6.5, "low behind Mira"), (9.5, "behind at the box"),
                     (11.5, "opens box, back to camera"), (12.5, "opens box, back to camera"), (15.5, "turns away with letter")],
    "park-day": [(17.5, "Pip from behind"), (19.5, "Pip from behind"), (22.5, "two-shot: Leo back on own line"), (23.5, "two-shot: Leo back"),
                 (24.5, "two-shot: Leo back"), (30.5, "Leo back through second wide"), (31.5, "Leo back"), (35.5, "Nana face under hair, high"),
                 (36.5, "Nana face under hair, high")],
    "street-corner": [(11.5, "Rex from behind"), (13.5, "Rex from behind"), (16.5, "Sam walks back to camera")],
    "tea-time": [(14.5, "two-shot: cat from behind"), (15.3, "two-shot: cat from behind"), (25.5, "final: Nana three-quarter back")],
}

PROBE = r"""([t, edit]) => {
  const R = window.__COMPILED, W = R.world, cams = R.cams, E = R.cfg.edits[edit] || [];
  let name = null; for (const [t0, n] of E) if (t0 <= t + 1e-6) name = n;
  const cam = cams[name]; if (!cam) return {error: 'no camera ' + name};
  const c = cam.at(t), F = PM.film;
  const say = W.steps.find(s => s.r && s.r.do === 'say' && s.start <= t && t < s.end);
  const people = Object.keys(W.actors).filter(id => !W.pose(id, t).off).map(id => {
    const face = F.HAS_FACE.includes(W.actors[id].ch.kind);
    return {id, kind: W.actors[id].ch.kind, face, share: +F.faceShare(W, id, t, c).toFixed(3),
            inFrame: F.faceInFrame(W, c, id, t)}; });
  let boh = null; try { boh = PM.get('rule', 'back_of_head').at(W, t, null, null, c, null, cam.preset === 'over_shoulder' ? [].concat(cam.who || []) : [], [].concat(cam.who || [])); } catch (e) { boh = 'error ' + e.message; }
  return {camera: name, preset: cam.preset, yaw: +c.yaw.toFixed(1), pitch: +c.pitch.toFixed(1), says: say ? say.who : null, to: say ? say.params.to : null, people, back_of_head: boh};
}"""

cat = fm.catalog()
for f in sorted((ROOT / "films").glob("*.yaml")):
    if f.stem not in LINES or (names and f.stem not in names):
        continue
    film = fm.Film(f)
    sp, probs, ex, _ = fm.check_film(film, cat=cat, measure=False)
    html = fm.page_html(sp.get("title", film.name), fm.plugin_files(film.plugins), film.library, sp, True)
    W, H = fm.SIZES.get(str(sp.get("size", "16x9")), fm.SIZES["16x9"])
    rows = ex.get("cut") or []
    with fm.Page(html, (W, H)) as p:
        for t, what in LINES[f.stem]:
            r = next((x for x in rows if x["t0"] <= t < x["t1"]), None)
            m = p.pg.evaluate(PROBE, [t, "cut"])
            print(json.dumps({"film": f.stem, "t": t, "what": what, "shot": r and {k: r[k] for k in ("t0", "t1", "idiom", "subject", "camera")},
                              "why": r and r["why"][:240], **m}), flush=True)
