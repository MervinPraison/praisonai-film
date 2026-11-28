/* Realistic 3D sculpted cat renderer (styles/realistic/kinds/cat.js)
   Scoped strictly to the 'realistic' Style Pack (and any style that `extends: realistic`) via PM.styleKind().
   Never mutates core src/kinds/cat.js — all other styles remain 100% byte-identical.

   Anatomical upgrades over the default toy cat:
   - Lithe 12-ring sculpted feline torso (deep slender chest, supple tucked waist, agile haunches, flush chest ruff)
   - Slim muscular legs tapering cleanly into rounded multi-toe feline paws
   - Sculpted feline skull with soft cheek puffs, dainty pink wet nose with specular glint, delicate curved whiskers
   - Expressive emerald-amber feline eyes (ivory sclera rim, rich emerald iris, vertical almond pupil, dual catchlights)
   - Sculpted 3D triangular ears with warm pink inner ear lining + graceful plumed question-mark tail */
(function(){
  const { mat, pt, rot, blob, obox, dotOn, facesViewer, quadruped, quadProportions, groundOf } = CAST;

  function taperedSeg(a, b, r0, rMid, r1, m, w = 0.4, n = 14){
    const dv = sub(b, a), len = Math.hypot(...dv);
    if (len < 1e-4) return '';
    const d = mul3(dv, 1 / len);
    const u = norm(cross(d, Math.abs(d[2]) < 0.9 ? [0, 0, 1] : [1, 0, 0])), v = cross(d, u);
    const ring = (p, rr) => Array.from({ length: n }, (_, i) => {
      const ang = (i / n) * 2 * Math.PI, c = Math.cos(ang) * rr, sn = Math.sin(ang) * rr;
      return [p[0] + u[0]*c + v[0]*sn, p[1] + u[1]*c + v[1]*sn, p[2] + u[2]*c + v[2]*sn];
    });
    const R0 = ring(a, r0), R1 = ring(lerp3(a, b, 0.45), rMid), R2 = ring(b, r1);
    let s = PM.draw.loft(R0, R1, nr => PM.draw.toneI(nr, m), false, { kind: 'limb' })
          + PM.draw.loft(R1, R2, nr => PM.draw.toneI(nr, m), false, { kind: 'limb' });
    const capEnd = vis(d) ? R2 : R0, capN = vis(d) ? d : mul3(d, -1);
    if (vis(capN)) s += PM.draw.face(pd(capEnd), PM.draw.toneI(capN, m), { kind: 'cap', normal: capN });
    if (w > 0) s += PM.draw.hullInk([...R0, ...R1, ...R2], w, { kind: 'limb' });
    return s;
  }

  function felineTorso(hip, shoulder, Bb, backR, rumpR, br, m, w = 0.4){
    const len = Math.hypot(...sub(shoulder, hip)), n = 24;
    const spec = [
      [-0.36, rumpR * 0.42, rumpR * 0.44, -0.02 * rumpR],
      [-0.22, rumpR * 0.78, rumpR * 0.80,  0.03 * rumpR],
      [-0.06, rumpR * 0.98, rumpR * 0.98,  0.06 * rumpR],
      [ 0.14, rumpR * 0.96, rumpR * 0.94,  0.07 * rumpR],
      [ 0.38, backR * 0.84 * br, backR * 0.82 * br, 0.12 * backR],
      [ 0.60, backR * 0.92 * br, backR * 0.94 * br, 0.05 * backR],
      [ 0.82, backR * 1.00 * br, backR * 1.04 * br, -0.02 * backR],
      [ 1.02, backR * 0.94 * br, backR * 0.96 * br, -0.02 * backR],
      [ 1.18, backR * 0.62 * br, backR * 0.64 * br,  0.02 * backR],
      [ 1.26, backR * 0.36 * br, backR * 0.38 * br,  0.04 * backR],
    ];
    const rings = spec.map(([u, rs, ru, zOff]) => {
      const c = add3(hip, mul3(Bb.fw, u * len), mul3(Bb.up, zOff));
      return Array.from({ length: n }, (_, i) => {
        const a = (i / n) * 2 * Math.PI;
        return pt(c, Bb, 0, rs * Math.cos(a), ru * Math.sin(a));
      });
    });
    let s = '';
    for (let i = 0; i < rings.length - 1; i++) s += PM.draw.loft(rings[i], rings[i + 1], nr => PM.draw.toneI(nr, m), false, { kind: 'body' });
    if (vis(Bb.fw)) s += PM.draw.face(pd(rings[rings.length - 1]), PM.draw.toneI(Bb.fw, m), { kind: 'cap', normal: Bb.fw });
    if (vis(mul3(Bb.fw, -1))) s += PM.draw.face(pd(rings[0]), PM.draw.toneI(mul3(Bb.fw, -1), m), { kind: 'cap', normal: mul3(Bb.fw, -1) });
    if (w > 0) s += PM.draw.hullInk(rings.flat(), w, { kind: 'body' });
    return s;
  }

  function sleekTail(pts, r0, r1, m, tipM, w = 0.45){
    const n = 12, rings = [];
    for (let i = 0; i < pts.length; i++){
      const prev = pts[Math.max(0, i - 1)], nxt = pts[Math.min(pts.length - 1, i + 1)];
      const d = norm(sub(nxt, prev));
      const u = norm(cross(d, Math.abs(d[2]) < 0.9 ? [0, 0, 1] : [1, 0, 0])), v = cross(d, u);
      const frac = i / Math.max(1, pts.length - 1);
      const rr = lerp(r0, r1, frac) * (1 + 0.14 * Math.sin(Math.PI * frac));
      rings.push(Array.from({ length: n }, (_, j) => {
        const a = (j / n) * 2 * Math.PI, c = Math.cos(a) * rr, sn = Math.sin(a) * rr;
        return [pts[i][0] + u[0]*c + v[0]*sn, pts[i][1] + u[1]*c + v[1]*sn, pts[i][2] + u[2]*c + v[2]*sn];
      }));
    }
    let s = '';
    for (let i = 0; i < rings.length - 1; i++){
      const segM = (tipM && i >= rings.length - 2) ? tipM : m;
      s += PM.draw.loft(rings[i], rings[i + 1], nr => PM.draw.toneI(nr, segM), false, { kind: 'tail' });
    }
    s += PM.draw.ball(pts[pts.length - 1], r1 * 0.9, tipM || m, w * 0.4);
    if (w > 0) s += PM.draw.hullInk(rings.flat(), w, { kind: 'tail' });
    return s;
  }

  function catEyes(hc, HB, r, blink){
    let s = '';
    const g3 = v => v.toFixed(2);
    for (const sg of [1, -1]){
      const n = norm(add3(mul3(HB.fw, .86), mul3(HB.sd, .39 * sg), mul3(HB.up, .21)));
      if (dot(rotV(n), [1, 1, 1]) / Math.sqrt(3) < 0.15) continue;
      const p = add3(hc, mul3(n, r * 1.01)), eR = 0.20 * r;
      const q = P(...p), uPt = P(...add3(p, HB.up));
      const ul = Math.hypot(uPt[0] - q[0], uPt[1] - q[1]) || 1;
      const U = [(uPt[0] - q[0]) / ul, (uPt[1] - q[1]) / ul], S = [-U[1], U[0]];
      if (blink >= 0.82){
        s += `<path d="M${g3(q[0] - S[0]*eR*1.2)} ${g3(q[1] - S[1]*eR*1.2)}L${g3(q[0] + S[0]*eR*1.2)} ${g3(q[1] + S[1]*eR*1.2)}" fill="none" stroke="#1e1815" stroke-width="${(eR*0.42).toFixed(2)}" stroke-linecap="round"/>`;
        continue;
      }
      const ry = eR * Math.max(0.08, 1 - blink);
      const ell = (cx, cy, a, b, cnt = 14) => {
        const pts = [];
        for (let i = 0; i < cnt; i++){
          const th = (i / cnt) * 2 * Math.PI;
          pts.push(`${g3(cx + S[0]*a*Math.cos(th) + U[0]*b*Math.sin(th))} ${g3(cy + S[1]*a*Math.cos(th) + U[1]*b*Math.sin(th))}`);
        }
        return `M${pts.join('L')}Z`;
      };
      // Rich luminous green-gold cat eye + vertical almond slit pupil + crisp white catchlight
      s += `<path d="${ell(q[0], q[1], eR * 1.24, ry * 1.05, 14)}" fill="#dce6a8" stroke="#1d1815" stroke-width="${(eR * 0.22).toFixed(2)}"/>`;
      s += `<path d="${ell(q[0], q[1], eR * 1.04, ry * 0.94, 14)}" fill="#5a853c"/>`;
      s += `<path d="${ell(q[0], q[1], eR * 0.36, ry * 0.80, 12)}" fill="#121114"/>`;
      if (blink < 0.55){
        const c1x = q[0] - S[0]*eR*0.32 + U[0]*eR*0.26, c1y = q[1] - S[1]*eR*0.32 + U[1]*eR*0.26;
        s += `<circle cx="${g3(c1x)}" cy="${g3(c1y)}" r="${(eR * 0.28).toFixed(2)}" fill="#ffffff" fill-opacity="0.95"/>`;
      }
    }
    return s;
  }

  function catQ(look){
    const K = look.size || 1, backH = 7.4 * K, rootDrop = 1.2 * K, pawR = .7 * K;
    const leg = (backH - rootDrop - pawR) * 1.04;
    return {
      K, backH, bodyL: 9.5 * K, backR: 2.5 * K, rumpR: 2.6 * K, headR: 2.5 * K, headLong: .95, neckL: 3.2 * K, neckR: 1.4 * K, legW: 1.5 * K,
      rootDrop, pawR, legF: leg, legH: leg * 1.05, legR: .85 * K, stride: 12 * K, runStride: 18 * K,
      tailN: 7, tailLen: 9 * K, tailR: .6 * K, tailCurl: 1.4, tailLift: 1.6, tailHook: .9, wag: .25, wagHz: 2.4, snout: .3 * K, sitWrap: 2.6,
    };
  }

  function draw(pose, look, ctx){
    const G = groundOf(pose, ctx), Q = quadProportions(catQ(look), look.proportions), J = quadruped(pose, Q, G), t = pose.t || 0, K = Q.K;
    const coat = mat(look.color), belly = mat(look.belly || look.color), items = [], { fw, sd } = J.B;

    const br = 1 + .045 * (pose.breathe || 0), bc = mid3(J.hip, J.shoulder), half = Math.hypot(...sub(J.shoulder, J.hip)) / 2;
    let body = felineTorso(J.hip, J.shoulder, J.Bb, Q.backR, Q.rumpR, br, coat, 0.42);
    if (look.stripes){
      const sm = mat(look.stripes), sc = PM.draw.toneI([0, 0, -1], sm);
      for (let k = -2; k <= 2; k++){
        const c = add3(bc, mul3(J.Bb.fw, k * half * .42));
        const rr = Q.backR * 0.98 * Math.sqrt(Math.max(0.1, 1 - (k * .42 * half / (half + Q.backR * .85)) ** 2));
        const seg = [];
        for (let a = -1.1; a <= 1.1001; a += .22){
          const nrm = add3(mul3(J.Bb.up, Math.cos(a)), mul3(J.Bb.sd, Math.sin(a)));
          if (facesViewer(nrm, 0)) seg.push(add3(c, mul3(nrm, rr * .98)));
        }
        if (seg.length > 1) body += `<path d="${pd(seg, false)}" fill="none" stroke="${sc}" style="stroke-width:${(.5 * K).toFixed(2)}px" stroke-linecap="round"/>`;
      }
    }
    items.push({ at: bc, svg: body });

    // Soft flush feline chest patch
    const ruffC = add3(J.shoulder, mul3(J.Bb.fw, Q.backR * .65), mul3(J.Bb.up, -Q.backR * .08));
    items.push({ at: add3(J.shoulder, mul3(J.Bb.fw, Q.backR * 1.05)), svg: blob(ruffC, J.Bb, Q.backR * .34, Q.backR * .58, Q.backR * .60, belly, 0.2, 14, 7) });

    // Slim muscular feline legs + dainty multi-toe paws
    const pawM = look.socks ? mat(look.socks) : coat;
    for (const g of J.legs){
      const rA = g.front ? Q.legR * 1.10 : Q.legR * 1.42;
      const outward = mul3(sd, Q.legW * .5 * g.sg);
      const upper = taperedSeg(g.root, g.knee, rA * 0.94, Q.legR * 0.96, Q.legR * 0.76, coat, 0.35, 12);
      const joint = PM.draw.ball(g.knee, Q.legR * 0.72, coat, 0);
      const lower = taperedSeg(g.knee, g.paw, Q.legR * 0.72, Q.legR * 0.64, Q.legR * 0.56, coat, 0.35, 12);
      const pB = { fw, sd, up: [0, 0, 1] };
      const pawC = add3(g.paw, mul3(fw, Q.pawR * 0.32), [0, 0, -Q.pawR * 0.08]);
      let paw = blob(pawC, pB, Q.pawR * 1.10, Q.pawR * 0.92, Q.pawR * 0.68, pawM, 0.35, 12, 6);
      for (const [fo, so] of [[0.85, -0.45], [0.98, 0], [0.85, 0.45]]){
        paw += blob(add3(pawC, mul3(fw, Q.pawR * fo), mul3(sd, Q.pawR * so), [0, 0, -Q.pawR * 0.12]), pB, Q.pawR * 0.44, Q.pawR * 0.38, Q.pawR * 0.38, pawM, 0.2, 8, 5);
      }
      items.push({ at: add3(mid3(g.knee, g.paw), outward), svg: upper + joint + lower + paw });
    }

    // Sweeping question-mark tail
    const base = add3(J.hip, mul3(J.Bb.fw, -Q.rumpR * .75), mul3(J.Bb.up, Q.rumpR * .35)), tp = [base];
    const n = Q.tailN, wagA = (Q.wag + .25 * clamp(J.gait)) * Math.sin(t * Q.wagHz), up = [0, 0, 1];
    let d = norm(add3(mul3(J.B.fw, -1), mul3(up, Q.tailLift)));
    for (let i = 0; i < n; i++){
      d = norm(rot(d, up, wagA / n * 1.6));
      d = norm(rot(d, norm(cross(d, up)), -Q.tailCurl / n * (1 - J.sit)));
      if (Q.tailHook && i >= n / 2) d = norm(rot(d, J.B.fw, Q.tailHook * 2 / n * (1 - J.sit)));
      if (J.sit > 0) d = norm(lerp3(d, rot(norm(add3(mul3(J.B.fw, -.35), mul3(J.B.sd, -.9), [0, 0, -.2])), up, Q.sitWrap * (i + 1) / n), J.sit));
      const nxt = add3(tp[tp.length - 1], mul3(d, Q.tailLen / n));
      nxt[2] = Math.max(nxt[2], J.G + .5);
      tp.push(nxt);
    }
    const tail = sleekTail(tp, Q.tailR * 1.12, Q.tailR * 0.65, coat, look.tailTip ? mat(look.tailTip) : null, 0.4);
    items.push({ at: add3(tp[Math.floor(tp.length / 2)], mul3(fw, -Q.backR * .5)), svg: tail });

    // Neck + optional collar
    const neck = taperedSeg(J.neckBase, add3(J.hc, mul3(J.HB.up, -Q.headR * .28)), Q.neckR * 1.08, Q.neckR * 0.94, Q.neckR * 0.84, coat, 0.35, 14);
    let collar = '';
    if (look.collar){
      const cA = lerp3(J.neckBase, J.hc, .44), cB = lerp3(J.neckBase, J.hc, .58);
      collar = taperedSeg(cA, cB, Q.neckR * 1.12, Q.neckR * 1.14, Q.neckR * 1.10, mat(look.collar), 0.35, 14)
        + PM.draw.ball(add3(cA, mul3(norm(sub(J.hc, J.neckBase)), -0.1), mul3(J.HB.fw, Q.neckR * 1.1)), 0.45 * K, PALS.mustard, 0.3);
    }
    items.push({ at: lerp3(J.neckBase, J.hc, .4), svg: neck + collar });

    // Sculpted feline head + soft cheek puffs + dainty pink glossy nose + emerald eyes + 3D ears
    const hr = Q.headR, hc = J.hc, HB = J.HB;
    const headDome = blob(hc, HB, hr * Q.headLong * 1.02, hr * 1.04, hr * 0.94, coat, 0.45, 20, 10)
      + blob(add3(hc, mul3(HB.fw, hr * 0.24), mul3(HB.sd, hr * 0.50), mul3(HB.up, -hr * 0.22)), HB, hr * 0.42, hr * 0.40, hr * 0.34, coat, 0.15, 12, 6)
      + blob(add3(hc, mul3(HB.fw, hr * 0.24), mul3(HB.sd, -hr * 0.50), mul3(HB.up, -hr * 0.22)), HB, hr * 0.42, hr * 0.40, hr * 0.34, coat, 0.15, 12, 6);
    const hp = [{ at: hc, svg: headDome }];

    // Sculpted short feline muzzle + twin whisker pads + glossy pink nose
    const mz = add3(hc, mul3(HB.fw, hr * .76), mul3(HB.up, -hr * .28));
    const nosePos = add3(mz, mul3(HB.fw, hr * .32), mul3(HB.up, hr * .17));
    let muzzle = blob(mz, HB, hr * .36, hr * .48, hr * .30, belly, 0.25, 14, 7)
      + blob(nosePos, HB, hr * .13, hr * .17, hr * .12, mat('#e793a0'), 0.25, 12, 6);
    if (facesViewer(HB.fw, 0.05)){
      const np = P(...add3(nosePos, mul3(HB.fw, hr * 0.08), mul3(HB.up, hr * 0.05)));
      muzzle += `<circle cx="${np[0].toFixed(1)}" cy="${np[1].toFixed(1)}" r="${(hr * 0.05).toFixed(2)}" fill="#ffffff" fill-opacity="0.78"/>`;
      for (const sg of [1, -1]) for (const k of [-.14, 0, .12]){
        muzzle += PM.draw.line([add3(mz, mul3(HB.sd, hr * .34 * sg), mul3(HB.fw, hr * .18)), add3(mz, mul3(HB.sd, hr * 1.25 * sg), mul3(HB.up, hr * k), mul3(HB.fw, hr * .12))], .36, '#3a322d');
      }
    }
    const open = clamp(pose.talk || 0) * Math.abs(Math.sin(t * 6));
    if (open > .1 && facesViewer(HB.fw, .1)){
      muzzle += PM.draw.shape(Array.from({ length: 10 }, (_, i) => {
        const a = i / 10 * 2 * Math.PI;
        return add3(mz, mul3(HB.fw, hr * .3), mul3(HB.sd, hr * .14 * Math.cos(a)), mul3(HB.up, -hr * .2 + hr * (.05 + .1 * open) * Math.sin(a)));
      }), '#96424a', 0.3);
    }
    hp.push({ at: add3(mz, mul3(HB.fw, hr * .2)), svg: muzzle });
    hp.push({ at: add3(hc, mul3(HB.fw, hr * 1.15)), svg: catEyes(hc, HB, hr, pose.blink || 0) });

    // Sculpted 3D triangular cat ears with warm pink inner pinna
    const innerM = mat('#eca4ae');
    for (const sg of [1, -1]){
      const root = add3(hc, mul3(HB.sd, hr * .50 * sg), mul3(HB.up, hr * .64));
      const tip = add3(root, mul3(HB.up, hr * 1.02), mul3(HB.sd, hr * .24 * sg), mul3(HB.fw, hr * .04));
      let eSvg = taperedSeg(root, tip, hr * .40, hr * .26, hr * .08, coat, 0.4, 12) + PM.draw.ball(tip, hr * .08, coat, 0.2);
      if (facesViewer(HB.fw, 0.0)){
        const inB = add3(root, mul3(HB.fw, hr * .18), mul3(HB.up, hr * .10));
        eSvg += taperedSeg(inB, lerp3(inB, add3(tip, mul3(HB.fw, hr * .06)), 0.72), hr * .20, hr * .12, hr * .04, innerM, 0, 10);
      }
      hp.push({ at: add3(mid3(root, tip), mul3(HB.sd, hr * .2 * sg)), svg: eSvg });
    }
    items.push({ at: add3(hc, mul3(HB.fw, hr * .3)), svg: byDepth(hp) });

    const mouth = add3(hc, mul3(HB.fw, hr * Q.headLong + Q.snout * .8), mul3(HB.up, -hr * .45));
    if (pose.held && ((pose.hold || 0) > .3 || (pose.give || 0) > .3)){
      const svg = typeof pose.held === 'function' ? pose.held(mouth, (pose.h || 0) + Math.PI / 2)
        : ctx.drawHeld ? ctx.drawHeld(pose.held, mouth, pose.h || 0)
        : obox(mouth, HB, .8 * K, 1.6 * K, .8 * K, PALS.mustard, .9);
      items.push({ at: add3(mouth, mul3(HB.fw, 1)), svg });
    }

    const x = pose.x || 0, y = pose.y || 0, R = Q.bodyL * .75 + Q.tailLen * .5, top = hc[2] + hr * 1.8;
    return {
      box: [[x - R, y - R, G], [x + R, y + R, Math.max(top, G + 1)]],
      svg: byDepth(items),
      shadowPts: [
        ...J.legs.map(g => g.paw), J.hip, J.shoulder,
        add3(J.hip, [0, 0, Q.backR]), add3(J.shoulder, [0, 0, Q.backR]),
        add3(hc, [0, 0, hr * 1.4]), tp[tp.length - 1], mouth,
      ],
    };
  }

  PM.styleKind('realistic', 'cat', draw);
})();
