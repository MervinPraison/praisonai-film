/* point: point at a place or an actor with the right arm. */
PM.define('action', 'point', {
  edit: { shots: ['medium', 'wide'] },   // the automatic edit (src/edit.js, src/rules/action_seen.js): docs/gaps.md M11
  doc: 'point at a place or an actor (at:)',
  params: { at: null, dur: 1.4 },
  types: { at: 'place', dur: 'number' },
  needs: ['at'],
  plan(s, W){ const pt = W.focus(s.at, W.start), pre = PM.film.faceFirst(W, pt, 50);
    return { pt, ref: s.at, pre, w: s.dur, dur: s.dur + (pre ? pre.dur : 0) }; },
  apply(p, u, pose, F){
    if (p.pre){ PM.get('action', 'turn').apply(p.pre.plan, Math.min(u, p.pre.dur), pose, F); u -= p.pre.dur; if (u < 0) return; }
    pose.pointAt = PM.film.livePoint(F, p.ref); pose.point = PM.film.env(u, p.w, .35, .35);
  },
});
