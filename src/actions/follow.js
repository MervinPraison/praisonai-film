/* follow: keep `distance` behind another actor along the way it went (a dog at heel), until it stops for good. */
PM.define('action', 'follow', {
  edit: { idiom: 'skip' },   // the automatic edit (src/edit.js, src/rules/action_seen.js): docs/gaps.md M11
  doc: 'follow another actor (target:) at a distance along its track until it stops (or for dur seconds)',
  params: { target: null, distance: null, dur: null },
  types: { target: 'actor', distance: 'number', dur: 'number' },
  needs: ['target'],
  // a follower whose first step this is, behind a target that enters, is off the set until it comes in on the target's track
  startsOff(r, W, steps){ const a = W.actors[r.who]; if (a && a.spec && a.spec.at != null) return false;   // placed by the film: it starts there
    const f = steps.find(s => s.who === r.target && s.def); return !!(f && f.def.startsOff === true); },
  plan(s, W){
    if (!W.actors[s.target]) throw new Error(`target: '${s.target}' is not in the cast (cast: ${Object.keys(W.actors).join(', ')})`);
    if (s.target === W.who) throw new Error('an actor cannot follow itself');
    const p = { target: s.target, dist: s.distance || (W.actor.H + W.actors[s.target].H) * .8, fixed: s.dur, dur: s.dur || 1e6,
             x0: W.pose.x, y0: W.pose.y, h0: W.pose.h, d0: W.pose.dist || 0, stride: W.actor.stride, v: W.actor.ch.speed || W.actor.H * .68 };
    const was = W._prior && W.step && W._prior[W.step.i];             // the second planning pass: where it went the first time
    if (was) Object.assign(p, { X: was.X, Y: was.Y, Hh: was.Hh, D: was.D, Wk: was.Wk, Of: was.Of, dt: was.dt, dur: was.dur });
    return p;
  },
  finish(p, W){                                        // now everyone is planned: sample the target's track once
    const mine = W.steps.filter(s => s.who === p.target && isFinite(s.dur)), t0 = W.start;
    const tEnd = p.fixed ? t0 + p.fixed : Math.max(t0 + .5, ...mine.map(s => s.end)) + .6, dt = .05, n = Math.ceil((tEnd - t0) / dt) + 1;
    // the way from where the follower stands to the target's track, round the props
    let tOn = t0; while (tOn < tEnd && W.pose(p.target, tOn).off) tOn += .05;    // a target off the set is waited for
    const arrive = W.actor.pose0.off && !W.steps.some(s => s.who === W.who && s.end <= t0 + 1e-6 && s.start < t0 - 1e-6);   // comes in behind the target
    // it joins the target's track where that track passes nearest to it (a dog by the bin runs to the path, not to the far
    // end where its owner came in), then keeps its distance along it
    let tJoin = tOn, best = Infinity;
    if (!arrive) for (let t = tOn; t <= tEnd; t += dt){ const q = W.pose(p.target, t); if (q.off) continue; const d = Math.hypot(q.x - p.x0, q.y - p.y0); if (d < best - 1e-6){ best = d; tJoin = t; } }
    const q0 = W.pose(p.target, arrive ? tOn : tJoin), lead = arrive ? [[q0.x, q0.y]] : PM.film.route(W, [p.x0, p.y0], [q0.x, q0.y], PM.film.walkRadius(W, W.who), PM.film.actorFeet(W, t0, W.who, p.target));
    const trail = [lead[0]], arc = [0], X = [], Y = [], Hh = [], D = [], Wk = [], Of = [];
    for (const q of lead.slice(1)){ const l = trail[trail.length - 1]; arc.push(arc[arc.length - 1] + Math.hypot(q[0] - l[0], q[1] - l[1])); trail.push(q); }
    const ef = PM.film.extent(W, W.who), et = PM.film.extent(W, p.target), gap = Math.max(p.dist * .6, Math.hypot(ef.L, ef.W) + Math.hypot(et.L, et.W) + 1);   // never into the target's body (corner to corner)
    let dist = Math.max(p.dist, gap);                                // trail at least a body's length behind, so it never has to be pushed
    if (arrive){ let tot = 0, l = null, still = 0;                   // how far the target walks in, up to its first stop
      for (let i = 0; i < n && still < 6; i++){ const q = W.pose(p.target, t0 + i*dt); if (q.off) continue; const d = l ? Math.hypot(q.x - l[0], q.y - l[1]) : 0; tot += d; still = tot > 0 && d < .02 ? still + 1 : 0; l = [q.x, q.y]; }
      dist = Math.min(dist, Math.max(1, tot * .6)); }                  // a short entrance: it still comes in behind (then keeps its gap)
    let s = arc[arc.length - 1], h = p.h0, lastF = 0; const leadLen = s;
    for (let i = 0; i < n; i++){
      const q = W.pose(p.target, t0 + i*dt), last = trail[trail.length - 1], step = Math.hypot(q.x - last[0], q.y - last[1]);
      if (q.off && t0 + i*dt < tOn){ X.push(arrive ? q0.x : p.x0); Y.push(arrive ? q0.y : p.y0); Hh.push(h); D.push(0); Wk.push(0); Of.push(arrive); continue; }   // waiting
      if (step > .05 && !q.off && t0 + i*dt >= tJoin - 1e-9){ trail.push([q.x, q.y]); s += step; arc.push(s); }   // the track from where it joins
      const onTrail = f => { let k = 1; while (k < arc.length - 1 && arc[k] < f) k++;
        const a0 = arc[k-1], a1 = arc[k] == null ? a0 : arc[k], m = a1 > a0 ? clamp((f - a0) / (a1 - a0)) : 0, A = trail[k-1], B = trail[k] || A;
        return [lerp(A[0], B[0], m), lerp(A[1], B[1], m)]; };
      let fa = Math.min(lastF + p.v * 1.4 * dt, Math.max(lastF, s - dist));  // never backwards, never faster than a run
      // where the track turns a corner, a point a body length behind along it can be closer than that in a straight line:
      // then it waits a moment rather than step into the target (no radial push, no swing round them)
      if (!q.off && fa > lastF && fa > leadLen && Math.hypot(...onTrail(fa).map((v, j) => v - [q.x, q.y][j])) < gap){   // (on the way to the track, the push below keeps it clear)
        let lo = lastF, hi = fa; for (let it = 0; it < 12; it++){ const mid = (lo + hi) / 2; if (Math.hypot(...onTrail(mid).map((v, j) => v - [q.x, q.y][j])) < gap) hi = mid; else lo = mid; }
        fa = lo; }
      const [x, y] = onTrail(fa);
      if (i && Math.hypot(x - X[i-1], y - Y[i-1]) > .02) h = PM.film.angLerp(h, Math.atan2(y - Y[i-1], x - X[i-1]), .35);
      if (arrive && s - dist <= 0 && fa <= 0) h = Math.atan2(q.y - y, q.x - x) || h;   // not in yet: face the way the target went
      X.push(x); Y.push(y); Hh.push(h); D.push(fa); Wk.push(i ? clamp((fa - lastF) / dt / p.v * 1.4) : 0); Of.push(arrive && s - dist <= 0 && fa <= 0); lastF = fa;
    }
    // never closer than gap to the target (it may turn back towards the follower): step back out of its way;
    // then distance, heading and the walk blend come from where the follower really went, so the feet stay locked
    // the target and everyone else on the set (a man on the bench the target walks round)
    const others = Object.keys(W.actors).filter(id => id !== W.who).map(id => [id, id === p.target ? gap : Math.hypot(ef.L, ef.W) + Math.hypot(PM.film.extent(W, id).L, PM.film.extent(W, id).W) + 1]);
    const keepOut = () => { for (let i = 0; i < X.length; i++){ if (Of[i]) continue;
      const near = others.map(([id, g]) => [W.pose(id, t0 + i*dt), g]).filter(([q]) => !q.off && (q.alt || 0) <= 6);
      for (let round = 0; round < 6; round++){ let moved = false;               // pushed by one, it must not land on another: repeat until clear of all
        for (const [q, g] of near){ const dx = X[i] - q.x, dy = Y[i] - q.y, d = Math.hypot(dx, dy);
          if (d < g - 1e-6){ const ux = d > 1e-6 ? dx / d : -Math.cos(q.h), uy = d > 1e-6 ? dy / d : -Math.sin(q.h); X[i] = q.x + ux * g; Y[i] = q.y + uy * g; moved = true; } }
        if (!moved) break; } } };
    keepOut();
    for (let i = 1; i < X.length - 1; i++) if (!Of[i - 1]){ X[i] = (X[i-1] + 2*X[i] + X[i+1]) / 4; Y[i] = (Y[i-1] + 2*Y[i] + Y[i+1]) / 4; }
    keepOut();   // again after smoothing: the smoothing must not pull the follower back into the target
    // never standing in a prop: where it stops (its core in a bench), it stops beside it instead, and walks there and away
    // smoothly (on the move it is on the target's own path, which already goes round the props)
    for (let i = 1; i < X.length; i++){ if (Of[i] || Math.hypot(X[i] - X[i-1], Y[i] - Y[i-1]) > .02) continue;
      let k = i; while (k + 1 < X.length && !Of[k + 1] && Math.hypot(X[k+1] - X[k], Y[k+1] - Y[k]) <= .02) k++;
      const q = PM.film.clearOfProps(W, W.who, X[i], Y[i], .5);
      if ((k - i) * dt >= 1 && Math.hypot(q[0] - X[i], q[1] - Y[i]) > .01){   // a real stop (a second or more), not a pause at a corner const n = 8, a0 = [X[i-1], Y[i-1]];
        for (let m = i; m <= k; m++){ X[m] = q[0]; Y[m] = q[1]; }
        for (let m = 1; m <= n; m++){ const j = i - n - 1 + m; if (j > 0 && !Of[j]){ const f = m / (n + 1); X[j] = lerp(X[j], q[0], f); Y[j] = lerp(Y[j], q[1], f); } }
        for (let m = 1; m <= n && k + m < X.length; m++){ const j = k + m, f = 1 - m / (n + 1); X[j] = lerp(X[j], q[0], f); Y[j] = lerp(Y[j], q[1], f); } }
      i = k; }
    keepOut();   // a stop moved beside a prop must still keep clear of everyone
    { const [bx0, by0, bx1, by1] = W.bounds;                       // stepping back never takes it off the board
      for (let i = 0; i < X.length; i++){ X[i] = clamp(X[i], bx0 + 1, bx1 - 1); Y[i] = clamp(Y[i], by0 + 1, by1 - 1); } }
    let hh = p.h0;
    for (let i = 0; i < X.length; i++){
      const step = i ? Math.hypot(X[i] - X[i-1], Y[i] - Y[i-1]) : 0;
      D[i] = i ? D[i-1] + step : 0;
      if (step > .02){ const a = Math.atan2(Y[i] - Y[i-1], X[i] - X[i-1]), q = W.pose(p.target, t0 + i*dt);
        const back = Math.cos(a - Math.atan2(q.y - Y[i], q.x - X[i])) < -.3;      // stepping back: keep facing the target
        hh = PM.film.angLerp(hh, back ? Math.atan2(q.y - Y[i], q.x - X[i]) : a, .35); }
      Hh[i] = hh; Wk[i] = i ? clamp(step / dt / p.v * 1.4) : 0;
    }
    for (let i = 1; i < Wk.length - 1; i++) Wk[i] = (Wk[i-1] + Wk[i] + Wk[i+1]) / 3;
    Object.assign(p, { X, Y, Hh, D, Wk, Of, dt, dur: tEnd - t0 });
  },
  apply(p, u, pose){
    if (!p.X) return;
    const i = Math.min(p.X.length - 1, Math.floor(u / p.dt)), j = Math.min(p.X.length - 1, i + 1), m = clamp(u / p.dt - i);
    if (p.Of && p.Of.some(Boolean)) pose.off = p.Of[i] && p.Of[j];
    pose.x = lerp(p.X[i], p.X[j], m); pose.y = lerp(p.Y[i], p.Y[j], m); pose.h = PM.film.angLerp(p.Hh[i], p.Hh[j], m);
    pose.dist = p.d0 + lerp(p.D[i], p.D[j], m); pose.phase = pose.dist / p.stride * 2 * Math.PI; pose.walk = lerp(p.Wk[i], p.Wk[j], m);
  },
});
