/* turn: face a place, an actor, a camera (cam:NAME, so a character can look into the lens) or a heading in degrees. */
PM.define('action', 'turn', {
  edit: { shots: ['medium', 'closeup'] },   // the automatic edit (src/edit.js, src/rules/action_seen.js): docs/gaps.md M11
  doc: 'turn to face a place, an actor, a camera (cam:NAME) or a heading in degrees (to:); ease: how it turns (back overshoots)',
  params: { to: null, dur: null, ease: null },
  types: { to: 'place|camera|number', dur: 'number', ease: 'ease' },
  needs: ['to'],
  plan(s, W){
    const h0 = W.pose.h, F = PM.film, ez = s.ease != null ? F.easeOf(s.ease) : null;
    if (typeof s.to === 'string' && s.to.startsWith('cam:')) return { h0, h1: h0, cam: s.to.slice(4), dur: s.dur || .8, ez };
    const h1 = typeof s.to === 'number' ? s.to * F.DEG : F.headingTo(W.pose, W.focus(s.to, W.start));
    const d = Math.abs(F.angLerp(h0, h1, 1) - h0);
    return { h0, h1, dur: s.dur || (.25 + d / Math.PI * .7), ez };
  },
  after(p, W){                                      // cam:NAME: the camera's yaw when the turn ends (cameras exist now)
    if (!p.cam) return;
    if (!W.cams[p.cam]) throw new Error(`to: cam:${p.cam}: no such camera (cameras: ${Object.keys(W.cams).join(', ')})`);
    p.h1 = W.cams[p.cam].at(W.step.start + p.dur).yaw * PM.film.DEG;
  },
  apply(p, u, pose){ const e = (p.ez || ease)(clamp(u / Math.max(p.dur, 1e-6)));
    pose.h = p.dh != null ? p.h0 + p.dh * e : PM.film.angLerp(p.h0, p.h1, e); },   // dh: the way round a standard chose (src/standards/turn_front.js)
});
