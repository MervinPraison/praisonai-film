/* MCU, medium close-up: from the chest up. */
PM.define('size', 'mcu', {
  doc: 'medium close-up: from the chest up',
  params: { e: .42, k: .84, frames: [.66, 1.02], order: 6 },   // e: half the framed box, in actor heights; k: the height framed at the centre (0 feet, 1 top of head); frames: what must stay in frame
});
