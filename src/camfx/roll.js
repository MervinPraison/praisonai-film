/* roll: a dutch angle. roll: 8 turns the picture 8 degrees clockwise round the frame centre (an SVG rotate on the
   drawing), scaled up just enough that no corner shows the page beyond the drawing (PM.film.rollScale). */
PM.define('camfx', 'roll', {
  doc: 'dutch angle: roll: 8 turns the picture 8 degrees round its centre, scaled up so no corner shows the page',
  params: { deg: 0 },
  value: 'deg',
  prepare(p){
    if (!(typeof p.deg === 'number' && Math.abs(p.deg) <= 45)) throw new Error(`give degrees between -45 and 45; got ${JSON.stringify(p.deg)}`);
    return p;
  },
  apply(c, t, p){
    return Object.assign({}, c, { roll: (c.roll || 0) + p.deg });
  },
});
