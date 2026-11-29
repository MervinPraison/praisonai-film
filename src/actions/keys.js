/* keys: hand-keyed pose keys, the escape hatch for a motion no action has. track: {KEY: [[t, value, ease?], ...]}: each
   key moves from one key to the next along the ease of the key it moves into (none: the engine's own in-out), times in
   seconds from the step's start, the first at 0 or later (before it: the value of the first key). The step lasts until
   its last key; the last value holds after it, as a set: does. Only keys that are a body's own amount can be keyed
   (KEYABLE); where an actor stands or faces stays with walk, turn and face, so the staging checks still see it. */
(function(){
  const KEYABLE = ['nod', 'wave', 'talk', 'jump', 'squash', 'fade'];
  PM.define('action', 'keys', {
    edit: { seen: true },   // the automatic edit (src/edit.js, src/rules/action_seen.js): docs/gaps.md M11
    doc: `key pose amounts by hand: track: {nod: [[0, 0], [.3, 1, back], [.9, 0]]} (keys: ${KEYABLE.join(', ')}; [t, value, ease?])`,
    params: { track: null },
    types: { track: 'object' },
    needs: ['track'],
    plan(s){
      const tr = s.track;
      if (!tr || typeof tr !== 'object' || Array.isArray(tr) || !Object.keys(tr).length)
        throw new Error(`track: write {KEY: [[t, value, ease?], ...]} (keys: ${KEYABLE.join(', ')})`);
      const tracks = [];
      let dur = 0;
      for (const [k, list] of Object.entries(tr)){
        if (!KEYABLE.includes(k)) throw new Error(`track: '${k}' cannot be keyed (keys: ${KEYABLE.join(', ')})`);
        if (!Array.isArray(list) || !list.length) throw new Error(`track ${k}: a list of [t, value, ease?]`);
        const ks = list.map((e, i) => {
          if (!Array.isArray(e) || e.length < 2 || e.length > 3 || typeof e[0] !== 'number' || typeof e[1] !== 'number' || !isFinite(e[0]) || !isFinite(e[1]))
            throw new Error(`track ${k}[${i}]: write [t, value] or [t, value, ease] (got ${JSON.stringify(e)})`);
          let ez; try { ez = PM.film.easeOf(e[2] != null ? e[2] : null); } catch (err) { throw new Error(`track ${k}[${i}]: ${err.message}`); }
          return { t: e[0], v: e[1], ez };
        });
        if (ks[0].t < 0) throw new Error(`track ${k}: the first key's time is ${ks[0].t}, before the step starts`);
        for (let i = 1; i < ks.length; i++) if (!(ks[i].t > ks[i - 1].t))
          throw new Error(`track ${k}: key ${i} at ${ks[i].t} s goes backwards (the one before is at ${ks[i - 1].t} s)`);
        tracks.push([k, ks]);
        dur = Math.max(dur, ks[ks.length - 1].t);
      }
      return { tracks, dur };
    },
    apply(p, u, pose){
      if (!pose) return;
      for (const [k, ks] of p.tracks){
        let v = ks[0].v;
        for (let i = 1; i < ks.length; i++){
          const a = ks[i - 1], b = ks[i];
          if (u >= b.t){ v = b.v; continue; }
          if (u > a.t) v = a.v + (b.v - a.v) * b.ez((u - a.t) / (b.t - a.t));
          break;
        }
        pose[k] = v;
      }
    },
  });
})();
