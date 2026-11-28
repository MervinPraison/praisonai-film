"""generator: street. A high street: set: {gen: street, shops: [BAKERY, CAFE], crossing: true, seed: 7}.

A road runs the length of the set between two raised pavements; the shops stand in a row on the left pavement facing the
road (one per sign, in order), lamp posts along both kerbs, bins by the lamps, trees and a bench on the far pavement, a
zebra crossing with a traffic light half way along when crossing is true, and (by the seed) a parked car. Each shop's
door is a mark (A, B, ...), then the bench and the crossing."""
NAME = "street"
DOC = "a high street: a road between pavements, a row of shops, lamps, bins, trees, a bench, a crossing"
PARAMS = {"seed": 1, "shops": ["BAKERY", "CAFE"], "crossing": True, "trees": True, "car": None}
CHOICES = {}

PALETTE = [("#f3e3c3", "cobalt", "tomato"), ("#e9eef0", "#3d6b5a", "mustard"), ("#f6dfc9", "#8e4a3c", "cobalt"),
           ("#e4e8d8", "#4a5a8a", "#ef6a4c"), ("#f2e6d8", "#2f6f8f", "#f4b829")]


def generate(params, rng, recipe=None):
    shops = [str(s) for s in (params.get("shops") or [])]
    if any(len(s) > 8 for s in shops):
        raise ValueError(f"shops: a sign is at most 8 letters ({', '.join(s for s in shops if len(s) > 8)})")
    L = max(200, 80 * len(shops) + 60)
    pave_l, road_x, pave_r = [0, 0, 80, L], 112, [144, 0, 220, L]
    props = [{"id": "road", "type": "road", "at": [road_x, L / 2], "h": 90, "length": L}]
    marks = {}
    letters = iter("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
    pal = PALETTE[:]
    rng.shuffle(pal)
    door_ys = []
    for i, sign in enumerate(shops):
        y = 50 + i * 80 + rng.uniform(-4, 4)
        c, trim, stripe = pal[i % len(pal)]
        sid = "".join(ch for ch in sign.lower() if ch.isalnum()) or f"shop{i + 1}"
        props.append({"id": sid, "type": "shop_front", "at": [28, round(y, 1)], "h": 0, "z": 1, "sign": sign, "color": c, "trim": trim, "stripe": stripe})
        marks[next(letters)] = {"at": f"{sid}.front", "note": f"at the {sign.lower()} door"}
        door_ys.append(y + 19)
    mid = L / 2
    cross = (mid - 20, mid + 20) if params.get("crossing") else None
    if cross:
        props.append({"id": "crossing", "type": "zebra_crossing", "at": [road_x, mid], "h": 0, "length": 64})
        props.append({"id": "lights", "type": "traffic_light", "at": [76, round(mid - 18, 1)], "h": 0, "z": 1})
    off = rng.uniform(0, 20)
    k = 0
    y = 18 + off
    while y < L - 10:
        if not (cross and cross[0] - 12 < y < cross[1] + 12) and all(abs(y - d) > 14 for d in door_ys):
            k += 1
            props.append({"id": f"lamp{k}", "type": "lamp_post", "at": [74, round(y, 1)], "h": 0, "z": 1})
            if k % 2 == 1:
                props.append({"id": f"bin{k}", "type": "bin", "at": [72, round(y + 11, 1)], "z": 1})
        y += 72
    y = 50 + rng.uniform(0, 20)
    j = 0
    bench_done = False
    while y < L - 10:
        if not (cross and cross[0] - 14 < y < cross[1] + 14):
            j += 1
            if params.get("trees", True) and j % 2 == 1:
                props.append({"id": f"tree{j}", "type": "tree", "at": [196, round(y, 1)], "z": 1, "scale": round(rng.uniform(.75, .95), 2)})
            elif not bench_done:
                props.append({"id": "bench", "type": "bench", "at": [196, round(y, 1)], "h": 180, "z": 1})
                marks[next(letters)] = {"at": "bench.front", "sit": "bench.seat_l", "note": "on the bench across the road"}
                bench_done = True
            else:
                props.append({"id": f"lampr{j}", "type": "lamp_post", "at": [150, round(y, 1)], "h": 180, "z": 1})
        y += 46
    if cross:
        marks[next(letters)] = {"at": "lights.front", "note": "at the crossing"}
    car = params.get("car")
    if car if car is not None else rng.random() < .6:
        cy = rng.choice([40, L - 40])
        props.append({"id": "car", "type": "car", "at": [road_x + 16, cy], "h": 90, "color": rng.choice(["cobalt", "tomato", "mint", "mustard"])})
    return {"doc": f"a street with {', '.join(shops) or 'no shops'}", "ground": {"type": "street", "pavements": [pave_l, pave_r]},
            "bounds": [0, 0, 220, L], "base": 3, "props": props, "marks": marks}
