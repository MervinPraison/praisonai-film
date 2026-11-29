/* Blends judged by the picture (camera lane, round 4): a blend is a camera of its own that no rule but the turn speed
   looked at (docs/gaps.md C6g). On its way from one framing to the next it can pass framings neither end has: in
   demo-cams' hand edit the blend from the glide into Mira's MCU drew Sam cut in half by the right edge (5.0 s) and Rex
   with his feet on the near planter's top (3.2 s). Every 0.25 s of the blend:
     - nobody held cut by the frame edge (PM.film.edgeCut) for 1 s or more on the blend's way (its first and last tenths
       are the cameras it leaves and lands on, the author's framing); crossing an edge faster is a push-in moving them out; a person may run
       off the bottom when it ends close or medium,
     - nobody's lowest foot drawn on the top edge of a nearer solid piece they are not standing in (from 0.06 of their
       drawn height above it to 0.15 below: they read as standing on it; the edit's feet rule, P59/P66) for 0.5 s,
   leaving out what the blend's cameras hide. applyBlends reports the first fault for a hand edit (src/cameras/_blend.js);
   a pin's blend inside the automatic edit is the edit's to choose (its turn rule), not judged here.

     PM.film.judgeBlend(W, cam, t0, t1) -> null | 'why'
     PM.film.feetOnNearer(W, c, t, hidden) -> null | [actor, prop]   (c: a camera's view at t) */
(function(){
  const film = PM.film;
  const hull = pts => { pts = pts.slice().sort((a, b) => a[0] - b[0] || a[1] - b[1]); const cr = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
    const lo = [], up = []; for (const p of pts){ while (lo.length > 1 && cr(lo[lo.length - 2], lo[lo.length - 1], p) <= 0) lo.pop(); lo.push(p); }
    for (const p of pts.slice().reverse()){ while (up.length > 1 && cr(up[up.length - 2], up[up.length - 1], p) <= 0) up.pop(); up.push(p); }
    return lo.slice(0, -1).concat(up.slice(0, -1)); };
  
  film.feetOnNearer = (W, c, t, hidden = []) => film.inView(c, (vb, B) => {
    const F = W.at(t), ctx = { base: W.base, view: { yaw: YAW, pitch: PITCH }, t }, V = B.V, depth = v => V[0] * v[0] + V[1] * v[1] + V[2] * v[2];
    const builds = [];
    for (const inst of Object.values(W.props)){ if (inst.cutaway || hidden.includes(inst.id)) continue; let b; try { b = film.placedBuild(W, F, inst, ctx); } catch (e) { continue; } if (b) builds.push([inst, b.parts || []]); }
    for (const id of Object.keys(W.actors)){ const q = W.pose(id, t); if (q.off || (q.fade != null && q.fade < .5) || (q.sit || 0) > .05 || (q.alt || 0) > 1) continue;
      let an; try { an = W.actors[id].ch.anchors(q, { base: W.base }); } catch (e) { continue; }
      const feet = Object.keys(an).filter(k => /^paw_|^foot_/.test(k)).map(k => an[k]); if (!feet.length) continue;
      const low = feet.map(v => P(...v)).sort((a, b) => b[1] - a[1])[0];
      if (!(low[0] > vb[0] && low[0] < vb[0] + vb[2] && low[1] > vb[1] && low[1] < vb[1] + vb[3])) continue;
      const me = depth([q.x, q.y, W.base]), h = Math.abs(P(...W.pos(id, t, 0))[1] - P(...W.pos(id, t, 1))[1]);
      for (const [inst, parts] of builds) for (const p of parts){ if (!p.box || p.flat || /steam\d*$/.test(p.id || '')) continue;
        for (const b of (p.pieces && p.pieces.length ? p.pieces : [p.box])){ if (b[1][2] - b[0][2] < 1.5) continue;
          if (q.x > b[0][0] && q.x < b[1][0] && q.y > b[0][1] && q.y < b[1][1]) continue;                  // really in it (or on it)
          if (depth([(b[0][0] + b[1][0]) / 2, (b[0][1] + b[1][1]) / 2, (b[0][2] + b[1][2]) / 2]) <= me) continue;   // behind them
          const pts = []; for (const x of [0, 1]) for (const y of [0, 1]) for (const z of [0, 1]) pts.push(P(b[x][0], b[y][1], b[z][2]));
          const hl = hull(pts); let top = 1e9;                                                             // the outline's top edge at the foot
          for (let i = 0; i < hl.length; i++){ const A = hl[i], C = hl[(i + 1) % hl.length]; if (A[0] === C[0] || (A[0] - low[0]) * (C[0] - low[0]) > 0) continue;
            top = Math.min(top, A[1] + (low[0] - A[0]) / (C[0] - A[0]) * (C[1] - A[1])); }
          if (top < 1e9 && low[1] - top > -.06 * h && low[1] - top < .15 * h) return [id, inst.id]; } } }
    return null; });

  film.judgeBlend = (W, cam, t0, t1) => {
    const tight = (cam.frames || [0])[0] > .05, people = Object.keys(W.actors).filter(id => film.HAS_FACE.includes(W.actors[id].ch.kind));
    const hides = typeof cam.hide === 'function' ? cam.hide : () => cam.hide || [];
    const run = {}; let lastFeet = null;                                                // how long each one has been cut, in a row; the feet fault a sample ago
    for (let t = t0 + .125; t < t1 - 1e-6; t += .25){ const c = cam.at(t);
      // the blend's way, not where it starts or lands: its first and last tenths are the cameras it blends from and to,
      // framed by the author (an MCU's shoulders run off its sides; the hand edit's own shots are not judged). Crossing an edge as the blend closes in is how a push-in looks; held cut for 1 s or
      // more is a fault (Sam half out of the frame from 4.5 s to the end, demo-cams round 2)
      const k = (t - t0) / (t1 - t0); if (k < .1 || k > .9) continue;              // the cameras it blends from and to are the author's
      const ec = film.edgeCut(W, c, t, { bottomOK: tight ? people : [], skip: cam.shoulder || [] });   // a push-in past one shoulder: that shoulder is meant to be cut
      for (const id of Object.keys(run)) if (!ec.includes(id)) delete run[id];
      for (const id of ec) run[id] = (run[id] || 0) + .25;
      const bad = ec.filter(id => run[id] >= 1);
      if (bad.length) return `cuts ${bad.join(', ')} by the frame edge from ${(t - run[bad[0]] + .25).toFixed(2)} s`;
      // feet on a nearer edge held for 0.5 s (two samples): a tangency the moving camera only grazes is gone before it reads
      const ft = film.feetOnNearer(W, c, t, hides(t)), key = ft && ft.join('|');
      if (ft && key === lastFeet) return `${ft[0]} looks as if standing on ${ft[1]} at ${(t - .25).toFixed(2)} s`;
      lastFeet = key; }
    return null; };
})();
