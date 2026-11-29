"""check: skin_warmth (G3, docs/gaps.md H13). A face's skin is drawn as warm as its colour: in daylight (no env grade,
no look repainting it), each person whose face is seen from the front in a keyframe (24 px tall or more at full
size) is drawn alone on magenta at full size and the lower half of the face box (cheeks and chin), its lit half, is measured in CIE Lab with the Monk-skin test's rule (bin/film_measure.py
skin_fault): at least 85% of the colour's chroma (CHROMA), a hue within 20 degrees, no lighter than it."""
NAME = "skin_warmth"
KIND = "check"
TIER = "G3"
DOC = "skin keeps its colour's warmth (daylight)"
CHROMA = .85         # of the colour's chroma; the H13 close-up test asks .95, but in a wide or side view the lit half still takes
                     # some of the shade band (bundled films: 87-92%). H13's old black-mixed shading kept 79-93% in a close-up,
                     # so this catches the worst of that, not all of it: the close-up test stays the exact guard


OTHER_C, OTHER_H = 15, 60   # a pixel of another clear colour (chroma 15+, hue 60+ degrees off the skin's) is not skin


def other(q, published, M, _hue={}):
    """A pixel of a cap's brim, a collar or a scarf in the face box (R5-5: Priya's blue cap filled the lower half of her
    face box near profile and read hue -84). Grey and washed-out pixels are kept, so skin that lost its colour (H13) is still
    measured and caught."""
    import math
    lab, hex_rgb = M.lab, M.hex_rgb
    if published not in _hue:
        L, a, b = lab(hex_rgb(published)); _hue[published] = math.degrees(math.atan2(b, a))
    L, a, b = lab(q)
    if math.hypot(a, b) < OTHER_C:
        return False
    return abs((math.degrees(math.atan2(b, a)) - _hue[published] + 180) % 360 - 180) > OTHER_H


def beard(q, published, hair, M):
    """A pixel of a beard (drawn in the hair colour over the jaw and chin): nearer the hair colour than the skin colour in
    CIE Lab. In a close-up of a bearded man the beard fills the lower half of the face box (demo-cams 6.7-9.2 s: Sam's
    brown beard read as skin L31 against his #dca47e L72), so the lit half was the beard's, not the cheeks'."""
    import math
    if not hair:
        return False
    v, s_, h = M.lab(q), M.lab(M.hex_rgb(published)), M.lab(M.hex_rgb(hair))
    return math.dist(v, h) < math.dist(v, s_)


def run(ctx):
    if ctx.spec.get("look") or ctx.page().evaluate("() => !!window.__COMPILED.world.env"):
        return []
    sg = ctx.page().evaluate("() => window.__STYLE_GATE || null") or {}
    mode = sg.get("skin_warmth", "default")
    if mode == "skip":
        return []
    skins = ctx.page().evaluate("""() => Object.fromEntries(Object.values(window.__COMPILED.world.actors)
        .map(a => [a.id, a.ch.look && typeof a.ch.look.skin === 'string' && /^#[0-9a-f]{6}$/i.test(a.ch.look.skin) ? a.ch.look.skin : null]))""")
    beards = ctx.page().evaluate("""() => Object.fromEntries(Object.values(window.__COMPILED.world.actors).map(a => { const L = a.ch.look || {};
        const has = (L.extras || []).some(e => (e && e.name) === 'beard' || e === 'beard'), c = L.hair && L.hair.color;
        return [a.id, has && typeof c === 'string' && /^#[0-9a-f]{6}$/i.test(c) ? c : null]; }))""")
    out, done = [], set()
    for t in ctx.keyframes():
        for f, im in ctx.face_crops(t, solo=True):
            if f["id"] in done or not skins.get(f["id"]):
                continue
            px = [q for q in im.crop((0, im.height // 2, im.width, im.height)).getdata() if not ctx.measure.MAGENTA(q) and not other(q, skins[f["id"]], ctx.measure)
                  and not beard(q, skins[f["id"]], beards.get(f["id"]), ctx.measure)]
            if len(px) < 200:
                continue
            px = sorted(px, key=ctx.measure.lum)[len(px) // 2:]     # the lit half: the colour is the lit skin's, not the shade band's or the ink's
            done.add(f["id"])
            why = ctx.measure.skin_fault(px, skins[f["id"]], chroma=CHROMA)
            if why:
                msg = f"{f['id']}'s skin at {t:.1f} s: {why}"
                if mode == "warn":
                    ctx.warn(msg)
                else:
                    out.append(msg)
    return out
