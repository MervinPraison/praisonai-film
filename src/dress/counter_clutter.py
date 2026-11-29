"""dress rule: counter_clutter. Mugs, a jar-like plant and the odd kettle along the tops of counters and tables, spaced
along each top, clear of the sink and of what already stands there. More with a higher density."""
NAME = "counter_clutter"
DOC = "mugs and small things along counter and table tops (clear of the sink and of what is there)"
COLORS = ["tomato", "cobalt", "mint", "mustard", "#f3a6bb", "#fbfaf3"]


def apply(props, ctx):
    out = []
    for host in [p for p in props if p.get("type") in ("counter", "table") and p.get("at")]:
        long = float(host.get("length", 40 if host["type"] == "counter" else 30))
        taken = [ctx.local(host, q["at"])[1] for q in props + out if str(q.get("atop", "")).split(".")[0] == host["id"] and q.get("at")]
        if host["type"] == "counter" and host.get("sink", True) is not False:
            taken.append(float(host.get("sink_at", 8)))
        n = round(ctx.density * (3 if host["type"] == "counter" else 2))
        slots = [v for v in [(-.42 + .84 * k / 6) * long for k in range(7)] if all(abs(v - t) > 6 for t in taken)]
        ctx.rng.shuffle(slots)
        for v in slots[:n]:
            kind = "mug" if host["type"] == "table" or ctx.rng.random() < .7 else ("kettle" if not any(q.get("type") == "kettle" for q in props + out) else "mug")
            u = 0 if host["type"] == "table" else -1.5
            p = {"id": ctx.new_id(kind), "type": kind, "atop": host["id"], "at": ctx.world(host, u, v), "h": ctx.rng.choice([0, 90, 180, 270])}
            if kind == "mug":
                p["color"] = ctx.rng.choice(COLORS)
            out.append(p)
            taken.append(v)
    return out
