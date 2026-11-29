/* prop: pavement. A raised paved strip (length along u, width across v) with a kerb on both long edges and paving
   joints. Drawn with the ground; things standing on it take z: kerb (1 by default).
   Anchors: start, end, centre, top (centre of the paving, at kerb height). */
PM.define('prop', 'pavement', {
  doc: 'a raised paved footway with a kerb', params: { length: 200, width: 30, kerb: 1, color: '#d8d2c4', paving: 9 },
  size: p => [p.length, p.width, p.kerb],
  build(p, st, ctx){
    const F = pkFrame(p, ctx), L = p.length / 2, W = p.width / 2, k = p.kerb;
    let s = F.box(-L, -W, 0, L, W, k, pkMat(p.color), .9, false), j = '';
    for (let u = -L + p.paving; u < L - .5; u += p.paving) j += line([F.at(u, -W, k + .05), F.at(u, W, k + .05)], .5);
    for (let v = -W + p.paving; v < W - .5; v += p.paving) j += line([F.at(-L, v, k + .05), F.at(L, v, k + .05)], .5);
    s += `<g opacity=".45">${j}</g>` + line([F.at(-L, W - 1.2, k + .05), F.at(L, W - 1.2, k + .05)], .7) + line([F.at(-L, -W + 1.2, k + .05), F.at(L, -W + 1.2, k + .05)], .7);
    return { parts: [F.flat(null, s, [-L, -W, -.5, L, W, k])], shadowPts: [] };
  },
  anchors(p, st, ctx){ const F = pkFrame(p, ctx), L = p.length / 2;
    return { start: F.at(-L + 4, 0, p.kerb), end: F.at(L - 4, 0, p.kerb), centre: F.at(0, 0, p.kerb), top: F.at(0, 0, p.kerb) }; },
});
