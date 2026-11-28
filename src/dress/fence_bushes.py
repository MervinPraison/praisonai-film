"""dress rule: fence_bushes. Round bushes along the inside of every fence, jittered, sized by the seed, never in front
of its gate and never on anything already there."""
NAME = "fence_bushes"
DOC = "round bushes along the inside of each fence, never in front of its gate"


def apply(props, ctx):
    out = []
    for f in [p for p in props if p.get("type") == "fence" and p.get("at")]:
        L = float(f.get("length", 80))
        gate = float(f.get("gate_w", 12)) / 2 + 6 if f.get("gate", True) else 0
        step = 16 / max(.2, ctx.density)
        v = -L / 2 + 8
        while v < L / 2 - 6:
            if abs(v) > gate:
                r = round(ctx.rng.uniform(4.5, 7), 1)
                at = ctx.world(f, 8 + r * .5, v + ctx.rng.uniform(-2, 2))
                p = {"id": ctx.new_id("bush"), "type": "bush", "at": at, "r": r, "flowers": 1 if ctx.rng.random() < .5 else 0}
                if ctx.fits(p, props + out, gap=1):
                    out.append(p)
            v += step
    return out
