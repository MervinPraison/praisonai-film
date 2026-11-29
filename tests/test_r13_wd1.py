"""Lane r13-wd1 (docs/gaps.md WD1): tall_behind must catch a slanted rod (swing leg) whose foot ends inside a walker's
head even when the touch falls between the shot's three default judge moments (ts) and even when the rod ends inside
the head rather than past the head's bottom (park-day 9.97-13.21 s, swing leg inside Nana's head at 10.97 s)."""
from __future__ import annotations

import importlib.util
from importlib.machinery import SourceFileLoader
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def fm():
    loader = SourceFileLoader("film_cli_r13_wd1", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_cli_r13_wd1", loader)
    m = importlib.util.module_from_spec(spec)
    loader.exec_module(m)
    yield m
    m.close_browser()


# Check park-day's 9.97-13.21 s shot (or whichever shot covers t=10.97 s): tall_behind must reject any camera where
# a slanted rod behind Nana rises out of the top of her head and enters it at any 0.125 s step during the shot.
CHECK_ROD_JS = """() => {
  const C = window.__COMPILED, W = C.world;
  const rows = C.explain.cut || [];
  const s = rows.find(r => r.t0 <= 10.97 && 10.97 < r.t1);
  if (!s) return {missing: true};
  const cam = s.camera;
  const hits = [];
  for (let t = s.t0 + 0.1; t < s.t1 - 0.05; t += 0.125){
    const c = window.__film.camAt(cam, t);
    PM.film.inView(c, vb => {
      const V = camBasis(c.yaw, Math.max(.5, Math.min(89.5, c.pitch))).V;
      const fl = v => V[0]*v[0] + V[1]*v[1];
      const q = W.pose('nana', t), an = W.actors.nana.ch.anchors(q, {base: W.base});
      const dh = fl(an.head), r = (an.top[2] - an.head[2]) / 1.25;
      const pts = [[r,0,0],[-r,0,0],[0,r,0],[0,-r,0],[0,0,r],[0,0,-r]].map(d => P(an.head[0]+d[0], an.head[1]+d[1], an.head[2]+d[2]));
      const xs = pts.map(v=>v[0]), ys = pts.map(v=>v[1]);
      const fb = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
      const hw = fb[2]-fb[0], hh = fb[3]-fb[1];
      for (const {inst, parts} of PM.autoEdit.builtAt(t)){
        if (inst.cutaway) continue;
        for (const p of parts) for (const [a, b] of p.rods || []){
          const rise = Math.abs(b[2]-a[2]), run = Math.hypot(b[0]-a[0], b[1]-a[1]);
          if (rise < 12 || rise < 1.5*run) continue;
          if (fl([(a[0]+b[0])/2, (a[1]+b[1])/2]) >= dh) continue;
          const pa = P(...a), pb = P(...b);
          const ymin = Math.min(pa[1], pb[1]), ymax = Math.max(pa[1], pb[1]);
          if (ymin < fb[1] && ymax > fb[1] + .15*hh){
            const xAt = y => { const k = Math.max(0, Math.min(1, (y - pa[1]) / ((pb[1] - pa[1]) || 1e-9))); return pa[0] + k * (pb[0] - pa[0]); };
            const yBot = Math.min(fb[3], ymax);
            const x0 = Math.min(xAt(fb[1]), xAt(yBot)), x1 = Math.max(xAt(fb[1]), xAt(yBot));
            if (x0 < fb[2] + .35*hw && x1 > fb[0] - .35*hw) hits.push({t: +t.toFixed(2), id: inst.id, intoHead: +((ymax-fb[1])/hh).toFixed(2)});
          }
        }
      }
    });
  }
  return {cam, t0: s.t0, t1: s.t1, why: s.why, hits};
}"""


def test_tall_behind_catches_slanted_rod_ending_in_walkers_head(fm):
    """(WD1) On park-day's walk to the bench (around 10.97 s), the chosen camera must not draw the swing leg rising
    out of Nana's head at any 0.125 s step of the shot."""
    film = fm.Film(ROOT / "films" / "park-day.yaml")
    sp, probs, ex, _ = fm.check_film(film, cat=fm.catalog(), measure=False)
    assert probs == [], probs
    html = fm.page_html(sp.get("title", film.name), fm.plugin_files(film.plugins), film.library, sp, True)
    W, H = fm.SIZES.get(str(sp.get("size", "16x9")), fm.SIZES["16x9"])
    with fm.Page(html, (W, H)) as p:
        res = p.pg.evaluate(CHECK_ROD_JS)
    assert res.get("hits") == [], res
