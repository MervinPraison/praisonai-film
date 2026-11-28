/* reach: reach the right hand toward a place, then bring it back. */
PM.define('action', 'reach', {
  edit: { idiom: 'using' },   // the automatic edit (src/edit.js, src/rules/action_seen.js): docs/gaps.md M11
  doc: 'reach toward a place (at:) and back',
  params: { at: null, dur: 1.2 },
  types: { at: 'place', dur: 'number' },
  needs: ['at'],
  plan(s, W){ const pt = W.point(s.at, W.start), pre = PM.film.faceFirst(W, pt);
    return { pt, pre, w: s.dur, dur: s.dur + (pre ? pre.dur : 0) }; },
  apply(p, u, pose, F){
    if (p.pre){ PM.get('action', 'turn').apply(p.pre.plan, Math.min(u, p.pre.dur), pose, F); u -= p.pre.dur; if (u < 0) return; }
    pose.target = p.pt; pose.reach = PM.film.env(u, p.w, .45, .45);
  },
});
