/* praisonai-motion marks (docs/architecture.md "Locations and worlds"): named places in a set where an actor stands or
   sits, written once in the set (a library set, a generated one, or a film's own):

     marks: {A: {at: bench.front, sit: bench.seat_l, capacity: 1, note: "on the bench, by the pond"}}

   An action or a cast member names one as mark.A: `walk to: mark.A` goes to its `at`, `sit on: mark.A` sits on its
   `sit` (a mark with no sit cannot be sat on), `look at: mark.A` looks at it. Before planning, every mark.X in the cast
   and the steps is replaced by the place it stands for (PM.Marks.rewrite), and the uses are kept; after planning,
   PM.Marks.check measures who is ON each mark over the film (they arrived there and have not moved more than a step
   away since) and refuses more actors on one mark at once than its capacity (default 1). */

(function(){
  const KEYS = ['at', 'sit', 'capacity', 'note'];
  const PLACE_KEYS = ['to', 'on', 'at', 'face', 'via', 'target', 'from'];
  const isMark = v => typeof v === 'string' && /^mark\.[A-Za-z0-9_-]+$/.test(v);

  PM.Marks = {
    // -> a spec copy with mark.X replaced, plus spec.__marks = {uses: [{mark, who, step, sit}], problems: [{path, msg}]}
    rewrite(spec){
      const marks = (spec.set && spec.set.marks) || {}, uses = [], problems = [];
      if (!Object.keys(marks).length && !JSON.stringify([spec.cast || {}, spec.action || []]).includes('"mark.')) return spec;   // no marks: the spec as it was
      const names = Object.keys(marks);
      for (const [k, m] of Object.entries(marks)){
        if (!m || typeof m !== 'object' || m.at == null) problems.push({ path: ['set', 'marks', k], msg: `mark ${k}: give at: (a place like bench.front)` });
        for (const key of Object.keys(m || {})) if (!KEYS.includes(key)) problems.push({ path: ['set', 'marks', k, key], msg: `mark ${k}: unknown key '${key}' (valid: ${KEYS.join(', ')})` });
        if (m && m.capacity != null && !(Number.isInteger(m.capacity) && m.capacity >= 1)) problems.push({ path: ['set', 'marks', k, 'capacity'], msg: `mark ${k}: capacity is a whole number, 1 or more` });
      }
      const resolve = (v, path, who, step, sit) => {
        if (!isMark(v)) return v;
        const k = v.slice(5), m = marks[k];
        if (!m){ problems.push({ path, msg: `'${v}': no mark ${k} (marks here: ${names.map(n => 'mark.' + n).join(', ') || 'none: add marks: to the set'})` }); return v; }
        uses.push({ mark: k, who, step, sit });
        if (sit){ if (m.sit == null){ problems.push({ path, msg: `'${v}': mark ${k} has no sit: place to sit on (give it sit: like bench.seat)` }); return m.at; } return m.sit; }
        return m.at;
      };
      const out = Object.assign({}, spec);
      out.cast = Object.fromEntries(Object.entries(spec.cast || {}).map(([id, c]) => {
        if (!c || !isMark(c.at)) return [id, c];
        return [id, Object.assign({}, c, { at: resolve(c.at, ['cast', id, 'at'], id, 'cast', false) })]; }));
      out.action = (spec.action || []).map((r, i) => {
        if (!r || typeof r !== 'object') return r;
        const q = Object.assign({}, r);
        for (const key of PLACE_KEYS){
          if (Array.isArray(q[key]) && q[key].some(isMark)) q[key] = q[key].map((v, j) => resolve(v, ['action', i, key, j], r.who, i, false));
          else if (isMark(q[key])) q[key] = resolve(q[key], ['action', i, key], r.who, i, key === 'on' && r.do === 'sit'); }
        return q; });
      out.__marks = { uses, problems, marks };
      return out;
    },
    // after planning: more actors on a mark at once than it holds is a problem
    check(W, spec, prob){
      const info = spec.__marks; if (!info) return;
      for (const p of info.problems) prob(p.path, p.msg, p.tier || 'lint');
      for (const [k, m] of Object.entries(info.marks)) for (const key of ['at', 'sit']) if (m && m[key] != null){   // every mark names real places
        try { W.point(m[key], 0); } catch (e) { prob(['set', 'marks', k, key], `mark ${k}: ${key}: ${e.message}`, 'lint'); } }
      if (!info.uses.length) return;
      const T = W.duration || 0, dt = .1, on = {};          // mark -> actor -> [[t0, t1]]
      for (const u of info.uses){
        if (!u.who || !W.actors[u.who]) continue;
        let t0 = 0;
        if (u.step !== 'cast'){ const s = W.steps.find(x => x.i === u.step); if (!s) continue; t0 = s.start + (s.dur || 0); }
        const p0 = W.pose(u.who, Math.min(T, t0)), r = Math.max(4, W.actors[u.who].H * .25);
        let t1 = t0;
        while (t1 + dt <= T + 1e-9){ const q = W.pose(u.who, t1 + dt); if (q.off || Math.hypot(q.x - p0.x, q.y - p0.y) > r) break; t1 += dt; }
        ((on[u.mark] = on[u.mark] || {})[u.who] = on[u.mark][u.who] || []).push([t0, t1, u]);
      }
      for (const [k, who] of Object.entries(on)){
        const cap = (info.marks[k] && info.marks[k].capacity) || 1, ids = Object.keys(who);
        if (ids.length <= cap) continue;
        for (let t = 0; t <= T + 1e-9; t += dt){
          const here = ids.filter(id => who[id].some(([a, b]) => t >= a - 1e-9 && t <= b + 1e-9));
          if (here.length > cap){
            const arrived = id => Math.max(...who[id].filter(([a, b]) => t >= a - 1e-9 && t <= b + 1e-9).map(([a]) => a));
            const lateId = here.slice().sort((a, b) => arrived(b) - arrived(a))[0], late = who[lateId].find(([a, b]) => t >= a - 1e-9 && t <= b + 1e-9)[2];   // the one who came last
            prob(late.step === 'cast' ? ['cast', late.who, 'at'] : ['action', late.step],
              `mark ${k} holds ${cap} (capacity: ${cap}): ${here.join(' and ')} are on it at once at ${t.toFixed(1)} s (send ${lateId} to another mark, or let the first one leave first)`, 'sim');
            break; } }
      }
    },
  };
})();
