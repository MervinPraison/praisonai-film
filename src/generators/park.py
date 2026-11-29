"""generator: park. A park round a pond: set: {gen: park, seed: 3}.

A pond somewhere near the middle (by the seed), a stepping-stone path from the left edge round the near side of the pond
to the right edge, two benches facing the water (placed in words: near the pond, facing it), trees and flower beds round
the edges clear of the pond and the path, a lamp post by the path, a bin by the first bench, and (by the seed) a fence
along the far edge. Marks: the two benches (A, B) and the pond's edge (C)."""
import math

NAME = "park"
DOC = "a park: a pond, a path round it, benches facing the water, trees, flower beds, a lamp"
PARAMS = {"seed": 1, "benches": 2}
CHOICES = {}


def generate(params, rng, recipe=None):
    W, H = 220, 200
    px, py = round(110 + rng.uniform(-18, 18), 1), round(108 + rng.uniform(-12, 12), 1)
    pl, pw = round(rng.uniform(44, 56)), round(rng.uniform(30, 36))
    props = [{"id": "pond", "type": "pond", "at": [px, py], "length": pl, "width": pw}]
    # the path: from the left edge, round the near (low y) side of the pond, to the right edge
    r = pw / 2 + 20
    pts = [[8, round(py - 30 + rng.uniform(-10, 10), 1)]]
    for a in (200, 240, 280, 320):
        t = math.radians(a)
        pts.append([round(px + math.cos(t) * (pl / 2 + 16), 1), round(py + math.sin(t) * r, 1)])
    pts.append([212, round(py - 20 + rng.uniform(-10, 10), 1)])
    props.append({"id": "path", "type": "stepping_stones", "points": pts})
    for i in range(int(params.get("benches", 2))):
        props.append({"id": f"bench{i + 1}", "type": "bench", "place": {"near": "pond", "face": "pond", "gap": 7}})
    props.append({"id": "bin", "type": "bin", "place": {"near": "bench1", "gap": 3}})
    near_path = lambda x, y, m: any(math.hypot(x - a[0], y - a[1]) < m for a in pts) or \
        any(_seg_dist((x, y), pts[i], pts[i + 1]) < m for i in range(len(pts) - 1))
    spots = []
    tries = 0
    while len(spots) < 5 and tries < 200:
        tries += 1
        x, y = rng.uniform(18, W - 18), rng.uniform(18, H - 18)
        if math.hypot((x - px) / (pl / 2 + 26), (y - py) / (pw / 2 + 26)) < 1 or near_path(x, y, 22):
            continue
        if any(math.hypot(x - a, y - b) < 40 for a, b in spots):
            continue
        spots.append((x, y))
    for i, (x, y) in enumerate(spots):
        props.append({"id": f"tree{i + 1}", "type": "tree", "at": [round(x, 1), round(y, 1)], "scale": round(rng.uniform(.85, 1.1), 2)})
    beds = 0
    for x, y, h in ((30, 180, 0), (190, 182, 90), (20, 60, 0)):
        if beds < 2 and not near_path(x, y, 18) and all(math.hypot(x - a, y - b) > 26 for a, b in spots):
            beds += 1
            props.append({"id": f"bed{beds}", "type": "flower_bed", "at": [x, y], "h": h})
    lx, ly = pts[2]
    props.append({"id": "lamp", "type": "lamp_post", "at": [round(lx - 12, 1), round(ly - 10, 1)], "h": 0})
    if rng.random() < .6:
        props.append({"id": "fence", "type": "fence", "at": [W / 2, H - 6], "h": -90, "length": 160})
    marks = {"A": {"at": "bench1.front", "sit": "bench1.seat_l", "note": "on the first bench by the water"},
             "B": {"at": "bench2.front", "sit": "bench2.seat_l", "note": "on the second bench"} if int(params.get("benches", 2)) > 1 else None,
             "C": {"at": "pond.front", "note": "at the water's edge"}}
    return {"doc": "a park round a pond", "ground": "grass", "bounds": [0, 0, W, H], "base": 3, "props": props,
            "marks": {k: v for k, v in marks.items() if v}}


def _seg_dist(p, a, b):
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    dx, dy = bx - ax, by - ay
    t = max(0, min(1, ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy or 1)))
    return math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy)
