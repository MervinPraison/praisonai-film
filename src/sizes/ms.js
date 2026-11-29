/* MS, medium shot: from the waist up. */
PM.define('size', 'ms', {
  doc: 'medium shot: from the waist up',
  params: { e: .57, k: .77, frames: [.5, 1.02], order: 5 },   // e: half the framed box, in actor heights; k: the height framed at the centre (0 feet, 1 top of head); frames: what must stay in frame
});
