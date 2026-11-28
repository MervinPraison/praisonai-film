"""Bars from the reviewer's labels, on a held-out split (lane calib, docs/gaps.md "Calibration").

    python3 tools/preqa/_calibrate.py [--dir out/calib]      (reads _calib_probe.py's FILM.json and _judge_probe.py's judge-FILM.json)

Each measure gives one number per labelled frame (bigger = worse). Positives: the reviewer's fault ranges of the rule's
class (a fault caught when any of its start, middle, end is over the bar). Negatives: the 47 ok frames, and every still
the review read that lies outside every fault of that class (the reviewer looked at it and did not flag this class).
Split by film: the bar is chosen on half the films (most faults caught with at most as many negatives flagged as the
current bar; ties: the bar furthest from both sides' nearest value, i.e. the middle of the gap) and reported on the
other half, then the halves swap. Nothing here changes a bar: it prints the table the docs quote."""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
import labels as L  # noqa: E402

HALF_A = ["demo-cams", "demo-life", "demo-worlds", "street-corner"]
HALF_B = ["demo-chars", "demo-street", "miras-letter", "tea-time"]


def near(t, ts, d=.06):
    return any(abs(t - x) < d for x in ts)


def frames(lab, rule, cls=None, pad=.3):
    """-> positives [(fault index, [t, ...])], negatives [t] (ok frames + stills outside every fault naming the rule)."""
    fs = [f for f in lab.get("faults") or [] if rule in f["rules"] or (cls and f["class"] in cls)]
    allf = fs
    pos = [(i, sorted({f["t0"], round((f["t0"] + f["t1"]) / 2, 3), f["t1"]})) for i, f in enumerate(fs)]
    neg = sorted(set(lab.get("ok") or []) | {t for t in lab.get("stills") or []
                                              if all(t < f["t0"] - pad or t > f["t1"] + pad for f in allf)})
    return pos, neg, set(lab.get("ok") or [])


def score(vals, bar):
    """vals: {'pos': [[v, ...] per fault], 'neg': [v], 'ok': [v]} -> caught, false alarms (neg), ok flagged."""
    c = sum(any(v is not None and v > bar for v in vs) for vs in vals["pos"])
    fa = sum(v is not None and v > bar for v in vals["neg"])
    ok = sum(v is not None and v > bar for v in vals["ok"])
    return c, fa, ok


def choose(vals, fa_cap):
    """The bar catching the most faults with at most fa_cap false alarms (negatives over it); among equal catches the
    middle of the gap."""
    cand = sorted({v for vs in vals["pos"] for v in vs if v is not None} | {v for v in vals["neg"] if v is not None})
    best = None
    for i in range(len(cand)):
        lo = cand[i]
        hi = cand[i + 1] if i + 1 < len(cand) else lo + .1
        b = (lo + hi) / 2
        c, fa, _ = score(vals, b)
        if fa <= fa_cap and (best is None or c > best[1] or (c == best[1] and False)):
            best = (b, c, fa)
    return best


def collect(dirp, measure, rule, cls=None, prefix=""):
    """{film: vals} from the probe files: measure(row_at_t) -> number or None."""
    labs = L.load()
    out = {}
    for film, lab in labs.items():
        p = dirp / f"{prefix}{film}.json"
        if not p.is_file():
            continue
        d = json.loads(p.read_text())
        rows = d.get("at") or {str(r["t"]): r for r in d.get("rows") or []}
        cut = d.get("cut") or []
        ref = None
        if prefix and os.environ.get("CALIB_SAME"):    # judge rows: only frames whose camera is the one the reviewer saw
            rp = Path(os.environ["CALIB_SAME"]) / f"{film}.json"
            ref = json.loads(rp.read_text())["at"] if rp.is_file() else {}
            rows = {k: v for k, v in rows.items() if (ref.get(k) or {}).get("now", {}).get("cam") == v.get("camera")}

        def at(t):
            k = min(rows, key=lambda x: abs(float(x) - t), default=None)
            r = rows[k] if k is not None and abs(float(k) - t) < .06 else None
            if r is not None and cut:                   # the shot's idiom (a rule's when(): back_of_head skips establish)
                s = next((s for s in cut if s["t0"] <= t < s["t1"]), cut[-1])
                r["_idiom"] = s.get("idiom")
                r["_subject"] = [x for x in (s.get("subject") or "").split(" + ") if x]
            return r
        pos, neg, ok = frames(lab, rule, cls)
        out[film] = {"pos": [[measure(at(t), film, t) for t in ts] for _, ts in pos],
                     "neg": [measure(at(t), film, t) for t in neg if t not in ok],
                     "ok": [measure(at(t), film, t) for t in ok]}
    return out


def merge(per, films):
    v = {"pos": [], "neg": [], "ok": []}
    for f in films:
        if f in per:
            for k in v:
                v[k] += per[f][k]
    return v


def report(name, per, bar_now, fa_cap_frac=None):
    allv = merge(per, list(per))
    c, fa, ok = score(allv, bar_now)
    n = len(allv["pos"])
    print(f"\n{name}: {n} labelled faults, {len(allv['neg'])} still negatives, {len(allv['ok'])} ok frames")
    print(f"  current bar {bar_now}: caught {c}/{n}, stills flagged {fa}/{len(allv['neg'])}, ok flagged {ok}/{len(allv['ok'])}")
    for cal, test in ((HALF_A, HALF_B), (HALF_B, HALF_A)):
        cv, tv = merge(per, cal), merge(per, test)
        c0, fa0, ok0 = score(cv, bar_now)
        best = choose({"pos": cv["pos"], "neg": cv["neg"] + cv["ok"], "ok": []}, fa0 + ok0)
        if not best:
            print("  no bar"); continue
        b = best[0]
        tc, tfa, tok = score(tv, b)
        tc0, tfa0, tok0 = score(tv, bar_now)
        print(f"  calibrate on {'A' if cal is HALF_A else 'B'}: bar {b:.3f} (cal caught {best[1]}/{len(cv['pos'])}, negatives {best[2]}/{len(cv['neg']) + len(cv['ok'])}); "
              f"held out: caught {tc}/{len(tv['pos'])} (now {tc0}), stills flagged {tfa}/{len(tv['neg'])} (now {tfa0}), ok flagged {tok}/{len(tv['ok'])} (now {tok0})")
    return allv


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", type=Path, default=ROOT / "out" / "calib")
    a = ap.parse_args(argv)
    import _calib_measures as M
    for name, kw in M.MEASURES.items():
        per = collect(a.dir, kw["measure"], kw["rule"], kw.get("cls"), kw.get("prefix", ""))
        report(name, per, kw["bar"])


if __name__ == "__main__":
    main()
