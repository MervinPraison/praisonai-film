/* gate fixture: speech bubbles drawn without their tails (and without naming the speaker): bubble_tail must catch it. */
(function(){
  let seek = null;
  Object.defineProperty(window, '__seek', { configurable: true, set(f){ seek = f; },
    get(){ return seek && ((n, t) => { const d = seek(n, t); document.querySelectorAll('#pm-over .pm-tail').forEach(e => e.remove()); return d; }); } });
})();
