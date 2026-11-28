/* backdrop: treeline. Low hills and two rows of woodland: what a garden or a house's windows look out on. */
PM.define('backdrop', 'treeline', { doc: 'woodland: low hills and two rows of round tree crowns', grounds: ['floor'], color: '#6f9a74',
  params: { seed: 1, height: 1, color: null },
  bands: p => [{ kind: 'smooth', height: .1, freq: 1.2 }, { kind: 'crowns', height: .1, freq: 1.1 }, { kind: 'crowns', height: .065, freq: 1.9, color: '#5a8a62' }] });
