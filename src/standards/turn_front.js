/* standard turn_front (lane stg, docs/gaps.md FK2): a person (or an animal with a face) who turns goes round by the
   front: the face passes through the audience half (the half of the set the master camera looks from, which the edit
   holds), never round by the back. A turn picks the shorter way; when that way swings the face through the back of
   the set (more than ~100 degrees from the master's way) and the other way keeps it nearer the front, the turn goes
   the other way, up to LONG degrees. demo-life 12.5 s: Leo's turn after his jump (120 -> 285 degrees) went round by
   his back (face share 0.19 at best from any held camera); round by the front the face stays in reach of the held side.
   The say's body turn to its listener (speaker_facing's h1) goes the same way. Turning to a camera (cam:) is left. */
PM.define('standard', 'turn_front', {
  doc: 'a turn goes round by the front (the face through the audience half), never round by the back',
  order: 40,         // after speaker_facing (30), which sets a line's body turn
  LONG: 260,         // the long way is taken up to this many degrees
  GAIN: .3,          // and only when its worst moment faces the audience this much more (cosine) than the short way's
  faced: k => PM.film.HAS_FACE.includes(k) || (PM.film.ANIMAL_FACE || []).includes(k),
  applies(b, W){ return ['turn', 'say'].includes(b.do) && !!W.actor && PM.get('standard', 'turn_front').faced(W.actor.ch.kind); },
  settle(b, W, ctx){
    const me = PM.get('standard', 'turn_front'), A = ctx.audience, D = PM.film.DEG, p = b.plan;
    if (!p || p.cam || p.h0 == null || p.h1 == null) return;
    const d = PM.film.angLerp(p.h0, p.h1, 1) - p.h0; if (Math.abs(d) < 30 * D) return;
    const alt = d - Math.sign(d) * 2 * Math.PI; if (Math.abs(alt) > me.LONG * D) return;
    const worst = dd => { let m = 2; for (let k = 0; k <= 24; k++) m = Math.min(m, A.facing(p.h0 + dd * k / 24)); return m; };
    const ws = worst(d), wl = worst(alt); if (!(wl > ws + me.GAIN)) return;
    p.dh = alt;
    if (b.do === 'turn' && b.params.dur == null) p.dur = .25 + Math.abs(alt) / Math.PI * .7;
    b.note('turn_front', `turns round by the front: ${Math.round(d / D)} -> ${Math.round(alt / D)} degrees (worst facing ${ws.toFixed(2)} -> ${wl.toFixed(2)}, master ${A.yaw})`);
  },
});
