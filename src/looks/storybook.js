/* look 'storybook': a picture book come to life: everything that moves is drawn on twos (12 drawings a second), the
   ink lines boil (redrawn every 3 frames), bend a little more, in warm brown ink with lilac shadows on cream paper. */
PM.define('look', 'storybook', {
  doc: 'a picture book: moves on twos, boiling warm-brown ink, lilac shadows, cream paper',
  params: { twos: 12, boil: 3, fps: 24, wobble: 1.6, palette: { ink: '#4a2f1f', shadow: '#8a6c9e', tint: ['#ffe6bf', .12] } },
  types: { twos: 'number', boil: 'number', fps: 'number', wobble: 'number', palette: 'object' },
});
