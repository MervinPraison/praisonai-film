/* standard speaker_facing (docs/gaps.md Z2b): a line is said into the audience half (the half of the set the master
   camera looks from, which the edit holds), toward the listener when the listener is in that half too, never into a
   sink or a wall. A speaker whose face, through the line, would point out of that half is turned to the nearest way
   inside it (within 50 degrees of the master's), and looks that way while speaking: the line is said to the front, the
   stage cheat (demo-worlds 5.06 s "Listen to that rain." was said into the sink: every camera that saw her face stood
   behind the counter). Seated, the body stays on the seat and only the head turns. */
PM.define('standard', 'speaker_facing', {
  doc: 'a line is said facing the audience half (toward the listener when they are in it too), never into a sink or wall',
  order: 30,
  OPEN: 80,          // the listener counts as in the audience half within this many degrees of the master's way
  TURN: 50,          // a speaker out of it is turned this far round from the master's way, at most (demo-worlds: 70 and 85-90 leave 2 least-bad shots, 40-50 one, 30 two; measured 22 Nov)
  applies: (b, W) => b.do === 'say' && !!W.actor && PM.film.HAS_FACE.includes(W.actor.ch.kind),
  settle(b, W, ctx){
    const A = ctx.audience, F = PM.film, D = F.DEG, me = this || PM.get('standard', 'speaker_facing'), p = b.plan, q = W.pose;
    const seated = (q.sit || 0) > .5;
    // where the face points through the line: at the listener (to:), else the body's way (or the way it already looks)
    let want = p.h1 != null ? p.h1 : q.h;
    if (p.to != null){ try { const pt = W.focus(p.to, W.start); want = Math.atan2(pt[1] - q.y, pt[0] - q.x); } catch (e) {} }
    else if (q.lookAt) want = Math.atan2(q.lookAt[1] - q.y, q.lookAt[0] - q.x);
    if (A.facing(want) >= Math.cos(me.OPEN * D)) return;           // the listener (or the way it faces) is in the audience half
    const h = A.into(want, me.TURN);
    if (!seated) p.h1 = h;
    const z = W.base + W.actor.H * .9;
    p.lookPt = [q.x + Math.cos(h) * W.actor.H * 3, q.y + Math.sin(h) * W.actor.H * 3, z];
    b.note('speaker_facing', `said to the front: ${Math.round(want / D)} -> ${Math.round(h / D)} degrees (master ${A.yaw})`);
  },
});
