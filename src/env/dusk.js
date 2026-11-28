/* env preset: dusk. After sunset: an orange horizon under a violet sky, the lamps coming on. */
PM.define('env', 'dusk', { slot: 'time', doc: 'dusk: violet sky, orange horizon, lamps come on', sky: ['#39477f', '#f08a5d'], haze: '#e9a07a',
  far: '#5a5878', sun: { az: 25, shadow: .45 }, grade: { sat: 1, tint: [.84, .7, .82], lift: [.03, 0, .05] }, inside: { sat: .95, tint: [1, .92, .82] }, inside_dark: { sat: .85, tint: [.66, .58, .66], lift: [.03, .01, .05] }, lamps: true, glow: .6, dark: .5 });
