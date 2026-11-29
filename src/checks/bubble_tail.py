"""check: bubble_tail (G3, docs/gaps.md C10). Whenever the speaker's face is on screen, the speech bubble points at it
with a tail (or names the speaker): a wedge seen face-on (16 px across at 1080p), at most 220 px long, ending on the
face. The C10 test's measure (bin/film_measure.py), at the start, middle and end of every line of the gated edit."""
NAME = "bubble_tail"
KIND = "check"
TIER = "G3"
DOC = "every bubble has a wedge-sized tail to the speaker's face (or names them)"


def run(ctx):
    pg = ctx.full_page()                   # full size: at a quarter size every bubble sits far off and names its speaker
    sg = pg.evaluate("() => window.__STYLE_GATE || null") or {}
    if sg.get("bubble_tail") == "none":
        return []
    rows = pg.evaluate(ctx.measure.BUBBLE_TAILS_JS, [ctx.edit, ctx.measure.line_times(pg)])
    return [f"{who} at {t} s: {why}" for _, t, who, why in ctx.measure.bubble_faults(rows)[:8]]
