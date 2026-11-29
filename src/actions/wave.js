/* wave: a friendly wave (turns toward `to:` first when given). */
PM.define('action', 'wave', {
  edit: { shots: ['medium', 'low'] },   // the automatic edit (src/edit.js, src/rules/action_seen.js): docs/gaps.md M11
  doc: 'wave (to: an actor, a place or cam:NAME to turn toward first); ease: how the arm comes up (spring: a springy wave)',
  params: { to: null, dur: 1.6, ease: null },
  types: { to: 'place|camera', dur: 'number', ease: 'ease' },
  plan(s, W){
    let pre = null;
    if (s.to != null && !String(s.to).startsWith('cam:')) pre = PM.film.faceFirst(W, W.focus(s.to, W.start), 25);
    return { pre, w: s.dur, dur: s.dur + (pre ? pre.dur : 0), ez: s.ease != null ? PM.film.easeOf(s.ease) : null };
  },
  apply(p, u, pose, F){
    if (p.listen && PM.has('standard', 'listener_open')) PM.get('standard', 'listener_open').look(F, p.listen, p.dur);   // the recipient looks toward the front (src/standards/listener_open.js)
    if (p.pre){ PM.get('action', 'turn').apply(p.pre.plan, Math.min(u, p.pre.dur), pose, F); u -= p.pre.dur; if (u < 0) return; }
    pose.wave = p.ez ? p.ez(clamp(u / .5)) * ease(clamp((p.w - u) / .4)) : PM.film.env(u, p.w, .4, .4);   // eased: the arm comes up along the ease (a spring overshoots), goes down smoothly
    // which hand: once every step has placed everybody at this moment (F.after), the one away from a person close on the
    // waving side (demo-cams 13.5 s: Mira's left hand went up over Sam's face beside her; docs/gaps.md P65)
    if (pose && F){ if (!Object.prototype.hasOwnProperty.call(F, 'after')) F.after = []; F.after.push(() => { pose.waveHand = PM.film.waveHand(F, pose); }); }
  },
});
