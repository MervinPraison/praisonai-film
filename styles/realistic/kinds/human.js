/* Realistic 3D sculpted human renderer (styles/realistic/kinds/human.js)
   Scoped strictly to the 'realistic' Style Pack (and any style that `extends: realistic`) via PM.styleKind().
   Never mutates core src/kinds/human.js — all other styles remain 100% byte-identical.

   Anatomical upgrades over the default toy-jointed human:
   - Multi-ring organically lofted torso (tailored waist, contoured chest, sloped trapezius shoulders; zero ball-joint spheres)
   - Smoothly tapered biceps, elbows, forearms, slim wrists, and sculpted 3D palms with thumbs & curled fingers
   - Sculpted thighs, knees, contoured calves, slim ankles, and 3D shoes with toe box, heel counter & outsole
   - Sculpted oval cranium + tapered jaw/chin, 3D ears with warm inner concha, 3D sculpted nose bridge & tip
   - Lifelike multi-layered eyes (soft sclera, warm colored iris, pupil, bright studio catchlight, upper eyelid lash arc)
   - Subtle skin-harmonized cheek SSS blush, natural arched brows (brow_mood G3 compliant), and sculpted lips */
(function(){
  const { mat, pt, blob, dome, obox, dotOn, facesViewer, EYE_SEEN, face, biped, groundOf } = CAST;

  const AGES = {
    adult: { K: 1,   leg: 1,   torso: 1,   arm: 1,   head: 1,    width: 1,    stoop: 0,   gait: 1,   swing: 1,  speed: 21 },
    child: { K: .62, leg: .84, torso: .9,  arm: .86, head: 1.42, width: 1.12, stoop: 0,   gait: 1,   swing: 1,  speed: 17 },
    elder: { K: .97, leg: .97, torso: .97, arm: 1,   head: 1,    width: 1.04, stoop: .2,  gait: .78, swing: .5, speed: 14 },
  };
  const BUILDS = { slim: .84, average: 1, broad: 1.24 };
  const PROPS = ['head', 'leg', 'torso', 'arm', 'width'];

  function proportions(look){
    let A = AGES[look.age] || AGES.adult;
    const own = look.proportions || {};
    if (PROPS.some(k => own[k] != null)){
      A = Object.assign({}, A);
      for (const k of PROPS) if (own[k] != null) A[k] = own[k];
    }
    const w = BUILDS[look.build] || 1, K = A.K * (look.height || 1), W = w * A.width;
    const thigh = 7.3*K*A.leg, shin = 7.1*K*A.leg;
    return {
      A, K, w: W, thigh, shin, ankleH: 1.1*K, foot: 3.0*K*Math.sqrt(A.leg), hipW: 1.9*K*W, torso: 10.6*K*A.torso,
      torsoR0: 3.3*K*W, torsoR1: 3.9*K*W, chestR: 3.9*K*W, shW: 4.4*K*W, upper: 6.1*K*A.arm, fore: 5.6*K*A.arm,
      neckL: (look.age === 'child' ? .5 : 1)*K, headR: 3.6*K*A.head, stoop: A.stoop, swing: A.swing,
      stride: (thigh + shin)*1.55*A.gait, runStride: (thigh + shin)*2.4*A.gait, limb: K*Math.sqrt(W),
    };
  }

  const partsOf = look => [...PM.parts.worn('human', look), { name: look.hair.style, def: PM.get('part', look.hair.style), params: {} }];
  const gripped = (pose, parts) => parts.some(p => p.def.grip && p.def.socket === 'hand_l') && !(pose.carryL > 0) ? Object.assign({}, pose, { carryL: 1 }) : pose;

  function sockets(J, Q){
    const K = Q.K, r = Q.headR, F = PM.parts.frame, R = J.arms.find(a => a.sg < 0), L = J.arms.find(a => a.sg > 0);
    return {
      head: F(J.hc, J.HB, r), crown: F(add3(J.hc, mul3(J.HB.up, r)), J.HB, r), face: F(add3(J.hc, mul3(J.HB.fw, r)), J.HB, r),
      nape: F(J.neckTop, { fw: J.B.fw, sd: J.B.sd, up: J.spine }, r), neck: F(J.neck, J.Bt, K), back: F(J.hip, J.Bt, K), hip: F(J.hip, J.B, K),
      hand_r: F(R.hd, J.B, K), hand_l: F(L.hd, J.B, K), shoulder_r: F(R.sh, J.B, K), shoulder_l: F(L.sh, J.B, K),
    };
  }

  /* Color helpers for skin-harmonized lips, blush, iris, and subtle cloth trim */
  function hexToRgb(h){
    if (typeof h !== 'string' || h[0] !== '#') return [180, 140, 115];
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
  function irisColorFor(look){
    const hc = (look && look.hair && look.hair.color) || '#4a3525';
    const rgb = hexToRgb(hc);
    const lum = (rgb[0] * 0.299 + rgb[1] * 0.587 + rgb[2] * 0.114) / 255;
    if (lum > 0.55) return '#5c7c8a';   // warm grey-blue / hazel for light hair
    if (rgb[0] > rgb[2] * 1.45 && lum > 0.28) return '#6e4c2e';  // warm amber-hazel
    return '#4d3322';                   // rich warm chestnut-brown
  }

  /* Smooth multi-ring elliptical loft along a local basis (for organic torso, limbs, skirts, neck) */
  function loftProfile(origin, B, ringsSpec, m, w, n = 20, capTop = true, capBot = false){
    const rings = ringsSpec.map(([zOff, rf, rs, fwOff = 0]) => {
      const c = pt(origin, B, fwOff, 0, zOff);
      return Array.from({ length: n }, (_, i) => {
        const a = (i / n) * 2 * Math.PI;
        return pt(c, B, rf * Math.cos(a), rs * Math.sin(a), 0);
      });
    });
    let s = '';
    for (let i = 0; i < rings.length - 1; i++){
      s += PM.draw.loft(rings[i], rings[i + 1], nr => PM.draw.toneI(nr, m), false, { kind: 'body' });
    }
    if (capTop && vis(B.up)) s += PM.draw.face(pd(rings[rings.length - 1]), PM.draw.toneI(B.up, m), { kind: 'cap', normal: B.up });
    if (capBot && vis(mul3(B.up, -1))) s += PM.draw.face(pd(rings[0]), PM.draw.toneI(mul3(B.up, -1), m), { kind: 'cap', normal: mul3(B.up, -1) });
    if (w > 0) s += PM.draw.hullInk(rings.flat(), w, { kind: 'body' });
    return s;
  }

  /* Sculpted tapered anatomical limb segment (smooth 4-ring profile: start -> upper -> lower -> end) */
  function taperedLimb(a, b, r0, rMid, r1, m, w = 0.45, n = 18, capStart = true, capEndFlag = true){
    const dv = sub(b, a), len = Math.hypot(...dv);
    if (len < 1e-4) return '';
    const d = mul3(dv, 1 / len);
    const u = norm(cross(d, Math.abs(d[2]) < 0.9 ? [0, 0, 1] : [1, 0, 0])), v = cross(d, u);
    const ring = (p, rr) => Array.from({ length: n }, (_, i) => {
      const ang = (i / n) * 2 * Math.PI, c = Math.cos(ang) * rr, sn = Math.sin(ang) * rr;
      return [p[0] + u[0]*c + v[0]*sn, p[1] + u[1]*c + v[1]*sn, p[2] + u[2]*c + v[2]*sn];
    });
    const R0 = ring(a, r0);
    const R1 = ring(lerp3(a, b, 0.32), lerp(r0, rMid, 0.78));
    const R2 = ring(lerp3(a, b, 0.66), lerp(rMid, r1, 0.55));
    const R3 = ring(b, r1);
    let s = PM.draw.loft(R0, R1, nr => PM.draw.toneI(nr, m), false, { kind: 'limb' })
          + PM.draw.loft(R1, R2, nr => PM.draw.toneI(nr, m), false, { kind: 'limb' })
          + PM.draw.loft(R2, R3, nr => PM.draw.toneI(nr, m), false, { kind: 'limb' });
    if (capEndFlag && vis(d)) s += PM.draw.face(pd(R3), PM.draw.toneI(d, m), { kind: 'cap', normal: d });
    if (capStart && vis(mul3(d, -1))) s += PM.draw.face(pd(R0), PM.draw.toneI(mul3(d, -1), m), { kind: 'cap', normal: mul3(d, -1) });
    if (w > 0) s += PM.draw.hullInk([...R0, ...R1, ...R2, ...R3], w, { kind: 'limb' });
    return s;
  }

  /* Sculpted 3D human hand: tapered palm + subtle thumb + curled finger cluster (or pointing finger) */
  function sculptedHand(el, hd, B, sg, K, L, skin, point){
    const d = norm(sub(hd, el));
    const u0 = sub(B.fw, mul3(d, dot(B.fw, d)));
    const fwH = Math.hypot(...u0) > 1e-4 ? norm(u0) : B.fw;
    const sdH = norm(cross(d, fwH));
    const HB = { fw: fwH, sd: sdH, up: d };
    const palmC = add3(hd, mul3(d, 0.35 * L));
    // Sculpted flattened oval palm + curled fingers + distinct thumb
    let s = blob(palmC, HB, 0.62 * L, 0.92 * L, 1.05 * L, skin, 0.55, 14, 7);
    const thumbC = add3(hd, mul3(fwH, 0.68 * L), mul3(sdH, -0.58 * L * sg), mul3(d, 0.28 * L));
    s += blob(thumbC, HB, 0.36 * L, 0.34 * L, 0.52 * L, skin, 0.4, 10, 6);
    if (point){
      s += taperedLimb(add3(hd, mul3(d, 0.55 * L)), add3(hd, mul3(d, 2.35 * K)), 0.34 * K, 0.30 * K, 0.22 * K, skin, 0.45, 10);
    } else {
      const tipC = add3(hd, mul3(d, 1.10 * L), mul3(fwH, 0.14 * L));
      s += blob(tipC, HB, 0.46 * L, 0.78 * L, 0.56 * L, skin, 0.45, 12, 6);
    }
    return s;
  }

  /* Sculpted 3D shoe: rounded toe box + arched instep + raised heel counter + subtle sole */
  function sculptedShoe(ank, toe, B, K, L, shoeM){
    const dv = sub(toe, ank), len = Math.hypot(...dv) || 1;
    const fw = mul3(dv, 1 / len), up = [0, 0, 1], sd = norm(cross(up, fw));
    const SB = { fw, sd, up: cross(fw, sd) };
    const heel = add3(ank, mul3(fw, -0.30 * len), [0, 0, -0.10 * K]);
    const mid = lerp3(ank, toe, 0.42);
    const soleM = mat(mixHex((shoeM && shoeM.l) || '#2a2420', '#181614', 0.55));
    // Lower outsole platform + sculpted shoe upper + rounded toe dome
    const soleC = add3(mid, [0, 0, -0.45 * K]);
    let s = blob(soleC, SB, len * 0.68, 1.14 * L, 0.38 * K, soleM, 0.45, 16, 6);
    s += taperedLimb(heel, add3(toe, [0, 0, -0.05 * K]), 1.12 * L, 1.16 * L, 0.96 * L, shoeM, 0.55, 14);
    s += blob(add3(toe, mul3(fw, -0.08 * len), [0, 0, -0.05 * K]), SB, 0.98 * L, 1.04 * L, 0.78 * L, shoeM, 0.45, 14, 7);
    s += blob(add3(heel, [0, 0, 0.22 * K]), SB, 0.85 * L, 1.02 * L, 0.85 * L, shoeM, 0.45, 12, 6);
    return s;
  }

  /* Lifelike multi-layered Pixar-style eye (almond sclera + colored iris + pupil + studio catchlight + upper lash) */
  function realisticEye(p, n, R, HB, irisCol, lashCol, blink){
    if (dot(rotV(n), [1, 1, 1]) / Math.sqrt(3) < 0.15) return '';
    const g3 = v => v.toFixed(2);
    const q = P(...p);
    const uPt = P(...add3(p, HB.up));
    const ul = Math.hypot(uPt[0] - q[0], uPt[1] - q[1]) || 1;
    const U = [(uPt[0] - q[0]) / ul, (uPt[1] - q[1]) / ul];
    const S = [-U[1], U[0]];
    const rx = R * 1.38;
    const ry = R * 1.12 * Math.max(0.05, 1 - blink);

    if (blink >= 0.82){
      // Gentle curved closed eyelash lid
      const a0 = [q[0] - S[0]*rx, q[1] - S[1]*rx];
      const a1 = [q[0] + S[0]*rx, q[1] + S[1]*rx];
      const cm = [q[0] - U[0]*R*0.42, q[1] - U[1]*R*0.42];
      return `<path d="M${g3(a0[0])} ${g3(a0[1])}Q${g3(cm[0])} ${g3(cm[1])} ${g3(a1[0])} ${g3(a1[1])}" fill="none" stroke="${lashCol}" stroke-width="${(R * 0.48).toFixed(2)}" stroke-linecap="round"/>`;
    }

    const ellPts = (cx, cy, a, b, cnt = 14) => {
      const pts = [];
      for (let i = 0; i < cnt; i++){
        const th = (i / cnt) * 2 * Math.PI;
        pts.push(`${g3(cx + S[0]*a*Math.cos(th) + U[0]*b*Math.sin(th))} ${g3(cy + S[1]*a*Math.cos(th) + U[1]*b*Math.sin(th))}`);
      }
      return `M${pts.join('L')}Z`;
    };

    // 1. Soft almond sclera (warm ivory, never harsh pure white)
    let out = `<path d="${ellPts(q[0], q[1], rx, ry, 16)}" fill="#f8f5ef" stroke="${lashCol}" stroke-opacity="0.28" stroke-width="${(R * 0.16).toFixed(2)}"/>`;
    // 2. Rich colored iris (slightly clipped vertically on blink)
    const ir = Math.min(ry * 0.92, R * 0.88);
    const ix = q[0] + U[0] * R * 0.04, iy = q[1] + U[1] * R * 0.04;
    out += `<path d="${ellPts(ix, iy, R * 0.86, ir, 14)}" fill="${irisCol}"/>`;
    // 3. Crisp dark pupil
    const pr = Math.min(ry * 0.56, R * 0.50);
    out += `<path d="${ellPts(ix, iy, R * 0.48, pr, 12)}" fill="#161418"/>`;
    // 4. Primary upper-left studio catchlight + tiny lower-right bounce catchlight
    if (blink < 0.55){
      const c1x = ix - S[0] * R * 0.30 + U[0] * R * 0.28;
      const c1y = iy - S[1] * R * 0.30 + U[1] * R * 0.28;
      out += `<circle cx="${g3(c1x)}" cy="${g3(c1y)}" r="${(R * 0.24).toFixed(2)}" fill="#ffffff" fill-opacity="0.94"/>`;
      const c2x = ix + S[0] * R * 0.24 - U[0] * R * 0.24;
      const c2y = iy + S[1] * R * 0.24 - U[1] * R * 0.24;
      out += `<circle cx="${g3(c2x)}" cy="${g3(c2y)}" r="${(R * 0.10).toFixed(2)}" fill="#ffffff" fill-opacity="0.55"/>`;
    }
    // 5. Curved upper eyelid / lash arc
    const l0 = [q[0] - S[0]*rx*1.04 + U[0]*ry*0.05, q[1] - S[1]*rx*1.04 + U[1]*ry*0.05];
    const l1 = [q[0] + S[0]*rx*1.04 + U[0]*ry*0.05, q[1] + S[1]*rx*1.04 + U[1]*ry*0.05];
    const lc = [q[0] + U[0]*ry*1.48, q[1] + U[1]*ry*1.48];
    out += `<path d="M${g3(l0[0])} ${g3(l0[1])}Q${g3(lc[0])} ${g3(lc[1])} ${g3(l1[0])} ${g3(l1[1])}" fill="none" stroke="${lashCol}" stroke-width="${(R * 0.42).toFixed(2)}" stroke-linecap="round"/>`;
    return out;
  }

  /* Realistic sculpted human face: lifelike eyes + 3D nose + warm cheek SSS + arched brows (brow_mood compliant) + sculpted lips */
  function realisticFace(hc, HB, r, o, look, skinM){
    const dInk = '#271e1a';
    const { mood = 'happy', talk = 0, t = 0, eyeK = 1, brows = true, mouthAt = -.32, browCol = dInk, moodW = null } = o;
    const byMood = (tab, dflt) => moodW ? Object.entries(moodW).reduce((a, [m, w]) => a + w * (m in tab ? tab[m] : dflt), 0) : (mood in tab ? tab[mood] : dflt);
    const skinHex = (skinM && skinM.l) || '#e8b896';
    const irisCol = irisColorFor(look);
    const lipCol = mixHex(skinHex, '#9d4245', 0.40);
    const blushCol = mixHex(skinHex, '#d96b64', 0.36);

    let s = '';
    // 1. Subtle warm SSS cheekbone blush (harmonized with character's own Monk skin hue)
    for (const sg of [1, -1]){
      const cn = norm(add3(mul3(HB.fw, .86), mul3(HB.sd, .50*sg), mul3(HB.up, -.14)));
      if (facesViewer(cn, 0.25)){
        const cp = P(...add3(hc, mul3(cn, r * 0.99)));
        s += `<circle cx="${cp[0].toFixed(1)}" cy="${cp[1].toFixed(1)}" r="${(r * 0.20).toFixed(2)}" fill="${blushCol}" fill-opacity="${look.age === 'child' ? '0.26' : '0.13'}"/>`;
      }
    }

    // 2. Sculpted 3D nose (bridge + soft rounded tip + warm subtle under-tip shading)
    const noseN = norm(add3(mul3(HB.fw, 1.0), mul3(HB.up, -.06)));
    if (facesViewer(noseN, 0.05)){
      const noseBridge = add3(hc, mul3(HB.fw, r * 0.97), mul3(HB.up, r * 0.10));
      const noseTip = add3(hc, mul3(HB.fw, r * 1.14), mul3(HB.up, -r * 0.07));
      const noseBase = add3(hc, mul3(HB.fw, r * 0.99), mul3(HB.up, -r * 0.14));
      s += taperedLimb(noseBridge, noseTip, r * 0.11, r * 0.13, r * 0.14, skinM, 0, 10);
      s += blob(noseTip, HB, r * 0.14, r * 0.17, r * 0.13, skinM, 0, 10, 6);
      // Subtle under-nose ambient shadow crescent
      const shP = P(...noseBase);
      s += `<circle cx="${shP[0].toFixed(1)}" cy="${shP[1].toFixed(1)}" r="${(r * 0.11).toFixed(2)}" fill="${mixHex(skinHex, '#5c3128', 0.42)}" fill-opacity="0.22"/>`;
    }

    // 3. Lifelike eyes + brow_mood-compliant sculpted arched eyebrows
    let tapSvg = '';
    for (const sg of [1, -1]){
      const n = norm(add3(mul3(HB.fw, .92), mul3(HB.sd, .35*sg), mul3(HB.up, .15)));
      if (!facesViewer(n, EYE_SEEN)) continue;
      const eR = .155 * r * eyeK * byMood({ surprised: 1.12 }, 1);
      s += realisticEye(add3(hc, mul3(n, r * 0.99)), n, eR, HB, irisCol, dInk, o.blink || 0);

      if (brows && facesViewer(n, .38)){
        const c0 = add3(hc, mul3(n, r*.97), mul3(HB.up, r*byMood({ surprised: o.browOut ? .58 : .42, happy: .35 }, .31)));
        const tilt = byMood({ sad: .12, surprised: .03, happy: .035 }, .025);
        const q0 = P(...c0), qu = P(...add3(c0, mul3(HB.up, r))), ul = Math.hypot(qu[0] - q0[0], qu[1] - q0[1]) || 1;
        const U = [(qu[0] - q0[0]) / ul, (qu[1] - q0[1]) / ul], S = [-U[1], U[0]];
        const qo = P(...add3(c0, mul3(HB.sd, .18*r*sg))), qi = P(...add3(c0, mul3(HB.sd, -.13*r*sg)));
        const across = v => (v[0] - q0[0]) * S[0] + (v[1] - q0[1]) * S[1], xo = across(qo), xi = across(qi);
        const at = (x, y) => [q0[0] + S[0]*x + U[0]*y*ul, q0[1] + S[1]*x + U[1]*y*ul];
        const L = Math.abs(xo - xi), lift = tilt / .3 * L / ul / 2, g3 = v => v.toFixed(3);
        const M0 = at((xo + xi) / 2, 0), sgn = Math.sign(xi - xo) || 1;
        const cands = [[S[0]*sgn, S[1]*sgn], [Math.sign(S[0]*sgn) || 1, 0]];
        const rise = e => Math.min(e[0]*U[0] + e[1]*U[1], -e[1]);
        let e = cands[0], best = rise(e);
        for (const c of cands.slice(1)) if (c[0]*S[0]*sgn + c[1]*S[1]*sgn > .5 && rise(c) > best + 1e-9){ e = c; best = rise(c); }
        const nU = [-e[1], e[0]], nn = nU[0]*U[0] + nU[1]*U[1] >= 0 ? nU : [-nU[0], -nU[1]], h = lift * ul;
        const A = [M0[0] - e[0]*L/2 - nn[0]*h, M0[1] - e[1]*L/2 - nn[1]*h], Bp = [M0[0] + e[0]*L/2 + nn[0]*h, M0[1] + e[1]*L/2 + nn[1]*h];
        const arch = byMood({ happy: .22, neutral: .12, surprised: .22 }, 0) * L, Cq = [M0[0] + nn[0]*2*arch, M0[1] + nn[1]*2*arch];
        const bp = arch > .01
          ? `<path d="M${g3(A[0])} ${g3(A[1])}Q${g3(Cq[0])} ${g3(Cq[1])} ${g3(Bp[0])} ${g3(Bp[1])}" fill="none" stroke="${browCol}" style="stroke-width:${(.095*r).toFixed(3)}px" stroke-linecap="round"/>`
          : `<path d="M${g3(A[0])} ${g3(A[1])}L${g3(Bp[0])} ${g3(Bp[1])}" fill="none" stroke="${browCol}" style="stroke-width:${(.095*r).toFixed(3)}px" stroke-linecap="round"/>`;
        tapSvg += bp;
        if (o.browOut && byMood({ surprised: 1 }, 0) > .02) o.browOut.push(bp.replace(`stroke="${browCol}"`, `stroke="${o.browOver || dInk}"`));
        else s += bp;
      }
    }

    // 4. Sculpted expressive lips (warm skin-derived lip shade + subtle teeth glint when talking/smiling)
    const mn = norm(add3(HB.fw, mul3(HB.up, mouthAt * .9))), mc = add3(hc, mul3(mn, r * .99));
    if (facesViewer(mn, .15)){
      const talkOpen = talk * (.3 + .7*Math.abs(Math.sin(t*9.3)) * (.6 + .4*Math.abs(Math.sin(t*3.1)))), sur = byMood({ surprised: 1 }, 0);
      const open = moodW ? talkOpen * (1 - sur) + .55 * sur : mood === 'surprised' ? .55 : talkOpen;
      const M = (x, y) => add3(mc, mul3(HB.sd, x*r), mul3(HB.up, y*r));
      if (open > .06){
        const w = byMood({ surprised: .13 }, .21), hgt = .045 + open*.155, lift = byMood({ happy: .08, sad: -.03 }, 0);
        const pts = Array.from({ length: 12 }, (_, i) => { const a = i/12*2*Math.PI; return M(w*Math.cos(a), hgt*Math.sin(a) + lift*Math.cos(a)*Math.cos(a)); });
        const mouthSvg = `<path d="${pd(pts)}" fill="#6c292d" stroke="${lipCol}" stroke-width="${(.055*r).toFixed(2)}" stroke-linejoin="round"/>`;
        s += mouthSvg;
        tapSvg += mouthSvg;
        // Subtle natural upper teeth glint inside open happy/talking mouth
        if (open > 0.14 && byMood({ sad: 1 }, 0) < 0.4){
          const tPts = [M(-w*0.65, hgt*0.65 + lift*0.4), M(0, hgt*0.72), M(w*0.65, hgt*0.65 + lift*0.4), M(w*0.52, hgt*0.22 + lift*0.2), M(-w*0.52, hgt*0.22 + lift*0.2)];
          s += `<path d="${pd(tPts)}" fill="#f8f4ec" fill-opacity="0.88"/>`;
        }
      } else {
        const bend = byMood({ happy: -.10, sad: .08 }, 0);
        const mPts = [M(-.22, -bend*.2), M(0, bend), M(.22, -bend*.2)].map(p => add3(p, mul3(mn, .02*r)));
        // Soft fuller lower-lip shadow cushion + clean warm smile line
        const lowerLip = P(...M(0, bend - 0.065));
        s += `<circle cx="${lowerLip[0].toFixed(1)}" cy="${lowerLip[1].toFixed(1)}" r="${(r * 0.095).toFixed(2)}" fill="${lipCol}" fill-opacity="0.34"/>`;
        const mouthLine = PM.draw.line(mPts, .62, lipCol, { kind: 'mouth' });
        s += mouthLine;
        tapSvg += mouthLine;
      }
    }

    if (typeof window !== 'undefined' && window.__FACE_TAP) window.__FACE_TAP(hc, HB, r, o, tapSvg);
    return (typeof window !== 'undefined' && window.__IDBUF) ? `<g class="pmface">${s}</g>` : s;
  }

  function draw(pose, look, ctx){
    const parts = partsOf(look); pose = gripped(pose, parts);
    const G = groundOf(pose, ctx), Q = proportions(look), K = Q.K, J = biped(pose, Q, G), { fw, sd } = J.B, t = pose.t || 0;
    const skin = mat(look.skin), hairM = mat(look.hair.color), topM = mat(look.top.color), botM = mat(look.bottom.color), shoe = mat(look.shoes);
    const S = sockets(J, Q), body = { K, torso: Q.torso, torsoR: Q.torsoR1, width: Q.w, hipW: Q.hipW, headR: Q.headR };
    const drawn = PM.parts.render(parts, S, look, { pose, t, body, kind: 'human' }), layer = n => drawn[n] || { svg: '', items: [] };
    const top = look.top.style, bot = look.bottom.style, long = top !== 'tshirt' && top !== 'dress';
    const skirtLen = top === 'dress' ? Q.thigh*1.05 : bot === 'skirt' ? Q.thigh*.95 : top === 'coat' ? Q.thigh*.75 : 0;
    const skirtM = top === 'dress' || top === 'coat' ? topM : botM;
    const items = [], L = Q.limb;
    const legM = (top === 'dress' || bot === 'skirt') ? skin : botM;
    const shinM = (bot === 'shorts' || top === 'dress' || bot === 'skirt') ? skin : botM;

    // 1. Sculpted anatomical legs + shoes
    const legParts = [];
    for (const g of J.legs){
      const tM = bot === 'shorts' && !skirtLen ? botM : legM;
      let thighSvg = taperedLimb(g.hj, g.knee, 1.68*L, 1.52*L, 1.28*L, tM, 0.25, 18, false, false);
      if (bot === 'shorts' && !skirtLen){
        thighSvg += taperedLimb(lerp3(g.hj, g.knee, 0.55), g.knee, 1.34*L, 1.28*L, 1.22*L, skin, 0.25, 16, false, false);
      }
      // Subtle sculpted knee transition + contoured calf tapering to slim ankle (zero harsh joint seam)
      const kneeM = shinM;
      const shinSvg = ball(g.knee, 1.20*L, kneeM, 0)
        + taperedLimb(g.knee, g.ank, 1.22*L, 1.30*L, 0.86*L, shinM, 0.28, 18, false, true);
      const shoeSvg = sculptedShoe(g.ank, g.toe, J.B, K, L, shoe);
      legParts.push({ g, thighSvg, shinSvg, shoeSvg });
    }

    if (skirtLen){
      const waist = add3(J.hip, mul3(J.spine, 1.7*K));
      const hemC = add3(J.hip, [0, 0, -skirtLen + 1.6*K]);
      const sitFlare = J.sit * Q.thigh * .5;
      const hem = add3(hemC, mul3(fw, sitFlare));
      const hemR = Q.torsoR0 * (top === 'coat' ? 1.18 : 1.48) + J.sit * 1.4 * K;
      const thighs = legParts.map(p => ({ at: mid3(p.g.hj, p.g.knee), svg: p.thighSvg }));
      // Smooth 5-ring flared cloth skirt/dress/coat drape
      const skAxis = norm(sub(waist, hem)), skB = { fw: norm(sub(fw, mul3(skAxis, dot(fw, skAxis)))), sd, up: skAxis };
      const skLen = Math.hypot(...sub(waist, hem));
      const skirtSvg = loftProfile(hem, skB, [
        [0,             hemR * 0.94, hemR * 1.04],
        [skLen * 0.25,  lerp(hemR, Q.torsoR0, 0.26) * 0.92, lerp(hemR, Q.torsoR0, 0.26) * 1.02],
        [skLen * 0.52,  lerp(hemR, Q.torsoR0, 0.54) * 0.90, lerp(hemR, Q.torsoR0, 0.54) * 1.00],
        [skLen * 0.78,  lerp(hemR, Q.torsoR0, 0.82) * 0.89, lerp(hemR, Q.torsoR0, 0.82) * 1.00],
        [skLen,         Q.torsoR0 * 0.88, Q.torsoR0 * 1.02],
      ], skirtM, 0.45, 26, false, false);
      items.push({ at: add3(J.hip, [0, 0, -2*K]), svg: byDepth(thighs) + skirtSvg });
    } else {
      for (const p of legParts) items.push({ at: add3(mid3(p.g.hj, p.g.knee), mul3(fw, .4*K)), svg: p.thighSvg });
      // Smooth tailored pelvis/waist block (zero harsh horizontal waist cap)
      const pelSvg = loftProfile(J.hip, J.Bt, [
        [-1.3*K, Q.torsoR0 * 0.80, Q.torsoR0 * 0.98],
        [-0.3*K, Q.torsoR0 * 0.88, Q.torsoR0 * 1.04],
        [ 0.9*K, Q.torsoR0 * 0.86, Q.torsoR0 * 1.01],
        [ 2.0*K, Q.torsoR0 * 0.83, Q.torsoR0 * 0.96],
      ], botM, 0.25, 26, false, true);
      items.push({ at: J.hip, svg: pelSvg });
    }
    for (const p of legParts){
      items.push({ at: mid3(p.g.knee, p.g.ank), svg: p.shinSvg });
      items.push({ at: add3(mid3(p.g.ank, p.g.toe), [0, 0, -.5]), svg: p.shoeSvg });
    }

    // 2. Sculpted organic torso (10 smooth rings: hem -> tailored waist -> ribcage -> sloped trapezius -> neck)
    const Bt = J.Bt, tH = Q.torso;
    let torso = loftProfile(J.hip, Bt, [
      [1.0*K,        Q.torsoR0 * 0.86, Q.torsoR0 * 1.00, 0.02*K],
      [tH * 0.20,    Q.torsoR0 * 0.83, Q.torsoR0 * 0.96, 0.04*K],
      [tH * 0.34,    Q.torsoR0 * 0.82, Q.torsoR0 * 0.95, 0.06*K],
      [tH * 0.48,    lerp(Q.torsoR0, Q.torsoR1, 0.45) * 0.84, lerp(Q.torsoR0, Q.torsoR1, 0.45) * 1.01, 0.11*K],
      [tH * 0.62,    Q.torsoR1 * 0.86, Q.torsoR1 * 1.06, 0.14*K],
      [tH * 0.74,    Q.torsoR1 * 0.85, Q.shW * 1.04,     0.10*K],
      [tH * 0.83,    Q.torsoR1 * 0.78, Q.shW * 0.98,     0.05*K],
      [tH * 0.90,    Q.torsoR1 * 0.66, Q.shW * 0.80,     0.00],
      [tH * 0.96,    Q.torsoR1 * 0.48, Q.shW * 0.56,    -0.02*K],
      [tH * 1.02,    1.42 * K,         1.68 * K,        -0.04*K],
    ], topM, 0.42, 26, true, false);

    // Clothing tailoring details on the front of the torso
    const frontN = Bt.fw, onFront = (a, r) => add3(J.hip, mul3(J.spine, a), mul3(frontN, r));
    const fr = k => lerp(Q.torsoR0 * 0.84, Q.torsoR1 * 0.86, k) + 0.08 * K;
    if (facesViewer(frontN, -0.05)){
      if (top === 'jacket' || top === 'coat'){
        const trim = mixHex((topM && topM.l) || '#556', '#1c1816', 0.45);
        torso += line([onFront(2.0*K, fr(.05)), onFront(tH - .6*K, fr(.95))], 0.8, trim);
        for (const sg of [1, -1]){
          torso += line([onFront(tH - .3*K, fr(.95)), add3(onFront(tH - 3.0*K, fr(.74)), mul3(sd, 1.35*K*sg))], 0.75, trim);
        }
        if (top === 'coat') for (const a of [.35, .55, .75]) torso += dotOn(add3(onFront(tH*a, fr(a)), mul3(sd, .95*K)), frontN, .30*K, trim);
      }
      if (top === 'shirt'){
        const colShade = '#f7f4ec', btnCol = mixHex((topM && topM.l) || '#ddd', '#222', 0.68);
        for (const sg of [1, -1]){
          torso += shape([
            onFront(tH + .15*K, fr(.85)),
            add3(onFront(tH + .15*K, fr(.85)), mul3(sd, 1.55*K*sg)),
            add3(onFront(tH - 1.5*K, fr(.86)), mul3(sd, .32*K*sg)),
          ], colShade, 0.4);
        }
        for (const a of [.38, .58, .78]) torso += dotOn(onFront(tH*a, fr(a)), frontN, .22*K, btnCol);
      }
      if (top === 'hoodie'){
        const pktM = mat(mixHex((topM && topM.l) || '#667', '#1a1a1a', 0.12));
        const p = [
          add3(onFront(2.5*K, fr(.1)), mul3(sd, 2.1*K)),
          add3(onFront(2.5*K, fr(.1)), mul3(sd, -2.1*K)),
          add3(onFront(5.0*K, fr(.4)), mul3(sd, -1.45*K)),
          add3(onFront(5.0*K, fr(.4)), mul3(sd, 1.45*K)),
        ];
        torso += shape(p, PM.draw.toneI(frontN, pktM), 0.45);
        for (const sg of [1, -1]) torso += line([add3(onFront(tH - .4*K, fr(.92)), mul3(sd, .6*K*sg)), add3(onFront(tH - 3.0*K, fr(.78)), mul3(sd, .6*K*sg))], 0.55, '#edeae2');
      }
      if (top === 'dress'){
        const sash = mixHex((topM && topM.l) || '#d88', '#2a1818', 0.32);
        torso += line([add3(onFront(1.8*K, fr(.04)), mul3(sd, -Q.torsoR0 * 0.92)), add3(onFront(1.8*K, fr(.04)), mul3(sd, Q.torsoR0 * 0.92))], 0.85, sash);
      }
    }
    items.push({ at: add3(J.hip, mul3(J.spine, tH * .55)), svg: torso });

    // Back accessories & hoodie hood
    const back = (a, k) => add3(J.hip, mul3(J.spine, a), mul3(Bt.fw, -k));
    if (top === 'hoodie') items.push({ at: back(tH, Q.torsoR1 + 1.8*K), svg: blob(add3(J.neck, mul3(Bt.fw, -2.0*K), mul3(J.spine, .25*K)), Bt, 1.8*K, 2.7*K*Q.w, 1.6*K, topM, 0.65) });
    items.push(...layer('back').items);

    // 3. Smooth anatomical arms (flush sloped deltoid -> tapered bicep -> elbow -> tapered forearm -> sculpted hand)
    let handR = null;
    for (const a of J.arms){
      // Seat shoulder flush inside the sloped trapezius with ZERO protruding shoulder-pad cap
      const shIn = add3(a.sh, mul3(sd, -0.58 * K * a.sg), mul3(J.spine, -0.45 * K));
      const deltoid = blob(add3(shIn, mul3(sd, 0.18 * K * a.sg), mul3(J.spine, -0.05 * K)), Bt, 1.10*L, 1.08*L, 1.05*L, topM, 0, 14, 7);
      const sleeve = taperedLimb(shIn, a.el, 1.14*L, 1.08*L, 0.96*L, topM, 0.25, 16, false, false);
      const elbowM = long ? topM : skin;
      const fore = ball(a.el, 0.94*L, elbowM, 0)
        + taperedLimb(a.el, a.hd, 0.96*L, 0.90*L, 0.70*L, elbowM, 0.25, 16, false, true);
      const hand = sculptedHand(a.el, a.hd, J.B, a.sg, K, L, skin, a.point);
      const outward = mul3(sd, .55*K*a.sg);
      items.push({ at: add3(mid3(a.sh, a.el), outward), svg: deltoid + sleeve });
      items.push({ at: add3(mid3(a.el, a.hd), outward), svg: fore + hand });
      if (a.sg < 0) handR = a.hd;
    }
    items.push(...layer('hip').items);

    // Held object
    if (pose.held && handR && ((pose.hold || 0) > .3 || (pose.give || 0) > .3)){
      const at = add3(handR, mul3(fw, .8*K), [0, 0, 1.8*K]);
      const svg = typeof pose.held === 'function' ? pose.held(at, pose.h || 0)
        : ctx.drawHeld ? ctx.drawHeld(pose.held, at, pose.h || 0)
        : obox(at, J.B, 1.2*K, 1.6*K, 1.2*K, PALS.mustard, 1);
      items.push({ at: add3(handR, mul3(fw, 1.2*K)), svg });
    }
    items.push(...layer('hand').items);

    // 4. Sculpted anatomical neck (wider base blending into collarbone, slender mid-neck)
    const neckR = 1.08 * K * (look.age === 'child' ? 1.12 : 1);
    let neckSvg = taperedLimb(add3(J.neck, mul3(J.spine, -0.8*K)), add3(J.neckTop, mul3(J.spine, 0.7*K)), neckR * 1.18, neckR * 0.96, neckR * 1.02, skin, 0.45, 14);
    neckSvg += layer('neck').svg;
    items.push(...layer('neck').items);
    items.push({ at: add3(J.neck, mul3(J.spine, .2*K)), svg: neckSvg });

    // 5. Sculpted 3D Head + 3D Ears + Lifelike Face + All Hair / Beards / Glasses / Hats
    const r = Q.headR, hc = J.hc, HB = J.HB, faceOn = dot(rotV(HB.fw), [1, 1, 1]) > 0;
    const hb = layer('hairback');
    if (hb.svg) items.push({ at: add3(hc, mul3(J.B.fw, -1.6*r), [0, 0, -1.2*r]), svg: hb.svg });
    items.push(...hb.items);

    // Sculpted cranium (smooth high-res oval) + subtle contoured lower jawline/chin
    const headBase = blob(hc, HB, r * 0.97, r * 0.94, r * 1.03, skin, 0.65, 22, 11)
      + blob(add3(hc, mul3(HB.fw, r * 0.14), mul3(HB.up, -r * 0.56)), HB, r * 0.66, r * 0.60, r * 0.52, skin, 0.25, 16, 7);

    // Sculpted 3D ears (sorted by depth against the head so far ear stays cleanly behind the face!)
    const earInnerM = mat(mixHex((skin && skin.l) || '#e8b896', '#b85c52', 0.28));
    const headPieces = [{ at: hc, svg: headBase }];
    for (const sg of [1, -1]){
      const earC = add3(hc, mul3(HB.sd, r * 0.91 * sg), mul3(HB.fw, -r * 0.06), mul3(HB.up, -r * 0.04));
      let eSvg = blob(earC, HB, r * 0.22, r * 0.14, r * 0.30, skin, 0.35, 12, 6);
      const earN = norm(add3(mul3(HB.sd, 0.75 * sg), mul3(HB.fw, 0.65)));
      if (facesViewer(earN, 0.18)){
        const inC = add3(earC, mul3(HB.fw, r * 0.05), mul3(HB.sd, r * 0.06 * sg));
        eSvg += blob(inC, HB, r * 0.11, r * 0.07, r * 0.16, earInnerM, 0, 10, 5);
      }
      headPieces.push({ at: add3(earC, mul3(HB.sd, r * 0.15 * sg)), svg: eSvg });
    }
    const headSvg = byDepth(headPieces);

    const mood = pose.mood || look.mood || 'happy';
    const browOut = [];
    let faceSvg = realisticFace(hc, HB, r, {
      mood, talk: clamp(pose.talk || 0), t,
      eyeK: look.age === 'child' ? 1.18 : 1,
      browCol: (typeof window !== 'undefined' && window.__BROWCOL) || hairM.d,
      browOver: typeof window !== 'undefined' && window.__BROWCOL,
      blink: pose.blink, moodW: pose.moodW, browOut,
    }, look, skin);
    faceSvg += layer('face').svg;
    const beardSvg = layer('beard').svg, hairFront = layer('hair').svg, crownHair = layer('crown').svg, wear = layer('wear').svg;
    const headAll = faceOn
      ? (crownHair + headSvg + beardSvg + faceSvg + hairFront + browOut.join('') + wear)
      : (headSvg + beardSvg + faceSvg + hairFront + crownHair + browOut.join('') + wear);
    for (const n of ['crown', 'beard', 'face', 'hair', 'wear']) items.push(...layer(n).items);
    items.push({ at: hc, svg: headAll });

    const H = J.hc[2] + r * 1.3 - G;
    const R = Math.max(5 * K, Q.upper + Q.fore);
    const x = pose.x || 0, y = pose.y || 0;
    return {
      box: [[x - R, y - R, G], [x + R, y + R, G + H + (J.jump || 0)]],
      svg: byDepth(items),
      shadowPts: [
        ...J.legs.flatMap(g => [g.ank, g.toe, g.knee]),
        J.hip, J.neck, ...J.arms.map(a => a.hd),
        add3(hc, [0, 0, r * 1.1]), add3(hc, mul3(sd, r)), add3(hc, mul3(sd, -r)),
      ],
    };
  }

  PM.styleKind('realistic', 'human', draw);
})();
