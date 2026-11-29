"""check: paper_at_frame_edge (G2). No band of blank paper along an edge of the frame (docs/gaps.md: films never show
paper round the set, not even the opening wide). The measured edit judges a shot's whole blank share (over 25%); a
band at one edge is far less than that and still reads as the end of the world. At every keyframe of every shot
(hand-written, pinned and automatic alike), the frame is drawn with the page's background magenta at a quarter size:
more than half of the strip along an edge (2% of the frame deep) is paper -> a problem with its time."""
NAME = "paper_at_frame_edge"
KIND = "check"
TIER = "G2"
DOC = "no band of blank paper along a frame edge"
DEPTH, SHARE = .02, .5


def run(ctx):
    import io
    from PIL import Image
    pg = ctx.page()
    pg.evaluate("() => { window.__PAPER_PROBE = true; document.documentElement.dataset.paperProbe = '1';"
                " for (const el of [document.documentElement, document.body]) el.style.background = '#ff00ff';"
                " const o = document.getElementById('pm-over'); if (o) o.style.visibility = 'hidden'; }")
    out = []
    try:
        import film_chromium
        for t in ctx.keyframes():
            ctx.seek(t)
            im = Image.open(io.BytesIO(film_chromium.screenshot(pg))).convert("RGB")
            w, h = im.size
            dx, dy = max(2, round(w * DEPTH)), max(2, round(h * DEPTH))
            strips = {"top": (0, 0, w, dy), "bottom": (0, h - dy, w, h), "left": (0, 0, dx, h), "right": (w - dx, 0, w, h)}
            bad = []
            for edge, box in strips.items():
                px = list(im.crop(box).getdata())
                share = sum(1 for q in px if ctx.measure.MAGENTA(q)) / len(px)
                if share > SHARE:
                    bad.append(f"{edge} ({share:.0%})")
            if bad:
                out.append(f"edit {ctx.edit} at {t:.1f} s: a band of blank paper along the {', '.join(bad)} edge")
    finally:
        pg.evaluate("() => { window.__PAPER_PROBE = false; delete document.documentElement.dataset.paperProbe;"
                    " for (const el of [document.documentElement, document.body]) el.style.background = '';"
                    " const o = document.getElementById('pm-over'); if (o) o.style.visibility = ''; }")
    return out
