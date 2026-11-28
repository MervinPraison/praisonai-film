/* medium: one actor (who:) from the knees up, what their hands do in view. */
PM.define('camera', 'medium', {
  thirds: true,   // conversation thirds (edit option thirds: true) compose this shot on a third (src/edit.js; docs/gaps.md M11)
  doc: 'one actor (who:) from about the knees up, their hands in view',
  params: { who: null, size: null, yaw: null, turn: 35, pitch: 16, distance: null, lift: 0, smooth: .5, avoid: true },
  types: { who: 'actor', size: 'size', yaw: 'number', turn: 'number', pitch: 'number', distance: 'number', lift: 'number', smooth: 'number', avoid: 'boolean' },
  frames: [.35, 1.02],                                   // the part of the subject this shot must keep in frame (0 feet, 1 head)
  needs: ['who'],
  kind: 'medium',
  keys: (cfg, W) => PM.film.onActor(cfg, W, { k: .6, e: .95, turn: 35, pitch: 16, smooth: .5, hw: 1.2 }),
});
