/* prop: room. Four walls round a floor (the ground draws the floor), for a doll's-house cutaway: each wall is its own
   part with an outward `normal`, so set.cutaway() hides the walls facing the camera (drawn then as a low stub, so
   the room still reads as a room). Options: a door and a window on any wall ('front' +u, 'back' -u, 'left' +v,
   'right' -v; door_at / window_at slide them along the wall). State door 0..1 opens the door into the room.
   Parts: wall_front, wall_back, wall_left, wall_right, door. Anchors: centre, door (the doorway), inside (just
   inside the door), outside, window. */
PM.define('prop', 'room', {
  doc: 'four cutaway walls with a door and a window', cutaway: true,
  params: { width: 120, depth: 100, height: 44, thick: 2, color: '#f3e6cc', outside: '#e3e0d2', skirting: '#b98d5f',
    door: 'left', door_at: 0, door_w: 16, door_h: 33, window: 'back', window_at: 0, window_w: 30, window_h: 18, window_z: 15 },
  state: { door: 0 },
  size: p => [p.depth + 2 * p.thick, p.width + 2 * p.thick, p.height],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), W = p.width / 2, D = p.depth / 2, H = p.height, t = p.thick;
    const ic = pkMat(p.color).l, inner = { l: ic, m: mix(ic, '#000000', .07), d: mix(ic, '#000000', .18) }, outer = pkMat(p.outside), skirt = pkMat(p.skirting);
    // each wall: the axis it is normal to, its inner plane, outward sign, and the span along the other axis
    const walls = {
      back:  { ax: 'u', c: -D, sg: -1, a0: -W - t, a1: W + t }, front: { ax: 'u', c: D, sg: 1, a0: -W - t, a1: W + t },
      right: { ax: 'v', c: -W, sg: -1, a0: -D, a1: D },         left:  { ax: 'v', c: W, sg: 1, a0: -D, a1: D },
    };
    const parts = [];
    for (const [name, wl] of Object.entries(walls)){
      const ops = [];
      if (p.door === name) ops.push({ a0: p.door_at - p.door_w / 2, a1: p.door_at + p.door_w / 2, w0: 0, w1: p.door_h, door: true });
      if (p.window === name) ops.push({ a0: p.window_at - p.window_w / 2, a1: p.window_at + p.window_w / 2, w0: p.window_z, w1: p.window_z + p.window_h });
      const draw = hh => pkWall(F, wl, t, hh, ops.filter(o => o.w0 < hh).map(o => Object.assign({}, o, { w1: Math.min(o.w1, hh) })), inner, outer, skirt, hh === H);
      const c0 = Math.min(wl.c, wl.c + wl.sg * t), c1 = Math.max(wl.c, wl.c + wl.sg * t);
      const lb = hh => wl.ax === 'u' ? [c0, wl.a0, 0, c1, wl.a1, hh] : [wl.a0, c0, 0, wl.a1, c1, hh];
      const n = wl.ax === 'u' ? F.N(wl.sg, 0, 0) : F.N(0, wl.sg, 0);
      parts.push(F.part('wall_' + name, lb(H), draw(H), { normal: n, cut: { box: F.aabb(...lb(3)), svg: draw(3) } }));
      if (ops.some(o => o.door)){
        const o = ops.find(o => o.door), a = st.door * 100 * Math.PI / 180, dw = o.a1 - o.a0, ci = wl.c - wl.sg * .3;
        // hinged at a0, swinging into the room (against the outward normal)
        const pt = (d, w) => wl.ax === 'u' ? [ci - wl.sg * d * Math.sin(a), o.a0 + d * Math.cos(a), w] : [o.a0 + d * Math.cos(a), ci - wl.sg * d * Math.sin(a), w];
        const q = [pt(0, 0), pt(dw, 0), pt(dw, o.w1), pt(0, o.w1)];
        const nn = norm(cross(sub(q[1], q[0]), [0, 0, 1]));
        let leaf = F.slab(q, nn, .9, PK.oak, 1.1) + F.ball(add3(pt(dw - 2.2, 15.5), mul3(nn, F.vis(...nn) ? 1.6 : -.7)), .7, METAL, .7);
        // an honest box: the leaf and its thickness, never reaching into the wall (so it sorts in front of it)
        const all = [...q, ...q.map(x => add3(x, mul3(nn, .9)))], lo = [0, 1].map(k => Math.min(...all.map(x => x[k]))), hi = [0, 1].map(k => Math.max(...all.map(x => x[k])));
        const k = wl.ax === 'u' ? 0 : 1;
        if (wl.sg > 0) hi[k] = Math.min(hi[k], wl.c - .05); else lo[k] = Math.max(lo[k], wl.c + .05);
        parts.push(F.part('door', [lo[0], lo[1], 0, hi[0], hi[1], o.w1], leaf, { normal: n }));
      }
    }
    return { parts, shadowPts: [] };
  },
  anchors(p, st, ctx){
    const F = pkFrame(p, ctx), W = p.width / 2, D = p.depth / 2;
    const on = (side, at, off) => ({ back: [-D + off, at], front: [D - off, at], right: [at, -W + off], left: [at, W - off] }[side] || [0, 0]);
    const a = {};
    a.centre = F.at(0, 0, 0);
    if (p.door){ a.door = F.at(...on(p.door, p.door_at, 0), 0); a.inside = F.at(...on(p.door, p.door_at, 10), 0); a.outside = F.at(...on(p.door, p.door_at, -10), 0); }
    if (p.window) a.window = F.at(...on(p.window, p.window_at, 0), p.window_z + p.window_h / 2);
    a.front = a.centre;
    return a;
  },
});

/* one wall as SVG: wl = {ax: 'u' | 'v', c (inner plane), sg (outward), a0, a1 (span)}, openings [{a0, a1, w0, w1, door}].
   Draws the reveals of each opening, the glass, the face toward the camera (with holes), then the top and the ends. */
function pkWall(F, wl, t, H, ops, inner, outer, skirt, full){
  const P3 = (c, a, w) => wl.ax === 'u' ? F.at(c, a, w) : F.at(a, c, w);
  const Nn = (c, a, w) => wl.ax === 'u' ? F.N(c, a, w) : F.N(a, c, w);
  const cIn = wl.c, cOut = wl.c + wl.sg * t, nOut = Nn(wl.sg, 0, 0), nIn = Nn(-wl.sg, 0, 0);
  const rect = (c, a0, w0, a1, w1) => [P3(c, a0, w0), P3(c, a1, w0), P3(c, a1, w1), P3(c, a0, w1)];
  let s = '';
  for (const o of ops){                                                   // reveals (seen through the hole)
    const rv = [[[o.a0, 0], Nn(0, 1, 0), [cIn, o.a0, o.w0], [cOut, o.a0, o.w0], [cOut, o.a0, o.w1], [cIn, o.a0, o.w1]],
                [[o.a1, 0], Nn(0, -1, 0), [cIn, o.a1, o.w0], [cOut, o.a1, o.w0], [cOut, o.a1, o.w1], [cIn, o.a1, o.w1]],
                [[0, o.w1], Nn(0, 0, -1), [cIn, o.a0, o.w1], [cOut, o.a0, o.w1], [cOut, o.a1, o.w1], [cIn, o.a1, o.w1]]];
    if (o.w0 > 0) rv.push([[0, o.w0], Nn(0, 0, 1), [cIn, o.a0, o.w0], [cOut, o.a0, o.w0], [cOut, o.a1, o.w0], [cIn, o.a1, o.w0]]);
    for (const [, n, ...q] of rv) if (vis(n)) s += shape(q.map(x => P3(...x)), tone(n, outer), .8);
    if (!o.door && full){                                                 // glass and glazing bars at mid-wall
      const cm = (cIn + cOut) / 2, g = rect(cm, o.a0, o.w0, o.a1, o.w1), am = (o.a0 + o.a1) / 2, wm = (o.w0 + o.w1) / 2;
      s += `<g opacity=".8">${fill(pd(g), PK.glass)}</g>` + ink(pd(g), .8) + line([P3(cm, am, o.w0), P3(cm, am, o.w1)], 1.1) + line([P3(cm, o.a0, wm), P3(cm, o.a1, wm)], 1.1);
    }
  }
  for (const [c, n, m] of [[cOut, nOut, outer], [cIn, nIn, inner]]){      // the big face toward the camera, with holes
    if (!vis(n)) continue;
    const d = pd(rect(c, wl.a0, 0, wl.a1, H)) + ops.map(o => pd(rect(c, o.a0, o.w0, o.a1, o.w1))).join('');
    s += `<path d="${d}" fill="${tone(n, m)}" fill-rule="evenodd"/>` + ink(d, 1);
    if (m === inner){                                                     // skirting board along the inner foot
      const cuts = ops.filter(o => o.w0 < 1.5).sort((x, y) => x.a0 - y.a0); let a = wl.a0;
      const cs = c - wl.sg * .08;
      for (const o of [...cuts, { a0: wl.a1, a1: wl.a1 }]){ if (o.a0 > a + .2) s += shape(rect(cs, a, 0, o.a0, Math.min(1.6, H)), tone(n, skirt), .7); a = o.a1; }
    }
  }
  // top (with gaps where an opening reaches it) and the two ends
  const tops = []; let a = wl.a0;
  for (const o of ops.filter(o => o.w1 >= H).sort((x, y) => x.a0 - y.a0)){ tops.push([a, o.a0]); a = o.a1; }
  tops.push([a, wl.a1]);
  for (const [a0, a1] of tops) if (a1 > a0) s += shape([P3(cIn, a0, H), P3(cIn, a1, H), P3(cOut, a1, H), P3(cOut, a0, H)], tone([0, 0, 1], outer), .9);
  for (const [aa, sg] of [[wl.a0, -1], [wl.a1, 1]]){ const n = Nn(0, sg, 0); if (vis(n)) s += shape([P3(cIn, aa, 0), P3(cOut, aa, 0), P3(cOut, aa, H), P3(cIn, aa, H)], tone(n, outer), .9); }
  return s;
}
