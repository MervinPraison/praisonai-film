/* env preset: golden. The hour before sunset: warm light low from the left, long warm shadows, colours richer. */
PM.define('env', 'golden', { slot: 'time', doc: 'golden hour: warm low sun, honey light', sky: ['#6aa3d8', '#ffd28a'], haze: '#ffe0a8',
  far: '#a39a7e', sun: { az: 150, shadow: .9 }, grade: { sat: 1.06, tint: [1.05, .97, .85], lift: [.025, .01, 0] }, dark: 0 });
