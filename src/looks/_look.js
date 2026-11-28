/* praisonai-motion looks (docs/architecture.md "Life and looks"): how the whole film is drawn, chosen by the film's
   `look:` (one name, or {preset: NAME, ...changes}). One file per look in src/looks/, registered by name:

     PM.define('look', 'storybook', {
       doc, params: {twos: 12, boil: 3, wobble: 1.6, palette: {ink, shadow, tint: [colour, amount], map: {from: to}}},
       svg(svg, cfg, st) -> svg,        // optional: change the drawn frame further (after the palette)
       after(st, cfg),                  // optional: after each frame is drawn (the filter, the page)
     })

   What every look can set (this file does the work, so a new look is usually just a file of settings):
     twos     drawings per second for everything that moves (12 = "on twos" at 24 fps); the camera stays smooth. 0: off
     boil     the hand-drawn filter's noise changes every N frames (at fps), so every line shimmers like redrawn ink. 0: off
     wobble   how far the hand-drawn filter bends lines (1 = the engine's own)
     palette  ink: and shadow: replace the engine's ink and shadow colours; map: {'#from': '#to'} replaces any colour;
              tint: [colour, 0..1] moves every other colour toward one, like a coloured paper or light
   Like inkScale (core.js), the palette works on the drawn SVG after the scene is drawn, so no plugin changes. No look:
   nothing here runs and every frame is the same as before looks existed. */
(function(){
  const isObj = v => v && typeof v === 'object' && !Array.isArray(v);
  const HEX = /#[0-9a-fA-F]{6}\b/g;
  const rgb = h => [1, 3, 5].map(i => parseInt(h.substr(i, 2), 16));
  const hex = c => '#' + c.map(v => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, '0')).join('');
  const colour = (v, what) => { try { return CAST.mat(v).l.toLowerCase(); } catch (e) { throw new Error(`${what}: ${e.message}`); } };
  function recolour(pal){
    const map = new Map();
    if (pal.ink != null) map.set(INK.toLowerCase(), colour(pal.ink, 'palette ink'));
    if (pal.shadow != null) map.set(SHADOW.toLowerCase(), colour(pal.shadow, 'palette shadow'));
    for (const [a, b] of Object.entries(pal.map || {})) map.set(colour(a, 'palette map'), colour(b, `palette map ${a}`));
    let tint = null;
    if (pal.tint != null){ if (!Array.isArray(pal.tint) || pal.tint.length !== 2 || !(pal.tint[1] >= 0 && pal.tint[1] <= 1))
        throw new Error(`palette tint: write [colour, amount 0..1] (got ${JSON.stringify(pal.tint)})`);
      tint = [rgb(colour(pal.tint[0], 'palette tint')), +pal.tint[1]]; }
    const memo = new Map();
    return svg => svg.replace(HEX, h => { const k = h.toLowerCase(); let v = memo.get(k); if (v) return v;
      v = map.has(k) ? map.get(k) : tint ? hex(rgb(k).map((x, i) => x + (tint[0][i] - x) * tint[1])) : h; memo.set(k, v); return v; });
  }
  // a seeded whole number from a frame block (boil): the same block, the same noise
  const seedOf = (n, salt) => { let h = (Math.imul(n + 1, 2654435761) ^ salt) >>> 0; h ^= h >>> 15; h = Math.imul(h, 0x2c1b3c6d) >>> 0; h ^= h >>> 12; return 1 + (h % 9973); };

  PM.lookOf = function(spec, prob){
    if (spec == null || spec === false) return null;
    let name = spec, given = {};
    if (isObj(spec)){ name = spec.preset; given = Object.assign({}, spec); delete given.preset; }
    if (typeof name !== 'string'){ prob(['look'], `look: name one (${PM.list('look').join(', ')}), or {preset: NAME, ...}`, 'lint'); return null; }
    let def; try { def = PM.get('look', name); } catch (e) { prob(['look'], `look: ${e.message}`, 'lint'); return null; }
    for (const k of Object.keys(given)) if (!(k in def.params)){ prob(['look', k], `look: no setting '${k}' (settings: ${Object.keys(def.params).join(', ')})`, 'lint'); return null; }
    const c = PM.params(def, given);
    if (!(c.twos >= 0 && c.twos <= 60)) { prob(['look', 'twos'], `look twos: drawings per second, 0 (off) to 60 (got ${c.twos})`, 'lint'); return null; }
    if (!(c.boil >= 0 && c.boil === Math.floor(c.boil))) { prob(['look', 'boil'], `look boil: a whole number of frames, 0 (off) or more (got ${c.boil})`, 'lint'); return null; }
    if (!(c.fps > 0) || !(c.wobble >= 0 && c.wobble <= 6)) { prob(['look'], `look: fps must be above 0 and wobble 0-6 (got ${c.fps}, ${c.wobble})`, 'lint'); return null; }
    let paint = s => s;
    if (c.palette){ if (!isObj(c.palette)) { prob(['look', 'palette'], 'look palette: write {ink, shadow, tint: [colour, amount], map: {from: to}}', 'lint'); return null; }
      const bad = Object.keys(c.palette).filter(k => !['ink', 'shadow', 'tint', 'map'].includes(k));
      if (bad.length){ prob(['look', 'palette'], `look palette: no '${bad[0]}' (palette: ink, shadow, tint, map)`, 'lint'); return null; }
      try { paint = recolour(c.palette); } catch (e) { prob(['look', 'palette'], `look ${e.message}`, 'lint'); return null; } }
    return {
      name, cfg: c,
      // the world is drawn at this time: on twos (or threes) everything that moves holds each drawing; the camera does not
      state: st => c.twos > 0 ? Object.assign({}, st, { t: Math.floor(st.t * c.twos + 1e-6) / c.twos }) : st,
      svg: (svg, st) => { const s = paint(svg); return def.svg ? def.svg(s, c, st) : s; },
      after(st){
        const fl = document.getElementById('hand');
        if (fl){
          const tb = fl.querySelector('feTurbulence'), dm = fl.querySelector('feDisplacementMap');
          if (c.boil > 0 && tb) tb.setAttribute('seed', String(seedOf(Math.floor(Math.round(st.t * c.fps) / c.boil), 4)));
          if (c.wobble !== 1 && dm) dm.setAttribute('scale', (+dm.getAttribute('scale') * c.wobble).toFixed(2));
        }
        if (def.after) def.after(st, c);
      },
    };
  };
})();
