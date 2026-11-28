/* exit: walk to the board's edge on one side (the nearest clear edge point) or into a place (to: house.door), and
   leave; after it, the actor is gone. fade: seconds to fade out at the end (0: gone at once). */
PM.define('action', 'exit', {
  edit: { idiom: 'moving' },   // the automatic edit (src/edit.js, src/rules/action_seen.js): docs/gaps.md M11
  doc: 'leave at the board edge on a side (left, right, front, back) or into a place (house.door)',
  params: { to: 'right', via: [], speed: null, fade: 0 },
  types: { to: 'side|place', via: 'places', speed: 'number', fade: 'number' },
  endsOff: true,
  plan(s, W){
    const F = PM.film, side = F.SIDES[s.to];
    const end = side ? F.edgePoint(W, s.to, [W.pose.x, W.pose.y], W.actor.H * .17 + 1) : W.point(s.to, W.start).slice(0, 2);
    const wp = F.walkPlan({ via: s.via, speed: s.speed, avoid: true }, W, { to: end });
    const fade = s.fade;
    return F.chain([{ def: 'walk', plan: wp, dur: wp.dur },
      { def: { apply(p, u, ps){ ps.fade = fade ? 1 - clamp(u / fade) : 0; if (u >= fade) ps.off = true; } }, plan: {}, dur: fade }]);
  },
  apply: (p, u, pose, F) => PM.film.applyChain(p, u, pose, F),
});
