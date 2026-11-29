/* look 'crisp': clean and modern: smooth motion, still lines that barely bend, near-black ink, cool slate shadows, a
   touch brighter. */
PM.define('look', 'crisp', {
  doc: 'clean and modern: smooth motion, steady lines that barely bend, near-black ink, slate shadows',
  params: { twos: 0, boil: 0, fps: 24, wobble: .3, palette: { ink: '#15171c', shadow: '#4a5874', tint: ['#ffffff', .05] } },
  types: { twos: 'number', boil: 'number', fps: 'number', wobble: 'number', palette: 'object' },
});
