/* eye_level: level with one actor's eyes (who:), the horizon flat across the frame. */
PM.define('camera', 'eye_level', {
  thirds: true,   // conversation thirds (edit option thirds: true) compose this shot on a third (src/edit.js; docs/gaps.md M11)
  doc: 'level with one actor (who:), the ground seen edge on',
  params: { who: null, size: null, yaw: null, turn: 55, pitch: 2, distance: null, lift: 0, smooth: .8, avoid: true },
  types: { who: 'actor', size: 'size', yaw: 'number', turn: 'number', pitch: 'number', distance: 'number', lift: 'number', smooth: 'number', avoid: 'boolean' },
  needs: ['who'],
  kind: 'level',
  keys: (cfg, W) => PM.film.onActor(cfg, W, { k: .6, e: 1.4, turn: 55, pitch: 2, smooth: .8, hw: 1.6 }),
});
