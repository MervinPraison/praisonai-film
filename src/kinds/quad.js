/* kind 'quad': any four-legged animal from DATA (library/species/<name>.yaml): `kind: quad, species: fox`. A new
   animal is one YAML file: its body sizes, tail, face (snout long | short, ears pointy | floppy | small, whiskers) and
   its own colours; nothing in JS changes. Built on the same rig as dog.js and cat.js (_cast.js quadKind), so it walks,
   runs, sits, carries things in its mouth and takes proportions: like them. */

(function(){
  const { mat, blob, flap, rng, pick, quadKind, animalEyes, facesViewer } = CAST;
  const species = () => (window.__LIBRARY && window.__LIBRARY.species) || {};
  const sp = look => { const s = species()[look.species];
    if (!s) throw new Error(`quad: no species '${look.species}' (library/species: ${Object.keys(species()).sort().join(', ') || 'none'})`); return s; };
  // the species' own colours under anything the look gives
  const withSpecies = look => { const s = sp(look), out = Object.assign({}, look);
    for (const [k, v] of Object.entries(s.look || {})) if (out[k] == null) out[k] = v; return out; };

  function Q(look){
    const s = sp(look), b = s.body || {}, tl = s.tail || {}, K = look.size || 1, n = (k, d) => (b[k] == null ? d : b[k]) * K;
    const backH = n('backH', 10), rootDrop = n('rootDrop', 1.4), pawR = n('pawR', .8), leg = (backH - rootDrop - pawR) * 1.04;
    return { K, backH, bodyL: n('bodyL', 10), backR: n('backR', 3), rumpR: n('rumpR', 3), headR: n('headR', 3), headLong: b.headLong == null ? 1 : b.headLong,
      neckL: n('neckL', 3.8), neckR: n('neckR', 1.7), legW: n('legW', 1.9), rootDrop, pawR, legF: leg, legH: leg * (b.legH == null ? 1.02 : b.legH),
      legR: n('legR', 1.1), stride: n('stride', 14), runStride: n('runStride', 21), tailN: tl.n || 5, tailLen: (tl.len == null ? 8 : tl.len) * K,
      tailR: (tl.r == null ? .8 : tl.r) * K, tailCurl: tl.curl == null ? 1 : tl.curl, tailLift: tl.lift == null ? .9 : tl.lift, wag: tl.wag == null ? .4 : tl.wag,
      wagHz: tl.wagHz || 4, snout: ((s.face || {}).snoutLen == null ? 1.5 : s.face.snoutLen) * K, sitWrap: tl.sitWrap == null ? 1.8 : tl.sitWrap };
  }
  function face(J, Qd, look, t, pose, m){
    const fc = sp(look).face || {}, { hc, HB } = J, r = Qd.headR, out = [], open = clamp(pose.talk || 0) * Math.abs(Math.sin(t*7));
    const nose = mat(fc.nose || '#272421');
    if (fc.snout === 'short'){                       // a cat-like muzzle
      const mz = add3(hc, mul3(HB.fw, r*.78), mul3(HB.up, -r*.3));
      let s = blob(mz, HB, r*.35, r*.48, r*.3, m.belly, .9) + ball(add3(mz, mul3(HB.fw, r*.33), mul3(HB.up, r*.18)), r*.13, nose, .5);
      if (open > .1 && facesViewer(HB.fw, .1)) s += shape(Array.from({ length: 10 }, (_, i) => { const a = i/10*2*Math.PI;
        return add3(mz, mul3(HB.fw, r*.3), mul3(HB.sd, r*.14*Math.cos(a)), mul3(HB.up, -r*.2 + r*(.05 + .1*open)*Math.sin(a))); }), '#8a3a3a', .5);
      out.push({ at: add3(mz, mul3(HB.fw, r*.2)), svg: s });
    } else {                                          // a long snout (dog, fox)
      const s0 = add3(hc, mul3(HB.fw, r*.7), mul3(HB.up, -r*.3)), s1 = add3(hc, mul3(HB.fw, r*1.05 + Qd.snout), mul3(HB.up, -r*.38));
      let s = rod(s0, s1, r*.5, m.belly, toneI, 1.1, r*.32) + ball(s1, r*.34, m.belly, .9) + ball(add3(s1, mul3(HB.fw, r*.3), mul3(HB.up, r*.12)), r*.2, nose, .8);
      if (open > .1){ const j0 = add3(s0, mul3(HB.up, -r*.35)), j1 = add3(s1, mul3(HB.up, -r*(.3 + .5*open)), mul3(HB.fw, -r*.3));
        s = rod(j0, j1, r*.28, matOf('#b24a4a'), toneI, .9, r*.2) + s; }
      out.push({ at: mid3(s0, s1), svg: s });
    }
    if (fc.whiskers && facesViewer(HB.fw, .05)){ const mz = add3(hc, mul3(HB.fw, r*(fc.snout === 'short' ? .78 : 1.2)), mul3(HB.up, -r*.3));
      let w = ''; for (const sg of [1, -1]) for (const k of [-.12, .08]) w += line([add3(mz, mul3(HB.sd, r*.35*sg)), add3(mz, mul3(HB.sd, r*1.2*sg), mul3(HB.up, r*k))], .45);
      out.push({ at: add3(mz, mul3(HB.fw, r*.4)), svg: w }); }
    out.push({ at: add3(hc, mul3(HB.fw, r*1.15)), svg: animalEyes(hc, HB, r, 1.1, fc.eyes || PM.draw.inkColor(), .42, .25, pose.blink || 0) });
    const E = fc.earSize == null ? 1 : fc.earSize, inner = fc.earInner ? mat(fc.earInner) : null;
    for (const sg of [1, -1]){
      const root = add3(hc, mul3(HB.sd, r*.55*sg), mul3(HB.up, r*.66)), earM = look.earColor ? mat(look.earColor) : m.coat;
      let pts, s;
      if (fc.ears === 'floppy'){
        pts = [add3(root, mul3(HB.fw, r*.4*E)), add3(root, mul3(HB.fw, -r*.45*E)), add3(root, mul3(HB.sd, r*.55*sg*E), mul3(HB.up, -r*1.2*E), mul3(HB.fw, -r*.25*E)), add3(root, mul3(HB.sd, r*.5*sg*E), mul3(HB.up, -r*1.05*E), mul3(HB.fw, r*.35*E))];
        s = flap(pts, earM, 1);
      } else if (fc.ears === 'small'){
        pts = [add3(root, mul3(HB.fw, r*.3*E)), add3(root, mul3(HB.fw, -r*.35*E)), add3(root, mul3(HB.up, r*.55*E), mul3(HB.sd, r*.35*sg*E), mul3(HB.fw, r*.2*E))];
        s = flap(pts, earM, 1);
      } else {
        // pointy ears: a 3D base with side width (front, outer, back) -> two faces meeting at the tip so the ear never
        // collapses edge-on from 180 deg behind (docs/gaps.md H6)
        const fPt = add3(root, mul3(HB.fw, r*.42*E), mul3(HB.sd, -r*.12*sg*E));
        const bPt = add3(root, mul3(HB.fw, -r*.4*E), mul3(HB.sd, -r*.08*sg*E));
        const oPt = add3(root, mul3(HB.sd, r*.42*sg*E), mul3(HB.fw, -r*.04*E));
        const tip = add3(root, mul3(HB.up, r*1.1*E), mul3(HB.sd, r*.22*sg*E));
        pts = [fPt, oPt, tip];
        s = flap([bPt, oPt, tip], earM, 1) + flap([fPt, oPt, tip], earM, 1);
      }
      if (inner && fc.ears !== 'floppy' && facesViewer(HB.fw, 0)){ const c = avg(pts), q = pts.map(p => add3(lerp3(p, c, .45), mul3(HB.fw, r*.04))); s += shape(q, inner.l, .4); }
      out.push({ at: add3(avg(pts), mul3(HB.sd, r*.2*sg)), svg: s });
    }
    return out;
  }
  const inner = quadKind({ Q: look => Q(withSpecies(look)), face });
  PM.define('kind', 'quad', Object.assign({}, inner, {
    doc: 'any four-legged animal from library/species (kind: quad, species: fox): walks, runs, sits, carries things in its mouth',
    colours: ['color', 'belly', 'stripes', 'spots', 'socks', 'collar', 'earColor', 'tailTip'],
    params: { species: 'fox', size: 1, color: null, belly: null, stripes: null, spots: null, socks: null, collar: null, earColor: null, tailTip: null,
      proportions: CAST.PROPORTIONS() },
    choices: { get species(){ return Object.keys(species()).sort(); } },
    draw: (pose, look, ctx) => inner.draw(pose, withSpecies(look), ctx),
    anchors: (pose, look, ctx) => inner.anchors(pose, withSpecies(look), ctx),
    strideOf: (look, pose) => inner.strideOf(withSpecies(look), pose),
    heightOf: look => inner.heightOf(withSpecies(look)),
    speedOf: look => (sp(look).speed || 20) * (look.size || 1),
    stride: 14,
  }));
})();
