"""check: face_hidden (the edit's face-cover rule). More than FACE_COVER of a face hidden on the rendered frame by a
prop or another actor (a bus-shelter roof, a pole, a head in front). In the opening wide (faces_only) only people."""
NAME = "face_hidden"
KIND = "check"
TIER = "frame"
DOC = f"more than 30% of a face hidden by a prop or another actor"
FACE_COVER = .3


def run(ctx):
    m = ctx.m
    if m["hidden"] is not None and m["hidden"] > FACE_COVER and (m["person"] or not ctx.faces_only):
        return [f"{m['hidden']:.0%} of {m['id']}'s face hidden"]
    return []
