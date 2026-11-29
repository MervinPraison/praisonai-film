/* Realistic 3D sculpted studio robot renderer (styles/realistic/kinds/robot.js)
   Scoped strictly to the 'realistic' Style Pack (and any style that `extends: realistic`) via PM.styleKind().
   Never mutates core src/kinds/robot.js — all other styles remain 100% byte-identical.

   Industrial / Pixar-style studio robot upgrades:
   - Sculpted rounded brushed-metal torso chassis with recessed chest status panel, anodized bevel trim & glowing LEDs
   - Articulated cylindrical hydraulic limbs with dark anodized servo joint rings & rounded shoulder pauldrons
   - Sculpted metallic claw/gripper hands + articulated armored boots
   - Recessed glossy OLED glass visor face with diagonal glass specular reflection & softly glowing LED eyes/equalizer
   - Depth-sorted 3D headphone ear pods & illuminated translucent antenna beacon */
(function(){
  const { mat, pt, blob, obox, dotOn, facesViewer, biped, groundOf } = CAST;

  function proportions(look){
    const K = look.height || 1, W = look.build === 'broad' ? 1.2 : look.build === 'slim' ? .85 : 1;
    const thigh = 6.8*K, shin = 6.8*K;
    return {
      K, w: W, thigh, shin, ankleH: 1.3*K, foot: 3.2*K, hipW: 2.0*K*W, torso: 10.4*K, chestR: 3.2*K*W, shW: 4.9*K*W,
      upper: 5.9*K, fore: 5.6*K, neckL: 1.4*K, headR: 3.0*K, stoop: 0, swing: .8, stride: (thigh + shin)*1.45, runStride: (thigh + shin)*2.2,
    };
  }

  /* Glossy recessed OLED glass face visor with soft LED glow & diagonal glass specular sheen */
  function visor(hc, HB, r, look, pose, t){
    if (!facesViewer(HB.fw, 0)) return '';
    const F = (a, b) => add3(hc, mul3(HB.fw, r * .94), mul3(HB.sd, a * r), mul3(HB.up, b * r));
    // Recessed anodized bezel + deep obsidian OLED glass
    let s = PM.draw.shape([F(.82, .66), F(-.82, .66), F(-.82, -.66), F(.82, -.66)], '#2a3242', 0.45);
    s += PM.draw.shape([F(.76, .60), F(-.76, .60), F(-.76, -.60), F(.76, -.60)], '#131924', 0.25);
    // Subtle diagonal glass specular reflection across upper-left visor corner
    s += `<path d="${pd([F(.70, .54), F(.20, .54), F(.70, .14)])}" fill="#ffffff" fill-opacity="0.09"/>`;

    const glow = mat(look.eyes).l, mood = (pose.moodW && pose.mood) || look.mood || 'happy';
    for (const sg of [1, -1]){
      const c = [.38 * sg, .15];
      if (mood === 'happy'){
        const dPath = pd([F(c[0] - .17, c[1] - .05), F(c[0], c[1] + .14), F(c[0] + .17, c[1] - .05)], false);
        s += `<path d="${dPath}" fill="none" stroke="${glow}" stroke-opacity="0.32" style="stroke-width:${(.22 * r).toFixed(2)}px" stroke-linecap="round" stroke-linejoin="round"/>`;
        s += `<path d="${dPath}" fill="none" stroke="${glow}" style="stroke-width:${(.10 * r).toFixed(2)}px" stroke-linecap="round" stroke-linejoin="round"/>`;
      } else if (mood === 'sad'){
        const dPath = pd([F(c[0] - .17, c[1] + .08), F(c[0], c[1] - .06), F(c[0] + .17, c[1] + .08)], false);
        s += `<path d="${dPath}" fill="none" stroke="${glow}" style="stroke-width:${(.10 * r).toFixed(2)}px" stroke-linecap="round"/>`;
      } else {
        const k = mood === 'surprised' ? .17 : .125;
        const ep = [F(c[0] - k, c[1] - k), F(c[0] + k, c[1] - k), F(c[0] + k, c[1] + k), F(c[0] - k, c[1] + k)];
        s += `<path d="${pd(ep)}" fill="${glow}" stroke="${glow}" stroke-opacity="0.35" stroke-width="${(.14 * r).toFixed(2)}"/>`;
      }
    }
    const talk = clamp(pose.talk || 0);
    for (let i = 0; i < 5; i++){
      const a = -.32 + i * .16, hgt = .04 + talk * .14 * Math.abs(Math.sin(t * 11 + i * 1.3));
      s += PM.draw.shape([F(a - .05, -.33 - hgt), F(a + .05, -.33 - hgt), F(a + .05, -.33 + hgt), F(a - .05, -.33 + hgt)], glow, 0);
    }
    return s;
  }

  function draw(pose, look, ctx){
    const G = groundOf(pose, ctx), Q = proportions(look), K = Q.K, J = biped(pose, Q, G), t = pose.t || 0, { fw, sd } = J.B;
    const body = mat(look.color), trim = mat(look.trim), dark = DARK, items = [];

    // 1. Cylindrical servo legs + dark anodized joint collars + sculpted armored boots
    for (const g of J.legs){
      const thigh = PM.draw.rod(g.hj, g.knee, 1.24 * K, trim, toneI, 0.45, 1.06 * K, 16)
        + PM.draw.ball(g.knee, 1.18 * K, dark, 0.35);
      const shin = PM.draw.rod(g.knee, g.ank, 1.22 * K, body, toneI, 0.45, 1.34 * K, 16);
      const fc = mid3(g.ank, g.toe), fd = norm(sub(g.toe, g.ank)), fB = { fw: fd, sd, up: cross(fd, sd) };
      const boot = obox(add3(fc, mul3(fB.up, -.25 * K)), fB, Q.foot * .60, 1.32 * K, .68 * K, dark, 0.45)
        + blob(add3(g.toe, mul3(fd, -.2 * K), [0, 0, -.05 * K]), fB, 1.05 * K, 1.26 * K, 0.65 * K, dark, 0.3, 12, 6);
      items.push({ at: add3(mid3(g.hj, g.knee), mul3(fw, .4 * K)), svg: thigh });
      items.push({ at: mid3(g.knee, g.ank), svg: shin });
      items.push({ at: add3(fc, [0, 0, -.5]), svg: boot });
    }

    // 2. Articulated hip chassis + beveled brushed-metal chest with recessed telemetry panel
    const Bt = J.Bt;
    items.push({ at: J.hip, svg: obox(add3(J.hip, mul3(J.spine, .6 * K)), Bt, 1.9 * K * Q.w, 2.9 * K * Q.w, 1.35 * K, dark, 0.5) });
    const torsoC = add3(J.hip, mul3(J.spine, Q.torso * .58));
    let torso = obox(torsoC, Bt, 2.65 * K * Q.w, 3.95 * K * Q.w, Q.torso * .38, body, 0.65)
      // Subtle rounded collar plate on top of torso
      + blob(add3(J.neck, mul3(J.spine, -0.5 * K)), Bt, 2.0 * K * Q.w, 2.9 * K * Q.w, 0.75 * K, trim, 0.35, 16, 6);
    if (facesViewer(Bt.fw, 0)){
      const T = (a, b) => add3(J.hip, mul3(J.spine, Q.torso * .58 + b * K), mul3(Bt.fw, 2.70 * K * Q.w), mul3(sd, a * K));
      torso += PM.draw.shape([T(1.9, 2.5), T(-1.9, 2.5), T(-1.9, -1.5), T(1.9, -1.5)], '#283244', 0.35);
      torso += PM.draw.shape([T(1.75, 2.35), T(-1.75, 2.35), T(-1.75, -1.35), T(1.75, -1.35)], PM.draw.toneI(Bt.fw, trim), 0.25);
      const on = Math.sin(t * 3) > 0;
      torso += dotOn(T(-.9, 1.4), Bt.fw, .44 * K, on ? '#ff7456' : '#7a3a2a')
        + dotOn(T(0, 1.4), Bt.fw, .44 * K, '#7ee8b4')
        + dotOn(T(.9, 1.4), Bt.fw, .44 * K, on ? '#7a6a2a' : '#ffd052');
      torso += PM.draw.line([T(1.2, 0), T(-1.2, 0)], .6, '#2a3345') + PM.draw.line([T(1.2, -.7), T(-1.2, -.7)], .6, '#2a3345');
    }
    items.push({ at: add3(J.hip, mul3(J.spine, Q.torso * .55)), svg: torso });

    // 3. Cylindrical servo arms + rounded pauldrons + dark anodized joints + sculpted gripper hands
    let handR = null;
    for (const a of J.arms){
      const out = mul3(sd, .6 * K * a.sg);
      const upper = PM.draw.ball(a.sh, 1.55 * K, trim, 0.45)
        + PM.draw.rod(a.sh, a.el, 1.05 * K, body, toneI, 0.45, 0.96 * K, 16)
        + PM.draw.ball(a.el, 1.02 * K, dark, 0.35);
      const dArm = norm(sub(a.hd, a.el));
      let lower = PM.draw.rod(a.el, a.hd, 0.96 * K, trim, toneI, 0.45, 0.86 * K, 16)
        + PM.draw.ball(a.hd, 1.05 * K, dark, 0.4);
      if (a.point){
        lower += PM.draw.rod(a.hd, add3(a.hd, mul3(dArm, 2.2 * K)), .34 * K, dark, toneI, 0.35, .24 * K, 10);
      } else {
        // Subtle twin metallic gripper fingers
        for (const fs of [-1, 1]){
          const p0 = add3(a.hd, mul3(sd, 0.42 * K * fs), mul3(dArm, 0.4 * K));
          const p1 = add3(a.hd, mul3(sd, 0.32 * K * fs), mul3(dArm, 1.35 * K));
          lower += PM.draw.rod(p0, p1, 0.24 * K, dark, toneI, 0.25, 0.18 * K, 8);
        }
      }
      items.push({ at: add3(mid3(a.sh, a.el), out), svg: upper });
      items.push({ at: add3(mid3(a.el, a.hd), out), svg: lower });
      if (a.sg < 0) handR = a.hd;
    }

    if (pose.held && handR && ((pose.hold || 0) > .3 || (pose.give || 0) > .3)){
      const at = add3(handR, mul3(fw, .8 * K), [0, 0, 1.8 * K]);
      items.push({ at: add3(handR, mul3(fw, 1.2 * K)), svg: typeof pose.held === 'function' ? pose.held(at, pose.h || 0) : ctx.drawHeld ? ctx.drawHeld(pose.held, at, pose.h || 0) : obox(at, J.B, 1.2 * K, 1.6 * K, 1.2 * K, PALS.mustard, 1) });
    }

    // 4. Ribbed servo neck
    items.push({ at: J.neck, svg: PM.draw.rod(J.neck, add3(J.neckTop, mul3(J.spine, .4 * K)), .95 * K, dark, toneI, 0.4, .85 * K, 14) });

    // 5. Brushed-metal head + glossy OLED visor + depth-sorted 3D headphone ear pods + glowing antenna
    const r = Q.headR, hc = J.hc, HB = J.HB;
    const headItems = [
      { at: hc, svg: obox(hc, HB, r * .92, r * 1.05, r * .85, body, 0.65) + visor(hc, HB, r, look, pose, t) },
    ];
    for (const sg of [1, -1]){
      const ear = add3(hc, mul3(HB.sd, r * 1.05 * sg));
      const earCap = add3(hc, mul3(HB.sd, r * 1.14 * sg));
      headItems.push({ at: ear, svg: blob(ear, HB, .38 * r, .24 * r, .38 * r, dark, 0.35, 14, 7) + blob(earCap, HB, .28 * r, .18 * r, .28 * r, trim, 0.35, 14, 7) });
    }
    if (look.antenna){
      const a0 = add3(hc, mul3(HB.up, r * .85)), a1 = add3(a0, mul3(HB.up, 2.4 * K), mul3(HB.fw, -.3 * K));
      const lit = Math.sin(t * 4) > 0;
      const bulbM = lit ? mat(look.eyes) : mat('#d46c52');
      let ant = PM.draw.rod(a0, a1, .20 * K, dark, toneI, 0.35, .14 * K, 10) + PM.draw.ball(a1, .64 * K, bulbM, 0.35);
      const bp = P(...a1);
      ant += `<circle cx="${bp[0].toFixed(1)}" cy="${bp[1].toFixed(1)}" r="${(1.15 * K).toFixed(2)}" fill="${bulbM.l}" fill-opacity="${lit ? '0.26' : '0.14'}"/>`;
      headItems.push({ at: mid3(a0, a1), svg: ant });
    }
    items.push({ at: hc, svg: byDepth(headItems) });

    const x = pose.x || 0, y = pose.y || 0, R = Q.upper + Q.fore;
    return {
      box: [[x - R, y - R, G], [x + R, y + R, hc[2] + r * 1.8]],
      svg: byDepth(items),
      shadowPts: [
        ...J.legs.flatMap(g => [g.ank, g.toe, g.knee]), J.hip,
        add3(J.neck, mul3(sd, 4 * K)), add3(J.neck, mul3(sd, -4 * K)),
        ...J.arms.map(a => a.hd), add3(hc, [0, 0, r * 1.3]),
      ],
    };
  }

  PM.styleKind('realistic', 'robot', draw);
})();
