"""determinism (film): the same frame-time must give the same frame. Three ways, any difference > 0 is flagged:
(1) the same time drawn twice in one page (seek away and back; the pixels at a quarter size), at each shot's middle;
(2) a second page load of the same film: every camera (yaw, pitch, centre, elevation) and every actor's pose on a
0.25 s grid; (3) the film with its automatic cut's cameras turned down (edits.NAME.exclude, as the measured edit
does): the named cameras and poses must not move (demo-cams' sam_ots moved by 4e-14 at 14.75 s, cams2-reach2)."""
import hashlib
import json

FACTS_JS = """() => { const C = window.__COMPILED, W = C.world; const ts = []; for (let t = 0; t < W.duration; t += .25) ts.push(t);
  return JSON.stringify({ts, poses: Object.keys(W.actors).map(id => [id, ts.map(t => { const q = W.pose(id, t); return [q.x, q.y, q.h, q.off ? 1 : 0, q.fade == null ? -1 : q.fade]; })]),
    cams: Object.entries(C.cams).filter(([n, c]) => !c.auto).map(([n, c]) => [n, ts.map(t => { const v = c.at(t); return [v.yaw, v.pitch, ...v.c, v.e]; })])}); }"""


def _facts(pc, spec):
    film = pc.ctx.pre()[0]
    with pc.fm.Page(pc.fm.page_html("det", pc.fm.plugin_files(film.plugins), film.library, spec, True), (480, 270)) as p:
        return json.loads(p.pg.evaluate(FACTS_JS))


def _diff(a, b, label, film):
    out = []
    for kind in ("cams", "poses"):
        for (n, xs), (_, ys) in zip(a[kind], b[kind]):
            worst, at = 0.0, None
            for j, (x, y) in enumerate(zip(xs, ys)):
                d = max((abs(u - v) for u, v in zip(x, y) if u is not None and v is not None), default=0.0)
                if d > worst:
                    worst, at = d, a["ts"][j]
            if worst > 0:
                out.append(dict(rule="determinism", gap="D", severity="error", time_s=at, shot=n, measured=worst, bar=0, fix="engine",
                                what=f"{label}: {kind[:-1]} {n} differs by {worst:.3g} (first worst at {at:.2f} s)"))
    return out


def run(pc):
    out = []
    film, spec, probs, ex = pc.ctx.post()
    if probs and not ex:
        return [dict(rule="determinism", severity="warn", fix="restage", what="not measured: the film has check problems")]
    pg = pc.ctx.page()
    shots = ex.get("cut") or next(iter(ex.values()), [])
    edit = "cut" if "cut" in ex else next(iter(ex), "cut")
    for s in shots:
        t = round((s["t0"] + s["t1"]) / 2, 3)
        pg.evaluate("([n, t]) => window.__seek(n, t)", [edit, t])
        a = hashlib.sha256(pg.screenshot()).hexdigest()
        pg.evaluate("([n, t]) => window.__seek(n, t)", [edit, 0 if t > 1 else film.duration - .1])
        pg.evaluate("([n, t]) => window.__seek(n, t)", [edit, t])
        b = hashlib.sha256(pg.screenshot()).hexdigest()
        if a != b:
            out.append(dict(rule="determinism", gap="D", severity="error", time_s=t, shot=f"{edit}:{s['camera']}", measured=1, bar=0, fix="engine",
                            what=f"the frame at {t:.2f} s ({s['camera']}) differs when drawn a second time (seek away and back)"))
    pre_spec = pc.ctx.pre()[1]
    base = _facts(pc, pre_spec)
    out += _diff(base, _facts(pc, pre_spec), "a second page load", pc.film)
    turned = json.loads(json.dumps(pre_spec))
    auto = {n: e for n, e in (turned.get("edits") or {"cut": "auto"}).items() if not isinstance(e, list)}
    turned["edits"] = dict(turned.get("edits") or {"cut": "auto"})
    for n, e in auto.items():
        e = turned["edits"][n] = dict(e) if isinstance(e, dict) else {"auto": True}
        for r in ex.get(n, []):
            if r.get("pinned") or r.get("idiom") == "establish":
                continue
            e.setdefault("exclude", {}).setdefault(f"{r['t0']:.2f}", []).extend([r["camera"], *(r.get("alternates") or [])])
    if auto:
        out += _diff(base, _facts(pc, turned), "the automatic cut's cameras turned down", pc.film)
    pc.data["determinism"] = {"shots": len(shots), "flagged": len(out)}
    return out
