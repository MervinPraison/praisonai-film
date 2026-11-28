/* praisonai-motion env (docs/architecture.md "Locations and worlds"): the time of day, the weather and the season,
   each a preset in its own file under src/env/, registered as PM.define('env', NAME, {slot: 'time' | 'weather' |
   'season', ...}). A film names one of each (all optional):

     env: {time: night, weather: rain, season: autumn, wind: .3}

   A preset is data plus optional hooks; the engine here merges them (time, then season, then weather: the later one
   wins a field, grades multiply in that order) into one environment E that src/stage.js asks at five places:
     E.prepareSet(setSpec)    the season's leaves and grass on props and ground that give no colour of their own
     E.world(W)               lamps that are off at the start come on (dusk, night); rooms and roofs are found
     E.sky, E.haze, E.skyExtra(X), E.light, E.worldGround(type, params)
     E.prop(inst, built, X)   wind sways trees and bushes (a shear about the trunk's foot, a pure function of t)
     E.compose(layers)        the frame: sky (never graded), then the scene under an SVG colour matrix (a hue shift,
                              not only darker), lamp pools and glows, window glass and particles drawn ungraded

   Preset fields (every one optional):
     sky: [top, bottom]  haze  far (backdrop colour)  sun: {az, shadow}  grade: {sat, tint: [r, g, b], lift: [r, g, b],
     toward: [hex, f], contrast}  inside (the lit-room grade)  inside_dark (a room away from its lamps; the lit grade
     falls off round each lit lamp through a mask)  lamps (true: lamps come on)  glow (0..1, how strong a lit lamp or window reads)
     stars  wind (0..1)  sky_mix: [hex, f]  haze_mix: [hex, f]  leaves: [hex...]  bush  grass  snowy (lighter tops)
     fog (0..1)  dark (0..1: how dark the time is; weather sky_mix darkens with it)
   Hooks (X = this frame: t, W, c (the camera), V, frame, base, hash(i, k), covered(x, y), front(p), E):
     particles(E, X) -> {back, front}   ground(E, X) -> svg (puddles)   glass(E, X, quad) -> svg (on window glass)
     skyDraw(E, X) -> svg (stars)        overlay(E, X) -> svg (fog over everything)
   Every particle position comes from a seeded hash of its index and its fall number, so a frame is a pure function of
   t. Without `env:` none of this runs and the picture is byte-identical to a film without it. */

(function(){
  const SLOTS = ['time', 'season', 'weather'];
  const DEF = { sky: ['#78b0e0', '#bcd9ec'], haze: '#d8e6ec', far: '#8fb3a0', sun: { az: 105, shadow: .85 }, lamps: false, glow: 0,
    stars: false, wind: 0, fog: 0, dark: 0 };
  const hash = (i, k = 0, n = 0) => { const x = Math.sin(i * 127.1 + k * 311.7 + n * 74.7) * 43758.5453; return x - Math.floor(x); };
  const rgb = h => [1, 3, 5].map(i => parseInt(h.substr(i, 2), 16) / 255);
  const f2 = v => (+v).toFixed(2);
  const LAMPS = ['lamp', 'lamp_post'];
  const BODY_KEY = 1;                                   // how much of the outdoor colour cast a person sheds (skin keeps its warmth)
  const KEY = .4;                                       // how far a person indoors at night sits towards the lit grade                  // a prop def may also say glows: true

  /* ---------- colour matrices (4 x 5, sRGB, as feColorMatrix reads them) ---------- */
  const IDM = () => [1,0,0,0,0, 0,1,0,0,0, 0,0,1,0,0, 0,0,0,1,0];
  function mul(A, B){                                   // A after B
    const o = [];
    for (let r = 0; r < 4; r++) for (let c = 0; c < 5; c++){ let s = c === 4 ? A[r*5 + 4] : 0; for (let k = 0; k < 4; k++) s += A[r*5 + k] * B[k*5 + c]; o.push(s); }
    return o; }
  const satM = s => { const r = .2126, g = .7152, b = .0722;
    return [r + (1-r)*s, g - g*s, b - b*s, 0, 0,  r - r*s, g + (1-g)*s, b - b*s, 0, 0,  r - r*s, g - g*s, b + (1-b)*s, 0, 0,  0, 0, 0, 1, 0]; };
  const tintM = (t, l = [0, 0, 0]) => [t[0],0,0,0,l[0], 0,t[1],0,0,l[1], 0,0,t[2],0,l[2], 0,0,0,1,0];
  const towardM = (hex, f) => { const c = rgb(hex); return [1-f,0,0,0,c[0]*f, 0,1-f,0,0,c[1]*f, 0,0,1-f,0,c[2]*f, 0,0,0,1,0]; };
  const contrastM = k => tintM([k, k, k], [.5*(1-k), .5*(1-k), .5*(1-k)]);
  function gradeM(g){
    let M = IDM();
    if (g.sat != null) M = mul(satM(g.sat), M);
    if (g.contrast != null) M = mul(contrastM(g.contrast), M);
    if (g.tint || g.lift) M = mul(tintM(g.tint || [1, 1, 1], g.lift), M);
    if (g.toward) M = mul(towardM(g.toward[0], g.toward[1]), M);
    return M; }

  const mixC = (a, b, t) => mix(a, b, Math.max(0, Math.min(1, t)));

  // one colour through a matrix (what the grade filter does to a pixel): for things drawn ungraded that must match (the backdrop)
  const gradeHex = (M, hex) => { const c = rgb(hex), o = [0, 1, 2].map(r => Math.max(0, Math.min(1, M[r*5]*c[0] + M[r*5+1]*c[1] + M[r*5+2]*c[2] + M[r*5+4])));
    return '#' + o.map(v => Math.round(v * 255).toString(16).padStart(2, '0')).join(''); };
  PM.Env = {
    SLOTS, LAMPS, hash, gradeM, mul, gradeHex,
    // env spec -> E (throws naming the valid choices)
    make(spec){
      if (!spec || typeof spec !== 'object') throw new Error(`env: write a map like {time: night, weather: rain, season: autumn, wind: .3}`);
      const known = [...SLOTS, 'wind'];
      for (const k of Object.keys(spec)) if (!known.includes(k)) throw new Error(`env: unknown key '${k}' (valid: ${known.join(', ')})`);
      const used = [];
      for (const slot of SLOTS){ const n = spec[slot]; if (n == null) continue;
        const ok = PM.list('env').filter(x => PM.get('env', x).slot === slot);
        if (!PM.has('env', n) || PM.get('env', n).slot !== slot) throw new Error(`env.${slot}: '${n}' is not one of ${ok.join(', ')}`);
        used.push(PM.get('env', n)); }
      if (spec.wind != null && !(typeof spec.wind === 'number' && spec.wind >= 0 && spec.wind <= 1)) throw new Error(`env.wind: ${JSON.stringify(spec.wind)} must be a number from 0 (still) to 1 (a gale)`);
      const E = Object.assign({}, DEF, { spec, used, grades: [] });
      for (const d of used){
        for (const [k, v] of Object.entries(d)) if (!k.startsWith('__') && !['doc', 'params', 'slot', 'grade', 'inside', 'inside_dark', 'sky_mix', 'haze_mix', 'sun'].includes(k) && typeof v !== 'function') E[k] = v;
        if (d.inside) E.inside = d.inside;
        if (d.inside_dark) E.insideDark = d.inside_dark;
        if (d.sun) E.sun = Object.assign({}, E.sun, d.sun);
        if (d.grade) E.grades.push(d.grade);
        if (d.sky_mix){ const tgt = mixC(d.sky_mix[0], '#000000', E.dark * .75); E.sky = E.sky.map(c => mixC(c, tgt, d.sky_mix[1])); }
        if (d.haze_mix){ const tgt = mixC(d.haze_mix[0], '#000000', E.dark * .75); E.haze = mixC(E.haze, tgt, d.haze_mix[1]); E.far = mixC(E.far, tgt, d.haze_mix[1] * .7); }
      }
      if (spec.wind != null) E.wind = spec.wind;
      E.matrix = E.grades.reduce((M, g) => mul(gradeM(g), M), IDM());
      E.matrixIn = E.inside ? gradeM(E.inside) : E.matrix;           // a lit room at night is warm inside, not blue
      // a room at night (or dusk) is dark away from its lamps: its parts draw under the dim grade, and again under the lit
      // grade through a mask that falls off round each lit lamp (docs/gaps.md W26)
      E.matrixDim = E.inside && E.insideDark ? gradeM(E.insideDark) : null;
      // a person in the dark part of a room keeps a key light: part way from the dim grade to the lit one, so a face reads
      E.matrixDimBody = E.matrixDim && E.matrixDim.map((v, i) => v + (E.matrixIn[i] - v) * KEY);
      // a person or an animal outdoors keeps a key light too: the grade's darkening, but most of its colour cast taken
      // off (demo-chars r2 at dusk: the tint .84/.70/.82 turned pale skin grey-violet, 92 degrees off its hue). The body
      // grade is the scene grade moved BODY_KEY of the way to a neutral one of the same brightness (the tint's
      // luminance as a gain, no lift: a lifted black greys a dark face at night)
      { const M = E.matrix, gain = .2126 * M[0] + .7152 * M[6] + .0722 * M[12], lift = 0;
        const G = [gain,0,0,0,lift, 0,gain,0,0,lift, 0,0,gain,0,lift, 0,0,0,1,0];
        E.matrixBody = E.grades.length ? M.map((v, i) => v + (G[i] - v) * BODY_KEY) : M; }
      E.graded = E.grades.length > 0 || !!E.inside;
      E.split = !!E.inside || !!E.snowy;                               // indoor and outdoor parts take different filters
      E.light = { az: E.sun.az };
      E.hooks = k => used.filter(d => typeof d[k] === 'function');
      return Object.assign(E, METHODS);
    },
  };

  /* ---------- what E does ---------- */
  const METHODS = {
    // the season's colours on props and ground that give none (a film's own colour always wins)
    prepareSet(S){
      const pick = (arr, id) => arr[Math.floor(hash(String(id).length * 7 + [...String(id)].reduce((a, ch) => a + ch.charCodeAt(0), 0), 3) * arr.length)];
      if (Array.isArray(S.props)) S.props = S.props.map((p, i) => {
        if (!p || p.color != null) return p;
        if (p.type === 'tree' && this.leaves) return Object.assign({}, p, { color: pick(this.leaves, p.id || 'tree' + i) });
        if (p.type === 'bush' && (this.bush || this.leaves)) return Object.assign({}, p, { color: this.bush || pick(this.leaves, p.id || 'bush' + i) }, this.blossom ? {} : {});
        if (p.type === 'plant' && this.leaves && this.indoorLeaves) return p;
        return p; });
      const g = S.ground;
      if (this.grass && g && (g === 'grass' || g.type === 'grass') && !(typeof g === 'object' && g.color)) S.ground = Object.assign(typeof g === 'object' ? g : { type: 'grass' }, { color: this.grass });
      return S;
    },
    // the lawn round a room, carried on past a set (stage.js worldSpec)
    worldGround(type, params){ return type === 'grass' && this.grass && !params.color ? Object.assign({}, params, { color: this.grass }) : params; },
    world(W){
      this.W = W;
      if (this.lamps) for (const inst of Object.values(W.props)){ const def = inst.def || {};
        if ((LAMPS.includes(inst.type) || def.glows) && inst.state0 && 'power' in inst.state0 && !(inst.state0.power > 0)) inst.state0.power = 1; }
      // rooms (inside: no rain, no snow on the tops) and roofs (no rain under them)
      this.rooms = Object.values(W.props).filter(i => i.type === 'room').map(i => { const p = i.params, a = (p.h || 0) * Math.PI / 180;
        return { X: p.at[0], Y: p.at[1], c: Math.cos(a), s: Math.sin(a), U: p.depth / 2 + p.thick, V: p.width / 2 + p.thick }; });
      this.roofs = [];
      for (const inst of Object.values(W.props)){ if (inst.type === 'room') continue;
        let b; try { b = inst.build(inst.state0, { base: W.base, view: { yaw: YAW, pitch: PITCH }, t: 0 }); } catch (e) { continue; }
        for (const q of b.parts || []) if (q.box && !q.flat && q.box[1][2] - W.base > 28) this.roofs.push([q.box[0][0], q.box[0][1], q.box[1][0], q.box[1][1]]);
        for (const q of b.parts || []) if (q.box && !q.flat && q.box[1][2] - q.box[0][2] > 1.5) (this.solid || (this.solid = [])).push([q.box[0][0], q.box[0][1], q.box[1][0], q.box[1][1]]); }
      return this;
    },
    indoor(x, y){ return (this.rooms || []).some(r => { const dx = x - r.X, dy = y - r.Y, u = dx * r.c + dy * r.s, v = -dx * r.s + dy * r.c; return Math.abs(u) <= r.U && Math.abs(v) <= r.V; }); },
    covered(x, y){ return this.indoor(x, y) || (this.roofs || []).some(r => x >= r[0] && x <= r[2] && y >= r[1] && y <= r[3]); },
    onSolid(x, y, m = 0){ return (this.solid || []).some(r => x >= r[0] - m && x <= r[2] + m && y >= r[1] - m && y <= r[3] + m); },
    frameCtx(W, cam, t){
      if (!cam) return null;
      const c = cam.at(t), B = camBasis(c.yaw, Math.max(.5, Math.min(89.5, c.pitch))), vb = frameBox(c.c, c.e, window.innerWidth || 1920, window.innerHeight || 1080);
      const m = vb[2] * .06, frame = [vb[0] - m, vb[1] - m, vb[2] + 2*m, vb[3] + 2*m], d0 = dot(B.V, c.c);
      return { t, W, E: this, c, V: B.V, vb, frame, base: W.base, hash, px: vb[2] / 1920, covered: (x, y) => this.covered(x, y),
        front: p => dot(B.V, p) > d0, wind: this.wind };
    },
    // the sky's own extras (stars), drawn with the sky, never graded
    skyExtra(X, yh){ return this.hooks('skyDraw').map(d => d.skyDraw(this, Object.assign({ yh }, X))).join(''); },
    // wind: a tree or a bush leans and springs back, sheared about the foot of its trunk on screen
    prop(inst, b, X){
      if (!b || !(this.wind > 0) || !['tree', 'bush'].includes(inst.type) || !X) return b;
      const p = inst.params, k = (inst.type === 'tree' ? .07 : .03) * this.wind * (Math.sin(X.t * (1.6 + this.wind) + hash(p.at[0], p.at[1]) * 6.28) * .6 + .55);
      const foot = P(p.at[0], p.at[1], X.base + (p.z || 0)), tr = `matrix(1 0 ${(-k).toFixed(4)} 1 ${(k * foot[1]).toFixed(3)} 0)`;
      return Object.assign({}, b, { parts: b.parts.map(q => q.flat ? q : Object.assign({}, q, { svg: `<g transform="${tr}">${q.svg}</g>` })) });
    },
    // the defs: the grade (and the snow's lighter tops) and the glow gradients
    defs(X){
      const M = this.matrix.map(v => +v.toFixed(4)).join(' '), Mi = this.matrixIn.map(v => +v.toFixed(4)).join(' '), reg = X ? `filterUnits="userSpaceOnUse" x="${f2(X.frame[0])}" y="${f2(X.frame[1])}" width="${f2(X.frame[2])}" height="${f2(X.frame[3])}"` : '';
      let d = `<filter id="pm-grade" color-interpolation-filters="sRGB" ${reg}><feColorMatrix type="matrix" values="${M}"/></filter>`
        + `<filter id="pm-grade-body" color-interpolation-filters="sRGB" ${reg}><feColorMatrix type="matrix" values="${this.matrixBody.map(v => +v.toFixed(4)).join(' ')}"/></filter>`
        + `<filter id="pm-grade-in" color-interpolation-filters="sRGB" ${reg}><feColorMatrix type="matrix" values="${Mi}"/></filter>`;
      if (this.matrixDim) d += `<filter id="pm-grade-dim" color-interpolation-filters="sRGB" ${reg}><feColorMatrix type="matrix" values="${this.matrixDim.map(v => +v.toFixed(4)).join(' ')}"/></filter>`
        + `<filter id="pm-grade-dimbody" color-interpolation-filters="sRGB" ${reg}><feColorMatrix type="matrix" values="${this.matrixDimBody.map(v => +v.toFixed(4)).join(' ')}"/></filter>`
        + (this._lit ? `<radialGradient id="pm-lit-g"><stop offset="0" stop-color="#fff"/><stop offset=".35" stop-color="#fff" stop-opacity=".9"/>`
          + `<stop offset=".7" stop-color="#fff" stop-opacity=".4"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>`
          + `<radialGradient id="pm-lit-f"><stop offset="0" stop-color="#fff"/><stop offset=".45" stop-color="#fff" stop-opacity=".95"/>`   // the floor's circle: lit further out, still nothing at its rim
          + `<stop offset=".75" stop-color="#fff" stop-opacity=".45"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>`
          + `<mask id="pm-lit" maskUnits="userSpaceOnUse" ${X ? `x="${f2(X.frame[0])}" y="${f2(X.frame[1])}" width="${f2(X.frame[2])}" height="${f2(X.frame[3])}"` : 'x="-1e5" y="-1e5" width="2e5" height="2e5"'}>${this._lit}</mask>` : '');
      if (this.snowy) d += `<filter id="pm-grade-out" color-interpolation-filters="sRGB" ${reg}><feColorMatrix in="SourceGraphic" type="matrix" values="${M}" result="g"/>`
        + `<feColorMatrix in="SourceGraphic" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  .2126 .7152 .0722 0 0" result="lum"/>`
        + `<feComponentTransfer in="lum" result="m"><feFuncA type="table" tableValues="0 0 0 .05 .3 .7 .88 .93 .95"/></feComponentTransfer>`
        + `<feFlood flood-color="#f4f8fb" result="w"/><feComposite in="w" in2="m" operator="in" result="ws"/><feComposite in="ws" in2="SourceAlpha" operator="in" result="ws2"/>`
        + `<feMerge><feMergeNode in="g"/><feMergeNode in="ws2"/></feMerge></filter>`;
      d += `<radialGradient id="pm-halo"><stop offset="0" stop-color="#fff8dc" stop-opacity=".95"/><stop offset=".22" stop-color="#ffe9a0" stop-opacity=".55"/>`
        + `<stop offset="1" stop-color="#ffd36b" stop-opacity="0"/></radialGradient>`
        + `<radialGradient id="pm-pool"><stop offset="0" stop-color="#ffe9a8" stop-opacity=".7"/><stop offset="1" stop-color="#ffd36b" stop-opacity="0"/></radialGradient>`;
      return `<defs>${d}</defs>`;
    },
    // cls: 'in' (inside a room: the lit-room grade), 'out' (outdoors: the grade, and snow on the tops), 'body' (a person or
    // an animal outdoors: the grade, never snow on their clothes)
    wrap(svg, cls){ if (!svg || !this.graded && !(this.snowy && cls === 'out')) return svg;
      if (cls === 'inbody' && !this.matrixDim) cls = 'in';
      if ((cls === 'in' || cls === 'inbody') && this.matrixDim) return `<g filter="url(#pm-grade-${cls === 'in' ? 'dim' : 'dimbody'})">${svg}</g>` + (this._lit ? `<g mask="url(#pm-lit)"><g filter="url(#pm-grade-in)">${svg}</g></g>` : '');
      return `<g filter="url(#${cls === 'in' ? 'pm-grade-in' : cls === 'out' && this.snowy ? 'pm-grade-out' : cls === 'body' ? 'pm-grade-body' : 'pm-grade'})">${svg}</g>`; },
    // the frame. L = {W, t, cam, sky, ground, world, flats, shadows (point lists), clip, order (parts, drawn in this order)}
    compose(L){
      const W = L.W, X = this.frameCtx(W, L.cam, L.t), probe = window.__WORLD_PROBE;
      const sh = `<g opacity="${f2(this.sun.shadow)}">${L.shadows.map(g => PM.draw.castShadow(g, W.base, L.clip)).join('')}</g>`;
      const setOut = !this.indoorGround(W);
      this._lit = this.litMask(W, L.t);
      let out = this.defs(X) + L.sky;
      out += setOut ? this.wrap(L.ground + (probe ? '' : L.world) + L.flats + sh, 'out')
                    : this.wrap(probe ? '' : L.world, 'out') + this.wrap(L.ground + L.flats + sh, 'in');
      if (probe) out += L.world;                                        // the tests paint the carried-on ground cyan: never graded
      const lamps = this.glow > 0 ? this.glows(W, L.t, X) : { pools: '', byPart: new Map() };
      out += lamps.pools;
      if (X) out += this.hooks('ground').map(d => d.ground(this, X)).join('');
      const pt = X ? this.hooks('particles').map(d => d.particles(this, X) || {}) : [];
      out += pt.map(p => p.back || '').join('');
      // the parts in depth order, in runs under one filter; a lit thing's glow is drawn ungraded straight after its part
      let run = '', runCls = null;
      const flush = () => { if (run) out += this.wrap(run, runCls); run = ''; };
      for (const p of L.order){
        const o = this.classOf(W, p, L.t);
        if (runCls !== null && o !== runCls && (this.split || o === 'body' || runCls === 'body') && this.wrap('x', o) !== this.wrap('x', runCls)) flush();
        runCls = o; run += p.svg;
        const g = lamps.byPart.get(p.key) || (X ? this.glass(W, p, L.t, X) : '');
        if (g){ flush(); out += g; }
      }
      flush();
      out += pt.map(p => p.front || '').join('');
      if (X) out += this.hooks('overlay').map(d => d.overlay(this, X)).join('');
      return out;
    },
    // one actor or prop alone (the measured face check draws them on the page's magenta): graded like the full frame
    solo(svg, W, t, cam, part){ const X = this.frameCtx(W, cam, t); this._lit = this.litMask(W, t);
      return this.defs(X) + this.wrap(svg, this.classOf(W, part, t)) + (X ? this.hooks('overlay').map(d => d.overlay(this, X)).join('') : ''); },
    classOf(W, p, t){ return this.partIndoor(W, p, t) ? (p.actor && this.matrixDim ? 'inbody' : 'in') : p.actor ? 'body' : 'out'; },
    indoorGround(W){ const g = W.set.spec && W.set.spec.ground; return (typeof g === 'string' ? g : g && g.type) === 'floor'; },
    partIndoor(W, p, t){
      if (!this.rooms || !this.rooms.length) return false;
      if (p.actor){ const q = W.pose(p.id, t); return q ? this.indoor(q.x, q.y) : false; }
      if (p.owner && W.props[p.owner] && W.props[p.owner].type === 'room') return true;
      if (!p.box) return false;
      return this.indoor((p.box[0][0] + p.box[1][0]) / 2, (p.box[0][1] + p.box[1][1]) / 2);
    },
    // the lit lamps, each {inst, k (0..1), at (the light), g (its foot on the floor)}
    lamps(W, t){
      const F = W.at(t), out = [];
      for (const inst of Object.values(W.props)){
        if (!(LAMPS.includes(inst.type) || (inst.def || {}).glows)) continue;
        const st = F.states[inst.id] || inst.state0, k = (st.power || 0) * this.glow; if (!(k > .02) || (F.taken[inst.id] && !F.moved[inst.id])) continue;
        const an = inst.anchors(st), at = inst.type === 'lamp_post' ? an.light : (an.top ? add3(an.top, [0, 0, -3.5]) : null); if (!at) continue;
        out.push({ inst, k, at, g: [at[0], at[1], W.base + (inst.params.z || 0) + .3] });
      }
      return out;
    },
    // the mask of a room's lit area, round each lamp indoors: the floor's circle (55 units, white at the middle and falling
    // off to nothing at its rim: the drawn ellipse is exactly the circle on the floor, the projection being parallel) and
    // the lamp's own column (a third as wide, from its foot to above its light: the shade, the wall and furniture beside
    // it). One ellipse from the floor's circle up to the light lit the floor BEHIND a lamp as far as the lamp stands
    // tall on screen: demo-worlds 11.6 s, the floor round the table 1.3x the ground outside (Z3i, G3 night_room_light).
    // '' when no lamp indoors is lit
    litMask(W, t){
      if (!this.matrixDim) return '';
      let s = '';
      const ell = (cx, cy, rx, ry, k, g = 'g') => `<ellipse cx="${f2(cx)}" cy="${f2(cy)}" rx="${f2(rx)}" ry="${f2(ry)}" fill="url(#pm-lit-${g})" opacity="${f2(k)}"/>`;
      for (const L of this.lamps(W, t)){
        if (!this.indoor(L.g[0], L.g[1])) continue;
        const R = 55, k = Math.min(1, L.k / .6), pr = on(PZ(L.g[2]), ellUV(L.g[0], L.g[1], R, R, 30)).map(q => P(...q)), xs = pr.map(q => q[0]), ys = pr.map(q => q[1]);
        const rx = (Math.max(...xs) - Math.min(...xs)) / 2, g = P(...L.g), top = P(L.at[0], L.at[1], L.at[2] + 12);
        s += ell((Math.min(...xs) + Math.max(...xs)) / 2, (Math.min(...ys) + Math.max(...ys)) / 2, rx, (Math.max(...ys) - Math.min(...ys)) / 2, k, 'f');
        s += ell((g[0] + top[0]) / 2, (g[1] + top[1]) / 2, rx / 3, Math.max(Math.abs(g[1] - top[1]) / 2, rx / 3), k);
      }
      return s;
    },
    // lit lamps: a pool of light on the floor (ungraded, under everything that stands) and a halo after the lamp's part
    glows(W, t, X){
      const byPart = new Map(); let pools = '';
      for (const { inst, k, at, g } of this.lamps(W, t)){
        const r = inst.type === 'lamp_post' ? 15 : 9, gr = inst.type === 'lamp_post' ? 30 : 22, o = P(...at);
        const pr = on(PZ(g[2]), ellUV(g[0], g[1], gr, gr * .9, 30));
        pools += `<g opacity="${f2(Math.min(1, k))}">${fill(pd(pr), 'url(#pm-pool)')}</g>`;
        byPart.set(inst.id + '#' + inst.id, `<circle cx="${f2(o[0])}" cy="${f2(o[1])}" r="${f2(r)}" fill="url(#pm-halo)" opacity="${f2(Math.min(1, k))}"/>`);
      }
      return { pools, byPart };
    },
    // window glass: lit from inside seen from outside (when lamps are on), the sky outside seen from inside; rain on it
    glass(W, p, t, X){
      if (!p.owner || !W.props[p.owner]) return '';
      const inst = W.props[p.owner], quads = PM.Env.glassOf(inst, p, W);
      if (!quads.length) return '';
      let s = '';
      for (const q of quads){
        const fromOut = vis(q.out), lit = fromOut && this.glow > 0;
        if (!lit && !this.dark) continue;                              // by day the prop's own glass is right
        const col = lit ? mixC('#ffd98a', '#fff3c9', .3) : mixC(this.sky[0], this.sky[1], .35);
        s += `<g opacity="${f2(lit ? .55 + .45 * this.glow : .9)}">${fill(pd(q.pts), col)}</g>` + ink(pd(q.pts), .8);
        s += this.hooks('glass').map(d => d.glass(this, X, q)).join('');
        if (q.bars) for (const b of q.bars) s += line(b, 1);
      }
      return s;
    },
  };

  /* the glass of the props that have windows, in world points, with the window's outward direction:
     {pts: [4 points], out: world normal pointing outside, bars: [[a, b]...]}; one more prop with windows = one more entry */
  PM.Env.GLASS = {
    window(inst, part){ const p = inst.params, F = pkFrame(p, { base: inst._base }), W = p.width / 2, z0 = p.sill, z1 = p.sill + p.height;
      return [{ pts: [F.at(1.05, -W, z0), F.at(1.05, W, z0), F.at(1.05, W, z1), F.at(1.05, -W, z1)], out: F.N(-1, 0, 0),
        bars: [[F.at(1.1, 0, z0), F.at(1.1, 0, z1)], [F.at(1.1, -W, (z0 + z1) / 2), F.at(1.1, W, (z0 + z1) / 2)]] }]; },
    room(inst, part){ const p = inst.params; if (!p.window || part.id !== `${inst.id}.wall_${p.window}`) return [];
      const F = pkFrame(p, { base: inst._base }), Wd = p.width / 2, D = p.depth / 2, t = p.thick;
      const wl = { back: ['u', -D, -1], front: ['u', D, 1], right: ['v', -Wd, -1], left: ['v', Wd, 1] }[p.window]; if (!wl) return [];
      const cm = wl[1] + wl[2] * t / 2, a0 = p.window_at - p.window_w / 2, a1 = p.window_at + p.window_w / 2, w0 = p.window_z, w1 = p.window_z + p.window_h;
      const P3 = (a, w) => wl[0] === 'u' ? F.at(cm, a, w) : F.at(a, cm, w), am = (a0 + a1) / 2, wm = (w0 + w1) / 2;
      return [{ pts: [P3(a0, w0), P3(a1, w0), P3(a1, w1), P3(a0, w1)], out: wl[0] === 'u' ? F.N(wl[2], 0, 0) : F.N(0, wl[2], 0),
        bars: [[P3(am, w0), P3(am, w1)], [P3(a0, wm), P3(a1, wm)]] }]; },
    shop_front(inst, part){ if (part.id !== `${inst.id}.building`) return [];
      const p = inst.params, F = pkFrame(p, { base: inst._base }), W = p.width / 2, q = (v0, w0, v1, w1) => [F.at(.12, v0, w0), F.at(.12, v1, w0), F.at(.12, v1, w1), F.at(.12, v0, w1)];
      return [{ pts: q(-W + 4, 5, 7, 28), out: F.N(1, 0, 0) }, ...[-W + 10, W - 10].map(v => ({ pts: q(v - 6, 48, v + 6, 57), out: F.N(1, 0, 0), bars: [[F.at(.2, v, 48), F.at(.2, v, 57)]] }))]; },
  };
  PM.Env.glassOf = (inst, part, W) => { const g = PM.Env.GLASS[inst.type]; if (!g) return []; inst._base = W.base; try { return g(inst, part) || []; } catch (e) { return []; } };
})();
