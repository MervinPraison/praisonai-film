/* give: hand what you hold to another actor (to:); both turn to each other, the arm goes out, the other takes it. */
PM.define('action', 'give', {
  edit: { idiom: 'using', cut_on: true, seen: true },   // the automatic edit (src/edit.js, src/rules/action_seen.js): docs/gaps.md M11
  doc: 'give what you hold to another actor (to:), who takes it and holds it',
  params: { to: null, dur: 1.6 },
  types: { to: 'actor', dur: 'number' },
  needs: ['to'],
  plan(s, W){
    const F = PM.film, o = W.actors[s.to];
    if (!o) throw new Error(`to: '${s.to}' is not in the cast (cast: ${Object.keys(W.actors).join(', ')})`);
    if (!W.pose.held) throw new Error(`${W.who} holds nothing to give (take something first)`);
    const q = W.at(W.start).poses[s.to], d = Math.hypot(q.x - W.pose.x, q.y - W.pose.y), reach = (W.actor.H + o.H) * .62;
    if (d > reach) throw new Error(`${s.to} is ${d.toFixed(0)} away, too far to hand over (walk within ${reach.toFixed(0)} first: walk to: ${s.to})`);
    if (q.held) throw new Error(`${s.to} already holds something`);
    const ha = F.headingTo(W.pose, [q.x, q.y]), hb = F.headingTo(q, [W.pose.x, W.pose.y]);
    return { to: s.to, held: W.pose.held, ha0: W.pose.h, ha, hb0: q.h, hb, x: (W.pose.x + q.x) / 2, y: (W.pose.y + q.y) / 2,
             z: W.base + Math.min(W.actor.H, o.H) * .55, dur: s.dur, swap: s.dur * .5, touches: [s.to] };
  },
  apply(p, u, pose, F){
    const k = ease(clamp(u / .5)), o = F.poses[p.to], hand = [p.x, p.y, p.z];
    pose.h = PM.film.angLerp(p.ha0, p.ha, k); o.h = PM.film.angLerp(p.hb0, p.hb, k);
    if (u < p.swap){ pose.give = ease(clamp(u / p.swap)); pose.giveTo = hand; pose.hold = 1 - pose.give; o.target = hand; o.reach = ease(seg(u, p.swap * .5, p.swap)); return; }
    pose.held = null; pose.hold = 0; pose.give = 1 - ease(clamp((u - p.swap) / (p.dur - p.swap))); pose.giveTo = hand;
    o.held = p.held; o.target = hand; o.reach = 1; o.hold = ease(clamp((u - p.swap) / (p.dur - p.swap)));
  },
});
