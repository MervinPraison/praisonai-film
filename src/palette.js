/* praisonai-motion palette library (docs/architecture.md "Making characters"): colour NAMES beyond the engine's own.

   library/palettes/*.yaml = {doc, credit, colors: {name: '#rrggbb'}, theme: {name: colour}} reach the page as
   window.__LIBRARY.palettes; a film's `theme:` (bin/film flattens it to {name: colour}) is window.__SPEC.theme.

     PM.palette.resolve(c)  -> c after the film's theme (blush -> '#c58fb8'); anything else unchanged
     PM.palette.lookup(name) -> {l, m, d} for a library colour name (monk-05, navy, ...), or undefined
     PM.palette.names()     -> every library colour name (for error messages)

   mat() (src/kinds/_cast.js) and pkMat() (src/props/_kit.js) call these; a film with no theme and no library colour
   names draws exactly as before. core.js (frozen) is not touched: its PALS stay as they are. */

(function(){
  let lib = null, table = {}, shades = {}, cache = {};
  function load(){
    const L = (window.__LIBRARY && window.__LIBRARY.palettes) || null;
    if (L === lib) return;
    lib = L; table = {}; shades = {}; cache = {};
    for (const f of Object.keys(L || {}).sort()){ const c = (L[f] && L[f].colors) || {}; Object.assign(table, c);
      for (const n of Object.keys(c)) shades[n] = (L[f] && L[f].shade) || null; }
  }
  const theme = () => (window.__SPEC && window.__SPEC.theme) || null;
  PM.palette = {
    resolve(c){
      const T = theme();
      if (!T || typeof c !== 'string') return c;
      for (let k = 0; k < 8 && typeof c === 'string' && T[c] != null && T[c] !== c; k++) c = T[c];
      return c;
    },
    lookup(name){
      load();
      if (typeof name !== 'string' || !Object.prototype.hasOwnProperty.call(table, name)) return undefined;
      // a palette's `shade: {mid, dark}` darkens its colours toward those (skin: a warm brown keeps the shaded bands
      // skin, where black made the palest and darkest Monk tones read grey; docs/gaps.md H13); otherwise toward black
      const hex = String(table[name]).toLowerCase(), S = shades[name];
      return cache[name] || (cache[name] = S ? { l: hex, m: mix(hex, S.mid, .16), d: mix(hex, S.dark, .42) } : matOf(hex));
    },
    names(){ load(); return Object.keys(table); },
  };
})();
