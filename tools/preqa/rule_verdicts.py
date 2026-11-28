"""rule_verdicts (film): every rule plugin (src/rules, PM.list('rule')) measured on every shot of every automatic edit
of the film, exactly as tests/test_rules_g.py does (the rule's world measure `at` at the shot's start + 0.25 s,
middle and end - 0.25 s; a fault found at `need` of them: 1 for action_seen, else 2; last_shot_medium: the last shot,
its middle and end, with the shot's subject). One error per shot fault. pc.data["rule_verdicts"] keeps every shot's
verdict (and empty_frame's measured share at each time) for stale_xfail and the G4 calibration."""

WHEN_JS = """([rule, s]) => { const R = PM.get('rule', rule); if (!R.when) return true;
  try { return !!R.when({ W: window.__COMPILED.world, s, ts: [] }); } catch (e) { return true; } }"""
AT_JS = """([rule, cam, t, who, idiom]) => { const C = window.__COMPILED, W = C.world, film = PM.film, c = window.__film.camAt(cam, t), R = PM.get('rule', rule);
  if (!R.at) return {none: true};
  const seen = film.inView(c, vb => Object.keys(W.actors).filter(id => { const q = W.pose(id, t); if (q.off) return false;
    const r = film.bodyRect(W, id, t); return r[2] > vb[0] && r[0] < vb[0] + vb[2] && r[3] > vb[1] && r[1] < vb[1] + vb[3]; }));
  const cc = (C.cams || {})[cam] || ((window.__film.cfg || {}).cameras || {})[cam] || {}, ots = (cc.preset || (cc.spec || {}).preset) === 'over_shoulder';
  const hd = new Set(typeof cc.hide === 'function' ? cc.hide(t) : (cc.hide || []));
  const built = PM.autoEdit.builtAt(t).filter(b => !hd.has(b.inst.id));
  // back_of_head and edge_crop as the edit judges them: the shot's subjects at any time (cal2), hidden props left out (cams2),
  // and an over-the-shoulder camera's shoulder let off
  const cwho = [].concat(cc.who || (cc.spec || {}).who || []), subj = [...(String(who || '').split(' + ').filter(Boolean)), ...(ots ? [] : cwho)];
  const skip = ots ? [...cwho, ...((cc.spec || {}).over || [])] : [];
  const why = rule === 'last_shot_medium' ? R.at(W, t, null, null, c, String(who || '').split(' + ')[0] || null) : rule === 'action_seen' ? R.at(W, t, built, seen, c, idiom)
    : rule === 'back_of_head' ? R.at(W, t, built, seen, c, null, ots ? cwho : [], subj) : rule === 'edge_crop' ? R.at(W, t, built, seen, c, skip) : R.at(W, t, built, seen, c);
  return {why, share: R.share ? R.share(W, t, built, c) : null, bar: R.bar != null ? R.bar : null}; }"""
# one round trip per shot: every rule at every time (was one evaluate per rule x time: the profile in docs/gaps.md P)
SHOT_JS = """([rules, cam, ts, lastTs, who, s]) => { const out = {};
  const one = """ + AT_JS + """;
  for (const rule of rules){ const R = PM.get('rule', rule);
    let when = true; if (R.when){ try { when = !!R.when({ W: window.__COMPILED.world, s, ts: [] }); } catch (e) { when = true; } }
    const tt = rule === 'last_shot_medium' ? lastTs : ts; if (!tt) continue;
    out[rule] = { when, at: tt.map(t => one([rule, cam, t, who, s && s.idiom])) }; }
  return out; }"""
NEED = {"action_seen": 1}
FIX = {"empty_frame": "rule-calibration"}


def times(s):
    return [t for t in (s["t0"] + .25, (s["t0"] + s["t1"]) / 2, s["t1"] - .25) if s["t0"] <= t < s["t1"]]


def run(pc):
    film, spec, probs, ex = pc.ctx.post()
    if probs and not ex:
        return [dict(rule="rule_verdicts", severity="error", fix="restage", what=f"not measured: the film has {len(probs)} check problem(s)")]
    pg = pc.ctx.page()
    rules = pg.evaluate("() => PM.list('rule').filter(n => PM.get('rule', n).at)")   # the rules with a world measure: the edit's picture rules (src/rules, mod5 M5) judge a camera only
    out, data = [], {"rules": rules, "edits": {}}
    for edit, shots in ex.items():
        rows = []
        for i, s in enumerate(shots):
            who = s.get("subject") or None   # every subject ("a + b"): back_of_head judges each (cal2)
            last = i == len(shots) - 1
            lastTs = [(s["t0"] + s["t1"]) / 2, s["t1"] - .25] if last else None
            got = pg.evaluate(SHOT_JS, [rules, s["camera"], times(s), lastTs, who,
                                        {"t0": s["t0"], "t1": s["t1"], "idiom": s.get("idiom"), "who": who}])
            for rule in rules:
                if rule not in got:
                    continue
                ts = lastTs if rule == "last_shot_medium" else times(s)
                hits, shares, bar, none = {}, [], None, False
                for r in got[rule]["at"]:
                    if r.get("none"):
                        none = True
                        break
                    for w in r["why"]:
                        hits[w] = hits.get(w, 0) + 1
                    if r["share"] is not None:
                        shares.append(round(r["share"], 4))
                    bar = r["bar"]
                if none:
                    continue
                judged = got[rule]["when"]
                need = 2 if rule == "last_shot_medium" else min(NEED.get(rule, 2), len(ts))
                bad = [w for w, n in hits.items() if n >= need]
                if rule == "last_shot_medium":         # as the test: two hits at its two times, whatever their words
                    bad = list(hits)[:1] if sum(hits.values()) >= 2 else []
                rows.append({"t0": round(s["t0"], 2), "t1": round(s["t1"], 2), "camera": s["camera"], "idiom": s.get("idiom"),
                             "rule": rule, "ts": [round(t, 3) for t in ts], "bad": bad, "shares": shares or None,
                             "when": judged})
                for w in (bad if judged else []):         # the edit asks the rule only where its when() holds (edge_crop: not the opening)
                    out.append(dict(rule=rule, gap="G", severity="info" if s.get("exact") else "error", time_s=s["t0"], shot=f"{edit}:{s['camera']}",
                                    measured=max(shares) if shares else None, bar=bar, fix=FIX.get(rule, "restage"),
                                    what=f"edit {edit}, shot {s['t0']:.2f}-{s['t1']:.2f} s ({s['camera']}, {s.get('idiom') or 'shot'}): {w}"
                                    + (" (exact pin: the author's camera, fault accepted; docs/gaps.md R11b)" if s.get("exact") else "")))
        data["edits"][edit] = rows
    for rule in rules:
        if not any(r["rule"] == rule for rows in data["edits"].values() for r in rows):
            out.append(dict(rule=rule, severity="info", fix="modularity",
                            what=f"rule {rule} has no world measure (at): judged only inside the edit, not measurable per shot"))
    pc.data["rule_verdicts"] = data
    return out
