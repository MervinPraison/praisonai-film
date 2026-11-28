/* praisonai-motion sets (docs/architecture.md §2.3, §2.7): a set = a ground + placed props.

     const set = PM.buildSet('garden')                       // a library set (window.__LIBRARY.sets, or `library`)
     const set = PM.buildSet({ground: {type: 'floor', kind: 'tile'}, bounds: [0, 0, 160, 120], base: 3,
                              props: [{id: 'tbl', type: 'table', at: [80, 60], h: 90}, {id: 'mug', type: 'mug', atop: 'tbl'}]})
     set.base, set.bounds [x0,y0,x1,y1], set.center [x,y,z], set.size [W,D,H], set.props [inst]
     set.drawGround(ctx) -> svg                              ctx = {base, view: {yaw, pitch}, t, hide: Set}
     set.draw(states, ctx) -> {ground, parts, shadows, clip}  states = {propId: state}; flat parts go into `ground`
     set.render(states, ctx, {parts, shadows}) -> svg         ground + clipped cast shadows + everything by depth
     set.anchors(states) -> {'propId.anchor': [x,y,z]}
     set.cutaway(view, focus) -> Set of part ids              walls facing the camera, or between it and `focus`
   inst = {id, type, at, h, size, cutaway, state, params, build(state, ctx), anchors(state)}

   A prop may stand on another: `atop: 'counter'` (or 'counter.top') puts it on that prop's `top` anchor; `at` then
   defaults to the anchor's x, y. (Not `on:`: YAML 1.1 reads the key `on` as true. For the same reason the switch
   state of lamps, screens and cookers is called `power`, not `on`.) A part hidden by the cutaway is drawn as its `cut` stub when it has one (a wall
   becomes a low skirting strip, so the room still reads as a room). */

// shared by the grounds: the board the set stands on, a deterministic scatter, and lines on the board's top
function setBoard(S, m, r = S.params.radius == null ? 10 : S.params.radius){ const [x0, y0, x1, y1] = S.bounds; return PM.draw.board(x0, y0, x1, y1, S.base, r, m); }
const setHash = (i, k = 0) => { const x = Math.sin(i * 127.1 + k * 311.7) * 43758.5453; return x - Math.floor(x); };
const setTop = (S, inner) => clipTo(boardTop(...S.bounds, S.base, S.params.radius == null ? 10 : S.params.radius), inner);

(function(){
  const libSets = library => (library && (library.sets || library)) || (window.__LIBRARY && window.__LIBRARY.sets) || {};

  function resolve(spec, library){
    const lib = libSets(library);
    const named = name => { const s = lib[name];
      if (!s) throw new Error(`no set '${name}' (known: ${Object.keys(lib).sort().join(', ') || 'none'})`); return s; };
    if (typeof spec === 'string') spec = named(spec);
    if (spec && spec.from){
      const b = resolve(spec.from, library), { from, ...own } = spec;
      spec = Object.assign({}, b, own, { props: [...(b.props || []), ...(own.props || [])] });
    }
    return spec || {};
  }

  function makeInst(p, i, base){
    const def = PM.get('prop', p.type);
    const id = p.id || `${p.type}${i + 1}`;
    const params = PM.params(def, Object.assign({}, p, { id, h: p.h || 0, at: p.at || [0, 0] }));
    const size = typeof def.size === 'function' ? def.size(params) : (def.size || [10, 10, 10]);
    const ctx0 = { base };
    const inst = {
      id, type: p.type, def, params, size, cutaway: !!(def.cutaway || params.cutaway),
      get at(){ return params.at; }, get h(){ return params.h; },
      state: JSON.parse(JSON.stringify(def.state || {})),
      build(state, ctx = {}){
        const st = Object.assign({}, def.state || {}, state || {}), c = Object.assign({ base, view: { yaw: YAW, pitch: PITCH }, t: 0 }, ctx);
        if (ctx.__probe){ const probe = c.__probe, v = c.view, t = c.t; delete c.__probe;   // the edit asks whether this build reads the time or the view (src/edit.js builtFor)
          Object.defineProperty(c, 'view', { enumerable: true, configurable: true, get(){ probe(); return v; } });
          Object.defineProperty(c, 't', { enumerable: true, configurable: true, get(){ probe(); return t; } }); }
        const r = def.build(params, st, c) || {};
        let sh = r.shadowPts || [];
        if (sh.length && typeof sh[0][0] === 'number') sh = [sh];               // one hull given as a list of points
        return { parts: (r.parts || []).filter(Boolean), shadowPts: sh };
      },
      anchors(state){ return def.anchors ? def.anchors(params, Object.assign({}, def.state || {}, state || {}), ctx0) : {}; },
    };
    inst.build.probes = true;                                    // build() honours ctx.__probe (src/edit.js builtFor)
    return inst;
  }

  function rayHitsBox(o, d, b){                                  // does the ray o + t d (t > 0) pass through box b?
    let t0 = 1e-6, t1 = 1e9;
    for (let k = 0; k < 3; k++){
      if (Math.abs(d[k]) < 1e-9){ if (o[k] < b[0][k] || o[k] > b[1][k]) return false; continue; }
      let a = (b[0][k] - o[k]) / d[k], c = (b[1][k] - o[k]) / d[k]; if (a > c) [a, c] = [c, a];
      t0 = Math.max(t0, a); t1 = Math.min(t1, c); if (t0 > t1) return false;
    }
    return true;
  }

  PM.buildSet = function(spec, library){
    spec = resolve(spec, library);
    const base = spec.base == null ? 3 : spec.base, bounds = spec.bounds || [0, 0, 200, 200];
    const g = typeof spec.ground === 'string' ? { type: spec.ground } : Object.assign({ type: 'plain' }, spec.ground || {});
    const gdef = PM.get('ground', g.type), { type: _gt, ...gGiven } = g, gParams = PM.params(gdef, gGiven);
    const list = spec.props || [], ids = new Set();
    const props = [];
    list.forEach((p, i) => {
      if (!p || !p.type) throw new Error(`set prop #${i + 1} has no type (known: ${PM.list('prop').join(', ')})`);
      let q = p;
      if (p.atop){                                                  // stand on another prop's top
        const [oid, an = 'top'] = String(p.atop).split('.'), host = props.find(x => x.id === oid);
        if (!host) throw new Error(`prop '${p.id || p.type}': atop '${p.atop}' names no earlier prop (have: ${props.map(x => x.id).join(', ')})`);
        const top = host.anchors(host.state)[an];
        if (!top) throw new Error(`prop '${p.id || p.type}': '${oid}' has no anchor '${an}' (has: ${Object.keys(host.anchors(host.state)).join(', ')})`);
        q = Object.assign({}, p, { at: p.at || [top[0], top[1]], z: top[2] - base + (p.z || 0) });
      }
      const inst = makeInst(q, i, base);
      if (ids.has(inst.id)) throw new Error(`set: prop id '${inst.id}' is used twice`);
      ids.add(inst.id); props.push(inst);
    });
    const [x0, y0, x1, y1] = bounds;
    const H = Math.max(40, ...props.map(p => (p.params.z || 0) + p.size[2]));
    const setInfo = { bounds, base, params: gParams, size: [x1 - x0, y1 - y0] };
    const clip = boardTop(x0, y0, x1, y1, base, gParams.radius == null ? 10 : gParams.radius);

    const set = {
      spec, base, bounds, props, ground: g.type, clip,
      center: [(x0 + x1) / 2, (y0 + y1) / 2, H / 2], size: [x1 - x0, y1 - y0, H],
      state0: () => Object.fromEntries(props.map(p => [p.id, JSON.parse(JSON.stringify(p.state))])),
      drawGround: (ctx = {}) => gdef.draw(setInfo, {}, Object.assign({ base }, ctx)),
      draw(states = {}, ctx = {}){
        const hide = ctx.hide || new Set(), parts = [], shadows = [];
        let flats = '';
        for (const p of props){
          const r = p.build(states[p.id], ctx), whole = hide.has(p.id);
          for (const part of r.parts){
            let q = part;
            if (whole || hide.has(part.id)){ if (!part.cut) continue; q = Object.assign({ id: part.id, prop: part.prop }, part.cut); }
            if (q.flat) flats += q.svg; else parts.push(q);
          }
          if (!whole) shadows.push(...r.shadowPts);
        }
        return { ground: set.drawGround(ctx) + flats, parts, shadows, clip };
      },
      render(states = {}, ctx = {}, extra = {}){
        const d = set.draw(states, ctx), sh = [...d.shadows, ...(extra.shadows || [])].map(s => castShadow(s, base, clip)).join('');
        return d.ground + `<g opacity=".85">${sh}</g>` + byDepth([...d.parts, ...(extra.parts || [])]);
      },
      anchors(states = {}){
        const out = {};
        for (const p of props) for (const [k, v] of Object.entries(p.anchors(states[p.id] || p.state))) out[`${p.id}.${k}`] = v;
        return out;
      },
      // walls (parts with a world `normal`) of cutaway props: hidden when they face the camera or block the focus
      cutaway(view = { yaw: YAW, pitch: PITCH }, focus = null){
        const yw = view.yaw * Math.PI / 180, pt = view.pitch * Math.PI / 180;
        const V = [Math.cos(pt) * Math.cos(yw), Math.cos(pt) * Math.sin(yw), Math.sin(pt)];
        let fp = focus;
        if (typeof focus === 'string'){ const a = set.anchors(); fp = a[focus] || a[`${focus}.front`] || null;
          const pr = props.find(p => p.id === focus); if (!fp && pr) fp = [pr.at[0], pr.at[1], base + 10]; }
        const out = new Set();
        for (const p of props){ if (!p.cutaway) continue;
          for (const part of p.build(p.state, { view }).parts){ if (!part.normal) continue;
            const n = part.normal, k = (n[0] * V[0] + n[1] * V[1]) / (Math.hypot(V[0], V[1]) || 1);
            if (k > .2 || (fp && rayHitsBox(fp, V, part.box))) out.add(part.id); } }
        return out;
      },
    };
    return set;
  };
})();
