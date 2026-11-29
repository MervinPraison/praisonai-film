"""Round 14 H6 & L14:
- H6: quad pointy ears have 3D side width (two faces meeting at the tip) so they stay visible from 180 deg behind
      instead of collapsing edge-on (docs/gaps.md H6).
- L14: animals (cat, dog, bird, quad) honour life: blink (squashed eye lids) and breathe (chest/body expansion),
       with zero change when blink=0, breathe=0 (docs/gaps.md L14).
"""
from __future__ import annotations

import pytest

from test_standards import fm, staged  # noqa: F401


@pytest.fixture(scope="module", autouse=True)
def _one_browser_per_module():
    yield
    fm.close_browser()


ANIMALS_FILM = """title: animals_h6_l14
set: park
cast:
  fox: {kind: quad, species: fox, at: [140, 150], facing: [140, 190]}
  cat: {from: marmalade, at: [165, 150], facing: [165, 190]}
  dog: {from: rex, at: [190, 150], facing: [190, 190]}
  bird: {from: pip, at: [115, 150], facing: [115, 190]}
action:
  - {who: fox, do: nod, dur: 1.0}
cameras:
  wide: {preset: master, yaw: 35}
edits:
  cut: {auto: true, seed: 1}
"""

CHECK_JS = """() => {
  const W = window.__COMPILED.world;
  const parsePolys = svg => {
    const out = [];
    for (const m of svg.matchAll(/<path[^>]*d="([^"]+)"/g)){
      const nums = (m[1].match(/-?\\d+(?:\\.\\d+)?/g) || []).map(Number);
      const pts = [];
      for (let i = 0; i + 1 < nums.length; i += 2) pts.push([nums[i], nums[i + 1]]);
      if (pts.length >= 3){
        let a = 0;
        for (let i = 0; i < pts.length; i++){ const j = (i + 1) % pts.length; a += pts[i][0]*pts[j][1] - pts[j][0]*pts[i][1]; }
        const xs = pts.map(p => p[0]), ys = pts.map(p => p[1]);
        out.push({ area: Math.abs(a) / 2, w: Math.max(...xs) - Math.min(...xs), h: Math.max(...ys) - Math.min(...ys) });
      }
    }
    return out;
  };
  // H6: draw fox from straight behind (facing +y=90 deg, camera yaw=-90 -> 180 deg behind)
  const fox = W.actors.fox;
  const poseBack = { x: 0, y: 0, h: Math.PI / 2, t: 0 };
  let earPolysBack = [];
  PM.film.inView({ yaw: -90, pitch: 8, c: [0, 0, 12], e: 30 }, () => {
    const d = fox.ch.draw(poseBack, { base: 0 });
    // Count triangular/tall ear-like polygons above the head centre
    earPolysBack = parsePolys(d.svg).filter(p => p.h > 8 && p.w > 4 && p.area > 18);
  });
  // Check fox ear specifically via a fox with bright distinct earColor vs rest
  const foxSpec = PM.character({ kind: 'quad', species: 'fox', earColor: '#123456' });
  let earBackWidth = 0, earBackHeight = 0;
  PM.film.inView({ yaw: -90, pitch: 8, c: [0, 0, 12], e: 30 }, () => {
    const d = foxSpec.draw(poseBack, { base: 0 });
    const earChunks = d.svg.match(/<path[^>]*d="([^"]+)"[^>]*>/g) || [];
    for (const ch of earChunks){
      const fm2 = ch.match(/fill="#([0-9a-f]{6})"/i);
      if (!fm2) continue;
      const r = parseInt(fm2[1].slice(0,2), 16), g = parseInt(fm2[1].slice(2,4), 16), b = parseInt(fm2[1].slice(4,6), 16);
      if (b > r + 25 && b > g + 10){
        const dm = ch.match(/d="([^"]+)"/);
        const nums = (dm[1].match(/-?\\d+(?:\\.\\d+)?/g) || []).map(Number);
        const xs = nums.filter((_, i) => i % 2 === 0);
        const ys = nums.filter((_, i) => i % 2 === 1);
        if (xs.length >= 3){
          earBackWidth = Math.max(earBackWidth, Math.max(...xs) - Math.min(...xs));
          earBackHeight = Math.max(earBackHeight, Math.max(...ys) - Math.min(...ys));
        }
      }
    }
  });
  // L14: blink and breathe change the drawn SVG for cat, dog, bird, fox (when facing camera)
  const l14 = {};
  PM.film.inView({ yaw: 90, pitch: 15, c: [0, 0, 10], e: 30 }, () => {
    for (const id of ['cat', 'dog', 'bird', 'fox']){
      const ch = W.actors[id].ch;
      const base = ch.draw({ x: 0, y: 0, h: Math.PI / 2, t: 0 }, { base: 0 }).svg;
      const blink = ch.draw({ x: 0, y: 0, h: Math.PI / 2, t: 0, blink: 0.9 }, { base: 0 }).svg;
      const breathe = ch.draw({ x: 0, y: 0, h: Math.PI / 2, t: 0, breathe: 1.0 }, { base: 0 }).svg;
      const zero = ch.draw({ x: 0, y: 0, h: Math.PI / 2, t: 0, blink: 0, breathe: 0 }, { base: 0 }).svg;
      l14[id] = { blinkChanged: blink !== base, breatheChanged: breathe !== base, zeroSame: zero === base };
    }
  });
  return { earBackWidth, earBackHeight, earBackRatio: earBackHeight > 0 ? earBackWidth / earBackHeight : 0, l14 };
}"""


def test_h6_fox_pointy_ears_have_width_from_straight_behind(tmp_path):
    """H6: from 180 deg behind, a fox's pointy ears are not edge-on (width/height ratio >= 0.35; before H6: ~0.20)."""
    probs, _, res = staged(tmp_path, ANIMALS_FILM, CHECK_JS)
    assert not probs, probs
    assert res["earBackRatio"] >= 0.35, f"fox ears collapsed edge-on from behind (w={res['earBackWidth']:.2f}, h={res['earBackHeight']:.2f}, ratio={res['earBackRatio']:.2f})"


def test_l14_animals_honour_blink_and_breathe_with_zero_default_change(tmp_path):
    """L14: cat, dog, bird and quad honour pose.blink and pose.breathe; blink=0, breathe=0 is bit-identical."""
    probs, _, res = staged(tmp_path, ANIMALS_FILM, CHECK_JS)
    assert not probs, probs
    for aid, v in res["l14"].items():
        assert v["zeroSame"], f"{aid}: blink=0,breathe=0 changed drawing"
        assert v["blinkChanged"], f"{aid}: pose.blink did not change drawing: {v}"
        assert v["breatheChanged"], f"{aid}: pose.breathe did not change drawing: {v}"
