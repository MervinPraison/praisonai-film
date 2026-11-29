/* praisonai-motion stage (docs/architecture.md §2-3): compile a film spec (the JSON bin/film makes from a film YAML)
   into a mountFilm config.

     PM.compile(spec) -> {cfg, world, problems, explain}   plans the action, builds cameras and edits; never throws
     PM.boot(spec)    -> mounts the film (window.__seek), or records the problems (window.__PROBLEMS, <html data-errors>)

   The world W that actions and cameras read:
     W.base, W.bounds, W.center, W.radius, W.duration            the set
     W.props[id]  set instances (§2.7)       W.actors[id] = {id, ch, H, stride, pose0}
     W.point(ref, t)    'box.front' | 'box' | 'mira' | 'mira.head' | [x, y] | [x, y, z]   ->  [x, y, z]
     W.pose(id, t)      an actor's pose at t      W.state(id, t)   a prop's state at t
     W.pos(id, t, k)    [x, y, z] at k (0 feet .. 1 top of head) of the actor's height
     W.smooth(f, t, w)  mean of f over [t - w, t + w] (9 samples, so a camera glides; deterministic)
     W.smoothHeading(id, t, w), W.vel(id, t)
   Time is folded, never simulated: the world at t = the cast's starting poses, then every step that has started applies
   itself at u = min(t - start, dur), in start order. So a door left open stays open and any frame is a pure function of t.
   An action's apply(plan, u, pose, F) gets F = the world at one time: F.t, F.poses[id], F.states[id], F.place[id], F.items. */

(function(){
  const DEG = Math.PI / 180;
  const POSE0 = { x: 0, y: 0, h: 0, phase: 0, walk: 0, run: 0, sit: 0, seatZ: 0, reach: 0, target: null, hold: 0, held: null,
    give: 0, giveTo: null, wave: 0, point: 0, pointAt: null, talk: 0, nod: 0, lookAt: null, jump: 0, fly: 0, alt: 0, dist: 0, off: false, fade: 1 };
  const STEP_KEYS = ['who', 'do', 'id', 'at', 'after', 'with', 'delay', 'dur', 'note'];
  const SIDES = { right: [1, -1], left: [-1, 1], front: [1, 1], back: [-1, -1] };   // as seen from the default view (yaw 45)
  const isPt = v => Array.isArray(v) && v.length >= 2 && v.every(n => typeof n === 'number');
  const clone = o => Object.assign({}, o);
  const ang2 = (a, b) => Math.atan2(b[1] - a[1], b[0] - a[0]);

  /* ---------- helpers shared by the action and camera plugins ---------- */
  const film = PM.film = {
    DEG, SIDES, isPt,
    ease, clamp, seg, lerp, angLerp,
    easeOf: spec => PM.easeOf(spec),           // src/ease.js: linear, smooth, cubic, back, spring, cubic-bezier(...), ...
    // 0 -> 1 -> 0 over dur with ramps rin / rout (seconds)
    env: (u, dur, rin = .35, rout = .35) => ease(clamp(Math.min(u / Math.max(rin, 1e-6), (dur - u) / Math.max(rout, 1e-6)))),
    // distance covered at time u along a length L walked at speed v, accelerating / slowing over `ramp` seconds
    trapezoid(u, L, v, ramp){ const T = L / v + ramp; u = clamp(u, 0, T); if (ramp <= 0) return Math.min(L, v*u);
      if (u < ramp) return v*u*u / (2*ramp); if (u > T - ramp) return L - v*(T - u)*(T - u) / (2*ramp); return v*(u - ramp/2); },
    // run sub-plans one after another: parts = [{def, plan, dur}] (def may be a name); apply each with its own u
    chain(parts){ let t0 = 0; const ps = parts.filter(Boolean).map(p => { const q = Object.assign({}, p, { t0, def: typeof p.def === 'string' ? PM.get('action', p.def) : p.def }); t0 += p.dur; return q; });
      return { parts: ps, dur: t0 }; },
    applyChain(ch, u, pose, F){ for (const p of ch.parts){ if (u < p.t0) break; p.def.apply(p.plan, Math.min(u - p.t0, p.dur), pose, F); } },
    // a turn from heading h0 to face point / angle, as a chain part (null when already facing within 12 degrees)
    turnPart(h0, h1, dur){ const d = Math.abs(angLerp(h0, h1, 1) - h0); if (d < 12*DEG) return null;
      return { def: 'turn', plan: { h0, h1, dur: dur || (.25 + d / Math.PI * .7) }, dur: dur || (.25 + d / Math.PI * .7) }; },
    headingTo: (pose, p) => ang2([pose.x, pose.y], p),
    // `box.letter` -> {prop, key}; the key must be one of the prop's state keys
    stateRef(W, ref, what = 'what'){
      const [id, key] = String(ref || '').split('.');
      const inst = W.props[id];
      if (!inst) throw new Error(`${what}: '${ref}' names no prop (props: ${Object.keys(W.props).join(', ') || 'none'})`);
      const keys = Object.keys(inst.state || {});
      if (!key || !(key in (inst.state || {}))) throw new Error(`${what}: '${ref}': ${id} (${inst.type}) has no state '${key || ''}' (it has: ${keys.join(', ') || 'no state'})`);
      return { prop: id, key, inst };
    },
    // how a taken thing is drawn in a hand: the prop's own item(key, c, h) drawing, else a prop type of that name, else a parcel
    drawer(W, inst, key){
      const def = PM.has('prop', inst.type) ? PM.get('prop', inst.type) : {};
      if (def.item) return (c, h) => def.item(key, c, h, inst);
      if (PM.has('prop', key)){ const d = PM.get('prop', key); if (d.item) return (c, h) => d.item(key, c, h); }
      return (c, h) => parcel(c, h);
    },
  };
  film.carry = (W, inst) => {
    const fn = (c, h) => { if (!inst.def || !inst.params) return parcel(c, h);
      const r = inst.def.build(Object.assign({}, inst.params, { at: [c[0], c[1]], z: c[2] - W.base - ((inst.size && inst.size[2]) || 4) * .4 }), Object.assign({}, inst.state0), { base: W.base, view: { yaw: YAW, pitch: PITCH }, t: 0 }) || {};
      return (r.parts || []).filter(Boolean).map(p => p.svg).join(''); };
    fn.prop = inst.id; return fn; };
  function parcel(c, h){ const f2 = [Math.cos(h), Math.sin(h), 0], u = [-Math.sin(h), Math.cos(h), 0];
    const q = [add3(c, mul3(u, -2.6), [0,0,-1.8]), add3(c, mul3(u, 2.6), [0,0,-1.8]), add3(c, mul3(u, 2.6), [0,0,1.8]), add3(c, mul3(u, -2.6), [0,0,1.8])];
    return shape(q, '#f3e3c4', .9) + line([q[0], q[2]], .5) + line([q[1], q[3]], .5) + (vis(f2) ? '' : ''); }

  /* ---------- walking round props: a visibility graph over each prop's footprint, grown by the walker's radius ---------- */
  function footprints(W, trunkOnly = false){
    const PR = PM.prof && PM.prof(); if (PR) PM.profTick(PR, 'plan: footprints', performance.now());   // how often (tests/test_boot.py)
    const out = [];
    for (const inst of Object.values(W.props)){
      let b; try { b = inst.build(inst.state0, ctxOf(W, 0)); } catch (e) { continue; }
      for (const p of b.parts || []){ if (!p.box || (p.flat && !p.blocks)) continue;
        const boxes = trunkOnly && inst.def && inst.def.canopy && p.pieces && p.pieces.length ? p.pieces : [p.box];   // a tree's canopy hangs above head height: standing under it checks only ground-level trunk pieces (SDK)
        for (const box of boxes){ const [[x0, y0, z0], [x1, y1, z1]] = box;
          if (!p.blocks && (inst.walkable || z1 - z0 < 1.5 || z0 > W.base + 20)) continue;    // flat things, roofs, canopies and awnings do not block feet (a pond does)
          out.push({ id: inst.id, part: p.id, r: [x0, y0, x1, y1], flat: !!p.flat }); } }
    }
    return out;
  }
  // the props' footprints, worked out once per world: planAction hands each step a view of the world (Object.create(W)),
  // and a footprint stored on that view was worked out again for the next step (demo-chars: 1.5 of 1.8 s of planning;
  // boot3, docs/gaps.md P-B4). A view given its own footprints (route's retry) keeps them.
  const feetOf = W => { if (W._feet) return W._feet; let R = W;
    while (!Object.prototype.hasOwnProperty.call(R, '_memo') && Object.getPrototypeOf(R)) R = Object.getPrototypeOf(R);
    return R._feet || (R._feet = footprints(R)); };
  const inside = (p, r, e = 0) => p[0] > r[0] - e && p[0] < r[2] + e && p[1] > r[1] - e && p[1] < r[3] + e;
  function segHits(a, b, r){            // does segment a-b pass through the open rectangle r (Liang-Barsky)?
    let t0 = 0, t1 = 1; const dx = b[0] - a[0], dy = b[1] - a[1], e = 1e-3;
    for (const [p, q] of [[-dx, a[0] - (r[0] + e)], [dx, (r[2] - e) - a[0]], [-dy, a[1] - (r[1] + e)], [dy, (r[3] - e) - a[1]]]){
      if (Math.abs(p) < 1e-12){ if (q < 0) return false; continue; }
      const t = q / p; if (p < 0){ if (t > t1) return false; if (t > t0) t0 = t; } else { if (t < t0) return false; if (t < t1) t1 = t; } }
    return t1 - t0 > 1e-6;
  }
  function exitPoint(p, r, others = []){   // the nearest point just outside r that is not inside another prop
    const c = [[r[0] - .6, p[1]], [r[2] + .6, p[1]], [p[0], r[1] - .6], [p[0], r[3] + .6]].sort((a, b) => Math.hypot(a[0] - p[0], a[1] - p[1]) - Math.hypot(b[0] - p[0], b[1] - p[1]));
    return c.find(q => !others.some(o => o !== r && inside(q, o, .5))) || c[0];
  }
  film.route = function(W, a, b, radius, extra = []){
    a = a.slice(0, 2); b = b.slice(0, 2);
    const head = [a], tail = [b], feet = [...(feetOf(W)), ...extra];
    const raws = feet.map(f => f.r);
    const people = new Set(extra);
    for (const f of feet){ if (inside(a, f.r)) { a = exitPoint(a, f.r, raws); head.push(a); }
      if (inside(b, f.r)) { b = exitPoint(b, f.r, raws); tail.splice(0, tail.length, b); } }   // standing in a prop: step out; a goal in a prop or on someone: stop short of it
    // each footprint grows by the walker's radius, but never over the start or the goal: a tight gap stays reachable
    const gapTo = (p, r) => Math.max(r[0] - p[0], 0, p[0] - r[2], r[1] - p[1], p[1] - r[3]);   // square distance: a rect grown by less than this never covers p
    // a person keeps the walker's full width: starting right beside them (just handed them a letter), it first steps away
    for (const f of extra){ const R = [f.r[0] - radius, f.r[1] - radius, f.r[2] + radius, f.r[3] + radius];
      if (inside(a, R)){ a = exitPoint(a, R, raws); head.push(a); } }
    const rects = feet.map(f => { const g = people.has(f) ? radius : Math.max(0, Math.min(radius, gapTo(a, f.r) - .3, gapTo(b, f.r) - .3));
      return { id: f.id, raw: f.r, r: [f.r[0] - g, f.r[1] - g, f.r[2] + g, f.r[3] + g] }; });
    let live = rects.filter(f => !inside(a, f.r) && !inside(b, f.r));
    const clear = (p, q) => live.every(f => !segHits(p, q, f.r));
    const [bx0, by0, bx1, by1] = W.bounds || [-1e9, -1e9, 1e9, 1e9], onSet = c => c[0] > bx0 + 1 && c[0] < bx1 - 1 && c[1] > by0 + 1 && c[1] < by1 - 1;   // never round a prop by walking off the set
    const touching = f => gapTo(a, f.raw) < 1 || gapTo(b, f.raw) < 1;     // what you step off or onto (a doorstep, a door leaf): the prop itself, not its grown box (a wall 6 away is not a doorstep)
    if (clear(a, b)) return [...head, ...tail];
    const nodes = [a, b];
    for (const f of live){ const [x0, y0, x1, y1] = f.r, g = .4;
      for (const c of [[x0 - g, y0 - g], [x1 + g, y0 - g], [x1 + g, y1 + g], [x0 - g, y1 + g]]) if (!live.some(o => inside(c, o.r))) nodes.push(c); }
    const n = nodes.length, dist = Array(n).fill(Infinity), prev = Array(n).fill(-1), done = Array(n).fill(false); dist[0] = 0;
    for (let k = 0; k < n; k++){
      let i = -1; for (let j = 0; j < n; j++) if (!done[j] && (i < 0 || dist[j] < dist[i])) i = j;
      if (i < 0 || dist[i] === Infinity) break; done[i] = true; if (i === 1) break;
      for (let j = 0; j < n; j++) if (!done[j] && clear(nodes[i], nodes[j])){ const d = dist[i] + Math.hypot(nodes[j][0] - nodes[i][0], nodes[j][1] - nodes[i][1]) * (j < 2 || onSet(nodes[j]) ? 1 : 6);   // round a prop on the set if at all possible
        if (d < dist[j]){ dist[j] = d; prev[j] = i; } }
    }
    if (prev[1] < 0 && !W._retry && live.some(touching)){        // once more, past what you step off or onto
      const skip = new Set(rects.filter(touching).map(f => f.r.join()));
      return film.route(Object.assign(Object.create(W), { _retry: true, _feet: feet.filter((f, i) => !skip.has(rects[i].r.join())) }), head[0], tail[tail.length - 1], radius, []); }
    if (prev[1] < 0){ const by = rects.filter(f => segHits(a, b, f.r)).map(f => f.id);
      throw new Error(`no clear way from [${a.map(v => v.toFixed(0))}] to [${b.map(v => v.toFixed(0))}] round the props (in the way: ${[...new Set(by)].join(', ')})`); }
    const path = []; for (let i = 1; i >= 0; i = prev[i]){ path.unshift(nodes[i]); if (i === 0) break; }
    return [...head, ...path.slice(1, -1), ...tail];
  };

  /* ---------- walking: plan a path (round props), then place the feet by distance so they never slide ---------- */
  film.walkPlan = function(s, W, opts = {}){
    const a = W.actor, pose = W.pose, run = !!opts.run;
    let pts = [opts.from || [pose.x, pose.y]];
    if (s.along != null){                      // along a path prop (stepping stones, a pavement line): its own points, nearest end first
      const inst = W.props[s.along], q = inst && ((inst.params || inst.p || {}).points);
      if (!inst) throw new Error(`along: '${s.along}' names no prop (props: ${Object.keys(W.props).join(', ')})`);
      if (!Array.isArray(q) || q.length < 2) throw new Error(`along: ${s.along} (${inst.type}) is not a path: it has no points`);
      let way = q.map(v => v.slice(0, 2)); const d = (a) => Math.hypot(a[0] - pts[0][0], a[1] - pts[0][1]);
      if (d(way[way.length - 1]) < d(way[0])) way = way.reverse();
      pts.push(...way);
      if (s.to != null && s.replace_end) pts.pop();   // a standard moved the stop: it replaces the path's last point (src/standards/approach_to_open.js)
    }
    for (const v of [].concat(s.via || [])) pts.push(W.point(v, W.start).slice(0, 2));
    let end = opts.to || (s.to != null ? W.point(s.to, W.start).slice(0, 2) : (s.along != null ? pts.pop() : null));
    if (!end) throw new Error('give to: (a place like bench.front, or an actor)');
    const toActor = typeof s.to === 'string' && W.actors[s.to.split('.')[0]] && !s.to.includes('.');
    let gapTo = 0, them = null;
    if (toActor){ const o = W.actors[s.to], last = pts[pts.length - 1], d = Math.hypot(end[0] - last[0], end[1] - last[1]), ea = film.extent(W, a.id), eo = film.extent(W, o.id);
      gapTo = Math.max((a.H + o.H) * .22, Math.hypot(Math.max(ea.F, ea.B), ea.W) + Math.hypot(Math.max(eo.F, eo.B), eo.W) + 1); them = end.slice(0, 2);   // stops clear of both oriented footprints at any turn (R15i)
      const qo = W.at(W.start).poses[o.id];
      if (qo && !qo.off && (qo.sit || 0) > .5) end = [end[0] + Math.cos(qo.h) * gapTo, end[1] + Math.sin(qo.h) * gapTo];   // someone sitting is met in front, where they can see you (not across the back of the bench)
      else if (d > gapTo) end = [end[0] - (end[0] - last[0]) / d * gapTo, end[1] - (end[1] - last[1]) / d * gapTo]; else end = last; }
    if (!opts.inside && s.avoid !== false && !opts.noAvoid){ end = film.clearOfProps(W, W.who, end[0], end[1]);   // the whole body ends clear of every prop, on the set
      if (them){ const dx = end[0] - them[0], dy = end[1] - them[1], d = Math.hypot(dx, dy);                     // ... and still a body away from the one it walked to
        if (d < gapTo && d > 1e-6) end = [them[0] + dx / d * gapTo, them[1] + dy / d * gapTo]; } }
    pts.push(end);
    const kerbs = opts.noCross ? [] : film.crossings(W, pts); pts = kerbs.pts || pts;   // a way over a road goes over its zebra (S32)
    if (s.avoid !== false && !opts.noAvoid){ const r = film.walkRadius(W, W.who); let out = [pts[0]];
      const others = film.actorFeet(W, W.start, W.who, toActor ? s.to : null);   // the other actors, where they stand when this walk starts
      const pad = +s.pass_gap || 0;   // the gap a staging standard keeps from each of them (src/standards/passing_gap.js, Z2e)
      // only the people passed: someone the walk starts or ends beside (met, not passed: within the gap of the start or end) keeps the radius alone
      const near = (f, q) => q[0] > f.r[0] - pad - r && q[0] < f.r[2] + pad + r && q[1] > f.r[1] - pad - r && q[1] < f.r[3] + pad + r;
      const grow = o => o.map(f => near(f, pts[0]) || near(f, pts[pts.length - 1]) ? f : Object.assign({}, f, { r: [f.r[0] - pad, f.r[1] - pad, f.r[2] + pad, f.r[3] + pad] }));
      const leg = (a, b) => { if (pad > 0) try { return film.route(W, a, b, r, grow(others)); } catch (e) {}   // too tight with the gap: as close as the body allows
        return film.route(W, a, b, r, others); };
      for (let i = 1; i < pts.length; i++) out = out.concat(leg(out[out.length - 1], pts[i]).slice(1));
      pts = out; }
    pts = pts.filter((q, i) => i === 0 || Math.hypot(q[0] - pts[i-1][0], q[1] - pts[i-1][1]) > .01);
    if (pts.length < 2) pts.push(pts[0].slice());
    const path = makePath(pts), L = path.len;
    let v = s.speed || (a.ch.speed || a.H * .68) * (run ? 2.1 : 1);
    const ramp0 = run ? .45 : .35;
    if (s.dur) v = Math.max(1, L / Math.max(.2, s.dur - ramp0));
    const ramp = L > 0.01 ? Math.min(ramp0, L / v) : 0;
    const face = s.face != null ? W.point(s.face, W.start) : null;
    const hEnd = face ? ang2(end, W.focus(s.face, W.start)) : (toActor ? ang2(end, W.point(s.to, W.start)) : null);
    const stride = run && a.ch.strideOf ? a.ch.strideOf(Object.assign({}, pose, { run: 1, walk: 1 })) : a.stride;
    const move = L > .01 ? L / v + ramp : 0;
    // give way: someone already on the move (planned before this walk) crossing its path makes it wait, up to 8 s
    let wait = 0;
    if (move > 0 && !opts.noYield && s.avoid !== false && W.who && W.actors){ const me = film.extent(W, W.who), rMe = Math.hypot(me.L, me.W) * .8;
      const others = Object.keys(W.actors).filter(id => id !== W.who && id !== s.to).map(id => [id, rMe + Math.hypot(film.extent(W, id).L, film.extent(W, id).W) * .8]);
      const hits = w => { for (let u = 0; u <= move + .3; u += .1){ const q0 = path.at(film.trapezoid(Math.min(u, move), L, v, ramp));
          for (const [id, g] of others){ const q = W.at(W.start + w + u).poses[id]; if (!q || q.off || (q.alt || 0) > 6) continue;
            if (Math.hypot(q.x - q0[0], q.y - q0[1]) < g) return true; } } return false; };
      if (hits(0)){ const w = [.5, 1, 1.5, 2, 2.5, 3, 4, 5, 6, 8].find(w => !hits(w)); if (w != null) wait = w; } }
    // on a zebra only while its light is green: wait at the near kerb for green (the walk holds there, then goes on)
    let hold = 0, dK = 0, tK = 0;
    if (move > 0 && kerbs.near && kerbs.near.length){ const lights = Object.keys(W.props).filter(id => W.props[id].type === 'traffic_light');
      // the light's signal from the film's `set` actions (their at:, or their start once planned), not from W.at: while
      // planning, a set later in the film is not folded yet
      const num = g => typeof g === 'string' ? ({ red: 0, amber: 1, green: 2 })[g] : (g || 0);
      const done = new Map((W.allSteps || W.steps).filter(x => x.start != null && isFinite(x.start)).map(x => [x.r, x.start]));
      const sets = l => ((W.spec && W.spec.action) || []).filter(r => r && r.do === 'set' && r.what === l + '.signal').map(r => ({ t: typeof r.at === 'number' ? r.at : done.has(r) ? done.get(r) : null, d: r.dur || 0, to: num(r.to) }))
        .filter(x => typeof x.t === 'number').sort((a, b) => a.t - b.t);
      const sig = (l, T) => { let v = num(((W.props[l] || {}).state0 || {}).signal); for (const x of sets(l)){ if (T >= x.t + x.d) v = x.to; else if (T > x.t) v = v + (x.to - v) * (T - x.t) / (x.d || 1); } return v; };
      const green = T => lights.every(l => sig(l, T) >= 1.5);
      let acc = 0, dmin = 6; for (let i = 1; i < pts.length; i++){ acc += Math.hypot(pts[i][0] - pts[i-1][0], pts[i][1] - pts[i-1][1]);   // the route may nudge the kerb point
        const dk = Math.hypot(pts[i][0] - kerbs.near[0][0], pts[i][1] - kerbs.near[0][1]); if (dk < dmin){ dmin = dk; dK = acc; } }
      const span = kerbs.span[0] / v + .3;
      if (lights.length && dK > 0){ let lo = 0, hi = move; for (let k = 0; k < 40; k++){ const m = (lo + hi) / 2; if (film.trapezoid(m, L, v, ramp) < dK) lo = m; else hi = m; }
        tK = hi; const T0 = W.start + wait + tK, ok = T => { for (let u = 0; u <= span; u += .1) if (!green(T + u)) return false; return true; };
        for (let h = 0; h <= 20; h += .1) if (ok(T0 + h)){ hold = Math.round(h * 10) / 10; break; } } }
    return { path, L, v, ramp, wait, hold, dK, tK, dur: move ? move + wait + hold : 0, d0: pose.dist || 0, stride, h0: pose.h, hEnd, run };
  };
  // a walk whose way crosses a road from one pavement to the other goes over the nearest zebra crossing on that road: its
  // near kerb, then its far one (demo-street round 1: sent to the far side, Ada crossed beside the bars). -> {pts, near:
  // [the near kerb of each crossing used], span: [its length]}; a leg already on the bars is left as it is. docs/gaps.md S32
  film.crossings = function(W, pts){
    const roads = Object.values(W.props).filter(p => p.type === 'road'), zebras = Object.values(W.props).filter(p => p.type === 'zebra_crossing');
    const out = { pts: null, near: [], span: [] }; if (!roads.length || !zebras.length) return out;
    const res = [pts[0]];
    for (let i = 1; i < pts.length; i++){ const a = res[res.length - 1], b = pts[i];
      for (const rd of roads){ const s0 = W.point(rd.id + '.start', 0), s1 = W.point(rd.id + '.end', 0), Lr = Math.hypot(s1[0] - s0[0], s1[1] - s0[1]) || 1;
        const u = [(s1[0] - s0[0]) / Lr, (s1[1] - s0[1]) / Lr], hw = ((rd.params || rd.p || {}).width || 64) / 2;
        const vOf = q => -(q[0] - s0[0]) * u[1] + (q[1] - s0[1]) * u[0], uOf = q => (q[0] - s0[0]) * u[0] + (q[1] - s0[1]) * u[1];
        const va = vOf(a), vb = vOf(b); if (!(va * vb < 0 && Math.max(Math.abs(va), Math.abs(vb)) > hw)) continue;   // stays on one side
        const k = va / (va - vb), ux = uOf(a) + k * (uOf(b) - uOf(a));
        const zs = zebras.map(z => { const c = W.point(z.id + '.centre', 0); return { z, c, du: Math.abs(uOf(c) - ux), half: ((z.params || z.p || {}).width || 26) / 2 }; })
          .filter(q => Math.abs(vOf(q.c)) < hw).sort((x, y) => x.du - y.du);
        if (!zs.length) continue;
        const { z } = zs[0], m = W.point(z.id + '.start', 0).slice(0, 2), n = W.point(z.id + '.end', 0).slice(0, 2);
        const [k0, k1] = Math.sign(vOf(m)) === Math.sign(va) ? [m, n] : [n, m];
        out.near.push(k0); out.span.push(Math.hypot(k1[0] - k0[0], k1[1] - k0[1]));
        if (zs[0].du <= zs[0].half && Math.hypot(a[0] - k0[0], a[1] - k0[1]) < 6) break;   // already on the bars, from its kerb
        res.push(k0, k1); break; }
      res.push(b); }
    out.pts = res; return out; };
  film.walkApply = function(p, u, pose){
    if (p.wait){ const w = p.wait; if (u < w){ pose.walk = 0; pose.run = 0; return; } u -= w; p = Object.assign({}, p, { wait: 0, dur: p.dur - w }); }   // giving way
    if (p.hold && u > p.tK){ if (u < p.tK + p.hold){ const [x, y] = p.path.at(p.dK); pose.x = x; pose.y = y; pose.dist = p.d0 + p.dK;   // at the kerb, waiting for green
        pose.phase = pose.dist / p.stride * 2 * Math.PI; pose.walk = 0; pose.run = 0; pose.h = p.path.heading(Math.min(p.L, p.dK + .5)); return; }
      u -= p.hold; p = Object.assign({}, p, { hold: 0, dur: p.dur - p.hold }); }
    if (!(p.L > .01)){ pose.walk = 0; pose.run = 0; if (p.hEnd != null) pose.h = angLerp(p.h0, p.hEnd, ease(clamp(u / .4))); return; }   // already there
    const d = film.trapezoid(u, p.L, p.v, p.ramp), [x, y] = p.path.at(d);
    pose.x = x; pose.y = y; pose.dist = p.d0 + d; pose.phase = pose.dist / p.stride * 2 * Math.PI;
    const T = p.dur, k = p.ramp > 0 ? clamp(Math.min(u / p.ramp, (T - u) / p.ramp)) : (u < T ? 1 : 0);
    pose.walk = p.L > .01 ? k : 0; pose.run = p.run ? pose.walk : 0;
    let h = p.L > .5 ? p.path.heading(d) : p.h0;
    h = angLerp(p.h0, h, ease(seg(u, 0, Math.min(.4, T / 2 + 1e-6))));
    if (p.hEnd != null) h = angLerp(h, p.hEnd, ease(seg(u, T - .7, T)));   // reached by the walk's end: a step's u stops at its dur, so a turn ending .25 s after it stopped about 80% round (std1, Z2a)
    pose.h = h;
  };
  // a place resolved inside a fold (from the poses and states folded so far: never asks for the world at t again)
  film.livePoint = function(F, ref){
    if (isPt(ref)) return ref.length === 2 ? [ref[0], ref[1], F.base] : ref;
    const [id, key] = String(ref).split('.');
    if (F.actors[id]){ const p = F.poses[id], a = F.actors[id]; if (!key) return [p.x, p.y, F.base];
      const an = a.ch.anchors(p, { base: F.base }) || {}; return an[key] || [p.x, p.y, F.base + a.H * .9]; }
    if (F.props[id]){ const an = F.props[id].anchors(F.states[id]) || {}; return key ? (an[key] || an.front) : (an.front || [F.props[id].at[0], F.props[id].at[1], F.base]); }
    return [0, 0, F.base];
  };
  // the hand a wave goes up with: the left, unless a person stands close on the left (within 1.2 of the waver's height,
  // more to the side than ahead) and nobody as close on the right: then the right (demo-cams 12.4-14.5 s: the left hand
  // was drawn at Sam's face from every medium round them). docs/gaps.md P65
  film.waveHand = (F, pose) => { const id = Object.keys(F.poses).find(k => F.poses[k] === pose), a = id && F.actors[id]; if (!a) return 'l';
    const L = [-Math.sin(pose.h), Math.cos(pose.h)], side = { l: 1e9, r: 1e9 };
    for (const [k, o] of Object.entries(F.poses)){ if (k === id || o.off || !film.HAS_FACE.includes(F.actors[k].ch.kind)) continue;
      const d = [o.x - pose.x, o.y - pose.y], n = Math.hypot(d[0], d[1]), x = d[0] * L[0] + d[1] * L[1]; if (n > 1.2 * a.H || Math.abs(x) < .3 * n) continue;
      side[x > 0 ? 'l' : 'r'] = Math.min(side[x > 0 ? 'l' : 'r'], n); }
    return side.l < side.r ? 'r' : 'l'; };
  // turn first when the place is more than 40 degrees off to one side
  // (never while sitting: a seated body stays square to its seat, only the head turns)
  film.faceFirst = (W, pt, lim = 40) => { if ((W.pose.sit || 0) > .5) return null; const h1 = ang2([W.pose.x, W.pose.y], pt), d = Math.abs(angLerp(W.pose.h, h1, 1) - W.pose.h);
    return d > lim*DEG ? film.turnPart(W.pose.h, h1) : null; };
  // open / close / set: tween one state key of a prop; an actor reaches for it while it moves
  film.statePlan = function(s, W, to){
    const r = film.stateRef(W, s.what), st0 = W.state(r.prop, W.start);
    const v0 = +st0[r.key], v1 = to == null ? +s.to : to;
    if (!isFinite(v1)) throw new Error(`set ${s.what}: give to: (a number; ${r.key} is ${v0} now)`);
    const dur = s.dur || .8; let pre = null, reach = null;
    if (W.actor){ let pt = null; try { pt = W.point(`${r.prop}.${r.key}`, W.start); } catch (e) { try { pt = W.point(r.prop, W.start); pt = [pt[0], pt[1], W.base + W.actor.H*.5]; } catch (e2) {} }
      if (pt){ pre = film.faceFirst(W, pt); reach = pt; } }
    return { prop: r.prop, key: r.key, v0, v1, dur: dur + (pre ? pre.dur : 0), pre, reach, tw: dur, reach0: W.pose ? W.pose.reach : 0, ez: s.ease != null ? film.easeOf(s.ease) : null };
  };
  film.stateApply = function(p, u, pose, F){
    if (p.pre){ PM.get('action', 'turn').apply(p.pre.plan, Math.min(u, p.pre.dur), pose, F); u -= p.pre.dur; if (u < 0) return; }
    F.states[p.prop][p.key] = lerp(p.v0, p.v1, (p.ez || ease)(clamp(u / p.tw)));
    if (pose && p.reach && !pose.hold){ pose.target = p.reach; pose.reach = Math.max(p.reach0 || 0, film.env(u, p.tw + .3, .3, .35)); }
  };
  /* where an actor comes on to (or goes off) the board from a side: a point ON the board's edge, on one of the two
     edges that meet at that side's corner (as seen in the default view), the one with the shortest clear walk to or from
     `goal` (so nobody walks the long way round a fence, and nobody walks on the paper beyond the board). */
  film.edgePoint = function(W, side, goal, radius = 6){
    const d = SIDES[side]; if (!d) return null;
    const [x0, y0, x1, y1] = W.bounds, X = d[0] > 0 ? x1 - 1.5 : x0 + 1.5, Y = d[1] > 0 ? y1 - 1.5 : y0 + 1.5, cand = [];
    for (let y = y0 + 4; y <= y1 - 4; y += 6) cand.push([X, y]);
    for (let x = x0 + 4; x <= x1 - 4; x += 6) cand.push([x, Y]);
    const feet = feetOf(W);
    let best = null;
    for (const c of cand){
      if (feet.some(f => inside(c, f.r, radius * .6))) continue;
      let r; try { r = film.route(W, c, goal.slice(0, 2), radius); } catch (e) { continue; }
      let L = 0; for (let i = 1; i < r.length; i++) L += Math.hypot(r[i][0] - r[i-1][0], r[i][1] - r[i-1][1]);
      if (!best || L < best.L - 1e-6) best = { c, L };
    }
    if (!best) throw new Error(`no clear way on to the board from the ${side} to [${goal.slice(0, 2).map(v => v.toFixed(0))}] (try another side, or from: a door or gate place)`);
    return best.c;
  };

  /* ---------- camera helpers: a shot computed from the world at every t ---------- */
  // cfg overrides every preset takes: yaw (absolute, deg), turn (deg added to the preset's angle), pitch or height (deg
  // above the ground; 2 = eye level, 89 = straight down), distance (half the framed size, world units), lift, smooth (s)
  film.camPitch = (cfg, d) => cfg.pitch != null ? cfg.pitch : cfg.height != null ? cfg.height : d;
  film.subject = cfg => [].concat(cfg.who || [])[0];
  // solid part boxes (not cutaway walls) at the start, for quick "is the view blocked" tests
  // a spot on a surface (counter.top) clear of every other prop standing on it: the point itself if it is free, else the
  // nearest free one on the same surface (tea: the mug put on counter.top landed inside the kettle)
  film.freeSpot = (W, pt, surface, self, r = 5) => {                  // r: the thing's half size and its own width of room (a visible gap)
    const others = film.solids(W).filter(b => b.id !== surface && b.id !== self && b.box[1][2] > pt[2] + .2 && b.box[0][2] < pt[2] + 4);
    const under = film.solids(W).filter(b => b.id === surface);
    const onTop = q => !under.length || under.some(b => q[0] > b.box[0][0] + r * .5 && q[0] < b.box[1][0] - r * .5 && q[1] > b.box[0][1] + r * .5 && q[1] < b.box[1][1] - r * .5);
    const free = q => !others.some(b => q[0] + r > b.box[0][0] && q[0] - r < b.box[1][0] && q[1] + r > b.box[0][1] && q[1] - r < b.box[1][1]);
    if (free(pt)) return pt;
    for (let d = 1; d <= 24; d += 1) for (let k = 0; k < 16; k++){ const a = k / 16 * 2 * Math.PI, q = [pt[0] + Math.cos(a) * d, pt[1] + Math.sin(a) * d, pt[2]];
      if (onTop(q) && free(q)) return q; }
    return pt; };
  film.solids = W => W._solids || (W._solids = (() => { const out = [], ctx = ctxOf(W, 0);
    for (const inst of Object.values(W.props)){ if (inst.cutaway) continue; let b; try { b = inst.build(inst.state0, ctx); } catch (e) { continue; }
      for (const p of b.parts || []) if (p.box && !p.cutaway && !p.flat) out.push({ id: inst.id, box: p.box }); }
    return out; })());
  // does a solid prop stand between point s and a camera at yaw / pitch (looking from far away)?
  film.blocked = (W, s, yaw, pitch, near, pad = 0) => { const V = camBasis(yaw, Math.max(.5, Math.min(89.5, pitch))).V;
    for (const p of film.solids(W)){ if ([0, 1, 2].every(k => s[k] > p.box[0][k] && s[k] < p.box[1][k])) continue;    // under an awning: its box holds the head
      const inn = [0, 1, 2].every(k => s[k] > p.box[0][k] - pad && s[k] < p.box[1][k] + pad), g = inn ? 0 : pad;   // a box the head is beside keeps its size
      const lo = p.box[0].map(v => v - g), hi = p.box[1].map(v => v + g); let a0 = 0, a1 = 1e4, ok = true;
      for (let k = 0; k < 3 && ok; k++){ if (Math.abs(V[k]) < 1e-9){ if (s[k] < lo[k] || s[k] > hi[k]) ok = false; continue; }
        let a = (lo[k] - s[k]) / V[k], z = (hi[k] - s[k]) / V[k]; if (a > z) [a, z] = [z, a]; a0 = Math.max(a0, a); a1 = Math.min(a1, z); if (a0 > a1) ok = false; }
      if (ok && a1 > 1 && dot(V, sub(boxMid(p.box), s)) < near) return p.id; }   // the same test as the near plane: a part whose middle is past it is not drawn
    return null; };
  const AVOID_RATE = 40;                        // degrees a second a camera may turn to see past a blocker (the edit's ceiling is 60)
  const TRY = [0, 15, 30, 45, 60, 80, 100, 125, 150, -15, -30, -45, -60, -80, -100, -125, -150];   // one side first, so a smoothed swing never averages back into the block
  /* any camera function made to look past solid props: heads(t) = the points that must stay in view. The direction glides
     (smoothed) between clear angles, and is snapped to the nearest clear angle when it would still land on a blocked one. */
  film.avoid = (W, cam, heads, pad, cfg = {}) => {
    if (cfg.avoid === false) return cam;
    const clearAt = (t, yaw, c) => heads(t).every(h => !film.blocked(W, h, yaw, c.pitch, 2.5 * c.e + 12, pad));
    const offset = t => { const c = cam(t); for (const d of TRY) if (clearAt(t, c.yaw + d, c)) return d; return 0; };
    // the turn needed to see past a blocker, every 0.1 s over the film, slew-limited both ways to AVOID_RATE degrees a
    // second: the camera eases round the blocker instead of stepping (tea 22.8 s, 7a69f744: 36 degrees in 0.05 s, the
    // fallback that stepped the yaw whenever the view was blocked; P52). Read between the samples
    let sm = null; const DT = .1;
    const offs = () => { if (sm) return sm; const D = W.duration || 30, n = Math.ceil(D / DT) + 2, o = Array.from({ length: n }, (_, i) => offset(Math.min(D, i * DT))), k = AVOID_RATE * DT;
      for (let i = 1; i < n; i++) o[i] = o[i - 1] + clamp(o[i] - o[i - 1], -k, k);
      for (let i = n - 2; i >= 0; i--) o[i] = o[i + 1] + clamp(o[i] - o[i + 1], -k, k);
      return sm = o; };
    return t => { const c = cam(t), o = offs(), x = clamp(t / DT, 0, o.length - 1), i = Math.min(o.length - 2, Math.floor(x)), f = x - i;
      return Object.assign({}, c, { yaw: c.yaw + o[i] * (1 - f) + o[i + 1] * f }); };
  };
  // a shot on one actor: centred k of the way up them, `e` actor-heights across, at `turn` degrees off their heading.
  // avoid (default on): when a solid prop would hide their head, the camera swings to the nearest clear angle, smoothly
  film.onActor = (cfg, W, o) => {
    if (film.sized) o = film.sized(cfg, W, o);          // size: MCU (camera lane, src/cameras/_sizes.js)
    const who = film.subject(cfg), a = W.actors[who], pitch = film.camPitch(cfg, o.pitch);
    const e = cfg.distance != null ? cfg.distance : o.e * a.H;
    const yaw0 = t => { const hd = (o.worldYaw ? 0 : W.smoothHeading(who, t, o.hw || 1.2) / DEG);
      return cfg.yaw != null ? cfg.yaw + (cfg.turn || 0) : hd + (cfg.turn != null ? cfg.turn : o.turn); };
    const eAt = t => o.eOf ? o.eOf(t) : e, pAt = t => o.pitchOf ? o.pitchOf(t) : pitch;   // a dolly or a crane changes them over time
    const cam = t => ({ yaw: yaw0(t), pitch: pAt(t), c: add3(W.smoothBy('pos|' + who + '|' + o.k, tt => W.pos(who, tt, o.k), t, cfg.smooth != null ? cfg.smooth : (o.smooth || .5)), [0, 0, (cfg.lift || 0) + (W.pose(who, t).jump || 0) * .5]), e: eAt(t) });   // tilt up with a jump
    return film.avoid(W, cam, t => [W.pos(who, t, .85)], a.H * .16, cfg);
  };
  // the set as a whole: centre and half-size that hold every prop and the cast's ground
  film.setFrame = W => { const [x0, y0, x1, y1] = W.bounds; return { c: [(x0 + x1)/2, (y0 + y1)/2, W.base + 22], e: Math.max(x1 - x0, y1 - y0) * .55 }; };

  // "did you mean ...?": the closest name (edit distance at most a third of its length)
  film.closest = (word, names) => { const lev = (a, b) => { const d = Array.from({ length: b.length + 1 }, (_, j) => j);
      for (let i = 1; i <= a.length; i++){ let prev = d[0]; d[0] = i; for (let j = 1; j <= b.length; j++){ const t = d[j]; d[j] = Math.min(d[j] + 1, d[j-1] + 1, prev + (a[i-1] === b[j-1] ? 0 : 1)); prev = t; } }
      return d[b.length]; };
    let best = null, bd = 1e9; for (const n of names){ const d = lev(String(word), n); if (d < bd){ bd = d; best = n; } }
    return best != null && bd <= Math.max(1, Math.round(String(word).length / 3)) ? ` (did you mean '${best}'?)` : ''; };

  // an actor's half length and half width on the ground, from its own drawing at heading 0 (measured once)
  film.extent = (W, id) => { const a = W.actors[id]; if (a._ext) return a._ext;
    let L = a.H * .12, Wd = a.H * .12, F = 0, B = 0;                     // from the kind's anchors (paws, feet, hands, head) at heading 0
    try { const p = Object.assign({}, a.pose0, { h: 0, x: 0, y: 0, off: false, walk: 0, lookAt: null }), an = a.ch.anchors(p, { base: W.base }) || {};
      // the body's outline only: joint anchors (elbow_*, shoulder_*, knee_*) are measuring points for the rules, not
      // the footprint (22 Nov: adding them widened every person, and demo-chars stopped compiling on an overlap)
      const pts = Object.entries(an).filter(([k, v]) => !/^(elbow|shoulder|knee)_/.test(k) && Array.isArray(v) && v.length >= 2).map(([, v]) => v);
      if (pts.length){ const fx = Math.max(...pts.map(v => v[0])), bx = -Math.min(...pts.map(v => v[0]));
        L = Math.max(L, fx, bx) + 1; Wd = Math.max(Wd, ...pts.map(v => Math.abs(v[1]))) + 1;
        F = Math.max(a.H * .12, fx) + 1; B = Math.max(a.H * .12, bx + 1, F * .6); } } catch (e) {}   // front and back apart: a dog's nose is far ahead, its tail less far behind
    return (a._ext = { L, W: Wd, F: F || L, B: B || L }); };
  // the other actors' footprints (rects) at time t, for routing round them
  // a point moved out of every prop's footprint, grown by this actor's own body (a dog at heel never stands in the bench)
  film.clearOfProps = (W, id, x, y, k = .9) => { const ex = film.extent(W, id), rr = Math.max(ex.W, (ex.F + ex.B) / 2) * k, feet = feetOf(W);
    const grown = feet.map(g => [g.r[0] - rr, g.r[1] - rr, g.r[2] + rr, g.r[3] + rr]), [bx0, by0, bx1, by1] = W.bounds; let q = [x, y];
    for (let k = 0; k < 3; k++){ const f = grown.find(r => inside(q, r)); if (!f) break;
      const c = [[f[0] - .6, q[1]], [f[2] + .6, q[1]], [q[0], f[1] - .6], [q[0], f[3] + .6]]
        .filter(c => c[0] > bx0 + rr && c[0] < bx1 - rr && c[1] > by0 + rr && c[1] < by1 - rr)             // stay on the set (a wall: step in, not out)
        .sort((a, b) => (grown.some(r => r !== f && inside(a, r)) - grown.some(r => r !== f && inside(b, r))) || (Math.hypot(a[0] - q[0], a[1] - q[1]) - Math.hypot(b[0] - q[0], b[1] - q[1])));
      if (!c.length) break; q = c[0]; }
    return q; };
  // how far from props a walker keeps: its body's half-width, or half its length for a long animal (a dog's nose)
  film.walkRadius = (W, id) => { const a = W.actors[id], e = film.extent(W, id); return Math.max(a.H * .17 + 1, Math.max(e.F, e.B) * .5); };
  film.actorFeet = (W, t, self, except) => Object.values(W.actors).filter(o => o.id !== self && o.id !== except).flatMap(o => {
    const q = W.at(t).poses[o.id]; if (!q || q.off || q.alt > 1) return [];
    const e = film.extent(W, o.id), c = Math.cos(q.h || 0), sn = Math.sin(q.h || 0);              // the box round the body as it is turned (a dog is long one way only)
    const pts = [[e.F, e.W], [-e.B, e.W], [-e.B, -e.W], [e.F, -e.W]].map(([u, v]) => [q.x + u*c - v*sn, q.y + u*sn + v*c]);
    return [{ id: o.id, r: [Math.min(...pts.map(p => p[0])), Math.min(...pts.map(p => p[1])), Math.max(...pts.map(p => p[0])), Math.max(...pts.map(p => p[1]))] }]; });
  // where the face points: the body's heading turned toward lookAt, as far as a neck turns (±1.25 rad, as the kinds draw it)
  film.faceDir = (W, id, t) => { const p = W.pose(id, t); if (!p.lookAt) return p.h;
    const want = Math.atan2(p.lookAt[1] - p.y, p.lookAt[0] - p.x), d = angLerp(0, want - p.h, 1);
    return p.h + clamp(d, -1.25, 1.25); };
  // is the face toward a camera at this yaw (within maxDeg of where it points)?
  film.faceToward = (W, id, t, yawDeg, maxDeg) => Math.cos(yawDeg * DEG - film.faceDir(W, id, t)) > Math.cos(maxDeg * DEG);
  // how much of the face the camera sees, 0..1: the face turned toward the lens AND the lens not looking down on it (a
  // face 60 degrees round from a camera 38 degrees up shows hair and a sliver of cheek: tea 14 s, 'Nearly ready.'). The
  // cosine between the face's way and the way to the camera; a level camera 63 degrees round gives 0.45
  // a worn part with a brim to the front (a cap: hidesFaceAbove, degrees) hides the eyes from a lens higher than that over
  // the face's own way: street-corner 5.5-8.4 s, Priya's face under her cap's brim from a two-shot 38 degrees up (rs3)
  const brimOf = W => id => { const a = W.actors[id], ex = a && a.ch && a.ch.look && Array.isArray(a.ch.look.extras) ? a.ch.look.extras : [];
    let m = null; for (const e of ex){ const ty = typeof e === 'string' ? e : e && e.type; const pt = ty && PM.list('part').includes(ty) ? PM.get('part', ty) : null;
      if (pt && pt.hidesFaceAbove != null) m = m == null ? pt.hidesFaceAbove : Math.min(m, pt.hidesFaceAbove); } return m; };
  film.faceShare = (W, id, t, c) => { const pi = Math.max(.5, Math.min(89.5, c.pitch)) * DEG, yd = Math.cos(c.yaw * DEG - film.faceDir(W, id, t)), share = Math.cos(pi) * yd;
    const brim = brimOf(W)(id); if (brim == null || yd <= 0) return share;
    return Math.atan2(Math.tan(pi), yd) / DEG > brim ? Math.min(share, 0) : share; };

  /* ---------- what a shot shows, measured on the projection (shared by the edit and the tests) ----------
     c = a camera at one time ({yaw, pitch, c, e}); everything is worked out with the view set to that camera */
  film.inView = (c, fn) => { const y = YAW, p = PITCH; setView(c.yaw, c.pitch);
    try { return fn(frameBox(c.c, c.e, window.innerWidth || 1920, window.innerHeight || 1080), camBasis(c.yaw, Math.max(.5, Math.min(89.5, c.pitch)))); } finally { setView(y, p); } };
  // a camera's own placement (screen:, a dead zone, include:) worked out in a fixed projection: the core's screen origin
  // (OX, OY, RC, RCZ) is 0 while the film compiles and moves when it is mounted, and P's rounding moves with it, so a
  // camera asked first while the edit judged and one asked after the mount differed by 1e-13 (cams2-7: a second page
  // load, or the automatic cut's cameras turned down, moved sam_ots, sam_ots_in, mira_mcu). Here it is always the
  // compile's origin, so a camera at time t is the same whenever it is first asked for
  film.camView = (c, fn) => { const o = [OX, OY, RC, RCZ]; OX = OY = 0; RC = [0, 0]; RCZ = 0;
    try { return film.inView(c, fn); } finally { [OX, OY, RC, RCZ] = o; } };
  // an actor's body on screen: the box round its footprint from the ground to the top of its head
  film.bodyRect = (W, id, t) => { const q = W.pose(id, t), e = film.extent(W, id), z0 = W.base + (q.z || 0) + (q.jump || 0), z1 = W.pos(id, t, 1.04)[2];
    const c = Math.cos(q.h || 0), sn = Math.sin(q.h || 0), xs = [], ys = [];             // the footprint turned with the body (a dog is long, not wide)
    const sw = Math.min(1, q.walk || 0) * (W.actors[id].stride || 0) * .3;               // a walking foot swings out ahead and behind
    for (const [u, v] of [[e.F + sw, e.W], [-e.B - sw, e.W], [-e.B - sw, -e.W], [e.F + sw, -e.W]]) for (const z of [z0, z1]){ const s2 = P(q.x + u*c - v*sn, q.y + u*sn + v*c, z); xs.push(s2[0]); ys.push(s2[1]); }
    return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)]; };
  // actors whose every step is a background step (e.g. crowd wanderers): ignored by edgeCut and the edit's picture rules (docs/gaps.md H8)
  film.backgroundOnly = W => { const bg = new Set();
    for (const id of Object.keys(W.actors))
      if (W.steps.some(s => s.who === id && s.def && s.def.background) && !W.steps.some(s => s.who === id && !(s.def && s.def.background))) bg.add(id);
    return bg; };
  // who is cut by the frame's edge: partly in, partly out (with a 1.5% margin). opts.bottomOK: may run off the bottom
  // only (the subject of a close or medium shot); opts.skip: ignored (the shoulder in an over-the-shoulder shot)
  film.edgeCut = (W, c, t, opts = {}) => film.inView(c, vb => {
    const m = vb[2] * .015, X0 = vb[0] + m, Y0 = vb[1] + m, X1 = vb[0] + vb[2] - m, Y1 = vb[1] + vb[3] - m, out = [], bg = film.backgroundOnly(W);
    for (const id of Object.keys(W.actors)){ if (bg.has(id)) continue; const q = W.pose(id, t); if (q.off || q.fade < .5 || (opts.skip || []).includes(id)) continue;
      const [a, b, cc, d] = film.bodyRect(W, id, t);
      if (cc < vb[0] || a > vb[0] + vb[2] || d < vb[1] || b > vb[1] + vb[3]) continue;             // wholly outside: not in the shot
      const left = a < X0, right = cc > X1, top = b < Y0, bottom = d > Y1;
      if ((opts.bottomOK || []).includes(id) ? (left || right || top) : (left || right || top || bottom)) out.push(id); }
    return out; });
  // widen (and slide) a camera just enough that these actors are wholly in its frame (a dog at the heels of the shot's subject);
  // an actor so far off that the frame would grow more than 2.2 times is left out (a tighter shot leaves them out whole)
  film.fitIn = (W, c, ids, t) => film.camView(c, (vb, B) => {
    const rs = ids.filter(id => W.actors[id] && !W.pose(id, t).off).map(id => film.bodyRect(W, id, t));
    if (!rs.length) return c;
    const m = vb[2] * .04, x0 = Math.min(vb[0], ...rs.map(r => r[0] - m)), y0 = Math.min(vb[1], ...rs.map(r => r[1] - m)),
          x1 = Math.max(vb[0] + vb[2], ...rs.map(r => r[2] + m)), y1 = Math.max(vb[1] + vb[3], ...rs.map(r => r[3] + m));
    const k = Math.max((x1 - x0) / vb[2], (y1 - y0) / vb[3]);
    if (k <= 1.0001 || k > 2.2) return c;
    const dx = (x0 + x1) / 2 - (vb[0] + vb[2] / 2), dy = (y0 + y1) / 2 - (vb[1] + vb[3] / 2);
    const p0 = P(...c.c), pr = P(...add3(c.c, B.R)), pu = P(...add3(c.c, B.U)), r = [pr[0] - p0[0], pr[1] - p0[1]], u = [pu[0] - p0[0], pu[1] - p0[1]];
    const det = r[0] * u[1] - r[1] * u[0]; if (Math.abs(det) < 1e-9) return Object.assign({}, c, { e: c.e * k });
    const a = (dx * u[1] - dy * u[0]) / det, b = (r[0] * dy - r[1] * dx) / det;
    return Object.assign({}, c, { c: add3(c.c, mul3(B.R, a), mul3(B.U, b)), e: c.e * k }); });
  // the points of a face (centre, both sides, brow, chin) and of a waist, in world space
  // the head as the kind draws it: its own anchor (a leaning or walking body puts it a head's width off the pose point at
  // .87 of the height: tea 17.31 s, 3.5 units), memoised per time; the pose point when the kind has no head anchor. P44
  film.headAt = (W, id, t) => { const m = W._heads || (W._heads = new Map()), k = id + '|' + t; let v = m.get(k);   // the exact time (String(t) round-trips): a rounded key handed one time's head to a near time, so a frame hung on what was asked first (cams2)
    if (!v){ try { const an = W.actors[id].ch.anchors(W.pose(id, t), { base: W.base }); v = an && an.head ? an.head : null; } catch (e) { v = null; }
      v = v || W.pos(id, t, .87); if (m.size > 20000) m.clear(); m.set(k, v); }
    return v; };
  film.facePoints = (W, id, t) => { const a = W.actors[id], hc = film.headAt(W, id, t), r = a.H * .1, h = film.faceDir(W, id, t), sd = [-Math.sin(h), Math.cos(h), 0];
    return [hc, add3(hc, mul3(sd, r)), add3(hc, mul3(sd, -r)), add3(hc, [0, 0, r]), add3(hc, [0, 0, -r])]; };
  // how tall a face is on screen, as a share of the frame height (brow to chin: the face points' top and bottom)
  film.faceSize = (W, c, id, t) => film.inView(c, vb => { const f = film.facePoints(W, id, t), a = P(...f[3]), b = P(...f[4]); return Math.abs(b[1] - a[1]) / vb[3]; });
  film.faceInFrame = (W, c, id, t) => film.inView(c, vb => { const q = P(...film.headAt(W, id, t)); return q[0] > vb[0] && q[0] < vb[0] + vb[2] && q[1] > vb[1] && q[1] < vb[1] + vb[3]; });
  // another actor in front of this one's face (and waist): its body box on screen covers the point, and it is nearer
  film.coveredBy = (W, c, id, t, waist = false) => film.inView(c, (vb, B) => {
    const pts = [film.headAt(W, id, t), ...(waist ? [W.pos(id, t, .45)] : [])], dMe = dot(B.V, W.pos(id, t, .5));
    for (const o of Object.keys(W.actors)){ if (o === id) continue; const q = W.pose(o, t); if (q.off || q.fade < .5) continue;
      if (dot(B.V, W.pos(o, t, .5)) <= dMe + 1) continue;                                          // behind (or beside) me
      const [a, b, cc, d] = film.bodyRect(W, o, t), sx = (cc - a) * .12, sy = (d - b) * .06;         // a little inside its box: an actual cover
      if (pts.some(p3 => { const v = P(...p3); return v[0] > a + sx && v[0] < cc - sx && v[1] > b + sy && v[1] < d - sy; })) return o; }
    return null; });
  // a prop crossing a face: a ray from any of the face's five points toward the camera passes through a solid part
  // (a thin pole between the eyes counts; a box the face is inside, a shelter one stands under, does not)
  film.propOnFace = (W, c, id, t, parts) => { const V = camBasis(c.yaw, Math.max(.5, Math.min(89.5, c.pitch))).V;
    for (const s3 of film.facePoints(W, id, t)) for (const p of parts){ const [lo, hi] = p.box;
      if ([0, 1, 2].every(k => s3[k] > lo[k] && s3[k] < hi[k])) continue;
      let a0 = 0, a1 = 1e4, ok = true;
      for (let k = 0; k < 3 && ok; k++){ if (Math.abs(V[k]) < 1e-9){ if (s3[k] < lo[k] || s3[k] > hi[k]) ok = false; continue; }
        let a = (lo[k] - s3[k]) / V[k], z = (hi[k] - s3[k]) / V[k]; if (a > z) [a, z] = [z, a]; a0 = Math.max(a0, a); a1 = Math.min(a1, z); if (a0 > a1) ok = false; }
      if (ok && a1 > .5) return p.id; }
    return null; };
  // kinds whose back of the head should not fill a close shot: every kind defined with `face: true` (human, robot, or a
  // film's own kind), read from the registry, not a list here (docs/gaps.md M); kept until a kind is defined
  let faceKinds = null, faceAt = -1;
  Object.defineProperty(film, 'HAS_FACE', { enumerable: true, get(){
    if (faceAt !== PM.version){ faceAt = PM.version; faceKinds = PM.list('kind').filter(n => PM.get('kind', n).face); } return faceKinds; } });
  // the animals with a face (dog, cat, bird: kind animalFace: true): judged like people when they are a shot's subject or
  // one of a pair (back_of_head, pair_back; lane stg), and staged like them (turn_front, listener_open)
  let animalAt = -1, animalKinds = [];
  Object.defineProperty(film, 'ANIMAL_FACE', { enumerable: true, get(){
    if (animalAt !== PM.version){ animalAt = PM.version; animalKinds = PM.list('kind').filter(n => PM.get('kind', n).animalFace); } return animalKinds; } });

  /* ---------- the world ---------- */
  const ctxOf = (W, t) => ({ base: W.base, view: { yaw: YAW, pitch: PITCH }, t });

  function buildWorld(spec, prob){
    const W = { spec, steps: [], actors: {}, props: {}, _memo: new Map(), lines: [] };
    let set;
    const setSpec = Object.assign({}, spec.set || {});                // square corners: the set meets the world beyond with no rounded board edge
    if (setSpec.ground){ const g = typeof setSpec.ground === 'string' ? { type: setSpec.ground } : Object.assign({}, setSpec.ground); if (g.radius == null) g.radius = 0; setSpec.ground = g; }
    let env = null;                                                    // env: time, weather, season (src/env/_env.js); none: nothing changes
    if (spec.env && PM.Env){ try { env = PM.Env.make(spec.env); env.prepareSet(setSpec); } catch (e) { prob(['env'], e.message, 'lint'); env = null; } }
    try { set = PM.buildSet(setSpec, window.__LIBRARY); }
    catch (e) { prob(['set'], e.message, 'lint'); set = { base: 3, bounds: [0, 0, 200, 200], center: [100, 100, 20], props: [], drawGround: () => '' }; }
    W.set = set; W.base = set.base == null ? 3 : set.base; W.bounds = set.bounds;
    const [x0, y0, x1, y1] = W.bounds;
    W.center = set.center || [(x0 + x1)/2, (y0 + y1)/2, 20]; W.radius = Math.hypot(x1 - x0, y1 - y0) / 2;
    if (spec.backdrop && PM.Backdrop){ try { W.backdrop = PM.Backdrop.make(spec.backdrop, W); } catch (e) { prob(['backdrop'], e.message, 'lint'); } }   // src/backdrops
    for (const inst of set.props || []){
      if (W.props[inst.id]) prob(['props'], `two props are called '${inst.id}': give one another id`, 'lint');
      inst.state0 = clone(inst.state || {}); W.props[inst.id] = inst; }
    if (env) W.env = env.world(W);
    let i = 0;
    for (const [id, cs] of Object.entries(spec.cast || {})){
      const look = clone(cs); for (const k of ['at', 'h', 'facing', 'name', 'life']) delete look[k];
      let ch; try { ch = PM.character(Object.assign(look, { name: cs.name || id }), window.__LIBRARY); }
      catch (e) { prob(['cast', id], e.message, 'lint'); continue; }
      const H = ch.height || 31, stride = ch.stride || H * .74;      // stride = one gait cycle (two steps), as the kinds define it
      W.actors[id] = { id, ch, H, stride, spec: cs, pose0: Object.assign(clone(POSE0), { x: W.center[0] + 12*i, y: W.center[1] - 12*i }) };
      i++;
    }
    W.at = t => {                              // the whole world at time t (memoised)
      const k = t; let F = W._memo.get(k); if (F) return F;   // keyed by the exact time: a rounded key (toFixed(4)) gave a near time's world, so a frame (cams2) and a cut (preqa: miras-letter, t = 1 vs 0.9999999999999999) depended on which times were asked first
      F = fold(W, t); if (W._memo.size > 40000) W._memo.clear(); W._memo.set(k, F); return F; };   // was 400: the auto-edit asks far more times, so the memo was cleared over and over (park-day boot: preqa profile)
    W.pose = (id, t) => W.at(t).poses[id];
    W.state = (id, t) => W.at(t).states[id];
    W.pos = (id, t, k = .5) => {              // a point k of the way up the actor (sitting lowers everything above the hips)
      const a = W.actors[id], p = W.pose(id, t), drop = (p.sit || 0) * Math.max(0, .49*a.H - ((p.seatZ || W.base) - W.base));
      return [p.x, p.y, W.base + (p.z || 0) + (p.jump || 0) + k*a.H - drop*clamp(k / .49)]; };
    W.focus = (ref, t = 0) => {               // what a camera looks at: a prop's middle (not its ground spot), an actor's chest
      const [id, key] = typeof ref === 'string' ? ref.split('.') : [];
      if (id && !key && W.props[id]){ const inst = W.props[id], an = movedAnchors(inst, inst.anchors(W.state(id, t) || inst.state0) || {}, t);
        if (an.center) return an.center;
        const d = moveOf(inst, t);
        return [inst.at[0] + d[0], inst.at[1] + d[1], W.base + ((inst.params && inst.params.z) || 0) + d[2] + ((inst.size && inst.size[2]) || 30) * .55]; }
      if (id && !key && W.actors[id]) return W.pos(id, t, .7);
      return W.point(ref, t); };
    // a prop that was put down elsewhere (F.moved) or driven (F.place): its places move with it
    const moveOf = (inst, t) => { const F = W.at(t), mv = F.moved[inst.id], pl = F.place[inst.id];
      if (mv) return [mv[0] - inst.at[0], mv[1] - inst.at[1], mv[2] - (W.base + ((inst.params && inst.params.z) || 0))];
      if (pl) return [pl.at[0] - inst.at[0], pl.at[1] - inst.at[1], 0];
      return [0, 0, 0]; };
    const movedAnchors = (inst, an, t) => { const d = moveOf(inst, t); if (!d[0] && !d[1] && !d[2]) return an;
      return Object.fromEntries(Object.entries(an).map(([k, v]) => [k, add3(v, d)])); };
    W.smooth = (f, t, w = .6) => { let s = null; for (let i = -4; i <= 4; i++){ const v = f(clamp(t + i*w/4, 0, W.duration || 1e9)); s = s ? s.map((x, j) => x + v[j]/9) : v.map(x => x/9); } return s; };
    // a smoothed measure named by key (what it smooths: who, how far up) at the exact time t and width w, worked out once:
    // the edit's candidate cameras on one actor all smooth the same track (demo-chars: ~3000 cameras judged; boot3,
    // docs/gaps.md P-B4). Kept in W._memo, so it is dropped whenever the world's memo is (a step planned, the memo full)
    W.smoothBy = (key, f, t, w = .6) => { let m = W._memo.get('#smooth'); if (!m){ m = new Map(); W._memo.set('#smooth', m); }
      const k = key + '|' + w + '|' + t; let v = m.get(k); if (v === undefined){ v = W.smooth(f, t, w); if (m.size > 200000) m.clear(); m.set(k, v);
        const PR = PM.prof && PM.prof(); if (PR) PM.profTick(PR, 'measure: smoothBy worked out', performance.now()); }
      const PR = PM.prof && PM.prof(); if (PR) PM.profTick(PR, 'measure: smoothBy', performance.now()); return v; };
    W.smoothHeading = (id, t, w = 1) => { const v = W.smoothBy('heading|' + id, tt => { const h = W.pose(id, tt).h; return [Math.cos(h), Math.sin(h)]; }, t, w); return Math.atan2(v[1], v[0]); };
    W.vel = (id, t) => { const a = W.pose(id, Math.max(0, t - .1)), b = W.pose(id, t + .1); return [(b.x - a.x) / .2, (b.y - a.y) / .2]; };
    W.point = (ref, t = 0) => {
      if (isPt(ref)) return ref.length === 2 ? [ref[0], ref[1], W.base] : ref.slice(0, 3);
      if (typeof ref !== 'string' || !ref) throw new Error(`expected a place (like box.front), an actor or a point [x, y]; got ${JSON.stringify(ref)}`);
      const [name, key, ...rest] = ref.split('.');
      if (rest.length) throw new Error(`'${ref}': a place is NAME or NAME.ANCHOR`);
      if (W.props[name]){ const inst = W.props[name], an = movedAnchors(inst, inst.anchors(W.state(name, t) || inst.state0) || {}, t);
        if (!key){ if (an.front) return an.front; return [inst.at[0], inst.at[1], W.base]; }
        if (!an[key]) throw new Error(`no place '${ref}'${film.closest(ref, Object.keys(an).map(k => name + '.' + k))}: ${name} (${inst.type}) has ${Object.keys(an).map(k => name + '.' + k).join(', ') || 'no named places'}`);
        return an[key]; }
      if (W.actors[name]){ const a = W.actors[name], p = W.pose(name, t);
        if (!key) return [p.x, p.y, W.base];
        const an = a.ch.anchors(p, { base: W.base }) || {};
        if (!an[key]) throw new Error(`no place '${ref}': ${name} has ${Object.keys(an).map(k => name + '.' + k).join(', ')}`);
        return an[key]; }
      throw new Error(`'${ref}' is not a prop or an actor${film.closest(name, [...Object.keys(W.props), ...Object.keys(W.actors)])} (props: ${Object.keys(W.props).join(', ') || 'none'}; cast: ${Object.keys(W.actors).join(', ') || 'none'})`);
    };
    // where each actor starts: `at` (a place or a point) and `h` (degrees) or `facing` (a place)
    for (const a of Object.values(W.actors)){
      const cs = a.spec;
      if (cs.at == null){ const q = film.clearOfProps(W, a.id, a.pose0.x, a.pose0.y, .45); a.pose0.x = q[0]; a.pose0.y = q[1]; }   // no place given: still never inside a prop (the car)
      try { if (cs.at != null){ let p = W.point(cs.at, 0); a.pose0.x = p[0]; a.pose0.y = p[1];
        if (typeof cs.at === 'string' && !(p[2] > W.base + 1)){ const q = film.clearOfProps(W, a.id, p[0], p[1], .8); a.pose0.x = q[0]; a.pose0.y = q[1]; }   // a named place on the ground: feet stay clear of nearby props at any turn (SDK)
        if (((a.ch.def && a.ch.def.poses) || []).includes('fly') && p[2] > W.base + 1) a.pose0.alt = p[2] - W.base; } }   // a bird starts perched up there
      catch (e) { prob(['cast', a.id, 'at'], e.message, 'lint'); }
      W._memo.clear(); if (W._heads) W._heads.clear();   // the world folded so far held this actor at its old spot
    }
    // facings once everybody stands where they start (facing: another actor read that actor's default spot, from a
    // world memoised before they were placed: demo-cams' cut differed with the memo off, P-B2; cams2)
    for (const a of Object.values(W.actors)){
      const cs = a.spec;
      try { if (cs.facing != null) a.pose0.h = ang2([a.pose0.x, a.pose0.y], W.focus(cs.facing, 0)); else if (cs.h != null) a.pose0.h = cs.h * DEG; }
      catch (e) { prob(['cast', a.id, 'facing'], e.message, 'lint'); }
      W._memo.clear(); if (W._heads) W._heads.clear();
    }
    W._memo.clear(); if (W._heads) W._heads.clear();   // a pose worked out while placing the cast (a place's anchors) held the old spot: the first step planned from there
    return W;
  }

  // the height of the ground under (x, y): a ground may say (heightAt), a street's pavements are raised 1
  function groundZ(W, x, y){
    const g = W.set.spec && W.set.spec.ground, gp = g && typeof g === 'object' ? g : {};
    if (W.set.heightAt) return W.set.heightAt(x, y) || 0;
    for (const r of gp.pavements || []) if (x >= r[0] && x <= r[2] && y >= r[1] && y <= r[3]) return gp.kerb || 1;
    return 0;
  }
  const SETTLED = PM.settledPoses = new WeakSet();
  function fold(W, t){
    const F = Object.create(W); F.t = t; F.poses = {}; F.states = {}; F.place = {}; F.items = []; F.taken = {}; F.moved = {};
    for (const [id, a] of Object.entries(W.actors)) F.poses[id] = Object.assign(clone(a.pose0), { t });
    for (const [id, inst] of Object.entries(W.props)) F.states[id] = clone(inst.state0);
    for (const s of W.steps){
      if (s.start > t + 1e-9) break;
      try { s.def.apply(s.plan, Math.min(t - s.start, s.dur), s.who && F.poses[s.who] ? F.poses[s.who] : null, F); }
      catch (e) { if (!W._applyErr) W._applyErr = `${s.label}: ${e.message}`; }
    }
    for (const fn of Object.prototype.hasOwnProperty.call(F, 'after') ? F.after : []) fn();   // what needs everybody placed first (the waving hand, P65)
    if (W._life) W._life(F, t);                // src/life: blinks, breathing, moods, laid over what the steps set
    const [bx0, by0, bx1, by1] = W.bounds;
    for (const p of Object.values(F.poses)){
      p.z = (p.alt > 0 ? 0 : groundZ(W, p.x, p.y)) + (p.alt || 0);   // a raised pavement, or the height of a flight
      p.offBoard = Math.max(bx0 - p.x, p.x - bx1, by0 - p.y, p.y - by1, 0) > 2 && p.alt <= 0;   // (entrances and exits happen at the edge)
    }
    for (const p of Object.values(F.poses)) SETTLED.add(p);   // folded: nothing changes these poses now (their anchors may be kept: src/kinds/_cast.js)
    return F;
  }

  /* ---------- staging standards (src/standards, PM.define('standard', NAME, {order, applies, adjust, settle})) ----------
     Applied to every step while the scene is staged, before any camera is searched (docs/gaps.md Z1, Z2): the rules
     judge cameras afterwards, the standards stage so that some camera can pass them. adjust(beat, W, ctx) may change
     beat.params before the action plans; settle(beat, W, ctx) may change beat.plan after. ctx: the audience (the half
     of the set the master camera looks from, which the edit holds), the set's marks and props, every step. */
  film.standards = () => PM.list('standard').map(n => PM.get('standard', n)).sort((a, b) => (a.order || 0) - (b.order || 0) || (a.__name < b.__name ? -1 : 1));
  film.audience = (W, spec) => {
    const cs = (spec && spec.cameras) || {}, m = Object.values(cs).find(c => c && typeof c === 'object' && !Array.isArray(c) && c.preset === 'master');
    const yaw = m ? (m.yaw == null ? 30 : +m.yaw) + (+m.turn || 0) : 45, dir = [Math.cos(yaw * DEG), Math.sin(yaw * DEG)];
    // facing(h): how much a heading turns toward the audience (1 straight at the master, -1 its back to it)
    // into(h, deg): the heading nearest h that is within deg of the audience's own way (h itself when it already is)
    const into = (h, deg) => { const d = angLerp(0, h - yaw * DEG, 1), m = deg * DEG; return Math.abs(d) <= m ? h : yaw * DEG + Math.sign(d || 1) * m; };
    return { yaw, dir, facing: h => Math.cos(yaw * DEG - h), side: (p, o) => (p[0] - o[0]) * dir[0] + (p[1] - o[1]) * dir[1], into };
  };
  // the actors a hand-written edit's cameras are framed on (who:, at:, look: of every camera a list edit names, and of
  // every pinned camera): their steps are staged as written. A standard that moved or turned them moved the subject
  // under cameras placed by hand (demo-cams: the hand edit's glide -> mira_mcu blend turned 122 degrees a second once
  // Mira stood elsewhere; the pinned shots went least bad, 0 -> 2)
  film.handHeld = (W, spec) => { const cams = spec.cameras || {}, out = new Set(), names = new Set();
    for (const e of Object.values(spec.edits || {})){
      if (Array.isArray(e)) for (const row of e) if (Array.isArray(row)) names.add(row[1]);
      if (e && typeof e === 'object' && !Array.isArray(e)) for (const p of [].concat(e.pin || [])) if (p && typeof p === 'object' && !Array.isArray(p)){ if (p.camera) names.add(p.camera); if (p.who) out.add(p.who); }
        else if (Array.isArray(p)) names.add(p[1]); }
    for (const n of names){ const c = cams[n]; if (!c || typeof c !== 'object' || Array.isArray(c)) continue;
      for (const k of ['who', 'at', 'look']) for (const v of [].concat(c[k] || [])) if (typeof v === 'string' && W.actors[v]) out.add(v); }
    return out; };
  // a spot a standard moves someone to is never onto anyone else: where each other actor stands as the step starts and
  // every place another actor is sent to (demo-chars 2.3 s, park-day 5.0 s: a moved stop overlapped a walker's goal)
  film.freeOfOthers = (W, ctx, P, skip = []) => { const me = W.actors[W.who], H = me ? me.H : 30;
    for (const [id, a] of Object.entries(W.actors)){ if (id === W.who || skip.includes(id)) continue;
      const pts = []; const q = W.at(W.start).poses[id]; if (q && !q.off) pts.push([q.x, q.y]);
      for (const st of ctx.steps){ const r = st.r || {}; if (r.who !== id || r.to == null) continue; try { pts.push(W.point(r.to, W.start)); } catch (e) {} }
      if (pts.some(t => Math.hypot(P[0] - t[0], P[1] - t[1]) < .6 * (H + a.H))) return false; }
    return true; };
  film.stagingCtx = (W, spec, steps) => ({ audience: film.audience(W, spec), marks: (spec.set && spec.set.marks) || (W.set && W.set.marks) || {},
                                           props: W.props, steps: steps || [], log: W.standardLog = [], handHeld: film.handHeld(W, spec) });

  /* ---------- planning the action ---------- */
  function planAction(W, spec, prob, problemsSoFar = () => []){
    const raw = spec.action || [], byId = {};
    const steps = raw.map((r, i) => ({ i, r: r || {}, who: (r && r.who) || null, path: ['action', i],
      label: `action[${i}] (${(r && r.who) || 'world'} ${(r && r.do) || '?'})` }));
    for (const s of steps) if (s.r.id) byId[s.r.id] = s;
    for (const s of steps){
      const r = s.r;
      if (!r.do){ prob(s.path, `${s.label}: every step needs do: (actions: ${PM.list('action').join(', ')})`, 'lint'); s.bad = true; continue; }
      if (!PM.has('action', r.do)){ prob([...s.path, 'do'], `${s.label}: no action '${r.do}' (actions: ${PM.list('action').join(', ')})`, 'lint'); s.bad = true; continue; }
      s.def = PM.get('action', r.do);
      if (s.who && !W.actors[s.who] && !(s.def.propActor && W.props[s.who])){
        prob([...s.path, 'who'], `${s.label}: '${s.who}' is not in the cast${film.closest(s.who, Object.keys(W.actors))} (cast: ${Object.keys(W.actors).join(', ') || 'none'}; add them under cast: to use them)`, 'lint'); s.bad = true; continue; }
      if (!s.who && !s.def.world){ prob([...s.path, 'who'], `${s.label}: '${r.do}' needs who: (an actor from the cast)`, 'lint'); s.bad = true; continue; }
      const ref = k => { const v = r[k]; const o = v === 'prev' ? steps[s.i - 1] : byId[v];
        if (!o) prob([...s.path, k], `${s.label}: ${k}: '${v}' is no step id (ids: ${Object.keys(byId).join(', ') || 'none; give a step id: NAME'}, or prev)`, 'lint');
        return o; };
      if (typeof r.at === 'number') s.dep = { abs: r.at };       // at: a number is a time; at: a name is a place (look at:, point at:)
      else if (r.with != null) s.dep = { with: ref('with') };
      else if (r.after != null) s.dep = { after: ref('after') };
      else { let p = null; for (let j = s.i - 1; j >= 0; j--) if (s.who ? steps[j].who === s.who : true){ p = steps[j]; break; }
        // a line of dialogue also waits for the line before it, so a conversation plays in the order it is written
        let line = null; if (r.do === 'say') for (let j = s.i - 1; j >= 0; j--) if (steps[j].r.do === 'say'){ line = steps[j]; break; }
        const deps = [p, line].filter(Boolean).filter((x, k, a) => a.indexOf(x) === k);
        s.dep = deps.length > 1 ? { afterAll: deps } : deps.length ? { after: deps[0] } : { abs: 0 }; }
      if (('with' in s.dep && !s.dep.with) || ('after' in s.dep && !s.dep.after)) s.bad = true;      // named a step that does not exist (reported above)
      s.delay = +r.delay || 0;
    }
    // an actor whose first step brings them in (enter) is off the set until then
    const first = {};
    for (const s of steps) if (s.who && s.def && first[s.who] == null) first[s.who] = s;
    for (const [id, s] of Object.entries(first)){
      const so = typeof s.def.startsOff === 'function' ? s.def.startsOff(s.r, W, steps) : s.def.startsOff;   // follow: comes in with a target that enters
      if (so && W.actors[id]){ W.actors[id].pose0.off = true; s.startsOff = true; } }

    const STD = film.standards(), SC = film.stagingCtx(W, spec, steps);
    const done = new Set();
    while (done.size < steps.length){
      let best = null;
      for (const s of steps){
        if (done.has(s)) continue;
        if (s.bad){ done.add(s); s.start = s.end = 0; continue; }
        const d = s.dep, o = d.with || d.after; let start;
        if (d.afterAll){ if (!d.afterAll.every(x => done.has(x))) continue;
          if (d.afterAll.some(x => x.bad || x.failed)){ done.add(s); s.failed = true; s.start = s.end = 0; continue; }
          start = Math.max(...d.afterAll.map(x => x.end)); }
        else if (o){ if (!done.has(o)) continue; if (o.bad || o.failed){ done.add(s); s.failed = true; s.start = s.end = o.end || 0; continue; }
          start = d.with ? o.start : o.end; } else start = d.abs;
        start += s.delay;
        if (!best || start < best.start - 1e-9) best = { s, start };
      }
      if (!best){ for (const s of steps) if (!done.has(s)){ prob(s.path, `${s.label}: its after:/with: chain loops back on itself`, 'lint'); done.add(s); s.bad = true; } break; }
      const s = best.s; s.start = best.start; done.add(s);
      const params = PM.params(s.def, Object.fromEntries(Object.entries(s.r).filter(([k]) => !['who', 'do', 'id', 'at', 'after', 'with', 'delay', 'note'].includes(k))));
      if (s.r.at != null && typeof s.r.at !== 'number' && s.def.params && 'at' in s.def.params) params.at = s.r.at;      // an action whose own param is `at` (a place)
      const V = Object.create(W); V.start = s.start; V.who = s.who; V.step = s; V.actor = W.actors[s.who];
      V.pose = s.who && W.actors[s.who] ? clone(W.pose(s.who, s.start)) : null;
      const beat = { step: s, do: s.r.do, who: s.who, given: s.r, params, plan: null, note: (name, msg) => SC.log.push({ i: s.i, standard: name, msg }) };
      // someone a hand edit's cameras are framed on is staged as written, except by a standard marked handHeld (it moves
      // them only where every pinned camera is re-judged on the new staging: src/standards/approach_to_open.js)
      const on = (SC.handHeld.has(s.who) ? STD.filter(sd => sd.handHeld) : STD).filter(sd => { try { return !!sd.applies(beat, V, SC); } catch (e) { prob(s.path, `${s.label}: standard ${sd.__name}: ${e.message}`, 'sim'); return false; } });
      for (const sd of on) if (sd.adjust){ try { sd.adjust(beat, V, SC); } catch (e) { prob(s.path, `${s.label}: standard ${sd.__name}: ${e.message}`, 'sim'); } }
      try { s.plan = s.def.plan(beat.params, V) || {}; }
      catch (e) { prob(s.path, `${s.label}: ${e.message}`, e.tier); s.failed = true; s.end = s.start; continue; }
      beat.plan = s.plan;
      for (const sd of on) if (sd.settle){ try { sd.settle(beat, V, SC); s.plan = beat.plan; } catch (e) { prob(s.path, `${s.label}: standard ${sd.__name}: ${e.message}`, 'sim'); } }
      s.standards = on.map(sd => sd.__name);
      s.params = beat.params; const params2 = beat.params;
      s.dur = s.plan.dur != null ? s.plan.dur : (params2.dur != null ? params2.dur : 1);
      s.end = s.start + (isFinite(s.dur) ? s.dur : 0);
      s.touches = s.plan.touches || [];
      let k = W.steps.length; while (k > 0 && (W.steps[k-1].start > s.start || (W.steps[k-1].start === s.start && W.steps[k-1].i > s.i))) k--;
      W.steps.splice(k, 0, s); W._memo.clear(); if (W._heads) W._heads.clear();
    }
    W.allSteps = steps;
    // a step that does not run says why: its own problem, or the step it waits for
    const said = new Set(problemsSoFar()), root = s => { let r = s; for (let k = 0; k < 999; k++){ const o = r.dep && (r.dep.after || r.dep.with || (r.dep.afterAll || []).find(x => x.bad || x.failed));
      if (!o || !(o.bad || o.failed) || said.has(r.i)) break; r = o; } return r; };
    const waiting = new Map();
    for (const s of steps) if (s.failed && !said.has(s.i)){ const r = root(s); if (r !== s) waiting.set(r, [...(waiting.get(r) || []), s]); }
    for (const [r, ws] of waiting) prob([...r.path, 'waiting'], `${r.label}: until that is fixed, ${ws.length} step${ws.length > 1 ? 's' : ''} after it cannot run either (${ws.map(w => 'action[' + w.i + ']').join(', ')})`, 'sim');
    const ends = W.steps.filter(s => isFinite(s.dur)).map(s => s.end);
    W.lastEnd = ends.length ? Math.max(...ends) : 0;
    W.duration = typeof spec.duration === 'number' ? spec.duration : Math.min(60, W.lastEnd + (spec.tail == null ? 1 : spec.tail));
    for (const s of W.steps) if (s.def.finish){
      const V = Object.create(W); V.start = s.start; V.who = s.who; V.step = s; V.actor = W.actors[s.who];
      try { s.def.finish(s.plan, V); s.dur = s.plan.dur; s.end = s.start + s.dur; W._memo.clear(); }
      catch (e) { prob(s.path, `${s.label}: ${e.message}`, e.tier); }
    }
    if (typeof spec.duration !== 'number'){
      W.lastEnd = Math.max(...W.steps.map(s => isFinite(s.end) ? s.end : 0), 0);
      W.duration = Math.min(60, W.lastEnd + (spec.tail == null ? 1 : spec.tail)); }
    W._memo.clear();
  }

  /* ---------- meaning checks (after planning): a step before the actor is on the set, two actors in one spot ---------- */
  function meaningChecks(W, prob){
    for (const a of Object.values(W.actors)){
      const mine = W.steps.filter(s => s.who === a.id), enter = mine.find(s => s.startsOff || s.def.startsOff === true);
      if (enter) for (const s of mine) if (s !== enter && s.start < enter.start - 1e-6 && !s.def.offOK)
        prob(s.path, `${s.label}: ${a.id} does '${s.r.do}' at ${s.start.toFixed(1)} s, before entering at ${enter.start.toFixed(1)} s (move the enter step earlier, or start this one after it)`, 'sim');
      const exit = mine.find(s => s.def.endsOff);
      if (exit) for (const s of mine) if (s !== exit && s.start > exit.end + 1e-6)
        prob(s.path, `${s.label}: ${a.id} does '${s.r.do}' at ${s.start.toFixed(1)} s, after leaving at ${exit.end.toFixed(1)} s`, 'sim');
    }
    for (const s of W.steps) if (s.r.do === 'say' && s.params && W.actors[s.params.to] && (q => q.off || q.offBoard)(W.pose(s.params.to, s.start + .05)))
      prob(s.path, `${s.label}: ${s.who} talks to ${s.params.to} at ${s.start.toFixed(1)} s, before ${s.params.to} is on the set (start the line after: their enter step)`, 'sim');
    for (let t = 0; t <= W.duration; t += .25) for (const [id, q] of Object.entries(W.at(t).poses))   // a position that is not a number
      if (!q.off && ![q.x, q.y, q.h].every(Number.isFinite)){ prob(['action'], `${id} has no position at ${t.toFixed(2)} s (a step computed NaN): please report this film`, 'sim'); t = 1e9; break; }
    // two actors overlapping (one walking through the other): oriented footprints from each kind's own drawing
    const rectOf = (id, q) => { const e = film.extent(W, id), c = Math.cos(q.h), sn = Math.sin(q.h);
      return [[e.F, e.W], [-e.B, e.W], [-e.B, -e.W], [e.F, -e.W]].map(([u, v]) => [q.x + u*c - v*sn, q.y + u*sn + v*c]); };
    const overlap = (A, B) => { for (const P2 of [A, B]) for (let i = 0; i < 4; i++){ const p1 = P2[i], p2 = P2[(i + 1) % 4], n = [p2[1] - p1[1], p1[0] - p2[0]];
        const pa = A.map(v => v[0]*n[0] + v[1]*n[1]), pb = B.map(v => v[0]*n[0] + v[1]*n[1]);
        if (Math.max(...pa) <= Math.min(...pb) || Math.max(...pb) <= Math.min(...pa)) return false; } return true; };
    film.overlap = overlap; film.rectOf = rectOf;
    const ids = Object.keys(W.actors), seen = new Set();
    for (let t = 0; t <= W.duration; t += .1){
      const F = W.at(t);
      for (let i = 0; i < ids.length; i++) for (let j = i + 1; j < ids.length; j++){
        const p = F.poses[ids[i]], q = F.poses[ids[j]], key = ids[i] + '|' + ids[j];
        if (p.off || q.off || seen.has(key) || Math.abs((p.alt || 0) - (q.alt || 0)) > 6) continue;
        if (overlap(rectOf(ids[i], p), rectOf(ids[j], q))){ seen.add(key);
          prob(['action'], `${ids[i]} and ${ids[j]} overlap (the same spot: one passes through the other) at ${t.toFixed(1)} s: send one to another place, or use follow with a distance`, 'sim'); }
      }
    }
    // nobody stands in, ends a move in, or jumps through a prop (sitting on a seat and flying over are fine)
    const feetP = footprints(W, true), seenP = new Set();
    const doorway = (id, t) => W.steps.some(s => s.who === id && t >= s.start && t <= s.end && (['sit', 'stand'].includes(s.r.do)
      || (['enter', 'exit'].includes(s.r.do) && (!film.SIDES[s.r.from || s.r.to] || (s.plan && s.plan.door)))))          // through a door, onto a seat: meant to touch the prop
      || W.steps.some(s => s.who === id && s.r.do === 'enter' && !film.SIDES[s.r.from] && s.start <= t && (q => { try { const d = W.point(s.r.from, t); return Math.hypot(q.x - d[0], q.y - d[1]) < 3; } catch (e) { return false; } })(W.pose(id, t)));   // still standing in the doorway it came out of
    for (let t = 0; t <= W.duration; t += .1){ const F = W.at(t);
      for (const id of ids){ const q = F.poses[id]; if (q.off || (q.sit || 0) > .05 || (q.alt || 0) > 1 || seenP.has(id) || doorway(id, t)) continue;
        const e = film.extent(W, id), c = Math.cos(q.h), sn = Math.sin(q.h), k = .45;    // the body's core: standing in it, not brushing it
        const R = [[e.F * k, e.W * k], [-e.B * k, e.W * k], [-e.B * k, -e.W * k], [e.F * k, -e.W * k]].map(([u, v]) => [q.x + u*c - v*sn, q.y + u*sn + v*c]);
        const f = feetP.find(f => overlap(R, [[f.r[0], f.r[1]], [f.r[2], f.r[1]], [f.r[2], f.r[3]], [f.r[0], f.r[3]]]));
        if (f){ seenP.add(id); prob(['action'], `${id} ${(q.jump || 0) > .5 ? 'jumps through' : 'stands in'} ${f.id} at ${t.toFixed(1)} s: send them to a place in front of it (${f.id}.front), or give the walk another way`, 'sim'); } } }
    // each foot (a shoe round the ankle) off every prop, and well clear of one drawn flat with the ground: nothing shows that gap but
    // grass, so feet at a pond's stones read as standing on them (park-day: Leo at pond.front; docs/gaps.md S19)
    for (let t = 0; t <= W.duration; t += .1){ const F = W.at(t);
      for (const id of ids){ const q = F.poses[id], a = W.actors[id]; if (q.off || (q.sit || 0) > .05 || (q.alt || 0) > 1 || (q.walk || 0) > .05 || seenP.has(id) || doorway(id, t)) continue;
        let an = {}; try { an = a.ch.anchors(q, { base: W.base }) || {}; } catch (e) {}
        const feet = Object.entries(an).filter(([k]) => /^(foot_|paw_)/.test(k)).map(([k, v]) => [v, k.startsWith('foot_') ? .06 : 0]);   // an ankle: the shoe round it
        const fp = feetP.find(f => (feet.length ? feet : [[[q.x, q.y], 0]]).some(([p, r]) => inside(p, f.r, a.H * (r + (f.flat ? .12 : 0)))));
        if (fp){ seenP.add(id); prob(['action'], `${id} has a foot on ${fp.id} at ${t.toFixed(1)} s${fp.flat ? ' (it is drawn with the ground: feet keep well clear of it)' : ''}: send them to a place in front of it (${fp.id}.front)`, 'sim'); } } }
    if (W._applyErr) prob(['action'], W._applyErr, 'sim');
  }

  /* ---------- cameras ---------- */
  function buildCameras(W, spec, prob){
    const cams = {};
    for (const [name, c0] of Object.entries(spec.cameras || {})){
      const c = Array.isArray(c0) ? { keys: c0 } : clone(c0 || {});
      const preset = c.preset || (c.keys ? 'keys' : null);
      if (!preset || !PM.has('camera', preset)){ prob(['cameras', name, 'preset'], `camera ${name}: ${preset ? `no preset '${preset}'` : 'give preset: (or keys:)'} (presets: ${PM.list('camera').join(', ')})`, 'lint'); continue; }
      delete c.preset;
      try { cams[name] = makeCamera(W, name, preset, c); } catch (e) { prob(['cameras', name], `camera ${name}: ${e.message}`, 'lint'); }
    }
    return cams;
  }
  function makeCamera(W, name, preset, given){
    const inc = [].concat((given || {}).include || []); if (inc.length){ given = Object.assign({}, given); delete given.include; }   // include: actors the frame must take in whole
    const def = PM.get('camera', preset), p = PM.params(def, given);
    for (const w of inc) if (!W.actors[w]) throw new Error(`include: '${w}' is not in the cast (cast: ${Object.keys(W.actors).join(', ')})`);
    for (const k of ['who', 'at', 'with']) for (const v of [].concat(p[k] == null ? [] : p[k])) if (typeof v === 'string') W.point(v, 0);   // names a real place
    for (const w of [].concat(p.who || [])) if (!W.actors[w]) throw new Error(`who: '${w}' is not in the cast (cast: ${Object.keys(W.actors).join(', ')})`);
    if (def.needs) for (const k of def.needs) if (p[k] == null) throw new Error(`the ${preset} preset needs ${k}: (${k === 'who' ? 'an actor: ' + Object.keys(W.actors).join(', ') : 'a place or an actor'})`);
    const r = def.keys(p, W);
    const follow = t => p.who && W.actors[[].concat(p.who)[0]] ? W.pos([].concat(p.who)[0], t, .55) : W.center;
    const at0 = typeof r === 'function' ? r : (t => camAtKeys(r, t, follow));
    // aim inward: a camera on a subject keeps its view centre over the board (it slides sideways, never off the subject)
    const inward = p.inward !== false && p.who && !['keys', 'master'].includes(preset);
    const at = !inward ? at0 : t => { const c = at0(t); if (c.pitch <= 20) return c;    // a level or low camera keeps its framing
      const b = camBasis(c.yaw, Math.max(.5, Math.min(89.5, c.pitch))), V = b.V, R = b.R, U = b.U;
      const k = (c.c[2] - W.base) / Math.max(V[2], 1e-3), G = [c.c[0] - V[0] * k, c.c[1] - V[1] * k], [x0, y0, x1, y1] = W.bounds, m = Math.min(c.e * .3, (x1 - x0) / 4, (y1 - y0) / 4);
      const D = [clamp(G[0], x0 + m, x1 - m) - G[0], clamp(G[1], y0 + m, y1 - m) - G[1]];
      if (Math.abs(D[0]) + Math.abs(D[1]) < 1e-6) return c;
      // move the view centre in the screen plane (right R, up U) so the ground under it moves by D: solve the 2 x 2
      const gu = [U[0] - V[0] * U[2] / Math.max(V[2], 1e-3), U[1] - V[1] * U[2] / Math.max(V[2], 1e-3)], det = R[0] * gu[1] - R[1] * gu[0];
      if (Math.abs(det) < 1e-6) return c;
      const lim = .45 * c.e, sa = clamp((D[0] * gu[1] - D[1] * gu[0]) / det, -lim, lim), sb = c.pitch > 20 ? clamp((R[0] * D[1] - R[1] * D[0]) / det, -lim * .7, lim * .7) : 0;   // a level camera only slides sideways
      return Object.assign({}, c, { c: add3(c.c, mul3(R, sa), mul3(U, sb)) }); };
    const atC = film.composeAt ? film.composeAt(W, p, at, preset, at0) : at;   // screen:, lead:, deadzone:, headroom: (camera lane, src/cameras/_compose.js)
    const subjects = t => {
      const out = [];
      for (const w of [].concat(p.who || [], p.at && W.actors[p.at] ? [p.at] : [])) if (W.actors[w] && !W.pose(w, t).off){ out.push(W.pos(w, t, .05), W.pos(w, t, .9)); }
      if (!out.length) out.push(at(t).c);
      return out; };
    let atF = !inc.length ? atC : t => film.fitIn(W, atC(t), inc, t);
    if (film.fxAt) atF = film.fxAt(W, name, p, atF);                // shake:, roll:, impulse: ... (camera lane, src/camfx/)
    const memo = new Map(), atM = t => { const k = t; let v = memo.get(k); if (!v){ v = atF(t); if (memo.size > 3000) memo.clear(); memo.set(k, v); } return v; };   // a camera is a pure function of t: memoised by the exact time (a toFixed(3) key returned 14.7499...'s view for 14.75, so turning other cameras down moved sam_ots by 1e-14: cams2)
    const cam = { name, preset, params: inc.length ? Object.assign({}, p, { include: inc }) : p, at: atM, subjects, who: p.who, hide: p.hide || [], frames: film.sizeFrames ? film.sizeFrames(p, def) : (def.frames || [.02, 1.02]) };
    return def.finish ? def.finish(cam, p, W) : cam;   // a preset that is another camera in all but its view (src/cameras/_adjust.js)
  }

  film.makeCamera = makeCamera;

  // the part boxes standing between the camera and its subject (cutaway walls hide; other props never do)
  function cutawayHides(W, cam, t, parts){
    const c = cam.at(t), b = camBasis(c.yaw, Math.max(.5, Math.min(89.5, c.pitch))), V = b.V, hide = new Set();
    for (const s of cam.subjects(t)) for (const p of parts){
      if (!p.cut || !p.box) continue;
      const [lo, hi] = p.box; let t0 = 0, t1 = 1e4, ok = true;
      for (let k = 0; k < 3 && ok; k++){ if (Math.abs(V[k]) < 1e-9){ if (s[k] < lo[k] || s[k] > hi[k]) ok = false; continue; }
        let a = (lo[k] - s[k]) / V[k], z = (hi[k] - s[k]) / V[k]; if (a > z) [a, z] = [z, a]; t0 = Math.max(t0, a); t1 = Math.min(t1, z); if (t0 > t1) ok = false; }
      if (ok && t1 > .5) hide.add(p.key);
    }
    return hide;
  }

  /* ---------- drawing ---------- */
  /* the world around the set (owner, 16 Nov 2026: no blank paper in any shot): a sky behind everything, and the set's
     own ground carried on past its edges (grass stays grass, a street's pavement, a room's floor), a little fainter far
     out, so the set reads as a place in a world, not a model on a table */
  const SKY = ['#78b0e0', '#bcd9ec'], HAZE = '#d8e6ec';
  // the world beyond the set: its own ground plugin again over a wider area (pattern and all: paving keeps its grid,
  // grass its tufts), a room on a lawn, a street paved all round with its roads running on; ends at a horizon E away
  function worldSpec(W){
    if (W._world) return W._world;
    const g = W.set.spec && W.set.spec.ground, type = typeof g === 'string' ? g : (g && g.type) || 'plain';
    const gp = g && typeof g === 'object' ? Object.assign({}, g) : {}; delete gp.type;
    const [x0, y0, x1, y1] = W.bounds, D = Math.max(x1 - x0, y1 - y0), E = D * 1.6, big = [x0 - E, y0 - E, x1 + E, y1 + E];   // wide enough for any frame's near side
    let wt = type, wp = gp;
    if (type === 'floor'){ wt = 'grass'; wp = {}; }                                   // a room stands in a garden
    if (W.env) wp = W.env.worldGround(wt, wp);
    if (type === 'street') wp = Object.assign({}, gp, { pavements: [big] });          // paved all round; the roads run on
    if (!PM.has('ground', wt)){ wt = 'plain'; wp = {}; }
    const def = PM.get('ground', wt), params = PM.params(def, wp);
    if (typeof params.tufts === 'number') params.tufts *= .3;           // far grass: fewer tufts (drawn at near size, they read as streaks)
    const roads = Object.values(W.props).filter(i => i.type === 'road' && i.def && i.params);
    return (W._world = { def, info: { bounds: big, base: W.base, params, size: [big[2] - big[0], big[3] - big[1]] }, roads, E, D, big });
  }
  // a horizon at the frame's top edge, or under 6% of the frame below it, draws no sky and no haze: the ground runs on to
  // the top. Just above the frame (0.9-2.5% of its height), the haze strip on it (1.5% above to 4% below) spilled into the
  // frame as a pale band along the top that read as blank paper (demo-cams round 2, the wide and the blend; R4-4)
  const SKY_MIN = .06;
  function liftHorizon(yh, vb, frame){ return yh < vb[1] + vb[3] * SKY_MIN ? Math.min(yh, frame[1] - 1) : yh; }
  function worldAround(W, cam, t){
    const [x0, y0, x1, y1] = W.bounds, base = W.base, w = worldSpec(W), ctx = ctxOf(W, t);
    let vb = null;
    if (cam){ const c = cam.at(t); vb = frameBox(c.c, c.e, window.innerWidth || 1920, window.innerHeight || 1080); }
    const m = vb ? vb[2] * .06 : 0, frame = vb ? [vb[0] - m, vb[1] - m, vb[2] + 2*m, vb[3] + 2*m] : null;
    const clipRect = (pts, r) => { let out = pts;
      for (const [k, lim, keep] of [[0, r[0], 1], [0, r[0] + r[2], -1], [1, r[1], 1], [1, r[1] + r[3], -1]]){
        const inp = out; out = []; if (!inp.length) break;
        for (let i = 0; i < inp.length; i++){ const a = inp[i], b = inp[(i + 1) % inp.length], ia = (a[k] - lim) * keep >= 0, ib = (b[k] - lim) * keep >= 0;
          if (ia) out.push(a); if (ia !== ib){ const u = (lim - a[k]) / (b[k] - a[k]); out.push([a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u]); } } }
      return out; };
    const rectAt = R => { let q = on(PZ(base), rectUV(x0 - R, y0 - R, x1 + R, y1 + R)).map(v => P(...v)); return frame ? clipRect(q, frame) : q; };
    // the horizon: the ground ends 1.1 set-widths behind the set's middle, as seen from this camera; in an orthographic view
    // that is a level line across the frame (y_h). Above it: sky (clear blue, paler towards the horizon). Never below.
    let yh = -1e9;
    if (vb){ const c = cam.at(t), V = camBasis(c.yaw, Math.max(.5, Math.min(89.5, c.pitch))).V, n = Math.hypot(V[0], V[1]) || 1;
      yh = liftHorizon(P(W.center[0] - V[0] / n * w.D * 1.1, W.center[1] - V[1] / n * w.D * 1.1, base)[1], vb, frame); }
    let sky = '';
    const SK = W.env ? W.env.sky : SKY, HZ = W.env ? W.env.haze : HAZE;   // the env's sky (src/env), else the fixed one
    if (vb){ const top = frame[1], hz = Math.max(top + 1, yh);
      sky = `<defs><linearGradient id="pm-sky" gradientUnits="userSpaceOnUse" x1="0" y1="${f(top)}" x2="0" y2="${f(hz)}"><stop offset="0" stop-color="${SK[0]}"/><stop offset="1" stop-color="${SK[1]}"/></linearGradient></defs>`
        + `<rect x="${f(frame[0])}" y="${f(frame[1])}" width="${f(frame[2])}" height="${f(frame[3])}" fill="${window.__SKY_PROBE ? '#ff00ff' : 'url(#pm-sky)'}"/>`;
      if (W.env && !window.__SKY_PROBE) sky += W.env.skyExtra(W.env.frameCtx(W, cam, t), yh);
      if (W.backdrop) sky += W.backdrop.draw({ frame, yh, c: cam.at(t), t, E: W.env }); }   // hills, a skyline... on the horizon   // __SKY_PROBE: tests paint the sky magenta
    window.__HORIZON = vb ? { y: yh, vb } : null;
    if (window.__WORLD_OFF) return { sky, world: '' };
    // the set's outline pulled in a little: the world covers the board's rim and kerb (no seam, no rounded corner)
    const rim = W.set.clip || boardTop(x0, y0, x1, y1, base, 10), cx = avg(rim), inner = rim.map(p => add3(p, mul3(norm(sub([cx[0], cx[1], p[2]], p)), 3)));
    const fy = vb ? Math.max(frame[1], Math.min(frame[1] + frame[3], yh)) : 0;
    const outer = frame ? [[frame[0], fy], [frame[0] + frame[2], fy], [frame[0] + frame[2], frame[1] + frame[3]], [frame[0], frame[1] + frame[3]]] : rectAt(w.E);
    let g = '';
    if (!window.__WORLD_PLAIN){
      try { g += w.def.draw(w.info, {}, ctx) || ''; } catch (e) { noteErr('world ground: ' + e.message); }
      for (const r of w.roads){ try { const b = r.def.build(Object.assign({}, r.params, { length: r.params.length + 4 * w.E }), Object.assign({}, r.state), ctx) || {};
        g += (b.parts || []).filter(Boolean).map(q => q.svg).join(''); } catch (e) {} }
    } else { const q = rectAt(w.E); if (q.length > 2) g += `<path d="${sp(q)}" fill="${mix(w.info.params.color || '#a9cf86', '#ffffff', .1)}"/>`; }
    let haze = '';
    if (vb && yh > frame[1] && yh < frame[1] + frame[3]){ const H = frame[3], a0 = yh - H * .015, a1 = yh + H * .04;   // a thin strip at the horizon itself
      haze = `<defs><linearGradient id="pm-haze" gradientUnits="userSpaceOnUse" x1="0" y1="${f(a0)}" x2="0" y2="${f(a1)}"><stop offset="0" stop-color="${HZ}" stop-opacity="0"/>`
        + `<stop offset=".3" stop-color="${HZ}" stop-opacity=".9"/><stop offset="1" stop-color="${HZ}" stop-opacity="0"/></linearGradient></defs>`
        + `<rect x="${f(frame[0])}" y="${f(a0)}" width="${f(frame[2])}" height="${f(a1 - a0)}" fill="url(#pm-haze)"/>`; }
    if (window.__WORLD_PROBE){ const q = rectAt(w.E); g = q.length > 2 ? `<path d="${sp(q)}" fill="#00ffff"/>` : ''; haze = ''; }   // tests paint the carried-on ground cyan
    return { sky, world: `<clipPath id="pm-world-clip"><path d="${sp(outer)}${pd(inner)}" clip-rule="evenodd"/></clipPath><g clip-path="url(#pm-world-clip)">${g}</g>${haze}` };
  }

  function drawScene(W, st, cams){
    const t = st.t, F = W.at(t), ctx = ctxOf(W, t), base = W.base, [x0, y0, x1, y1] = W.bounds;
    const clip = W.set.clip || boardTop(x0, y0, x1, y1, base, 10);
    let ground = ''; try { ground = W.set.drawGround(ctx) || ''; } catch (e) { noteErr('ground: ' + e.message); }
    const parts = [], shadows = [];
    for (const inst of Object.values(W.props)){
      let b; try { b = film.placedBuild(W, F, inst, ctx); } catch (e) { noteErr(`${inst.id}: ${e.message}`); continue; }
      if (!b) continue;                                              // in someone's hand
      if (W.env) b = W.env.prop(inst, b, { t, base });               // wind sways trees
      (b.parts || []).forEach((p, k) => parts.push(Object.assign({}, p, { key: inst.id + '#' + (p.id || k), cut: !!(inst.cutaway || p.cutaway), cutStub: p.cut && typeof p.cut === 'object' ? p.cut : null, owner: inst.id })));
      const sp = b.shadowPts || [];
      if (sp.length) for (const g of (Array.isArray(sp[0][0]) ? sp : [sp])) shadows.push(Object.assign(g.slice(), { owner: inst.id }));
    }
    for (const a of Object.values(W.actors)){
      const p = F.poses[a.id]; if (p.off || p.fade < .01) continue;
      let d; try { d = a.ch.draw(p, ctx); } catch (e) { noteErr(`${a.id}: ${e.message}`); continue; }
      parts.push({ id: a.id, key: a.id, box: d.box, svg: p.fade < 1 ? `<g opacity="${f(p.fade)}">${d.svg}</g>` : d.svg, actor: true });
      if (d.shadowPts && p.fade > .5) shadows.push(d.shadowPts);
    }
    const alone = (s, q) => { const r = W.env ? W.env.solo(s, W, t, cams[st.shot], q) : s; return W._style ? W._style.svg(r, st) : r; };      // graded + styled as in the full frame
    if (window.__SOLO) return alone(byDepth(parts.filter(p => p.actor && p.id === window.__SOLO)), { actor: true, id: window.__SOLO });   // one actor alone (the measured face check)
    if (window.__SOLOPROP) return alone(byDepth(parts.filter(p => p.owner === window.__SOLOPROP && !/steam\d*$/.test(p.key))), parts.find(p => p.owner === window.__SOLOPROP) || {});   // one prop alone (how much of it shows)
    for (const it of F.items) parts.push({ key: 'item', box: [add3(it.at, [-2, -2, -2]), add3(it.at, [2, 2, 2])], svg: it.draw(it.at, it.h || 0) });
    const cam = cams[st.shot], hide = cam ? cutawayHides(W, cam, t, parts) : new Set();
    if (cam){
      const c = cam.at(t), V = camBasis(c.yaw, Math.max(.5, Math.min(89.5, c.pitch))).V, near = dot(V, c.c) + 2.5 * c.e + 12;
      for (const p of parts){
        if (p.box && !p.flat && dot(V, boxMid(p.box)) > near) hide.add(p.key);        // an orthographic camera sees forever: a near plane
        if (p.cut && p.normal){ const k = (p.normal[0] * V[0] + p.normal[1] * V[1]) / (Math.hypot(V[0], V[1]) || 1); if (k > .2) hide.add(p.key); }   // a wall facing the camera
      } }
    for (const id of st.hide) for (const p of parts) if (p.owner === id || p.id === id || p.key === id) hide.add(p.key);
    // a prop the camera cheats out (`hide:`) takes its cast shadow with it: bed2's shadow lay on empty grass in demo-cams'
    // rex_low (hand edit 10.5 s) after the planter itself was hidden (docs/gaps.md S33)
    for (let i = shadows.length - 1; i >= 0; i--) if (shadows[i].owner && st.hide.has(shadows[i].owner)) shadows.splice(i, 1);
    // a prop's steam goes with its body: the kettle was hidden from the cat's low camera while its steam was still drawn, on
    // nothing (tea 19.25-19.75 s, cam:cat, after the a6768e4 restage; docs/gaps.md P63)
    for (const p of parts) if (/steam\d*$/.test(p.key) && hide.has(p.owner + '#' + p.owner)) hide.add(p.key);
    // steam: each puff sorts in depth, so a body in front covers it; a puff in front of a face is not drawn (tea: the steam
    // rose through the cat's face). Judged per puff on its own small box, not on one box round the whole plume, which hid the
    // steam whenever anyone stood near the kettle (12-16 s, under "Nearly ready.")
    const scr = b => { const c = []; for (const x of [b[0][0], b[1][0]]) for (const y of [b[0][1], b[1][1]]) for (const z of [b[0][2], b[1][2]]) c.push(P(x, y, z));
      return [Math.min(...c.map(q => q[0])), Math.min(...c.map(q => q[1])), Math.max(...c.map(q => q[0])), Math.max(...c.map(q => q[1]))]; };
    const faces = Object.keys(W.actors).filter(id => !F.poses[id].off).map(id => { const fp = film.facePoints(W, id, t), pp = fp.map(q => P(...q)), m = film.extent(W, id);
      const r = Math.max(4, W.actors[id].H * .08);
      return { box: [Math.min(...pp.map(q => q[0])) - r, Math.min(...pp.map(q => q[1])) - r, Math.max(...pp.map(q => q[0])) + r, Math.max(...pp.map(q => q[1])) + r], d: depthOf(W.pos(id, t, .87)) }; });
    window.__FACEBOXES = faces;
    for (const p of parts) if (/steam\d*$/.test(p.key) && p.box){ const s2 = scr(p.box), d = depthOf(boxMid(p.box));
      if (faces.some(f => f.box[0] < s2[2] && f.box[2] > s2[0] && f.box[1] < s2[3] && f.box[3] > s2[1] && d > f.d)) hide.add(p.key); }
    if (window.__NOSTEAM) for (const p of parts) if (/steam\d*$/.test(p.key)) hide.add(p.key);     // the tests draw a frame without steam to measure it
    for (const id of (window.__HIDEPROPS || [])) for (const p of parts) if (p.owner === id) hide.add(p.key);   // ... or without a prop, to see how much of it shows
    if ((window.__DROPSHADOWS || []).length){ const d = new Set(window.__DROPSHADOWS); for (let i = shadows.length - 1; i >= 0; i--) if (d.has(shadows[i].owner)) shadows.splice(i, 1); }   // the tests draw a frame without a prop's shadow
    let flats = '';
    const shown = [];
    for (const p of parts){
      let q = p;
      if (hide.has(p.key)){ if (!p.cutStub) continue; q = Object.assign({ key: p.key }, p.cutStub); }   // a hidden wall leaves its stub
      if (q.flat) flats += q.svg; else shown.push(q);
    }
    const world = worldAround(W, cam, t);
    // a small thing standing on another prop (the kettle on the counter) sorts as above it: its box starts at the top it
    // stands on, so the depth sort separates them on height (otherwise, from low and side on, the counter was drawn over
    // the kettle and only its steam showed)
    const ext = new Map(); for (const p of shown) if (p.owner && p.box && !p.actor){ const e = ext.get(p.owner) || [1e9, 1e9, -1e9, -1e9];
      ext.set(p.owner, [Math.min(e[0], p.box[0][0]), Math.min(e[1], p.box[0][1]), Math.max(e[2], p.box[1][0]), Math.max(e[3], p.box[1][1])]); }
    const small = id => { const e = ext.get(id); return e && Math.max(e[2] - e[0], e[3] - e[1]) < 30; };
    for (let i = 0; i < shown.length; i++){ const p = shown[i]; if (!p.box || p.actor || !small(p.owner)) continue;
      const host = shown.filter(q => q.box && q.owner && q.owner !== p.owner && !q.actor && !small(q.owner) && q.box[0][0] < p.box[1][0] && q.box[1][0] > p.box[0][0]
        && q.box[0][1] < p.box[1][1] && q.box[1][1] > p.box[0][1] && p.box[0][2] > q.box[0][2] + 2 && p.box[0][2] <= q.box[1][2] + .5);   // resting on it (its top, or under its backsplash)
      if (host.length){ const top = Math.max(...host.map(q => q.box[1][2])), up = top - p.box[0][2];   // lifted whole, keeping its height (a squashed box sorted the mug over the kettle behind it)
        if (up > 0) shown[i] = Object.assign({}, p, { box: [[p.box[0][0], p.box[0][1], top], [p.box[1][0], p.box[1][1], p.box[1][2] + up]] }); } }
    window.__SHOWN = shown.map(p => p.key); window.__SHOWNP = shown;        // what this frame draws (the tests read it)
    const core = id => { const q = F.poses[id], a = W.actors[id]; if (!q || !a) return null; const r = Math.max(2, film.extent(W, id).W * .6);   // the body itself, not a reaching arm
      return { box: [[q.x - r, q.y - r, W.base + (q.alt || 0)], [q.x + r, q.y + r, W.base + (q.alt || 0) + a.H]] }; };
    // the seat someone sits on, and whether they face the camera (street-corner 18.5 s, round 9: Sam seated at the bench's
    // far end, the bench drawn over him; one bench part with no axis between it and him, so the tie went to the box middles)
    const Vc = cam ? (c => camBasis(c.yaw, Math.max(.5, Math.min(89.5, c.pitch))).V)(cam.at(t)) : null;
    const seat = id => { const q = F.poses[id]; if (!Vc || !q || (q.sit || 0) <= .5) return null;
      const s = [...W.steps].reverse().find(s => s.who === id && s.r.do === 'sit' && s.start <= t && !W.steps.some(x => x.who === id && x.r.do === 'stand' && x.start > s.start && x.start <= t));
      const on = s && String((s.params || {}).on || '').split('.')[0]; if (!on) return null;
      return { owner: on, front: Math.cos(q.h || 0) * Vc[0] + Math.sin(q.h || 0) * Vc[1] > 0 }; };
    const order = depthOrder(shown, core, seat); window.__ORDER = order.map(p => p.key);
    if (window.__IDBUF) return idBuffer(order, window.__IDBUF);   // the judge's id pass (bin/film_judge.py): flat colours, no grade
    if (W.env) return W.env.compose({ W, t, cam, sky: world.sky, ground, world: world.world, flats, shadows, clip, order });   // src/env/_env.js
    return world.sky + ground + world.world + flats + `<g opacity=".85">${shadows.map(g => PM.draw.castShadow(g, base, clip)).join('')}</g>` + order.map(p => p.svg).join('');
  }
  // the judge's id pass (bin/film_judge.py, src/checks/judge_*.py): each actor and prop drawn in one flat colour of its own
  // (no ink filter, no grade, no antialiasing), each face's features in a second colour, so what is on screen is read per
  // pixel. Colour: R = 1 + the object's index in window.__IDKEYS, G 128 for a body or prop, 200 for a face, B 77.
  // mode: full (as drawn), faces (only the faces' features, nothing in front), props (no actors), solo (one actor alone)
  function idBuffer(order, o){
    const keys = window.__IDKEYS = window.__IDKEYS || [], idx = k => { let i = keys.indexOf(k); if (i < 0){ keys.push(k); i = keys.length - 1; } return i + 1; };
    const own = p => p.actor ? p.id : (p.owner || p.key);
    const col = (i, g) => `rgb(${i},${g},77)`;
    const ps = order.filter(p => o.mode === 'props' ? !p.actor : o.mode === 'solo' ? p.actor && p.id === o.id : true);
    return ps.map(p => { const i = idx(own(p)); return `<g class="pmid${o.mode === 'faces' ? ' pmfo' : ''}" style="--c:${col(i, 128)};--f:${col(i, 200)}">${p.svg}</g>`; }).join('');
  }
  // the draw order: the core's depth sort, then a repair for small things side by side (the kettle and the mug on the
  // counter): the core's comparator is not transitive, so two of them overlapping on screen could come out in the wrong
  // order depending on what else was in the frame (docs/gaps.md P20). Only those pairs are moved: a global re-sort drew the
  // bus shelter over the person sitting in it (the suite at a4103e9)
  function depthOrder(parts, core = () => null, seat = () => null){
    const out = parts.filter(Boolean).sort((p, q) => sepOrder(p, q) || (depthOf(p.at || boxMid(p.box)) - depthOf(q.at || boxMid(q.box))));
    const ext = new Map(); for (const p of out) if (p.owner && p.box && !p.actor){ const e = ext.get(p.owner) || [1e9, 1e9, -1e9, -1e9];
      ext.set(p.owner, [Math.min(e[0], p.box[0][0]), Math.min(e[1], p.box[0][1]), Math.max(e[2], p.box[1][0]), Math.max(e[3], p.box[1][1])]); }
    const small = p => p.box && !p.actor && p.owner && (e => e && Math.max(e[2] - e[0], e[3] - e[1]) < 30)(ext.get(p.owner));
    const scr = b => { const c = []; for (const x of [b[0][0], b[1][0]]) for (const y of [b[0][1], b[1][1]]) for (const z of [b[0][2], b[1][2]]) c.push(P(x, y, z));
      return [Math.min(...c.map(q => q[0])), Math.min(...c.map(q => q[1])), Math.max(...c.map(q => q[0])), Math.max(...c.map(q => q[1]))]; };
    const sm = out.filter(small), sb = new Map(sm.map(p => [p, scr(p.box)]));
    for (let pass = 0; pass < 4; pass++){ let moved = false;
      for (const a of sm) for (const b of sm){ if (a === b || a.owner === b.owner) continue; const A = sb.get(a), B = sb.get(b);
        if (!(A[0] < B[2] && A[2] > B[0] && A[1] < B[3] && A[3] > B[1]) || sepOrder(a, b) >= 0) continue;   // a belongs before b
        const ia = out.indexOf(a), ib = out.indexOf(b); if (ia < ib) continue;
        out.splice(ia, 1); out.splice(out.indexOf(b), 0, a); moved = true; }
      if (!moved) break; }
    // then each person or animal against the props it overlaps on screen: when the two are apart along an axis, the person
    // is placed after every prop behind them and before every prop in front (tea 10 s: Nana behind the counter was drawn
    // over its worktop). Only the person moves, so a prop that holds someone (the bus shelter, with no axis between them)
    // keeps the core's order
    const acts = out.filter(p => p.actor && p.box), props = out.filter(p => !p.actor && p.box && p.owner), ab = new Map([...acts, ...props].map(p => [p, scr(p.box)]));
    // A seated person against the seat they sit on, when no axis parts them: after it when they face the camera (the seat
    // is under and behind them), before it when they face away (its back hides theirs). Without this the tie went to the
    // box middles: Sam at the bench's far end drew under the whole bench (street-corner 18.5 s, round 9)
    for (const a of acts){ const A = ab.get(a), after = [], before = [], st = a.id != null ? seat(a.id) : null;
      for (const q of props){ const B = ab.get(q); if (!(A[0] < B[2] && A[2] > B[0] && A[1] < B[3] && A[3] > B[1])) continue;
        let o = (c => c ? sepOrder(c, q) : 0)(core(a.id)) || sepOrder(a, q);   // judged by the body itself (a reaching arm's box overlaps the counter: Nana, tea 8-16 s)
        if (!o && st && q.owner === st.owner && q.box[1][2] <= a.box[1][2]) o = st.front ? 1 : -1;
        if (o < 0) before.push(q); else if (o > 0) after.push(q); }
      if (!before.length && !after.length) continue;
      const ia = out.indexOf(a), lo0 = Math.max(-1, ...after.map(q => out.indexOf(q))), hi0 = before.length ? Math.min(...before.map(q => out.indexOf(q))) : out.length;
      if (ia > lo0 && ia < hi0) continue;                                     // already in a right place: leave it (the shelter that holds Ana keeps its order)
      out.splice(ia, 1);
      const lo = Math.max(-1, ...after.map(q => out.indexOf(q))), hi = before.length ? Math.min(...before.map(q => out.indexOf(q))) : out.length;
      out.splice(ia >= hi0 ? hi : (lo < hi ? lo + 1 : hi), 0, a); }          // the least move; in a conflict, before what is in front of them (it hides them)
    return out;
  }
  // a prop as the frame draws it at F (W.at(t)): null while in someone's hand, at its new place once put down or driven.
  // The automatic edit judges its shots on these same parts (a mug put on the counter was judged at the table: docs/gaps.md P39)
  film.placedBuild = (W, F, inst, ctx) => { if (F.taken[inst.id] && !F.moved[inst.id]) return null;
    const mv = F.moved[inst.id], pl = F.place[inst.id] || (mv && { at: [mv[0], mv[1]], h: (inst.h || 0) * DEG, z: mv[2] - W.base });
    return buildPlaced(inst, F.states[inst.id], ctx, pl); };
  // a prop moved by an action (drive): rebuilt at its new place when the set can (inst.place), else shifted on screen
  function buildPlaced(inst, state, ctx, pl){
    if (!pl) return inst.build(state, ctx);
    if (inst.place) return inst.place(pl.at, pl.h).build(state, ctx);
    if (inst.def && inst.params){ const r = inst.def.build(Object.assign({}, inst.params, { at: pl.at, h: pl.h / DEG }, pl.z != null ? { z: pl.z } : {}), Object.assign({}, inst.def.state || {}, state), Object.assign({ base: W_base(ctx) }, ctx)) || {};
      let sh = r.shadowPts || []; if (sh.length && typeof sh[0][0] === 'number') sh = [sh]; return { parts: (r.parts || []).filter(Boolean), shadowPts: sh }; }
    const dx = pl.at[0] - inst.at[0], dy = pl.at[1] - inst.at[1], b = inst.build(state, ctx);
    const o = P(0, 0, 0), q = P(dx, dy, 0), tr = `translate(${f(q[0] - o[0])} ${f(q[1] - o[1])})`;
    const mv = bx => [add3(bx[0], [dx, dy, 0]), add3(bx[1], [dx, dy, 0])];
    return { parts: (b.parts || []).map(p => Object.assign({}, p, { box: p.box && mv(p.box), svg: `<g transform="${tr}">${p.svg}</g>` })),
             shadowPts: (b.shadowPts || []).map(g => Array.isArray(g[0]) ? g.map(v => add3(v, [dx, dy, 0])) : add3(g, [dx, dy, 0])) };
  }
  const W_base = ctx => ctx.base;
  const noteErr = m => { const d = document.documentElement.dataset; if (!(d.errors || '').includes(m)) d.errors = (d.errors || '') + ' ' + m + ';'; };

  /* ---------- overlays: speech bubbles, captions (screen pixels, house style) ---------- */
  const OVER_CSS = `#pm-over{position:fixed;inset:0;pointer-events:none;z-index:4;font:700 30px/1.25 "PM Sans","Avenir Next","Trebuchet MS",system-ui,sans-serif;color:#231e16}
    .pm-b{position:absolute;white-space:nowrap;background:#fffaf0;border:3px solid #231e16;border-radius:26px;padding:14px 24px;box-shadow:5px 5px 0 #231e16}
    .pm-b b{display:block;font-size:.62em;letter-spacing:.08em;color:#8e6236;margin-bottom:2px}
    .pm-tail{position:absolute;width:0;height:0}
    #pm-cap{position:absolute;left:50%;bottom:54px;transform:translateX(-50%);max-width:78%;text-align:center;background:#231e16;color:#fff4d6;
      border-radius:14px;padding:10px 26px;font-size:32px}`;
  let measureCtx = null;
  const textWidth = (text, px) => { if (!measureCtx) measureCtx = document.createElement('canvas').getContext('2d');
    measureCtx.font = `700 ${px}px "PM Sans","Avenir Next","Trebuchet MS",system-ui,sans-serif`; return measureCtx.measureText(text).width; };
  // wrap a line to a width (px), measured with the bubble's own font
  function wrap(text, px, maxW){ const out = []; let cur = '';
    for (const w of text.split(/\s+/)){ const t = cur ? cur + ' ' + w : w; if (cur && textWidth(t, px) > maxW){ out.push(cur); cur = w; } else cur = t; }
    if (cur) out.push(cur); return out; }
  function overlay(W, st, vb, VW, VH, spec, tLine){   // tLine: the frame's own time (a look on twos hands st at the held drawing's time)
    let el = document.getElementById('pm-over');
    if (!el){ const css = document.createElement('style'); css.textContent = OVER_CSS; document.head.appendChild(css);
      el = document.createElement('div'); el.id = 'pm-over'; document.body.appendChild(el); }
    const t = st.t, tl = tLine == null ? t : tLine, lines = W.lines.filter(l => tl >= l.t0 && tl < l.t1),   // a line's bubble from its first frame (V3)
      px = Math.round(40 * Math.min(VW, VH * 16/9) / 1920 * (VW < VH ? 1.6 : 1));   // 40 px at 1080p: capitals about 28 px tall, at any camera distance
    const toPx0 = q => [(q[0] - vb[0]) / vb[2] * VW, (q[1] - vb[1]) / vb[3] * VH];
    const toPx = !window.__ROLL || !film.rollPx ? toPx0 : q => film.rollPx(window.__ROLL, VW, VH, toPx0(q));   // a rolled picture (src/camfx/roll.js)
    // every face on screen as a circle (centre, radius in px): bubbles must not cover any of them
    const faces = Object.values(W.actors).filter(a => !W.pose(a.id, t).off).map(a => {
      const c = W.pos(a.id, t, .87), o = toPx(P(...c)), u = toPx(P(c[0], c[1], c[2] + a.H * .15));
      return { id: a.id, o, r: Math.hypot(u[0] - o[0], u[1] - o[1]) * 1.5 + 12 }; });
    const hitsFace = (x, y, w, h) => faces.some(fc => { const cx = clamp(fc.o[0], x, x + w), cy = clamp(fc.o[1], y, y + h); return Math.hypot(cx - fc.o[0], cy - fc.o[1]) < fc.r; });
    const placed = [];
    let html = '';
    if (spec.bubbles !== false) for (const l of lines){
      const fc = faces.find(x => x.id === l.who); if (!fc) continue;
      const k = 1, pad = 24, m = 24;                  // a bubble is there or not: never half see-through
      const onFrame = fc.o[0] > 0 && fc.o[0] < VW && fc.o[1] > 0 && fc.o[1] < VH;
      const rows = wrap(l.text, px, Math.min(VW * .4, 760)), tw = Math.max(...rows.map(r => textWidth(r, px)));
      const w = Math.ceil(tw) + 2 * pad + 6, h = rows.length * Math.round(px * 1.25) + 28 + (onFrame ? 0 : Math.round(px * .7));
      const others = faces.filter(x => x.id !== l.who), away = others.length && others[0].o[0] > fc.o[0] ? -1 : 1, g = fc.r + 26;
      const cand = [[fc.o[0] + away * 20 - (away < 0 ? w : 0), fc.o[1] - g - h], [fc.o[0] - (away > 0 ? 0 : w) - 20 * away + 0, fc.o[1] - g - h],
                    [fc.o[0] + away * g - (away < 0 ? w : 0), fc.o[1] - h * .6], [fc.o[0] - away * g - (away > 0 ? w : 0), fc.o[1] - h * .6],
                    [m, m], [VW - m - w, m], [m, VH - m - h], [VW - m - w, VH - m - h]];
      // the tail a placement would need: a short wedge to the face from the bubble's edge that faces it (gaps C10)
      const mouth = toPx(P(...W.pos(l.who, t, .8))), f = fc.o, B = 14, TAIL_MAX = 210 * Math.min(VW, VH) / 1080;
      const tailOf = (bx, by) => {
        const ox = f[0] < bx ? bx - f[0] : f[0] > bx + w ? f[0] - bx - w : 0, oy = f[1] < by ? by - f[1] : f[1] > by + h ? f[1] - by - h : 0;
        let ex, ey, b1, b2, c1, c2;                  // base mid point, base ends, and the short stroke that hides the bubble's border there
        if (ox > oy){ const s = f[0] < bx ? 1 : -1; ex = f[0] < bx ? bx + 3 : bx + w - 3; ey = clamp(mouth[1], by + 22, by + h - 22);
          b1 = [ex, ey - B]; b2 = [ex, ey + B]; c1 = [ex + 1.5 * s, ey - B + 3]; c2 = [ex + 1.5 * s, ey + B - 3]; }
        else { const s = f[1] > by + h ? -1 : 1; ex = clamp(mouth[0], bx + 28, bx + w - 28); ey = f[1] > by + h ? by + h - 3 : by + 3;
          b1 = [ex - B, ey]; b2 = [ex + B, ey]; c1 = [ex - B + 3, ey + 1.5 * s]; c2 = [ex + B - 3, ey + 1.5 * s]; }
        const dx = ex - f[0], dy = ey - f[1], dl = Math.hypot(dx, dy) || 1, edge = fc.r * .62;   // stop at the face's edge
        const tip = [f[0] + dx / dl * edge, f[1] + dy / dl * edge];
        return { ox, oy, b1, b2, c1, c2, tip, len: Math.hypot(tip[0] - ex, tip[1] - ey) }; };
      // an on-screen speaker gets a tail, so the bubble sits near enough for one (gaps G8): the first clear placement whose
      // tail is short wins; then placements round the face, nearest first; a name instead of a tail only when none is clear
      const ring = [];
      if (onFrame) for (const gg of [g, g + 60, g + 130]) for (let k2 = 0; k2 < 16; k2++){ const a = k2 / 16 * 2 * Math.PI, cx = fc.o[0] + Math.cos(a) * (gg + w / 2), cy = fc.o[1] + Math.sin(a) * (gg + h / 2);
        ring.push([cx - w / 2, cy - h / 2]); }
      let best = null, clear = null;
      for (const [x0, y0] of [...cand, ...ring]){ const x = clamp(x0, m, VW - m - w), y = clamp(y0, m, VH - m - h);
        const bad = hitsFace(x, y, w, h) || placed.some(b => x < b[0] + b[2] && b[0] < x + w && y < b[1] + b[3] && b[1] < y + h);
        if (!bad && !clear) clear = [x, y];
        if (!bad && (!onFrame || tailOf(x, y).len <= TAIL_MAX)){ best = [x, y]; break; } }
      if (!best) best = clear || [clamp(cand[0][0], m, VW - m - w), clamp(cand[0][1], m, VH - m - h)];
      let [bx, by] = best, hh = h, tail = '';
      if (onFrame){
        const T = tailOf(bx, by), { b1, b2, c1, c2, tip, len } = T;
        if (T.ox || T.oy){
          if (len > 220 * Math.min(VW, VH) / 1080){               // no clear placement near enough for a tail: name the speaker instead
            hh = h + Math.round(px * .7); by = clamp(by, m, VH - m - hh); }
          else if (len > 14){ const r = v => v.toFixed(0);
            tail = `<svg class="pm-tail" data-who="${esc(l.who)}" style="left:0;top:0;width:${VW}px;height:${VH}px;opacity:${k.toFixed(3)}" viewBox="0 0 ${VW} ${VH}">
          <path d="M${r(b1[0])} ${r(b1[1])} L${r(tip[0])} ${r(tip[1])} L${r(b2[0])} ${r(b2[1])}" fill="#fffaf0" stroke="#231e16" stroke-width="3" stroke-linejoin="round"/>
          <path d="M${r(c1[0])} ${r(c1[1])} L${r(c2[0])} ${r(c2[1])}" stroke="#fffaf0" stroke-width="5"/></svg>`; }
        }
      }
      const named = !onFrame || hh > h;
      placed.push([bx, by, w, hh]);
      if (W._style && W._style.chrome && typeof W._style.chrome.bubble === 'function'){
        html += W._style.chrome.bubble(l, { bx, by, w, h: hh, px, rows, named, onFrame, tail: onFrame ? tailOf(bx, by) : null, VW, VH, esc }, W._style.params);
      } else {
        html += `<div class="pm-b" data-who="${esc(l.who)}" style="left:${bx.toFixed(0)}px;top:${by.toFixed(0)}px;font-size:${px}px;opacity:${k.toFixed(3)}">${named ? `<b>${esc(l.name)}</b>` : ''}${rows.map(esc).join('<br>')}</div>` + tail;
      }
    }
    if (spec.captions && lines.length){
      if (W._style && W._style.chrome && typeof W._style.chrome.caption === 'function'){
        html += W._style.chrome.caption(lines, { px, VW, VH, esc }, W._style.params);
      } else {
        html += `<div id="pm-cap" style="font-size:${Math.round(px * 1.05)}px">${lines.map(l => `${esc(l.name)}: ${esc(l.text)}`).join('<br>')}</div>`;
      }
    }
    window.__BUBBLES = placed.map(b => b.map(v => +v.toFixed(1)));
    window.__FACES = faces.map(f => ({ id: f.id, x: +f.o[0].toFixed(1), y: +f.o[1].toFixed(1), r: +f.r.toFixed(1) }));
    if (el._html !== html){ el._html = html; el.innerHTML = html; }
  }
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);

  /* ---------- compile + boot ---------- */
  PM.compile = function(spec){
    const PR = PM.prof && PM.prof(), T = () => PR && performance.now(), tk = (k, t0) => { if (PR) PM.profTick(PR, 'compile: ' + k, t0); };   // FILM_PROFILE (docs/gaps.md P-B4)
    let t0 = T();
    if (PM.Marks) spec = PM.Marks.rewrite(spec);                     // mark.A -> the place it stands for (src/marks); no marks: unchanged
    // planned twice when someone follows: a follower's track is only known once everyone is planned, so the second pass
    // plans the others' walks round where the follower really is (a dog left standing in front of the bakery)
    const plan = prior => { const problems = [], prob = (path, msg, tier) => problems.push(tier ? { path, msg, tier } : { path, msg });   // tier: lint, sim or shot when the raiser knows it (bin/film gate; docs/gaps.md M6)
      const W = buildWorld(spec, prob); W._prior = prior;
      planAction(W, spec, prob, () => problems.filter(p => p.path[0] === 'action' && typeof p.path[1] === 'number').map(p => p.path[1]));
      return { W, problems, prob }; };
    let P1 = plan(null);
    const prior = {}; for (const s of P1.W.steps) if (s.def.finish && s.plan && s.plan.X) prior[s.i] = s.plan;
    if (Object.keys(prior).length) P1 = plan(prior);
    const { W, problems, prob } = P1;
    tk('plan (world + action, twice with a follower)', t0); t0 = T();
    meaningChecks(W, prob);
    if (PM.Marks) PM.Marks.check(W, spec, prob);                    // more actors on a mark at once than it holds
    tk('meaning checks', t0); t0 = T();
    const cams = buildCameras(W, spec, prob);
    for (const s of W.steps) if (s.def.after){ try { s.def.after(s.plan, Object.assign(Object.create(W), { cams, step: s })); } catch (e) { prob(s.path, `${s.label}: ${e.message}`, e.tier); } }
    W._memo.clear();
    tk('cameras', t0); t0 = T();
    if (PM.life) PM.life.prepare(W, spec, prob);   // src/life/_life.js: nothing when no one has life
    tk('life', t0); t0 = T();
    const edits = {}, explain = {};
    const given = spec.edits || { cut: 'auto' };
    // the edit cache (bin/film Page, docs/gaps.md P-B4): the automatic edits of this very page (its sha256: every src file
    // and the film's spec) and viewport, stored by an earlier load. A hit replays the cameras each edit made, in the
    // order it made them (the film's camera list is the same), and takes its cut and explain rows instead of judging again
    const EC = window.__EDIT_CACHE || null, rec = { edits: {}, flags: {} };
    let recOk = true;
    for (const [name, e0] of Object.entries(given)){
      // a hand edit is a pin per row, judged by the same rules and adjusted within the author's intent where a shot fails
      // (src/cameras/_adjust.js); a row [t, camera, {exact: true}] is kept as written (lane hand)
      const hand = Array.isArray(e0) && e0.length && e0.every((row, i) => Array.isArray(row) && typeof row[0] === 'number' && cams[row[1]] && (row.length === 2 || (row.length === 3 && row[2] && typeof row[2] === 'object' && !Array.isArray(row[2]) && Object.keys(row[2]).every(k => ['blend', 'exact'].includes(k)))));
      const rows = hand ? e0.slice().sort((a, b) => a[0] - b[0]) : null;
      const e = hand && rows[0][0] < 1e-6 && rows.every((r, i) => !i || r[0] > rows[i - 1][0] + 1e-6) ? { auto: true, hand: true, pin: rows.map((r, i) => Object.assign({ at: r[0], to: i + 1 < rows.length ? rows[i + 1][0] : W.duration, camera: r[1] }, r[2] || {})) } : e0;
      if (e === 'auto' || (e && !Array.isArray(e) && typeof e === 'object')){
        const opts = e === 'auto' ? {} : e, hit = EC && EC.edits && EC.edits[name];
        if (hit){ for (const [cn, preset, params] of hit.cams){ const c = PM.film.makeCamera(W, cn, preset, params); c.auto = true; cams[cn] = c; }
          PM.autoEdit.builtAt = PM.autoEdit.builtFor(W); edits[name] = hit.edit; explain[name] = hit.explain; continue; }
        try { const r = PM.autoEdit(W, cams, opts); edits[name] = r.edit; explain[name] = r.explain; rec.edits[name] = { edit: r.edit, explain: r.explain, cams: r.madeCams }; }
        catch (err) { recOk = false; prob(['edits', name, ...(err.path || [])], `edit ${name}: ${err.message}`, err.tier); }
      } else if (Array.isArray(e)){
        const ok = e.every((row, i) => { if (!Array.isArray(row) || !(row.length === 2 || row.length === 3 && row[2] && typeof row[2] === 'object' && !Array.isArray(row[2])) || typeof row[0] !== 'number'){ prob(['edits', name, i], `edit ${name}[${i}]: write [seconds, camera] or [seconds, camera, {blend: seconds}]`, 'lint'); return false; }
          if (!cams[row[1]]){ prob(['edits', name, i], `edit ${name}[${i}]: no camera '${row[1]}' (cameras: ${Object.keys(cams).join(', ')})`, 'lint'); return false; } return true; });
        if (ok) edits[name] = e.slice().sort((a, b) => a[0] - b[0]);
      } else prob(['edits', name], `edit ${name}: write auto, {auto: true, seed: 1}, or a list of [seconds, camera]`, 'lint');
    }
    // the edit's own marks on the cameras it made (which ones the search grid made, opened up, varied), as after a fresh run
    if (EC && EC.flags) for (const [cn, f] of Object.entries(EC.flags)) if (cams[cn]) Object.assign(cams[cn], f);
    for (const c of Object.values(cams)) if (c.auto) rec.flags[c.name] = { _variant: c._variant, _inc: c._inc, _grid: c._grid };
    window.__EDIT_REC = recOk && !EC ? rec : null;
    tk('automatic edit (' + (EC ? 'replayed from the edit cache' : 'judged') + ')', t0); t0 = T();
    // blends (camera lane, src/cameras/_blend.js): a row [t, cam, {blend: s}] eases from the camera before it, judged by the turn-speed rule
    if (film.applyBlends) for (const name of Object.keys(edits)) edits[name] = film.applyBlends(W, cams, edits[name],
      (i, msg, tier) => prob(['edits', name, ...(Array.isArray(given[name]) ? [i] : [])], `edit ${name}[${i}]: ${msg}`, tier), { hand: Array.isArray(given[name]) });
    if (!Object.keys(spec.cameras || {}).length && !Object.keys(edits).length && !problems.length) prob(['cameras'], 'no cameras and no edit: add cameras: or edits: {cut: auto}', 'lint');
    const style = PM.styleOf ? PM.styleOf(spec.style, prob) : null;   // src/style.js: null for default studio_ink
    W._style = style;
    const look = PM.lookOf ? PM.lookOf(spec.look, prob) : null;   // src/looks/_look.js: null with no look:
    if (look){ const paint = look.svg; look.svg = (svg, st) => window.__IDBUF ? svg : paint(svg, st); }   // the judge's id pass (idBuffer) is never repainted
    const VW = window.innerWidth || 1920, VH = window.innerHeight || 1080;
    const card = spec.card === false ? null : (spec.card || (spec.title || '').toUpperCase());
    const cardDur = spec.card_seconds || 2.4;
    const watermark = spec.watermark === false ? false : (typeof spec.watermark === 'string' ? spec.watermark : 'PraisonAI Film');
    const stepState = st => { const s0 = W._style ? W._style.state(st) : st; return look ? look.state(s0) : s0; };
    const cfg = {
      title: spec.title || 'film', card, watermark, style, duration: W.duration, VW, VH,
      size: [W.bounds[2] - W.bounds[0], W.bounds[3] - W.bounds[1], 90], center: [W.center[0], W.center[1]],
      story: t => ({ t, card: card && t < cardDur ? 1 - seg(t, cardDur - .5, cardDur) : 0 }),
      scene: st => { const s2 = stepState(st); let svg = drawScene(W, s2, cams); if (W._style) svg = W._style.svg(svg, st); return look ? look.svg(svg, st) : svg; },
      follow: t => { const a = Object.keys(W.actors)[0]; return a ? W.pos(a, t, .55) : W.center; },
      cameras: Object.fromEntries(Object.entries(cams).map(([k, c]) => [k, { at: c.at, hide: c.hide }])),
      edits: Object.keys(edits).length ? edits : { cut: [[0, Object.keys(cams)[0]]] },
      light: Object.assign({ az: 105, world: true }, W.env ? W.env.light : {}, spec.light || {}),
      after: (st, vb) => { if (W._style) W._style.after(st); if (look) look.after(st); overlay(W, stepState(st), vb, VW, VH, spec, st.t); },
    };
    tk('blends, look, config', t0);
    return { cfg, world: W, cams, problems, explain };
  };

  PM.boot = function(spec){
    let r;
    try { r = PM.compile(spec); } catch (e) { r = { problems: [{ path: [], msg: 'compile failed: ' + (e.stack || e.message) }] }; }
    window.__COMPILED = r;
    window.__PROBLEMS = r.problems;
    window.__EXPLAIN = r.explain || {};
    if (r.problems.length){ document.documentElement.dataset.errors = r.problems.map(p => p.msg).join('; ');
      document.body.innerHTML = `<pre style="font:16px/1.4 "PM Mono",Menlo,monospace;padding:24px;white-space:pre-wrap">${r.problems.map(p => esc(p.msg)).join('\n')}</pre>`; return r; }
    { const t0 = PM.prof && PM.prof() && performance.now(); r.film = mountFilm(r.cfg); if (t0) PM.profTick(PM.prof(), 'boot: mount the film', t0); }
    // the clips a person renders: every edit and every camera the film names (the edit's own cameras stay seekable)
    window.__clips = Object.fromEntries([...Object.keys(r.cfg.edits).map(e => [e, r.cfg.duration]),
      ...Object.keys(spec.cameras || {}).map(c => ['cam:' + c, r.cfg.duration])]);
    // where each face is on screen (pixels) at time t of a clip: the measured face check draws the frame, then each actor alone, and compares
    window.__faceBoxes = (name, t) => { window.__seek(name, t);
      const W = r.world, film = PM.film, camName = window.__film.shotAt ? (r.cfg.edits[name] ? window.__film.shotAt(r.cfg.edits[name], t) : name.replace(/^cam:/, '')) : name;
      const cam = (r.cams || {})[camName] || r.cfg.cameras[camName], c = window.__film.camAt(camName, t), fig = document.getElementById('fig'), R = fig.getBoundingClientRect();
      const shoulder = !cam ? [] : cam.preset === 'over_shoulder' ? [].concat(cam.who || []) : (cam.shoulder || []);   // a blend between two shots over one shoulder keeps it
      const tight = !!cam && (cam.frames || [0])[0] > .05;
      return film.inView(c, vb => Object.values(W.actors).flatMap(a => { const q = W.pose(a.id, t); if (q.off || (q.fade == null ? 1 : q.fade) < .5) return [];
        let pts; if (film.HAS_FACE.includes(a.ch.kind)){ pts = film.facePoints(W, a.id, t);
          // include the drawn eye and mouth anchors so big-head styles (chibi, child) in three-quarter view cover their features (WD6)
          try { const an = a.ch.anchors(q, ctxOf(W, t)); if (an && an.eye) pts = pts.concat([an.eye, an.mouth].filter(Boolean)); } catch (e) {} }
        else { let hd = null; try { hd = (a.ch.anchors(q, ctxOf(W, t)) || {}).head; } catch (e) {} const r0 = a.H * .12; hd = hd || W.pos(a.id, t, .8);
          pts = [hd, add3(hd, [r0, 0, 0]), add3(hd, [-r0, 0, 0]), add3(hd, [0, r0, 0]), add3(hd, [0, -r0, 0]), add3(hd, [0, 0, r0]), add3(hd, [0, 0, -r0])]; }
        const sc = pts.map(v => P(...v)), xs = sc.map(v => (v[0] - vb[0]) / vb[2] * R.width + R.left), ys = sc.map(v => (v[1] - vb[1]) / vb[3] * R.height + R.top);
        const cx = xs[0], cy = ys[0], faceIn = cx > R.left && cx < R.right && cy > R.top && cy < R.bottom && (q.fade == null ? 1 : q.fade) >= .9;
        return [{ id: a.id, person: film.HAS_FACE.includes(a.ch.kind), shoulder: shoulder.includes(a.id), tight, faceIn, box: [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)].map(Math.round) }]; })); };
    window.__STEPS = r.world.steps.map(s => ({ i: s.i, who: s.who, do: s.r.do, start: s.start, end: s.end }));
    return r;
  };
})();
