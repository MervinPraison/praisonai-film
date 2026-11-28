/* ground: street, asphalt with raised pavements behind a kerb.
   params: pavements: [[x0, y0, x1, y1], ...] (world rectangles), kerb (height), color, paving (slab size) */
PM.define('ground', 'street', {
  doc: 'asphalt with kerbed pavements', params: { color: '#6f7277', pavements: [], kerb: 1, paving: 9, pave: '#d8d2c4' },
  draw(S){
    const P0 = S.params, z = S.base, k = P0.kerb;
    let s = setBoard(S, pkMat(P0.color)), grain = '';
    const [bx0, by0, bx1, by1] = S.bounds;
    for (let i = 0; i < (bx1 - bx0) * (by1 - by0) / 120; i++){ const x = bx0 + setHash(i, 5) * (bx1 - bx0), y = by0 + setHash(i, 6) * (by1 - by0);
      grain += line([[x, y, z + .05], [x + .6, y + .3, z + .05]], .5); }
    s += `<g opacity=".25">${setTop(S, grain)}</g>`;
    for (const [x0, y0, x1, y1] of P0.pavements){
      const m = pkMat(P0.pave);
      s += box(x0, y0, z, x1, y1, z + k, m, tone, .9);
      let j = '';
      for (let x = x0 + P0.paving; x < x1 - .5; x += P0.paving) j += line([[x, y0, z + k + .05], [x, y1, z + k + .05]], .5);
      for (let y = y0 + P0.paving; y < y1 - .5; y += P0.paving) j += line([[x0, y, z + k + .05], [x1, y, z + k + .05]], .5);
      s += `<g opacity=".45">${j}</g>`;
    }
    return s;
  },
});
