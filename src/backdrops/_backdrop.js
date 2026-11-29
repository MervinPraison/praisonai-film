/* praisonai-motion backdrops (docs/architecture.md "Locations and worlds"): 2-3 seeded silhouette bands on the horizon
   (hills, a skyline, a treeline, the sea) between the sky and the ground carried on past the set, each paler the
   farther it is, fading into the haze. One backdrop = one file: PM.define('backdrop', NAME, {doc, grounds, params,
   bands(p) -> [{dist, height, kind, freq, color?}, ...] far to near}). A band's kind is the shape of its top:

     smooth   rolling hills (three seeded sines)     blocks   buildings with flat roofs (lit windows at dusk and night)
     crowns   a row of round tree crowns             flat     the sea: a level band with a bright line

   The film opts in (old films never change): backdrop: auto (picked from the set's ground: grass hills, a street a
   skyline, a room a treeline, sand the sea), backdrop: skyline, or backdrop: {type: hills, seed: 4, height: 1.3}.
   A band is anchored to the world: as a camera turns, its shapes slide by the angle turned (the farther the band, the
   more it moves on screen), so a cut keeps the same hills behind the same side of the set. Drawn with the sky
   (never under the env's grade), its colours from the env (far, haze), magenta when the tests probe the sky. */

(function(){
  const hash = (i, k = 0) => { const x = Math.sin(i * 127.1 + k * 311.7) * 43758.5453; return x - Math.floor(x); };
  const AUTO = { grass: 'hills', plain: 'hills', floor: 'treeline', street: 'skyline', sand: 'sea' };
  const FADE = [.58, .38, .2];                      // far, middle, near: how much of the haze is in the band's colour

  // the band's height at azimuth a (radians) for band b (heights in world units)
  const SHAPES = {
    smooth(b, a, sd){ let v = 0; for (let k = 0; k < 3; k++) v += Math.sin(a * b.freq * (k + 1) * 1.7 + hash(sd, k) * 6.28) / (k + 1.4);
      return b.height * (.55 + .32 * v); },
    blocks(b, a, sd){ const n = b.freq * 24, i = Math.floor((a / (2 * Math.PI)) * n + 1e6), u = hash(i, sd);
      return b.height * (.35 + .65 * u) * (hash(i, sd + 9) < .12 ? .25 : 1); },
    crowns(b, a, sd){ const n = b.freq * 40, x = (a / (2 * Math.PI)) * n + 1e6, i = Math.floor(x), f = x - i;
      let h = 0; for (const j of [i - 1, i, i + 1]){ const c = j + .5 + (hash(j, sd) - .5) * .4, r = .55 + .3 * hash(j, sd + 3), d = x - c;
        if (Math.abs(d) < r) h = Math.max(h, (.55 + .45 * hash(j, sd + 5)) * Math.sqrt(1 - (d / r) ** 2)); }
      return b.height * (.45 + .55 * h); },
    flat(b){ return b.height; },
  };

  PM.Backdrop = {
    AUTO, SHAPES,
    make(spec, W){
      const g = W.set.spec && W.set.spec.ground, ground = typeof g === 'string' ? g : (g && g.type) || 'plain';
      let o = typeof spec === 'string' ? { type: spec } : Object.assign({}, spec || {});
      if (o.type == null || o.type === 'auto'){ const t = AUTO[ground] || PM.list('backdrop').find(n => (PM.get('backdrop', n).grounds || []).includes(ground)) || 'hills'; o.type = t; }
      if (!PM.has('backdrop', o.type)) throw new Error(`backdrop: '${o.type}' is not one of auto, ${PM.list('backdrop').join(', ')}`);
      const def = PM.get('backdrop', o.type), p = PM.params(def, o);
      const [x0, y0, x1, y1] = W.bounds, D = Math.max(x1 - x0, y1 - y0);
      const bands = def.bands(p).map(b => Object.assign({ freq: 1, kind: 'smooth' }, b, { height: b.height * (p.height || 1) }));   // a share of the frame's height
      const B = { type: o.type, def, p, bands, D };
      B.draw = X => drawBands(W, B, X);
      return B;
    },
  };

  // X = {frame, yh, c (the camera now), t, E (env or undefined)}
  function drawBands(W, B, X){
    const { frame, yh, c } = X, E = X.E, D = B.D;
    if (!(yh > frame[1])) return '';                                       // the horizon is above the frame: nothing to see
    const o = P(W.center[0], W.center[1], W.base), zs = P(W.center[0], W.center[1], W.base + 1)[1] - o[1];   // screen y per unit up (< 0)
    if (!(zs < -.05)) return '';                                           // straight down: no horizon
    const yaw = c.yaw * Math.PI / 180, R = CAM_R, pr = P(W.center[0] + R[0], W.center[1] + R[1], W.base);   // the projection in use
    // far scenery keeps its size on screen whatever the camera's distance (only its direction matters): a band's height is a
    // share of the frame's height (less the steeper the camera looks down), and a screen column is an azimuth: FOV radians
    // across the frame, centred on the way the camera looks, so a turn of the camera slides the hills by the angle turned
    const sx = Math.sign(pr[0] - o[0]) || 1, cosP = Math.min(1, -zs / (Math.hypot(pr[0] - o[0], pr[1] - o[1]) || 1)), Hs = frame[3] * cosP;
    const FOV = .9, xc = frame[0] + frame[2] / 2, azOf = x => yaw + sx * (x - xc) / frame[2] * FOV;
    const haze = E ? E.haze : '#d8e6ec', far = (E && E.far) || B.p.color || B.def.color || '#8fb3a0', probe = window.__SKY_PROBE;
    const night = E && E.lamps ? (E.glow || 0) : 0, fog = E ? (E.fog || 0) : 0, wk = frame[2] / 1920;
    const n = B.bands.length, N = 160, out = [];
    const dark = E ? (E.dark || 0) : 0, f1 = v => v.toFixed(1);
    B.bands.forEach((b, k) => {
      const fade = Math.min(.95, (FADE[Math.max(0, FADE.length - n + k)] + fog * .45) * (1 - .55 * dark)), col0 = mix(b.color || far, haze, fade), col = E && E.graded ? PM.Env.gradeHex(E.matrix, col0) : col0;   // graded like the ground below it
      const shape = SHAPES[b.kind] || SHAPES.smooth, sd = (B.p.seed || 1) * 13 + k * 7, toX = a => xc + sx * (a - yaw) / FOV * frame[2];
      const ink = k === n - 1 && !probe ? ` stroke="${mix(col, '#231e16', .45)}" stroke-width="${(1.2 * wk).toFixed(2)}" stroke-opacity=".5"` : '';
      const base = yh + frame[3] * .01;
      if (b.kind === 'blocks'){                                             // buildings: flat roofs, a grid of windows
        const cells = b.freq * 24, aL = azOf(frame[0]), aR = azOf(frame[0] + frame[2]);
        const j0 = Math.floor(Math.min(aL, aR) / (2 * Math.PI) * cells) - 1, j1 = Math.ceil(Math.max(aL, aR) / (2 * Math.PI) * cells) + 1;
        let body = '', win = '';
        for (let j = j0; j <= j1; j++){
          const a0 = j / cells * 2 * Math.PI, a1 = (j + 1) / cells * 2 * Math.PI, h = shape(b, (a0 + a1) / 2, sd);
          let x0 = toX(a0), x1 = toX(a1); if (x0 > x1) [x0, x1] = [x1, x0];
          const g = (x1 - x0) * .06; x0 += g; x1 -= g;
          const top = yh - h * Hs;
          body += `<rect x="${f1(x0)}" y="${f1(top)}" width="${f1(x1 - x0)}" height="${f1(base - top)}"/>`;
          if (probe || h < b.height * .3) continue;
          const ww = Math.max(2 * wk, (x1 - x0) / 9), wh = ww * 1.3, cols = Math.max(1, Math.floor((x1 - x0) / (ww * 2.2))), rows = Math.max(1, Math.floor((base - top) / (wh * 2.2)) - 1);
          for (let c = 0; c < cols; c++) for (let r = 0; r < rows; r++){
            const lit = hash(j * 31 + c * 7 + r, sd) < (night > 0 ? .25 + .35 * night : 0);
            if (!lit && night > 0) continue;
            const wx = x0 + (x1 - x0) * (c + .5) / cols - ww / 2, wy = top + wh * 1.4 + r * wh * 2.2;
            win += `<rect x="${f1(wx)}" y="${f1(wy)}" width="${f1(ww)}" height="${f1(wh)}"/>`; } }
        out.push(`<g fill="${probe ? '#ff00ff' : col}"${ink}>${body}</g>`);
        if (win) out.push(night > 0 ? `<g fill="#ffd98a" opacity="${(.55 + .4 * night).toFixed(2)}">${win}</g>` : `<g fill="${mix(col, '#ffffff', .25)}" opacity=".5">${win}</g>`);
        return; }
      const pts = [];
      for (let i = 0; i <= N; i++){
        const x = frame[0] + frame[2] * i / N;
        pts.push([x, yh - Math.max(0, shape(b, azOf(x), sd)) * Hs]); }
      const d = `M${f1(frame[0])} ${f1(base)}` + pts.map(q => `L${f1(q[0])} ${f1(q[1])}`).join('') + `L${f1(frame[0] + frame[2])} ${f1(base)}Z`;
      out.push(`<path d="${d}" fill="${probe ? '#ff00ff' : col}"${ink}/>`);
      if (b.kind === 'flat' && !probe) out.push(`<path d="M${f1(frame[0])} ${f1(yh - b.height * Hs)}H${f1(frame[0] + frame[2])}" stroke="${mix(col, '#ffffff', .5)}" stroke-width="${(1.5 * wk).toFixed(2)}"/>`);
    });
    return out.join('');
  }
})();
