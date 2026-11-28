/* stand: get up from a seat and step forward off it. */
PM.define('action', 'stand', {
  edit: { shots: ['medium', 'eye_level'] },   // the automatic edit (src/edit.js, src/rules/action_seen.js): docs/gaps.md M11
  doc: 'stand up from a seat and step forward',
  params: { dur: .9 },
  types: { dur: 'number' },
  plan(s, W){
    if (!(W.pose.sit > .5)) throw new Error(`${W.who} is not sitting (sit on a seat first)`);
    const h = W.pose.h, H = W.actor.H;
    return { x0: W.pose.x, y0: W.pose.y, x1: W.pose.x + Math.cos(h) * H * .3, y1: W.pose.y + Math.sin(h) * H * .3, dur: s.dur };
  },
  apply(p, u, pose){ const k = ease(clamp(u / p.dur)); pose.sit = 1 - k; pose.x = lerp(p.x0, p.x1, k); pose.y = lerp(p.y0, p.y1, k); },
});
