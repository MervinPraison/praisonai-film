/* ground: floor, an indoor floor. params: kind wood | tile | carpet, color (optional), plank / tile size */
PM.define('ground', 'floor', {
  doc: 'an indoor floor: wood planks, tiles or carpet', params: { kind: 'wood', color: null, plank: 7, tile: 12 },
  draw(S){
    const P0 = S.params, [x0, y0, x1, y1] = S.bounds, z = S.base + .05;
    const col = P0.color || { wood: '#d9b07a', tile: '#e9e4d6', carpet: '#b9a6c9' }[P0.kind] || '#d9b07a';
    let l = '';
    if (P0.kind === 'wood'){
      for (let y = y0 + P0.plank, i = 0; y < y1; y += P0.plank, i++){
        l += line([[x0, y, z], [x1, y, z]], .55);
        for (let x = x0 + 18 + setHash(i) * 30; x < x1; x += 40 + setHash(i, x) * 20) l += line([[x, y - P0.plank, z], [x, y, z]], .5); }
    } else if (P0.kind === 'tile'){
      for (let x = x0 + P0.tile; x < x1; x += P0.tile) l += line([[x, y0, z], [x, y1, z]], .5);
      for (let y = y0 + P0.tile; y < y1; y += P0.tile) l += line([[x0, y, z], [x1, y, z]], .5);
    } else {
      for (let i = 0; i < (x1 - x0) * (y1 - y0) / 60; i++){ const x = x0 + setHash(i, 3) * (x1 - x0), y = y0 + setHash(i, 4) * (y1 - y0);
        l += line([[x, y, z], [x + .8, y + .5, z]], .5); }
    }
    return setBoard(S, pkMat(col), P0.radius == null ? 3 : P0.radius) + `<g opacity=".4">${setTop(S, l)}</g>`;
  },
});
