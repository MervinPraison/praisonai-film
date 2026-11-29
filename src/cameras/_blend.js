/* Blends (camera lane): an edit row [t, cam, {blend: 1.2}] eases from the camera before it to cam over 1.2 s from t,
   instead of cutting: the yaw the short way round, the pitch, centre, size and roll lerped on an in-out ease. Made
   for hand edits and for pins in an automatic edit; each blend is a camera of its own (blend_<row>_<from>_<to>) that
   is the blend until t + blend and then the camera it blends to.

   The turn-speed rule judges every blend: a blend that turns the view faster than PM.film.SWING degrees a second
   (60: the automatic edit's ceiling inside a shot) is refused, with the length that would do.

     PM.film.blendCamera(from, to, t0, dur, name) -> camera
     PM.film.swingOf(at, t0, t1) -> {deg, t}     the fastest turn over a span (degrees a second, over each 0.1 s)
     PM.film.applyBlends(W, cams, rows, prob) -> rows   [t, cam] rows, a blend's row naming its blend camera */
(function(){
  const film = PM.film;
  film.SWING = 60;
  const shortDeg = (a, b) => ((((b - a) % 360) + 540) % 360) - 180;          // the turn from a to b, the short way, in degrees
  const view = c => camBasis(c.yaw, Math.max(.5, Math.min(89.5, c.pitch))).V;
  const angle = (a, b) => { const u = view(a), v = view(b); return Math.acos(clamp(u[0] * v[0] + u[1] * v[1] + u[2] * v[2], -1, 1)) / film.DEG; };
  film.swingOf = (at, t0, t1) => { let deg = 0, when = t0;
    for (let t = t0; t + .1 <= t1 + 1e-9; t += .05){ const d = angle(at(t), at(t + .1)) / .1; if (d > deg){ deg = d; when = t; } }
    return { deg, t: when }; };
  film.blendCamera = (from, to, t0, dur, name) => {
    const memo = new Map();
    const at = t => { if (t >= t0 + dur) return to.at(t);
      const key = t; let v = memo.get(key); if (v) return v;   // the exact time, as makeCamera's memo (cams2)
      const a = from.at(t), b = to.at(t), k = ease(clamp((t - t0) / dur));
      v = { yaw: a.yaw + shortDeg(a.yaw, b.yaw) * k, pitch: lerp(a.pitch, b.pitch, k), c: lerp3(a.c, b.c, k), e: lerp(a.e, b.e, k) };
      const r = lerp(a.roll || 0, b.roll || 0, k); if (r) v.roll = r;
      if (memo.size > 3000) memo.clear(); memo.set(key, v); return v; };
    const hides = c => typeof c.hide === 'function' ? c.hide : () => c.hide || [];
    return { name, preset: 'blend', params: { from: from.name, to: to.name, t0, dur }, blend: { from: from.name, to: to.name, t0, dur },
      at, who: to.who, frames: to.frames, auto: true,
      // a push-in past the same shoulder keeps it: the shoulder is meant to be cut all the way (demo-cams sam_ots -> sam_ots_in; cams2)
      shoulder: [from, to].every(c => c.preset === 'over_shoulder') && String(from.who) === String(to.who) ? [].concat(to.who || []) : [],
      subjects: t => t < t0 + dur ? [...from.subjects(t), ...to.subjects(t)] : to.subjects(t),
      hide: t => t < t0 + dur ? [...new Set([...hides(from)(t), ...hides(to)(t)])] : hides(to)(t) };
  };
  film.applyBlends = (W, cams, rows, prob, opts = {}) => rows.map((row, i) => {
    if (row.length < 3 || row[2] == null) return row.slice(0, 2);
    const o = row[2], [t, name] = row, b = o.blend;
    const bad = Object.keys(o).filter(k => k !== 'blend');
    if (bad.length){ prob(i, `no edit-row setting '${bad[0]}' (settings: blend)`, 'lint'); return row.slice(0, 2); }
    if (!(typeof b === 'number' && b > 0)){ prob(i, `blend: give the seconds the move takes (a number above 0), not ${JSON.stringify(b)}`, 'lint'); return row.slice(0, 2); }
    if (i === 0){ prob(i, 'a blend moves from the camera before it: the first row has none (start it with a cut)', 'lint'); return row.slice(0, 2); }
    const next = rows[i + 1] ? rows[i + 1][0] : W.duration;
    if (t + b > next + 1e-6){ prob(i, `blend: ${b} s from ${t} s runs past the next cut at ${next} s (at most ${(next - t).toFixed(2)} s)`, 'lint'); return row.slice(0, 2); }
    const from = cams[rows[i - 1][1]], to = cams[name];
    if (!from || !to) return row.slice(0, 2);
    const id = `blend_${i}_${from.name}_${to.name}`.replace(/[^a-z0-9_]/gi, '_');
    const cam = cams[id] = film.blendCamera(from, to, t, b, id);
    const sw = film.swingOf(cam.at, t, t + b);
    if (sw.deg > film.SWING) prob(i, `the blend from ${from.name} to ${to.name} turns ${Math.round(sw.deg)} degrees a second at ${sw.t.toFixed(1)} s `
      + `(the most is ${film.SWING}): make blend: at least ${(b * sw.deg / film.SWING).toFixed(1)} s, or cut`, 'shot');
    const pic = opts.hand && film.judgeBlend && film.judgeBlend(W, cam, t, t + b);    // a hand edit's blend: the picture on its way (src/cameras/_blendjudge.js)
    if (pic) prob(i, `the blend from ${from.name} to ${to.name} ${pic}`, 'shot');
    return [t, id];
  });
})();
