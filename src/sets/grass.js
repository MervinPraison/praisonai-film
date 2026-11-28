/* ground: grass, a lawn board with a scatter of tufts (params: color, tufts per 1000 square units) */
PM.define('ground', 'grass', {
  doc: 'a lawn with small tufts', params: { color: '#a9cf86', tufts: .9 },
  draw(S, st, ctx){
    const m = pkMat(S.params.color), [x0, y0, x1, y1] = S.bounds, z = S.base + .05;
    const n = Math.round((x1 - x0) * (y1 - y0) / 1000 * S.params.tufts);
    let t = '';
    for (let i = 0; i < n; i++){ const x = x0 + 6 + setHash(i, 1) * (x1 - x0 - 12), y = y0 + 6 + setHash(i, 2) * (y1 - y0 - 12);
      t += line([[x - 1.2, y, z], [x, y - .4, z + 1.6], [x + .3, y + 1.1, z], [x + 1, y + .6, z + 1.2]], .6); }
    return setBoard(S, m) + `<g opacity=".45">${t}</g>`;
  },
});
