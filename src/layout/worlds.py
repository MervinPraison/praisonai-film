"""Locations and worlds, the Python side (docs/architecture.md "Locations and worlds"): what bin/film needs to know
about the keys this lane adds to a film, kept out of bin/film so the lanes merge cleanly.

    TOP                        top-level keys and their one-line descriptions (bin/film's TOP and the reference)
    extend_schema(defs, top, cat, lib)   the JSON Schema of those keys, built from the plugins (env presets by slot,
                                         backdrops), so a wrong value names the valid choices
    reference(cat, lib)        the docs/film-reference.md section for them
    expand_set(s, film, fm)    a set as plain YAML: `place:` solved into at/h (src/layout/place.py)
    Geo(fm, plugins)           a prop's size and anchors at heading 0, asked of the plugins themselves (one page, cached)
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _load(name, path):
    if name not in sys.modules:
        sp = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(sp)
        sys.modules[name] = mod
        sp.loader.exec_module(mod)
    return sys.modules[name]


def place_module():
    return _load("pm_place", HERE / "place.py")


GEO_JS = """(list) => list.map(([t, given]) => { if (!PM.has('prop', t)) return null; const d = PM.get('prop', t);
  const pr = PM.params(d, Object.assign({}, given, {at: [0, 0], h: 0, id: given.id || t}));
  const size = typeof d.size === 'function' ? d.size(pr) : (d.size || [10, 10, 10]);
  let an = {}; try { an = d.anchors ? d.anchors(pr, Object.assign({}, d.state || {}), {base: 0}) : {}; } catch (e) {}
  return {size, anchors: an}; })"""


class Geo:
    """geo(type, params) -> {"size": [d, w, h], "anchors": {name: [u, v, w]}} at the origin, heading 0 (from the plugins)."""

    def __init__(self, fm, plugins):
        self.fm, self.plugins, self.cache, self.page = fm, plugins, {}, None

    def __call__(self, typ, params):
        given = {k: v for k, v in params.items() if k not in ("at", "h", "place", "atop", "z", "_from")}
        key = json.dumps([typ, given], sort_keys=True, default=str)
        if key not in self.cache:
            if self.page is None:
                self.page = self.fm.Page(self.fm.page_html("geo", self.fm.plugin_files(self.plugins), {}, None, False), (400, 300)).__enter__()
            r = self.page.pg.evaluate(GEO_JS, [[typ, given]])[0]
            if r is None:
                raise ValueError(f"no prop type '{typ}'")
            self.cache[key] = r
        return self.cache[key]

    def close(self):
        if self.page is not None:
            self.page.__exit__(None, None, None)
            self.page = None

TOP = {
    "backdrop": "silhouettes on the horizon: auto (from the ground), hills, skyline, treeline, sea, or {type, seed, height} (src/backdrops)",
    "env": "the time of day, weather and season: {time: night, weather: rain, season: autumn, wind: .3} (src/env)",
}


def _env_names(cat, slot):
    return [e["name"] for e in cat.get("env", []) if e.get("slot") == slot]


def extend_schema(defs: dict, top: dict, cat: dict, lib: dict) -> None:
    env = {"type": "object", "additionalProperties": False, "description": TOP["env"], "properties": {
        "time": {"enum": _env_names(cat, "time"), "description": "the time of day"},
        "weather": {"enum": _env_names(cat, "weather"), "description": "the weather"},
        "season": {"enum": _env_names(cat, "season"), "description": "the season (leaf and grass colours)"},
        "wind": {"type": "number", "description": "0 (still) to 1 (a gale): trees sway, rain slants"}}}
    defs["env"] = env
    top["env"] = {"$ref": "#/$defs/env"}
    names = [b["name"] for b in cat.get("backdrop", [])]
    params = {}
    for b in cat.get("backdrop", []):
        for k, v in b["params"].items():
            params.setdefault(k, {"type": "number"} if isinstance(v, (int, float)) and not isinstance(v, bool) else {"type": "string"} if k == "color" else {})
    defs["backdrop"] = {"anyOf": [{"enum": ["auto"] + names}, {"type": "object", "additionalProperties": False,
                                  "properties": dict({"type": {"enum": ["auto"] + names}}, **params)}], "description": TOP["backdrop"]}
    top["backdrop"] = {"$ref": "#/$defs/backdrop"}
    place = {"anyOf": [{"type": "string"}, {"type": "array", "items": {"type": "number"}, "minItems": 2, "maxItems": 3}]}
    defs["mark"] = {"type": "object", "additionalProperties": False, "required": ["at"], "properties": {
        "at": dict(place, description="where an actor stands on this mark (a place like bench.front)"),
        "sit": dict(place, description="what `sit on: mark.X` sits on (a seat like bench.seat_l)"),
        "capacity": {"type": "integer", "description": "how many actors may be on it at once (1)"},
        "note": {"type": "string", "description": "what the mark is for"}}}
    defs["place"] = {"type": "object", "additionalProperties": False, "description": "where a prop goes, in words (src/layout/place.py)", "properties": {
        "against": {"type": "string", "description": "ROOM.back|front|left|right (back to that wall, facing in) or a prop (back to its front)"},
        "near": {"type": "string", "description": "a prop: as close to it as fits"},
        "face": dict(place, description="a prop or [x, y]: turned to look at it"),
        "middle": {"type": "boolean", "description": "the middle of the room (or of the wall, with against)"},
        "side": {"enum": ["left", "right"], "description": "which side of `near` (seen from its front)"},
        "gap": {"type": "number", "description": "units kept clear round it (1)"},
        "in": {"type": "string", "description": "a room: keep inside it"},
        "turn": {"type": "number", "description": "degrees added to the heading it would get (a table end-on to the back wall: middle: true, turn: 90)"}}}
    for alt in defs["prop"].get("allOf", []):
        alt["then"]["properties"]["place"] = {"$ref": "#/$defs/place"}
    st = _set_object(defs)
    gens = generators()
    st["properties"]["dress"] = {"type": "object", "additionalProperties": False, "description": "dressing rules (src/dress): {density: .6, seed: 2, rules: [...]}",
                                 "properties": {"density": {"type": "number"}, "seed": {"anyOf": [{"type": "number"}, {"type": "string"}]},
                                                "rules": {"type": "array", "items": {"type": "string"}, "description": "rules, in order: " + ", ".join(dress_rules())}}}
    st["properties"]["gen"] = {"type": "string", "description": "a generator: " + ", ".join(f"{n} ({m.DOC})" for n, m in gens.items())}
    for m in gens.values():
        for k, v in m.PARAMS.items():
            st["properties"].setdefault(k, {"type": "number"} if isinstance(v, (int, float)) and not isinstance(v, bool) else
                                        {"type": "boolean"} if isinstance(v, bool) else {"type": "array"} if isinstance(v, list) else {})
    st["properties"]["marks"] = {"type": "object", "additionalProperties": {"$ref": "#/$defs/mark"},
                                 "description": "named places for actors: {A: {at: bench.front, sit: bench.seat_l, capacity: 1, note: ...}}; use as mark.A"}


def expand_set(s: dict, film, fm, origins=None) -> dict:
    """A set dict -> the same set as plain YAML: every prop's `place:` solved into at/h. Problems go to film.problem with
    the path of the prop that asked (origins[i]: where prop i of the set came from, a path into the film)."""
    props = s.get("props") or []
    dress = s.get("dress")
    if not any(isinstance(p, dict) and "place" in p for p in props) and not dress:
        return _tidy(s)
    geo = Geo(fm, film.plugins)
    if not any(isinstance(p, dict) and "place" in p for p in props):
        try:
            return _tidy(dress_set(dict(s), film, geo))
        finally:
            geo.close()
    try:
        bad = [i for i, p in enumerate(props) if isinstance(p, dict) and p.get("type") and "place" in p and not _known(geo, p["type"])]
        for i in bad:
            film.problem((origins or {}).get(i, ("set", "props", i)), f"no prop type '{props[i]['type']}'")
        out, probs = place_module().solve([p for p in props], s.get("bounds") or [0, 0, 200, 200], geo)
        drop = set(i for i, _ in probs if out[i].get("_optional"))      # an optional piece of a recipe that does not fit: left out
        gone = {out[i].get("id") for i in drop}
        kept = [p for i, p in enumerate(out) if i not in drop and str(p.get("atop", "")).split(".")[0] not in gone]
        if dress:
            kept = dress_set(dict(s, props=kept), film, geo)["props"]
    finally:
        geo.close()
    for i, msg in probs:
        if not out[i].get("_optional"):
            film.problem(tuple((origins or {}).get(i, ("set", "props", i))) + ("place",), msg)
    return _tidy(dict(s, props=kept))


FLAT = {"rug", "road", "pavement", "zebra_crossing", "stepping_stones"}


class DressCtx:
    """What a dressing rule gets: rng, density, bounds, ground, and helpers on the props already there."""

    def __init__(self, s, geo, rng, density):
        self.rng, self.density, self.geo = rng, density, geo
        self.bounds, self.ground = s.get("bounds") or [0, 0, 200, 200], s.get("ground")
        self.ids = {p.get("id") for p in s.get("props") or [] if isinstance(p, dict)}

    def new_id(self, kind):
        k = 1
        while f"{kind}_d{k}" in self.ids:
            k += 1
        self.ids.add(f"{kind}_d{k}")
        return f"{kind}_d{k}"

    def world(self, host, u, v):
        import math
        a = math.radians(host.get("h") or 0)
        return [round(host["at"][0] + u * math.cos(a) - v * math.sin(a), 1), round(host["at"][1] + u * math.sin(a) + v * math.cos(a), 1)]

    def local(self, host, pt):
        import math
        a = math.radians(host.get("h") or 0)
        dx, dy = pt[0] - host["at"][0], pt[1] - host["at"][1]
        return (dx * math.cos(a) + dy * math.sin(a), -dx * math.sin(a) + dy * math.cos(a))

    def box(self, p):
        return place_module().footprint(p["at"], p.get("h") or 0, self.geo(p["type"], p)["size"])

    def fits(self, p, others, gap=1.0):
        b, B = self.box(p), self.bounds
        if not (b[0] >= B[0] + 1 and b[1] >= B[1] + 1 and b[2] <= B[2] - 1 and b[3] <= B[3] - 1):
            return False
        for q in others:
            if not isinstance(q, dict) or not q.get("at") or q.get("atop") or q.get("type") in FLAT or q.get("type") == "room":
                continue
            o = self.box(q)
            if b[0] < o[2] + gap and b[2] + gap > o[0] and b[1] < o[3] + gap and b[3] + gap > o[1]:
                return False
        return True


def dress_rules(film=None):
    return _plugin_mods("dress", film, "dress")


def dress_set(s: dict, film, geo) -> dict:
    """dress: {density: .6, seed: 2, rules: [counter_clutter, ...]} -> the set with the rules' props added, in rule order."""
    import random
    d = s.pop("dress", None) or {}
    rules = dress_rules(film)
    bad = [k for k in d if k not in ("density", "seed", "rules")]
    for k in bad:
        film.problem(("set", "dress", k), f"dress: unknown key '{k}' (valid: density, seed, rules)")
    dens = d.get("density", .6)
    if not (isinstance(dens, (int, float)) and 0 <= dens <= 1):
        film.problem(("set", "dress", "density"), f"dress.density: {dens!r} must be a number from 0 (bare) to 1 (full)")
        return s
    names = d.get("rules") or list(rules)
    props = list(s.get("props") or [])
    for i, n in enumerate(names):
        if n not in rules:
            film.problem(("set", "dress", "rules", i), f"'{n}' is not one of {', '.join(rules)} (a rule is one file in src/dress/)")
            continue
        ctx = DressCtx(dict(s, props=props), geo, random.Random(f"{n}:{d.get('seed', 1)}"), float(dens))
        props += rules[n].apply(props, ctx)
    return dict(s, props=props)


def _tidy(s):
    """No working keys (`_optional`, the set's `dress`) left."""
    s = {k: v for k, v in s.items() if k != "dress"}
    if not s.get("props"):
        return s
    return dict(s, props=[{k: v for k, v in p.items() if not k.startswith("_")} if isinstance(p, dict) else p for p in s["props"]])


def _plugin_mods(folder, film=None, kind=None):
    """name -> module: every src/<folder>/*.py not starting with _ (sorted), then the film's own .py plugins of this kind."""
    d = HERE.parent / folder
    if str(d) not in sys.path:
        sys.path.insert(0, str(d))                                   # so a generator may import its folder's _helpers
    out = {}
    for f in sorted(d.glob("*.py")):
        if f.name.startswith("_"):
            continue
        m = _load(f"pm_{folder}_{f.stem}", f)
        out[m.NAME] = m
    for f in getattr(film, "py_plugins", []) or []:
        m = _load(f"pm_plugin_{f.stem}_{abs(hash(str(f)))}", f)
        if getattr(m, "KIND", None) == kind:
            if m.NAME in out:
                raise ValueError(f"{kind} '{m.NAME}' is defined twice ({out[m.NAME].__file__} and {f})")
            out[m.NAME] = m
    return out


def generators(film=None):
    return _plugin_mods("generators", film, "generator")


def recipe(name):
    import yaml
    f = HERE.parents[1] / "library" / "recipes" / f"{name}.yaml"
    return yaml.safe_load(f.read_text()) if f.is_file() else None


GEN_KEYS = ("gen", "seed", "dress")


def generate_set(s: dict, film) -> dict:
    """{gen: NAME, seed: N, ...params} -> a set dict (ground, bounds, base, props with place:, marks) from that generator."""
    import random
    gens = generators(film)
    name = str(s.get("gen"))
    if name not in gens:
        film.problem(("set", "gen"), f"'{name}' is not one of {', '.join(gens)} (a generator is one file in src/generators/)")
        return {}
    mod = gens[name]
    params = dict(getattr(mod, "PARAMS", {}))
    for k, v in s.items():
        if k in ("gen", "dress", "props", "marks"):
            continue
        if k not in params:
            film.problem(("set", k), f"generator {name} has no '{k}' (it takes: {', '.join(params)})")
            continue
        ch = getattr(mod, "CHOICES", {}).get(k)
        if ch and v not in ch:
            film.problem(("set", k), f"'{v}' is not one of {', '.join(map(str, ch))}")
            continue
        params[k] = v
    try:
        out = mod.generate(params, random.Random(f"{name}:{params.get('seed')}"), recipe(name))
    except ValueError as e:
        film.problem(("set",), f"generator {name}: {e}")
        return {}
    out = {k: v for k, v in out.items() if v is not None}
    out["props"] = [dict(p) for p in out.get("props") or []]           # `_optional` stays until the placing is done
    out["props"] += list(s.get("props") or [])                      # a generated set may be given more props too
    if s.get("marks"):
        out["marks"] = dict(out.get("marks") or {}, **s["marks"])
    if s.get("dress"):
        out["dress"] = s["dress"]
    return out


def _known(geo, typ):
    try:
        geo(typ, {})
        return True
    except ValueError:
        return False


def _set_object(defs):
    """The object form of `set:` in the schema (bin/film builds it; this lane adds keys to it)."""
    return next(a for a in defs["set"]["anyOf"] if a.get("type") == "object")


def reference(cat: dict, lib: dict) -> list[str]:
    out = ["", "## Environment (`env:`)", "",
           "`env: {time: night, weather: rain, season: autumn, wind: .3}`: every key is optional. The time sets the sky, the sun "
           "and a colour grade (a hue shift, not only darker; the sky is never graded); at dusk and night lamps come on and windows "
           "glow by themselves. The weather adds rain (streaks, puddles, wet glass), snow (flakes, lighter tops outdoors), fog or wind; "
           "the season colours leaves and grass that have no colour of their own. With no `env:` the picture is exactly as before.", ""]
    for slot in ("time", "weather", "season"):
        out += [f"### `{slot}`", "", "| preset | what it does |", "|---|---|"]
        out += [f"| `{e['name']}` | {e['doc']} |" for e in cat.get("env", []) if e.get("slot") == slot]
        out.append("")
    out += ["`wind`: a number from 0 (still) to 1 (a gale); `weather: wind` sets .7.", ""]
    out += ["## Backdrop (`backdrop:`)", "",
            "Two or three seeded silhouette bands on the horizon, between the sky and the ground carried on past the set, paler the "
            "farther they are and fading into the haze. A film opts in (old films never change): `backdrop: auto` picks one from the "
            "set's ground (grass: hills, a room: treeline, a street: skyline, sand: sea), or name one, or `{type: hills, seed: 4, height: 1.3}` "
            "(`height` scales the bands; `color` the far colour when there is no env). At dusk and night a skyline's windows light.", "",
            "| backdrop | what it is | auto for |", "|---|---|---|"]
    out += [f"| `{b['name']}` | {b['doc']} | {', '.join(b.get('grounds') or [])} |" for b in cat.get("backdrop", [])]
    out.append("")
    out += ["## Placing a prop in words (`place:`)", "",
            "Instead of `at: [x, y]` and `h:`, a prop may say where it goes: `{id: stove, type: stove, place: {against: room.back, near: counter}}`, "
            "`{id: chair1, type: chair, place: {near: table, face: table}}`, `{id: table, type: table, place: {middle: true, in: room}}`. "
            "bin/film solves it into plain coordinates before anything else (props in order; each one sees the ones before it), keeping it "
            "inside the room or the set, clear of every prop by `gap`, out of the doorway, and every prop's front still walkable from the "
            "door; `bin/film expand` prints the result. Keys: `against` (ROOM.back|front|left|right, or a prop), `near`, `face` (a prop or "
            "[x, y]), `middle`, `side` (left|right of `near`), `gap` (1), `in` (a room), `turn` (degrees added to the heading it would get).", ""]
    out += ["## Generated sets (`set: {gen: ...}`)", "",
            "A set can be made by a generator from a seed: the same seed gives the same set, another seed another one. `bin/film expand "
            "FILM.yaml` prints it as plain YAML to freeze and edit. A generator is one file in `src/generators/` (plus, for a room, a recipe "
            "in `library/recipes/NAME.yaml`: required pieces, optional ones with a chance `p`, items on top, marks); a film may bring its own "
            "as a `plugins:` .py file with `KIND = 'generator'`.", "", "| gen | what it makes | params |", "|---|---|---|"]
    for n, m in generators().items():
        out.append(f"| `{n}` | {m.DOC} | " + ", ".join(f"`{k}` ({json.dumps(v)})" for k, v in m.PARAMS.items()) + " |")
    out.append("")
    out += ["## Dressing a set (`dress:`)", "",
            "`set: {from: park, dress: {density: .6, seed: 2, rules: [fence_bushes]}}` (or on a generated set) adds the small things "
            "a place has, by rules, after everything is placed: each new thing only where it fits. `density` 0 (bare) to 1 (full); "
            "no `rules` means all. A rule is one file in `src/dress/` (or a film's `.py` plugin with `KIND = 'dress'`).", "",
            "| rule | what it adds |", "|---|---|"]
    out += [f"| `{n}` | {m.DOC} |" for n, m in dress_rules().items()]
    out.append("")
    out += ["## Marks (`marks:` in a set, `mark.A` in a step)", "",
            "A set names the places where actors stand or sit: `marks: {A: {at: bench.front, sit: bench.seat_l, capacity: 1, note: \"by the pond\"}}`. "
            "Every library set has some (below). A step or a cast member uses one as `mark.A`: `{who: ana, do: walk, to: mark.A}` goes to its "
            "`at`, `{who: ana, do: sit, on: mark.A}` sits on its `sit`. `bin/film check` refuses more actors on one mark at once than its "
            "`capacity` (1 unless given), naming who and when.", "", "| set | marks |", "|---|---|"]
    for n, v in lib.get("sets", {}).items():
        ms = (v or {}).get("marks") or {}
        if ms:
            out.append(f"| `{n}` | " + "; ".join(f"`{k}` {m.get('note', '')}" for k, m in ms.items()) + " |")
    out.append("")
    return out


def list_lines(film_plugins=None):
    """`bin/film list`: the Python plugin folders of this lane, each with its one-line doc."""
    out = []
    for title, mods in (("generators", generators()), ("dressing rules", dress_rules())):
        out.append(f"{title} ({len(mods)})")
        out += [f"  {n:<16} {m.DOC}" for n, m in mods.items()]
    return out


def expanded_yaml(film):
    """The film as YAML with its set written out plainly (generated, dressed, placed): what `bin/film expand` prints."""
    import yaml
    spec = film.expand()
    data = {k: v for k, v in film.data.items()}
    s = {k: v for k, v in spec.get("set", {}).items() if k not in GEN_KEYS}
    data["set"] = s
    data.pop("props", None)                                           # merged into the set's own props
    flow = lambda o: yaml.safe_dump(o, default_flow_style=True, sort_keys=False, width=1000, allow_unicode=True).strip() \
        if isinstance(o, (dict, list)) else json.dumps(o, ensure_ascii=False)
    lines = [f"# expanded by bin/film expand from {Path(film.path).name}: the set as plain YAML", ""]
    for k, v in data.items():
        if k == "set":
            lines.append("set:")
            for sk, sv in s.items():
                if sk == "props":
                    lines.append("  props:")
                    lines += [f"    - {flow(p)}" for p in sv]
                elif sk == "marks":
                    lines.append("  marks:")
                    lines += [f"    {mk}: {flow(mv)}" for mk, mv in sv.items()]
                else:
                    lines.append(f"  {sk}: {flow(sv)}")
        elif isinstance(v, (dict, list)) and k in ("cast", "cameras", "edits"):
            lines.append(f"{k}:")
            lines += [f"  {ck}: {flow(cv)}" for ck, cv in v.items()] if isinstance(v, dict) else [f"  - {flow(x)}" for x in v]
        elif k == "action":
            lines.append("action:")
            lines += [f"  - {flow(x)}" for x in v]
        else:
            lines.append(f"{k}: {flow(v)}")
    return "\n".join(lines) + "\n", list(film.problems)


def from_script(text: str, library: dict, name: str = "story") -> str:
    """`bin/film from-script`: a Fountain screenplay -> film YAML (src/importers/fountain.py)."""
    return _load("pm_fountain", HERE.parent / "importers" / "fountain.py").to_film(text, library, name)
