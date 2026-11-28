/* fly: take off, fly over everything to a place (to: tree1.top, bench.top, or the ground by a prop: pond.front) and land
   there. For kinds that fly (the bird: pose.fly flaps, pose.z is the height); others are lifted off their feet. */
PM.define('action', 'fly', {
  doc: 'fly to a place and land on it (to: tree1.top); cruise: how high above the higher end, speed:',
  params: { to: null, cruise: 18, speed: 45, dur: null },
  types: { to: 'place', cruise: 'number', speed: 'number', dur: 'number' },
  needs: ['to'],
  plan(s, W){
    const p0 = [W.pose.x, W.pose.y, W.pose.alt || 0], q = W.point(s.to, W.start), p1 = [q[0], q[1], Math.max(0, q[2] - W.base)];
    const L = Math.hypot(p1[0] - p0[0], p1[1] - p0[1]), hb = (W.actor && W.actor.ch && W.actor.ch.height) || 10, top = Math.max(Math.max(p0[2], p1[2]) + s.cruise, 2 * hb);   // mid-flight never under twice its own height: low over the pond it read as swimming (park 20 s, P55)
    const dur = s.dur || Math.max(1.2, L / s.speed + 1.0);
    return { p0, p1, top, dur, h0: W.pose.h, h1: L > .5 ? Math.atan2(p1[1] - p0[1], p1[0] - p0[0]) : W.pose.h };
  },
  apply(p, u, pose){
    const k = clamp(u / p.dur), m = ease(k), arc = Math.sin(Math.PI * k);
    pose.x = lerp(p.p0[0], p.p1[0], m); pose.y = lerp(p.p0[1], p.p1[1], m);
    pose.alt = lerp(p.p0[2], p.p1[2], m) + (p.top - Math.max(p.p0[2], p.p1[2])) * Math.min(1, arc * 1.6);   // up, over, down onto the place
    pose.fly = k < 1 ? clamp(Math.min(u / .25, (p.dur - u) / .25)) : 0;
    pose.h = PM.film.angLerp(p.h0, p.h1, ease(clamp(u / .4)));
    pose.walk = 0;
  },
});
