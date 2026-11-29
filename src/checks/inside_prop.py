"""check: inside_prop (G1). Someone standing in, walking through or jumping through a prop, or a foot on a flat one."""
import re

NAME = "inside_prop"
KIND = "check"
TIER = "G1"
DOC = "a walker in or through a prop"
PAT = re.compile(r" (stands in|jumps through) \S+ at | has a foot on ")


def run(ctx):
    return [m for m in ctx.problems("sim") if PAT.search(m)]
