/* ECU, extreme close-up: the face, brow to chin. */
PM.define('size', 'ecu', {
  doc: 'extreme close-up: the face, brow to chin',
  params: { e: .15, k: .915, frames: [.86, .98], order: 8 },   // e: half the framed box, in actor heights; k: the height framed at the centre (0 feet, 1 top of head); frames: what must stay in frame
});
