/* env preset: day. Clear daylight: the engine's own sky and sun (the picture of a film with no env: no grade). */
PM.define('env', 'day', { slot: 'time', doc: 'daylight: blue sky, the sun high on the right', sky: ['#78b0e0', '#bcd9ec'], haze: '#d8e6ec',
  far: '#8fb3a0', sun: { az: 105, shadow: .85 }, dark: 0 });
