/* jump: a hop straight up (height: in units; default a third of the actor's height; dur: the time in the air).
   anticipate: a crouch first (seconds, or true: 0.25 s); squash: how far the body squashes on landing (0..1, or true:
   0.5); settle: how it comes back up after landing (an ease; spring wobbles through a stretch). With none of these the
   jump is the plain arc it always was. pose.squash: > 0 crouches (knees bend, hips drop), < 0 stretches. */
PM.define('action', 'jump', {
  edit: { shots: ['low', 'wide'], cut_on: true, seen: true },   // the automatic edit (src/edit.js, src/rules/action_seen.js): docs/gaps.md M11
  doc: 'jump on the spot (height:, dur: the time in the air); anticipate: a crouch first (seconds), squash: on landing (0..1), settle: an ease back up (spring wobbles)',
  params: { height: null, dur: .7, anticipate: null, squash: null, settle: null },
  types: { height: 'number', dur: 'number', anticipate: 'number|boolean', squash: 'number|boolean', settle: 'ease' },
  plan(s, W){
    // a four-legged animal leaps 0.6 of its height (its back about its own shoulder height up): at a third, a person's hop,
    // the dog's back rose 0.28 of his drawn height from the two-shot's camera and his tucked legs read as a crouch
    // (demo-cams round 2, 9.9 s; docs/gaps.md R4-2)
    const h = s.height || W.actor.H * (W.actor.ch && W.actor.ch.def && W.actor.ch.def.legs === 4 ? .6 : .33);
    if (s.anticipate == null && s.squash == null && s.settle == null) return { h, dur: s.dur };     // the plain arc
    const a = s.anticipate === true ? .25 : +(s.anticipate || 0), q = s.squash === true || s.squash == null ? .5 : +(s.squash || 0);
    if (!(a >= 0 && a <= 1.5)) throw new Error(`anticipate: seconds of crouch before the jump, 0-1.5 (got ${s.anticipate})`);
    if (!(q >= 0 && q <= 1)) throw new Error(`squash: 0..1 (got ${s.squash})`);
    const ez = PM.film.easeOf(s.settle != null ? s.settle : 'cubic-out'), sd = q > 0 ? (s.settle != null ? .6 : .3) : 0;
    return { h, air: s.dur, a, q, sd, ez, crouch: a > 0 ? .45 : 0, dur: a + s.dur + sd };
  },
  apply(p, u, pose){
    if (p.air == null){ const k = clamp(u / p.dur); pose.jump = 4 * p.h * k * (1 - k); return; }
    if (u < p.a){ pose.jump = 0; pose.squash = p.crouch * ease(u / p.a); return; }      // the crouch: knees bend, arms ready
    u -= p.a;
    if (u < p.air){ const k = u / p.air;                                                  // up and down: out of the crouch into a stretch
      pose.jump = 4 * p.h * k * (1 - k); pose.squash = p.crouch * (1 - ease(clamp(k / .2))) - .25 * Math.sin(Math.PI * k); return; }
    u -= p.air; pose.jump = 0;
    pose.squash = p.sd > 0 ? p.q * (1 - p.ez(clamp(u / p.sd))) : 0;                     // lands squashed, comes back up along settle
  },
});
