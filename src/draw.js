/* praisonai-motion style draw dispatch (src/style/_draw.js): routes all 3D/2D drawing primitives through the active
   visual style (`PM.draw._active`) on top of src/engine.js.

   Fast-path guarantee: when no custom style is active (`!PM.draw._active`) or during the judge's ID pass
   (`window.__IDBUF`), every primitive delegates directly to core.js with byte-identical output.
   When a custom style IS active, geometry loops (`loft`, `box`, `extrude`, `cyl`, `cylX`, `rod`, `ball`, `board`,
   `castShadow`) route shading, fills, strokes, silhouettes and shadows through the style's `material` and `draw` slots. */
(function(){
  const active = () => (typeof window !== 'undefined' && window.__IDBUF) ? null : (PM.draw._active || null);
  const sctxOf = S => ({ params: S.params, style: S, inkK: INK_K, yaw: YAW, pitch: PITCH, light: L, lightIn: LIN, sh: SH });
  const wrapShade = sh => sh === tone ? D.tone : sh === toneI ? D.toneI : sh;

  const D = PM.draw = {
    _active: null,
    core: { shape, fill, face, ink, line, hullInk, loft, openShell, box, cyl, cylX, rod, ball, board, extrude, castShadow, tone, toneI, matOf, INK, SHADOW },
    inkColor(){ const S = active(); return (S && S.inkColor) || INK; },
    shadowColor(){ const S = active(); return (S && S.shadowColor) || SHADOW; },

    matOf(hex){
      const S = active();
      return S && S.material && S.material.matOf ? S.material.matOf(hex, sctxOf(S)) : matOf(hex);
    },
    tone(n, m){
      const S = active();
      return S && S.material && S.material.shade ? S.material.shade(n, m, false, sctxOf(S)) : tone(n, m);
    },
    toneI(n, m){
      const S = active();
      return S && S.material && S.material.shade ? S.material.shade(n, m, true, sctxOf(S)) : toneI(n, m);
    },
    fill(d, c, extra = ''){
      const S = active();
      return S && S.draw && S.draw.fill ? S.draw.fill(d, c, extra, sctxOf(S)) : fill(d, c, extra);
    },
    face(d, c, meta = null){
      const S = active();
      return S && S.draw && S.draw.face ? S.draw.face(d, c, meta, sctxOf(S)) : face(d, c);
    },
    ink(d, w = 1.0, col = null, meta = null){
      const S = active();
      if (!S){
        return col != null
          ? `<path d="${d}" fill="none" stroke="${col}" stroke-width="${w}" stroke-linejoin="round" stroke-linecap="round"/>`
          : ink(d, w);
      }
      if (S.draw && S.draw.ink) return S.draw.ink(d, w, col, meta, sctxOf(S));
      return `<path d="${d}" fill="none" stroke="${col || S.inkColor || INK}" stroke-width="${w}" stroke-linejoin="round" stroke-linecap="round"/>`;
    },
    line(pts, w = .9, col = null, meta = null){
      const S = active();
      if (!S && col == null) return line(pts, w);
      return D.ink(pd(pts, false), w, col, meta || { kind: 'line' });
    },
    hullInk(pts3, w = 1.4, meta = null){
      const S = active();
      if (!S) return hullInk(pts3, w);
      const h = hull(pts3.map(p => P(...p)));
      let a = 0, per = 0;
      for (let i = 0; i < h.length; i++){ const p = h[i], q = h[(i + 1) % h.length]; a += p[0] * q[1] - q[0] * p[1]; per += Math.hypot(q[0] - p[0], q[1] - p[1]); }
      const thick = per ? Math.abs(a) / per / (INK_K * INK_REF_VB) : 0;
      const effW = Math.min(w, .9 + 20 * thick);
      if (S.draw && S.draw.hullInk) return S.draw.hullInk(h, effW, w, meta, sctxOf(S));
      return D.ink(sp(h), effW, null, meta || { kind: 'hull' });
    },
    shape(pts, c, w = .9, meta = null){
      const S = active();
      if (!S) return shape(pts, c, w);
      const d = pd(pts), m = meta || { kind: 'shape' };
      const fSvg = S.draw && S.draw.face ? S.draw.face(d, c, m, sctxOf(S)) : D.fill(d, c);
      return fSvg + (w ? D.ink(d, w, null, m) : '');
    },
    loft(A, B, colour, flip = false, meta = null){
      const S = active();
      if (!S) return loft(A, B, colour, flip);
      const n = A.length, cen = avg(A.concat(B)); let s = '';
      for (let i = 0; i < n; i++){
        const a0 = A[i], a1 = A[(i + 1) % n], b1 = B[(i + 1) % n], b0 = B[i];
        let nr = norm(cross(sub(a1, a0), sub(b0, a0)));
        if (!isFinite(nr[0])) continue;
        if (dot(nr, sub(avg([a0, a1, b1, b0]), cen)) < 0) nr = nr.map(v => -v);
        if (flip) nr = nr.map(v => -v);
        if (vis(nr)) s += D.face(pd([a0, a1, b1, b0]), colour(nr), Object.assign({ kind: 'loft', normal: nr }, meta || {}));
      }
      return s;
    },
    openShell(A, B, colour, contents = '', meta = null){
      const S = active();
      if (!S) return openShell(A, B, colour, contents);
      return D.loft(A, B, colour, true, meta) + contents + D.loft(A, B, colour, false, meta);
    },
    box(x0, y0, z0, x1, y1, z1, m, shade = toneI, w = .9){
      const S = active();
      if (!S) return box(x0, y0, z0, x1, y1, z1, m, shade, w);
      const sh = wrapShade(shade);
      const F = [
        [[0, 1, 0],  [[x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]]],
        [[1, 0, 0],  [[x1, y0, z0], [x1, y1, z0], [x1, y1, z1], [x1, y0, z1]]],
        [[0, -1, 0], [[x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1]]],
        [[-1, 0, 0], [[x0, y0, z0], [x0, y1, z0], [x0, y1, z1], [x0, y0, z1]]],
        [[0, 0, 1],  [[x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]]] ];
      return F.filter(([n]) => vis(n)).map(([n, q]) => D.shape(q, sh(n, m), w, { kind: 'box', normal: n })).join('');
    },
    extrude(profileUV, x0, x1, m, shade = tone){
      const S = active();
      if (!S) return extrude(profileUV, x0, x1, m, shade);
      const sh = wrapShade(shade);
      return D.loft(on(PX(x0), profileUV), on(PX(x1), profileUV), n => sh(n, m), false, { kind: 'extrude' });
    },
    cyl(x, y, z0, z1, r, m, shade = toneI, w = 1.2, n = 24){
      const S = active();
      if (!S) return cyl(x, y, z0, z1, r, m, shade, w, n);
      const sh = wrapShade(shade), A = on(PZ(z0), ellUV(x, y, r, r, n)), B = on(PZ(z1), ellUV(x, y, r, r, n));
      return D.loft(A, B, nr => sh(nr, m), false, { kind: 'cyl' })
        + D.face(pd(B), sh([0, 0, 1], m), { kind: 'cyl_cap', normal: [0, 0, 1] })
        + D.hullInk([...A, ...B], w, { kind: 'cyl' })
        + (w ? D.ink(pd(B), w * .8, null, { kind: 'cyl_cap' }) : '');
    },
    cylX(x0, x1, y, z, r, m, shade = toneI, w = 1.1, n = 20){
      const S = active();
      if (!S) return cylX(x0, x1, y, z, r, m, shade, w, n);
      const sh = wrapShade(shade), A = on(PX(x0), ellUV(y, z, r, r, n)), B = on(PX(x1), ellUV(y, z, r, r, n));
      const capB = vis([1, 0, 0]), cap = capB ? B : A, cn = capB ? [1, 0, 0] : [-1, 0, 0];
      return D.loft(A, B, nr => sh(nr, m), false, { kind: 'cylX' })
        + (vis(cn) ? D.face(pd(cap), sh(cn, m), { kind: 'cyl_cap', normal: cn }) : '')
        + D.hullInk([...A, ...B], w, { kind: 'cylX' })
        + (vis(cn) && w ? D.ink(pd(cap), w * .8, null, { kind: 'cyl_cap' }) : '');
    },
    rod(a, b, r, m, shade = toneI, w = 1, r1 = r, n = 16){
      const S = active();
      if (!S) return rod(a, b, r, m, shade, w, r1, n);
      const sh = wrapShade(shade), d = norm(sub(b, a)), u = norm(cross(d, Math.abs(d[2]) < .9 ? [0, 0, 1] : [1, 0, 0])), v = cross(d, u);
      const ring = (p, rr) => Array.from({ length: n }, (_, i) => { const t = i / n * 2 * Math.PI, c = Math.cos(t) * rr, s2 = Math.sin(t) * rr;
        return [p[0] + u[0] * c + v[0] * s2, p[1] + u[1] * c + v[1] * s2, p[2] + u[2] * c + v[2] * s2]; });
      const A = ring(a, r), B = ring(b, r1), capB = vis(d), cap = capB ? B : A, cn = capB ? d : d.map(x => -x);
      return D.loft(A, B, nr => sh(nr, m), false, { kind: 'rod' })
        + (Math.max(r, r1) > 0 ? D.face(pd(cap), sh(cn, m), { kind: 'rod_cap', normal: cn }) + (w ? D.ink(pd(cap), w * .8, null, { kind: 'rod_cap' }) : '') : '')
        + D.hullInk([...A, ...B], w, { kind: 'rod' });
    },
    ball(c, r, m, w = 1.1){
      const S = active();
      if (!S) return ball(c, r, m, w);
      const rings = []; for (let la = -90; la <= 90; la += 22.5){ const a = la * Math.PI / 180;
        rings.push(on(PZ(c[2] + r * Math.sin(a)), ellUV(c[0], c[1], Math.max(.01, r * Math.cos(a)), Math.max(.01, r * Math.cos(a)), 18))); }
      let s = ''; for (let i = 0; i < rings.length - 1; i++) s += D.loft(rings[i], rings[i + 1], n => D.toneI(n, m), false, { kind: 'ball' });
      return s + D.hullInk(rings.flat(), w, { kind: 'ball' });
    },
    board(x0, y0, x1, y1, h = 3, r = 5, m = BOARD){
      const S = active();
      if (!S) return board(x0, y0, x1, y1, h, r, m);
      const A = on(PZ(0), rrUV(x0, y0, x1, y1, r)), B = boardTop(x0, y0, x1, y1, h, r);
      return D.loft(A, B, n => D.toneI(n, m), false, { kind: 'board' })
        + D.face(pd(B), D.tone([0, 0, 1], m), { kind: 'board_top', normal: [0, 0, 1] })
        + D.ink(pd(B), 1, null, { kind: 'board_top' })
        + D.hullInk([...A, ...B], 1.8, { kind: 'board' });
    },
    castShadow(pts3, z0 = 0, clip = null){
      const S = active();
      if (!S) return castShadow(pts3, z0, clip);
      if (S.draw && S.draw.shadow) return S.draw.shadow(pts3, z0, clip, sctxOf(S));
      const k = SHADOW_LEN / SHADOW_K, [sx, sy] = yawTurn(SH);
      const s = D.fill(sp(hull(pts3.map(([x, y, z]) => P(x + (z - z0) * sx * k, y + (z - z0) * sy * k, z0)))), S.shadowColor || SHADOW);
      return clip ? clipTo(clip, s) : s;
    },
  };
})();
