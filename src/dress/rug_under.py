"""dress rule: rug_under. A rug under each sofa and the table in front of it (or under a table and its chairs when
there is no sofa), covering their feet with a margin. Rugs are flat: they never block anyone."""
import math

NAME = "rug_under"
DOC = "a rug under a sofa and its table, or under a table and its chairs"
COLORS = [("#c96a4f", "#f4b829"), ("#7f9bd6", "#fbfaf3"), ("#8e6236", "#e9d7c0"), ("#5f8f68", "#f3e6cc")]


def apply(props, ctx):
    if any(p.get("type") == "rug" for p in props) or ctx.density <= 0:
        return []
    out = []
    groups = []
    for s in [p for p in props if p.get("type") == "sofa" and p.get("at")]:
        t = min((p for p in props if p.get("type") == "table" and p.get("at")), key=lambda p: math.dist(p["at"], s["at"]), default=None)
        groups.append([s] + ([t] if t and math.dist(t["at"], s["at"]) < 50 else []))
    if not groups:
        for t in [p for p in props if p.get("type") == "table" and p.get("at")]:
            groups.append([t] + [c for c in props if c.get("type") == "chair" and c.get("at") and math.dist(c["at"], t["at"]) < 26])
    for g in groups:
        boxes = [ctx.box(p) for p in g]
        x0, y0 = min(b[0] for b in boxes) - 4, min(b[1] for b in boxes) - 4
        x1, y1 = max(b[2] for b in boxes) + 4, max(b[3] for b in boxes) + 4
        col, border = ctx.rng.choice(COLORS)
        out.append({"id": ctx.new_id("rug"), "type": "rug", "at": [round((x0 + x1) / 2, 1), round((y0 + y1) / 2, 1)], "h": 0,
                    "length": round(x1 - x0, 1), "width": round(y1 - y0, 1), "color": col, "border": border})
    return out
