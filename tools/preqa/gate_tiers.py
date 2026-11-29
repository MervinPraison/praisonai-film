"""gate_tiers (film): every gate tier (src/checks/_tiers.yaml: G0 lint, G1 simulation, G2 per-shot geometry, G3
keyframe stills) run in full on every edit of the film. The gate itself stops at the first tier with a problem; here
every tier runs, so every problem is known before any render. A tier that cannot run (G0 failed: no page) says so."""
import re
import time

TIME = re.compile(r"\bat (\d+(?:\.\d+)?) ?s\b|(\d+(?:\.\d+)?)-\d+(?:\.\d+)? ?s\b")
FIX = {"G0": "restage", "G1": "restage", "G2": "restage", "G3": "restage"}


def run(pc):
    ctx, gate = pc.ctx, pc.gate
    ctx.checks = gate.load_checks(pc.fm, pc.fm.Film(pc.path))
    rows, out, secs = gate.tiers(ctx.checks), [], {}
    lint_failed, calls = False, {}
    for r in rows:
        if r["tier"] == "frame":
            continue
        if lint_failed and r["tier"] != "G0":
            out.append(dict(rule=r["name"], gap=r["tier"], severity="error", fix="restage",
                            what=f"{r['tier']} {r['name']} not run: G0 lint failed (no compiled page)"))
            continue
        t0, c0 = time.monotonic(), dict(getattr(pc, "calls", {}))
        edits = [None]
        if r.get("per_edit"):
            edits = list(ctx.post()[0].edits or {}) or ["cut"]
        for e in edits:
            if e:
                ctx.edit = e
            for n in r["checks"]:
                try:
                    got = ctx.checks[n].run(ctx) or []
                except Exception as ex:
                    got = [f"check failed: {type(ex).__name__}: {ex}"]
                for m in got:
                    tm = TIME.search(m)
                    t = float(tm.group(1) or tm.group(2)) if tm else None
                    out.append(dict(rule=n, gap=r["tier"], severity="error", time_s=t, shot=e, fix=FIX.get(r["tier"], "restage"),
                                    what=m if (not e or m.startswith(f"edit {e} ")) else f"edit {e}: {m}"))
                    if r["tier"] == "G0":
                        lint_failed = True
        secs[r["tier"]] = round(time.monotonic() - t0, 1)
        calls[r["tier"]] = {k: v - c0.get(k, 0) for k, v in getattr(pc, "calls", {}).items() if v - c0.get(k, 0)}
        if getattr(pc.args, "fast", False) and any(o["gap"] == r["tier"] for o in out):
            pc.stop = f"{r['tier']} {r['name']}"     # --fast: stop at the first tier with a problem, as bin/film gate does
            break
    ctx.edit = "cut"
    pc.data["gate_tiers"] = {"seconds": secs, "calls": calls}
    return out
