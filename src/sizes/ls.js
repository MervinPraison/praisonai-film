/* LS, long shot: the whole person with plenty of the place round them. */
PM.define('size', 'ls', {
  doc: 'long shot: the whole person, about half the frame tall, the place round them',
  params: { e: 2.25, k: .55, frames: [.02, 1.02], order: 2 },   // e: half the framed box, in actor heights; k: the height framed at the centre (0 feet, 1 top of head); frames: what must stay in frame
});
