"""judge (film): the screen-space judge (bin/film_judge.py, src/checks tier `judge`: face hidden, head or prop cut by the
edge, drawn through, subject small) on the automatic cut's keyframes, counted on id-pass stills; and at the reviewer's
labelled times (tests/labels/<film>.yaml) into pc.data["judge"] = {faults: [{t0, t1, class, flags}], ok: [{t, flags}]}
for scoring (docs/gaps.md PJ). One issue per problem, gap PJ."""
import re
import sys
from pathlib import Path


def run(pc):
    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root / "bin"))
    sys.path.insert(0, str(Path(__file__).parent))
    import film_judge as J
    import labels as L
    checks = J.judge_checks(pc.fm)
    jc = J.JudgeCtx(pc.ctx)
    pc.ctx.edit = "cut"
    out = []
    for n, m in checks:
        for msg in m.run(jc):
            t = re.search(r"at ([\d.]+) s", msg)
            out.append({"time_s": float(t.group(1)) if t else None, "rule": n, "gap": "PJ", "severity": "warn", "fix": "film",
                        "predictor": "judge", "what": msg})
    lab = L.load().get(pc.film) or {}

    def at(t):
        pc.ctx.judge_at = [t]
        return {n: m.run(jc) for n, m in checks}
    try:
        pc.data["judge"] = {"faults": [dict(f, flags=[at(t) for t in sorted({f["t0"], (f["t0"] + f["t1"]) / 2, f["t1"]})])
                                       for f in lab.get("faults") or []],
                            "ok": [{"t": t, "flags": at(t)} for t in lab.get("ok") or []]}
    finally:
        pc.ctx.judge_at = None
    return out
