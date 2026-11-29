/* sit: walk to a seat if it is not right here, turn round, and sit down on it (the seat's height sets the hips). */
PM.define('action', 'sit', {
  edit: { shots: ['medium', 'wide'], cut_on: true, seen: true },   // the automatic edit (src/edit.js, src/rules/action_seen.js): docs/gaps.md M11
  doc: 'sit on a seat (on: bench.seat): walks there first if needed, turns round, sits; dip: sinks into the seat (0..1, or true) and settle: comes back up (an ease; spring by default)',
  params: { on: null, dur: .9, dip: null, settle: null },
  types: { on: 'place', dur: 'number', dip: 'number|boolean', settle: 'ease' },
  needs: ['on'],
  plan(s, W){
    const F = PM.film, S = W.point(s.on, W.start), id = String(s.on).split('.')[0];
    let front = null; try { front = W.point(id + '.front', W.start); } catch (e) {}
    let mid = S; try { mid = W.point(id + '.seat', W.start); } catch (e) {}          // every seat of a bench faces the way the bench does
    const hs = front ? Math.atan2(front[1] - mid[1], front[0] - mid[0]) : W.pose.h + Math.PI;
    // stand in front of the seat to sit; if a table is there (a chair tucked in), come from the side or from behind
    const r0 = W.actor.H * .3, feet = PM.film.solids(W).filter(b => b.id !== id && b.box[0][2] < W.base + W.actor.H * .6);
    const free = q => !feet.some(b => q[0] > b.box[0][0] - 2 && q[0] < b.box[1][0] + 2 && q[1] > b.box[0][1] - 2 && q[1] < b.box[1][1] + 2);
    // also avoid standing on another actor waiting in front of the seat (docs/gaps.md S17; o.r already holds their full extent)
    const others = F.actorFeet(W, W.start, W.who, null);
    const clearOf = q => !others.some(o => q[0] > o.r[0] - 2 && q[0] < o.r[2] + 2 && q[1] > o.r[1] - 2 && q[1] < o.r[3] + 2);
    // of the two sides, the one nearer where they stand: nobody walks round the chair to come in from its far side
    // (demo-worlds after W22: from the sink she walked past chair1 to its far side first; docs/gaps.md W23)
    const pt = d => [S[0] + Math.cos(hs + d) * r0 * 1.3, S[1] + Math.sin(hs + d) * r0 * 1.3], far = q => Math.hypot(q[0] - W.pose.x, q[1] - W.pose.y);
    const cands = [pt(0), ...[pt(Math.PI / 2), pt(-Math.PI / 2)].sort((a, b) => far(a) - far(b)), pt(Math.PI)];
    const A = cands.find(q => free(q) && clearOf(q)) || cands.find(free)
           || [S[0] + Math.cos(hs) * r0, S[1] + Math.sin(hs) * r0];
    const parts = [];
    let pose = W.pose;
    if (Math.hypot(A[0] - pose.x, A[1] - pose.y) > 2){
      const wp = F.walkPlan({ to: A, avoid: true }, W, { to: A, inside: true }); parts.push({ def: 'walk', plan: wp, dur: wp.dur });
      pose = Object.assign({}, pose, { x: A[0], y: A[1], h: wp.hEnd != null ? wp.hEnd : wp.path.heading(wp.L) }); }
    const tp = F.turnPart(pose.h, hs, .7); if (tp) parts.push(tp);
    parts.push({ def: { apply(p, u, ps){ const k = ease(clamp(u / p.dur)); ps.x = lerp(A[0], S[0], k); ps.y = lerp(A[1], S[1], k); ps.h = hs; ps.sit = k; ps.seatZ = S[2]; ps.walk = 0; } },
                 plan: { dur: s.dur }, dur: s.dur });
    if (s.dip != null && s.dip !== false){                 // sink into the seat as the weight lands, then settle back up
      const q = s.dip === true ? .3 : +s.dip; if (!(q > 0 && q <= 1)) throw new Error(`dip: 0..1 (got ${s.dip})`);
      const ez = F.easeOf(s.settle != null ? s.settle : 'spring');
      parts.push({ def: { apply(p, u, ps){ ps.squash = u < .12 ? q * ease(u / .12) : q * (1 - p.ez(clamp((u - .12) / (p.dur - .12)))); } }, plan: { ez, dur: .7 }, dur: .7 }); }
    return F.chain(parts);
  },
  apply: (p, u, pose, F) => PM.film.applyChain(p, u, pose, F),
});
