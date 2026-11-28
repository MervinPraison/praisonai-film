"""Shared by the room generators (kitchen, and any other room recipe): a room from a recipe, seeded.

    build_room(recipe, params, rng) -> set dict {doc, ground, bounds, base, props (with place:), marks}

recipe keys: sizes {small|medium|large: [width, depth]}, room {room params}, required [props], optional [props with p:],
items [props with atop:, optional p:], marks {name: {...}}. Any value may be {pick: [a, b, ...]}: the seed picks one.
A piece whose `place` cannot be met is dropped when optional, an error when required (src/layout/place.py says why).
"""
from __future__ import annotations


def pick(v, rng):
    if isinstance(v, dict) and set(v) == {"pick"}:
        return rng.choice(v["pick"])
    if isinstance(v, dict):
        return {k: pick(x, rng) for k, x in v.items()}
    if isinstance(v, list):
        return [pick(x, rng) for x in v]
    return v


def build_room(recipe, params, rng):
    size = str(params.get("size", "medium"))
    sizes = recipe.get("sizes") or {"medium": [110, 100]}
    if size not in sizes:
        raise ValueError(f"size: '{size}' is not one of {', '.join(sizes)}")
    width, depth = sizes[size]
    m = 8                                                    # the board round the room
    room = dict(pick(recipe.get("room") or {}, rng), id="room", type="room", width=width, depth=depth)
    room["at"] = [depth / 2 + m, width / 2 + m]
    room["h"] = 0
    props = [room]
    for p in recipe.get("required") or []:
        props.append(pick(p, rng))
    for p in recipe.get("optional") or []:
        p = dict(p)
        if rng.random() < float(p.pop("p", 1)):
            props.append(dict(pick(p, rng), _optional=True))         # dropped if its place cannot be met
    for p in recipe.get("items") or []:
        p = dict(p)
        if rng.random() < float(p.pop("p", 1)):
            props.append(pick(p, rng))
    bounds = [0, 0, depth + 2 * m, width + 2 * m]
    return {"doc": recipe.get("doc", ""), "ground": pick(recipe.get("ground") or {"type": "floor"}, rng), "bounds": bounds, "base": 3,
            "props": props, "marks": pick(recipe.get("marks") or {}, rng)}
