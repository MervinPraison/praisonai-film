/* praisonai-motion cast kit: the shared parts every body rig (src/kinds/*.js) is built from, and PM.character.
   The file name starts with '_' so it sorts (and loads) before the kinds that use it.

   PM.character(spec, library?) -> actor (docs/architecture.md §2.7)
     spec    = {kind: 'human', ...params}, or {from: 'mira', ...overrides}, or a library name; `seed: N` picks a
               complete look from library/pools/<kind>.yaml (_pool.js; or a kind's own seedLook) and any slot the spec gives wins.
     library = name -> parsed YAML ({kind, ...params, doc}); default window.__LIBRARY.characters
     actor   = {name, kind, look, stride, height, strideOf(pose), speed, draw(pose, ctx), anchors(pose, ctx)}
   Gait contract: phase = distance walked / stride * 2π (one phase cycle = two steps). For running, integrate with
   actor.strideOf(pose) (a longer cycle); with the plain stride a runner takes short quick steps, still without sliding.

   CAST (global) holds the drawing helpers: mat, basis, pt, rot, ik, footCycle, blob, obox, bar, flap, rng, pick,
   biped (a jointed two-legged skeleton) and quadruped (a four-legged one). Everything is a pure function of the pose. */

(function(){
  const UP = [0, 0, 1];
  const NAMED = { metal: METAL, clear: CLEAR, ceramic: CERAMIC, dark: DARK, wood: WOOD, board: BOARD };

  // a colour from YAML: '#rrggbb', '#rgb', a palette name (PALS) or a named material; {l,m,d} passes through
  function mat(c){
    if (c && typeof c === 'object' && c.l && c.m && c.d) return c;
    c = PM.palette ? PM.palette.resolve(c) : c;                  // the film's theme: (src/palette.js)
    if (typeof c === 'string'){
      if (PALS[c]) return PALS[c];
      if (NAMED[c]) return NAMED[c];
      const lib = PM.palette && PM.palette.lookup(c); if (lib) return lib;   // library/palettes (monk-05, navy, ...)
      if (/^#[0-9a-f]{6}$/i.test(c)) return PM.draw.matOf(c.toLowerCase());
      if (/^#[0-9a-f]{3}$/i.test(c)) return PM.draw.matOf('#' + [...c.slice(1)].map(x => x + x).join('').toLowerCase());
    }
    throw new Error(`colour ${JSON.stringify(c)}: give '#rrggbb' or a palette name (${[...Object.keys(PALS), ...Object.keys(NAMED), ...(PM.palette ? PM.palette.names() : [])].join(', ')})`);
  }

  // body axes for heading h (radians) and a nose-up pitch: fw forward, sd to the body's left, up
  function basis(h, pitch = 0){
    const f0 = [Math.cos(h), Math.sin(h), 0], sd = [-Math.sin(h), Math.cos(h), 0];
    return { fw: add3(mul3(f0, Math.cos(pitch)), mul3(UP, Math.sin(pitch))), sd, up: add3(mul3(UP, Math.cos(pitch)), mul3(f0, -Math.sin(pitch))) };
  }
  const pt = (o, B, a, b, c) => add3(o, mul3(B.fw, a), mul3(B.sd, b), mul3(B.up, c));
  // turn v about a unit axis by angle a (Rodrigues)
  function rot(v, ax, a){ const c = Math.cos(a), s = Math.sin(a);
    return add3(mul3(v, c), mul3(cross(ax, v), s), mul3(ax, dot(ax, v) * (1 - c))); }

  // two-bone reach: root a, target c, bone lengths l1, l2; the joint bends toward `hint`. Returns {mid, end}
  function ik(a, c, l1, l2, hint){
    const v = sub(c, a), d0 = Math.hypot(...v) || 1e-6, dir = mul3(v, 1 / d0);
    const d = clamp(d0, Math.abs(l1 - l2) + 1e-3, (l1 + l2) * .9995);
    const x = (l1*l1 - l2*l2 + d*d) / (2*d), hgt = Math.sqrt(Math.max(0, l1*l1 - x*x));
    let b = sub(hint, mul3(dir, dot(hint, dir))); const bl = Math.hypot(...b);
    b = bl < 1e-6 ? norm(cross(dir, Math.abs(dir[2]) < .9 ? UP : [1, 0, 0])) : mul3(b, 1 / bl);
    return { mid: add3(a, mul3(dir, x), mul3(b, hgt)), end: add3(a, mul3(dir, d)) };
  }

  /* one foot through the gait cycle: S = distance per cycle, beta = share of the cycle on the ground.
     On the ground the foot's offset (along the heading, from the hip) falls by exactly what the body travels, so a
     planted foot never slides; in the air it swings forward and lifts. */
  function footCycle(ph, S, beta, lift){
    const u = ((ph / (2*Math.PI)) % 1 + 1) % 1;
    if (u < beta) return { off: S*beta*(.5 - u/beta), lift: 0, stance: true, u };
    const s = (u - beta) / (1 - beta), e = s*s*(3 - 2*s);
    return { off: S*beta*(e - .5), lift: Math.sin(Math.PI*s) * lift, stance: false, u };
  }

  // an ellipsoid on axes B (radii along fw, sd, up), shaded in three flat tones, inked round its silhouette
  function blob(c, B, rf, rs, ru, m, w = 1.1, n = 16, rings = 8){
    const R = [];
    for (let i = 0; i < rings; i++){ const a = -Math.PI/2 + Math.PI*i/(rings - 1), k = Math.max(.02, Math.cos(a)), cu = Math.sin(a);
      R.push(Array.from({ length: n }, (_, j) => { const t = j/n*2*Math.PI; return pt(c, B, rf*k*Math.cos(t), rs*k*Math.sin(t), ru*cu); })); }
    let s = ''; for (let i = 0; i < R.length - 1; i++) s += PM.draw.loft(R[i], R[i+1], nn => PM.draw.toneI(nn, m), false, { kind: 'blob' });
    return s + PM.draw.hullInk(R.flat(), w, { kind: 'blob' });
  }
  // the upper half of an ellipsoid (caps, hats, hair over a crown)
  function dome(c, B, rf, rs, ru, m, w = 1.1, n = 16){
    const R = [];
    for (let i = 0; i < 5; i++){ const a = Math.PI/2*i/4, k = Math.max(.02, Math.cos(a)), cu = Math.sin(a);
      R.push(Array.from({ length: n }, (_, j) => { const t = j/n*2*Math.PI; return pt(c, B, rf*k*Math.cos(t), rs*k*Math.sin(t), ru*cu); })); }
    let s = vis(mul3(B.up, -1)) ? PM.draw.fill(pd(R[0]), m.d) : '';
    for (let i = 0; i < R.length - 1; i++) s += PM.draw.loft(R[i], R[i+1], nn => PM.draw.toneI(nn, m), false, { kind: 'dome' });
    return s + PM.draw.hullInk(R.flat(), w, { kind: 'dome' });
  }
  // a box on any axes: centre c, half sizes along B.fw, B.sd, B.up
  function obox(c, B, hf, hs, hu, m, w = 1){
    const V = (a, b, d) => pt(c, B, a*hf, b*hs, d*hu), neg = v => mul3(v, -1);
    const F = [[B.fw, [V(1,-1,-1), V(1,1,-1), V(1,1,1), V(1,-1,1)]], [neg(B.fw), [V(-1,-1,-1), V(-1,-1,1), V(-1,1,1), V(-1,1,-1)]],
      [B.sd, [V(-1,1,-1), V(-1,1,1), V(1,1,1), V(1,1,-1)]], [neg(B.sd), [V(-1,-1,-1), V(1,-1,-1), V(1,-1,1), V(-1,-1,1)]],
      [B.up, [V(-1,-1,1), V(1,-1,1), V(1,1,1), V(-1,1,1)]], [neg(B.up), [V(-1,-1,-1), V(-1,1,-1), V(1,1,-1), V(1,-1,-1)]]];
    return F.filter(([n]) => vis(n)).map(([n, q]) => PM.draw.shape(q, PM.draw.toneI(n, m), w*.6, { kind: 'obox', normal: n })).join('') + PM.draw.hullInk(F.flatMap(x => x[1]), w, { kind: 'obox' });
  }
  // a square-section bar from a to b (robot limbs); `ref` says which way its sides face
  function bar(a, b, hs, hu, m, w = 1, ref = UP){
    const d = sub(b, a), l = Math.hypot(...d) || 1e-6, fw = mul3(d, 1/l);
    let s0 = sub(ref, mul3(fw, dot(ref, fw))); if (Math.hypot(...s0) < 1e-4) s0 = cross(fw, [1, 0, 0]);
    const sd = norm(s0), up = cross(fw, sd);
    return obox(mid3(a, b), { fw, sd, up }, l/2, hs, hu, m, w);
  }
  // a thin flat piece seen from either side (ears, wings, brims, tails)
  function flap(pts, m, w = .9){
    let n = norm(cross(sub(pts[1], pts[0]), sub(pts[2], pts[0]))); if (!vis(n)) n = mul3(n, -1);
    return PM.draw.shape(pts, PM.draw.toneI(n, m), w, { kind: 'flap', normal: n });
  }
  /* a shell over part of a sphere (or an ellipsoid: r = [along fw, sd, up]): hair over a crown, a beard, a bird's
     belly. mask(n) is > 0 inside, for a unit direction n = [forward, left, up] on axes B (a boolean works, with stepped
     edges). Patches are clipped along mask = 0, so the edge is smooth; it is inked, and so is the shell's silhouette. */
  function shell(c, B, r, m, mask, w = 1.1){
    const NL = 16, NO = 28, R3 = Array.isArray(r) ? r : [r, r, r];
    const V = (i, j) => { const la = -Math.PI/2 + Math.PI*i/NL, lo = 2*Math.PI*j/NO; return [Math.cos(la)*Math.cos(lo), Math.cos(la)*Math.sin(lo), Math.sin(la)]; };
    const val = q => { const v = mask(q); return typeof v === 'number' ? v : v ? 1 : -1; };
    const W = q => pt(c, B, R3[0]*q[0], R3[1]*q[1], R3[2]*q[2]);
    const nrm = (i, j) => { const q = V(i + .5, j + .5); return norm(pt([0, 0, 0], B, q[0]/R3[0], q[1]/R3[1], q[2]/R3[2])); };
    const F = []; for (let i = 0; i <= NL; i++){ F.push([]); for (let j = 0; j <= NO; j++) F[i].push(val(V(i, j))); }
    const any = (i, j) => { if (i < 0 || i >= NL) return false; j = (j + NO) % NO; return F[i][j] > 0 || F[i][j+1] > 0 || F[i+1][j+1] > 0 || F[i+1][j] > 0; };
    const lerpQ = (a, b, k) => [0, 1, 2].map(x => a[x] + (b[x] - a[x])*k);
    let s = '', edges = '';
    for (let i = 0; i < NL; i++) for (let j = 0; j < NO; j++){
      if (!any(i, j)) continue;
      const n = nrm(i, j); if (!vis(n)) continue;
      const cq = [V(i, j), V(i, j + 1), V(i + 1, j + 1), V(i + 1, j)], cv = [F[i][j], F[i][j+1], F[i+1][j+1], F[i+1][j]];
      const poly = [], cuts = [];
      for (let k = 0; k < 4; k++){ const a = cq[k], b = cq[(k + 1) % 4], va = cv[k], vb = cv[(k + 1) % 4];
        if (va > 0) poly.push(a);
        if ((va > 0) !== (vb > 0)){ const x = lerpQ(a, b, va / (va - vb)); poly.push(x); cuts.push(x); } }
      if (poly.length < 3) continue;
      s += PM.draw.face(pd(poly.map(W)), PM.draw.toneI(n, m), { kind: 'shell', normal: n });
      if (cuts.length === 2) edges += PM.draw.line(cuts.map(W), w*.7);
      // silhouette: an edge whose neighbouring patch faces away (or does not exist)
      const nb = [[i - 1, j], [i, j + 1], [i + 1, j], [i, j - 1]];
      for (let k = 0; k < 4; k++){ const [a2, b2] = nb[k];
        if (a2 < 0 || a2 >= NL || !any(a2, b2) || !vis(nrm(a2, (b2 + NO) % NO))){
          if (a2 >= 0 && a2 < NL && any(a2, b2)) {} else if (a2 >= 0 && a2 < NL) continue;   // the cut line already inks an edge into empty space
          const a = cq[k], b = cq[(k + 1) % 4], va = cv[k], vb = cv[(k + 1) % 4];
          if (va <= 0 && vb <= 0) continue;
          const p0 = va > 0 ? a : lerpQ(a, b, va / (va - vb)), p1 = vb > 0 ? b : lerpQ(a, b, va / (va - vb));
          edges += PM.draw.line([W(p0), W(p1)], w); } }
    }
    return s + edges;
  }
  // a smooth tube through 3D points (tails, straps): a ribbon outlined in screen space, round at the tip
  function tube(pts, r0, r1, m, w = 1){
    const n = pts.length, L = [], R = [];
    for (let i = 0; i < n; i++){
      const d = norm(sub(pts[Math.min(n - 1, i + 1)], pts[Math.max(0, i - 1)])), side = norm(cross(d, CAM_V)), r = lerp(r0, r1, i/(n - 1));
      L.push(add3(pts[i], mul3(side, r))); R.push(add3(pts[i], mul3(side, -r)));
    }
    return PM.draw.shape([...L, ...R.reverse()], PM.draw._active ? PM.draw.toneI([0, 0, 1], m) : m.m, w, { kind: 'tube' }) + PM.draw.ball(pts[n - 1], r1*1.02, m, w*.6);
  }
  // a dot on a surface, shown only when that side faces the viewer
  function dotOn(p, n, r, col = null){
    if (dot(rotV(n), [1, 1, 1]) / Math.sqrt(3) < .15) return '';
    const q = P(...p); return `<circle cx="${f(q[0])}" cy="${f(q[1])}" r="${+r.toFixed(3)}" fill="${col || PM.draw.inkColor()}"/>`;
  }
  const facesViewer = (n, k = .12) => dot(rotV(n), [1, 1, 1]) / Math.sqrt(3) > k;
  // an eye is drawn when its way faces the viewer this much; what sits over an eye (a lens of a pair of glasses) uses the
  // same, so a lens turned past it is not drawn edge-on as a dark sliver, an eye-patch (tea 10-12 s, ad7e3e5c; P49)
  const EYE_SEEN = .3;

  // deterministic choices for seeded looks
  function rng(seed){ let a = (Math.floor(Number(seed) || 0) * 2654435761) >>> 0 || 0x9e3779b9;
    return () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ t >>> 15, t | 1); t ^= t + Math.imul(t ^ t >>> 7, t | 61); return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
  const pick = (r, list) => list[Math.floor(r() * list.length) % list.length];

  // an eye squashed by a blink b (0 open .. 1 shut): the dot flattens along the face's own up, then is a line (the lid)
  function lidEye(p, n, R, HB, col, b){
    const g3 = v => v.toFixed(3);                       // a blink is small: whole tenths would make it a jagged blob
    if (dot(rotV(n), [1, 1, 1]) / Math.sqrt(3) < .15) return '';
    const q = P(...p), u = P(...add3(p, HB.up)), ul = Math.hypot(u[0] - q[0], u[1] - q[1]) || 1, U = [(u[0] - q[0]) / ul, (u[1] - q[1]) / ul], S = [-U[1], U[0]];
    if (b >= .85) return `<path d="M${g3(q[0] - S[0]*R*1.15)} ${g3(q[1] - S[1]*R*1.15)}L${g3(q[0] + S[0]*R*1.15)} ${g3(q[1] + S[1]*R*1.15)}" fill="none" stroke="${col}" style="stroke-width:${(R*.55).toFixed(3)}px" stroke-linecap="round"/>`;
    const ry = R * (1 - b), pts = Array.from({ length: 16 }, (_, i) => { const a = i / 16 * 2 * Math.PI; return [q[0] + S[0]*R*Math.cos(a) + U[0]*ry*Math.sin(a), q[1] + S[1]*R*Math.cos(a) + U[1]*ry*Math.sin(a)]; });
    return `<path d="M${pts.map(v => g3(v[0]) + ' ' + g3(v[1])).join('L')}Z" fill="${col}"/>`;
  }

  /* A mouth and brows for a mood, on a face whose centre is hc, axes HB, radius r.
     mood: happy | neutral | sad | surprised; talk 0..1 opens the mouth in time with t. moodW {happy, neutral, sad, surprised}
     (life mood, weights summing to 1) blends the per-mood numbers instead; blink 0..1 squashes the eyes (life blink). */
  function moodFace(hc, HB, r, o){
    const dInk = PM.draw.inkColor();
    const { mood = 'happy', talk = 0, t = 0, eyeK = 1, brows = true, eyeCol = dInk, mouthAt = -.3, browCol = dInk, moodW = null } = o;
    // a per-mood number: the mood's own (as before), or the weighted sum over moodW
    const byMood = (tab, dflt) => moodW ? Object.entries(moodW).reduce((a, [m, w]) => a + w * (m in tab ? tab[m] : dflt), 0) : (mood in tab ? tab[mood] : dflt);
    let s = '';
    for (const sg of [1, -1]){
      const n = norm(add3(mul3(HB.fw, .93), mul3(HB.sd, .36*sg), mul3(HB.up, .16)));
      if (!facesViewer(n, EYE_SEEN)) continue;
      const eR = .16*r*eyeK*byMood({ surprised: 1.15 }, 1);
      s += o.blink > .02 ? lidEye(add3(hc, mul3(n, r)), n, eR, HB, eyeCol, o.blink) : dotOn(add3(hc, mul3(n, r)), n, eR, eyeCol);
      if (brows && facesViewer(n, .38)){
        // the brow is drawn in the face's own screen frame (U: the head's up as drawn, S across it), as wide as its 3D
        // span looks from here, its inner end (toward the nose) raised by tilt: a 3D straight bar seen from a high or a
        // side camera turned into a steep slash, inner end down, and read as an angry frown on happy and neutral lines
        // (docs/gaps.md F1). tilt > 0 lifts the inner end (sad: worried), never pulls it down.
        // happy and neutral keep a small inner lift (fk3, round 9: a level bar low on the eye read as a frown in 6 lines)
        const c0 = add3(hc, mul3(n, r*.97), mul3(HB.up, r*byMood({ surprised: o.browOut ? .6 : .42, happy: .34 }, .3))), tilt = byMood({ sad: .12, surprised: .03, happy: .03 }, .02);
        const q0 = P(...c0), qu = P(...add3(c0, mul3(HB.up, r))), ul = Math.hypot(qu[0] - q0[0], qu[1] - q0[1]) || 1;
        const U = [(qu[0] - q0[0]) / ul, (qu[1] - q0[1]) / ul], S = [-U[1], U[0]];
        const qo = P(...add3(c0, mul3(HB.sd, .17*r*sg))), qi = P(...add3(c0, mul3(HB.sd, -.13*r*sg)));
        const across = v => (v[0] - q0[0]) * S[0] + (v[1] - q0[1]) * S[1], xo = across(qo), xi = across(qi);
        const at = (x, y) => [q0[0] + S[0]*x + U[0]*y*ul, q0[1] + S[1]*x + U[1]*y*ul];
        const L = Math.abs(xo - xi), lift = tilt / .3 * L / ul / 2, g3 = v => v.toFixed(3);   // a slope, so a brow seen edge-on stays a short level dash
        // the brow's direction (outer -> inner end) is read twice: in the face's own frame (U) and on the screen (the
        // viewer's up). Perpendicular to U alone, a three-quarter face from a high camera drew the inner end lower on the
        // screen (tea-time Nana "Nearly ready.", street-corner Sam, demo-cams Mira: round 9, fk3). Of the face frame's
        // across and the screen level, take the one whose worse of the two reads lifts the inner end most (the eye line
        // was tried too: near profile it is steep, and a steep brow is a slash whichever end reads as inner).
        const M0 = at((xo + xi) / 2, 0), sgn = Math.sign(xi - xo) || 1;
        const cands = [[S[0]*sgn, S[1]*sgn], [Math.sign(S[0]*sgn) || 1, 0]];
        const rise = e => Math.min(e[0]*U[0] + e[1]*U[1], -e[1]);
        let e = cands[0], best = rise(e);
        for (const c of cands.slice(1)) if (c[0]*S[0]*sgn + c[1]*S[1]*sgn > .5 && rise(c) > best + 1e-9){ e = c; best = rise(c); }
        const nU = [-e[1], e[0]], nn = nU[0]*U[0] + nU[1]*U[1] >= 0 ? nU : [-nU[0], -nU[1]], h = lift * ul;
        const A = [M0[0] - e[0]*L/2 - nn[0]*h, M0[1] - e[1]*L/2 - nn[1]*h], Bp = [M0[0] + e[0]*L/2 + nn[0]*h, M0[1] + e[1]*L/2 + nn[1]*h];
        // an arch (the middle raised) reads friendly at any size; a straight bar low on the eye read stern (round 9: Ada's
        // level brow on her glasses, Sam's on his eyes). The control point lifts the middle by arch x the brow's length.
        const arch = byMood({ happy: .2, neutral: .1, surprised: .2 }, 0) * L, Cq = [M0[0] + nn[0]*2*arch, M0[1] + nn[1]*2*arch];
        const bp = arch > .01 ? `<path d="M${g3(A[0])} ${g3(A[1])}Q${g3(Cq[0])} ${g3(Cq[1])} ${g3(Bp[0])} ${g3(Bp[1])}" fill="none" stroke="${browCol}" style="stroke-width:${(.09*r).toFixed(3)}px" stroke-linecap="round"/>`
          : `<path d="M${g3(A[0])} ${g3(A[1])}L${g3(Bp[0])} ${g3(Bp[1])}" fill="none" stroke="${browCol}" style="stroke-width:${(.09*r).toFixed(3)}px" stroke-linecap="round"/>`;
        // raised brows (surprised) climb into the fringe: drawn over the hair by the caller (o.browOut), in ink so they read
        // on the hair, as brows lifted above the hair line (docs/gaps.md F2: under the fringe they were hidden)
        if (o.browOut && byMood({ surprised: 1 }, 0) > .02) o.browOut.push(bp.replace(`stroke="${browCol}"`, `stroke="${o.browOver || dInk}"`));
        else s += bp;
      }
    }
    const mn = norm(add3(HB.fw, mul3(HB.up, mouthAt*.9))), mc = add3(hc, mul3(mn, r*.99));
    if (!facesViewer(mn, .15)) return s;
    const talkOpen = talk * (.3 + .7*Math.abs(Math.sin(t*9.3)) * (.6 + .4*Math.abs(Math.sin(t*3.1)))), sur = byMood({ surprised: 1 }, 0);
    const open = moodW ? talkOpen * (1 - sur) + .55 * sur : mood === 'surprised' ? .55 : talkOpen;
    const M = (x, y) => add3(mc, mul3(HB.sd, x*r), mul3(HB.up, y*r));
    if (open > .06){
      const w = byMood({ surprised: .13 }, .2), hgt = .04 + open*.16, lift = byMood({ happy: .08, sad: -.03 }, 0);   // lift > 0: the corners go up (F1)
      const pts = Array.from({ length: 12 }, (_, i) => { const a = i/12*2*Math.PI; return M(w*Math.cos(a), hgt*Math.sin(a) + lift*Math.cos(a)*Math.cos(a)); });
      s += PM.draw.shape(pts, '#7a3434', .5, { kind: 'mouth' });
    } else {
      const bend = byMood({ happy: -.1, sad: .08 }, 0);
      s += PM.draw.line([M(-.22, -bend*.2), M(0, bend), M(.22, -bend*.2)].map(p => add3(p, mul3(mn, .02*r))), .55, dInk, { kind: 'mouth' });
    }
    return s;
  }

  /* BIPED: a jointed two-legged skeleton from the pose vocabulary (docs/architecture.md §2.1).
     Q = proportions {thigh, shin, ankleH, foot, hipW, torso, shW, upper, fore, neckL, headR, stoop, stride, runStride,
         swing, K}; G = ground z. Returns every joint, the body and head axes, and the leg/arm chains. */
  function biped(pose, Q, G){
    const h = pose.h || 0, B = basis(h), { fw, sd } = B, t = pose.t || 0;
    const walk = clamp(pose.walk || 0), run = clamp(pose.run || 0), sit = clamp(pose.sit || 0), jump = Math.max(0, pose.jump || 0);
    const gait = clamp(walk + run) * (1 - sit), runK = walk + run > 0 ? run / (walk + run) : 0;
    const Lg = Q.thigh + Q.shin, S = lerp(Q.stride, Q.runStride, runK), beta = lerp(.62, .38, runK), lift = Lg*lerp(.09, .2, runK);
    const ph = pose.phase || 0, u = ((ph / (2*Math.PI)) % 1 + 1) % 1;
    const x = pose.x || 0, y = pose.y || 0, ground = [x, y, G];
    const stand = Q.ankleH + Lg*.985;
    const low = Q.ankleH + Math.sqrt(Math.max(0, (Lg*.995)**2 - (Q.stride*.62*.5)**2));
    const walkZ = lerp(low, stand, .5 - .5*Math.cos(4*Math.PI*(u - .06)));
    const runZ = stand - .1*Lg + .12*Lg*(.5 - .5*Math.cos(4*Math.PI*(u - .19)));
    const seatZ = pose.seatZ != null ? pose.seatZ : G + Q.ankleH + Q.shin + .2*Q.K;
    const hipStand = add3(ground, [0, 0, lerp(stand, lerp(walkZ, runZ, runK), gait)]);
    const hipSit = [x, y, seatZ + 1.3*Q.K];
    const jumpK = clamp(jump / (.3*Lg));
    const sq = pose.squash || 0;                     // pose.squash (jump, sit dip, keys): > 0 crouch, < 0 stretch
    const hip = add3(lerp3(hipStand, hipSit, ease(sit)), [0, 0, jump - Math.max(0, sq) * .22 * Lg]);
    const lean = Q.stoop*(1 - .5*sit) + run*.22*(1 - sit) - .04*sit + .3*Math.max(0, sq), spine = add3(mul3(B.up, Math.cos(lean)), mul3(fw, Math.sin(lean)));
    const neck = add3(hip, mul3(spine, Q.torso * (1 + .035 * (pose.breathe || 0) + .1 * Math.max(0, -sq)))), legs = [], arms = [];   // life breathe: the chest rises
    // legs
    for (const sg of [1, -1]){
      const hj = add3(hip, mul3(sd, Q.hipW*sg));
      const fc = footCycle(ph + (sg > 0 ? 0 : Math.PI), S, beta, lift);
      const standFoot = add3(ground, mul3(sd, Q.hipW*sg*.9), mul3(fw, fc.off*gait), [0, 0, Q.ankleH + fc.lift*gait]);
      const hjS = add3(hipSit, mul3(sd, Q.hipW*sg)), drop = hjS[2] - (G + Q.ankleH);
      const sitFoot = drop >= Q.shin*.98 ? add3(hjS, mul3(fw, Q.thigh*.97), [0, 0, -Q.shin*.97])
        : add3([hjS[0], hjS[1], G + Q.ankleH], mul3(fw, Q.thigh*.95 + Math.sqrt(Math.max(0, Q.shin**2 - drop**2))*.85), mul3(sd, .3*sg*Q.K));
      let target = lerp3(standFoot, sitFoot, ease(sit));
      target = add3(target, [0, 0, jump + Math.min(jump*.55, Lg*.35)]);
      const r = ik(hj, target, Q.thigh, Q.shin, add3(fw, [0, 0, .25 + sit]));
      const ank = r.end, grounded = (fc.stance || gait < .05) && jump < .05 && sit < .5;
      const raise = ank[2] - (G + Q.ankleH);
      let pa = grounded ? Math.asin(clamp(raise / Q.foot, 0, .85)) : (jump > .05 ? .5 : sit > .5 ? (drop >= Q.shin*.98 ? .5 : 0) : .25*Math.sin(Math.PI*clamp((fc.u - beta)/(1 - beta))));
      const toe = add3(ank, mul3(fw, Q.foot*Math.cos(pa)), [0, 0, -Q.foot*Math.sin(pa)]);
      toe[2] = Math.max(toe[2], G + .35*Q.K);
      legs.push({ sg, hj, knee: r.mid, ank, toe, off: fc.off*gait });
    }
    // torso top, shoulders
    const sides = { 1: legs[0], [-1]: legs[1] };
    const Bt = { fw: norm(sub(fw, mul3(spine, dot(fw, spine)))), sd, up: spine }, armL = Q.upper + Q.fore;
    const busyR0 = clamp((pose.reach || 0) + (pose.hold || 0) + (pose.give || 0) + (pose.point || 0)), busyL = clamp((pose.waveHand === 'r' ? 0 : pose.wave || 0) + (pose.carryL || 0)), waveR = pose.waveHand === 'r' ? clamp(pose.wave || 0) : 0, busyR = clamp(busyR0 + waveR);
    for (const sg of [1, -1]){
      const sh = add3(neck, mul3(sd, Q.shW*sg), mul3(spine, -.9*Q.K));
      const swing = -(sides[sg].off / Math.max(1e-6, S*beta*.5)) * Q.swing;   // the arm swings against its own leg
      let tg = add3(sh, mul3(B.up, -armL*.95), mul3(sd, .9*Q.K*sg), mul3(fw, armL*.3*swing*gait*(1 - runK)));
      let hint = add3(mul3(fw, -1), mul3(sd, .4*sg));
      const runT = add3(sh, mul3(B.up, -armL*.5), mul3(fw, armL*(.28 + .32*swing)), mul3(sd, .3*Q.K*sg));
      tg = lerp3(tg, runT, runK*gait);
      // seated: the hands rest on the lap, forward over the thighs, the elbows back and close to the body, so an arm stays
      // inside the chair's width and in front of its back posts (demo-worlds r3: hands out by the hips and the elbows
      // out at the side read as an arm wrapped round the chair's back post; docs/gaps.md Z3)
      const sitK = ease(sit);
      tg = lerp3(tg, add3(hip, mul3(fw, Q.thigh*.8), mul3(sd, Q.hipW*.8*sg), [0, 0, 2.4*Q.K]), sitK);
      hint = lerp3(hint, add3(mul3(fw, -1), mul3(sd, .15*sg), [0, 0, -.6]), sitK);
      tg = lerp3(tg, add3(sh, mul3(B.up, armL*.55), mul3(sd, armL*.45*sg), mul3(fw, armL*.15)), jumpK);
      const busy = sg < 0 ? busyR : busyL, talk = clamp(pose.talk || 0) * (1 - busy);
      if (talk > 0){                                   // small hand gestures while talking
        const g = Math.sin(t*4.1 + sg*1.7), g2 = Math.sin(t*2.3 + sg);
        const tt = add3(sh, mul3(B.up, -armL*(.62 - .1*g2)), mul3(fw, armL*(.38 + .1*g)), mul3(sd, armL*(.12 + .08*g2)*sg*(1 - .8*sitK)));
        tg = lerp3(tg, tt, talk*(sg < 0 ? 1 : .7)); hint = lerp3(hint, add3(mul3(fw, -.5), mul3(sd, sg*(1 - .85*sitK)), [0, 0, -1]), talk);   // seated: the elbow stays in (Z3)
      }
      let point = false;
      if (sg < 0){
        const R = pose.reach || 0, Hd = pose.hold || 0, Gv = pose.give || 0, Pt = pose.point || 0;
        if (R > 0 && pose.target){ const dv = sub(pose.target, sh), dl = Math.min(Math.hypot(...dv), armL*.99);
          tg = lerp3(tg, add3(sh, mul3(norm(dv), dl)), R); hint = lerp3(hint, add3(mul3(sd, -1), [0, 0, -1]), R); }
        if (Hd > 0){ tg = lerp3(tg, add3(neck, mul3(Bt.fw, Q.chestR + 2.6*Q.K), mul3(sd, -1.2*Q.K), mul3(spine, -3.6*Q.K)), Hd);
          hint = lerp3(hint, add3(mul3(sd, -1), [0, 0, -1.2]), Hd); }
        if (Gv > 0){ const to = pose.giveTo || add3(sh, mul3(fw, armL*2), [0, 0, -armL*.4]);
          const dv = sub(to, sh), dl = Math.min(Math.hypot(...dv), armL*.92); tg = lerp3(tg, add3(sh, mul3(norm(dv), dl)), Gv);
          hint = lerp3(hint, add3(mul3(sd, -1), [0, 0, -1]), Gv); }
        if (Pt > 0){ const to = pose.pointAt || add3(sh, mul3(fw, 50), [0, 0, 0]);
          tg = lerp3(tg, add3(sh, mul3(norm(sub(to, sh)), armL*.995)), Pt); hint = lerp3(hint, add3(mul3(sd, -1), [0, 0, -1]), Pt); point = Pt > .5; }
      }
      if (sg < 0 ? waveR > 0 && !(pose.reach || pose.hold || pose.give || pose.point) : (pose.wave || 0) > 0 && pose.waveHand !== 'r'){   // the waving hand (the right one when someone stands close on the left: P65)
        const W = pose.wave, sw = Math.sin(t*10);
        // the hand up above the head and out to the side, swinging side to side, never at the head (park 24 s: Nana's wave
        // read as a hand on her head; park round 3, 30 s: from a wide shot a hand held at the shoulder read as a hand by
        // her face, so it goes higher and sweeps wider; docs/gaps.md P31)
        const wt = add3(sh, mul3(B.up, armL*.8), mul3(sd, armL*(.66 + .22*sw)*sg), mul3(fw, armL*.15));
        tg = lerp3(tg, wt, W); hint = lerp3(hint, add3(mul3(sd, sg), [0, 0, -1.4], mul3(fw, -.3)), W);
      } else if (sg > 0 && (pose.carryL || 0) > 0){                      // carrying something up in the left hand (an umbrella): hand at the chest
        const C = pose.carryL, ct = add3(sh, mul3(B.up, -armL*.45), mul3(fw, armL*.42), mul3(sd, armL*.12));
        tg = lerp3(tg, ct, C); hint = lerp3(hint, add3(mul3(sd, 1), [0, 0, -1]), C);
      }
      const r = ik(sh, tg, Q.upper, Q.fore, hint);
      arms.push({ sg, sh, el: r.mid, hd: r.end, point });
    }
    // head: turns toward lookAt (clamped), nods; the body keeps its heading
    let yaw = 0, pitch = -Q.stoop*.3;
    if (pose.lookAt){ const hc0 = add3(neck, mul3(spine, Q.neckL + Q.headR));
      const dv = sub(pose.lookAt, hc0), want = Math.atan2(dv[1], dv[0]);
      yaw = clamp(angLerp(0, want - h, 1), -1.25, 1.25); pitch = clamp(Math.atan2(dv[2], Math.hypot(dv[0], dv[1])), -.6, .6); }
    pitch -= (pose.nod || 0) * .38 * (.5 - .5*Math.cos(t*7.5));
    pitch += clamp(pose.talk || 0) * .04 * Math.sin(t*5.3);
    const HB = basis(h + yaw, pitch);
    const neckTop = add3(neck, mul3(spine, Q.neckL));
    const hc = add3(neckTop, mul3(HB.up, Q.headR*.92), mul3(fw, Q.stoop*Q.headR*.9));
    return { B, Bt, spine, hip, neck, neckTop, hc, HB, legs, arms, G, jump, sit };
  }

  /* QUADRUPED: a four-legged skeleton (dogs, cats). Q = {legF, legH (lengths), bodyL, backH, headR, neckL, stride,
     runStride, K}. Walk is a four-beat (hind, fore, hind, fore); run is a bound; sit drops the rump to the ground. */
  function quadruped(pose, Q, G){
    const h = pose.h || 0, t = pose.t || 0, B = basis(h), { fw, sd } = B;
    const walk = clamp(pose.walk || 0), run = clamp(pose.run || 0), sit = ease(clamp(pose.sit || 0)), jump = Math.max(0, pose.jump || 0);
    const gait = clamp(walk + run) * (1 - sit), runK = walk + run > 0 ? run / (walk + run) : 0;
    const S = lerp(Q.stride, Q.runStride, runK), beta = lerp(.66, .38, runK), ph = pose.phase || 0;
    const x = pose.x || 0, y = pose.y || 0, ground = [x, y, G];
    // the body sits low enough for a planted paw to reach the ground at both ends of its sweep (no floating, no sliding)
    const legMin = Math.min(Q.legF, Q.legH)*.97, sweep = S*beta/2, bobA = gait*(runK*.08 + (1 - runK)*.02)*Q.backH;
    const reachH = Q.rootDrop + Q.pawR + Math.sqrt(Math.max(0, legMin*legMin - sweep*sweep)) - bobA;
    const bob = gait*bobA*(runK*Math.sin(2*ph) + (1 - runK)*Math.cos(4*ph)) - gait*Math.max(0, Q.backH - reachH);
    const tuck = Math.min(jump*.5, Q.backH*.35);
    // body ends: shoulder (front) and hip (rear); sitting tilts the body up about the shoulders' feet
    const half = Q.bodyL/2, standH = Q.backH + bob, sitPitch = .62*sit;
    const hipStand = add3(ground, mul3(fw, -half), [0, 0, standH]), shStand = add3(ground, mul3(fw, half), [0, 0, standH]);
    const shSit = add3(ground, mul3(fw, half*.55), [0, 0, Q.backH*1.05]);
    const hipSit = add3(shSit, mul3(fw, -Q.bodyL*Math.cos(sitPitch*1.0)), [0, 0, -Q.bodyL*Math.sin(.62)]);
    hipSit[2] = Math.max(hipSit[2], G + Q.rumpR);
    const shoulder = add3(lerp3(shStand, shSit, sit), [0, 0, jump]), hip = add3(lerp3(hipStand, hipSit, sit), [0, 0, jump]);
    const axis = norm(sub(shoulder, hip)), Bb = { fw: axis, sd, up: cross(axis, sd) };
    const legs = [];
    const order = runK > .5 ? { HL: 0, HR: .08, FL: .5, FR: .58 } : { HL: 0, FL: .25, HR: .5, FR: .75 };
    for (const [key, u0] of Object.entries(order)){
      const front = key[0] === 'F', sg = key[1] === 'L' ? 1 : -1, root = add3(front ? shoulder : hip, mul3(sd, Q.legW*sg), mul3(Bb.up, -Q.rootDrop));
      const len = front ? Q.legF : Q.legH, l1 = len*(front ? .5 : .52), l2 = len - l1;
      const fc = footCycle(ph - 2*Math.PI*u0, S, beta, len*lerp(.14, .3, runK));
      const home = add3(ground, mul3(fw, front ? half : -half), mul3(sd, Q.legW*sg*.95));
      let tg = add3(home, mul3(fw, fc.off*gait), [0, 0, Q.pawR + fc.lift*gait]);
      if (!front){ const sitPaw = add3([hip[0], hip[1], G + Q.pawR], mul3(fw, len*.55), mul3(sd, Q.legW*sg*.95)); tg = lerp3(tg, sitPaw, sit); }
      else tg = lerp3(tg, add3([shoulder[0], shoulder[1], G + Q.pawR], mul3(fw, .2*Q.K), mul3(sd, Q.legW*sg*.95)), sit);
      tg = add3(tg, [0, 0, jump + tuck], mul3(fw, (front ? 1 : -1) * tuck*.8));
      let hint = front ? add3(mul3(fw, -1), [0, 0, -.2]) : add3(fw, [0, 0, sit*1.5]);
      if (front && sg > 0 && (pose.wave || 0) > 0){                  // a raised, waving front paw
        const wv = pose.wave, raised = add3(shoulder, mul3(fw, len*.8), [0, 0, len*(.3 + .15*Math.sin(t*9))], mul3(sd, Q.legW*sg*1.2));
        tg = lerp3(tg, raised, wv); hint = lerp3(hint, add3(fw, [0, 0, -1]), wv);
      }
      const r = ik(root, tg, l1, l2, hint);
      legs.push({ key, front, sg, root, knee: r.mid, paw: r.end });
    }
    // head and neck: reach/hold/give carry things in the mouth; lookAt turns the head
    const neckBase = add3(shoulder, mul3(Bb.up, Q.backR*.4), mul3(Bb.fw, Q.backR*.3));
    let hc = add3(neckBase, mul3(B.up, Q.neckL*(1 + .35*sit)), mul3(fw, Q.neckL*.55));
    let yaw = 0, pitch = 0;
    const mouthTo = pose.reach > 0 && pose.target ? [pose.reach, pose.target] : pose.give > 0 && pose.giveTo ? [pose.give, pose.giveTo] : null;
    if (mouthTo){ const dv = sub(mouthTo[1], hc), dl = Math.min(Math.hypot(...dv), Q.neckL*.9);
      hc = lerp3(hc, add3(hc, mul3(norm(dv), dl)), mouthTo[0]); }
    const look = pose.lookAt || (mouthTo ? mouthTo[1] : null);
    if (look){ const dv = sub(look, hc), want = Math.atan2(dv[1], dv[0]);
      yaw = clamp(angLerp(0, want - h, 1), -1.3, 1.3); pitch = clamp(Math.atan2(dv[2], Math.hypot(dv[0], dv[1])), -.7, .6); }
    pitch -= (pose.nod || 0) * .4 * (.5 - .5*Math.cos(t*7.5));
    const HB = basis(h + yaw, pitch);
    return { B, Bb, hip, shoulder, neckBase, hc, HB, legs, G, sit, jump, gait, runK };
  }


  /* A four-legged kind from a few numbers (dog.js, cat.js): Q(look) gives proportions, `face` the snout and ears.
     Honours walk, run, sit, lookAt, nod, jump, talk (mouth opens), wave (a raised front paw), reach (sniffs toward
     target), hold/give (carries `held` in the mouth). anchors: hand_r = mouth, hand_l = left front paw. */
  /* proportions: {head, leg, torso, arm, width} for a four-legged body, multipliers on its own (1 = as the kind draws
     it): head the head, leg the legs (and the back's height, the stride), torso the body's length, width the body, the
     legs' spread and the neck's thickness, arm the neck's length (an animal reaches with its mouth). */
  const PROPORTIONS = () => ({ head: null, leg: null, torso: null, arm: null, width: null });
  function quadProportions(Q, p){
    if (!p || !['head', 'leg', 'torso', 'arm', 'width'].some(k => p[k] != null)) return Q;
    const k = n => p[n] == null ? 1 : p[n], o = Object.assign({}, Q), L = k('leg'), Wd = k('width');
    o.headR = Q.headR*k('head');
    o.legF = Q.legF*L; o.legH = Q.legH*L; o.backH = Q.rootDrop + Q.pawR + (Q.backH - Q.rootDrop - Q.pawR)*L;
    o.stride = Q.stride*L; o.runStride = Q.runStride*L;
    o.bodyL = Q.bodyL*k('torso');
    for (const n of ['backR', 'rumpR', 'legW', 'neckR']) o[n] = Q[n]*Wd;
    o.neckL = Q.neckL*k('arm');
    return o;
  }
  function quadKind(o0){
    const o = Object.assign({}, o0, { Q: look => quadProportions(o0.Q(look), look.proportions) });
    const tailPts = (J, Q, look, t) => {
      const base = add3(J.hip, mul3(J.Bb.fw, -Q.rumpR*.75), mul3(J.Bb.up, Q.rumpR*.35)), pts = [base];
      const n = Q.tailN, wagA = (Q.wag + .25*clamp(J.gait))*Math.sin(t*Q.wagHz), up = [0, 0, 1];
      let d = norm(add3(mul3(J.B.fw, -1), mul3(up, Q.tailLift)));
      for (let i = 0; i < n; i++){
        d = norm(rot(d, up, wagA/n*1.6)); d = norm(rot(d, norm(cross(d, up)), -Q.tailCurl/n*(1 - J.sit)));
        // tailHook: the upper half bends to one side as well (a cat's question mark), so the tail reads as a curve from the
        // front and the back too, not a stick straight up (tea-time 21.1-22.0 s, review of f13feda, docs/gaps.md G6)
        if (Q.tailHook && i >= n/2) d = norm(rot(d, J.B.fw, Q.tailHook*2/n*(1 - J.sit)));
        if (J.sit > 0) d = norm(lerp3(d, rot(norm(add3(mul3(J.B.fw, -.35), mul3(J.B.sd, -.9), [0, 0, -.2])), up, Q.sitWrap*(i + 1)/n), J.sit));
        let nxt = add3(pts[pts.length - 1], mul3(d, Q.tailLen/n));
        nxt[2] = Math.max(nxt[2], J.G + .5);
        pts.push(nxt);
      }
      return pts;
    };
    function draw(pose, look, ctx){
      const G = groundOf(pose, ctx), Q = o.Q(look), J = quadruped(pose, Q, G), t = pose.t || 0, K = Q.K;
      const coat = mat(look.color), belly = mat(look.belly || look.color), items = [], { fw, sd } = J.B;
      // body: one long ellipsoid along the spine, a chest patch in the belly colour (life breathe: subtle ribcage expansion, L14)
      const br = 1 + .045 * (pose.breathe || 0), bc = mid3(J.hip, J.shoulder), half = Math.hypot(...sub(J.shoulder, J.hip))/2;
      let body = blob(bc, J.Bb, half + Q.backR*.85, Q.backR*br, Q.backR*.95*br, coat, 1.6, 18, 9);
      if (look.stripes){ const sm = mat(look.stripes), sc = PM.draw._active ? PM.draw.toneI([0, 0, -1], sm) : sm.d;
        for (let k = -2; k <= 2; k++){ const c = add3(bc, mul3(J.Bb.fw, k*half*.42)), rr = Q.backR*1.0*Math.sqrt(1 - (k*.42*half/(half + Q.backR*.85))**2);
          const seg = []; for (let a = -1.1; a <= 1.1001; a += .22){ const nrm = add3(mul3(J.Bb.up, Math.cos(a)), mul3(J.Bb.sd, Math.sin(a)));
            if (facesViewer(nrm, 0)) seg.push(add3(c, mul3(nrm, rr*.98))); }
          if (seg.length > 1) body += `<path d="${pd(seg, false)}" fill="none" stroke="${sc}" style="stroke-width:${(.5*K).toFixed(2)}px" stroke-linecap="round"/>`; } }
      if (look.spots){ const sm = mat(look.spots);
        for (const [a, b] of [[.3, .5], [-.4, -.3], [.1, -.8], [-.2, .9]]){ const nrm = norm(add3(mul3(J.Bb.up, .8), mul3(J.Bb.sd, b)));
          body += dotOn(add3(bc, mul3(J.Bb.fw, a*half*1.4), mul3(nrm, Q.backR*.98)), nrm, Q.backR*.32, sm.m); } }
      items.push({ at: bc, svg: body });
      items.push({ at: add3(J.shoulder, mul3(J.Bb.fw, Q.backR*1.1)), svg: blob(add3(J.shoulder, mul3(J.Bb.fw, Q.backR*.95), mul3(J.Bb.up, -Q.backR*.15)), J.Bb, Q.backR*.38, Q.backR*.58, Q.backR*.62, belly, .9) });
      // legs
      for (const g of J.legs){
        const rA = (g.front ? Q.legR : Q.legR*1.25), outward = mul3(sd, Q.legW*.5*g.sg);
        const leg = PM.draw.rod(g.root, g.knee, rA, coat, toneI, 1, Q.legR*.85) + PM.draw.rod(g.knee, g.paw, Q.legR*.8, coat, toneI, 1, Q.legR*.7)
          + PM.draw.ball(add3(g.paw, mul3(fw, Q.pawR*.35)), Q.pawR, look.socks ? mat(look.socks) : coat, .8);
        items.push({ at: add3(mid3(g.knee, g.paw), outward), svg: leg });
      }
      // tail
      const tp = tailPts(J, Q, look, t);
      let tail = tube(tp, Q.tailR, Q.tailR*.55, coat, 1.1);
      if (look.tailTip) tail += PM.draw.ball(tp[tp.length - 1], Q.tailR*.8, mat(look.tailTip), .7);
      items.push({ at: add3(tp[Math.floor(tp.length/2)], mul3(fw, -Q.backR*.5)), svg: tail });
      // neck, collar, head
      const neck = PM.draw.rod(J.neckBase, add3(J.hc, mul3(J.HB.up, -Q.headR*.3)), Q.neckR, coat, toneI, 1, Q.neckR*.85);
      let collar = '';
      if (look.collar){ const cA = lerp3(J.neckBase, J.hc, .45), cB = lerp3(J.neckBase, J.hc, .58);
        collar = PM.draw.rod(cA, cB, Q.neckR*1.12, mat(look.collar), toneI, .9) + PM.draw.ball(add3(cA, mul3(norm(sub(J.hc, J.neckBase)), -.1), mul3(J.HB.fw, Q.neckR*1.1)), .5*K, PALS.mustard, .6); }
      items.push({ at: lerp3(J.neckBase, J.hc, .4), svg: neck + collar });
      const hp = [{ at: J.hc, svg: blob(J.hc, J.HB, Q.headR*Q.headLong, Q.headR, Q.headR*.95, coat, 1.4) }];
      hp.push(...o.face(J, Q, look, t, pose, { coat, belly }));
      items.push({ at: add3(J.hc, mul3(J.HB.fw, Q.headR*.3)), svg: byDepth(hp) });
      // carried in the mouth
      const mouth = add3(J.hc, mul3(J.HB.fw, Q.headR*Q.headLong + Q.snout*.8), mul3(J.HB.up, -Q.headR*.45));
      if (pose.held && ((pose.hold || 0) > .3 || (pose.give || 0) > .3)){
        const svg = typeof pose.held === 'function' ? pose.held(mouth, (pose.h || 0) + Math.PI/2) : ctx.drawHeld ? ctx.drawHeld(pose.held, mouth, pose.h || 0) : obox(mouth, J.HB, .8*K, 1.6*K, .8*K, PALS.mustard, .9);
        items.push({ at: add3(mouth, mul3(J.HB.fw, 1)), svg });
      }
      const x = pose.x || 0, y = pose.y || 0, R = Q.bodyL*.75 + Q.tailLen*.5, top = J.hc[2] + Q.headR*1.8;
      return { box: [[x - R, y - R, G], [x + R, y + R, Math.max(top, G + 1)]], svg: byDepth(items),
        shadowPts: [...J.legs.map(g => g.paw), J.hip, J.shoulder, add3(J.hip, [0, 0, Q.backR]), add3(J.shoulder, [0, 0, Q.backR]), add3(J.hc, [0, 0, Q.headR*1.4]), tp[tp.length - 1], mouth] };
    }
    function anchors(pose, look, ctx){
      const G = groundOf(pose, ctx), Q = o.Q(look), J = quadruped(pose, Q, G);
      const mouth = add3(J.hc, mul3(J.HB.fw, Q.headR*Q.headLong + Q.snout*.8), mul3(J.HB.up, -Q.headR*.45));
      const fl = J.legs.find(g => g.key === 'FL');
      return { hand_r: mouth, hand_l: fl.paw, mouth, head: J.hc, eye: add3(J.hc, mul3(J.HB.fw, Q.headR*.9), mul3(J.HB.up, Q.headR*.25)),
        chest: add3(J.shoulder, mul3(J.Bb.fw, Q.backR)), hip: J.hip, ...Object.fromEntries(J.legs.map(g => ['paw_' + g.key.toLowerCase(), g.paw])), feet: [pose.x || 0, pose.y || 0, G + (pose.jump || 0)], top: add3(J.hc, [0, 0, Q.headR*1.5]) };
    }
    // the tail's centre line in the world (tests: docs/gaps.md G6)
    const tailLine = (pose, look, ctx) => { const G = groundOf(pose, ctx), Q = o.Q(look); return tailPts(quadruped(pose, Q, G), Q, look, pose.t || 0); };
    return { draw, anchors, tailLine, legs: 4, poses: ['walk', 'run', 'sit', 'reach', 'hold', 'give', 'wave', 'talk', 'nod', 'lookAt', 'jump'],
      strideOf: (look, pose) => { const Q = o.Q(look), k = pose && pose.run ? pose.run / Math.max(1e-6, (pose.walk || 0) + pose.run) : 0; return lerp(Q.stride, Q.runStride, k); },
      heightOf: look => { const Q = o.Q(look); return Q.backH + Q.neckL + Q.headR*2; } };
  }

  // eyes for an animal head (no brows), visible only on the side toward the viewer; blink 0..1 squashes the eyes (life blink, L14)
  function animalEyes(hc, HB, r, k = 1, col = null, spread = .42, high = .22, blink = 0){
    col = col || PM.draw.inkColor();
    let s = ''; for (const sg of [1, -1]){ const n = norm(add3(mul3(HB.fw, .85), mul3(HB.sd, spread*sg), mul3(HB.up, high)));
      const p = add3(hc, mul3(n, r*1.0)), eR = .17*r*k;
      s += blink > .02 ? lidEye(p, n, eR, HB, col, blink) : dotOn(p, n, eR, col); } return s;
  }

  /* ---------- PM.character: resolve a spec into an actor ---------- */
  const RESERVED = new Set(['from', 'kind', 'name', 'doc', 'description', 'params', 'seed', 'variants']);   // variants: bin/film merges them (from: mira/winter)
  const isObj = v => v && typeof v === 'object' && !Array.isArray(v);
  const fields = o => { const out = {}; for (const [k, v] of Object.entries(o || {})) if (!RESERVED.has(k)) out[k] = v;
    return isObj(o && o.params) ? PM.merge(o.params, out) : out; };

  function character(spec, library){
    library = library || (window.__LIBRARY && window.__LIBRARY.characters) || {};
    if (typeof spec === 'string') spec = { from: spec };
    spec = spec || {};
    const layers = [spec], seen = [];
    for (let cur = spec; cur.from != null; ){
      if (seen.includes(cur.from)) throw new Error(`character: 'from' loops (${[...seen, cur.from].join(' -> ')})`);
      seen.push(cur.from);
      const next = library[cur.from];
      if (!next) throw new Error(`no character '${cur.from}' in the library (known: ${Object.keys(library).sort().join(', ') || 'none'})`);
      layers.unshift(next); cur = next;
    }
    const kindName = [...layers].reverse().map(l => l.kind).find(Boolean);
    if (!kindName) throw new Error(`character ${JSON.stringify(spec.name || spec.from || '')}: no kind (kinds: ${PM.list('kind').join(', ')})`);
    const def = PM.get('kind', kindName);
    const name = spec.name || spec.from || [...layers].reverse().map(l => l.name).find(Boolean) || kindName;
    const seed = [...layers].reverse().map(l => l.seed).find(v => v != null);
    let given = {};
    for (const l of layers) given = PM.merge(given, fields(l));
    for (const [k, v] of Object.entries(given)){
      if (!(k in def.params)) throw new Error(`character '${name}': kind ${kindName} has no param '${k}' (params: ${Object.keys(def.params).join(', ')})`);
      if (isObj(v) && isObj(def.params[k])) for (const k2 of Object.keys(v))
        if (!(k2 in def.params[k])) throw new Error(`character '${name}': ${k} has no '${k2}' (keys: ${Object.keys(def.params[k]).join(', ')})`);
    }
    const seeded = seed == null ? {} : def.seedLook ? def.seedLook(seed) : PM.seedLook(kindName, seed, name);   // library/pools/<kind>.yaml (src/kinds/_pool.js)
    const look = PM.merge(PM.merge(def.params, seeded), given);
    for (const [path, ok] of Object.entries(def.choices || {})){
      const v = path.split('.').reduce((o, k) => o == null ? o : o[k], look);
      const vs = Array.isArray(v) ? v.map(e => isObj(e) ? e.type : e) : [v];
      for (const e of vs) if (e != null && !ok.includes(e)) throw new Error(`character '${name}': ${path} '${e}' is not one of ${ok.join(', ')}`);
    }
    for (const path of def.colours || []){ const v = path.split('.').reduce((o, k) => o == null ? o : o[k], look);
      if (v != null) try { mat(v); } catch (e) { throw new Error(`character '${name}': ${path}: ${e.message}`); } }
    for (const e of Array.isArray(look.extras) ? look.extras : []) if (isObj(e) && e.color != null) try { mat(e.color); } catch (err) { throw new Error(`character '${name}': extras ${e.type}: ${err.message}`); }
    if (def.check) def.check(look, name);
    let lastBase = 0; const anCache = new WeakMap();
    const actor = {
      name, kind: kindName, def, look, doc: [...layers].reverse().map(l => l.doc || l.description).find(Boolean) || def.doc,
      stride: def.strideOf ? def.strideOf(look, {}) : def.stride, height: def.heightOf ? def.heightOf(look) : def.height || 30,
      speed: def.speedOf ? def.speedOf(look) : 20,
      strideOf: pose => def.strideOf ? def.strideOf(look, pose || {}) : def.stride,
      draw(pose, ctx = {}){
        if (ctx.base != null) lastBase = ctx.base;
        const fullCtx = Object.assign({ base: lastBase }, ctx);
        const S = (typeof window !== 'undefined' && window.__IDBUF) ? null : (PM.draw && PM.draw._active);
        const kDraw = S && S.kinds && S.kinds[kindName];
        return typeof kDraw === 'function' ? kDraw(pose, look, fullCtx, def.draw) : def.draw(pose, look, fullCtx);
      },
      anchors(pose, ctx = {}){ const base = ctx.base != null ? ctx.base : lastBase;
        // a pose the world has settled (W.at's fold is over: PM.settledPoses) is asked again and again by the edit's rules
        // (headBox, restsOnHead, hands: demo-chars 1.5 s of 7): its anchors are worked out once per ground height (boot3, P-B4)
        if (PM.settledPoses && PM.settledPoses.has(pose)){ const ks = Object.keys(ctx);
          if (!ks.length || (ks.length === 1 && ks[0] === 'base')){ let m = anCache.get(pose); if (!m) anCache.set(pose, m = new Map());
            let v = m.get(base); if (v === undefined){ v = def.anchors(pose, look, { base }); m.set(base, v); } return v; } }
        return def.anchors(pose, look, Object.assign({ base }, ctx)); },
    };
    return actor;
  }

  // the ground under an actor: ctx.base, raised by pose.z (a bird in flight, a step)
  const groundOf = (pose, ctx) => (ctx && ctx.base || 0) + (pose.z || 0);

  // face: the mood face, looked up on CAST each call (a plugin may replace CAST.moodFace), and shown to the gate's brow
  // check when it listens (window.__FACE_TAP: bin/film gate, src/checks/brow_mood.py); the drawing is unchanged
  const tapFace = function(hc, HB, r, o){ const svg = window.CAST.moodFace(hc, HB, r, o); if (window.__FACE_TAP) window.__FACE_TAP(hc, HB, r, o, svg);
    return window.__IDBUF ? `<g class="pmface">${svg}</g>` : svg; };   // the judge's id pass colours the face apart (src/stage.js idBuffer)
  window.CAST = { PROPORTIONS, quadProportions, UP, mat, basis, pt, rot, ik, footCycle, blob, dome, obox, bar, flap, dotOn, facesViewer, EYE_SEEN, rng, pick, face: tapFace, moodFace, tube, shell, biped, quadruped, groundOf, quadKind, animalEyes };
  PM.character = character;
})();
