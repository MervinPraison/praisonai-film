/* take: reach for a thing and hold it up. The thing is either something a prop holds (what: box.letter, one of the
   prop's state keys: the prop stops drawing it) or a small prop itself (what: mug1: it leaves its place). */
PM.define('action', 'take', {
  edit: { idiom: 'using', seen: true },   // the automatic edit (src/edit.js, src/rules/action_seen.js): docs/gaps.md M11
  doc: 'take a thing a prop holds (what: box.letter) or a small prop itself (what: mug1), and hold it',
  params: { what: null, dur: 1.6 },
  types: { what: 'thing|prop', dur: 'number' },
  needs: ['what'],
  plan(s, W){
    const F = PM.film;
    if (W.pose.held) throw new Error(`${W.who} already holds something (put or give it first)`);
    const [id, key] = String(s.what).split('.');
    let pt, r = null, whole = null, held;
    if (!key && W.props[id]){                       // a whole prop: small enough to carry
      const inst = W.props[id], h = (inst.size && inst.size[2]) || 99;
      if (h > W.actor.H * .5) throw new Error(`${id} (${inst.type}) is too big to carry (it is ${h.toFixed(0)} tall; ${W.who} is ${W.actor.H.toFixed(0)})`);
      whole = id; pt = W.focus(id, W.start); held = F.carry(W, inst);
    } else {
      r = F.stateRef(W, s.what);
      try { pt = W.point(s.what, W.start); } catch (e) { pt = W.point(r.prop, W.start); pt = [pt[0], pt[1], W.base + W.actor.H * .5]; }
      held = F.drawer(W, r.inst, r.key);
    }
    const grab = s.dur * .4, take = { prop: r && r.prop, key: r && r.key, whole, pt, grab, w: s.dur, held };
    // out of arm's reach (the mug on the table, from the door): walk up to it first, then turn to it and take it
    if (!((W.pose.sit || 0) > .5) && Math.hypot(pt[0] - W.pose.x, pt[1] - W.pose.y) > W.actor.H * .5){
      const wp = F.walkPlan({ to: [pt[0], pt[1]], avoid: true }, W, { to: [pt[0], pt[1]] });
      if (wp.dur > 0){ const e = wp.path.at(wp.L), h = wp.hEnd != null ? wp.hEnd : wp.path.heading(wp.L);
        return Object.assign(F.chain([{ def: 'walk', plan: wp, dur: wp.dur }, F.turnPart(h, F.headingTo({ x: e[0], y: e[1] }, pt), .5),
          { def: { apply: TAKE }, plan: Object.assign(take, { pre: null, dur: s.dur }), dur: s.dur }]), { chained: true }); } }
    const pre = F.faceFirst(W, pt);
    return Object.assign(take, { pre, dur: s.dur + (pre ? pre.dur : 0) });
  },
  apply: (p, u, pose, F) => p.chained ? PM.film.applyChain(p, u, pose, F) : TAKE(p, u, pose, F),
});
function TAKE(p, u, pose, F){
    if (p.pre){ PM.get('action', 'turn').apply(p.pre.plan, Math.min(u, p.pre.dur), pose, F); u -= p.pre.dur; if (u < 0) return; }
    pose.target = p.pt; pose.reach = ease(clamp(u / p.grab));
    if (u >= p.grab){ if (p.whole){ F.taken[p.whole] = true; delete F.moved[p.whole]; } else F.states[p.prop][p.key] = 0;
      pose.held = p.held; pose.hold = ease(clamp((u - p.grab) / (p.w - p.grab))); }
}
