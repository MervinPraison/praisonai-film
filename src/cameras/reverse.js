/* reverse: from behind one actor (who:), looking where they look. */
PM.define('camera', 'reverse', {
  doc: 'from behind one actor (who:), looking the way they face',
  params: { who: null, size: null, yaw: null, turn: 205, pitch: 22, distance: null, lift: 0, smooth: .8, avoid: true },
  types: { who: 'actor', size: 'size', yaw: 'number', turn: 'number', pitch: 'number', distance: 'number', lift: 'number', smooth: 'number', avoid: 'boolean' },
  needs: ['who'],
  kind: 'reverse',
  keys: (cfg, W) => PM.film.onActor(cfg, W, { k: .55, e: 1.8, turn: 205, pitch: 22, smooth: .8, hw: 1.6 }),
});
