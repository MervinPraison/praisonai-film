"""check: actors_overlap (G1). Two actors on the same spot at the same moment (one passes through the other), from the
planned action every frame."""
NAME = "actors_overlap"
KIND = "check"
TIER = "G1"
DOC = "two actors in the same spot at once"


def run(ctx):
    return [m for m in ctx.problems("sim") if " overlap (" in m]
