"""check: judge_draw_through (tier judge, docs/gaps.md PJ3). Two bodies, or a body and a prop, drawn into each other on
screen, counted on the id pass (bin/film_judge.py): an actor drawn alone against the frame (where the two overlap on
screen and which one shows there), the prop from the frame drawn without actors.

- a body and a prop: where they overlap (at least OVERLAP of the body), each shows in front over at least MIX of the
  overlap: the painter drew the prop partly before and partly after the body, so on screen the body goes through it
  (legs through a bench's slats, a pole through a seated person, a head in a planter). The seat someone sits on is
  judged too: a seated body is drawn on its seat, never through it.
- two bodies: they overlap over at least BODY of the smaller one, and the scene has them less than SLIVER of the
  taller one's height apart on the ground: one reads as standing inside the other.
"""
NAME = "judge_draw_through"
KIND = "check"
TIER = "judge"
DOC = "no body drawn through another body or a prop on screen"
OVERLAP, MIX = .04, .15
FRONT_MIN, FRONT_UPPER = .85, .15   # foreground prop drawn 100% across an actor's upper body (head + chest, docs/gaps.md WD8)
SET_PIECES = {"house", "room"}   # walls in many pieces: a body in front of one and behind another is a room
COVER = .4                # two bodies overlapping this much of the smaller read as one, whatever the depth
BODY, SLIVER = .12, .6


def pairs(jc, fr):
    import math
    J = jc.J
    out = []
    acts = {a["id"]: a for a in fr.info["actors"]}
    masks = {aid: fr.mask(aid) for aid in fr.solo}
    masks = {k: (m, J.count(m)) for k, m in masks.items() if m is not None}
    for aid, (me, n) in masks.items():
        if n < 60:
            continue
        i = fr.idx(aid)
        # props: where the body and the prop overlap (the prop's pixels from the no-actor pass), who shows in front
        for k, c in J.hist(fr.props, me).items():
            if c < OVERLAP * n:
                continue
            if fr.info["types"].get(fr.key(k)) in SET_PIECES:
                continue
            ov = J.both(me, J.eq(fr.props, k))
            shown = J.hist(fr.full, ov)
            tot = max(1, sum(shown.values()))
            a_front, p_front = shown.get(i, 0) / tot, shown.get(k, 0) / tot
            if min(a_front, p_front) >= MIX:
                out.append(("prop", aid, fr.key(k), c / n, min(a_front, p_front)))
            elif p_front >= FRONT_MIN:
                bb = me.getbbox()
                if bb and bb[3] - bb[1] >= 16:
                    box = (bb[0], bb[1], bb[2], bb[1] + (bb[3] - bb[1]) // 2)
                    up_n = J.count(me.crop(box))
                    if up_n >= 30:
                        up_ov = J.count(J.both(ov, J.eq(fr.full, k)).crop(box))
                        if up_ov >= FRONT_UPPER * up_n:
                            out.append(("prop_front", aid, fr.key(k), up_ov / up_n, p_front))
        # bodies
        for bid, (other, nb) in masks.items():
            if bid <= aid or nb < 60:
                continue
            ov = J.count(J.both(me, other))
            A, B = acts[aid], acts[bid]
            gap = math.hypot(A["x"] - B["x"], A["y"] - B["y"])
            h = max(A["H"], B["H"])
            if ov >= BODY * min(n, nb) and gap < SLIVER * h or ov >= COVER * min(n, nb):
                out.append(("body", aid, bid, ov / min(n, nb), gap / h))
    return out


def run(jc):
    out, seen = [], set()
    for t in jc.times():
        fr = jc.frame(t)
        for kind, a, b, ov, x in pairs(jc, fr):
            if (a, b) in seen:
                continue
            seen.add((a, b))
            if kind == "prop":
                out.append(f"{a} drawn through {b} at {t:.2f} s ({ov:.0%} of {a} overlaps it; each in front over {x:.0%} of that)")
            elif kind == "prop_front":
                out.append(f"{b} drawn in front of {a}'s upper body at {t:.2f} s ({ov:.0%} of upper body covered)")
            else:
                out.append(f"{a} and {b} drawn into each other at {t:.2f} s ({ov:.0%} overlap on screen, {x:.2f} heights apart)")
    return out
