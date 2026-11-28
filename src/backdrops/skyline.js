/* backdrop: skyline. A far city of tall blocks and a nearer row of lower buildings (windows lit at dusk and night). */
PM.define('backdrop', 'skyline', { doc: 'a city skyline: tall blocks behind, lower buildings in front; lit windows at night', grounds: ['street'], color: '#7f8aa0',
  params: { seed: 1, height: 1, color: null },
  bands: p => [{ kind: 'smooth', height: .07, freq: 1.1 }, { kind: 'blocks', height: .26, freq: 1.4 }, { kind: 'blocks', height: .15, freq: 2.4, color: '#6f7a90' }] });
