/* praisonai-motion seed pools: `seed: N` (and every crowd member) gets a complete look drawn from
   library/pools/<kind>.yaml (window.__LIBRARY.pools), so the choices are data, not code. The file name starts with '_'
   so it loads with the cast kit, before the kinds.

     PM.seedLook(kind, seed, who?) -> {slot: value, ...}   (the kind's own params; any slot the spec gives wins)

   A pool is {doc, slots: [...]}, drawn in order with one random number each (a chance list: one per entry):
     {set: age, pick: [adult, child]}                 one of a list (an entry twice is twice as likely)
     {set: age, weights: {adult: 3, child: 1}}        one of the names, by weight
     {set: height, from: .94, span: .12, round: 2}    a number in [from, from + span)
     {set: spots, chance: .25, value: '#3d3935', else: null}            one value or the other
     {set: extras, chance: {glasses: .3, cap: .12}, max: 2}             each part by its chance (parts that exclude each other skip)
     {set: [top.color, bottom.color], pick: [[a, b], [c, d]]}           several slots from one pick
     by: age    -> pick / weights / chance is a map {value-of-age: ..., else: ...}
     value: '@wing' copies a slot drawn before.
   Same seed, same look, always (CAST.rng: no Math.random). */

(function(){
  const { rng } = CAST;
  const isObj = v => v && typeof v === 'object' && !Array.isArray(v);
  const getP = (o, path) => path.split('.').reduce((a, k) => a == null ? a : a[k], o);
  const setP = (o, path, v) => { const ks = path.split('.'); let c = o; for (const k of ks.slice(0, -1)) c = c[k] = isObj(c[k]) ? c[k] : {}; c[ks[ks.length - 1]] = v; };
  const pickOf = (r, list) => list[Math.floor(r() * list.length) % list.length];
  function byWeight(r, w){ const es = Object.entries(w), tot = es.reduce((a, [, x]) => a + x, 0), x = r() * tot; let acc = 0;
    for (const [n, k] of es){ acc += k; if (x < acc) return n; } return es[es.length - 1][0]; }

  PM.seedLook = function(kind, seed, who = ''){
    const pools = (window.__LIBRARY && window.__LIBRARY.pools) || {}, pool = pools[kind];
    if (!pool) throw new Error(`character '${who}': seed: needs library/pools/${kind}.yaml (pools: ${Object.keys(pools).sort().join(', ') || 'none'})`);
    const r = rng(seed), out = {};
    for (const sl of pool.slots || []){
      const choose = v => sl.by ? (isObj(v) && Object.prototype.hasOwnProperty.call(v, getP(out, sl.by)) ? v[getP(out, sl.by)] : (v || {}).else) : v;
      const keys = [].concat(sl.set);
      let val;
      if (sl.pick) val = pickOf(r, choose(sl.pick));
      else if (sl.weights) val = byWeight(r, choose(sl.weights));
      else if (sl.from != null){ val = sl.from + r() * (sl.span || 0); if (sl.round != null) val = +val.toFixed(sl.round); }
      else if (sl.chance != null && !isObj(sl.chance)){ const v = r() < sl.chance ? sl.value : (sl.else === undefined ? null : sl.else);
        val = typeof v === 'string' && v[0] === '@' ? getP(out, v.slice(1)) : v; }
      else if (sl.chance != null){                                          // a set of parts, each by its own chance
        const list = [], ex = n => PM.has('part', n) ? (PM.get('part', n).excludes || []) : [];
        for (const [n, p] of Object.entries(choose(sl.chance) || {})){ const x = r();
          if (x < p && list.length < (sl.max == null ? 99 : sl.max) && !list.some(m => ex(m).includes(n) || ex(n).includes(m))) list.push(n); }
        val = list; }
      if (keys.length > 1) keys.forEach((k, i) => setP(out, k, (val || [])[i] === undefined ? null : val[i]));
      else setP(out, keys[0], val);
    }
    return out;
  };
})();
