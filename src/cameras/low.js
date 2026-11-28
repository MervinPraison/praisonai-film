/* low: a low angle looking up at one actor (who:): they look tall. */
PM.define('camera', 'low', {
  thirds: true,   // conversation thirds (edit option thirds: true) compose this shot on a third (src/edit.js; docs/gaps.md M11)
  doc: 'a low angle looking up at one actor (who:)',
  params: { who: null, size: null, yaw: null, turn: 70, pitch: 8, distance: null, lift: 0, smooth: .8, avoid: true },
  types: { who: 'actor', size: 'size', yaw: 'number', turn: 'number', pitch: 'number', distance: 'number', lift: 'number', smooth: 'number', avoid: 'boolean' },
  needs: ['who'],
  kind: 'low',
  keys: (cfg, W) => PM.film.onActor(cfg, W, { k: .55, e: 1.45, turn: 70, pitch: 8, smooth: .8, hw: 1.6 }),
});
