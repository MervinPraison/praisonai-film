/* praisonai-motion rig: a jointed character drawn with the praisonai-motion isometric engine.
   Forward kinematics, all joints worked out every frame from a few numbers:
     hips -> two legs (hip -> knee -> ankle -> toe), tapered body, two arms (shoulder -> elbow -> hand),
     neck, head with hair, bun, eyes and a mouth.
   Walk cycle from `phase` (pass distance walked / stride * 2π so feet never slide); actions are 0..1 blends on top:
     reach (right hand to `target`), hold (right hand to the chest, carrying `held` drawing), wave (left forearm swings).
   p    = { x, y, h (heading, radians), phase, walk, reach, target:[x,y,z], hold, wave, t }
   look = { skin, shirt, pants, shoe, hair (palettes {l,m,d}), ground (z of the floor), scale (1 = 31 units tall) }
   Returns { box, svg, pts }: one byDepth part for the scene, limbs sorted inside it. */

const PERSON_LOOK = {
  skin: { l:'#f6c9a4', m:'#dca47e', d:'#9c6a49' }, shirt: PALS.blush, pants: matOf('#465a92'),
  shoe: DARK, hair: matOf('#5a3a28'), ground: 3, scale: 1,
};

function person(p, look = {}, held = null){
  const D = (window.PM && PM.draw) || { rod, ball, line, inkColor: () => INK };
  const L0 = Object.assign({}, PERSON_LOOK, look), G = L0.ground, K = L0.scale;
  const fw = [Math.cos(p.h), Math.sin(p.h), 0], sd = [-Math.sin(p.h), Math.cos(p.h), 0], up = [0,0,1], w = p.walk || 0;
  const bob = w * (.75*Math.abs(Math.cos(p.phase || 0)) - .45);
  const hip = [p.x, p.y, G + (15.2 + bob)*K], items = [];
  const legDir = th => add3(mul3(fw, Math.sin(th)), mul3(up, -Math.cos(th)));
  const thighA = {};
  for (const sg of [1, -1]){                                                   // +1 = left, -1 = right
    const ph = (p.phase || 0) + (sg > 0 ? 0 : Math.PI);
    const th = w * 0.46 * Math.sin(ph), kn = w * 0.66 * Math.max(0, Math.cos(ph)) + .06;
    thighA[sg] = th;
    const hj = add3(hip, mul3(sd, 1.9*sg*K)), knee = add3(hj, mul3(legDir(th), 7.3*K)), ank = add3(knee, mul3(legDir(th - kn), 7.1*K));
    ank[2] = Math.max(ank[2], G + 1.1*K);
    const toe = add3(ank, mul3(fw, 3.0*K), [0,0,-.5*K]);
    items.push({ at: mid3(hj, knee), svg: D.rod(hj, knee, 1.7*K, L0.pants, toneI, 1) });
    items.push({ at: mid3(knee, ank), svg: D.rod(knee, ank, 1.5*K, L0.pants, toneI, 1) });
    items.push({ at: mid3(ank, toe), svg: D.rod(add3(ank, mul3(fw, -.6*K)), toe, 1.3*K, L0.shoe, toneI, 1) });
  }
  const pel0 = add3(hip, [0,0,-1.2*K]), pel1 = add3(hip, [0,0,2.6*K]), neck = add3(hip, [0,0,10.6*K]);
  items.push({ at: hip, svg: D.rod(pel0, pel1, 3.2*K, L0.pants, toneI, 1.3) });
  items.push({ at: add3(hip, [0,0,6*K]), svg: D.rod(add3(hip, [0,0,1.8*K]), neck, 3.5*K, L0.shirt, toneI, 1.6, 4.1*K) });
  let heldHand = null;
  for (const sg of [1, -1]){
    const sh = add3(neck, mul3(sd, 4.5*sg*K), [0,0,-.9*K]);
    const a = -0.75 * thighA[sg] * w, out = mul3(sd, .16*sg);
    let el = add3(sh, mul3(norm(add3(mul3(fw, Math.sin(a)), mul3(up, -Math.cos(a)), out)), 6.1*K));
    let hd = add3(el, mul3(norm(add3(mul3(fw, Math.sin(a + .35)), mul3(up, -Math.cos(a + .35)), out)), 5.6*K));
    if (sg < 0 && ((p.reach || 0) > 0 || (p.hold || 0) > 0)){                  // right arm: reach for a target, then hold it up
      const T = p.target, dv = sub(T, sh), dl = Math.min(Math.hypot(...dv), 11.4*K), dir = norm(dv), hr = add3(sh, mul3(dir, dl));
      const er = add3(mid3(sh, hr), [0,0,-1.6*K * (1 - dl/(11.7*K))], mul3(sd, -.6*K));
      const showH = add3(neck, mul3(fw, 7.0*K), mul3(sd, -4.6*K), [0,0,-3.4*K]), showE = add3(neck, mul3(fw, 2.2*K), mul3(sd, -6.2*K), [0,0,-8*K]);
      hd = lerp3(lerp3(hd, hr, p.reach || 0), showH, p.hold || 0); el = lerp3(lerp3(el, er, p.reach || 0), showE, p.hold || 0);
      heldHand = hd;
    }
    if (sg > 0 && (p.wave || 0) > 0){                                          // left arm: wave
      const ew = add3(sh, mul3(norm(add3(mul3(sd, .8), mul3(up, .5), mul3(fw, .25))), 6.1*K));
      const hw = add3(ew, mul3(norm(add3(mul3(up, 1), mul3(sd, .55*Math.sin((p.t || 0)*11)), mul3(fw, .15))), 5.6*K));
      el = lerp3(el, ew, p.wave); hd = lerp3(hd, hw, p.wave);
    }
    items.push({ at: mid3(sh, el), svg: D.rod(sh, el, 1.45*K, L0.shirt, toneI, 1) });
    items.push({ at: mid3(el, hd), svg: D.rod(el, hd, 1.15*K, L0.skin, toneI, 1) + D.ball(hd, 1.25*K, L0.skin, .8) });
  }
  // head: hair sits behind and above, so it peeks round the face from the front and covers the head from behind
  const hc = add3(neck, [0,0,4.6*K]), faceOn = dot(rotV(fw), [1,1,1]) > 0;
  const hair = D.ball(add3(hc, mul3(fw, -.9*K), [0,0,.7*K]), 3.75*K, L0.hair, 1.2), bun = D.ball(add3(hc, mul3(fw, -3.6*K), [0,0,2.2*K]), 1.7*K, L0.hair, 1);
  let face = '';
  const eyeOK = dot(rotV(fw), [1,1,1]) / Math.sqrt(3) > .12;
  if (eyeOK){
    for (const sg of [1, -1]){ const e = P(...add3(hc, mul3(fw, 3.35*K), mul3(sd, 1.25*sg*K), [0,0,.3*K]));
      face += `<circle cx="${f(e[0])}" cy="${f(e[1])}" r="${+(.55*K).toFixed(3)}" fill="${D.inkColor()}"/>`; }
    face += D.line([add3(hc, mul3(fw, 3.3*K), mul3(sd, .8*K), [0,0,-1.2*K]), add3(hc, mul3(fw, 3.45*K), [0,0,-1.55*K]), add3(hc, mul3(fw, 3.3*K), mul3(sd, -.8*K), [0,0,-1.2*K])], .6);
  }
  const head = D.ball(hc, 3.6*K, L0.skin, 1.3) + face;
  items.push({ at: hc, svg: faceOn ? bun + hair + head : head + hair + bun });
  if ((p.hold || 0) > 0 && heldHand && held) items.push({ at: add3(heldHand, mul3(fw, 1)), svg: held(add3(heldHand, mul3(fw, .8*K), [0,0,1.8*K]), p.h) });
  items.push({ at: add3(neck, [0,0,-.5*K]), svg: D.rod(add3(neck, [0,0,-.6*K]), add3(neck, [0,0,1.6*K]), 1.1*K, L0.skin, toneI, .9) });
  const H = 31*K;
  return { box: [[p.x - 4*K, p.y - 4*K, G], [p.x + 4*K, p.y + 4*K, G + H]], svg: byDepth(items),
           shadowPts: [[p.x - 2.5*K, p.y - 2.5*K, G], [p.x + 2.5*K, p.y + 2.5*K, G], [p.x - 3*K, p.y + 3*K, G + 20*K], [p.x + 3*K, p.y - 3*K, G + 20*K], [p.x, p.y, G + H]] };
}
