/* backdrop: sea. A far headland and the open sea: a level band with a bright line where it meets the sky. */
PM.define('backdrop', 'sea', { doc: 'the sea under a far headland', grounds: ['sand'], color: '#6fa3c4',
  params: { seed: 1, height: 1, color: null },
  bands: p => [{ kind: 'smooth', height: .09, freq: 1.6, color: '#8fa39a' }, { kind: 'flat', height: .03, color: '#5f97bd' }] });
