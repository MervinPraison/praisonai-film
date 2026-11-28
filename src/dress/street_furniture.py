"""dress rule: street_furniture. Bins, benches and planters along every pavement, near its kerb (the side toward the
road), spaced by the density, each only where it is clear of everything already standing."""
NAME = "street_furniture"
DOC = "bins, benches and planted bushes along the pavements, near the kerb, where there is room"


def apply(props, ctx):
    g = ctx.ground if isinstance(ctx.ground, dict) else {}
    out = []
    step = 40 / max(.2, ctx.density)
    for r in g.get("pavements") or []:
        x0, y0, x1, y1 = r
        along_y = (y1 - y0) >= (x1 - x0)
        mid = ((x0 + x1) / 2, (y0 + y1) / 2)
        # the kerb: the long side nearest the middle of the set (where the road is)
        bx = ctx.bounds
        cx, cy = (bx[0] + bx[2]) / 2, (bx[1] + bx[3]) / 2
        if along_y:
            kerb = x1 - 9 if abs(x1 - cx) < abs(x0 - cx) else x0 + 9
            face = 0 if kerb > mid[0] else 180
            spots = [[kerb, y0 + 12 + k * step] for k in range(int((y1 - y0 - 24) / step) + 1)]
        else:
            kerb = y1 - 9 if abs(y1 - cy) < abs(y0 - cy) else y0 + 9
            face = 90 if kerb > mid[1] else -90
            spots = [[x0 + 12 + k * step, kerb] for k in range(int((x1 - x0 - 24) / step) + 1)]
        for k, at in enumerate(spots):
            kind = ["bin", "bench", "bush"][(k + ctx.rng.randrange(3)) % 3]
            p = {"id": ctx.new_id(kind), "type": kind, "at": [round(at[0], 1), round(at[1], 1)], "h": (face + 180) % 360 if kind == "bench" else 0, "z": g.get("kerb", 1)}
            if kind == "bush":
                p["r"] = 5
            if ctx.fits(p, props + out, gap=4):
                out.append(p)
    return out
