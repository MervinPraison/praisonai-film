/* kind 'robot': a boxy humanoid robot on the same skeleton as 'human' (CAST.biped), so it honours the same pose keys:
   walk, run, sit/seatZ, reach/target, hold/held, give/giveTo, wave, point/pointAt, talk (the mouth lights move), nod,
   lookAt, jump. Its face is a screen: two glowing eyes shaped by `mood`, and an antenna light that blinks. */

(function(){
  const { mat, blob, obox, bar, dotOn, facesViewer, rng, pick, biped, groundOf } = CAST;

  function proportions(look){
    const K = look.height || 1, W = look.build === 'broad' ? 1.2 : look.build === 'slim' ? .85 : 1;
    const thigh = 6.8*K, shin = 6.8*K;
    return { K, w: W, thigh, shin, ankleH: 1.3*K, foot: 3.2*K, hipW: 2.0*K*W, torso: 10.4*K, chestR: 3.2*K*W, shW: 4.9*K*W,
      upper: 5.9*K, fore: 5.6*K, neckL: 1.4*K, headR: 3.0*K, stoop: 0, swing: .8, stride: (thigh + shin)*1.45, runStride: (thigh + shin)*2.2 };
  }

  // the face screen: eyes and mouth lights drawn on the head box's front face
  function screen(hc, HB, r, m, look, pose, t){
    if (!facesViewer(HB.fw, 0)) return '';
    const F = (a, b) => add3(hc, mul3(HB.fw, r*.93), mul3(HB.sd, a*r), mul3(HB.up, b*r));
    let s = shape([F(.78, .62), F(-.78, .62), F(-.78, -.62), F(.78, -.62)], '#1d2430', .9);
    const glow = mat(look.eyes).l, mood = (pose.moodW && pose.mood) || look.mood || 'happy';   // life mood: the strongest mood (a screen face switches)
    for (const sg of [1, -1]){ const c = [.38*sg, .15];
      if (mood === 'happy') s += `<path d="${pd([F(c[0] - .17, c[1] - .05), F(c[0], c[1] + .14), F(c[0] + .17, c[1] - .05)], false)}" fill="none" stroke="${glow}" style="stroke-width:${(.1*r).toFixed(3)}px" stroke-linecap="round" stroke-linejoin="round"/>`;
      else if (mood === 'sad') s += `<path d="${pd([F(c[0] - .17, c[1] + .08), F(c[0], c[1] - .06), F(c[0] + .17, c[1] + .08)], false)}" fill="none" stroke="${glow}" style="stroke-width:${(.1*r).toFixed(3)}px" stroke-linecap="round"/>`;
      else { const k = mood === 'surprised' ? .17 : .12; s += shape([F(c[0] - k, c[1] - k), F(c[0] + k, c[1] - k), F(c[0] + k, c[1] + k), F(c[0] - k, c[1] + k)], glow, 0); } }
    const talk = clamp(pose.talk || 0);
    for (let i = 0; i < 5; i++){ const a = -.32 + i*.16, hgt = .04 + talk*.14*Math.abs(Math.sin(t*11 + i*1.3));
      s += shape([F(a - .05, -.33 - hgt), F(a + .05, -.33 - hgt), F(a + .05, -.33 + hgt), F(a - .05, -.33 + hgt)], glow, 0); }
    return s;
  }

  function draw(pose, look, ctx){
    const G = groundOf(pose, ctx), Q = proportions(look), K = Q.K, J = biped(pose, Q, G), t = pose.t || 0, { fw, sd } = J.B;
    const body = mat(look.color), trim = mat(look.trim), dark = DARK, items = [];
    for (const g of J.legs){
      items.push({ at: add3(mid3(g.hj, g.knee), mul3(fw, .4*K)), svg: bar(g.hj, g.knee, 1.15*K, 1.15*K, trim, 1, fw) + ball(g.knee, 1.2*K, dark, .8) });
      items.push({ at: mid3(g.knee, g.ank), svg: bar(g.knee, g.ank, 1.3*K, 1.3*K, body, 1, fw) });
      const fc = mid3(g.ank, g.toe), fd = norm(sub(g.toe, g.ank)), fB = { fw: fd, sd, up: cross(fd, sd) };
      items.push({ at: add3(fc, [0, 0, -.5]), svg: obox(add3(fc, mul3(fB.up, -.25*K)), fB, Q.foot*.62, 1.35*K, .7*K, dark, 1) });
    }
    const Bt = J.Bt;
    items.push({ at: J.hip, svg: obox(add3(J.hip, mul3(J.spine, .6*K)), Bt, 1.9*K*Q.w, 2.9*K*Q.w, 1.4*K, dark, 1.1) });
    let torso = obox(add3(J.hip, mul3(J.spine, Q.torso*.58)), Bt, 2.7*K*Q.w, 4.0*K*Q.w, Q.torso*.38, body, 1.7);
    if (facesViewer(Bt.fw, 0)){ const T = (a, b) => add3(J.hip, mul3(J.spine, Q.torso*.58 + b*K), mul3(Bt.fw, 2.72*K*Q.w), mul3(sd, a*K));
      torso += shape([T(1.8, 2.4), T(-1.8, 2.4), T(-1.8, -1.4), T(1.8, -1.4)], trim.l, .8);
      const on = Math.sin(t*3) > 0;
      torso += dotOn(T(-.9, 1.4), Bt.fw, .45*K, on ? '#ef6a4c' : '#7a3a2a') + dotOn(T(0, 1.4), Bt.fw, .45*K, '#93d3b0') + dotOn(T(.9, 1.4), Bt.fw, .45*K, on ? '#7a6a2a' : '#f4b829');
      torso += line([T(1.2, 0), T(-1.2, 0)], .7) + line([T(1.2, -.7), T(-1.2, -.7)], .7); }
    items.push({ at: add3(J.hip, mul3(J.spine, Q.torso*.55)), svg: torso });
    let handR = null;
    for (const a of J.arms){
      const out = mul3(sd, .6*K*a.sg);
      items.push({ at: add3(mid3(a.sh, a.el), out), svg: ball(a.sh, 1.6*K, trim, 1) + bar(a.sh, a.el, 1*K, 1*K, body, 1, fw) + ball(a.el, 1.05*K, dark, .8) });
      let hand = bar(a.el, a.hd, .95*K, .95*K, trim, 1, fw) + ball(a.hd, 1.15*K, dark, .9);
      if (a.point){ const d = norm(sub(a.hd, a.el)); hand += bar(a.hd, add3(a.hd, mul3(d, 2.2*K)), .35*K, .35*K, dark, .7, fw); }
      items.push({ at: add3(mid3(a.el, a.hd), out), svg: hand });
      if (a.sg < 0) handR = a.hd;
    }
    if (pose.held && handR && ((pose.hold || 0) > .3 || (pose.give || 0) > .3)){
      const at = add3(handR, mul3(fw, .8*K), [0, 0, 1.8*K]);
      items.push({ at: add3(handR, mul3(fw, 1.2*K)), svg: typeof pose.held === 'function' ? pose.held(at, pose.h || 0) : ctx.drawHeld ? ctx.drawHeld(pose.held, at, pose.h || 0) : obox(at, J.B, 1.2*K, 1.6*K, 1.2*K, PALS.mustard, 1) });
    }
    items.push({ at: J.neck, svg: rod(J.neck, add3(J.neckTop, mul3(J.spine, .4*K)), .9*K, dark, toneI, .9) });
    const r = Q.headR, hc = J.hc, HB = J.HB;
    const headItems = [
      { at: hc, svg: obox(hc, HB, r*.92, r*1.05, r*.85, body, 1.5) + screen(hc, HB, r, body, look, pose, t) },
    ];
    for (const sg of [1, -1]){
      const ear = add3(hc, mul3(HB.sd, r*1.05*sg));
      headItems.push({ at: ear, svg: ball(ear, .36*r, trim, .8) });
    }
    if (look.antenna){ const a0 = add3(hc, mul3(HB.up, r*.85)), a1 = add3(a0, mul3(HB.up, 2.4*K), mul3(HB.fw, -.3*K));
      headItems.push({ at: mid3(a0, a1), svg: rod(a0, a1, .2*K, dark, toneI, .7) + ball(a1, .65*K, Math.sin(t*4) > 0 ? mat(look.eyes) : matOf('#c96a4f'), .7) }); }
    items.push({ at: hc, svg: byDepth(headItems) });
    const x = pose.x || 0, y = pose.y || 0, R = Q.upper + Q.fore;
    return { box: [[x - R, y - R, G], [x + R, y + R, hc[2] + r*1.8]], svg: byDepth(items),
      shadowPts: [...J.legs.flatMap(g => [g.ank, g.toe, g.knee]), J.hip, add3(J.neck, mul3(sd, 4*K)), add3(J.neck, mul3(sd, -4*K)), ...J.arms.map(a => a.hd), add3(hc, [0, 0, r*1.3])] };
  }
  function anchors(pose, look, ctx){
    const G = groundOf(pose, ctx), Q = proportions(look), J = biped(pose, Q, G), R = J.arms.find(a => a.sg < 0), Lh = J.arms.find(a => a.sg > 0);
    const feet = mid3(J.legs[0].ank, J.legs[1].ank);
    return { hand_r: R.hd, hand_l: Lh.hd, head: J.hc, eye: add3(J.hc, mul3(J.HB.fw, Q.headR)), mouth: add3(J.hc, mul3(J.HB.fw, Q.headR), [0, 0, -Q.headR*.33]),
      chest: add3(J.neck, mul3(J.spine, -3*Q.K), mul3(J.Bt.fw, Q.chestR)), hip: J.hip, feet: [feet[0], feet[1], G + (pose.jump || 0)], foot_l: J.legs[0].ank, foot_r: J.legs[1].ank, top: add3(J.hc, [0, 0, Q.headR*1.2]) };
  }
  // a seeded look (seed: N) comes from library/pools/robot.yaml (src/kinds/_pool.js)

  PM.define('kind', 'robot', {
    doc: 'a boxy humanoid robot on the human skeleton, with a screen face and an antenna',
    face: true,                                    // judged as a person by the edit (PM.film.HAS_FACE)
    colours: ['color', 'trim', 'eyes'],
    params: { height: 1, build: 'average', color: '#c6ccce', trim: '#76a0e2', eyes: '#93d3f0', antenna: true, mood: 'happy' },
    choices: { build: ['slim', 'average', 'broad'], mood: ['happy', 'neutral', 'sad', 'surprised'] },
    poses: ['walk', 'run', 'sit', 'reach', 'hold', 'give', 'wave', 'point', 'talk', 'nod', 'lookAt', 'jump'],
    stride: 19.7, strideOf: (look, pose) => { const Q = proportions(look), k = pose && pose.run ? pose.run / Math.max(1e-6, (pose.walk || 0) + pose.run) : 0; return lerp(Q.stride, Q.runStride, k); },
    speedOf: look => 16*(look.height || 1), heightOf: look => { const Q = proportions(look); return Q.ankleH + (Q.thigh + Q.shin)*.985 + Q.torso + Q.neckL + Q.headR*1.85; },
    draw, anchors,
  });
})();
