"""check: zebra_on_green (G1). Anyone between the kerbs is on the zebra crossing's bars, and only while its traffic
light is green (demo-street round 1: Ada crossed beside the zebra on red). Measured on the planned positions every 0.1 s."""
NAME = "zebra_on_green"
KIND = "check"
TIER = "G1"
DOC = "crossing a street off the zebra, or on red"


def run(ctx):
    import re
    spans = []                                   # [who, kind, first t, last t, first message]: one per unbroken stretch
    for t, who, what in ctx.plan_page().evaluate(ctx.measure.ROAD_JS):
        kind = re.sub(r" \d+ from", " from", what)
        last = next((x for x in reversed(spans) if x[0] == who and x[1] == kind), None)
        if last and t - last[3] <= .15:
            last[3] = t
        else:
            spans.append([who, kind, t, t, what])
    return [f"{who} {what} from {a} to {b} s" if b > a else f"{who} {what} at {a} s" for who, _, a, b, what in spans][:8]
