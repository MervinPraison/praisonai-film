"""check: steam_over_actor (the edit's steam rule, docs/gaps.md P26). Steam drawn over someone reads as coming out of
them; the one standing at the steaming prop is let off (measure_frame leaves their share out)."""
NAME = "steam_over_actor"
KIND = "check"
TIER = "frame"
DOC = "steam drawn over more than 1% of someone"


def run(ctx):
    m = ctx.m
    if not ctx.faces_only and m.get("steam") is not None and m["steam"] > .01:
        return [f"steam over {m['steam']:.0%} of {m['id']}"]
    return []
