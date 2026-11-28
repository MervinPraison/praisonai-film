/* kind 'cat': a four-legged cat (shared rig in _cast.js quadKind): slimmer and lower than a dog, pointed ears, a long
   tail held up in a curve, whiskers. stripes / socks / tailTip are optional colours. */

(function(){
  const { mat, blob, flap, dotOn, rng, pick, quadKind, animalEyes, facesViewer } = CAST;

  function Q(look){
    const K = look.size || 1, backH = 7.4*K, rootDrop = 1.2*K, pawR = .7*K;
    const leg = (backH - rootDrop - pawR)*1.04;
    return { K, backH, bodyL: 9.5*K, backR: 2.5*K, rumpR: 2.6*K, headR: 2.5*K, headLong: .95, neckL: 3.2*K, neckR: 1.4*K, legW: 1.5*K,
      rootDrop, pawR, legF: leg, legH: leg*1.05, legR: .85*K, stride: 12*K, runStride: 18*K,
      tailN: 7, tailLen: 9*K, tailR: .6*K, tailCurl: 1.4, tailLift: 1.6, tailHook: .9, wag: .25, wagHz: 2.4, snout: .3*K, sitWrap: 2.6 };
  }
  function face(J, Qd, look, t, pose, m){
    const { hc, HB } = J, r = Qd.headR, out = [];
    const mz = add3(hc, mul3(HB.fw, r*.78), mul3(HB.up, -r*.3));
    let muzzle = blob(mz, HB, r*.35, r*.48, r*.3, m.belly, .9) + ball(add3(mz, mul3(HB.fw, r*.33), mul3(HB.up, r*.18)), r*.13, matOf('#e79aa6'), .5);
    const open = clamp(pose.talk || 0) * Math.abs(Math.sin(t*6));
    if (open > .1 && facesViewer(HB.fw, .1)) muzzle += shape(Array.from({ length: 10 }, (_, i) => { const a = i/10*2*Math.PI;
      return add3(mz, mul3(HB.fw, r*.3), mul3(HB.sd, r*.14*Math.cos(a)), mul3(HB.up, -r*.2 + r*(.05 + .1*open)*Math.sin(a))); }), '#8a3a3a', .5);
    if (facesViewer(HB.fw, .05)) for (const sg of [1, -1]) for (const k of [-.12, .08])
      muzzle += line([add3(mz, mul3(HB.sd, r*.35*sg), mul3(HB.fw, r*.2)), add3(mz, mul3(HB.sd, r*1.2*sg), mul3(HB.up, r*k), mul3(HB.fw, r*.15))], .45);
    out.push({ at: add3(mz, mul3(HB.fw, r*.2)), svg: muzzle });
    out.push({ at: add3(hc, mul3(HB.fw, r*1.1)), svg: animalEyes(hc, HB, r, 1.15, '#2a3a1a', .4, .22, pose.blink || 0) });
    for (const sg of [1, -1]){
      const root = add3(hc, mul3(HB.sd, r*.5*sg), mul3(HB.up, r*.62));
      const pts = [add3(root, mul3(HB.fw, r*.38), mul3(HB.sd, -r*.1*sg)), add3(root, mul3(HB.fw, -r*.38), mul3(HB.sd, r*.15*sg)), add3(root, mul3(HB.up, r*.95), mul3(HB.sd, r*.25*sg))];
      const inner = [lerp3(pts[0], pts[2], .15), lerp3(pts[1], pts[2], .15), lerp3(avg(pts.slice(0, 2)), pts[2], .8)].map(p => add3(p, mul3(HB.fw, r*.04)));
      out.push({ at: add3(avg(pts), mul3(HB.sd, r*.2*sg)), svg: flap(pts, m.coat, 1) + (facesViewer(HB.fw, 0) ? shape(inner, '#e9a6b0', .4) : '') });
    }
    return out;
  }
  // a seeded look (seed: N) comes from library/pools/cat.yaml (src/kinds/_pool.js)
  PM.define('kind', 'cat', Object.assign(quadKind({ Q, face }), {
    animalFace: true,                              // a face: judged like a person when the shot's subject or one of a pair (PM.film.ANIMAL_FACE; lane stg)
    doc: 'a cat: walks, runs, sits upright, swishes its tail, meows, carries things, raises a paw',
    colours: ['color', 'belly', 'stripes', 'socks', 'collar', 'tailTip'],
    params: { size: 1, color: '#f09a5a', belly: '#fbe7cf', stripes: '#c96a2f', socks: null, collar: null, tailTip: null, proportions: CAST.PROPORTIONS() },
    stride: 12, speedOf: look => 16*(look.size || 1),
  }));
})();
