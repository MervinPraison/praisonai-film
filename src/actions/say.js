/* say: a line of dialogue in a speech bubble (and the captions); the speaker talks and looks at `to:`. */
PM.define('action', 'say', {
  doc: 'say a line (text:) in a speech bubble, looking at to: (an actor), with a mood: (happy, neutral, sad, surprised; mood_in: seconds to blend into it, life mood), optional voice: or pre-recorded audio: file; dur defaults to the reading time (or real audio length when audio: is enabled)',
  params: { text: '', to: null, dur: null, mood: null, mood_in: null, voice: null, audio: null },
  types: { text: 'string', to: 'place', dur: 'number', mood: 'mood', mood_in: 'number', voice: 'string', audio: 'string' },
  needs: ['text'],
  plan(s, W){
    const text = String(s.text), words = text.trim().split(/\s+/).filter(Boolean).length;
    if (!words) throw new Error('say needs text: (the line, in quotes)');
    const dur = s.dur || Math.max(1.8, .4 * words + 1.0);
    if (s.mood_in != null && !(s.mood_in >= 0 && s.mood_in <= dur)) throw new Error(`mood_in: seconds to blend into the mood, 0 to the line's ${dur.toFixed(1)} s (got ${s.mood_in})`);
    let h1 = null;
    if (s.to != null && !((W.pose.sit || 0) > .5)){ const pt = W.focus(s.to, W.start); h1 = PM.film.headingTo(W.pose, pt); }   // seated: the head turns to them (lookAt), the body stays on the seat
    // the name a far bubble's tag (and a caption) shows: the cast's name:, else the id with a capital (demo-chars r2: "mira")
    const name = (W.actor.spec && W.actor.spec.name) || (W.who.charAt(0).toUpperCase() + W.who.slice(1));
    W.lines.push({ who: W.who, name, text, t0: W.start, t1: W.start + dur, to: s.to });
    return { dur, h0: W.pose.h, h1, to: s.to, look0: W.pose.lookAt, mood: s.mood, mood0: W.pose.mood, mood_in: s.mood_in };
  },
  apply(p, u, pose, F){
    if (p.mood) pose.mood = u < p.dur ? p.mood : p.mood0;
    pose.talk = PM.film.env(u, p.dur, .2, .3) * (.55 + .45 * Math.abs(Math.sin(F.t * 9)));
    if (p.h1 != null) pose.h = p.dh != null ? p.h0 + p.dh * ease(clamp(u / .5)) : PM.film.angLerp(p.h0, p.h1, ease(clamp(u / .5)));   // dh: turn_front's way round
    // lookPt: a staging standard turned the line to the front (src/standards/speaker_facing.js)
    if (p.listen && PM.has('standard', 'listener_open')) PM.get('standard', 'listener_open').look(F, p.listen, p.dur);   // the listener's cheat (src/standards/listener_open.js)
    pose.lookAt = u < p.dur && p.lookPt ? p.lookPt : u < p.dur && p.to != null ? PM.film.livePoint(F, String(p.to).includes('.') ? p.to : p.to + '.head') : p.look0;
  },
});
