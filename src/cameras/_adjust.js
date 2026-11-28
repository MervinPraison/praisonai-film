/* Adjusted cameras (lane hand): the edit's way to fix an author's shot (a hand edit's row, a pin) within the author's intent.

   A hand or pinned shot that breaks a picture rule (the back of a head, someone cut by the edge, a prop in front) is
   judged like any automatic shot; when it fails, the edit tries the same camera turned round its own look point
   (dyaw degrees), raised or lowered (dpitch) and pulled in or out (scale x the view's size), nearest first, and keeps
   the first that passes (src/edit.js, the pin branch). The adjusted camera IS the author's camera in every other way:
   the same preset (an over-the-shoulder stays one, so its shoulder is still meant to be a back), subject (who:),
   framing (frames), hidden props and moves (keys, follow, shake): only the view is offset. A row or pin with
   `exact: true` is never adjusted (docs/films.md "Hand edits and pins").

     camera preset `adjust`: {base: PRESET, of: {the camera's own settings}, dyaw, dpitch, scale}
     PM.film.adjustOffsets() -> [[dyaw, dpitch, scale], ...]    the candidates, nearest the author's camera first */
(function(){
  const film = PM.film;
  PM.define('camera', 'adjust', {
    doc: "the edit's adjustment of an author's camera (a hand edit's row or a pin): base: the preset, of: its settings, turned dyaw degrees round its look point, dpitch higher, scale x the view (made by the edit, not written in a film)",
    params: { base: null, of: {}, dyaw: 0, dpitch: 0, scale: 1, from: null, inward: false },
    types: { base: 'string', dyaw: 'number', dpitch: 'number', scale: 'number', from: 'string', inward: 'boolean' },
    needs: ['base'],
    kind: 'adjust',
    keys(cfg, W){
      const base = film.makeCamera(W, '_adjust_base', cfg.base, cfg.of || {});
      return t => { const c = base.at(t); return Object.assign({}, c, { yaw: c.yaw + cfg.dyaw, pitch: Math.max(2, Math.min(85, c.pitch + cfg.dpitch)), e: c.e * cfg.scale }); };
    },
    // the camera object: the author's camera's (preset, subject, framing, hidden props), with this view
    finish(cam, cfg, W){
      const base = film.makeCamera(W, '_adjust_base', cfg.base, cfg.of || {});
      return Object.assign({}, base, { name: cam.name, at: cam.at, adjusted: { from: cfg.from || null, dyaw: cfg.dyaw, dpitch: cfg.dpitch, scale: cfg.scale } });
    },
  });
  // nearest first: a turn alone (15-degree steps out to 60, then 90-180: a walk filmed from behind turns round to her front), then a turn with the height or the size changed
  film.adjustOffsets = () => {
    const out = [], ys = [0, 15, -15, 30, -30, 45, -45, 60, -60, 90, -90, 120, -120, 150, -150, 180], ps = [0, -8, 10, 20], ks = [1, 1.25, .85, 1.6];
    for (const y of ys) for (const p of ps) for (const k of ks){ if (!y && !p && k === 1) continue;
      out.push([y, p, k, Math.abs(y) / 15 + Math.abs(p) / 10 + Math.abs(Math.log(k)) / Math.log(1.25)]); }
    return out.sort((a, b) => a[3] - b[3]).map(x => x.slice(0, 3));
  };
})();
