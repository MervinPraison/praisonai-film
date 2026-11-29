/* standard approach_to_open (lane r12, docs/gaps.md RN12a): someone who walks to a prop to OPEN it (a mailbox's door, a
   lid) ends where opening it keeps the face in the held half, and clear of the opening part's swing.
   approach_to_prop leaves an approach to USE a prop as written (the use steps turn the walker to the prop again); for
   an opening that left miras-letter's Mira square in front of the mailbox's door, the door facing the camera side, so
   she opened it, took the letter and stood with her back to every held camera (9.7-12.9 s, face share -0.33), and the
   door, swung out at her chest height, sat on her head from 13.5 s.
   Two rules, both measured before any camera exists:
   - the stop: the heading from it to the opening (the prop's door anchor) is within TURN degrees of the master's way;
     when the written stop is not, the walk ends instead at the nearest such spot round the opening, at the same reach
     (a third to a half of the walker's height), on the set and clear of the props; the turn to the prop that follows
     turns to the opening only as far as the audience half allows;
   - the swing: the stop is clear of the opening part's sweep (every anchor of the prop that moves when the state goes
     0 -> 1, as a segment widened by half the prop's width and the walker's body), so the open part is never against
     the head.
   A walk given face: keeps it. Applies to someone a hand edit's cameras are framed on too (handHeld): the cameras there
   follow her (who:), and lane hand's pin adjustment re-judges each pinned camera on the new staging. */
PM.define('standard', 'approach_to_open', {
  doc: 'a walk to open a prop ends beside the opening, facing the held half and clear of its swing',
  order: 11,
  handHeld: true,
  TURN: 70,          // the walker ends at most this far round from the master's way, as approach_to_prop
  MOVE: ['walk', 'enter', 'run', 'sit', 'exit', 'follow', 'wander'],
  // the open step this walk (or turn) leads to: {prop, key} or null
  opening(b, W, ctx){
    const me = PM.get('standard', 'approach_to_open'), steps = ctx.steps, i = steps.indexOf(b.step);
    for (let j = i + 1; j < steps.length; j++){ const r = steps[j].r || {}; if (r.who !== W.who) continue; if (me.MOVE.includes(r.do)) return null;
      if (r.do === 'open' && typeof r.what === 'string' && r.what.includes('.')){ const [id, key] = r.what.split('.'); if (W.props[id]) return { id, key }; } }
    return null; },
  applies(b, W, ctx){
    if (!W.actor || !PM.film.HAS_FACE.includes(W.actor.ch.kind)) return false;
    const me = PM.get('standard', 'approach_to_open'), o = me.opening(b, W, ctx); if (!o) return false;
    if (['walk', 'enter'].includes(b.do)) return b.params.face == null;
    if (b.do === 'turn'){ const t = b.params.to; return typeof t === 'string' && !t.startsWith('cam:') && t.split('.')[0] === o.id; }
    return false; },
  // the opening (the door anchor, else the prop's middle) and the segments its moving part sweeps
  geometry(W, o){
    const inst = W.props[o.id], s0 = Object.assign({}, inst.state0 || {}), s1 = Object.assign({}, s0, { [o.key]: 1 }); s0[o.key] = 0;
    const a0 = inst.anchors(s0) || {}, a1 = inst.anchors(s1) || {}, c = W.focus(o.id, W.start);
    const at = a0[o.key] || a0.door || c, sweep = [];
    for (const k of Object.keys(a0)) if (a1[k] && Math.hypot(a1[k][0] - a0[k][0], a1[k][1] - a0[k][1]) > 1) sweep.push([a0[k].slice(0, 2), a1[k].slice(0, 2)]);
    const half = inst.size ? Math.max(inst.size[0], inst.size[1]) / 2 : 6;
    // the opening's outward way (from the prop's middle through the opening): a hand reaches it from that side, never
    // through the prop's body (miras-letter: from the mailbox's side her right hand went in through its wall)
    const n = [at[0] - c[0], at[1] - c[1]], nl = Math.hypot(n[0], n[1]) || 1;
    return { at: [at[0], at[1]], sweep, half, n: [n[0] / nl, n[1] / nl] }; },
  segDist(p, [a, b]){ const d = [b[0] - a[0], b[1] - a[1]], L = d[0] * d[0] + d[1] * d[1], u = L > 0 ? Math.max(0, Math.min(1, ((p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1]) / L)) : 0;
    return Math.hypot(p[0] - a[0] - u * d[0], p[1] - a[1] - u * d[1]); },
  clearOfSwing(W, P, g){ const me = PM.get('standard', 'approach_to_open'), e = PM.film.extent(W, W.who), r = Math.max(e.W, e.F);
    return g.sweep.every(s => me.segDist(P, s) >= g.half + r + 1); },
  // the turn goes round the way whose worst facing is nearer the audience (as turn_front, which skips hand-held actors)
  settle(b, W, ctx){
    if (b.do !== 'turn' || !b.plan || b.plan.h1 == null) return;
    const A = ctx.audience, F = PM.film, p = b.plan, d = F.angLerp(0, p.h1 - p.h0, 1), alt = d > 0 ? d - 2 * Math.PI : d + 2 * Math.PI;
    const worst = dd => { let w = 1; for (let u = 0; u <= 1.0001; u += .05) w = Math.min(w, A.facing(p.h0 + dd * u)); return w; };
    if (worst(alt) > worst(d) + .3){ p.dh = alt; p.dur = Math.max(p.dur, .25 + Math.abs(alt) / Math.PI * .7);
      b.note('approach_to_open', `turns round by the front (${Math.round(alt / F.DEG)} degrees)`); } },
  adjust(b, W, ctx){
    const A = ctx.audience, F = PM.film, D = F.DEG, me = PM.get('standard', 'approach_to_open'), o = me.opening(b, W, ctx), g = me.geometry(W, o);
    if (b.do === 'turn'){
      // turn to the opening, as far as the audience half allows (the prop's middle is behind the opening's side)
      const p = W.pose, hp = Math.atan2(g.at[1] - p.y, g.at[0] - p.x), h = A.into(hp, me.TURN);
      b.params = Object.assign({}, b.params, { to: h / D });
      b.note('approach_to_open', `turns to ${o.id}.${o.key}: ${Math.round(h / D)} degrees (the opening at ${Math.round(hp / D)}, master ${A.yaw})`);
      return; }
    let E; try { E = b.params.to != null ? W.point(b.params.to, W.start) : null; } catch (e) { return; }
    if (!E && b.params.along != null){ const q = (W.props[b.params.along].params || {}).points || []; if (!q.length) return;
      const s = [W.pose.x, W.pose.y], f = q[0], l = q[q.length - 1]; E = Math.hypot(f[0] - s[0], f[1] - s[1]) < Math.hypot(l[0] - s[0], l[1] - s[1]) ? l : f; }
    if (!E) return;
    E = F.clearOfProps(W, W.who, E[0], E[1]);
    const hp = Math.atan2(g.at[1] - E[1], g.at[0] - E[0]);
    if (A.facing(hp) >= Math.cos(me.TURN * D) && me.clearOfSwing(W, E, g)) return;
    const H = W.actor.H, r = Math.max(H * .3, Math.min(H * .5, Math.hypot(E[0] - g.at[0], E[1] - g.at[1]))), cands = [];
    const [x0, y0, x1, y1] = W.bounds;
    for (let k = 0; k <= me.TURN; k += 10) for (const sg of k ? [1, -1] : [1]) for (const rr of [r, r * .85, r * 1.15]){
      const h = (A.yaw + sg * k) * D, P = [g.at[0] - Math.cos(h) * rr, g.at[1] - Math.sin(h) * rr];
      const Q = F.clearOfProps(W, W.who, P[0], P[1]); if (Math.hypot(Q[0] - P[0], Q[1] - P[1]) > 1) continue;
      if ((P[0] - g.at[0]) * g.n[0] + (P[1] - g.at[1]) * g.n[1] < 0) continue;     // on the opening's side of its face
      if (!me.clearOfSwing(W, P, g) || !F.freeOfOthers(W, ctx, P)) continue;
      if (P[0] < x0 + 2 || P[0] > x1 - 2 || P[1] < y0 + 2 || P[1] > y1 - 2) continue;
      cands.push({ P, k, d: Math.hypot(P[0] - E[0], P[1] - E[1]) }); }
    if (!cands.length) return;
    // the spot facing nearest the master's way, then the nearest to the written stop
    cands.sort((a, c) => a.k - c.k || a.d - c.d);
    const best = cands[0];
    b.params = Object.assign({}, b.params, { to: best.P }, b.params.along != null && b.params.to == null ? { replace_end: true } : {});
    b.note('approach_to_open', `stops beside ${o.id}.${o.key} facing the held half ([${best.P.map(v => v.toFixed(0))}], not [${E.map(v => v.toFixed(0))}]; ${best.k} degrees off the master)`);
  },
});
