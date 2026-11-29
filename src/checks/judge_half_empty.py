"""check: judge_half_empty (tier judge, docs/gaps.md WD10, P19). One whole half of the frame (left, right, top or
bottom) shows almost no actor and no standing prop, counted on the id pass (bin/film_judge.py): when at least
HALF_EMPTY of a half's pixels are empty (ground, sky and ground decals), the composition reads as half-empty
(street-corner two-shot with empty left half; tea-time top shot with empty top half). One fault per shot; the opening
establishing shot (t0 == 0) is not judged."""
NAME = "judge_half_empty"
KIND = "check"
TIER = "judge"
DOC = "no whole half of the frame (left, right, top or bottom) is nearly empty"
HALF_EMPTY = .95


def measure(jc, fr):
    """Return {side: empty_share} for left, right, top and bottom halves of fr.rect."""
    x0, y0, x1, y1 = fr.rect
    mx, my = (x0 + x1) // 2, (y0 + y1) // 2
    drawn_mask = fr.full.point(lambda v: 255 if v else 0)
    halves = {
        "left": (x0, y0, mx, y1),
        "right": (mx, y0, x1, y1),
        "top": (x0, y0, x1, my),
        "bottom": (x0, my, x1, y1),
    }
    out = {}
    for side, box in halves.items():
        bw, bh = max(1, box[2] - box[0]), max(1, box[3] - box[1])
        drawn = jc.J.count(drawn_mask.crop(box))
        out[side] = 1 - drawn / (bw * bh)
    return out


def run(jc):
    out, done = [], set()
    for t in jc.times():
        s = jc.shot_at(t)
        key = (s or {}).get("t0", t)
        if key in done or key == 0:
            continue
        shares = measure(jc, jc.frame(t))
        bad = [(side, sh) for side, sh in shares.items() if sh >= HALF_EMPTY]
        if bad:
            done.add(key)
            side, sh = max(bad, key=lambda x: x[1])
            out.append(f"at {t:.2f} s: {side} half {sh:.0%} empty (at most {HALF_EMPTY:.0%})")
    return out
