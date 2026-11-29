/* Realistic 3D sculpted dog & quadruped renderer (styles/realistic/kinds/dog.js)
   Scoped strictly to the 'realistic' Style Pack (and any style that `extends: realistic`) via PM.styleKind().
   Never mutates core src/kinds/dog.js or src/kinds/quad.js — all other styles remain 100% byte-identical.

   Anatomical upgrades over the default blocky quadruped:
   - Multi-ring athletic canine/fox torso: deep broad ribcage, tapered tucked waist/loin, muscular haunches & fluffy chest ruff
   - Sculpted muscular legs: scapula/haunch transitions -> tapered upper & lower legs -> puffy multi-toe paws
   - Sculpted head: rounded skull dome, soft cheek fluff, defined forehead stop, tapered 3D muzzle + twin soft jowls
   - Glossy wet black nose (rhinarium) with crisp white specular highlight + articulated jaw with warm pink tongue
   - Lifelike warm chestnut/amber eyes with sclera rim, dark pupil, bright studio catchlight & expressive fur brow tufts
   - Sculpted 3D contoured ears (curved floppy paddles or 3D triangular pinnae with warm SSS inner ear lining)
   - Lush multi-ring plumed tail & detailed collar with gleaming brass ID tag */
(function(){
  const { mat, pt, rot, blob, obox, dotOn, facesViewer, quadruped, quadProportions, groundOf } = CAST;

  function hexToRgb(h){
    if (typeof h !== 'string' || h[0] !== '#') return [190, 130, 80];
    const s = h.length === 4 ? h[1]+h[1]+h[2]+h[2]+h[3]+h[3] : h.slice(1, 7);
    const v = parseInt(s, 16);
    return [(v >> 16) & 255, (v >> 8) & 255, v & 255];
  }
  function rgbToHex(r, g, b){
    const c = x => Math.max(0, Math.min(255, Math.round(x))).toString(16).padStart(2, '0');
    return '#' + c(r) + c(g) + c(b);
  }
  function mixHex(h1, h2, k){
    const a = hexToRgb(h1), b = hexToRgb(h2);
    return rgbToHex(a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k);
  }

  /* Smooth tapered 3-ring limb / snout segment */
  function taperedSeg(a, b, r0, rMid, r1, m, w = 0.5, n = 14){
    const dv = sub(b, a), len = Math.hypot(...dv);
    if (len < 1e-4) return '';
    const d = mul3(dv, 1 / len);
    const u = norm(cross(d, Math.abs(d[2]) < 0.9 ? [0, 0, 1] : [1, 0, 0])), v = cross(d, u);
    const ring = (p, rr) => Array.from({ length: n }, (_, i) => {
      const ang = (i / n) * 2 * Math.PI, c = Math.cos(ang) * rr, sn = Math.sin(ang) * rr;
      return [p[0] + u[0]*c + v[0]*sn, p[1] + u[1]*c + v[1]*sn, p[2] + u[2]*c + v[2]*sn];
    });
    const mPt = lerp3(a, b, 0.45);
    const R0 = ring(a, r0), R1 = ring(mPt, rMid), R2 = ring(b, r1);
    let s = PM.draw.loft(R0, R1, nr => PM.draw.toneI(nr, m), false, { kind: 'limb' })
          + PM.draw.loft(R1, R2, nr => PM.draw.toneI(nr, m), false, { kind: 'limb' });
    const capEnd = vis(d) ? R2 : R0, capN = vis(d) ? d : mul3(d, -1);
    if (vis(capN)) s += PM.draw.face(pd(capEnd), PM.draw.toneI(capN, m), { kind: 'cap', normal: capN });
    if (w > 0) s += PM.draw.hullInk([...R0, ...R1, ...R2], w, { kind: 'limb' });
    return s;
  }

  /* Multi-ring athletic quadruped torso lofted from rump -> tucked waist -> deep ribcage -> chest (12 smooth rings) */
  function athleticTorso(hip, shoulder, Bb, backR, rumpR, br, m, w = 0.42){
    const len = Math.hypot(...sub(shoulder, hip));
    const n = 26;
    // [fraction along hip->shoulder, side radius, vertical radius, vertical center offset]
    const spec = [
      [-0.36, rumpR * 0.42, rumpR * 0.44, -0.04 * rumpR],
      [-0.24, rumpR * 0.74, rumpR * 0.76,  0.01 * rumpR],
      [-0.10, rumpR * 0.94, rumpR * 0.95,  0.05 * rumpR],
      [ 0.06, rumpR * 0.98, rumpR * 0.96,  0.06 * rumpR],
      [ 0.24, lerp(rumpR, backR, 0.4) * 0.90 * br, lerp(rumpR, backR, 0.4) * 0.87 * br, 0.11 * backR],
      [ 0.42, backR * 0.84 * br, backR * 0.80 * br, 0.14 * backR],   // athletic tucked canine waist/loin
      [ 0.58, backR * 0.94 * br, backR * 0.93 * br, 0.06 * backR],
      [ 0.74, backR * 1.04 * br, backR * 1.06 * br, -0.04 * backR],  // deep broad ribcage
      [ 0.90, backR * 1.05 * br, backR * 1.06 * br, -0.06 * backR],
      [ 1.04, backR * 0.98 * br, backR * 0.99 * br, -0.04 * backR],  // sculpted chest front
      [ 1.16, backR * 0.76 * br, backR * 0.78 * br,  0.00],
      [ 1.24, backR * 0.46 * br, backR * 0.48 * br,  0.03 * backR],
    ];
    const rings = spec.map(([u, rs, ru, zOff]) => {
      const c = add3(hip, mul3(Bb.fw, u * len), mul3(Bb.up, zOff));
      return Array.from({ length: n }, (_, i) => {
        const a = (i / n) * 2 * Math.PI;
        return pt(c, Bb, 0, rs * Math.cos(a), ru * Math.sin(a));
      });
    });
    let s = '';
    for (let i = 0; i < rings.length - 1; i++){
      s += PM.draw.loft(rings[i], rings[i + 1], nr => PM.draw.toneI(nr, m), false, { kind: 'body' });
    }
    if (vis(Bb.fw)) s += PM.draw.face(pd(rings[rings.length - 1]), PM.draw.toneI(Bb.fw, m), { kind: 'cap', normal: Bb.fw });
    if (vis(mul3(Bb.fw, -1))) s += PM.draw.face(pd(rings[0]), PM.draw.toneI(mul3(Bb.fw, -1), m), { kind: 'cap', normal: mul3(Bb.fw, -1) });
    if (w > 0) s += PM.draw.hullInk(rings.flat(), w, { kind: 'body' });
    return s;
  }

  /* Lush 3D lofted plumed tail through 3D curve points */
  function plumedTail(pts, r0, r1, m, tipM, w = 0.55){
    const n = 12;
    const rings = [];
    for (let i = 0; i < pts.length; i++){
      const prev = pts[Math.max(0, i - 1)], nxt = pts[Math.min(pts.length - 1, i + 1)];
      const d = norm(sub(nxt, prev));
      const u = norm(cross(d, Math.abs(d[2]) < 0.9 ? [0, 0, 1] : [1, 0, 0])), v = cross(d, u);
      const frac = i / Math.max(1, pts.length - 1);
      // Plume swell around 35% of tail length, then smooth furry taper to tip
      const swell = 1.0 + 0.28 * Math.sin(Math.PI * Math.pow(frac, 0.75));
      const rr = lerp(r0, r1, frac) * swell;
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
    s += PM.draw.ball(pts[pts.length - 1], r1 * 0.92, tipM || m, w * 0.45);
    if (w > 0) s += PM.draw.hullInk(rings.flat(), w, { kind: 'tail' });
    return s;
  }

  /* Sculpted puffy canine/animal paw with 3 distinct rounded toe cushions */
  function sculptedPaw(paw, fw, sd, r, m){
    const B = { fw, sd, up: [0, 0, 1] };
    const baseC = add3(paw, mul3(fw, r * 0.30), [0, 0, -r * 0.08]);
    let s = blob(baseC, B, r * 1.15, r * 0.96, r * 0.72, m, 0.45, 14, 7);
    // 3 distinct front toe beans/knuckles
    for (const [fOff, sOff, k] of [[0.88, -0.52, 0.46], [1.05, 0.0, 0.50], [0.88, 0.52, 0.46]]){
      const tc = add3(baseC, mul3(fw, r * fOff), mul3(sd, r * sOff), [0, 0, -r * 0.14]);
      s += blob(tc, B, r * k * 1.1, r * k * 0.85, r * k * 0.85, m, 0.25, 10, 5);
    }
    return s;
  }

  /* Lifelike expressive animal eye (warm iris + pupil + sclera rim + bright white catchlight + soft fur brow spot) */
  function realisticAnimalEyes(hc, HB, r, k, irisCol, spread, high, blink, browFurHex){
    let s = '';
    const g3 = v => v.toFixed(2);
    for (const sg of [1, -1]){
      const n = norm(add3(mul3(HB.fw, .86), mul3(HB.sd, spread * sg), mul3(HB.up, high)));
      if (dot(rotV(n), [1, 1, 1]) / Math.sqrt(3) < 0.15) continue;
      const p = add3(hc, mul3(n, r * 1.01));
      const eR = 0.175 * r * k;
      const q = P(...p);
      const uPt = P(...add3(p, HB.up));
      const ul = Math.hypot(uPt[0] - q[0], uPt[1] - q[1]) || 1;
      const U = [(uPt[0] - q[0]) / ul, (uPt[1] - q[1]) / ul];
      const S = [-U[1], U[0]];

      // Soft expressive lighter fur brow dot above the eye (classic Pixar dog/fox charm!)
      if (browFurHex){
        const bn = norm(add3(mul3(HB.fw, .86), mul3(HB.sd, spread * 0.92 * sg), mul3(HB.up, high + 0.22)));
        if (facesViewer(bn, 0.2)){
          const bp = P(...add3(hc, mul3(bn, r * 1.01)));
          s += `<circle cx="${g3(bp[0])}" cy="${g3(bp[1])}" r="${(eR * 0.58).toFixed(2)}" fill="${browFurHex}" fill-opacity="0.52"/>`;
        }
      }

      if (blink >= 0.82){
        s += `<path d="M${g3(q[0] - S[0]*eR*1.15)} ${g3(q[1] - S[1]*eR*1.15)}L${g3(q[0] + S[0]*eR*1.15)} ${g3(q[1] + S[1]*eR*1.15)}" fill="none" stroke="#1e1815" stroke-width="${(eR * 0.50).toFixed(2)}" stroke-linecap="round"/>`;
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
      // Subtle dark lash rim + warm ivory sclera + rich chestnut/amber iris + deep pupil + dual catchlights
      s += `<path d="${ell(q[0], q[1], eR * 1.18, ry * 1.10, 14)}" fill="#f6f2ea" stroke="#1f1815" stroke-width="${(eR * 0.24).toFixed(2)}"/>`;
      s += `<path d="${ell(q[0], q[1], eR * 0.94, ry * 0.94, 14)}" fill="${irisCol}"/>`;
      s += `<path d="${ell(q[0], q[1], eR * 0.58, ry * 0.58, 12)}" fill="#141112"/>`;
      if (blink < 0.55){
        const c1x = q[0] - S[0]*eR*0.30 + U[0]*eR*0.28;
        const c1y = q[1] - S[1]*eR*0.30 + U[1]*eR*0.28;
        s += `<circle cx="${g3(c1x)}" cy="${g3(c1y)}" r="${(eR * 0.28).toFixed(2)}" fill="#ffffff" fill-opacity="0.95"/>`;
        const c2x = q[0] + S[0]*eR*0.24 - U[0]*eR*0.24;
        const c2y = q[1] + S[1]*eR*0.24 - U[1]*eR*0.24;
        s += `<circle cx="${g3(c2x)}" cy="${g3(c2y)}" r="${(eR * 0.11).toFixed(2)}" fill="#ffffff" fill-opacity="0.55"/>`;
      }
    }
    return s;
  }

  /* Sculpted 3D contoured ears (floppy curved paddle, upright 3D pinna with SSS inner ear, or small rounded ear) */
  function sculptedEar(hc, HB, r, sg, earStyle, E, earM, innerM){
    const root = add3(hc, mul3(HB.sd, r * 0.58 * sg), mul3(HB.up, r * 0.68));
    if (earStyle === 'floppy'){
      // Smoothly curved 3D drooping canine ear (3 segments: fold over -> mid cheek flap -> soft rounded ear tip)
      const p0 = add3(root, mul3(HB.fw, r * 0.08 * E));
      const p1 = add3(root, mul3(HB.sd, r * 0.42 * sg * E), mul3(HB.up, -r * 0.22 * E), mul3(HB.fw, r * 0.05 * E));
      const p2 = add3(root, mul3(HB.sd, r * 0.52 * sg * E), mul3(HB.up, -r * 0.85 * E), mul3(HB.fw, r * 0.08 * E));
      const p3 = add3(root, mul3(HB.sd, r * 0.44 * sg * E), mul3(HB.up, -r * 1.24 * E), mul3(HB.fw, r * 0.14 * E));
      const EB = { fw: HB.fw, sd: HB.sd, up: HB.up };
      let s = blob(p0, EB, r * 0.36 * E, r * 0.26 * E, r * 0.26 * E, earM, 0.35, 12, 6);
      s += taperedSeg(p0, p1, r * 0.34 * E, r * 0.36 * E, r * 0.34 * E, earM, 0.35, 12);
      s += taperedSeg(p1, p2, r * 0.35 * E, r * 0.38 * E, r * 0.34 * E, earM, 0.40, 12);
      s += blob(p2, EB, r * 0.38 * E, r * 0.16 * E, r * 0.42 * E, earM, 0.40, 14, 7);
      s += blob(p3, EB, r * 0.30 * E, r * 0.13 * E, r * 0.24 * E, earM, 0.35, 12, 6);
      return { at: add3(p2, mul3(HB.sd, r * 0.22 * sg)), svg: s };
    }
    if (earStyle === 'small'){
      const mid = add3(root, mul3(HB.up, r * 0.32 * E), mul3(HB.sd, r * 0.22 * sg * E), mul3(HB.fw, r * 0.08 * E));
      const tip = add3(root, mul3(HB.up, r * 0.62 * E), mul3(HB.sd, r * 0.34 * sg * E), mul3(HB.fw, r * 0.14 * E));
      let s = taperedSeg(root, tip, r * 0.34 * E, r * 0.26 * E, r * 0.14 * E, earM, 0.45, 12) + PM.draw.ball(tip, r * 0.14 * E, earM, 0.3);
      return { at: add3(mid, mul3(HB.sd, r * 0.2 * sg)), svg: s };
    }
    // Pointy 3D sculpted triangular pinna (dog, fox, cat) with warm inner ear lining
    const baseC = add3(root, mul3(HB.sd, r * 0.08 * sg * E));
    const tip = add3(root, mul3(HB.up, r * 1.14 * E), mul3(HB.sd, r * 0.26 * sg * E), mul3(HB.fw, r * 0.04 * E));
    let s = taperedSeg(baseC, tip, r * 0.42 * E, r * 0.28 * E, r * 0.09 * E, earM, 0.45, 12)
          + PM.draw.ball(tip, r * 0.09 * E, earM, 0.25);
    if (facesViewer(HB.fw, 0.0)){
      const inM = innerM || mat('#e8a39c');
      const inBase = add3(baseC, mul3(HB.fw, r * 0.20 * E), mul3(HB.up, r * 0.12 * E));
      const inTip = lerp3(inBase, add3(tip, mul3(HB.fw, r * 0.07 * E)), 0.72);
      s += taperedSeg(inBase, inTip, r * 0.20 * E, r * 0.13 * E, r * 0.04 * E, inM, 0, 10);
    }
    return { at: add3(mid3(baseC, tip), mul3(HB.sd, r * 0.22 * sg)), svg: s };
  }

  /* Glossy wet nose (rhinarium) with crisp specular dot */
  function wetNose(nosePos, HB, nr, noseM){
    const s = blob(nosePos, HB, nr * 0.92, nr * 1.18, nr * 0.88, noseM, 0.4, 14, 7);
    const nN = norm(add3(mul3(HB.fw, 0.9), mul3(HB.up, 0.42)));
    if (!facesViewer(nN, 0.05)) return s;
    const spPos = P(...add3(nosePos, mul3(HB.fw, nr * 0.72), mul3(HB.up, nr * 0.42), mul3(HB.sd, nr * 0.22)));
    return s + `<circle cx="${spPos[0].toFixed(1)}" cy="${spPos[1].toFixed(1)}" r="${(nr * 0.34).toFixed(2)}" fill="#ffffff" fill-opacity="0.72"/>`;
  }

  /* Shared realistic quadruped body + face composer */
  function buildRealisticQuad(getQ, faceBuilder){
    const tailPts = (J, Q, t) => {
      const base = add3(J.hip, mul3(J.Bb.fw, -Q.rumpR * .75), mul3(J.Bb.up, Q.rumpR * .35)), pts = [base];
      const n = Q.tailN, wagA = (Q.wag + .25 * clamp(J.gait)) * Math.sin(t * Q.wagHz), up = [0, 0, 1];
      let d = norm(add3(mul3(J.B.fw, -1), mul3(up, Q.tailLift)));
      for (let i = 0; i < n; i++){
        d = norm(rot(d, up, wagA / n * 1.6));
        d = norm(rot(d, norm(cross(d, up)), -Q.tailCurl / n * (1 - J.sit)));
        if (Q.tailHook && i >= n / 2) d = norm(rot(d, J.B.fw, Q.tailHook * 2 / n * (1 - J.sit)));
        if (J.sit > 0) d = norm(lerp3(d, rot(norm(add3(mul3(J.B.fw, -.35), mul3(J.B.sd, -.9), [0, 0, -.2])), up, Q.sitWrap * (i + 1) / n), J.sit));
        const nxt = add3(pts[pts.length - 1], mul3(d, Q.tailLen / n));
        nxt[2] = Math.max(nxt[2], J.G + .5);
        pts.push(nxt);
      }
      return pts;
    };

    return function draw(pose, look, ctx){
      const G = groundOf(pose, ctx), Q = quadProportions(getQ(look), look.proportions), J = quadruped(pose, Q, G), t = pose.t || 0, K = Q.K;
      const coat = mat(look.color), belly = mat(look.belly || look.color), items = [], { fw, sd } = J.B;

      // 1. Athletic multi-ring torso + subtle belly/chest ruff + stripes/spots
      const br = 1 + .045 * (pose.breathe || 0), bc = mid3(J.hip, J.shoulder), half = Math.hypot(...sub(J.shoulder, J.hip)) / 2;
      let body = athleticTorso(J.hip, J.shoulder, J.Bb, Q.backR, Q.rumpR, br, coat, 0.65);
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
      if (look.spots){
        const sm = mat(look.spots);
        for (const [a, b] of [[.3, .5], [-.4, -.3], [.1, -.8], [-.2, .9]]){
          const nrm = norm(add3(mul3(J.Bb.up, .8), mul3(J.Bb.sd, b)));
          body += dotOn(add3(bc, mul3(J.Bb.fw, a * half * 1.4), mul3(nrm, Q.backR * .96)), nrm, Q.backR * .32, PM.draw.toneI(nrm, sm));
        }
      }
      items.push({ at: bc, svg: body });

      // Integrated silky chest ruff (seated flush into front ribcage, zero hanging ball look)
      const ruffC = add3(J.shoulder, mul3(J.Bb.fw, Q.backR * .68), mul3(J.Bb.up, -Q.backR * .06));
      const ruffSvg = blob(ruffC, J.Bb, Q.backR * .34, Q.backR * .62, Q.backR * .66, belly, 0.25, 16, 8)
        + blob(add3(ruffC, mul3(J.Bb.fw, Q.backR * .14), mul3(J.Bb.up, -Q.backR * .18)), J.Bb, Q.backR * .26, Q.backR * .46, Q.backR * .44, belly, 0.15, 14, 7);
      items.push({ at: add3(J.shoulder, mul3(J.Bb.fw, Q.backR * 1.1)), svg: ruffSvg });

      // 2. Sculpted muscular legs + puffy multi-toe paws
      const pawM = look.socks ? mat(look.socks) : coat;
      for (const g of J.legs){
        const rA = g.front ? Q.legR * 1.12 : Q.legR * 1.48;
        const rMidU = g.front ? Q.legR * 0.96 : Q.legR * 1.18;
        const outward = mul3(sd, Q.legW * .5 * g.sg);
        // Sculpted shoulder/haunch muscle cap blending seamlessly into body
        const hipCap = blob(add3(g.root, mul3(J.Bb.up, Q.legR * 0.25)), J.Bb, rA * 0.98, rA * 0.84, rA * 1.05, coat, 0.3, 12, 6);
        const upper = taperedSeg(g.root, g.knee, rA * 0.94, rMidU, Q.legR * 0.80, coat, 0.45, 14);
        const joint = PM.draw.ball(g.knee, Q.legR * 0.76, coat, 0.2);
        const lower = taperedSeg(g.knee, g.paw, Q.legR * 0.76, Q.legR * 0.68, Q.legR * 0.62, coat, 0.45, 14);
        const paw = sculptedPaw(g.paw, fw, sd, Q.pawR * 0.95, pawM);
        items.push({ at: add3(mid3(g.knee, g.paw), outward), svg: hipCap + upper + joint + lower + paw });
      }

      // 3. Lush plumed 3D tail
      const tp = tailPts(J, Q, t);
      const tipM = look.tailTip ? mat(look.tailTip) : null;
      const tail = plumedTail(tp, Q.tailR * 1.15, Q.tailR * 0.58, coat, tipM, 0.5);
      items.push({ at: add3(tp[Math.floor(tp.length / 2)], mul3(fw, -Q.backR * .5)), svg: tail });

      // 4. Sculpted muscular tapered neck + detailed collar & gleaming brass tag
      const neckEnd = add3(J.hc, mul3(J.HB.up, -Q.headR * .28));
      const neck = taperedSeg(J.neckBase, neckEnd, Q.neckR * 1.12, Q.neckR * 0.98, Q.neckR * 0.88, coat, 0.45, 16);
      let collar = '';
      if (look.collar){
        const cA = lerp3(J.neckBase, J.hc, .44), cB = lerp3(J.neckBase, J.hc, .58);
        const colM = mat(look.collar);
        collar = taperedSeg(cA, cB, Q.neckR * 1.15, Q.neckR * 1.17, Q.neckR * 1.12, colM, 0.45, 16);
        const tagPos = add3(cA, mul3(norm(sub(J.hc, J.neckBase)), -0.15), mul3(J.HB.fw, Q.neckR * 1.15));
        collar += PM.draw.ball(tagPos, 0.52 * K, PALS.mustard, 0.35);
        const tagN = J.HB.fw;
        if (facesViewer(tagN, 0.1)){
          const tp2 = P(...add3(tagPos, mul3(tagN, 0.35 * K), [0, 0, 0.15 * K]));
          collar += `<circle cx="${tp2[0].toFixed(1)}" cy="${tp2[1].toFixed(1)}" r="${(0.18 * K).toFixed(2)}" fill="#fff8d6" fill-opacity="0.85"/>`;
        }
      }
      items.push({ at: lerp3(J.neckBase, J.hc, .4), svg: neck + collar });

      // 5. Sculpted head dome + soft cheek fluff + face (muzzle, jowls, wet nose, lifelike eyes, 3D ears)
      const hr = Q.headR;
      const headDome = blob(J.hc, J.HB, hr * Q.headLong * 1.02, hr * 1.02, hr * 0.94, coat, 0.55, 20, 10)
        // Soft cheek fur cushions giving realistic canine/fox facial width
        + blob(add3(J.hc, mul3(J.HB.fw, hr * 0.25), mul3(J.HB.sd, hr * 0.52), mul3(J.HB.up, -hr * 0.22)), J.HB, hr * 0.46, hr * 0.42, hr * 0.38, coat, 0.2, 12, 6)
        + blob(add3(J.hc, mul3(J.HB.fw, hr * 0.25), mul3(J.HB.sd, -hr * 0.52), mul3(J.HB.up, -hr * 0.22)), J.HB, hr * 0.46, hr * 0.42, hr * 0.38, coat, 0.2, 12, 6);
      const hp = [{ at: J.hc, svg: headDome }];
      hp.push(...faceBuilder(J, Q, look, t, pose, { coat, belly }));
      items.push({ at: add3(J.hc, mul3(J.HB.fw, hr * .3)), svg: byDepth(hp) });

      // 6. Carried in mouth
      const mouth = add3(J.hc, mul3(J.HB.fw, hr * Q.headLong + Q.snout * .8), mul3(J.HB.up, -hr * .45));
      if (pose.held && ((pose.hold || 0) > .3 || (pose.give || 0) > .3)){
        const svg = typeof pose.held === 'function' ? pose.held(mouth, (pose.h || 0) + Math.PI / 2)
          : ctx.drawHeld ? ctx.drawHeld(pose.held, mouth, pose.h || 0)
          : obox(mouth, J.HB, .8 * K, 1.6 * K, .8 * K, PALS.mustard, .9);
        items.push({ at: add3(mouth, mul3(J.HB.fw, 1)), svg });
      }

      const x = pose.x || 0, y = pose.y || 0, R = Q.bodyL * .75 + Q.tailLen * .5, top = J.hc[2] + hr * 1.8;
      return {
        box: [[x - R, y - R, G], [x + R, y + R, Math.max(top, G + 1)]],
        svg: byDepth(items),
        shadowPts: [
          ...J.legs.map(g => g.paw), J.hip, J.shoulder,
          add3(J.hip, [0, 0, Q.backR]), add3(J.shoulder, [0, 0, Q.backR]),
          add3(J.hc, [0, 0, hr * 1.4]), tp[tp.length - 1], mouth,
        ],
      };
    };
  }

  /* ---- 1. Realistic Dog ('dog') ---- */
  function dogQ(look){
    const K = look.size || 1, backH = 11 * K, rootDrop = 1.6 * K, pawR = .9 * K;
    const leg = (backH - rootDrop - pawR) * 1.04;
    return {
      K, backH, bodyL: 11 * K, backR: 3.4 * K, rumpR: 3.4 * K, headR: 3.3 * K, headLong: 1.05, neckL: 4.2 * K, neckR: 1.9 * K, legW: 2.1 * K,
      rootDrop, pawR, legF: leg, legH: leg * 1.02, legR: 1.25 * K, stride: 16 * K, runStride: 24 * K,
      tailN: look.tail === 'short' ? 2 : 5, tailLen: (look.tail === 'short' ? 2.5 : 8) * K, tailR: .8 * K, tailCurl: look.tail === 'curly' ? 3.6 : 1.2,
      tailLift: look.tail === 'curly' ? 1.6 : .9, wag: .5, wagHz: 11, snout: 2.6 * K, sitWrap: 1.4,
    };
  }
  function dogFace(J, Qd, look, t, pose, m){
    const { hc, HB } = J, r = Qd.headR, out = [];
    // Sculpted bridge + tapered muzzle + soft rounded jowl cushions + wet specular nose
    const s0 = add3(hc, mul3(HB.fw, r * .68), mul3(HB.up, -r * .24));
    const s1 = add3(hc, mul3(HB.fw, r * 1.04 + Qd.snout), mul3(HB.up, -r * .34));
    let snout = taperedSeg(s0, s1, r * .56, r * .50, r * .42, m.belly, 0.45, 16)
      + blob(s1, HB, r * .44, r * .46, r * .38, m.belly, 0.35, 14, 7);
    // Twin soft rounded jowls/flews on sides of muzzle tip
    for (const sg of [1, -1]){
      const jc = add3(s1, mul3(HB.fw, -r * .14), mul3(HB.sd, r * .28 * sg), mul3(HB.up, -r * .16));
      snout += blob(jc, HB, r * .30, r * .26, r * .24, m.belly, 0.2, 12, 6);
    }
    // Glossy wet black nose
    const nosePos = add3(s1, mul3(HB.fw, r * .34), mul3(HB.up, r * .16));
    snout += wetNose(nosePos, HB, r * .25, DARK);
    // Articulated jaw & warm pink tongue when barking/talking
    const open = clamp(pose.talk || 0) * Math.abs(Math.sin(t * 8));
    if (open > .1){
      const j0 = add3(s0, mul3(HB.up, -r * .36));
      const j1 = add3(s1, mul3(HB.up, -r * (.32 + .48 * open)), mul3(HB.fw, -r * .26));
      const tongueC = add3(lerp3(j0, j1, 0.65), mul3(HB.up, r * .08));
      snout = taperedSeg(j0, j1, r * .30, r * .26, r * .20, mat('#9e3e40'), 0.35, 12)
        + blob(tongueC, HB, r * .28, r * .22, r * .12, mat('#e47e85'), 0.2, 10, 5)
        + snout;
    }
    out.push({ at: mid3(s0, s1), svg: snout });

    // Expressive warm chestnut dog eyes + lighter fur brow tufts
    const browFur = mixHex((m.belly && m.belly.l) || '#f3e2c4', (m.coat && m.coat.l) || '#c98a4b', 0.35);
    out.push({ at: add3(hc, mul3(HB.fw, r * 1.2)), svg: realisticAnimalEyes(hc, HB, r, 1.05, '#59361f', .40, .27, pose.blink || 0, browFur) });

    // Sculpted 3D ears
    const earM = look.earColor ? mat(look.earColor) : m.coat;
    const innerM = mat(mixHex((m.belly && m.belly.l) || '#f3e2c4', '#de8d88', 0.42));
    for (const sg of [1, -1]){
      out.push(sculptedEar(hc, HB, r, sg, look.ears || 'floppy', 1.0, earM, innerM));
    }
    return out;
  }

  PM.styleKind('realistic', 'dog', buildRealisticQuad(dogQ, dogFace));

  /* ---- 2. Realistic Quadruped ('quad': Foxes, Cats, etc. from library/species/*.yaml) ---- */
  const speciesMap = () => (window.__LIBRARY && window.__LIBRARY.species) || {};
  const spOf = look => speciesMap()[look.species] || {};
  const withSpecies = look => {
    const s = spOf(look), out = Object.assign({}, look);
    for (const [k, v] of Object.entries(s.look || {})) if (out[k] == null) out[k] = v;
    return out;
  };
  function quadQ(look){
    const s = spOf(look), b = s.body || {}, tl = s.tail || {}, K = look.size || 1, n = (k, d) => (b[k] == null ? d : b[k]) * K;
    const backH = n('backH', 10), rootDrop = n('rootDrop', 1.4), pawR = n('pawR', .8), leg = (backH - rootDrop - pawR) * 1.04;
    return {
      K, backH, bodyL: n('bodyL', 10), backR: n('backR', 3), rumpR: n('rumpR', 3), headR: n('headR', 3), headLong: b.headLong == null ? 1 : b.headLong,
      neckL: n('neckL', 3.8), neckR: n('neckR', 1.7), legW: n('legW', 1.9), rootDrop, pawR, legF: leg, legH: leg * (b.legH == null ? 1.02 : b.legH),
      legR: n('legR', 1.1), stride: n('stride', 14), runStride: n('runStride', 21), tailN: tl.n || 5, tailLen: (tl.len == null ? 8 : tl.len) * K,
      tailR: (tl.r == null ? .8 : tl.r) * K, tailCurl: tl.curl == null ? 1 : tl.curl, tailLift: tl.lift == null ? .9 : tl.lift, wag: tl.wag == null ? .4 : tl.wag,
      wagHz: tl.wagHz || 4, snout: ((s.face || {}).snoutLen == null ? 1.5 : s.face.snoutLen) * K, sitWrap: tl.sitWrap == null ? 1.8 : tl.sitWrap,
    };
  }
  function quadFace(J, Qd, look, t, pose, m){
    const fc = spOf(look).face || {}, { hc, HB } = J, r = Qd.headR, out = [], open = clamp(pose.talk || 0) * Math.abs(Math.sin(t * 7));
    const nose = mat(fc.nose || '#272421');
    if (fc.snout === 'short'){
      const mz = add3(hc, mul3(HB.fw, r * .76), mul3(HB.up, -r * .28));
      let s = blob(mz, HB, r * .38, r * .52, r * .32, m.belly, 0.35, 14, 7)
        + wetNose(add3(mz, mul3(HB.fw, r * .32), mul3(HB.up, r * .17)), HB, r * .14, nose);
      if (open > .1 && facesViewer(HB.fw, .1)){
        s += PM.draw.shape(Array.from({ length: 10 }, (_, i) => {
          const a = i / 10 * 2 * Math.PI;
          return add3(mz, mul3(HB.fw, r * .3), mul3(HB.sd, r * .14 * Math.cos(a)), mul3(HB.up, -r * .2 + r * (.05 + .1 * open) * Math.sin(a)));
        }), '#8a3a3a', 0.35);
      }
      out.push({ at: add3(mz, mul3(HB.fw, r * .2)), svg: s });
    } else {
      const s0 = add3(hc, mul3(HB.fw, r * .68), mul3(HB.up, -r * .26));
      const s1 = add3(hc, mul3(HB.fw, r * 1.04 + Qd.snout), mul3(HB.up, -r * .36));
      let s = taperedSeg(s0, s1, r * .50, r * .40, r * .30, m.belly, 0.4, 14)
        + blob(s1, HB, r * .34, r * .34, r * .28, m.belly, 0.3, 12, 6)
        + wetNose(add3(s1, mul3(HB.fw, r * .28), mul3(HB.up, r * .12)), HB, r * .20, nose);
      if (open > .1){
        const j0 = add3(s0, mul3(HB.up, -r * .35)), j1 = add3(s1, mul3(HB.up, -r * (.3 + .5 * open)), mul3(HB.fw, -r * .3));
        s = taperedSeg(j0, j1, r * .26, r * .22, r * .16, mat('#b24a4a'), 0.3, 10) + s;
      }
      out.push({ at: mid3(s0, s1), svg: s });
    }
    if (fc.whiskers && facesViewer(HB.fw, .05)){
      const mz = add3(hc, mul3(HB.fw, r * (fc.snout === 'short' ? .78 : 1.15)), mul3(HB.up, -r * .3));
      let w = '';
      for (const sg of [1, -1]) for (const k of [-.12, .08]){
        w += PM.draw.line([add3(mz, mul3(HB.sd, r * .35 * sg)), add3(mz, mul3(HB.sd, r * 1.2 * sg), mul3(HB.up, r * k))], .4, '#3a322d');
      }
      out.push({ at: add3(mz, mul3(HB.fw, r * .4)), svg: w });
    }
    const eyeIris = fc.eyes && fc.eyes !== '#231e16' ? fc.eyes : '#7c4d1e';
    const browFur = mixHex((m.belly && m.belly.l) || '#f3e2c4', (m.coat && m.coat.l) || '#c96a30', 0.45);
    out.push({ at: add3(hc, mul3(HB.fw, r * 1.15)), svg: realisticAnimalEyes(hc, HB, r, 1.08, eyeIris, .40, .24, pose.blink || 0, browFur) });
    const E = fc.earSize == null ? 1 : fc.earSize;
    const earM = look.earColor ? mat(look.earColor) : m.coat;
    const innerM = fc.earInner ? mat(fc.earInner) : mat('#e6a29a');
    for (const sg of [1, -1]){
      out.push(sculptedEar(hc, HB, r, sg, fc.ears || 'pointy', E, earM, innerM));
    }
    return out;
  }

  const drawQuad = buildRealisticQuad(quadQ, quadFace);
  PM.styleKind('realistic', 'quad', (pose, look, ctx) => drawQuad(pose, withSpecies(look), ctx));
})();
