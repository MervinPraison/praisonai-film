/* standard gesture_open (lane r13-wd2, docs/gaps.md WD2): a person waving or pointing at a target behind the
   audience half (the half of the set the master camera looks from, which the edit holds) turns toward the target only
   as far as the held half allows (within TURN degrees of the master's way). Without this, waving at a target behind
   the held half leaves the actor facing backward for the gesture and every shot after it (park-day 30.5 s and 36.5 s:
   Leo waved to Pip at 137 degrees vs master 35, facing -0.21, and stayed with his back to the cameras). Seated actors
   and gestures toward a camera (cam:) are left as written. */
PM.define('standard', 'gesture_open', {
  doc: 'a wave or point toward a target behind the audience half turns only as far as the held half allows',
  order: 32,
  OPEN: 80,
  TURN: 70,
  applies: (b, W) => ['wave', 'point'].includes(b.do) && !!W.actor && PM.film.HAS_FACE.includes(W.actor.ch.kind)
    && (W.pose.sit || 0) <= .5,
  settle(b, W, ctx){
    const me = PM.get('standard', 'gesture_open'), A = ctx.audience, F = PM.film, D = F.DEG, p = b.plan;
    if (!p || !p.pre || !p.pre.plan || p.pre.plan.h1 == null) return;
    const want = p.pre.plan.h1;
    if (A.facing(want) >= Math.cos(me.OPEN * D)) return;
    const h = A.into(want, me.TURN);
    const lim = b.do === 'wave' ? 25 : 50;
    const d = Math.abs(F.angLerp(W.pose.h, h, 1) - W.pose.h);
    const pre = d > lim * D ? F.turnPart(W.pose.h, h) : null;
    p.pre = pre;
    p.dur = p.w + (pre ? pre.dur : 0);
    b.note('gesture_open', `gestures open to the front: ${Math.round(want / D)} -> ${Math.round(h / D)} degrees (master ${A.yaw})`);
  },
});
