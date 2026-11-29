"""check: cut_by_frame_edge (the edit's frame-edge rule). Someone partly in and partly out of the frame. The subject of
a close or medium shot may run off the bottom (a person's legs, never an animal); the shoulder of an over-the-shoulder
shot is meant to be cut (skipped before any frame check runs)."""
NAME = "cut_by_frame_edge"
KIND = "check"
TIER = "frame"
DOC = "someone cut by the frame edge (a close shot's subject may run off the bottom)"


def run(ctx):
    m = ctx.m
    if ctx.faces_only:
        return []
    edges = [e for e in m["edges"] if not (e == "bottom" and m["tight"] and m["person"] and m["id"] in ctx.subject)]
    return [f"{m['id']} cut by the {'/'.join(edges)} edge"] if edges else []
