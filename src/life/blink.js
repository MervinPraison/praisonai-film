/* life 'blink': the eyes close and open now and then (one blink every 2-5 s, seeded per actor), and once more when the
   head turns a long way (people blink as they look somewhere new). Sets pose.blink 0..1; a face squashes its eyes by it
   (CAST.face, src/kinds/_cast.js). */
PM.define('life', 'blink', {
  doc: 'blinks now and then (every: [min, max] seconds, seeded per actor; dur: one blink) and when the head turns more than on_turn degrees',
  params: { every: [2, 5], dur: .13, on_turn: 30 },
  types: { every: 'range', dur: 'number', on_turn: 'number' },
  scalar: 'every',
  prepare(c, A){
    const ev = [].concat(c.every), lo = +ev[0], hi = +(ev.length > 1 ? ev[1] : ev[0]);
    if (!(lo >= .5) || !(hi >= lo)) throw new Error(`every: give [min, max] seconds between blinks, min at least 0.5 (got ${JSON.stringify(c.every)})`);
    if (!(c.dur >= .05 && c.dur <= .6)) throw new Error(`dur: one blink lasts 0.05-0.6 s (got ${c.dur})`);
    const T = A.duration, times = [];
    for (let i = 0, t = .3 + lo * A.hash(A.id + ':blink0', 0); t < T + .5 && i < 5000; i++){ times.push(t); t += lo + (hi - lo) * A.hash(A.id + ':blink', i); }
    if (c.on_turn > 0){                      // the way the head points: toward what it looks at, else the body's heading
      const dir = t => { const p = A.raw(t); return p.lookAt ? Math.atan2(p.lookAt[1] - p.y, p.lookAt[0] - p.x) : p.h; };
      const gap = (a, b) => Math.abs(Math.atan2(Math.sin(a - b), Math.cos(a - b))) * 180 / Math.PI;
      let last = -1e9;
      for (let t = .25; t <= T; t += .05) if (gap(dir(t), dir(t - .25)) > c.on_turn && t - last > 1){ times.push(t - .15); last = t; }
      times.sort((a, b) => a - b);
    }
    return { times, dur: c.dur };
  },
  apply(s, pose, t){
    let b = 0;
    for (const tb of s.times){ if (tb > t) break; const u = (t - tb) / s.dur; if (u >= 1) continue;
      b = Math.max(b, u < .4 ? ease(u / .4) : 1 - ease((u - .4) / .6)); }   // shut fast, open a little slower
    if (b > 0) pose.blink = b;
  },
});
