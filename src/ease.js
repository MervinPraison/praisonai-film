/* praisonai-motion eases (docs/architecture.md "Life and looks"): how a value moves from its start to its end.

     PM.easeOf(name | cfg) -> f(k)     k 0..1 -> 0..1; f(0) = 0 and f(1) = 1 exactly (k outside 0..1 is clamped);
                                        back and spring pass 1 and come back on the way (overshoot)
     PM.film.easeOf is the same function (stage.js).

   names: linear, smooth (the engine's own in-out: what every motion used before eases could be chosen), cubic (in-out),
   cubic-in, cubic-out, back (overshoots, then settles), back-in (pulls back first), back-in-out, spring (a damped
   spring: overshoots and rings, at rest by the end), cubic-bezier(a, b, c, d) (as in CSS).
   cfg: {spring: {bounces: 2, damping: .35}}, {back: 1.7} (the overshoot), {bezier: [a, b, c, d]}.
   The spring is a damped oscillator written here (x(k) = 1 - e^(-z w k) (cos(wd k) + z w / wd sin(wd k))), with the
   small rest it still has at k = 1 taken out smoothly so it ends exactly on 1. */
(function(){
  const isObj = v => v && typeof v === 'object' && !Array.isArray(v);
  const ends = g => k => k <= 0 ? 0 : k >= 1 ? 1 : g(k);
  const smooth = t => t < .5 ? 2*t*t : 1 - Math.pow(-2*t + 2, 2) / 2;      // = core.js ease
  const cubic = k => k < .5 ? 4*k*k*k : 1 - Math.pow(-2*k + 2, 3) / 2;
  const back = (s = 1.70158) => k => 1 + (s + 1) * Math.pow(k - 1, 3) + s * Math.pow(k - 1, 2);
  const backIn = (s = 1.70158) => k => (s + 1) * k*k*k - s * k*k;
  const backInOut = (s = 1.70158) => { const c = s * 1.525;
    return k => k < .5 ? (Math.pow(2*k, 2) * ((c + 1) * 2*k - c)) / 2 : (Math.pow(2*k - 2, 2) * ((c + 1) * (2*k - 2) + c) + 2) / 2; };
  function spring(o){
    o = Object.assign({ bounces: 2, damping: .35 }, isObj(o) ? o : {});
    if (!(o.bounces > 0 && o.bounces <= 8)) throw new Error(`spring bounces: 0-8 (got ${o.bounces})`);
    if (!(o.damping > 0 && o.damping < 1)) throw new Error(`spring damping: between 0 and 1 (got ${o.damping})`);
    const z = o.damping, wd = 2 * Math.PI * o.bounces, w = wd / Math.sqrt(1 - z*z);
    const x = k => 1 - Math.exp(-z*w*k) * (Math.cos(wd*k) + z*w/wd * Math.sin(wd*k)), r = 1 - x(1);
    return k => x(k) + r * k*k*(3 - 2*k);              // the rest left at the end, taken out smoothly
  }
  function bezier(a, b, c, d){
    for (const [n, v] of [['a', a], ['c', c]]) if (!(v >= 0 && v <= 1)) throw new Error(`cubic-bezier: ${n} (an x) must be 0..1 (got ${v})`);
    if (![a, b, c, d].every(Number.isFinite)) throw new Error('cubic-bezier: give four numbers');
    const B = (p1, p2, s) => 3*p1*s*(1 - s)*(1 - s) + 3*p2*s*s*(1 - s) + s*s*s, dB = (p1, p2, s) => 3*p1*(1 - s)*(1 - s) + 6*(p2 - p1)*s*(1 - s) + 3*(1 - p2)*s*s;
    return k => { let s = k;
      for (let i = 0; i < 8; i++){ const e = B(a, c, s) - k, g = dB(a, c, s); if (Math.abs(e) < 1e-7) return B(b, d, s); if (Math.abs(g) < 1e-6) break; s -= e / g; }
      let lo = 0, hi = 1; s = k; for (let i = 0; i < 40; i++){ if (B(a, c, s) < k) lo = s; else hi = s; s = (lo + hi) / 2; }
      return B(b, d, s); };
  }
  const NAMES = { linear: k => k, smooth, cubic, 'cubic-in': k => k*k*k, 'cubic-out': k => 1 - Math.pow(1 - k, 3),
    back: back(), 'back-in': backIn(), 'back-in-out': backInOut(), spring: spring() };
  const known = () => [...Object.keys(NAMES), 'cubic-bezier(a, b, c, d)'].join(', ');
  const near = w => { const c = Object.keys(NAMES).find(n => n.startsWith(String(w).slice(0, 3)) || String(w).startsWith(n)); return c ? ` (did you mean '${c}'?)` : ''; };
  function easeOf(spec){
    if (spec == null) return smooth;
    if (typeof spec === 'function') return spec;
    if (typeof spec === 'string'){
      const m = spec.trim().match(/^cubic-bezier\((.*)\)$/);
      if (m){ const v = m[1].split(',').map(x => +x); if (v.length !== 4) throw new Error(`ease '${spec}': cubic-bezier takes four numbers`); return ends(bezier(...v)); }
      if (NAMES[spec]) return ends(NAMES[spec]);
      throw new Error(`ease '${spec}' is not one of ${known()}${near(spec)}`);
    }
    if (isObj(spec) && Object.keys(spec).length === 1){
      const [k, v] = Object.entries(spec)[0];
      if (k === 'spring') return ends(spring(v));
      if (k === 'back'){ if (!(+v > 0 && +v < 6)) throw new Error(`ease {back: ${v}}: the overshoot is a number 0-6`); return ends(back(+v)); }
      if (k === 'bezier' && Array.isArray(v) && v.length === 4) return ends(bezier(...v.map(Number)));
    }
    throw new Error(`ease ${JSON.stringify(spec)}: write one of ${known()}, or {spring: {bounces, damping}}, {back: 1.7}, {bezier: [a, b, c, d]}`);
  }
  PM.easeOf = easeOf;
  PM.EASES = Object.keys(NAMES);
})();
