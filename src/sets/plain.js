/* ground: plain, one flat colour (params: color) */
PM.define('ground', 'plain', {
  doc: 'a plain board in one colour', params: { color: '#e6e1d4' },
  draw(S){ return setBoard(S, pkMat(S.params.color)); },
});
