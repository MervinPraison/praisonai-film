"""check: brow_mood (G3, docs/gaps.md F1). No frown on a happy or neutral line: every face drawn in a keyframe is caught
as it is drawn (CAST.face tells window.__FACE_TAP) and measured in its own screen frame with the F1 test's measure
(bin/film_measure.py __faceSlopes): each brow's inner end (nearer the nose) is not below its outer end, and the
mouth's corners are not below its middle. Judged when happy and neutral weigh more than half of the face's mood.
The brow is read twice, in the face's own frame and on the screen (the viewer's up): round 9's six frown lines were level
in the face frame and lower at the inner end on the screen, so the check passed them (fk3). Measured at the shots'
keyframes and at the review's moments (every 1 s from 0.5 s): the review saw frowns between keyframes."""
NAME = "brow_mood"
KIND = "check"
TIER = "G3"
DOC = "no frowning brow or mouth on a happy or neutral face"



def moments(ctx) -> list:
    """The shots' keyframes and the reviewer's stills (every 1 s from 0.5 s, docs/gaps.md "Round 9 score")."""
    end = max((s["t1"] for s in ctx.shots()), default=0)
    return sorted(set(ctx.keyframes()) | {round(.5 + i, 2) for i in range(int(max(0, end - .5)) + 1) if .5 + i < end})


def run(ctx):
    out, seen = [], set()
    for t in moments(ctx):
        for f in ctx.taps(t):
            m, w = f["m"], f["who"]
            if f["kind"] == "other" or w in seen:
                continue
            bad = []
            if m["brow"] is not None and m["brow"] < ctx.measure.BROW_MIN:
                bad.append(f"brow inner end down ({m['brow']:+.2f})")
            elif m.get("browScreen") is not None and m["browScreen"] < ctx.measure.BROW_MIN:
                bad.append(f"brow inner end down on the screen ({m['browScreen']:+.2f})")
            if m["mouth"] is not None and m["mouth"] < ctx.measure.MOUTH_MIN:
                bad.append(f"mouth corners down ({m['mouth']:+.3f})")
            if bad:
                seen.add(w)
                out.append(f"{w or 'a face'} frowns on a {f['mood']} face at {t:.1f} s: {', '.join(bad)}")
    return out
