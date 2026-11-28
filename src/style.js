/* praisonai-motion modular visual styles (src/style.js): resolves a film's `style:` into a 7-slot style runtime
   (material, draw, surface, frame, chrome, gate, kinds), supporting `extends:` inheritance, style-scoped kind
   renderers (`PM.styleKind`), and per-film parameter overrides.

   Built-in default style `'studio_ink'` maps to `null` (fast-path: 100% byte-identical to src/engine.js with zero overhead).
   Any custom or external style plugin registers via `PM.define('style', NAME, {...})`. */
(function(){
  const isObj = v => v && typeof v === 'object' && !Array.isArray(v);
  const DEFAULT_GATE = { skin_warmth: 'default', face_contrast_min: 1.1, bubble_tail: 'default', night_room_light: 'default' };
  const _styleKinds = Object.create(null);

  /* Register a modular kind renderer scoped strictly to one Style Pack (inherited via `extends:`).
     Never mutates global `PM.define('kind', ...)`, so all other styles remain 100% unaffected. */
  PM.styleKind = function(styleName, kindName, drawFn){
    if (!_styleKinds[styleName]) _styleKinds[styleName] = Object.create(null);
    _styleKinds[styleName][kindName] = drawFn;
    try {
      const def = PM.get('style', styleName);
      if (def){
        if (!isObj(def.kinds)) def.kinds = {};
        def.kinds[kindName] = drawFn;
      }
    } catch (_e) { /* style may be defined right after; merged in resolveChain */ }
  };

  PM.define('style', 'studio_ink', {
    doc: 'Default praisonai-motion hand-inked isometric studio style with warm paper grain',
    api_version: 1,
    params: {},
    types: {},
    gate: Object.assign({}, DEFAULT_GATE),
  });

  function resolveChain(name, prob){
    const chain = [], seen = new Set();
    let cur = name;
    while (cur){
      if (seen.has(cur)){ prob(['style'], `style '${name}': inheritance cycle through '${cur}'`, 'lint'); return null; }
      seen.add(cur);
      let def;
      try { def = PM.get('style', cur); }
      catch (e){ prob(['style'], `style: ${e.message}`, 'lint'); return null; }
      if (def.api_version != null && def.api_version !== 1){
        prob(['style'], `style '${cur}': unsupported api_version ${def.api_version} (engine supports api_version 1)`, 'lint');
        return null;
      }
      chain.unshift(def);
      cur = def.extends || (cur !== 'studio_ink' ? 'studio_ink' : null);
    }
    return chain;
  }

  function mergeSlot(chain, key){
    const out = {};
    for (const d of chain) if (isObj(d[key])) Object.assign(out, d[key]);
    return out;
  }

  PM.styleOf = function(spec, prob){
    if (spec == null || spec === false) return null;
    let name = spec, given = {};
    if (isObj(spec)){ name = spec.preset; given = Object.assign({}, spec); delete given.preset; }
    if (typeof name !== 'string'){
      prob(['style'], `style: name one (${PM.list('style').join(', ')}), or {preset: NAME, ...}`, 'lint');
      return null;
    }
    if (name === 'studio_ink' && !Object.keys(given).length) return null;   // default fast-path: byte-identical
    const chain = resolveChain(name, prob);
    if (!chain) return null;

    // merge declared params along extends chain, validate author overrides
    let baseParams = {};
    for (const d of chain) baseParams = PM.merge(baseParams, d.params || {});
    for (const k of Object.keys(given)){
      if (!(k in baseParams)){
        prob(['style', k], `style '${name}': unknown setting '${k}' (settings: ${Object.keys(baseParams).join(', ') || 'none'})`, 'lint');
        return null;
      }
    }
    const params = PM.merge(baseParams, given);
    const material = mergeSlot(chain, 'material');
    const draw = mergeSlot(chain, 'draw');
    const surface = mergeSlot(chain, 'surface');
    const frame = mergeSlot(chain, 'frame');
    const chrome = mergeSlot(chain, 'chrome');
    const kinds = mergeSlot(chain, 'kinds');
    for (const d of chain){
      const extraK = _styleKinds[d.name];
      if (extraK) Object.assign(kinds, extraK);
    }
    const gate = Object.assign({}, DEFAULT_GATE, mergeSlot(chain, 'gate'));
    if (typeof gate.face_contrast_min === 'number') gate.face_contrast_min = Math.max(1.08, gate.face_contrast_min);

    const pal = isObj(params.palette) ? params.palette : {};
    const inkColor = (typeof pal.ink === 'string' && pal.ink) || surface.ink || INK;
    const shadowColor = (typeof pal.shadow === 'string' && pal.shadow) || surface.shadow || SHADOW;
    const filterId = 'filterId' in surface ? surface.filterId : 'hand';

    const styleObj = {
      name, params, material, draw, surface, frame, chrome, kinds, gate, inkColor, shadowColor, filterId,
      activate(){
        PM.draw._active = styleObj;
        if (typeof window !== 'undefined') window.__STYLE_GATE = gate;
      },
      deactivate(){
        PM.draw._active = null;
        if (typeof window !== 'undefined') window.__STYLE_GATE = null;
      },
      surfaceDefs(inkK){
        if (typeof surface.defs === 'function') return surface.defs(inkK, params, { inkK, inkColor, shadowColor, defaultFilter: filterFor(inkK) });
        return filterId === 'hand' ? filterFor(inkK) : (filterId ? filterFor(inkK) : '');
      },
      filterAttr(){
        if (typeof window !== 'undefined' && window.__IDBUF) return '';
        return filterId ? `url(#${filterId})` : '';
      },
      css(){
        const parts = [];
        if (typeof surface.css === 'function') parts.push(surface.css(params));
        else if (typeof surface.css === 'string') parts.push(surface.css);
        if (typeof chrome.css === 'function') parts.push(chrome.css(params));
        else if (typeof chrome.css === 'string') parts.push(chrome.css);
        return parts.filter(Boolean).join('\n');
      },
      state(st){
        return typeof frame.state === 'function' ? frame.state(st, params) : st;
      },
      svg(svg, st){
        if (typeof window !== 'undefined' && window.__IDBUF) return svg;
        const probing = typeof window !== 'undefined' && !!(window.__PAPER_PROBE || window.__SOLO);
        let out = svg;
        if (!probing && surface.background){
          const bg = typeof surface.background === 'function' ? surface.background(st, params) : surface.background;
          if (bg) out = bg + out;
        }
        return typeof frame.svg === 'function' ? frame.svg(out, st, params, { paperProbe: !!(typeof window !== 'undefined' && window.__PAPER_PROBE), solo: !!(typeof window !== 'undefined' && window.__SOLO) }) : out;
      },
      after(st){
        if (typeof frame.after === 'function') frame.after(st, params);
      },
    };
    return styleObj;
  };
})();
