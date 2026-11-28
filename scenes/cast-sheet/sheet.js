/* CAST SHEET: every kind and every library character, drawn cell by cell with one camera (the projection is
   orthographic, so each cell is drawn at the origin and moved on screen). A pure function of (clip, t).

   Clips (window.__seek(name, t) -> duration):
     turnaround      every library character at 8 headings (front, 3/4, side, back ...)
     actions         one character per kind (plus a child and an elder) through every pose key it honours
     actions:<name>  one character through every action
     seeds           seeded looks: human seeds 1-12 and a few for each animal and the robot
     walk / run      every library character walking (running) across its own lane; phase from distance
     char:<name>     one character turning, large
     sheet:<name>    one character's still sheet (bin/film character): 8 headings x every mood, then sitting and walking
   ?clip=NAME&t=SECONDS opens a clip; window.__LIBRARY.characters comes from tools/build_cast_sheet.py. */

(function(){
  const LIB = (window.__LIBRARY && window.__LIBRARY.characters) || {};
  const NAMES = Object.keys(LIB);
  const ACT = Object.fromEntries(NAMES.map(n => [n, PM.character({ from: n })]));
  const CAM = { yaw: 38, pitch: 20 };
  const ACTIONS = ['idle', 'walk', 'run', 'sit', 'wave', 'point', 'talk', 'reach', 'hold', 'give', 'nod', 'lookAt', 'jump'];
  const DUR = { turnaround: 4, actions: 4, seeds: 4, walk: 6, run: 6 };
  const firstOf = kind => kind === 'human' && ACT.mira ? 'mira' : NAMES.find(n => ACT[n].kind === kind);
  const byKind = () => {
    const rows = [];
    for (const k of PM.list('kind')){ const n = firstOf(k); if (n) rows.push(n); }
    for (const age of ['child', 'elder']){ const n = NAMES.find(m => ACT[m].kind === 'human' && ACT[m].look.age === age); if (n) rows.splice(1, 0, n); }
    return [...new Set(rows)];
  };
  const camH = () => CAM.yaw * Math.PI/180;              // a heading that faces the camera
  const showH = a => camH() - (a.kind === 'human' || a.kind === 'robot' ? .45 : 1.15);   // a 3/4 view (animals more side-on)

  // a pose for one action at time t, for an actor standing at the origin facing h
  function actionPose(actor, a, t, h){
    const Hh = actor.height, p = { x: 0, y: 0, h, t, phase: 0 };
    const fwd = [Math.cos(h), Math.sin(h), 0], side = [-Math.sin(h), Math.cos(h), 0];
    const ahead = (d, z, s = 0) => [fwd[0]*d + side[0]*s, fwd[1]*d + side[1]*s, z];
    switch (a){
      case 'walk': p.walk = 1; p.phase = t * 2*Math.PI / 1.1; break;
      case 'run': p.run = 1; p.phase = t * 2*Math.PI / .62; break;
      case 'sit': p.sit = clamp(.35 + .9*Math.sin(t*1.5 + .4)); p.seatZ = actor.kind === 'human' ? Hh*.25 : undefined; break;
      case 'wave': p.wave = 1; break;
      case 'point': p.point = 1; p.pointAt = ahead(40, Hh*.9, -18); break;
      case 'talk': p.talk = 1; break;
      case 'reach': p.reach = 1; p.target = ahead(Hh*.35, Hh*.25 + Hh*.15*Math.sin(t*2), -Hh*.08); break;
      case 'hold': p.hold = 1; p.held = (c, hh) => letterSvg(c, hh); break;
      case 'give': p.give = 1; p.held = (c, hh) => letterSvg(c, hh); p.giveTo = ahead(Hh*.7, Hh*.55, 0); break;
      case 'nod': p.nod = 1; break;
      case 'lookAt': p.lookAt = ahead(30*Math.cos(t*1.3), Hh*(.9 + .5*Math.sin(t*.9)), 60*Math.sin(t*1.3)); break;
      case 'jump': { const u = (t % 1.1) / 1.1; p.jump = Hh*.35*Math.max(0, Math.sin(Math.PI*u*1.25)); break; }
    }
    if (actor.kind === 'bird' && a === 'run'){ p.run = 0; p.fly = 1; p.z = Hh*.8 + Hh*.15*Math.sin(t*2); }
    return p;
  }

  function cell(actor, pose, label, R){
    const out = actor.draw(pose, { base: 0, t: pose.t, view: { yaw: CAM.yaw, pitch: CAM.pitch } });
    const disc = shape(on(PZ(0), ellUV(0, 0, R*.85, R*.85, 30)), '#e6e1d4', .8);
    let parts = [{ box: out.box, svg: out.svg }], sh = castShadow(out.shadowPts, 0);
    if (pose.seatZ && pose.sit > .05){            // a stool to sit on (sheet only)
      const z = pose.seatZ, k = actor.height*.13;
      parts.push({ box: [[-k, -k, 0], [k, k, z]], svg: box(-k, -k, z - 1.2, k, k, z, WOOD, toneI, 1.1) + [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([a, b]) => box(a*k*.8 - .5, b*k*.8 - .5, 0, a*k*.8 + .5, b*k*.8 + .5, z - 1.2, WOOD, toneI, .8)).join('') });
      parts[0].box = [[-.01, -.01, z + 1e-3], [.01, .01, z + .02]];   // the sitter sorts above the stool
      sh += castShadow([[-k, -k, 0], [k, k, 0], [-k, k, z], [k, -k, z]], 0); }
    return disc + `<g opacity=".75">${sh}</g>` + byDepth(parts);
  }
  const esc = s => String(s).replace(/[&<>]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' })[c]);

  // lay out cells [{draw: () => svg, label}] in a grid; returns svg + viewBox
  // the footprint radius and headroom a cell needs for an actor
  const footR = a => a.height*(a.kind === 'dog' || a.kind === 'cat' || a.kind === 'quad' ? .62 : a.kind === 'bird' ? .8 : .46);
  function ext(R, H){ const pts = []; for (const x of [-R, R]) for (const y of [-R, R]) for (const z of [0, H]) pts.push(P(x, y, z));
    const xs = pts.map(p => p[0]), ys = pts.map(p => p[1]); return [Math.min(...xs), Math.min(...ys), Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)]; }
  // lay out cells [{actor, draw(R), label}] in rows of `cols`; each row is as tall as its tallest actor
  function grid(cells, cols, title, Hk = 1.3){
    const Rmax = Math.max(...cells.map(c => c.R || footR(c.actor))), cw = ext(Rmax, 1)[2]*.92, lab = cw*.11;
    let s = '', y = 0;
    for (let r0 = 0; r0 < cells.length; r0 += cols){
      const row = cells.slice(r0, r0 + cols), H = Math.max(...row.map(c => c.H || c.actor.height*Hk)), Rr = Math.max(...row.map(c => c.R || footR(c.actor)));
      const [ex, ey, , eh] = ext(Rr, H);
      row.forEach((c, i) => {
        const R = c.R || footR(c.actor), e0 = ext(R, 0);
        const dx = i*cw + cw/2 - (e0[0] + e0[2]/2), dy = y - ey;
        s += `<g transform="translate(${f(dx)} ${f(dy)})">${c.draw(R)}</g>`;
        if (c.label) s += `<text x="${f(i*cw + cw/2)}" y="${f(y + eh + lab*.75)}" font-size="${f(lab*.5)}" text-anchor="middle" fill="${INK}" font-family="ui-monospace,Menlo,monospace" font-weight="700">${esc(c.label)}</text>`;
      });
      y += eh + lab*1.25;
    }
    const W = Math.min(cols, cells.length)*cw, tH = lab*1.6;
    if (title) s += `<text x="0" y="${f(-tH*.35)}" font-size="${f(lab*.75)}" fill="${INK}" font-family="ui-monospace,Menlo,monospace" font-weight="800" letter-spacing=".06em">${esc(title)}</text>`;
    return { svg: s, box: [-cw*.05, -tH, W + cw*.1, y + tH] };
  }

  const clips = {
    turnaround(t, only){
      const cells = [];
      for (const n of only ? [only] : NAMES) for (let k = 0; k < 8; k++)
        cells.push({ actor: ACT[n], label: k === 0 ? n : `${k*45}°`, draw: R => cell(ACT[n], { x: 0, y: 0, h: camH() + k*Math.PI/4, t }, '', R) });
      return grid(cells, only ? 4 : 16, only ? `TURNAROUND · ${only.toUpperCase()}` : 'CAST SHEET · TURNAROUND (8 HEADINGS)', 1.08);
    },
    actions(t, only){
      const rows = only ? [only] : byKind(), cells = [];
      for (const n of rows) for (const a of ACTIONS)
        cells.push({ actor: ACT[n], label: a === 'idle' ? n : a, draw: R => cell(ACT[n], actionPose(ACT[n], a, t, showH(ACT[n])), '', R) });
      return grid(cells, only ? 7 : ACTIONS.length, only ? `ACTIONS · ${only.toUpperCase()}` : 'CAST SHEET · ACTIONS');
    },
    seeds(t){
      const list = [...Array.from({ length: 12 }, (_, i) => ['human', i + 1]), ...['dog', 'cat', 'bird', 'robot'].flatMap(k => PM.has('kind', k) ? [1, 2, 3, 4].map(s => [k, s]) : [])];
      const acts = list.map(([k, s]) => PM.character({ kind: k, seed: s }));
      const cells = acts.map((a, i) => ({ actor: a, label: `${list[i][0]} ${list[i][1]}`, draw: R => cell(a, { x: 0, y: 0, h: showH(a), t }, '', R) }));
      return grid(cells, 10, 'CAST SHEET · SEEDS (kind + seed = a complete look)');
    },
    lanes(t, run){
      const span = 120, cells = [], dirH = Math.atan2(CAM_R[1], CAM_R[0]), dir = [Math.cos(dirH), Math.sin(dirH), 0];
      for (const n of NAMES){ const a = ACT[n], speed = a.speed * (run ? 2.3 : 1);
        const d = (t*speed) % span, pose = { x: dir[0]*(d - span/2), y: dir[1]*(d - span/2), h: dirH, t, walk: run ? 0 : 1, run: run ? 1 : 0 };
        if (a.kind === 'bird' && run){ pose.run = 0; pose.fly = 1; pose.z = a.height*.8; }
        pose.phase = d / a.strideOf(pose) * 2*Math.PI;
        cells.push({ actor: a, R: span*.55, H: a.height*1.1 + (a.kind === 'bird' && run ? a.height : 0), label: n, draw: () => {
          const side = [-dir[1], dir[0], 0], q = (u, v) => [dir[0]*u + side[0]*v, dir[1]*u + side[1]*v, 0];
          const strip = shape([q(-span/2 - 8, -7), q(span/2 + 8, -7), q(span/2 + 8, 7), q(-span/2 - 8, 7)], '#e6e1d4', .8);
          const ticks = Array.from({ length: 13 }, (_, i) => line([q(-span/2 + i*10, -7), q(-span/2 + i*10, -4)], .6)).join('');
          const out = a.draw(pose, { base: 0, t });
          return strip + ticks + `<g opacity=".75">${castShadow(out.shadowPts, 0)}</g>` + out.svg; } });
      }
      // lanes stacked straight down the frame: a lane's height is the tallest walker plus a little air
      const Hm = Math.max(...cells.map(c => c.H)), o = P(0, 0, 0), side = [-dir[1], dir[0], 0];
      const ends = [P(dir[0]*(-span/2 - 8) + side[0]*7, dir[1]*(-span/2 - 8) + side[1]*7, 0), P(dir[0]*(span/2 + 8) - side[0]*7, dir[1]*(span/2 + 8) - side[1]*7, 0)];
      const x0 = Math.min(ends[0][0], ends[1][0]), x1 = Math.max(ends[0][0], ends[1][0]), top = P(0, 0, Hm)[1] - o[1], laneH = (o[1] - P(0, 0, Hm)[1])*1.25 + 14;
      let svg = '';
      cells.forEach((c, i) => { const dy = i*laneH - top;
        svg += `<g transform="translate(0 ${f(dy)})">${c.draw()}</g><text x="${f(x0 - 4)}" y="${f(o[1] + dy - 2)}" font-size="${f(laneH*.22)}" text-anchor="end" fill="${INK}" font-family="ui-monospace,Menlo,monospace" font-weight="700">${esc(c.label)}</text>`; });
      const title = `<text x="${f(x0 - 66)}" y="${f(o[1] - top - laneH*.55)}" font-size="${f(laneH*.15)}" fill="${INK}" font-family="ui-monospace,Menlo,monospace" font-weight="800">${run ? 'CAST SHEET · RUN (phase from distance; the bird flies)' : 'CAST SHEET · WALK (phase from distance: planted feet stay put)'}</text>`;
      return { svg: svg + title, box: [x0 - 70, o[1] - top - laneH, x1 - x0 + 80, laneH*(cells.length + 1)] };
    },
    sheet(t, n){                                  // bin/film character NAME: every mood at 8 headings, then sitting and walking
      const spec = LIB[n], cells = [], moody = 'mood' in PM.get('kind', ACT[n].kind).params;     // a kind without moods: one standing row
      const MOODS = moody ? ['happy', 'neutral', 'sad', 'surprised'] : ['standing'];
      const by = {}; for (const m of MOODS) by[m] = moody ? PM.character(Object.assign({}, spec, { mood: m, name: n })) : ACT[n];
      const a = ACT[n], rows = [...MOODS.map(m => [m, by[m], {}]), ['sitting', a, { sit: 1, seatZ: a.kind === 'human' || a.kind === 'robot' ? a.height*.25 : undefined }], ['walking', a, { walk: 1, phase: 1.2 }]];
      for (const [label, act, extra] of rows) for (let k = 0; k < 8; k++)
        cells.push({ actor: act, label: k === 0 ? label : `${k*45}°`, draw: R => cell(act, Object.assign({ x: 0, y: 0, h: camH() + k*Math.PI/4, t: .6 }, extra), '', R) });
      return grid(cells, 8, `CHARACTER · ${n.toUpperCase()} · ${a.kind} (8 headings x moods; sitting; walking)`, 1.12);
    },
    char(t, n){
      const a = ACT[n]; if (!a) throw new Error(`cast sheet: no character '${n}' (known: ${NAMES.join(', ')})`);
      const h = camH() + t/6*2*Math.PI;
      return grid([{ actor: a, label: `${n} · ${a.kind}`, draw: R => cell(a, { x: 0, y: 0, h, t }, '', R) }], 1, null, 1.15);
    },
  };

  let cur = { svg: '', box: [0, 0, 100, 100] };
  const VW = () => window.innerWidth || 1920, VH = () => window.innerHeight || 1080;
  const css = document.createElement('style'); css.textContent = FILM_CSS; document.head.appendChild(css);
  const ui = mountFigure({ fig: '00', title: 'Cast sheet', size: [100, 100, 40], center: [50, 50], palette: 'cobalt', credit: false,
    turn: 'full', state: {}, buttons: [], scene: () => cur.svg });

  window.__seek = (name, t) => {
    setView(CAM.yaw, CAM.pitch); worldLight(105);
    let dur;
    const make = () => {
      if (clips[name] && name !== 'char' && name !== 'lanes'){ dur = DUR[name]; return clips[name](t); }
      if (name === 'walk' || name === 'run'){ dur = DUR[name]; return clips.lanes(t, name === 'run'); }
      const n = name.slice(name.indexOf(':') + 1);
      if (name.includes(':') && !ACT[n]) throw new Error(`cast sheet: no character '${n}' (known: ${NAMES.join(', ')})`);
      if (name.startsWith('turn:')){ dur = 4; return clips.turnaround(t, n); }
      if (name.startsWith('char:')){ dur = 6; return clips.char(t, n); }
      if (name.startsWith('sheet:')){ dur = 1; return clips.sheet(t, n); }
      if (name.startsWith('actions:')){ dur = 4; return clips.actions(t, n); }
      throw new Error(`cast sheet: no clip ${name} (clips: ${Object.keys(window.__clips).join(', ')})`);
    };
    // ink weights depend on INK_K (set from the frame), and the frame from the layout: lay out, set INK_K, then draw
    let g = make();
    let [x, y, w, h] = g.box; const A = VW() / VH();
    if (w / h < A){ const w2 = h*A; x -= (w2 - w)/2; w = w2; } else { const h2 = w/A; y -= (h2 - h)/2; h = h2; }
    const pad = w*.03; x -= pad; y -= pad; w += 2*pad; h += 2*pad*(h/w);
    if (INK_K !== w / 720){ INK_K = w / 720; g = make(); }
    document.getElementById('fdefs').innerHTML = filterFor(INK_K);
    document.getElementById('fig').setAttribute('viewBox', [x, y, w, h].map(v => v.toFixed(2)).join(' '));
    cur = g; ui.render();
    return dur;
  };
  window.__clips = Object.assign({ turnaround: 4, actions: 4, seeds: 4, walk: 6, run: 6 },
    ...NAMES.map(n => ({ ['char:' + n]: 6, ['actions:' + n]: 4, ['turn:' + n]: 4 })));
  const q = new URLSearchParams(location.search);
  window.__seek(q.get('clip') || 'turnaround', +(q.get('t') || 0));
})();
