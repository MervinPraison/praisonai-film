/* Realistic 3D sculpted songbird renderer (styles/realistic/kinds/bird.js)
   Scoped strictly to the 'realistic' Style Pack (and any style that `extends: realistic`) via PM.styleKind().
   Never mutates core src/kinds/bird.js — all other styles remain 100% byte-identical.

   Anatomical upgrades over the default toy bird:
   - Smooth high-resolution aerodynamic songbird body + warm contoured breast plumage
   - Sculpted 3D contoured wings with primary feather silhouette (folded & spread in flight)
   - Sculpted glossy two-part curved beak + lifelike dark-amber eyes with bright studio catchlight & subtle pale eye-ring
   - Contoured multi-feather tail fan & fine articulated talons */
(function(){
  const { mat, basis, blob, shell, flap, rot, groundOf } = CAST;

  function Q(look){
    const K = look.size || 1;
    return { K, legL: 2.6*K, rf: 3.1*K, rs: 2.2*K, ru: 2.3*K, headR: 1.7*K, span: 5.2*K, chord: 3*K, stride: 7*K, runStride: 11*K, hop: 2.2*K };
  }

  function rig(pose, look, ctx){
    const G = groundOf(pose, ctx), q = Q(look), K = q.K, t = pose.t || 0, h = pose.h || 0;
    const walk = clamp(pose.walk || 0), run = clamp(pose.run || 0), fly = clamp(pose.fly || 0), sit = ease(clamp(pose.sit || 0));
    const gait = clamp(walk + run) * (1 - fly) * (1 - sit), runK = walk + run > 0 ? run / (walk + run) : 0, S = lerp(q.stride, q.runStride, runK);
    const u = (((pose.phase || 0) / (2*Math.PI)) % 1 + 1) % 1, e = u < .4 ? 0 : (k => k*k*(3 - 2*k))((u - .4)/.6);
    const B0 = basis(h), hopOff = S*(e - u)*gait, air = u < .4 ? 0 : Math.sin(Math.PI*(u - .4)/.6);
    const x = (pose.x || 0) + B0.fw[0]*hopOff, y = (pose.y || 0) + B0.fw[1]*hopOff;
    const z = G + air*q.hop*gait*lerp(1, 1.5, runK) + Math.max(0, pose.jump || 0);
    const pitch = lerp(lerp(.38, .05, fly), .12, sit), Bb = basis(h, pitch);
    const legLift = Math.max(fly, sit), bc = [x, y, z + lerp(q.legL + q.ru*.72, q.ru*.85, sit) + fly*q.ru*.3];
    let hc = add3(bc, mul3(Bb.fw, q.rf*.78), [0, 0, q.ru*.95 - fly*q.ru*.3]);
    let yaw = 0, hp = 0;
    const beakTo = (pose.reach || 0) > 0 && pose.target ? [pose.reach, pose.target] : (pose.give || 0) > 0 && pose.giveTo ? [pose.give, pose.giveTo] : null;
    if (beakTo){ const dv = sub(beakTo[1], hc), dl = Math.min(Math.hypot(...dv), q.headR*2.2); hc = lerp3(hc, add3(hc, mul3(norm(dv), dl)), beakTo[0]); }
    const lk = pose.lookAt || (beakTo ? beakTo[1] : null);
    if (lk){ const dv = sub(lk, hc); yaw = clamp(angLerp(0, Math.atan2(dv[1], dv[0]) - h, 1), -1.6, 1.6); hp = clamp(Math.atan2(dv[2], Math.hypot(dv[0], dv[1])), -.8, .6); }
    const peck = (pose.nod || 0) * (.5 - .5*Math.cos(t*6));
    hp -= peck*.9; hc = add3(hc, mul3(B0.fw, peck*q.headR*.6), [0, 0, -peck*q.headR*.5]);
    const HB = basis(h + yaw, hp + .05*Math.sin(t*1.7));
    const beakTip = add3(hc, mul3(HB.fw, q.headR*2.25), mul3(HB.up, -q.headR*.15));
    return { G, q, K, t, Bb, B0, bc, hc, HB, fly, sit, legLift, gait, air, beakTip, x, y, z };
  }

  function birdEyes(hc, HB, r, blink){
    let s = '';
    const g3 = v => v.toFixed(2);
    for (const sg of [1, -1]){
      const n = norm(add3(mul3(HB.fw, .72), mul3(HB.sd, .64 * sg), mul3(HB.up, .22)));
      if (dot(rotV(n), [1, 1, 1]) / Math.sqrt(3) < 0.15) continue;
      const p = add3(hc, mul3(n, r * 1.01)), eR = 0.21 * r;
      const q = P(...p), uPt = P(...add3(p, HB.up));
      const ul = Math.hypot(uPt[0] - q[0], uPt[1] - q[1]) || 1;
      const U = [(uPt[0] - q[0]) / ul, (uPt[1] - q[1]) / ul], S = [-U[1], U[0]];
      if (blink >= 0.82){
        s += `<path d="M${g3(q[0] - S[0]*eR)} ${g3(q[1] - S[1]*eR)}L${g3(q[0] + S[0]*eR)} ${g3(q[1] + S[1]*eR)}" fill="none" stroke="#1a1615" stroke-width="${(eR*0.45).toFixed(2)}" stroke-linecap="round"/>`;
        continue;
      }
      // Subtle pale avian eye-ring + glossy dark eye + bright white catchlight
      s += `<circle cx="${g3(q[0])}" cy="${g3(q[1])}" r="${(eR * 1.24).toFixed(2)}" fill="#f2efe8" fill-opacity="0.72"/>`;
      s += `<circle cx="${g3(q[0])}" cy="${g3(q[1])}" r="${(eR * 0.96).toFixed(2)}" fill="#1b1514"/>`;
      if (blink < 0.55){
        const c1x = q[0] - S[0]*eR*0.28 + U[0]*eR*0.28, c1y = q[1] - S[1]*eR*0.28 + U[1]*eR*0.28;
        s += `<circle cx="${g3(c1x)}" cy="${g3(c1y)}" r="${(eR * 0.34).toFixed(2)}" fill="#ffffff" fill-opacity="0.96"/>`;
      }
    }
    return s;
  }

  function draw(pose, look, ctx){
    const R = rig(pose, look, ctx), { q, K, t, Bb, bc, hc, HB } = R, items = [];
    const body = mat(look.color), belly = mat(look.belly), wingM = mat(look.wing), beakM = mat(look.beak), legM = mat(look.legs);
    const br = 1 + .045 * (pose.breathe || 0);

    // Smooth high-res aerodynamic songbird torso + warm soft breast plumage
    const torsoSvg = blob(bc, Bb, q.rf * 1.02, q.rs * br, q.ru * br, body, 0.45, 22, 11)
      + shell(bc, Bb, [q.rf * 1.03, q.rs * 1.03 * br, q.ru * 1.03 * br], belly, n => Math.min(n[0] - .05 + .25 * n[2], .45 - n[2], .8 - Math.abs(n[1])), 0.25);
    items.push({ at: bc, svg: torsoSvg });

    // Layered multi-feather tail fan
    const tb = add3(bc, mul3(Bb.fw, -q.rf * .78), mul3(Bb.up, q.ru * .10));
    const td = norm(add3(mul3(Bb.fw, -1), mul3(Bb.up, .35 - .5 * R.fly)));
    const tside = Bb.sd;
    const tailSvg = flap([
      add3(tb, mul3(tside, .55 * K)),
      add3(tb, mul3(td, 3.5 * K), mul3(tside, 1.45 * K)),
      add3(tb, mul3(td, 3.95 * K)),
      add3(tb, mul3(td, 3.5 * K), mul3(tside, -1.45 * K)),
      add3(tb, mul3(tside, -.55 * K)),
    ], wingM, 0.45);
    items.push({ at: add3(tb, mul3(td, 1.5 * K)), svg: tailSvg });

    // Sculpted 3D layered wings (rounded shoulder covert + tapered primary feathers)
    for (const sg of [1, -1]){
      const open = Math.max(R.fly, sg > 0 ? clamp(pose.wave || 0) : 0);
      const root = add3(bc, mul3(Bb.sd, q.rs * .80 * sg), mul3(Bb.up, q.ru * .32), mul3(Bb.fw, q.rf * .22));
      const flapA = open * (.35 + .95 * Math.sin(t * (R.fly > 0 ? 15 : 9)));
      const out = rot(mul3(Bb.sd, sg), Bb.fw, flapA * sg), span = lerp3(mul3(Bb.fw, -1), out, open), sp = norm(span);
      const back = mul3(Bb.fw, -1), along = norm(lerp3(back, sp, .85 * open));
      const L = lerp(q.chord * 1.28, q.span, open);
      const pts = [
        root,
        add3(root, mul3(along, L * .52), mul3(Bb.up, q.ru * .20 * (1 - open)), mul3(back, q.chord * .14 * open)),
        add3(root, mul3(along, L), mul3(back, q.chord * .24 * open)),
        add3(root, mul3(along, L * .62), mul3(back, q.chord * .82 * open + q.chord * .05), mul3(Bb.up, -q.ru * .32 * (1 - open))),
        add3(root, mul3(back, q.chord * .46)),
      ];
      const lift = mul3(Bb.sd, .24 * K * sg * (1 - open));
      // Soft 3D covert volume at wing shoulder + layered wing blade
      const cov = blob(add3(root, mul3(along, L * 0.22), lift), Bb, q.rf * 0.44, q.rs * 0.24, q.ru * 0.34, wingM, 0.25, 12, 6);
      items.push({ at: add3(root, mul3(Bb.sd, (1 + 2 * open) * sg * K), mul3(along, L * .3)), svg: cov + flap(pts.map(p => add3(p, lift)), wingM, 0.45) });
    }

    // Fine slender avian legs + 3 sculpted toes
    if (R.legLift < .85) for (const sg of [1, -1]){
      const hipP = add3(bc, mul3(R.B0.sd, .88 * K * sg), mul3(Bb.up, -q.ru * .55));
      const foot = [hipP[0] - R.B0.fw[0] * .2 * K, hipP[1] - R.B0.fw[1] * .2 * K, R.z + .15 * K];
      const ft = lerp3(foot, add3(hipP, mul3(R.B0.fw, -1.6 * K)), R.legLift);
      let leg = PM.draw.rod(hipP, ft, .25 * K, legM, toneI, 0.35, .20 * K, 10);
      for (const a of [-.52, 0, .52]){
        const td2 = rot(R.B0.fw, [0, 0, 1], a);
        leg += PM.draw.line([ft, add3(ft, mul3(td2, 1.2 * K))], .7, legM.d);
      }
      items.push({ at: add3(mid3(hipP, ft), mul3(R.B0.sd, .6 * K * sg)), svg: leg });
    }

    // Sculpted songbird head + glossy curved beak + lifelike eyes with catchlight + sculpted crest
    const open = clamp(pose.talk || 0) * Math.abs(Math.sin(t * 10));
    const b0 = add3(hc, mul3(HB.fw, q.headR * .74)), tip = R.beakTip;
    const beak = PM.draw.rod(add3(b0, mul3(HB.up, .24 * K * open)), add3(tip, mul3(HB.up, .42 * K * open)), .58 * K, beakM, toneI, 0.4, .05 * K, 14)
      + (open > .1 ? PM.draw.rod(add3(b0, mul3(HB.up, -.24 * K * open)), add3(tip, mul3(HB.up, -.48 * K * open), mul3(HB.fw, -.4 * K)), .42 * K, beakM, toneI, 0.35, .05 * K, 12) : '');
    let head = blob(hc, HB, q.headR * 1.02, q.headR * .96, q.headR * 1.00, body, 0.45, 20, 10)
      + birdEyes(hc, HB, q.headR, pose.blink || 0);
    if (look.crest){
      const cb = add3(hc, mul3(HB.up, q.headR * .80));
      head += flap([add3(cb, mul3(HB.fw, .6 * K)), add3(cb, mul3(HB.fw, -1.6 * K), mul3(HB.up, 1.8 * K)), add3(cb, mul3(HB.fw, -.8 * K), mul3(HB.up, .4 * K))], mat(look.crest), 0.4);
    }
    items.push({ at: hc, svg: head });
    items.push({ at: add3(mid3(b0, tip), mul3(HB.fw, .5 * K)), svg: beak });

    if (pose.held && ((pose.hold || 0) > .3 || (pose.give || 0) > .3)){
      const svg = typeof pose.held === 'function' ? pose.held(tip, (pose.h || 0) + Math.PI / 2)
        : ctx.drawHeld ? ctx.drawHeld(pose.held, tip, pose.h || 0)
        : PM.draw.ball(tip, .8 * K, PALS.tomato, .5);
      items.push({ at: add3(tip, mul3(HB.fw, .5)), svg });
    }
    const Rr = q.span + q.rf;
    return {
      box: [[R.x - Rr, R.y - Rr, R.G], [R.x + Rr, R.y + Rr, hc[2] + q.headR * 2]],
      svg: byDepth(items),
      shadowPts: [
        add3(bc, mul3(Bb.fw, q.rf)), add3(bc, mul3(Bb.fw, -q.rf * 1.6)),
        add3(bc, mul3(Bb.sd, q.rs * (1 + R.fly * 2))), add3(bc, mul3(Bb.sd, -q.rs * (1 + R.fly * 2))),
        add3(hc, [0, 0, q.headR]), [R.x, R.y, R.z], tip,
      ],
    };
  }

  PM.styleKind('realistic', 'bird', draw);
})();
