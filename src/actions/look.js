/* look: turn the head toward a place or an actor (the body keeps its heading); stays until the next look. */
PM.define('action', 'look', {
  edit: { shots: ['closeup', 'medium'] },   // the automatic edit (src/edit.js, src/rules/action_seen.js): docs/gaps.md M11
  doc: 'look at a place or an actor (at:); at: ahead looks straight on again; ease: the head turns there over dur (else at once)',
  params: { at: null, dur: .5, ease: null },
  types: { at: 'place', dur: 'number', ease: 'ease' },
  needs: ['at'],
  plan(s, W){ if (s.at !== 'ahead') W.point(s.at, W.start);
    return s.ease == null ? { ref: s.at, dur: s.dur } : { ref: s.at, dur: s.dur, ez: PM.film.easeOf(s.ease), from: W.pose.lookAt, who: W.who }; },
  apply(p, u, pose, F){
    const id = String(p.ref).split('.')[0];
    const to = p.ref === 'ahead' ? null : PM.film.livePoint(F, F.actors[id] && !String(p.ref).includes('.') ? id + '.head' : p.ref);
    if (!p.ez || u >= p.dur){ pose.lookAt = to; return; }
    // eased: the gaze moves from where it was (or straight ahead) to the place, along the ease
    const H = F.actors[p.who] ? F.actors[p.who].H : 30, ahead = [pose.x + Math.cos(pose.h) * 60, pose.y + Math.sin(pose.h) * 60, F.base + H * .9];
    const a = p.from || ahead, b = to || ahead, k = p.ez(u / Math.max(p.dur, 1e-6));
    pose.lookAt = [0, 1, 2].map(i => a[i] + (b[i] - a[i]) * k);
  },
});
