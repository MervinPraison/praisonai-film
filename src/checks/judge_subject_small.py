"""check: judge_subject_small (tier judge, docs/gaps.md PJ4). The shot's subject too small, or the frame mostly empty,
counted on the id pass (bin/film_judge.py): a subject (the measured cut's subject; else whoever speaks; else every
person) drawn in the frame is under MIN_H of the frame's height (its pixels' top to bottom), or more than EMPTY of the
frame's pixels show no actor and no standing prop (ground, sky and ground decals count as empty). One fault per shot;
the opening shot (the establishing wide) is not judged."""
NAME = "judge_subject_small"
KIND = "check"
TIER = "judge"
DOC = "the subject fills enough of the frame and the frame is not mostly empty"
MIN_H = .15
EMPTY = .85


def measure(jc, t, fr):
    J = jc.J
    x0, y0, x1, y1 = fr.rect
    small = []
    for aid in jc.subjects(t, fr):
        m = fr.mask(aid)
        r = m and J.rows(m)
        if r and (r[1] - r[0]) / (y1 - y0) < MIN_H:
            small.append((aid, (r[1] - r[0]) / (y1 - y0)))
    drawn = J.count(J.both(fr.full.point(lambda v: 255 if v else 0), fr.inside))
    return small, 1 - drawn / fr.frame_px


def run(jc):
    out, done = [], set()
    for t in jc.times():
        s = jc.shot_at(t)
        key = (s or {}).get("t0", t)
        if key in done or key == 0:          # the opening shot shows the whole place (the establishing wide)
            continue
        fr = jc.frame(t)
        small, empty = measure(jc, t, fr)
        if small:
            done.add(key)
            out.append(f"at {t:.2f} s: " + ", ".join(f"{a} {h:.0%} of the frame's height" for a, h in small) + f" (at least {MIN_H:.0%})")
        elif empty > EMPTY:
            done.add(key)
            out.append(f"at {t:.2f} s: {empty:.0%} of the frame empty (at most {EMPTY:.0%})")
    return out
