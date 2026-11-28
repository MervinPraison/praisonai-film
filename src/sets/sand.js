/* ground: sand, a beach or sandpit with wind ripples (params: color, ripples) */
PM.define('ground', 'sand', {
  doc: 'sand with wind ripples', params: { color: '#ecd9a6', ripples: 1 },
  draw(S){
    const [x0, y0, x1, y1] = S.bounds, z = S.base + .05; let r = '';
    const n = Math.round((x1 - x0) / 14 * S.params.ripples);
    for (let i = 0; i < n; i++){ const x = x0 + 8 + i * (x1 - x0 - 16) / Math.max(1, n - 1), pts = [];
      for (let y = y0 + 4 + setHash(i) * 20; y < y1 - 4; y += 6) pts.push([x + 2.2 * Math.sin(y / 9 + i), y, z]);
      if (pts.length > 1) r += line(pts, .6); }
    return setBoard(S, pkMat(S.params.color)) + `<g opacity=".35">${setTop(S, r)}</g>`;
  },
});
