/* Director styles (camera lane): edits: {cut: {auto: true, style: documentary}} cuts the film the way a style file
   says (library/directors/NAME.yaml, data only: another style is one more file):

     doc: one line
     min_shot: 2.2          the pace (any of the automatic edit's own options: min_shot, angle, establish, thirds,
     thirds: true           cut_on_action, cross_line); the edit's own options win over the style's
     shake: 0.6             handheld: every camera the edit makes shakes this much (never the opening master)
     sizes: {speaker: CU, medium: MS}   the shot size the edit's cameras take, by idiom (conversation, speaker,
                            moving, arriving, arrived, using, gesture) or by preset (closeup, medium, follow, ...);
                            an idiom wins over a preset; only presets that take size: and only when the edit gives
                            no distance of its own (its framing variants keep theirs)

     PM.film.withStyle(opts) -> opts with the style's options under them (throws, naming the styles, for a wrong one)
     PM.film.styleCam(o, idiom, preset, params) -> [params, tag]   a camera the edit makes, in the style */
(function(){
  const film = PM.film;
  const OPTS = ['min_shot', 'angle', 'establish', 'thirds', 'cut_on_action', 'cross_line', 'reestablish', 'max_hold', 'variety'];
  film.withStyle = opts => {
    if (!opts || opts.style == null) return opts;
    const lib = (window.__LIBRARY || {}).directors || {}, st = lib[opts.style];
    if (!st) throw Object.assign(new Error(`style: no style '${opts.style}'${film.closest(String(opts.style), Object.keys(lib))} (library/directors: ${Object.keys(lib).join(', ') || 'none'})`), { path: ['style'] });
    for (const [idiom, s] of Object.entries(st.sizes || {})) film.size(s);          // a wrong size in the style file is named
    const base = {}; for (const k of OPTS) if (st[k] != null) base[k] = st[k];
    return Object.assign(base, opts, { _style: st });
  };
  film.styleCam = (o, idiom, preset, params) => {
    const st = o && o._style; if (!st) return [params, ''];
    let p = params, tag = '';
    const sizes = st.sizes || {}, size = sizes[idiom] || sizes[preset], def = PM.get('camera', preset);
    if (size && 'size' in (def.params || {}) && p.size == null && p.distance == null && !p.on){ p = Object.assign({}, p, { size }); tag += '_' + String(size).toLowerCase(); }
    if (st.shake && p.shake == null && preset !== 'master'){ p = Object.assign({}, p, { shake: st.shake }); tag += '_hh'; }
    return [p, tag];
  };
})();
