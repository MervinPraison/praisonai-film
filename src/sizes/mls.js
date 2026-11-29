/* MLS, medium long shot (the American shot): from the knees up. */
PM.define('size', 'mls', {
  doc: 'medium long shot: from the knees up',
  params: { e: .78, k: .67, frames: [.3, 1.02], order: 4 },   // e: half the framed box, in actor heights; k: the height framed at the centre (0 feet, 1 top of head); frames: what must stay in frame
});
