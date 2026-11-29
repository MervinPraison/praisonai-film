/* The measures the staging standards Z2d-Z2g share (src/standards/*.js, docs/gaps.md Z2). They work while staging,
   before any camera exists: a camera is a direction (yaw, pitch), and the directions are the ones the automatic edit
   will try for the shot (src/edit.js candidates()), so a stop is judged against the cameras that will film it, not a
   band round the master.

   One subject standing or talking (the edit's arrived / speaker / using idioms): each of the presets medium, closeup and
   eye_level at its own default turn round the subject's facing, that turn + 35 and + 70, either side, at the preset's
   own pitch and from higher up (36); and inward, from beyond the subject looking back across the set (and 35 either
   side). A pair (the conversation idiom): the two-shot square to the line between them (either side, turned 0 or 25),
   and inward from beyond the pair, at the two-shot's pitch, eye level and high. The numbers (35, 70, 25, 36) are the
   edit's own (candidates(): turns, HIGH). */
(function(){
  const F = PM.film, DEG = Math.PI / 180;
  const S = F.std = {};
  S.HIGH = 36;
  S.SINGLE = ['medium', 'closeup', 'eye_level'];
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const view = (yaw, pitch) => { const b = camBasis(yaw, pitch); return { yaw, pitch, V: b.V, R: b.R, U: b.U }; };
  const preset = n => { const p = PM.has('camera', n) ? PM.get('camera', n).params || {} : {}; return { turn: +p.turn || 0, pitch: p.pitch != null ? +p.pitch : 16 }; };
  // the views the edit tries for one subject standing at q, facing h (radians)
  S.singleViews = (W, q, h) => {
    const out = [], away = Math.atan2(q[1] - W.center[1], q[0] - W.center[0]) / DEG;
    for (const n of S.SINGLE){ const { turn: b, pitch } = preset(n), ps = n === 'eye_level' ? [pitch] : [pitch, S.HIGH];
      for (const tn of [b, b + 35, b + 70]) for (const sg of [1, -1]) for (const p of ps) out.push(view(h / DEG + sg * tn, p));
      for (const y of [away, away + 35, away - 35]) for (const p of ps) out.push(view(y, p)); }
    return out; };
  // the views the edit tries for a pair standing at A and B (points [x, y])
  S.pairViews = (W, A, B) => {
    const out = [], { pitch } = preset('two_shot'), line = Math.atan2(B[1] - A[1], B[0] - A[0]) / DEG;
    const mid = [(A[0] + B[0]) / 2, (A[1] + B[1]) / 2], away = Math.atan2(mid[1] - W.center[1], mid[0] - W.center[0]) / DEG;
    for (const sd of [90, -90]) for (const tn of [0, 25, -25]) for (const p of [pitch, 6, S.HIGH]) out.push(view(line + sd + tn, p));
    for (const y of [away, away + 35, away - 35]) for (const p of [pitch, S.HIGH]) out.push(view(y, p));
    return out; };
  // does the ray from s toward the camera (direction V) pass through box (past 0.5 units; a box holding s does not count)?
  S.rayHits = (s, V, box) => { const [lo, hi] = box;
    if ([0, 1, 2].every(k => s[k] > lo[k] && s[k] < hi[k])) return false;
    let a0 = 0, a1 = 1e4;
    for (let k = 0; k < 3; k++){ if (Math.abs(V[k]) < 1e-9){ if (s[k] < lo[k] || s[k] > hi[k]) return false; continue; }
      let a = (lo[k] - s[k]) / V[k], z = (hi[k] - s[k]) / V[k]; if (a > z) [a, z] = [z, a]; a0 = Math.max(a0, a); a1 = Math.min(a1, z); if (a0 > a1) return false; }
    return a1 > .5; };
  S.parts = W => F.solids(W);
  // a face's five points (middle, both sides, brow, chin) for someone standing at q with heading h
  S.facePoints = (W, id, q, h) => { const a = W.actors[id], r = a.H * .1, c = [q[0], q[1], W.base + a.H * .87], sd = [-Math.sin(h), Math.cos(h), 0];
    return [c, [c[0] + sd[0] * r, c[1] + sd[1] * r, c[2]], [c[0] - sd[0] * r, c[1] - sd[1] * r, c[2]], [c[0], c[1], c[2] + r], [c[0], c[1], c[2] - r]]; };
  S.hasFace = (W, id) => F.HAS_FACE.includes(W.actors[id].ch.kind);
  S.tallest = W => Math.max(0, ...Object.keys(W.actors).filter(k => S.hasFace(W, k)).map(k => W.actors[k].H)) || 30;
  // small: an animal, or anyone under 0.6 of the tallest person (the edit's own 'small' for drawn-on)
  S.small = (W, id) => !S.hasFace(W, id) || W.actors[id].H < .6 * S.tallest(W);
  S.propOf = (W, ref) => { if (typeof ref !== 'string') return null; const id = ref.split('.')[0]; return W.props[id] ? id : null; };
  S.knownT = W => Math.max(W.start || 0, ...(W.steps || []).filter(s => isFinite(s.end)).map(s => s.end));
  S.others = (W, self) => F.actorFeet(W, S.knownT(W), self, null);
  // can someone stand at q: on the set, the body clear of every prop (clearOfProps leaves it where it is)
  S.standable = (W, id, q) => { const [x0, y0, x1, y1] = W.bounds, e = F.extent(W, id), m = Math.max(e.W, e.F);
    if (!(q[0] > x0 + m && q[0] < x1 - m && q[1] > y0 + m && q[1] < y1 - m)) return false;
    const c = F.clearOfProps(W, id, q[0], q[1]); return Math.hypot(c[0] - q[0], c[1] - q[1]) < .01; };
  /* the nearest CLEAN spot to `end` (score 0): first back along the approach (from `from`), then to either side, out to
     `reach` units (a stop at a prop: a third of the walker's height, so it stays in reach of it); clear of the props and
     of the other actors' footprints. -> the spot, or null (the written stop is kept: never a compromise) */
  S.nearest = (W, id, end, from, score, opts = {}) => {
    const reach = opts.reach || W.actors[id].H * (opts.atProp ? .3 : .9), d = [end[0] - from[0], end[1] - from[1]], n = Math.hypot(d[0], d[1]);
    const u = n > 1e-6 ? [d[0] / n, d[1] / n] : [1, 0], v = [-u[1], u[0]], others = S.others(W, id), e = F.extent(W, id), r = Math.max(e.W, e.F);
    const nearOther = q => others.some(o => q[0] > o.r[0] - r && q[0] < o.r[2] + r && q[1] > o.r[1] - r && q[1] < o.r[3] + r);
    const cand = [];
    for (let k = 1.5; k <= reach + 1e-9; k += 1.5) for (const [a, b] of [[-1, 0], [0, 1], [0, -1], [-.7, .7], [-.7, -.7], [1, 0], [.7, .7], [.7, -.7]])
      cand.push({ q: [end[0] + (u[0] * a + v[0] * b) * k, end[1] + (u[1] * a + v[1] * b) * k], k: k + (a < 0 && !b ? 0 : .01) });
    cand.sort((x, y) => x.k - y.k);
    // a spot clean for this standard must not be worse for the others (S.checks: each Z2d-g standard's own score)
    const rest = opts.b ? S.checks.filter(c => c.name !== opts.name && c.applies(opts.b, W)) : [], base = rest.map(c => c.score(opts.b, W, end));
    for (const { q } of cand) if (S.standable(W, id, q) && !nearOther(q) && score(q) === 0 && rest.every((c, i) => c.score(opts.b, W, q) <= base[i])) return q;
    return null; };
  // a stop's fault, from the views a standard measured: more than half of them spoilt (the edit has to find one camera
  // that passes every rule; a spot most of its candidates fail leaves it a least-bad shot, docs/gaps.md Z3)
  S.MOST = .5;
  S.fault = (bad, all) => all > 0 && bad / all > S.MOST ? 1 : 0;
  S.checks = [];          // {name, applies(b, W), score(b, W, q)}: registered by each standard below
  // the written stop of a walk / run / enter to a place on the ground (not an actor, not a path, not up on a prop): [x, y] or null
  S.stopOf = (b, W) => {
    if (!['walk', 'run', 'enter'].includes(b.do) || !W.actor) return null;
    const to = b.params.to; if (to == null || b.params.along != null) return null;
    if (typeof to === 'string' && W.actors[to.split('.')[0]]) return null;          // walking up to someone: the walk keeps its own distance
    let E; try { E = W.point(to, W.start); } catch (e) { return null; }
    if (E[2] > W.base + 1) return null;                                              // up on a prop (table.top): put there by the action
    return [E[0], E[1]]; };
  // the way the walk comes from (its start, or the last place on the way)
  S.fromOf = (b, W, E) => { const via = [].concat(b.params.via || []); if (via.length){ try { return W.point(via[via.length - 1], W.start).slice(0, 2); } catch (e) {} }
    const p = W.pose; return p && !p.off ? [p.x, p.y] : [E[0] - Math.cos(W.pose ? W.pose.h : 0) * 10, E[1] - Math.sin(W.pose ? W.pose.h : 0) * 10]; };
  // the heading at the stop: toward face: (or the prop walked to), else the way of the last leg
  // (a stop approach_to_prop placed, b.face: turned to the prop as far as the audience half allows, as its settle does)
  S.headingAt = (b, W, q, from) => { const f = b.params.face != null ? b.params.face : b.face != null ? b.face : (S.propOf(W, b.params.to) ? S.propOf(W, b.params.to) : null);
    if (f != null){ try { const p = W.focus(f, W.start), hp = Math.atan2(p[1] - q[1], p[0] - q[0]);
      if (b.face != null && b.params.face == null && PM.has('standard', 'approach_to_prop')) return F.audience(W, W.spec).into(hp, PM.get('standard', 'approach_to_prop').TURN);
      return hp; } catch (e) {} }
    return Math.atan2(q[1] - from[1], q[0] - from[0]); };
  // the lines said at this stop, with the one each is said with, as the edit pairs them (src/edit.js: the line's to:, else
  // the first other cast member within 4 heights of the speaker): from this step to the walker's next move
  S.talkAt = (b, W, at) => { const A = (W.spec && W.spec.action) || [], i = b.step ? b.step.i : -1, out = new Set(), ids = Object.keys(W.actors), t = S.knownT(W);
    const posOf = id => id === W.who ? at : (q => q && !q.off ? [q.x, q.y] : null)(W.at(t).poses[id]);
    if (i < 0) return [];
    for (let j = i + 1; j < A.length; j++){ const r = A[j]; if (!r) continue;
      if (r.who === W.who && ['walk', 'run', 'enter', 'exit', 'sit', 'wander', 'follow', 'fly', 'drive'].includes(r.do)) break;
      if (r.do !== 'say' || !W.actors[r.who]) continue;
      let o = W.actors[r.to] ? r.to : null;
      if (!o){ const p = posOf(r.who); if (p) o = ids.find(k => k !== r.who && (q => q && Math.hypot(q[0] - p[0], q[1] - p[1]) < 4 * W.actors[r.who].H)(posOf(k))) || null; }
      if (r.who === W.who && o) out.add(o); else if (o === W.who) out.add(r.who); }
    return [...out]; };
  S.dot = dot; S.DEG = DEG; S.view = view;
})();
