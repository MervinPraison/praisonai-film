/* follow: stays with one actor (who:) from a front three-quarter angle, gliding as they move and turn. */
PM.define('camera', 'follow', {
  doc: 'follows one actor (who:) from a front three-quarter angle, gliding as they move',
  params: { who: null, size: null, yaw: null, turn: 50, pitch: 26, distance: null, lift: 0, smooth: .8, avoid: true },
  types: { who: 'actor', size: 'size', yaw: 'number', turn: 'number', pitch: 'number', distance: 'number', lift: 'number', smooth: 'number', avoid: 'boolean' },
  needs: ['who'],
  kind: 'move',
  keys: (cfg, W) => PM.film.onActor(cfg, W, { k: .5, e: 1.9, turn: 50, pitch: 26, smooth: .8, hw: 1.6 }),
});
