"""bin/film_chars.py: the characters lane's part of bin/film (docs/architecture.md "Making characters").

bin/film calls these hooks; everything about characters that is merged in Python lives here, so bin/film keeps one
call per place:

    check_library(lib)                 problems in library/palettes, styles, outfits, pools (names, colours)
    resolve(film, path, spec)          a cast entry with from: (name or name/variant), style:, wear: merged -> flat dict
    expand_theme(film, spec)           theme: NAME | {from: NAME, colour: colour} -> one flat map in the spec
    expand_crowd(film, spec, set_)     crowd: -> N cast entries seeded seed+i, spread over an area, wandering or idle
    extend_schema(top, defs, lib)      the JSON Schema for theme:, crowd:, style:, wear:, from: name/variant
    reference(lib)                     the docs/film-reference.md section for all of it

Merge order of one cast entry: from: (resolved all the way, a variant on top of its character) -> style: (the body
preset) -> wear: (each outfit in order; lists such as extras CONCATENATE, an item already worn is not added twice) ->
the entry's own keys (lists REPLACE, as before). A film that uses none of these keys merges exactly as before.
"""
from __future__ import annotations

import difflib
import json
import math
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HEX = re.compile(r"^#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})$")
OWN = ("from", "style", "wear", "variants", "doc")          # merge keys: never passed on to the kind as params
CROWD_DO = ("wander", "idle")
CROWD_KEYS = {
    "count": "how many people (1-60)", "seed": "the first seed (member i gets seed + i: a complete look each)",
    "kind": "a body (default human)", "from": "a library character every member starts from (the seed still fills the rest)",
    "area": "[x0, y0, x1, y1] they are spread over (default: the set, 12 in from its edges)",
    "gap": "the smallest distance between two of them, and from the cast's own places (default 14)",
    "do": "wander (walk between seeded spots in the area until the film ends) or idle (stand, facing the area's middle)",
    "name": "their ids: NAME1, NAME2, ... (default crowd)", "with": "anything a cast entry takes, given to every member (style:, wear:, ...)",
}


def _close(word, choices):
    m = difflib.get_close_matches(str(word), [str(c) for c in choices], n=1, cutoff=.6)
    return f" (did you mean '{m[0]}'?)" if m else ""


def _merge(a, b):
    if isinstance(a, dict) and isinstance(b, dict):
        out = dict(a)
        for k, v in b.items():
            out[k] = _merge(a.get(k), v) if k in a else v
        return out
    return b


def _item_key(x):
    return x if isinstance(x, str) else x.get("type") if isinstance(x, dict) else json.dumps(x, sort_keys=True)


def _wear(a, b):
    """An outfit over what is already worn: maps merge, lists concatenate (an item already there is not added twice)."""
    if isinstance(a, dict) and isinstance(b, dict):
        out = dict(a)
        for k, v in b.items():
            out[k] = _wear(a[k], v) if k in a else v
        return out
    if isinstance(a, list) and isinstance(b, list):
        have = {_item_key(x) for x in a}
        return a + [x for x in b if _item_key(x) not in have]
    return b


# ---------- colours ----------
def core_colours() -> list[str]:
    """The colour names the engine itself knows: src/engine.js PALS and _cast.js NAMED."""
    core = (ROOT / "src" / "engine.js").read_text()
    pals = re.search(r"const PALS = \{(.*?)\n\};", core, re.S)
    names = re.findall(r"^\s*(\w+)\s*:", pals.group(1), re.M) if pals else []
    cast = (ROOT / "src" / "kinds" / "_cast.js").read_text()
    named = re.search(r"const NAMED = \{([^}]*)\}", cast)
    return names + (re.findall(r"(\w+)\s*:", named.group(1)) if named else [])


def palette_colours(lib) -> dict:
    out = {}
    for f in sorted(lib.get("palettes", {})):
        out.update((lib["palettes"][f] or {}).get("colors") or {})
    return out


def colour_ok(v, lib) -> bool:
    return isinstance(v, str) and (bool(HEX.match(v)) or v in core_colours() or v in palette_colours(lib))


def colour_choices(lib) -> str:
    return ", ".join(core_colours() + sorted(palette_colours(lib))) + ", or '#rrggbb'"


def check_library(lib) -> list[str]:
    """Problems in the character libraries (bin/film refuses to start with any)."""
    probs, seen, core = [], {}, set(core_colours())
    for f, p in sorted((lib.get("palettes") or {}).items()):
        where = f"library/palettes/{f}.yaml"
        for k in p or {}:
            if k not in ("doc", "credit", "colors", "theme", "shade"):
                probs.append(f"{where}: unknown key '{k}' (a palette has doc, credit, colors, theme, shade)")
        sh = (p or {}).get("shade")
        if sh is not None and not (isinstance(sh, dict) and set(sh) == {"mid", "dark"} and
                                   all(isinstance(v, str) and re.match(r"^#[0-9a-fA-F]{6}$", v) for v in sh.values())):
            probs.append(f"{where}: shade: {{mid: '#rrggbb', dark: '#rrggbb'}} (the colours its shaded bands darken toward), not {json.dumps(sh)}")
        for n, v in ((p or {}).get("colors") or {}).items():
            if n in core:
                probs.append(f"{where}: colour '{n}' is already one of the engine's own colours: give it another name")
            elif n in seen:
                probs.append(f"{where}: colour '{n}' is also in library/palettes/{seen[n]}.yaml: keep one")
            if not (isinstance(v, str) and re.match(r"^#[0-9a-fA-F]{6}$", v)):
                probs.append(f"{where}: colour '{n}': give '#rrggbb', not {json.dumps(v)}")
            seen.setdefault(n, f)
    for f, p in sorted((lib.get("palettes") or {}).items()):
        for n, v in (((p or {}).get("theme")) or {}).items():
            if not colour_ok(v, lib):
                probs.append(f"library/palettes/{f}.yaml: theme {n}: '{v}' is not a colour ({colour_choices(lib)})")
    for kind, keys in (("styles", ("doc", "proportions", "height", "build")), ("outfits", None)):
        for f, s in sorted((lib.get(kind) or {}).items()):
            if not isinstance(s, dict) or not s.get("doc"):
                probs.append(f"library/{kind}/{f}.yaml: needs doc: (one line: what it is)")
            if keys:
                for k in s or {}:
                    if k not in keys:
                        probs.append(f"library/{kind}/{f}.yaml: unknown key '{k}' (a style has {', '.join(keys)})")
    return probs


def expand_theme(film, spec):
    """theme: dusk | {from: dusk, blush: '#...'} | {blush: monk-04} -> spec['theme'] = one flat {name: colour} map."""
    th = spec.get("theme")
    if th is None:
        return
    lib = film.library
    themed = sorted(n for n, p in (lib.get("palettes") or {}).items() if (p or {}).get("theme"))
    flat: dict = {}
    if isinstance(th, str) or (isinstance(th, dict) and "from" in th):
        name = th if isinstance(th, str) else str(th["from"])
        p = (lib.get("palettes") or {}).get(name) or {}
        if not p.get("theme"):
            film.problem(("theme",) if isinstance(th, str) else ("theme", "from"),
                         f"no theme '{name}' (themes in library/palettes: {', '.join(themed) or 'none'}){_close(name, themed)}")
        flat = dict(p.get("theme") or {})
    if isinstance(th, dict):
        for k, v in th.items():
            if k == "from":
                continue
            if not colour_ok(v, lib):
                film.problem(("theme", k), f"'{v}' is not a colour ({colour_choices(lib)}){_close(v, core_colours() + list(palette_colours(lib)))}")
            flat[k] = v
    for k in flat:                                           # a theme never loops (blush -> tomato -> blush)
        seen, c = [k], flat[k]
        while isinstance(c, str) and c in flat and c not in seen:
            seen.append(c)
            c = flat[c]
        if c in seen:
            film.problem(("theme", k), f"the theme goes round in a circle: {' -> '.join(seen + [c])}")
            break
    spec["theme"] = flat


# ---------- one character ----------
def _fields(d):
    return {k: v for k, v in (d or {}).items() if k not in OWN}


def resolve(film, path, spec, depth=(), base=None):
    """A cast entry (or a library character, or a variant) -> its flat look. Problems go to film.problem at `path`."""
    lib = film.library
    spec = dict(spec or {})
    out = dict(base or {})
    if spec.get("from") is not None:
        got = from_ref(film, tuple(path) + ("from",), str(spec["from"]), depth)
        if got is None:
            return None
        out = got
    if spec.get("style") is not None:
        st = (lib.get("styles") or {}).get(str(spec["style"]))
        if st is None:
            film.problem(tuple(path) + ("style",), f"no style '{spec['style']}' (library/styles: {', '.join(sorted(lib.get('styles') or {})) or 'none'})"
                         f"{_close(spec['style'], lib.get('styles') or {})}")
        else:
            out = _merge(out, _fields(st))
    wear = spec.get("wear")
    if wear is not None:
        if not isinstance(wear, list):
            wear = [wear]
        for i, o in enumerate(wear):
            oc = (lib.get("outfits") or {}).get(str(o))
            if oc is None:
                film.problem(tuple(path) + ("wear", i), f"no outfit '{o}' (library/outfits: {', '.join(sorted(lib.get('outfits') or {})) or 'none'})"
                             f"{_close(o, lib.get('outfits') or {})}")
                continue
            out = _wear(out, _fields(oc))
    return _merge(out, _fields(spec))


def variant_names(lib) -> list[str]:
    return sorted(f"{n}/{v}" for n, c in (lib.get("characters") or {}).items() for v in ((c or {}).get("variants") or {}))


def from_ref(film, path, ref, depth=()):
    lib = film.library
    chars = lib.get("characters") or {}
    name, _, var = ref.partition("/")
    src = chars.get(name)
    if src is None:
        film.problem(path, f"no library character '{name}' (library/characters: {', '.join(sorted(chars)) or 'none yet'}){_close(name, chars)}")
        return None
    if name in depth:
        film.problem(path, f"'from' loops ({' -> '.join(list(depth) + [name])})")
        return None
    got = resolve(film, path, src, tuple(depth) + (name,))
    if got is None or not var:
        return got
    vs = (src.get("variants") or {})
    if var not in vs:
        film.problem(path, f"no variant '{var}' of {name} ({name}'s variants: {', '.join(f'{name}/{v}' for v in vs) or 'none'}){_close(var, vs)}")
        return None
    v = dict(vs[var] or {})
    v.pop("from", None)
    return resolve(film, path, v, tuple(depth) + (name,), base=got)


# ---------- crowds ----------
SOLIDS_JS = """(spec) => { const set = PM.buildSet(spec, window.__LIBRARY), b = set.base == null ? 3 : set.base, out = [];
  for (const inst of set.props || []){ let r; try { r = inst.build(inst.state || {}, {base: b, view: {yaw: 45, pitch: 35}}); } catch (e) { continue; }
    for (const p of (r && r.parts) || []) if (!p.flat && p.box && p.box[0][2] < b + 20 && p.box[1][2] > b + .6)
      out.push([p.box[0][0], p.box[0][1], p.box[1][0], p.box[1][1]]); }
  return out; }"""


def set_solids(set_, lib, plugins, page_html, plugin_files, Page) -> list:
    """The ground footprints [x0, y0, x1, y1] of every solid prop part below head height (where nobody may stand)."""
    with Page(page_html("solids", plugin_files(plugins), lib, None, False), (800, 600)) as p:
        return p.pg.evaluate(SOLIDS_JS, set_) if not p.errors else []


def expand_crowd(film, spec, set_, solids=None):
    """crowd: {count, seed, area, gap, do, ...} (or a list of them) -> cast entries and their steps, in the spec.
    solids(set) -> prop footprints the crowd is kept off (bin/film measures them on a page)."""
    raw = film.data.get("crowd")
    if raw is None:
        return
    blocks = solids(set_) if solids else []
    items = raw if isinstance(raw, list) else [raw]
    cast, action = spec.setdefault("cast", {}), list(spec.get("action") or [])
    b = set_.get("bounds") or [0, 0, 200, 200]
    marks = set_.get("marks") or {}
    prop_xy = {
        p.get("id"): (float(p["at"][0]), float(p["at"][1]))
        for p in (set_.get("props") or [])
        if isinstance(p, dict) and p.get("id") and isinstance(p.get("at"), list) and len(p["at"]) >= 2
    }

    def _resolve_xy(val):
        if isinstance(val, list) and len(val) >= 2:
            return (float(val[0]), float(val[1]))
        if isinstance(val, str):
            if val.startswith("mark."):
                mk = marks.get(val[5:])
                return _resolve_xy(mk.get("at") if isinstance(mk, dict) else mk)
            pid = val.split(".", 1)[0]
            if pid in prop_xy:
                return prop_xy[pid]
        return None

    taken = [xy for a in cast.values() if isinstance(a, dict) for xy in (_resolve_xy(a.get("at")),) if xy is not None]
    for j, cr in enumerate(items):
        path = ("crowd",) + ((j,) if isinstance(raw, list) else ())
        if not isinstance(cr, dict):
            film.problem(path, "a crowd is a map: {count: 8, seed: 1, do: wander}")
            continue
        n, seed, gap = cr.get("count", 6), cr.get("seed", 1), cr.get("gap", 14)
        if not isinstance(n, int) or not 1 <= n <= 60:
            film.problem(path + ("count",), f"count: a whole number from 1 to 60, not {json.dumps(n)}")
            continue
        area = cr.get("area") or [b[0] + 12, b[1] + 12, b[2] - 12, b[3] - 12]
        if not (isinstance(area, list) and len(area) == 4 and area[2] > area[0] and area[3] > area[1]):
            film.problem(path + ("area",), f"area: [x0, y0, x1, y1] with x1 > x0 and y1 > y0, not {json.dumps(area)}")
            continue
        do = cr.get("do", "idle")
        if do not in CROWD_DO:
            film.problem(path + ("do",), f"'{do}' is not one of {', '.join(CROWD_DO)}{_close(do, CROWD_DO)}")
            continue
        name = str(cr.get("name", "crowd"))
        rng = random.Random(int(seed) * 7919 + j if isinstance(seed, int) else str(seed))
        cx, cy = (area[0] + area[2]) / 2, (area[1] + area[3]) / 2
        placed = 0
        for i in range(n):
            spot = None
            for _ in range(600):
                x, y = rng.uniform(area[0], area[2]), rng.uniform(area[1], area[3])
                pad = 7                                        # about a body's half width: nobody stands in a prop
                if all((x - a) ** 2 + (y - c) ** 2 >= gap * gap for a, c in taken) and \
                        not any(b0 - pad < x < b2 + pad and b1 - pad < y < b3 + pad for b0, b1, b2, b3 in blocks):
                    spot = (round(x, 1), round(y, 1))
                    break
            if spot is None:
                film.problem(path, f"only {placed} of {n} fit in area {area} at gap {gap}: make the area larger, the gap smaller or the count lower")
                break
            taken.append(spot)
            placed += 1
            aid = f"{name}{i + 1}"
            if aid in cast:
                film.problem(path + ("name",), f"the crowd's id {aid} is already in the cast: give the crowd another name:")
                break
            entry = {"kind": cr.get("kind", "human"), "seed": (seed + i) if isinstance(seed, int) else f"{seed}{i}"}
            if cr.get("from") is not None:
                entry = {"from": cr["from"], "seed": entry["seed"]}
            entry.update(cr.get("with") or {})
            look = resolve(film, path + ("with",), entry)
            if look is None:
                break
            look["at"] = list(spot)
            look["h"] = round(math.degrees(math.atan2(cy - spot[1], cx - spot[0])) + rng.uniform(-50, 50), 1)
            cast[aid] = look
            if do == "wander":
                action.append({"who": aid, "do": "wander", "area": list(area), "seed": entry["seed"], "at": 0})
    spec["action"] = action


# ---------- schema and reference ----------
def extend_schema(top, defs, lib):
    styles, outfits = sorted(lib.get("styles") or {}), sorted(lib.get("outfits") or {})
    themed = sorted(n for n, p in (lib.get("palettes") or {}).items() if (p or {}).get("theme"))
    actor = defs["actor"]["properties"]
    names = sorted(lib.get("characters") or {}) + variant_names(lib)
    if names:
        actor["from"] = {"enum": names, "description": "a library character, or one of its variants (mira/winter)"}
    actor["style"] = {"enum": styles, "description": "a body style from library/styles (chibi, lanky, realistic): proportions"} if styles else {"type": "string"}
    actor["wear"] = {"type": "array", "items": {"enum": outfits} if outfits else {"type": "string"},
                     "description": "outfits from library/outfits, layered in order over the character (extras add up)"}
    top["theme"] = {"anyOf": [{"enum": themed} if themed else {"type": "string"},
                              {"type": "object", "additionalProperties": {"type": "string"}}],
                    "description": "remap colour names for the whole film: a palette's theme (dusk), or {blush: '#c58fb8', from: dusk}"}
    crowd = {"type": "object", "additionalProperties": False, "required": ["count"],
             "properties": {"count": {"type": "number"}, "seed": {"anyOf": [{"type": "number"}, {"type": "string"}]},
                            "kind": {"type": "string"}, "from": {"type": "string"},
                            "area": {"type": "array", "items": {"type": "number"}, "minItems": 4, "maxItems": 4},
                            "gap": {"type": "number"}, "do": {"enum": list(CROWD_DO)}, "name": {"type": "string", "pattern": "^[a-z][a-z0-9_]*$"},
                            "with": {"type": "object"}}}
    for k, v in CROWD_KEYS.items():
        crowd["properties"][k]["description"] = v
    defs["crowd"] = crowd
    top["crowd"] = {"anyOf": [{"$ref": "#/$defs/crowd"}, {"type": "array", "items": {"$ref": "#/$defs/crowd"}}],
                    "description": "a seeded crowd: N people spread over an area, wandering or idle"}


TOP_DOC = {"theme": "remap colour names for the whole film (a palette's theme, or a map)", "crowd": "a seeded crowd (count, seed, area, gap, do: wander | idle)"}
CAST_DOC = {"style": "a body style: proportions from library/styles (chibi, lanky, realistic)",
            "wear": "outfits from library/outfits layered over the character, in order (extras add up)",
            "proportions": "{head, leg, torso, arm, width}: the body's own sizes, 1 = an adult's (over the age's)"}


def reference(lib, parts) -> list[str]:
    out = ["", "## Making characters", "",
           "How a cast entry is merged: `from:` (a library character, or `name/variant`) -> `style:` -> each outfit in `wear:` "
           "(lists such as `extras` add up) -> the entry's own keys (they win; a list replaces). See docs/architecture.md, "
           "section Making characters.", "",
           "```yaml", "theme: dusk                         # or {from: dusk, blush: '#c58fb8'}: colour names remapped for the film",
           "cast:", "  kit:  {from: mira/winter}         # a variant from library/characters/mira.yaml",
           "  bo:   {kind: human, style: chibi, skin: monk-07, wear: [backpacker], hair: {style: afro, color: black-hair}}",
           "  tall: {from: ada, style: lanky, extras: [beanie, round_glasses, umbrella]}",
           "  pup:  {from: rex, proportions: {head: 1.3, leg: .8}}",
           "  fox:  {kind: quad, species: fox}",
           "crowd: {count: 8, seed: 40, area: [30, 30, 170, 90], gap: 16, do: wander}",
           "```", "", "| key | where | what it is |", "|---|---|---|"]
    out += [f"| `{k}` | top | {v} |" for k, v in TOP_DOC.items()]
    out += [f"| `{k}` | cast entry | {v} |" for k, v in CAST_DOC.items()]
    out += [f"| `crowd.{k}` | crowd | {v} |" for k, v in CROWD_KEYS.items()]
    out += ["", "### Parts (`extras:` and `hair: {style}`)", "",
            "One file each in `src/parts/<folder>/`; a part sits on a socket of the body and is drawn in a layer. "
            "`extras: [cap, {type: scarf, color: mint}]` (a map gives the part's params).", "",
            "| part | socket | layer | fits | not with | params | what it is |", "|---|---|---|---|---|---|---|"]
    for p in parts:
        out.append(f"| `{p['name']}` | {p.get('socket') or ''} | {p.get('layer') or ''} | {', '.join(p.get('fits') or [])} | "
                   f"{', '.join(p.get('excludes') or [])} | {', '.join(f'{k}={json.dumps(v)}' for k, v in (p.get('params') or {}).items())} | {p['doc']} |")
    for kind, title in (("palettes", "Palettes (colour names; `theme:`)"), ("styles", "Body styles (`style:`)"),
                        ("outfits", "Outfits (`wear:`)"), ("pools", "Seed pools (`seed:` and crowds)"), ("species", "Species (`kind: quad, species: ...`)")):
        items = lib.get(kind) or {}
        if not items:
            continue
        out += ["", f"### {title}", "", "| name | what it is |", "|---|---|"]
        for n, v in items.items():
            extra = ""
            if kind == "palettes":
                cols = list(((v or {}).get("colors") or {}))
                extra = (f"<br>colours: {', '.join(f'`{c}`' for c in cols)}" if cols else "") + ("<br>a theme: `theme: " + n + "`" if (v or {}).get("theme") else "")
                extra += f"<br>credit: {(v or {}).get('credit')}" if (v or {}).get("credit") else ""
            out.append(f"| `{n}` | {(v or {}).get('doc', '')}{extra} |")
    vs = variant_names(lib)
    if vs:
        out += ["", "Variants (`from: NAME/VARIANT`): " + ", ".join(f"`{v}`" for v in vs)]
    return out


# ---------- bin/film character NAME: one still sheet ----------
def character_spec(film_like, what, lib):
    """NAME (library), NAME/VARIANT, or a YAML map ('{from: ada, style: lanky}') -> (label, flat spec, problems)."""
    import yaml as _yaml
    probs: list[str] = []

    class _F:                                               # the bits of a Film that resolve() uses
        library = lib

        def problem(self, path, msg):
            probs.append(f"{'.'.join(str(p) for p in path)}: {msg}" if path else msg)
    spec = _yaml.safe_load(what) if what.strip().startswith("{") else {"from": what}
    if not isinstance(spec, dict):
        return what, None, [f"{what}: give a library character, NAME/VARIANT, or a map like '{{from: ada, style: lanky}}'"]
    flat = resolve(_F(), (), spec)
    import hashlib
    label = what if not what.strip().startswith("{") else \
        f"{spec.get('from') or spec.get('kind') or 'character'}+{hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:6]}"
    return re.sub(r"[^a-z0-9/+_-]+", "-", str(label).lower()).strip("-"), flat, probs


def character_sheet(label, flat, lib, out, page_html, plugin_files, Page, size=(2400, 1800), theme=None, style=None, plugins=None):
    """Draw scenes/cast-sheet/sheet.js's sheet:NAME clip for one character (every mood at 8 headings, sitting,
    walking) and save it as a PNG. -> (page errors (empty when clean), the moods drawn ([] for a kind without moods))."""
    lib = dict(lib)
    lib["characters"] = dict(lib.get("characters") or {})
    lib["characters"][label] = flat
    sheet = ROOT / "scenes" / "cast-sheet" / "sheet.js"                    # after window.__LIBRARY (it reads it when it loads)
    spec = {}
    if theme:
        spec["theme"] = theme
    if style:
        spec["style"] = style
    style_boot = ""
    if style:
        style_boot = (
            "\n<script>(function(){ if (!window.PM || !PM.styleOf) return; const probs=[]; "
            "const st = PM.styleOf(window.__SPEC && window.__SPEC.style, (p,m)=>probs.push(m)); "
            "if (st){ if (st.css()){ const sc=document.createElement('style'); sc.id='pm-style-css'; sc.textContent=st.css(); document.head.appendChild(sc); } "
            "st.activate(); } })();</script>"
        )
    html = page_html(f"character {label}", plugin_files(plugins), lib, spec or None, False).replace(
        "\n</body></html>", f"{style_boot}\n<script>\n{sheet.read_text()}\n//# sourceURL={sheet.resolve().as_uri()}\n</script>\n</body></html>")
    with Page(html, size) as p:
        p.pg.evaluate("n => window.__seek('sheet:' + n, 0)", label)
        p.pg.wait_for_timeout(100)
        out.parent.mkdir(parents=True, exist_ok=True)
        import film_chromium
        film_chromium.screenshot(p.pg, path=str(out))
        moods = p.pg.evaluate("k => { const d = PM.get('kind', k); return d && 'mood' in d.params ? ['happy', 'neutral', 'sad', 'surprised'] : []; }", flat.get("kind") or "human")
        return list(p.errors), moods
