"""label_verdicts (film): every rule plugin and every frame check (src/checks tier `frame`: cut_by_frame_edge,
face_hidden, steam_over_actor) at the reviewer's labelled times (tests/labels/<film>.yaml: a fault's start, middle and
end; each ok frame), on the camera the automatic cut has at that time. No issues of its own: pc.data feeds
rule_agreement. The labels come from an older render (their source), so a restaged film's shot may differ: the row
keeps the camera judged."""
import sys
from pathlib import Path

from rule_verdicts import SHOT_JS


CALIB_JS = """([cam, t]) => { const C = window.__COMPILED, R = PM.get('rule', 'empty_frame'); if (!R || !R.calib) return null;
  const cc = (C.cams || {})[cam] || {}, hd = new Set(typeof cc.hide === 'function' ? cc.hide(t) : (cc.hide || []));
  return R.calib(C.world, t, PM.autoEdit.builtAt(t).filter(b => !hd.has(b.inst.id)), window.__film.camAt(cam, t)); }"""


def _shot(shots, t):
    return next((s for s in shots if s["t0"] <= t < s["t1"]), shots[-1] if shots else None)


def run(pc):
    sys.path.insert(0, str(Path(__file__).parent))
    import labels as L
    lab = L.load().get(pc.film)
    if not lab:
        return []
    film, spec, probs, ex = pc.ctx.post()
    shots = ex.get("cut") or next(iter(ex.values()), [])
    if not shots:
        return []
    pg = pc.ctx.page()
    rules = pg.evaluate("() => PM.list('rule')")
    full = pc.ctx.full_page()

    def judge(t):
        s = _shot(shots, t)
        who = s.get("subject") or None   # every subject ("a + b"): back_of_head judges each (cal2)
        got, share = {}, None
        last = s is shots[-1]
        res = pg.evaluate(SHOT_JS, [rules, s["camera"], [t], [t] if last else None, who,
                                    {"t0": s["t0"], "t1": s["t1"], "idiom": s.get("idiom"), "who": who}])   # one round trip a time
        for rule, r in res.items():
            r = r["at"][0]
            if rule == "empty_frame" and not r.get("none"):
                share = r["share"]
            if not r.get("none") and r["why"]:
                got[rule] = r["why"]
        try:
            for f in pc.fm.picture_faults(full, "cut", t, (s.get("subject") or "").split(" + ")):
                key = "face_hidden" if "face hidden" in f else "cut_by_frame_edge" if "cut by" in f else "steam_over_actor" if "steam" in f else "frame"
                got.setdefault(key, []).append(f)
        except Exception as e:          # the frame measure needs the full page; say so, never a silent pass
            got.setdefault("_error", []).append(f"{type(e).__name__}: {e}")
        calib = pg.evaluate(CALIB_JS, [s["camera"], t])     # empty_frame's share at each [room, lead] (cal2)
        return {"t": round(t, 3), "camera": s["camera"], "idiom": s.get("idiom"), "flags": got, "empty_share": share, "empty_calib": calib}

    faults = []
    for f in lab.get("faults") or []:
        ts = sorted({f["t0"], (f["t0"] + f["t1"]) / 2, f["t1"]})
        faults.append(dict(f, judged=[judge(t) for t in ts]))
    memo = {}

    def judge1(t):
        return memo[t] if t in memo else memo.setdefault(t, judge(t))

    oks = [judge1(t) for t in lab.get("ok") or []]
    # every still of the round (labels --ok-from-stills): a negative for each rule no fault covering it names
    stills = [dict(judge1(t), in_faults=sorted({r for f in lab["faults"] if f["t0"] - .25 <= t <= f["t1"] + .25 for r in f["rules"]}))
              for t in lab.get("stills") or []]
    pc.data["label_verdicts"] = {"faults": faults, "ok": oks, "stills": stills, "source": lab.get("source")}
    return []
