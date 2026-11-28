/* gate fixture: a night whose rooms forget the dark (no inside_dark grade): the kitchen is lit like day while outside
   is night (docs/gaps.md W26 as it was). night_room_light must catch it. */
PM.define('env', 'badnight', { slot: 'time', doc: 'night outside, a room lit like day', sky: ['#0b1530', '#2c3f6b'], haze: '#34486e',
  far: '#1d2b47', sun: { az: 60, shadow: .3 }, grade: { sat: .55, tint: [.4, .48, .78], lift: [.015, .025, .07] },
  inside: { sat: 1, tint: [1, 1, 1] }, lamps: true, glow: 1, dark: 1 });
