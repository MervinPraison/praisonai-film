/* standard approach_to_prop (docs/gaps.md Z2a, RS6b): a walk (or an entrance) to a prop's place ends on the audience
   side of the prop, facing that half. A place on the audience side keeps its stop; the walker ends turned to the prop
   only as far as the audience half allows (a sink against the back wall: three-quarter, not the back). When the place
   is behind the prop from the audience (the prop between the walker and the master's half), the stop is moved round the prop, at the same distance from it, to the
   nearest clear spot beside it on the audience's side; the walker ends turned to the prop as far as the audience half
   allows (a three-quarter cheat), so the last leg and the turn keep the face toward the master's half. A walk given a
   face: keeps it (the author named the way). */
PM.define('standard', 'approach_to_prop', {
  doc: 'an approach to a prop ends beside it on the audience side, turned to it as far as the audience half allows',
  order: 10,
  TURN: 70,          // the walker ends at most this far round from the master's way
  applies(b, W, ctx){
    if (!['walk', 'enter'].includes(b.do) || !W.actor || !PM.film.HAS_FACE.includes(W.actor.ch.kind)) return false;
    const to = b.params.to; if (typeof to !== 'string' || b.params.face != null || b.params.along != null) return false;
    const inst = W.props[to.split('.')[0]]; if (!inst || inst.cutaway) return false;
    // an approach to USE the prop (put on it, take from it, switch it: tea-time, the kettle on the counter) is left as
    // it is: those steps turn the walker to the prop again, so a stop moved round it only lost the face (tea-time least
    // bad 2 -> 8, measured)
    const steps = ctx.steps, i = steps.indexOf(b.step), MOVE = ['walk', 'enter', 'run', 'sit', 'exit', 'follow', 'wander'];
    for (let j = i + 1; j < steps.length; j++){ const r = steps[j].r || {}; if (r.who !== W.who) continue; if (MOVE.includes(r.do)) break;
      if (['what', 'to', 'on', 'at'].some(k => typeof r[k] === 'string' && W.props[r[k].split('.')[0]])) return false; }
    return true;
  },
  prop(b, W){ const id = b.params.to.split('.')[0], c = W.focus(id, W.start); return { id, c: [c[0], c[1]] }; },
  adjust(b, W, ctx){
    const A = ctx.audience, F = PM.film, D = F.DEG, me = PM.get('standard', 'approach_to_prop');
    const { id, c } = me.prop(b, W), E = W.point(b.params.to, W.start);
    if (E[2] > W.base + W.actor.H * .3) return;                    // a place up on the prop (a top, a shelf): not where feet go
    const r = Math.hypot(E[0] - c[0], E[1] - c[1]); if (r < 1) return;
    const hp = Math.atan2(c[1] - E[1], c[0] - E[0]);              // the way to the prop from the place given
    b.face = id;
    // the place is already on the audience side of the prop (the prop is not between the walker and the master's half):
    // the stop stays, and settle turns the walker no further round than the audience half allows (demo-worlds: moving
    // Nana from the sink's front to beside it put the cooker and the counter at her head, least bad 1 -> 2, measured)
    if (A.side(E, c) >= 0) return;
    // round the prop at the same distance: beside it (90 degrees off the audience's way) and toward the audience
    const Y = A.yaw * D, start = [W.pose.x, W.pose.y], cands = [];
    for (const k of [90, 75, 60, 105]) for (const sg of [1, -1]){ const th = Y + sg * k * D, P = [c[0] + Math.cos(th) * r, c[1] + Math.sin(th) * r];
      const Q = F.clearOfProps(W, W.who, P[0], P[1]); if (Math.hypot(Q[0] - P[0], Q[1] - P[1]) > 2) continue;
      if (!F.freeOfOthers(W, ctx, P)) continue;
      const [x0, y0, x1, y1] = W.bounds; if (P[0] < x0 + 2 || P[0] > x1 - 2 || P[1] < y0 + 2 || P[1] > y1 - 2) continue;
      cands.push({ P, k, d: Math.hypot(P[0] - start[0], P[1] - start[1]) }); }
    if (!cands.length) return;
    cands.sort((a, b2) => a.k - b2.k || a.d - b2.d);
    const best = cands.filter(x => x.k === cands[0].k).sort((a, b2) => a.d - b2.d)[0];
    b.params = Object.assign({}, b.params, { to: best.P });
    b.note('approach_to_prop', `stops beside ${id} on the audience side ([${best.P.map(v => v.toFixed(0))}], not ${b.given.to})`);
  },
  settle(b, W, ctx){
    const A = ctx.audience, D = PM.film.DEG, me = PM.get('standard', 'approach_to_prop'), p = b.plan;
    if (!b.face || !p) return;
    // the walker speaks next: speaker_facing turns the line into the audience half, so the walk ends as it comes in (a
    // turn at the walk's end as well swung demo-worlds' follow shot at 2.4 s onto empty floor: the G4 rule, measured)
    const steps = ctx.steps, i = steps.indexOf(b.step);
    for (let j = i + 1; j < steps.length; j++){ const r = steps[j].r || {}; if (r.who !== W.who) continue; if (r.do === 'say') return; break; }
    const wp = p.parts ? (p.parts.find(x => x.def && x.def.__name === 'walk') || {}).plan : p;   // enter: its walk part
    if (!wp || !wp.path) return;
    const end = wp.path.at(wp.L), c = W.focus(b.face, W.start), hp = Math.atan2(c[1] - end[1], c[0] - end[0]);
    const h = A.into(hp, me.TURN);
    wp.hEnd = h;
    if (Math.abs(PM.film.angLerp(0, h - hp, 1)) > 1e-3) b.note('approach_to_prop', `ends turned ${Math.round(h / D)} degrees (the prop at ${Math.round(hp / D)}, master ${A.yaw})`);
  },
});
