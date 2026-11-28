/* rule empty_frame (review of f13feda, gap G4): a frame mostly empty ground. demo-chars 13.2-16.76 s (half the frame
   empty dusk ground), demo-street 12.37 s (60% empty paving), street-corner 22.37 s (70% paving and road), demo-life
   17.33 s, miras-letter 7.4 s (empty grass). The frame as a 32 x 18 grid: a cell is empty ground when its centre is
   on the set's ground (W.bounds and 10% round it; sky, backdrop and a room's walls are not ground) and on no actor's
   body box and no standing piece of a prop (ground decals do not count). Over 40% of the cells empty ground, at two of
   the shot's start, middle and end, is a fault. PM.get('rule', 'empty_frame').share(W, t, built, c) -> 0..1

   Room round a person (lane cal2, round-10 labels): ground within ROOM x a person's drawn height of their body box is
   the space a shot frames them in, not emptiness, and ground ahead of a walker (the box carried LEAD x its height along
   the way they move on the screen) is lead room. Measured against the round-10 review (docs/gaps.md "cal2"): every
   empty_frame fault on a medium or a walk the reviewer passed (park-day 5.79/13.21/14.91 s, demo-life 10.79 s,
   demo-street 12.17 s) was ground round a person the frame is about; the reviewer's empty-ground faults are ground far
   from anyone (demo-street's high wide, people ~6% of the frame's height). */
(() => {
  const EMPTY_MAX = .4, GX = 32, GY = 18;   // calibrated 22 Nov (docs/gaps.md G4): 4 of 5 labelled empty-ground faults over it, 5 of 33 ok frames
  const ROOM = .5, LEAD = 1;                // cal2: chosen on half A of the round-10 labels, scored on half B (docs/gaps.md "cal2")
  // each person on screen: their body box, its height and the unit way they move on the screen (null when standing)
  function people(W, t){ const S = PM.film.ruleScreen;
    return S.actorBoxes(W, t).map(({ id, box }) => { let u = null;
      try { const a = P(...W.pos(id, Math.max(0, t - .25), .5)), b = P(...W.pos(id, t + .25, .5)), d = Math.hypot(b[0] - a[0], b[1] - a[1]);
        if (d > .02 * (box[3] - box[1])) u = [(b[0] - a[0]) / d, (b[1] - a[1]) / d]; } catch (e) {}
      return { box, h: box[3] - box[1], u }; }); }
  const near = (x, y, b, r) => x >= b[0] - r && x <= b[2] + r && y >= b[1] - r && y <= b[3] + r;
  function roomOf(p, x, y, room, lead){ const r = room * p.h;
    if (near(x, y, p.box, r)) return true;
    if (!p.u || !lead) return false;
    for (const s of [.25, .5, .75, 1]){ const dx = p.u[0] * s * lead * p.h, dy = p.u[1] * s * lead * p.h;
      if (near(x, y, [p.box[0] + dx, p.box[1] + dy, p.box[2] + dx, p.box[3] + dy], r)) return true; }
    return false; }
  function shares(W, t, built, c, opts){ const S = PM.film.ruleScreen;
    return PM.film.inView(c, vb => { const ps = people(W, t), pieces = S.propBoxes(built).flatMap(p => p.pieces), ground = groundCells(W, vb);
      return opts.map(([room, lead]) => { let empty = 0;
        for (let i = 0; i < GX; i++) for (let j = 0; j < GY; j++){ if (!ground[i * GY + j]) continue;
          const x = vb[0] + (i + .5) / GX * vb[2], y = vb[1] + (j + .5) / GY * vb[3];
          if (!pieces.some(b => near(x, y, b, 0)) && !ps.some(p => roomOf(p, x, y, room, lead))) empty++; }
        return empty / (GX * GY); }); }); }
  const share = (W, t, built, c, room = ROOM, lead = LEAD) => shares(W, t, built, c, [[room, lead]])[0];
  // the cells whose centre is on the set's ground (W.bounds, 10% beyond each side): sky, a backdrop and a room's walls
  // are not ground, so a frame of wall or sky is never "empty ground" (preqa G4 calibration). The view's projection is
  // affine on the ground plane, so each cell centre is mapped back; if it is not (checked), the ground is sampled instead.
  const NG = 160;
  function groundCells(W, vb){ const [x0, y0, x1, y1] = W.bounds, mx = (x1 - x0) * .1, my = (y1 - y0) * .1, z = W.base, out = new Uint8Array(GX * GY);
    const o = P(0, 0, z), ex = P(100, 0, z), ey = P(0, 100, z), a = (ex[0] - o[0]) / 100, b = (ey[0] - o[0]) / 100, c = (ex[1] - o[1]) / 100, d = (ey[1] - o[1]) / 100;
    const chk = P(173, -61, z), det = a * d - b * c;
    if (Math.abs(det) > 1e-9 && Math.hypot(o[0] + a * 173 - b * 61 - chk[0], o[1] + c * 173 - d * 61 - chk[1]) < 1e-6 * (1 + Math.abs(chk[0]) + Math.abs(chk[1]))){
      for (let i = 0; i < GX; i++) for (let j = 0; j < GY; j++){ const u = vb[0] + (i + .5) / GX * vb[2] - o[0], v = vb[1] + (j + .5) / GY * vb[3] - o[1];
        const x = (d * u - b * v) / det, y = (a * v - c * u) / det;
        if (x >= x0 - mx && x <= x1 + mx && y >= y0 - my && y <= y1 + my) out[i * GY + j] = 1; }
      return out; }
    for (let i = 0; i <= NG; i++) for (let j = 0; j <= NG; j++){ const q = P(x0 - mx + i / NG * (x1 - x0 + 2 * mx), y0 - my + j / NG * (y1 - y0 + 2 * my), z);
      const ci = Math.floor((q[0] - vb[0]) / vb[2] * GX), cj = Math.floor((q[1] - vb[1]) / vb[3] * GY);
      if (ci >= 0 && ci < GX && cj >= 0 && cj < GY) out[ci * GY + cj] = 1; }
    return out; }
  const at = (W, t, built, seen, c) => share(W, t, built, c) > EMPTY_MAX ? ['more than 40% of the frame empty ground'] : [];
  // calibration (tools/preqa/label_verdicts): the share at every [room, lead] of the grid below, one pass
  const CALIB = [[0, 0], [.25, 0], [.5, 0], [.75, 0], [1, 0], [.25, 1], [.5, 1], [.75, 1], [.5, 2], [1, 1]];
  const calib = (W, t, built, c) => Object.fromEntries(shares(W, t, built, c, CALIB).map((v, i) => [CALIB[i].join('/'), +v.toFixed(4)]));
  PM.define('rule', 'empty_frame', {
    doc: 'more than 40% of the frame empty ground',
    share, shares, calib, at, bar: EMPTY_MAX, room: ROOM, lead: LEAD,
    judge(ctx){ const { W, cam, ts, builtAt } = ctx;
      const hidden = t => new Set(typeof cam.hide === 'function' ? cam.hide(t) : (cam.hide || []));
      const n = ts.filter(t => { const hd = hidden(t); return share(W, t, builtAt(t).filter(b => !hd.has(b.inst.id)), cam.at(t)) > EMPTY_MAX; }).length;
      return n >= 2 ? [`more than 40% of the frame empty ground`] : []; },
  });
})();
