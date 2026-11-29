/* gate fixture: a face drawn with the old resting brow (the inner end pulled down: it reads angry on every mood).
   A mutation of the drawing, as a film plugin: bin/film gate's brow_mood check must catch it. */
(function(){
  const orig = CAST.moodFace;
  CAST.moodFace = function(hc, HB, r, o){
    const svg = orig(hc, HB, r, o), at = k => P(...hc.map((v, i) => v + HB[k][i] * r)), c = P(...hc), up = at('up'), nose = at('fw');
    const ul = Math.hypot(up[0] - c[0], up[1] - c[1]) || 1, D = [-(up[0] - c[0]) / ul, -(up[1] - c[1]) / ul];
    return svg.replace(/<path d="M(-?[\d.]+) (-?[\d.]+)L(-?[\d.]+) (-?[\d.]+)"( fill="none" stroke="[^"]*" style)/g, (m, a, b, cc, d, rest) => {
      let A = [+a, +b], B = [+cc, +d]; const L = Math.hypot(B[0] - A[0], B[1] - A[1]);
      if (Math.hypot(A[0] - nose[0], A[1] - nose[1]) < Math.hypot(B[0] - nose[0], B[1] - nose[1])) A = [A[0] + D[0] * L * .6, A[1] + D[1] * L * .6];
      else B = [B[0] + D[0] * L * .6, B[1] + D[1] * L * .6];
      return `<path d="M${A[0].toFixed(3)} ${A[1].toFixed(3)}L${B[0].toFixed(3)} ${B[1].toFixed(3)}"${rest}`; }); };
})();
