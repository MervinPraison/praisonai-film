/* life 'breathe': the chest rises and falls a little (pose.breathe -1..1 times amount; the biped's torso honours it). */
PM.define('life', 'breathe', {
  doc: 'breathing: the chest rises and falls (amount 0..1; a breath every `every` seconds, its phase seeded per actor)',
  params: { amount: .3, every: 3.6 },
  types: { amount: 'number', every: 'number' },
  scalar: 'amount',
  prepare(c, A){
    if (!(c.amount >= 0 && c.amount <= 1)) throw new Error(`amount: 0..1 (got ${c.amount})`);
    if (!(c.every >= 1)) throw new Error(`every: seconds per breath, at least 1 (got ${c.every})`);
    return { a: c.amount, w: 2 * Math.PI / c.every, ph: 2 * Math.PI * A.hash(A.id + ':breathe', 0) };
  },
  apply(s, pose, t){ pose.breathe = s.a * Math.sin(s.w * t + s.ph); },
});
