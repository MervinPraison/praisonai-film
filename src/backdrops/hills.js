/* backdrop: hills. Two ranges of rolling hills, the farther paler, and a low treeline in front. */
PM.define('backdrop', 'hills', { doc: 'rolling hills, two ranges and a low treeline', grounds: ['grass', 'plain'], color: '#7fa88a',
  params: { seed: 1, height: 1, color: null },
  bands: p => [{ kind: 'smooth', height: .17, freq: 1.3 }, { kind: 'smooth', height: .11, freq: 2.4 }, { kind: 'crowns', height: .05, freq: 1.4, color: '#5f8f68' }] });
