/* gate fixture: a day whose grade washes the scene into one pale tone (no darkness: env dark 0): skin, eyes and mouth
   drawn nearly the same light grey, so no face reads. face_contrast must catch it in daylight too (docs/gaps.md G6, R5-3). */
PM.define('env', 'washout', { slot: 'time', doc: 'a day washed into one pale tone', sky: ['#dfe6ee', '#f2f2ee'], haze: '#eeeeea',
  far: '#e6e6e2', sun: { az: 120, shadow: .05 }, grade: { sat: 0, tint: [.04, .04, .04], lift: [.9, .9, .9] }, dark: 0 });
