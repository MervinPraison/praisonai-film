/* praisonai-motion set sheet: every prop, ground and library set, drawn as a seekable page (pure function of t).
   Clips (window.__seek(name, t)):
     props          a catalogue of every prop in rows by kit, each prop's state animated; the camera visits each row
     prop:<name>    one prop turning round once (8 s), its state animated
     set:<name>     one library set orbiting through a full turn (12 s), world light, cutaway walls hidden
     sets           every library set in turn (6 s each, a half turn)
     ground:<name>  one ground on its own (4 s, a quarter turn)
   Built by tools/build_set_sheet.py, which inlines library/sets/*.yaml as window.__LIBRARY. */

const SHEET_KITS = [
  ['garden', ['house', 'tree', 'bush', 'mailbox', 'stepping_stones']],
  ['street', ['road', 'pavement', 'zebra_crossing', 'lamp_post', 'car', 'bus_stop', 'shop_front', 'bench', 'bin', 'traffic_light']],
  ['park', ['pond', 'fence', 'flower_bed', 'picnic_table', 'swing', 'rock']],
  ['interior', ['room', 'table', 'chair', 'sofa', 'bed', 'rug', 'lamp', 'shelf', 'plant', 'tv', 'window']],
  ['kitchen', ['counter', 'fridge', 'stove', 'kettle', 'mug']],
  ['office', ['desk', 'monitor', 'laptop', 'office_chair', 'whiteboard']],
];
const SHEET_VW = 1920, SHEET_VH = 1080, SHEET_AZ = 105;
// small props are shown with a sensible stand-in setting in the catalogue; the room is a small one
const SHEET_PARAMS = { room: { width: 70, depth: 60, door: 'left', window: 'back' }, stepping_stones: { points: [[-22, -8], [0, 4], [22, -6]] },
  road: { length: 70, width: 44 }, pavement: { length: 60, width: 26 }, zebra_crossing: { length: 44 }, fence: { length: 50 },
  window: {}, whiteboard: {} };

// a state value at time t: each key swings 0 -> 1 -> 0 on its own phase; a def may give ranges {key: [lo, hi]}
function sheetState(def, t, period = 4){
  const out = {}, keys = Object.keys(def.state || {});
  keys.forEach((k, i) => { const v0 = def.state[k]; if (typeof v0 !== 'number') { out[k] = v0; return; }
    const [lo, hi] = (def.ranges && def.ranges[k]) || [0, 1], w = .5 - .5 * Math.cos(2 * Math.PI * (t / period) - i * .9);
    out[k] = lo + (hi - lo) * w; });
  return out;
}

function sheetAllProps(){
  const known = new Set(PM.list('prop')), rows = SHEET_KITS.map(([k, l]) => [k, l.filter(n => known.has(n))]);
  const listed = new Set(rows.flatMap(r => r[1])), more = PM.list('prop').filter(n => !listed.has(n));
  if (more.length) rows.push(['more', more]);
  return rows;
}

// the catalogue: rows of props by kit, rows stacked along -x, props along -y; spacing from each prop's size.
// Each row is cut into windows (~120 units of props) that the camera visits in turn.
function sheetCatalogue(){
  const rows = sheetAllProps(), props = [], frames = [], labels = [];
  let x = 0;
  for (const [kit, names] of rows){
    const defs = names.map(n => PM.get('prop', n));
    const sizes = names.map((n, i) => { const d = defs[i], pr = PM.params(d, SHEET_PARAMS[n] || {}); return typeof d.size === 'function' ? d.size(pr) : d.size; });
    const depth = Math.max(...sizes.map(s => Math.max(s[0], s[1]))) + 40, xs = x - depth / 2;
    let y = 0, win = null;
    names.forEach((n, i) => { const w = Math.max(sizes[i][0], sizes[i][1]) + 14, yc = y + w / 2;
      props.push(Object.assign({ id: `${kit}_${n}`, type: n, at: [xs, -yc], h: 0 }, SHEET_PARAMS[n] || {}));
      labels.push([xs + Math.max(sizes[i][0], sizes[i][1]) / 2 + 8, -yc, n]);
      if (!win || yc + w / 2 - win.y0 > 130){ win = { y0: y, y1: y + w, d: Math.max(...sizes[i]) }; frames.push(win); }
      else { win.y1 = y + w; win.d = Math.max(win.d, ...sizes[i]); }
      win.kit = kit; win.xs = xs; win.depth = depth; y += w; });
    x -= depth;
  }
  for (const fr of frames){ fr.c = [fr.xs, -(fr.y0 + fr.y1) / 2, Math.min(14, fr.d * .4)]; fr.e = Math.max((fr.y1 - fr.y0) * .62, fr.d * .9, 26); }
  const minY = Math.min(...props.map(p => p.at[1])) - 60;
  return { spec: { ground: { type: 'plain', color: '#ece6d6' }, bounds: [x - 10, minY, 40, 30], base: 3, props }, frames, labels };
}

// a viewBox that fits a world box (all 8 corners) with a margin, at 16:9
function sheetFit([a, b], margin = 1.25){
  const q = []; for (const x of [a[0], b[0]]) for (const y of [a[1], b[1]]) for (const z of [a[2], b[2]]) q.push(P(x, y, z));
  const xs = q.map(p => p[0]), ys = q.map(p => p[1]), cx = (Math.min(...xs) + Math.max(...xs)) / 2, cy = (Math.min(...ys) + Math.max(...ys)) / 2;
  let w = (Math.max(...xs) - Math.min(...xs)) * margin, h = (Math.max(...ys) - Math.min(...ys)) * margin;
  if (w / h < SHEET_VW / SHEET_VH) w = h * SHEET_VW / SHEET_VH; else h = w * SHEET_VH / SHEET_VW;
  return [cx - w / 2, cy - h / 2, w, h];
}

const SHEET = { cur: () => '', cache: {} };
function sheetSet(key, make){ return SHEET.cache[key] || (SHEET.cache[key] = PM.buildSet(make())); }

function sheetStates(set, t){
  return Object.fromEntries(set.props.map(p => [p.id, sheetState(p.def, t)]));
}

// name labels lying on the floor in front of each prop (reading along the row)
function sheetLabels(labels, z){
  return labels.map(([x, y, n]) => { const o = P(x, y, z);
    return `<text transform="${txM(o, Dv(0, -1, 0), Dv(1, 0, 0))}" font-size="3.4" fill="#857d6e" text-anchor="middle" font-family="ui-monospace,Menlo,monospace" font-weight="800" letter-spacing=".06em">${n.replace(/_/g, ' ').toUpperCase()}</text>`; }).join('');
}

function sheetDraw(set, t, view, labels = null){
  const hide = set.cutaway(view, null), states = sheetStates(set, t), d = set.draw(states, { view, t, hide });
  return d.ground + (labels ? sheetLabels(labels, set.base + .1) : '') + `<g opacity=".85">${d.shadows.map(s => castShadow(s, set.base, d.clip)).join('')}</g>` + byDepth(d.parts);
}

function sheetClip(name){
  const lib = (window.__LIBRARY && window.__LIBRARY.sets) || {}, libNames = Object.keys(lib).sort();
  if (name === 'props'){
    const cat = SHEET.cat || (SHEET.cat = sheetCatalogue()), set = sheetSet('props', () => cat.spec), n = cat.frames.length;
    const all = { c: set.center.slice(0, 2).concat([10]), e: Math.max(set.size[0], set.size[1]) * .55 };
    const keys = [{ t: 0, yaw: 45, pitch: 34, ...all }, { t: 2.5, yaw: 45, pitch: 34, ...all }];
    cat.frames.forEach((fr, i) => { keys.push({ t: 4 + i * 2.2, yaw: 40, pitch: 28, c: fr.c, e: fr.e }, { t: 5.4 + i * 2.2, yaw: 50, pitch: 28, c: fr.c, e: fr.e }); });
    const dur = 4 + n * 2.2 + 1;
    return { dur, frame: t => { const c = camAtKeys(keys, t, () => [0, 0, 0]); return { cam: c, svg: () => sheetDraw(set, t, c, cat.labels) }; } };
  }
  const [kind, arg] = name.split(':');
  if (kind === 'prop' && arg){
    const def = PM.get('prop', arg), set = sheetSet(name, () => ({ ground: 'plain', bounds: [-60, -60, 60, 60], base: 3,
      props: [Object.assign({ id: arg, type: arg, at: [0, 0] }, SHEET_PARAMS[arg] || {})] }));
    const s = set.props[0].size, r = Math.max(s[0], s[1]) / 2 + 4, bx = [[-r, -r, 3], [r, r, 3 + s[2] + 2]];
    return { dur: 8, frame: t => { const cam = { yaw: 30 + 45 * t, pitch: 28, box: bx };
      return { cam, svg: () => sheetDraw(set, t, cam) }; } };
  }
  if (kind === 'ground' && arg){
    PM.get('ground', arg);
    const set = sheetSet(name, () => ({ ground: arg === 'street' ? { type: 'street', pavements: [[-60, -60, -25, 60]] } : arg, bounds: [-60, -60, 60, 60], props: [] }));
    return { dur: 4, frame: t => { const cam = { yaw: 30 + 22 * t, pitch: 32, c: [0, 0, 3], e: 70 }; return { cam, svg: () => sheetDraw(set, t, cam) }; } };
  }
  const orbit = (setName, dur, turn) => {
    const set = sheetSet("set:" + setName, () => setName);
    const e = Math.max(set.size[0], set.size[1]) * .62;
    return t => { const cam = { yaw: 30 + turn * t / dur, pitch: 30, c: [set.center[0], set.center[1], 12], e }; return { cam, svg: () => sheetDraw(set, t, cam) }; };
  };
  if (kind === 'set' && arg){
    if (!lib[arg]) throw new Error(`set-sheet: no set '${arg}' (known: ${libNames.join(', ')})`);
    return { dur: 12, frame: orbit(arg, 12, 360) };
  }
  if (name === 'sets'){
    const fr = libNames.map(n => orbit(n, 6, 180));
    return { dur: 6 * libNames.length, frame: t => { const i = Math.min(libNames.length - 1, Math.floor(t / 6)); return fr[i](t - 6 * i); } };
  }
  throw new Error(`set-sheet: no clip '${name}' (clips: props, sets, ${libNames.map(n => 'set:' + n).join(', ')}, prop:<${PM.list('prop').join('|')}>, ground:<${PM.list('ground').join('|')}>)`);
}

(function(){
  const css = document.createElement('style'); css.textContent = FILM_CSS; document.head.appendChild(css);
  const ui = mountFigure({ fig: '00', title: 'Set sheet', size: [200, 200, 60], center: [0, 0], palette: 'cobalt', credit: false,
    turn: 'full', state: {}, buttons: [], scene: () => SHEET.cur() });
  const clips = {};
  window.__seek = (name, t) => {
    const clip = clips[name] || (clips[name] = sheetClip(name));
    const fr = clip.frame(Math.max(0, Math.min(clip.dur, t))), c = fr.cam;
    setView(c.yaw, c.pitch); worldLight(SHEET_AZ);
    const vb = c.box ? sheetFit(c.box) : frameBox(c.c, c.e, SHEET_VW, SHEET_VH);
    INK_K = vb[2] / 720;
    document.getElementById('fdefs').innerHTML = filterFor(INK_K);
    document.getElementById('fig').setAttribute('viewBox', vb.map(v => v.toFixed(2)).join(' '));
    SHEET.cur = fr.svg; ui.render();
    return clip.dur;
  };
  const libNames = Object.keys((window.__LIBRARY && window.__LIBRARY.sets) || {}).sort();
  window.__clips = Object.assign({ props: null, sets: null }, ...libNames.map(n => ({ ['set:' + n]: null })));
  window.__SHEET = { SHEET, sheetClip, sheetState, sheetCatalogue, sheetAllProps };
  const q = new URLSearchParams(location.search);
  window.__seek(q.get('clip') || 'props', +(q.get('t') || 0));
})();
