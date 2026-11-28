/* praisonai-motion: small shared helpers on top of the isometric SVG engine (src/engine.js).
   Load order on a page: core.js, then util.js, then rig.js / world.js / camera.js / film.js, then the scene.
   Names here are globals; none clashes with core.js's reserved list (see SKILL.md "Reserved names"). */

const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const seg = (t, a, b) => clamp((t - a) / (b - a));               // 0 before a, 1 after b, linear between
const lerp = (a, b, t) => a + (b - a) * t;
const lerp3 = (a, b, t) => [0,1,2].map(i => lerp(a[i], b[i], t));
const add3 = (...vs) => [0,1,2].map(i => vs.reduce((s, v) => s + v[i], 0));
const mul3 = (v, k) => v.map(x => x * k);
const mid3 = (a, b) => lerp3(a, b, .5);
// shortest turn from angle a to angle b (radians)
const angLerp = (a, b, t) => { let d = ((b - a + Math.PI) % (2*Math.PI) + 2*Math.PI) % (2*Math.PI) - Math.PI; return a + d * t; };

// a ball made of stacked rings (heads, hands, canopies, bushes)
function ball(c, r, m, w = 1.1){
  const D = window.PM && PM.draw;
  if (D && D._active && !window.__IDBUF) return D.ball(c, r, m, w);
  const rings = []; for (let la = -90; la <= 90; la += 22.5){ const a = la*Math.PI/180;
    rings.push(on(PZ(c[2] + r*Math.sin(a)), ellUV(c[0], c[1], Math.max(.01, r*Math.cos(a)), Math.max(.01, r*Math.cos(a)), 18))); }
  let s = ''; for (let i = 0; i < rings.length - 1; i++) s += loft(rings[i], rings[i+1], n => toneI(n, m));
  return s + hullInk(rings.flat(), w);
}
// a flat polygon drawn only when it faces the viewer (normal from the winding unless given)
function polyF(pts, m, w = 1.2, n = null, shade = tone){
  const D = window.PM && PM.draw, act = D && D._active && !window.__IDBUF;
  if (!n) n = norm(cross(sub(pts[1], pts[0]), sub(pts[2], pts[0])));
  if (!vis(n)) return '';
  const sh = act ? (shade === tone ? D.tone : shade === toneI ? D.toneI : shade) : shade;
  return (act ? D.shape : shape)(pts, sh(n, m), w, { kind: 'poly', normal: n });
}
// a thin slab (a door leaf): quad q, its normal n, thickness th; both faces and the four edges
function slab(q, n, th, m, w = 1){
  const q2 = q.map(p => add3(p, mul3(n, th)));
  let s = '';
  for (let i = 0; i < 4; i++){ const a = q[i], b = q[(i+1)%4], e = [a, b, q2[(i+1)%4], q2[i]], en = norm(cross(sub(b, a), n));
    s += polyF(e, m, w*.8, en); }
  return s + polyF(q2, m, w, n) + polyF(q.slice().reverse(), m, w, mul3(n, -1));
}
// a walking path through points [[x,y],...]: length, point at distance d, heading at d (looks 6 units either side)
function makePath(points){
  let len = 0; const segs = [];
  for (let i = 1; i < points.length; i++){ const a = points[i-1], b = points[i], l = Math.hypot(b[0]-a[0], b[1]-a[1]); segs.push([a, b, l]); len += l; }
  const at = d => { d = clamp(d, 0, len);
    for (let i = 0; i < segs.length; i++){ const [a, b, l] = segs[i];
      if (d <= l || i === segs.length - 1){ const k = clamp(d / l); return [lerp(a[0], b[0], k), lerp(a[1], b[1], k)]; } d -= l; } };
  const heading = d => { const a = at(d - 6), b = at(d + 6); return Math.atan2(b[1] - a[1], b[0] - a[0]); };
  return { points, len, at, heading };
}
