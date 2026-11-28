"""Screen-overlap probe (lane scr, docs/gaps.md "SCR"): at review times, on the cut's camera, how much of each person in
the frame a NEARER prop piece draws over (its convex screen outline), whether it crosses the head, and how close a
person's lowest point sits to the top edge of a FARTHER prop's outline (a small one drawn standing on it).

    python3 tools/preqa/_scr_probe.py FILM:T[,T...] [FILM:T ...]

One JSON line per (film, t): the shot, and per actor in the frame the worst prop for each measure. Raw numbers, not
verdicts: the rule's bars are set from these (tests/labels ok frames vs round 9's lines).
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
  const cc = window.__film.cfg.cameras[cam] || {}, hid = new Set(typeof cc.hide === 'function' ? cc.hide(t) : (cc.hide || []));
  const R = PM.get('rule', 'interpenetration'), built = PM.autoEdit.builtAt(t);
  return film.inView(c, vb => { const ids = Object.keys(W.actors).filter(id => { const r = film.bodyRect(W, id, t);
      return r[2] > vb[0] && r[0] < vb[0] + vb[2] && r[3] > vb[1] && r[1] < vb[1] + vb[3]; });
    return {cam, yaw: c.yaw, pitch: c.pitch, m: R.overMeasure(W, t, built, ids, c, hid, vb)}; }); }"""


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("items", nargs="+", help="FILM:T,T,...")
    ap.add_argument("--edit", default="cut")
    a = ap.parse_args(argv)
    sys.path.insert(0, str(ROOT / "bin"))
    import film_gate as gate
    loader = SourceFileLoader("film_cli_scr", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_cli_scr", loader)
    fm = importlib.util.module_from_spec(spec)
    loader.exec_module(fm)
    for item in a.items:
        name, ts = item.split(":")
        ctx = gate.Ctx(fm, ROOT / "films" / f"{name}.yaml", a.edit)
        try:
            film, spec_, probs, ex = ctx.post()
            shots = ex.get(a.edit) or next(iter(ex.values()), [])
            pg = ctx.page()
            for t in [float(x) for x in ts.split(",")]:
                s = next((s for s in shots if s["t0"] <= t < s["t1"]), shots[-1])
                r = pg.evaluate(PROBE_JS, [s["camera"], t])
                r.update(film=name, t=t, shot=f"{s['t0']:.2f}-{s['t1']:.2f}", idiom=s.get("idiom"), why=(s.get("why") or "")[:160])
                print("SCR " + json.dumps(r), flush=True)
        finally:
            ctx.close()


if __name__ == "__main__":
    main()
