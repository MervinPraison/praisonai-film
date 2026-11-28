"""check: face_contrast (G3, docs/gaps.md W26, G6, R5-3). In every scene, by day or night, a face still reads: in every
keyframe, each person's face seen from the front (24 px tall or more in the full-size frame) has a contrast of its light
skin (90th percentile luminance) over its features and ink (10th) of at least MIN (bin/film_measure.py face_contrast,
the night-room test's measure), on the full-size frame with the speech bubbles hidden.

Weak on purpose (docs/gaps.md G6): on the tight face box a pale face under white hair measures 1.2-1.4 and still reads,
so only a face washed into one flat tone (under MIN) fails. Measured on every bundled film, every edit, every keyframe
(21 Nov 2026, R5-3): the lowest is demo-worlds' Nana at night (1.195), then tea-time's Nana by day (1.26); a day graded
into one pale tone (tests/films/gate/washout.js) measures 1.06-1.07 (ben, 37 px). Before R5-3 only dark times (env dark >= .5) were judged."""
NAME = "face_contrast"
KIND = "check"
TIER = "G3"
DOC = "faces are not washed into one flat tone, in every scene"
MIN = 1.1


FLOOR = 1.08


def run(ctx):
    sg = ctx.page().evaluate("() => window.__STYLE_GATE || null") or {}
    raw_min = sg.get("face_contrast_min")
    lim = max(FLOOR, float(raw_min)) if isinstance(raw_min, (int, float)) else MIN
    out, seen = [], set()
    for t in ctx.keyframes():
        for f, im in ctx.face_crops(t):
            if f["id"] in seen:
                continue
            c, _ = ctx.measure.face_contrast(im, (0, 0, im.width, im.height))
            if c < lim:
                seen.add(f["id"])
                out.append(f"{f['id']}'s face at {t:.1f} s: contrast {c:.2f} (at least {lim:.2f})")
    return out
