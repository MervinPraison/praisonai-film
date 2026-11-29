/* cut rule crosses_line: the camera stays on the side of the line (a conversation's, a walk's) the scene set, at the
   shot's start, middle and end; edit option cross_line: true turns it off. Moved verbatim from src/edit.js (eng). */
PM.define('cut', 'crosses_line', {
  doc: 'stays on the side of the line the scene set',
  order: 200,
  when: ctx => !ctx.o.cross_line && !!ctx.line && !!ctx.sides[ctx.line.key],
  judge({ cam, ts, line, sides, sideOf }){
    const sd = ts.map(t => sideOf(line, cam.at(t)));
    return sd.some(x => x && x !== sides[line.key]) ? [`crosses the line (${line.key})`] : [];
  },
});
