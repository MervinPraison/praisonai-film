/* life 'mood': the face follows the mood of each line (say ... mood:) as weights that blend over `blend` seconds (a
   say's own mood_in: wins), and back to the cast member's own mood after the line, instead of snapping. Sets
   pose.moodW {happy, neutral, sad, surprised} (summing to 1) and pose.mood (the strongest). CAST.face draws the weights.
   Switched on by life: {mood: ...}, or by itself for anyone with a say that has mood_in:. */
(function(){
  const MOODS = ['happy', 'neutral', 'sad', 'surprised'];
  const one = m => Object.fromEntries(MOODS.map(k => [k, k === m ? 1 : 0]));
  PM.define('life', 'mood', {
    doc: "the face follows each line's mood: (say), blending over blend seconds (a say's mood_in: wins) and back after the line",
    params: { blend: .3 },
    types: { blend: 'number' },
    scalar: 'blend',
    auto: A => A.steps.some(s => s.def.__name === 'say' && s.plan && s.plan.mood_in != null),
    prepare(c, A){
      if (!(c.blend >= 0 && c.blend <= 3)) throw new Error(`blend: 0-3 seconds (got ${c.blend})`);
      const look = A.actor.ch.look || {}, base = MOODS.includes(look.mood) ? look.mood : 'happy';
      const segs = A.steps.filter(s => s.def.__name === 'say' && s.plan && s.plan.mood)
        .map(s => ({ t0: s.start, t1: s.start + s.dur, m: s.plan.mood, r: s.plan.mood_in != null ? s.plan.mood_in : c.blend }));
      const target = t => { let m = base; for (const g of segs) if (t >= g.t0 && t < g.t1) m = g.m; return m; };
      const bounds = [...new Set(segs.flatMap(g => [g.t0, g.t1]))].sort((a, b) => a - b), events = [];
      let cur = base;
      for (const b of bounds){ const m = target(b + 1e-6); if (m === cur) continue;
        const g = segs.find(x => x.t0 === b && x.m === m) || segs.find(x => x.t1 === b) || { r: c.blend };
        events.push({ t: b, m, r: g.r }); cur = m; }
      return { base, events };
    },
    apply(s, pose, t){
      let w = one(s.base);
      for (const e of s.events){ if (e.t > t) break;
        const k = e.r > 0 ? ease(Math.min(1, (t - e.t) / e.r)) : 1, to = one(e.m);
        w = Object.fromEntries(MOODS.map(m => [m, w[m] + (to[m] - w[m]) * k])); }
      pose.moodW = w;
      pose.mood = MOODS.reduce((a, m) => w[m] > w[a] ? m : a, MOODS[0]);
    },
  });
})();
