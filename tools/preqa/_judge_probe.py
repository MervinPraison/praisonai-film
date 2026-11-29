"""Calibration probe for the judge checks (lane calib, docs/gaps.md "Calibration"): the RAW measure of each judge check
(src/checks/judge_*.py) at the reviewer's labelled times and at every still the review read (tests/labels), on the
automatic cut's camera, with no bar applied, so the bars can be set from the labels on a held-out split
(tools/preqa/_calibrate.py).

    python3 tools/preqa/_judge_probe.py FILM [FILM ...] --out out/calib/     (out/calib/judge-<film>.json)
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sys
from importlib.machinery import SourceFileLoader
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(0, str(ROOT / "bin"))
import labels as L  # noqa: E402


def raw(jc, checks, t):
    fr = jc.frame(t)
    J = jc.J
    fh, ec, dt, ss = (checks[n] for n in ("judge_face_hidden", "judge_edge_cut", "judge_draw_through", "judge_subject_small"))
    s0 = jc.shot_at(t) or {}
    ots = "over_shoulder" in str(s0.get("camera", ""))
    out = {"t": t, "camera": s0.get("camera"), "says": fr.info["says"], "ots": ots, "first": s0.get("t0") == 0}
    faces = []
    for aid in jc.subjects(t, fr):
        m = fh.measure(jc, fr, aid)
        if m:
            faces.append({"id": aid, "seen": round(m[0], 3), "drawn": round(m[1], 3), "says": aid in fr.info["says"]})
    out["face_hidden"] = faces
    out["edge_heads"] = [[a, round(s, 3)] for a, s in ec.heads(jc, fr)]
    out["edge_props"] = [[k, round(s, 3), max(side, key=side.get)] for k, s, side in ec.props(jc, fr)]
    # draw-through without its bars: every body-prop overlap (share of the body, the lesser of who shows in front) and
    # every body pair (screen overlap of the smaller, ground gap over the taller's height)
    acts = {a["id"]: a for a in fr.info["actors"]}
    masks = {aid: fr.mask(aid) for aid in fr.solo}
    masks = {k: (m, J.count(m)) for k, m in masks.items() if m is not None}
    props, bodies = [], []
    for aid, (me, n) in masks.items():
        if n < 60:
            continue
        i = fr.idx(aid)
        for k, c in J.hist(fr.props, me).items():
            ov = J.both(me, J.eq(fr.props, k))
            shown = J.hist(fr.full, ov)
            tot = max(1, sum(shown.values()))
            props.append([aid, fr.key(k), fr.info["types"].get(fr.key(k)), round(c / n, 3),
                          round(min(shown.get(i, 0) / tot, shown.get(k, 0) / tot), 3)])
        for bid, (other, nb) in masks.items():
            if bid <= aid or nb < 60:
                continue
            ov = J.count(J.both(me, other))
            A, B = acts[aid], acts[bid]
            bodies.append([aid, bid, round(ov / min(n, nb), 3), round(math.hypot(A["x"] - B["x"], A["y"] - B["y"]) / max(A["H"], B["H"]), 3)])
    out["draw_props"], out["draw_bodies"] = props, bodies
    x0, y0, x1, y1 = fr.rect
    hs = []
    for aid in jc.subjects(t, fr):
        m = fr.mask(aid)
        r = m and J.rows(m)
        if r:
            hs.append([aid, round((r[1] - r[0]) / (y1 - y0), 3)])
    drawn = J.count(J.both(fr.full.point(lambda v: 255 if v else 0), fr.inside))
    out["small"] = {"heights": hs, "empty": round(1 - drawn / fr.frame_px, 3)}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("films", nargs="+")
    ap.add_argument("--out", type=Path, default=ROOT / "out" / "calib")
    a = ap.parse_args(argv)
    import film_gate as gate
    import film_judge as FJ
    loader = SourceFileLoader("film_cli_jprobe", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_cli_jprobe", loader)
    fm = importlib.util.module_from_spec(spec)
    loader.exec_module(fm)
    a.out.mkdir(parents=True, exist_ok=True)
    labs = L.load()
    for name in a.films:
        lab = labs.get(name) or {}
        ctx = gate.Ctx(fm, ROOT / "films" / f"{name}.yaml", "cut")
        try:
            checks = dict(FJ.judge_checks(fm))
            jc = FJ.JudgeCtx(ctx)
            ctx.edit = "cut"
            times = set(lab.get("ok") or []) | set(lab.get("stills") or [])
            for f in lab.get("faults") or []:
                times |= {f["t0"], round((f["t0"] + f["t1"]) / 2, 3), f["t1"]}
            dur = max((s["t1"] for s in ctx.shots()), default=None)
            rows = []
            for t in sorted(times):
                tt = min(t, dur - .02) if dur else t
                try:
                    rows.append(raw(jc, checks, tt))
                except Exception as e:           # a still that cannot be drawn is a row that says so, never a pass
                    rows.append({"t": tt, "error": f"{type(e).__name__}: {e}"})
            (a.out / f"judge-{name}.json").write_text(json.dumps({"film": name, "rows": rows}, indent=1))
            print(name, "ok", len(rows), flush=True)
        finally:
            ctx.close()


if __name__ == "__main__":
    main()
