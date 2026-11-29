/* wander: stroll between seeded spots in an area, pausing at each, until the film ends (a crowd member's step: bin/film
   writes one per member of a `crowd: {do: wander}`). A background step: the automatic edit never cuts to it and it
   does not make the film longer. Each leg is a real walk (routed round the props, feet locked to the ground). */
PM.define('action', 'wander', {
  doc: 'stroll between seeded spots in area: [x0, y0, x1, y1] with pauses, until the film ends (crowds; never the edit\'s subject)',
  params: { area: null, seed: 1, pause: [1, 3], speed: null, dur: null },
  types: { seed: 'number', speed: 'number', dur: 'number' },
  background: true,
  plan(s, W){
    const B = W.bounds, A = Array.isArray(s.area) && s.area.length === 4 ? s.area : [B[0] + 10, B[1] + 10, B[2] - 10, B[3] - 10];
    const r = CAST.rng((Number(s.seed) || 0) * 131 + 7), pz = [].concat(s.pause), legs = [];
    let pose = Object.assign({}, W.pose), t = 0;
    // nobody walks through anybody: a leg (and the pause after it) is kept only if this body stays clear of every other
    // actor as they are planned so far (others planned later give way to it); otherwise another spot is tried
    const rad = id => { const e = PM.film.extent(W, id); return Math.hypot(Math.max(e.F, e.B), e.W); }, me = rad(W.who);
    const others = Object.keys(W.actors).filter(id => id !== W.who).map(id => [id, me + rad(id) + 2]);
    // someone already closer than that when the leg starts (a crowd seeded at its gap, under two bodies' reach): the leg
    // may not bring them any closer, so the pair can walk apart instead of both standing still all film (gaps H14)
    const clear = (at, t0, t1) => { const F0 = W.at(W.start + t0), q0 = at(t0), lim = {};
      for (const [id, g] of others){ const o = F0.poses[id]; lim[id] = o && !o.off ? Math.min(g, Math.hypot(o.x - q0[0], o.y - q0[1]) - 1e-6) : g; }
      for (let u = t0; u <= t1 + 1e-9; u += .1){ const q = at(u), F = W.at(W.start + u);
        for (const [id] of others){ const o = F.poses[id]; if (!o || o.off) continue; if (Math.hypot(o.x - q[0], o.y - q[1]) < lim[id]) return false; } } return true; };
    const LOOK = 1.5;           // every leg and stay is checked LOOK s past its end, so the next turn can at least stand
    const leg = (to, pause) => { const V = Object.create(W); V.pose = pose; V.start = W.start + t;
      let p; try { p = PM.film.walkPlan({ to, speed: s.speed, avoid: true }, V, { noYield: true }); } catch (e) { return null; }
      const end = p.path.at(p.L);
      return clear(u => u < t + p.dur ? p.path.at(PM.film.trapezoid(u - t, p.L, p.v, p.ramp)) : end, t, t + p.dur + pause + LOOK) ? { p, pause, end } : null; };
    const inA = (x, y) => [Math.min(A[2], Math.max(A[0], x)), Math.min(A[3], Math.max(A[1], y))];
    for (let k = 0; k < 60 && t < 60; k++){
      let got = null;
      for (let c = 0; c < 10 && !got; c++){
        const to = [A[0] + r() * (A[2] - A[0]), A[1] + r() * (A[3] - A[1])], pause = pz[0] + r() * ((pz[1] == null ? pz[0] : pz[1]) - pz[0]);
        got = leg(to, pause);
      }
      const stay = () => [pose.x, pose.y];
      if (!got && clear(stay, t, t + 1.5 + LOOK)){ t += 1.5; continue; }    // nowhere clear to go: stay a moment and try again
      // hemmed in (someone will walk where it stands): step aside, a short hop in any direction, rather than stand in the way
      for (let c = 0; c < 24 && !got; c++){ const a = r() * 2 * Math.PI, d = 5 + r() * 15; got = leg(inA(pose.x + d * Math.cos(a), pose.y + d * Math.sin(a)), .3); }
      if (!got && clear(stay, t, t + 1.5)){ t += 1.5; continue; }    // (checked by the last turn's look-ahead) wait, then try again
      if (!got) break;                                   // nothing at all: it stands, and bin/film check reports the overlap
      legs.push({ t0: t, p: got.p });
      t += got.p.dur + got.pause;
      pose = Object.assign({}, pose, { x: got.end[0], y: got.end[1], h: got.p.L > .5 ? got.p.path.heading(got.p.L) : pose.h, dist: got.p.d0 + got.p.L });
    }
    return { legs, fixed: s.dur, dur: s.dur || 1e6 };
  },
  finish(p, W){                                    // now everyone else is planned: walk until the film's own last step ends
    if (p.fixed) return;
    const ends = W.steps.filter(s => !s.def.background && isFinite(s.dur) && s.dur < 1e5).map(s => s.end);
    p.dur = Math.max(.5, (ends.length ? Math.max(...ends) : W.start + 8) - W.start);
  },
  apply(p, u, pose){
    let leg = null; for (const l of p.legs) if (u >= l.t0) leg = l;
    if (!leg){ pose.walk = 0; return; }
    PM.film.walkApply(leg.p, Math.min(u - leg.t0, leg.p.dur), pose);
    if (u - leg.t0 >= leg.p.dur){ pose.walk = 0; pose.run = 0; }
  },
});
