/* rule camera_swing (moved out of src/edit.js's judge, docs/gaps.md M5): the camera turns too fast, or moves during a line (P52). Runs in `order` 470 among the edit's rules,
   the place it held inline, so a shot's reasons read in the same order as before. The measures it calls are the edit's
   own (ctx: src/edit.js "the rules that are plugins"). */
PM.define('rule', 'camera_swing', {
  doc: 'the camera turns too fast, or moves during a line (P52)',
  order: 470,
  when: ctx => ctx.s.idiom !== 'establish',
  judge(ctx){
    const { cam, s, speaker, SWING, SWING_LINE, swing } = ctx, why = [];
    // the camera inside a shot turns no faster than the good moving shots do (they peak under 50 degrees a second; an
    // over-the-shoulder shot that jumped 36 degrees in 0.05 s swung to the other side of the table mid-line: tea 22.8 s,
    // 7a69f744, a cut nobody counted), and holds nearly still while someone speaks. P52
    const sw = swing(cam, s.t0, s.t1), sl = speaker && s.beat && s.beat.do === 'say' ? swing(cam, Math.max(s.t0, s.beat.t0), Math.min(s.t1, s.beat.t1)) : null;
    if (sw.deg > SWING) why.push(`the camera swings ${Math.round(sw.deg)} degrees a second at ${sw.t.toFixed(1)} s`);
    else if (sl && sl.deg > SWING_LINE) why.push(`the camera moves ${Math.round(sl.deg)} degrees a second during ${speaker}'s line`);
    return why;
  },
});
