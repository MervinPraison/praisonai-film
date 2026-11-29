"""check: judge_edge_cut (tier judge, docs/gaps.md PJ2). A head, or a major prop, cut by the frame edge, counted on the
id pass (bin/film_judge.py: the view is drawn zoomed out, so what the frame cuts off is drawn round it). A head (the
actor drawn alone, inside its face box grown by half) is cut when HEAD_LO-HEAD_HI of its pixels are in the frame; a
prop showing at least PROP_MIN of the frame, when PROP_LO-PROP_HI of its visible pixels are in the frame and the rest
lies past the left, right or bottom edge; a prop filling more than BACKDROP of the frame is the backdrop. The shoulder of an over-the-shoulder shot is meant to be cut."""
NAME = "judge_edge_cut"
KIND = "check"
TIER = "judge"
DOC = "no head or major prop cut by the frame edge (counted on the drawn pixels)"
HEAD_LO, HEAD_HI = .15, .85
PROP_MIN, PROP_LO, PROP_HI = .04, .2, .8
SET_PIECES = {"house", "room"}   # the set's walls: cut by the frame like the ground is
BACKDROP = .35             # a prop covering more of the frame than this is the backdrop (a house wall, a counter run)


def heads(jc, fr):
    J = jc.J
    out = []
    for f in fr.info["faces"]:
        if f.get("shoulder") or f["id"] not in fr.solo:
            continue
        m = fr.mask(f["id"], inside=False)
        if m is None:
            continue
        x0, y0, x1, y1 = f["box"]
        g = max(x1 - x0, y1 - y0) // 2 + 2
        box = (max(0, x0 - g), max(0, y0 - g), max(0, x1 + g), max(0, y1 + g))
        hm = m.crop(box)
        n = J.count(hm)
        if n >= 20:
            out.append((f["id"], J.count(J.both(hm, fr.inside.crop(box))) / n))
    return out


def props(jc, fr):
    J = jc.J
    x0, y0, x1, y1 = fr.rect
    W, H = fr.full.size
    out = []
    for k, c in enumerate(fr.full.histogram()):
        key = fr.key(k)
        if not k or not c or key is None or key in fr.solo:
            continue
        m = J.eq(fr.full, k)
        inn = J.count(J.both(m, fr.inside))
        if inn < PROP_MIN * fr.frame_px or inn > BACKDROP * fr.frame_px or fr.info["types"].get(key) in SET_PIECES:
            continue
        side = {"left": J.count(m.crop((0, 0, x0, H))), "right": J.count(m.crop((x1, 0, W, H))),
                "bottom": J.count(m.crop((0, y1, W, H))), "top": J.count(m.crop((0, 0, W, y0)))}
        out.append((key, inn / c, side))
    return out


def run(jc):
    out, seen = [], set()
    for t in jc.times():
        fr = jc.frame(t)
        for aid, s in heads(jc, fr):
            if HEAD_LO < s < HEAD_HI and aid not in seen:
                seen.add(aid)
                out.append(f"{aid}'s head cut by the frame edge at {t:.2f} s ({s:.0%} in the frame)")
        for key, s, side in props(jc, fr):
            worst = max(side, key=side.get)
            if PROP_LO < s < PROP_HI and worst != "top" and key not in seen:
                seen.add(key)
                out.append(f"{key} cut by the {worst} edge at {t:.2f} s ({s:.0%} of it in the frame)")
    return out
