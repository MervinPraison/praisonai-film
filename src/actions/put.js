/* put: put what is in the hand on or into a place. Into a prop's state key (to: box.letter) the prop draws it again;
   anywhere else (to: table.top) it is left lying there. */
PM.define('action', 'put', {
  edit: { idiom: 'using', seen: true },   // the automatic edit (src/edit.js, src/rules/action_seen.js): docs/gaps.md M11
  doc: 'put what you hold on or into a place (to: table.top, or box.letter to give it back to the prop)',
  params: { to: null, dur: 1.4 },
  types: { to: 'place', dur: 'number' },
  needs: ['to'],
  plan(s, W){
    const F = PM.film;
    if (!W.pose.held) throw new Error(`${W.who} holds nothing to put (take something first)`);
    let pt = W.point(s.to, W.start);
    let into = null; try { into = F.stateRef(W, s.to, 'to'); } catch (e) {}
    if (!into) pt = F.freeSpot(W, pt, String(s.to).split('.')[0], (W.pose.held && W.pose.held.prop) || null);   // on a surface: a free spot, never inside the kettle
    const pre = F.faceFirst(W, pt);
    return { pt, pre, into: into && { prop: into.prop, key: into.key }, held: W.pose.held, whole: (W.pose.held && W.pose.held.prop) || null, w: s.dur, rel: s.dur * .55, dur: s.dur + (pre ? pre.dur : 0), h: W.pose.h };
  },
  apply(p, u, pose, F){
    if (p.pre){ PM.get('action', 'turn').apply(p.pre.plan, Math.min(u, p.pre.dur), pose, F); u -= p.pre.dur; if (u < 0) return; }
    pose.target = p.pt;
    if (u < p.rel){ const k = ease(clamp(u / p.rel)); pose.hold = 1 - k; pose.reach = 1; return; }
    pose.held = null; pose.hold = 0; pose.reach = 1 - ease(clamp((u - p.rel) / (p.w - p.rel)));
    if (p.into) F.states[p.into.prop][p.into.key] = 1;
    else if (p.whole) F.moved[p.whole] = p.pt;                       // a whole prop is set down where it was put
    else F.items.push({ at: p.pt, h: p.h, draw: p.held });
  },
});
