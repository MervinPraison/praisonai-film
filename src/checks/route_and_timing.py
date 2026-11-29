"""check: route_and_timing (G1). The rest of the planned action: a walk with no way through, a mark holding more actors
than it has room for, a step before its actor enters or after it leaves, a line to someone not yet on the set, a step
that computed no position."""
NAME = "route_and_timing"
KIND = "check"
TIER = "G1"
DOC = "routes, marks and the order of steps"


def run(ctx):
    taken = ("actors_overlap", "inside_prop")
    other = {m for n in taken if n in ctx.checks for m in ctx.checks[n].run(ctx)}
    return [m for m in ctx.problems("sim") if m not in other]
