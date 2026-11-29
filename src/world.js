/* praisonai-motion world kit: pieces of a small garden world, each returning a byDepth part {id, box, svg}
   (or plain SVG for flat ground pieces). Coordinates as in src/engine.js: x = depth toward viewer-right,
   y = toward viewer-left, z = up; `base` is the ground's top. The defaults are the "Mira's letter" garden. */

const WORLD_COLORS = {
  grass: matOf('#a9cf86'), stone: matOf('#e8e1cf'), wall: CERAMIC, roof: PALS.cobalt, door: PALS.mustard,
  tree: PALS.mint, bush: matOf('#7fbf8e'), flower: matOf('#f3a6bb'), box: PALS.tomato, boxIn: matOf('#b84a36'),
  flag: PALS.mustard, chimney: matOf('#c96a4f'),
};

// stepping stones every 9.5 units along a path from makePath()
function stones(path, base = 3, Cc = WORLD_COLORS){
  let s = ''; for (let d = 4; d < path.len - 4; d += 9.5){ const [x, y] = path.at(d);
    s += shape(on(PZ(base + .25), ellUV(x, y, 3.8, 3.4, 14)), Cc.stone.l, .9); } return s;
}

/* House: walls x0..x1 (front face at x1), y0..y1, base..wall; a door on the front face; gable roof along y.
   house(st, H) returns three parts: body, roof, door leaf (st.door: 0 closed .. 1 open). */
const HOUSE = { x0: 20, x1: 70, y0: 110, y1: 180, base: 3, wall: 50, door: { y0: 134, y1: 150, z1: 30 } };
function house(st, H = HOUSE, Cc = WORLD_COLORS){
  const { x0, x1, y0, y1, base, wall } = H, D = H.door;
  let b = box(x0, y0, base, x1, y1, wall, Cc.wall, tone, 1.3);
  if (vis([1,0,0])){                                                    // front: door opening, two windows, lintel
    b += shape(on(PX(x1 + .1), rectUV(D.y0, base, D.y1, D.z1)), '#3b302a', 1.4);
    for (const [ya, yb] of [[y0 + 6, y0 + 18], [y1 - 24, y1 - 12]]){
      const za = base + 19, zb = base + 33, zm = (za + zb) / 2;
      b += shape(on(PX(x1 + .1), rectUV(ya, za, yb, zb)), '#cfe9f0', 1.4) + line(on(PX(x1 + .2), [[(ya+yb)/2, za], [(ya+yb)/2, zb]]), 1)
        + line(on(PX(x1 + .2), [[ya, zm], [yb, zm]]), 1) + fill(pd(on(PX(x1 + .2), [[ya+1.5, zb - 2], [ya+5, zb - 2], [ya+1.5, za + 4]])), '#ffffff', 'opacity=".4"'); }
    b += shape(on(PX(x1 + .1), rectUV(D.y0 - 2, D.z1, D.y1 + 2, D.z1 + 2.2)), Cc.wall.d, 1);
  }
  const sx0 = x0 + 14, sx1 = x0 + 34, sz0 = base + 19, sz1 = base + 33;
  if (vis([0,1,0])) b += shape(on(PY(y1 + .1), rectUV(sx0, sz0, sx1, sz1)), '#cfe9f0', 1.4) + line(on(PY(y1 + .2), [[(sx0+sx1)/2, sz0], [(sx0+sx1)/2, sz1]]), 1);
  if (vis([0,-1,0])) b += shape(on(PY(y0 - .1), rectUV(sx0, sz0, sx1, sz1)), '#cfe9f0', 1.4);
  if (vis([-1,0,0])) b += shape(on(PX(x0 - .1), rectUV(y0 + 20, base + 1, y0 + 36, base + 25)), Cc.door.m, 1.3);   // back door

  // roof: gable ends (wall colour, round window), back slope, chimney, front slope with three courses
  const e0 = x0 - 6, e1 = x1 + 6, ry = (x0 + x1) / 2, rz = wall + 24, ez = wall - 2;
  let r = '';
  for (const y of [y0, y1]){ const tri = [[e0, y, ez], [e1, y, ez], [ry, y, rz]], n = y === y1 ? [0,1,0] : [0,-1,0];
    if (vis(n)) r += shape(tri, tone(n, Cc.wall), 1.2) + shape(on(PY(y + (n[1] > 0 ? .1 : -.1)), ellUV(ry, wall + 9, 3.4, 3.4, 14)), '#cfe9f0', 1); }
  const back = [[e0, y0, ez], [ry, y0, rz], [ry, y1, rz], [e0, y1, ez]], front = [[e1, y0, ez], [e1, y1, ez], [ry, y1, rz], [ry, y0, rz]];
  const nB = norm([-(rz - ez), 0, ry - e0]), nF = norm([rz - ez, 0, e1 - ry]);
  if (vis(nB)) r += shape(back, tone(nB, Cc.roof), 1.4);
  r += box(x0 + 8, y1 - 22, wall + 12, x0 + 16, y1 - 14, wall + 34, Cc.chimney, tone, 1.2) + box(x0 + 7, y1 - 23, wall + 34, x0 + 17, y1 - 13, wall + 36.5, DARK, tone, 1);
  if (vis(nF)) r += shape(front, tone(nF, Cc.roof), 1.4) + [1,2,3].map(i => line([[e1 - (e1-ry)*i/4, y0, ez + (rz-ez)*i/4], [e1 - (e1-ry)*i/4, y1, ez + (rz-ez)*i/4]], .8)).join('');
  for (const [i, tri] of [[[e0, y0, ez], [ry, y0, rz], [e1, y0, ez]], [[e0, y1, ez], [e1, y1, ez], [ry, y1, rz]]].entries()){
    const n = i ? [0,1,0] : [0,-1,0]; if (vis(n)) r += line(tri, 1.6); }
  r += hullInk([back, front].flat(), 2.6);

  // the door leaf, hinged on the y1 side, opening outward
  const a = (st.door || 0) * 95 * Math.PI/180, W = D.y1 - D.y0;
  const u = [Math.sin(a), -Math.cos(a), 0], p0 = [x1 + .2, D.y1, base], q = [p0, add3(p0, mul3(u, W)), add3(p0, mul3(u, W), [0,0,D.z1 - base]), add3(p0, [0,0,D.z1 - base])];
  const n = norm(cross(u, [0,0,1])).map(v => -v);
  let dl = slab(q, n, 1.4, Cc.door, 1.2);
  dl += ball(add3(add3(p0, mul3(u, W - 2.5), [0,0,14]), mul3(vis(n) ? n : n.map(v => -v), 1.8)), .9, METAL, .8);
  const xs = q.map(p => p[0]), ys = q.map(p => p[1]);
  return [
    { id: 'house', box: [[x0, y0, base], [x1, y1, wall]], svg: b },
    { id: 'roof', box: [[e0, y0, ez], [e1, y1, wall + 36.5]], svg: r },
    { id: 'door', box: [[Math.min(...xs) - .1, Math.min(...ys) - 1.5, base], [Math.max(...xs) + 1.5, Math.max(...ys) + 1.5, D.z1]], svg: dl },
  ];
}
const houseShadowPts = (H = HOUSE) => { const B = H.base, e0 = H.x0 - 6, e1 = H.x1 + 6, ry = (H.x0 + H.x1)/2, ez = H.wall - 2, rz = H.wall + 24;
  return [[H.x0,H.y0,B],[H.x1,H.y0,B],[H.x1,H.y1,B],[H.x0,H.y1,B],[e0,H.y0-5,ez],[e1,H.y0-5,ez],[e1,H.y1+5,ez],[e0,H.y1+5,ez],[ry,H.y0-5,rz],[ry,H.y1+5,rz]]; };

function tree([x, y], base = 3, Cc = WORLD_COLORS){
  let s = rod([x, y, base], [x, y, base + 39], 2.6, WOOD, tone, 1.4) + rod([x, y, base + 27], [x - 6, y + 5, base + 37], 1.2, WOOD, tone, 1);
  s += ball([x - 5, y + 6, base + 49], 12, Cc.tree, 1.6) + ball([x + 2, y - 2, base + 55], 15, Cc.tree, 2) + ball([x - 2, y + 2, base + 67], 10, Cc.tree, 1.6);
  return { id: 'tree', box: [[x - 18, y - 18, base], [x + 18, y + 18, base + 79]], svg: s };
}
const treeShadowPts = ([x, y], base = 3) => [[x-14, y-14, base + 57], [x+14, y+14, base + 57], [x-3, y-3, base], [x+3, y+3, base], [x, y, base + 77]];

function bush([x, y, r], base = 3, Cc = WORLD_COLORS){
  return { id: 'bush', box: [[x - r, y - r, base], [x + r, y + r, base + 2*r]],
           svg: ball([x, y, base + r*.85], r, Cc.bush, 1.4) + ball([x + r*.3, y - r*.4, base + r*1.3], r*.45, Cc.flower, .9) }; }
const bushShadowPts = ([x, y, r], base = 3) => [[x-r, y-r, base + r], [x+r, y+r, base + r], [x, y, base + 2*r], [x, y, base]];

/* Mailbox: rounded box x0..x1 on a post, a drop-down door on the x1 face (st.mdoor 0..1), a flag on the y1 side
   (st.flag 1 = up), a letter inside until st.hold. */
const MAILBOX = { x0: 138, x1: 152, y0: 34, y1: 46, z0: 30, z1: 41, post: [145, 40], base: 3 };
function mailbox(st, M = MAILBOX, Cc = WORLD_COLORS){
  const [px, py] = M.post, prof = rrUV(M.y0, M.z0, M.y1, M.z1, 4.5, 6), d = (st.mdoor || 0) * 92 * Math.PI/180;
  let s = rod([px, py, M.base], [px, py, M.z0], 1.5, DARK, tone, 1.2);
  const back = on(PX(M.x0), prof), front = on(PX(M.x1), prof);
  if (vis([-1,0,0])) s += shape(back, tone([-1,0,0], Cc.box), 1.4);
  s += extrude(prof, M.x0, M.x1, Cc.box);
  if (vis([1,0,0])){ s += shape(on(PX(M.x1 + .05), rrUV(M.y0 + .9, M.z0 + .9, M.y1 - .9, M.z1 - .9, 3.6, 6)), '#2a2420', 1);
    if (!st.hold) s += shape([[M.x1 - .2, py - 3, M.z0 + 2.2], [M.x1 - .2, py + 3, M.z0 + 2.2], [M.x1 - .2, py + 3, M.z0 + 6.4], [M.x1 - .2, py - 3, M.z0 + 6.4]], '#fffaf0', .8); }
  s += hullInk([...back, ...front], 2.2);
  const dq = prof.map(([y, z]) => [M.x1 + .3 + (z - M.z0)*Math.sin(d), y, M.z0 + (z - M.z0)*Math.cos(d)]);
  const dn = [Math.cos(d), 0, -Math.sin(d)];
  s += vis(dn) ? shape(dq, tone(dn, Cc.box), 1.4) : shape(dq, tone(dn.map(v => -v), Cc.boxIn), 1.4);
  s += ball([M.x1 + .3 + 9*Math.sin(d) + 1.1*Math.cos(d), py, M.z0 + 9*Math.cos(d) - 1.1*Math.sin(d)], .9, METAL, .8);
  const fa = (st.flag == null ? 1 : st.flag) * 90 * Math.PI/180, fp = [M.x0 + 4, M.y1 + .8, M.z0 + 4];
  const tip = [fp[0] - 10*Math.cos(fa), fp[1], fp[2] + 10*Math.sin(fa)];
  s += rod(fp, tip, .55, Cc.flag, tone, .8) + polyF([tip, add3(tip, [3.6*Math.sin(fa), 0, -3.6*Math.cos(fa)]), add3(tip, [3.6*Math.sin(fa) + 3*Math.cos(fa), 0, -3.6*Math.cos(fa) + 3*Math.sin(fa)]), add3(tip, [3*Math.cos(fa), 0, 3*Math.sin(fa)])], Cc.flag, 1, [0,1,0]);
  // the box is declared a little short on +x so a person standing at the open door sorts in front of it
  return { id: 'mailbox', box: [[M.x0 - 2, M.y0 - 1, M.base], [M.x1 + 4, M.y1 + 2, M.z1 + 8]], svg: s };
}
const mailboxShadowPts = (M = MAILBOX) => [[M.x0, M.y0, M.z1], [M.x1, M.y1, M.z1], [M.x0, M.y1, M.z0], [M.x1, M.y0, M.z0], [M.post[0], M.post[1], M.base]];

// a letter (envelope with a stamp) centred c, facing heading h
function letterSvg(c, h){
  const f2 = [Math.cos(h), Math.sin(h), 0], u = [-Math.sin(h), Math.cos(h), 0];
  const q = [add3(c, mul3(u, -3.4), [0,0,-2.2]), add3(c, mul3(u, 3.4), [0,0,-2.2]), add3(c, mul3(u, 3.4), [0,0,2.2]), add3(c, mul3(u, -3.4), [0,0,2.2])];
  const sideN = vis(f2) ? f2 : f2.map(v => -v);
  let s = shape(q, '#fffaf0', 1);
  s += line([q[3], add3(c, [0,0,-.4]), q[2]], .8);
  s += shape([add3(c, mul3(u, 1.6), [0,0,.6]), add3(c, mul3(u, 2.8), [0,0,.6]), add3(c, mul3(u, 2.8), [0,0,1.8]), add3(c, mul3(u, 1.6), [0,0,1.8])].map(p => add3(p, mul3(sideN, .1))), '#e2483d', .6);
  return s;
}
