/* praisonai-motion prop kit (docs/architecture.md §2.2): a local frame for a prop placed at p.at with heading p.h,
   and the isometric engine primitives re-stated in that frame, so one drawing works at any heading.

   Local axes: u = the prop's FRONT (heading 0 = world +x), v = its left (world +y at heading 0), w = up from the
   floor it stands on (ctx.base + p.z; p.z is the placement height, set by `atop:`, so no prop has a param named z). p.h is in DEGREES (0, 90, 180, 270 exact; any other angle works too; the
   depth boxes are then the world-aligned boxes round the turned parts).

     const F = pkFrame(p, ctx);
     F.at(u, v, w)            -> world point            F.N(u, v, w) -> world direction
     F.box(u0,v0,w0, u1,v1,w1, m, wk)                   a shaded box with all six faces (visible ones drawn)
     F.cyl / F.rod / F.ball / F.slab / F.poly / F.ring  the core shapes, placed through the frame
     F.pu(u) / F.pv(v) / F.pw(w)                        planes for core's on(plane, rectUV(...))
     F.text(u, v, w, str, size, [nu, nv, nw])           text lying on a face with that local normal
     F.part(name, [u0,v0,w0,u1,v1,w1], svg)             a byDepth part with an honest world box
     F.flat(name, svg)                                  a flat piece drawn with the ground (rugs, road paint, ponds)
     F.piece([u0,v0,w0,u1,v1,w1], svg)                  a sub-piece for pkSort (legs, wheels) inside one part
     F.pts(u0,v0,w0, u1,v1,w1)                          the 8 corners, for a cast-shadow hull
   Colours: pkMat('tomato' | '#a0c4ff' | {l,m,d}). Everything is shaded with core's `tone` (the sun), so a film with
   world light keeps every prop lit from the same side. */

const PK = {
  wall: CERAMIC, roof: PALS.cobalt, door: PALS.mustard, wood: WOOD, oak: matOf('#c99560'), walnut: matOf('#8e6236'),
  metal: METAL, dark: DARK, leaf: PALS.mint, bush: matOf('#7fbf8e'), flower: matOf('#f3a6bb'), red: PALS.tomato,
  stone: matOf('#e8e1cf'), rock: matOf('#b9b3a6'), brick: matOf('#c96a4f'), cream: matOf('#fff4d6'),
  fabric: matOf('#7f9bd6'), soft: matOf('#e9d7c0'), glass: '#cfe9f0', screenOff: '#2a2d33', black: matOf('#3a3632'),
};
const pkMat = (v, dflt = PK.wall) => { if (!v) return dflt; if (typeof v === 'object') return v;   // a colour name may be a theme's or a library palette's (src/palette.js)
  v = PM.palette ? PM.palette.resolve(v) : v; return typeof v === 'object' ? v : PALS[v] || PK[v] || (PM.palette && PM.palette.lookup(v)) || PM.draw.matOf(v); };
const pkSnap = v => Math.abs(v) < 1e-9 ? 0 : Math.abs(Math.abs(v) - 1) < 1e-9 ? Math.sign(v) : v;
const pkShade = (m, n) => typeof m === 'string' ? m : PM.draw.tone(n, m);
const PK_GLOW = '#ffe27a';

function pkFrame(p, ctx = {}){
  const a = (p.h || 0) * Math.PI / 180, c = pkSnap(Math.cos(a)), s = pkSnap(Math.sin(a));
  const [X, Y] = p.at || [0, 0], Z = (ctx.base || 0) + (p.z || 0), id = p.id || 'prop';
  const at = (u, v, w = 0) => [X + u*c - v*s, Y + u*s + v*c, Z + w];
  const N = (u, v, w = 0) => [u*c - v*s, u*s + v*c, w];
  const L3 = q => at(q[0], q[1], q[2]);
  const pts = (u0, v0, w0, u1, v1, w1) => { const o = []; for (const u of [u0, u1]) for (const v of [v0, v1]) for (const w of [w0, w1]) o.push(at(u, v, w)); return o; };
  const aabb = (u0, v0, w0, u1, v1, w1) => { const q = pts(u0, v0, w0, u1, v1, w1);
    return [[0,1,2].map(k => Math.min(...q.map(r => r[k]))), [0,1,2].map(k => Math.max(...q.map(r => r[k])))]; };
  const F = {
    id, c, s, X, Y, Z, at, N, L3, pts, aabb,
    vis: (u, v, w = 0) => vis(N(u, v, w)),
    pu: u => ([v, w]) => at(u, v, w), pv: v => ([u, w]) => at(u, v, w), pw: w => ([u, v]) => at(u, v, w),
    // a box with all six faces; faces turned away are skipped, so it is right from every side
    box(u0, v0, w0, u1, v1, w1, m, wk = 1, sil = true){
      const Fc = [
        [[1,0,0],  [[u1,v0,w0],[u1,v1,w0],[u1,v1,w1],[u1,v0,w1]]], [[-1,0,0], [[u0,v0,w0],[u0,v1,w0],[u0,v1,w1],[u0,v0,w1]]],
        [[0,1,0],  [[u0,v1,w0],[u1,v1,w0],[u1,v1,w1],[u0,v1,w1]]], [[0,-1,0], [[u0,v0,w0],[u1,v0,w0],[u1,v0,w1],[u0,v0,w1]]],
        [[0,0,1],  [[u0,v0,w1],[u1,v0,w1],[u1,v1,w1],[u0,v1,w1]]], [[0,0,-1], [[u0,v0,w0],[u1,v0,w0],[u1,v1,w0],[u0,v1,w0]]]];
      let o = '';
      for (const [n, q] of Fc){ const nw = N(...n); if (vis(nw)) o += PM.draw.shape(q.map(L3), pkShade(m, nw), wk * .8, { kind: 'box', normal: nw }); }
      return o + (sil ? PM.draw.hullInk(pts(u0, v0, w0, u1, v1, w1), wk * 1.8, { kind: 'box' }) : '');
    },
    cyl: (u, v, w0, w1, r, m, wk = 1.1, n = 24) => PM.draw.cyl(...at(u, v).slice(0, 2), Z + w0, Z + w1, r, pkMat(m), PM.draw.tone, wk, n),
    rod: (a3, b3, r, m, wk = 1, r1 = r, n = 16) => PM.draw.rod(L3(a3), L3(b3), r, pkMat(m), PM.draw.tone, wk, r1, n),
    ball: (c3, r, m, wk = 1.1) => PM.draw.ball(L3(c3), r, pkMat(m), wk),
    slab: (q, n, th, m, wk = 1) => slab(q.map(L3), N(...n), th, pkMat(m), wk),
    // a flat polygon (local points) shown when its local normal faces the camera; m a material or a flat colour
    poly(q, m, wk = 1, n = null){ const W = q.map(L3), nw = n ? N(...n) : norm(cross(sub(W[1], W[0]), sub(W[2], W[0])));
      return vis(nw) ? PM.draw.shape(W, pkShade(m, nw), wk, { kind: 'poly', normal: nw }) : ''; },
    // a closed horizontal ring of radius r at height w, as world points (for lofts)
    ring: (u, v, w, ru, rv = ru, n = 24) => on(F.pw(w), ellUV(u, v, ru, rv, n)),
    text(u, v, w, str, size, n = [1,0,0], col = null, weight = 800){
      const nw = N(...n); if (!vis(nw)) return '';
      const o = P(...at(u, v, w)), U = cross(nw, [0,0,1]);
      return `<text transform="${txM(o, Dv(...U), Dv(0,0,-1))}" font-size="${size}" fill="${col || PM.draw.inkColor()}" text-anchor="middle" font-family="ui-monospace,Menlo,monospace" font-weight="${weight}" letter-spacing=".04em">${str}</text>`;
    },
    part: (name, b, svg, extra = {}) => Object.assign({ id: name ? `${id}.${name}` : id, prop: id, box: aabb(...b), svg: String(svg), pieces: (svg && svg.pieces) || null }, extra),   // pieces: the world boxes pkSort sorted (a tap, a chair's rail), for the edit's tangency rules
    flat: (name, svg, b = null) => ({ id: name ? `${id}.${name}` : id, prop: id, flat: true, svg,
      box: b ? aabb(...b) : [[X - .1, Y - .1, Z - .5], [X + .1, Y + .1, Z]] }),
    piece: (b, svg) => [aabb(...b), svg],                                     // for pkSort
  };
  return F;
}

// sort a prop's own pieces back to front (legs before a table top, the far wheel before the body)
const pkSort = items => Object.assign(new String(byDepth(items.map(([b, svg]) => ({ box: b, svg })))), { pieces: items.map(([b]) => b) });
// a soft light pool on a floor (a lamp that is on): flat ellipse in local frame F at height w
const pkPool = (F, u, v, w, r, k = 1) => `<g opacity="${(.32 * k).toFixed(3)}">${fill(pd(F.ring(u, v, w, r, r * .9, 28)), PK_GLOW)}</g>`;
const pkLit = (k, off, on) => k <= 0 ? off : k >= 1 ? on : mix(off, on, k);
