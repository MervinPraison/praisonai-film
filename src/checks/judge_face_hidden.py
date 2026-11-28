"""check: judge_face_hidden (tier judge, docs/gaps.md PJ1). A speaking or listening person's face must be SEEN: on the
id pass (bin/film_judge.py) the face's features (eyes, brows, mouth: CAST.face) are counted as drawn in the frame
against what a face of that size shows from the front. Under BAR of it is a fault, whatever hides it: a prop, a hat's
brim, another body (counted in front of it), or the head turned away (the features are not drawn at all).

Judged at each still on the shot's subjects (the measured cut's subject; else whoever is speaking; else every person),
while a line is being said, on faces at least MIN_H px tall in the id pass (a smaller face is judge_subject_small's).
FRONT is the feature pixels per head pixel of a face seen from the front (calibrated on the bundled films). In an
over-the-shoulder shot only the speaker is judged: the listener's back is the shot."""
NAME = "judge_face_hidden"
KIND = "check"
TIER = "judge"
DOC = "a speaking or listening person's face is seen (features on screen, not covered or turned away)"
BAR = .35
FRONT = .1
MIN_H = 9


def measure(jc, fr, aid):
    """-> (seen share of a front face, drawn share, what covers it most or None) or None when not judged."""
    J = jc.J
    f = fr.face_box(aid)
    i = fr.idx(aid)
    if not f or not f.get("person") or not f.get("faceIn") or i is None:
        return None
    x0, y0, x1, y1 = f["box"]
    if y1 - y0 < MIN_H:
        return None
    # what a face of this head shows from the front: FRONT of the head's own pixels (the actor drawn alone, in its face
    # box grown by 40%; a profile's face box is a sliver, the head is not)
    g = int(.4 * max(x1 - x0, y1 - y0))
    m = fr.mask(aid, inside=False)
    head = J.count(m.crop((max(0, x0 - g), max(0, y0 - g), x1 + g, y1 + g))) if m is not None else 0
    exp = FRONT * max(head, 1)
    own = J.both(J.eq(fr.faces_ids, i), fr.inside)
    ref = J.count(own)
    seen = J.both(J.eq(fr.full, i), fr.face, fr.inside)
    vis = J.count(seen)
    cover = None
    hid = J.minus(own, seen)
    if J.count(hid) > .3 * max(ref, 1):
        h = J.hist(fr.full, hid)
        if h:
            k = max(h, key=h.get)
            cover = "own hair or hat" if k == i else fr.key(k)
    return vis / max(ref, exp, 1), ref / max(exp, 1), cover


def run(jc):
    out, seen = [], set()
    for t in jc.times():
        fr = jc.frame(t)
        if not fr.info["says"]:
            continue
        s0 = jc.shot_at(t) or {}
        ots = "over_shoulder" in str(s0.get("camera", ""))
        for aid in jc.subjects(t, fr):
            if ots and aid not in fr.info["says"]:
                continue                          # the listener's shoulder of an over-the-shoulder shot is meant to be a back
            m = measure(jc, fr, aid)
            if m is None or aid in seen:
                continue
            s, drawn, cover = m
            if s < BAR:
                seen.add(aid)
                why = "turned away" if drawn < BAR else f"covered by {cover}" if cover else "hidden"
                out.append(f"{aid}'s face at {t:.2f} s: {s:.0%} seen ({why}; at least {BAR:.0%})")
    return out
