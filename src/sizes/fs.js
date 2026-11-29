/* FS, full shot: head to feet, filling the frame. */
PM.define('size', 'fs', {
  doc: 'full shot: head to feet, filling the frame',
  params: { e: 1.13, k: .52, frames: [.02, 1.02], order: 3 },   // e: half the framed box, in actor heights; k: the height framed at the centre (0 feet, 1 top of head); frames: what must stay in frame
});
