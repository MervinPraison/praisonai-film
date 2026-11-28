"""check: lint (G0). The schema (unknown keys, wrong types, "did you mean"), ids and references (a cast member, a place,
a step id, a camera, a library entry): every problem bin/film check reports that is about the file as written."""
NAME = "lint"
KIND = "check"
TIER = "G0"
DOC = "schema, ids and references"


def run(ctx):
    return ctx.problems("lint")
