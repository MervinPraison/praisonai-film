"""A small Fountain (screenplay plain text, fountain.io) reader that writes a film YAML: `bin/film from-script story.fountain`.

Written here from the format's rules (no third-party code). What it maps:
  INT./EXT. heading      the set (a library set named by the place: KITCHEN, PARK, STREET, GARDEN, LIVING ROOM, CAFE,
                         OFFICE) and env.time (DAY, NIGHT, DAWN/MORNING, DUSK/EVENING, SUNSET/GOLDEN); RAIN, SNOW, FOG in
                         the heading or the action give env.weather
  CHARACTER cue          a cast member from library/characters (NANA ROSE -> nana-rose), each starting on a set mark
  dialogue               say; a (parenthetical) that is a mood (happy, sad, surprised, neutral) gives the line's mood
  action lines           "X walks to the bench", "X sits (on the bench)", "X waves (at Y)", "X enters", "X leaves"
Anything it cannot map becomes a `# TODO:` comment in the YAML, never a guess, and the YAML checks clean.
"""
from __future__ import annotations

import re

PLACES = [("living room", "living_room"), ("lounge", "living_room"), ("kitchen", "kitchen"), ("park", "park"), ("street", "street_corner"),
          ("road", "street_corner"), ("garden", "garden"), ("yard", "garden"), ("cafe", "cafe"), ("café", "cafe"), ("coffee", "cafe"),
          ("office", "office")]
TIMES = [("night", "night"), ("midnight", "night"), ("dawn", "dawn"), ("morning", "dawn"), ("dusk", "dusk"), ("evening", "dusk"),
         ("sunset", "golden"), ("golden", "golden"), ("afternoon", "golden"), ("day", "day"), ("noon", "day")]
WEATHER = [("rain", "rain"), ("raining", "rain"), ("snow", "snow"), ("fog", "fog"), ("mist", "fog"), ("wind", "wind")]
MOODS = {"happy", "sad", "surprised", "neutral"}
HEADING = re.compile(r"^(\.(?!\.)|(INT|EXT|EST|INT\.?/EXT|I/E)[\.\s])", re.I)
CUE = re.compile(r"^(@)?([A-Z][A-Z0-9 .'\-]*?)(\s*\(.*\))?\s*(\^)?$")


def _word(text, table):
    t = text.lower()
    return next((v for k, v in table if re.search(r"\b" + re.escape(k) + r"\b", t)), None)


def parse(text: str):
    """-> {title, scenes: [{heading, items: [(kind, ...)]}]}: kind heading/action/say."""
    lines = text.replace("\r\n", "\n").split("\n")
    title, i = None, 0
    if lines and re.match(r"^\s*title\s*:", lines[0], re.I):                  # the title page: key: value lines, then a blank line
        while i < len(lines) and lines[i].strip():
            m = re.match(r"^\s*title\s*:\s*(.*)$", lines[i], re.I)
            if m:
                title = m.group(1).strip() or None
            i += 1
    scenes, cur = [], None
    blank_before = True
    while i < len(lines):
        ln = lines[i].rstrip()
        s = ln.strip()
        if not s or s.startswith(("[[", "/*", "=", "#", ">")) or (s.upper() == s and s.endswith("TO:")):   # notes, sections, transitions
            blank_before = not s or blank_before
            i += 1
            continue
        if blank_before and HEADING.match(s):
            cur = {"heading": s.lstrip("."), "items": []}
            scenes.append(cur)
            i += 1
            blank_before = False
            continue
        if cur is None:
            cur = {"heading": "", "items": []}
            scenes.append(cur)
        nxt = lines[i + 1].strip() if i + 1 < len(lines) else ""
        m = CUE.match(s)
        if blank_before and m and nxt and (m.group(1) or (s == s.upper() and any(c.isalpha() for c in s))) and not s.endswith(":"):
            name = m.group(2).strip()
            i += 1
            mood = None
            buf = []
            while i < len(lines) and lines[i].strip():
                t = lines[i].strip()
                if t.startswith("(") and t.endswith(")"):
                    if buf:
                        cur["items"].append(("say", name, " ".join(buf), mood))
                        buf = []
                    mood = t[1:-1].strip().lower()
                else:
                    buf.append(t)
                i += 1
            if buf:
                cur["items"].append(("say", name, " ".join(buf), mood))
            blank_before = True
            continue
        cur["items"].append(("action", s.lstrip("!")))
        blank_before = False
        i += 1
    return {"title": title, "scenes": scenes}


def to_film(text: str, library: dict, name: str = "story") -> str:
    """Fountain text -> film YAML (a string, with # TODO: comments for what it could not map)."""
    doc = parse(text)
    todo = []
    scenes = doc["scenes"] or [{"heading": "", "items": []}]
    sc = scenes[0]
    for other in scenes[1:]:
        todo.append(f"another scene ({other['heading']}): a film is one set; make it its own film")
    head = sc["heading"]
    set_name = _word(head, PLACES)
    if not set_name or set_name not in library.get("sets", {}):
        todo.append(f"no library set for the place in '{head or '(no heading)'}': using park")
        set_name = "park"
    st = library["sets"][set_name]
    pids = {p["id"]: p for p in st.get("props") or [] if p.get("id")}
    marks = st.get("marks") or {}
    env = {}
    t = _word(head, TIMES)
    if t:
        env["time"] = t
    w = _word(head + " " + " ".join(x[1] for x in sc["items"] if x[0] == "action"), WEATHER)
    if w:
        env["weather"] = w
    chars = library.get("characters", {})
    people = sorted(k for k, v in chars.items() if (v or {}).get("kind") == "human")
    cast, order = {}, []

    def actor(cue):
        key = re.sub(r"\s*\(.*\)$", "", cue).strip().lower().replace(" ", "-")
        if key in cast:
            return cast[key]["id"]
        lib = key if key in chars else None
        if not lib:
            spare = [p for p in people if p not in {c["from"] for c in cast.values()}]
            lib = spare[0] if spare else people[0]
            todo.append(f"{cue} is not in library/characters: cast as {lib} (add library/characters/{key}.yaml to use their own look)")
        aid = re.sub(r"[^a-z0-9_]", "_", key)
        cast[key] = {"id": aid, "from": lib, "name": cue.title()}
        order.append(key)
        return aid

    steps = []
    seat_marks = [k for k, m in marks.items() if m.get("sit")]
    names = lambda: {c["name"].lower(): c["id"] for c in cast.values()}

    def place_of(phrase):
        p = phrase.lower()
        for k, m in marks.items():
            if re.search(r"\b" + re.escape(k.lower()) + r"\b", p) and len(k) > 1:
                return f"mark.{k}"
        for pid, pr in pids.items():
            words = {pid.rstrip("0123456789"), str(pr.get("type", "")).replace("_", " ")}
            if any(wd and re.search(r"\b" + re.escape(wd) + r"s?\b", p) for wd in words):
                return f"{pid}.front"
        return None

    for it in sc["items"]:
        if it[0] == "say":
            who = actor(it[1])
            step = {"who": who, "do": "say", "text": it[2]}
            if it[3]:
                if it[3] in MOODS:
                    step["mood"] = it[3]
                else:
                    steps.append(("# TODO", f"({it[3]}) for {it[1]}: not a mood ({', '.join(sorted(MOODS))})"))
            steps.append(("step", step))
            continue
        line = it[1]
        m = re.match(r"^([A-Z][A-Za-z\- ]*?)\s+(walks|goes|runs|heads|crosses|sits|sits down|waves|enters|comes in|leaves|exits|goes out)\b(.*)$", line)
        if not m:
            steps.append(("# TODO", line))
            continue
        who_name, verb, rest = m.group(1).strip(), m.group(2), m.group(3).strip(" .")
        if who_name.lower() not in names() and who_name.upper() == who_name.upper():
            actor(who_name.upper())
        who = names().get(who_name.lower())
        if not who:
            steps.append(("# TODO", line))
            continue
        if verb in ("walks", "goes", "runs", "heads", "crosses"):
            to = place_of(rest)
            if to:
                steps.append(("step", {"who": who, "do": "run" if verb == "runs" else "walk", "to": to}))
            else:
                steps.append(("# TODO", f"{line} (no place in the set called that: {', '.join(pids)})"))
        elif verb.startswith("sits"):
            to = place_of(rest)
            pid = to.split(".")[0] if to else None
            mk = next((k for k in seat_marks if pid and str(marks[k].get("sit", "")).startswith(pid + ".")), None) if to else None
            mk = mk or next((k for k in seat_marks if not any(s[1].get("on") == f"mark.{k}" for s in steps if s[0] == "step")), None)
            if mk:
                steps.append(("step", {"who": who, "do": "sit", "on": f"mark.{mk}"}))
            else:
                steps.append(("# TODO", f"{line} (no free seat mark in {set_name})"))
        elif verb == "waves":
            tgt = next((v for n, v in names().items() if re.search(r"\b" + re.escape(n) + r"\b", rest.lower())), None)
            steps.append(("step", dict({"who": who, "do": "wave"}, **({"to": tgt} if tgt and tgt != who else {}))))
        elif verb in ("enters", "comes in"):
            steps.append(("step", {"who": who, "do": "enter", "from": "left", "to": place_of(rest) or f"mark.{next(iter(marks))}"} if marks else
                          {"who": who, "do": "enter", "from": "left"}))
        else:
            steps.append(("step", {"who": who, "do": "exit", "to": "right"}))
    # where each cast member starts: a mark each (in the order they appear), not one somebody walks or sits to first
    sent = {v for s in steps if s[0] == "step" for v in (s[1].get("to"), s[1].get("on")) if v}
    free = sorted((k for k in marks if f"mark.{k}" not in sent and marks[k].get("at") not in sent), key=lambda k: bool(marks[k].get("sit")))   # standing marks first
    enters = {s[1]["who"] for s in steps if s[0] == "step" and s[1]["do"] == "enter"}
    q = lambda v: '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'
    flow = lambda d: "{" + ", ".join(f"{k}: {q(v) if k in ('text', 'name') else v}" for k, v in d.items()) + "}"
    out = ["# yaml-language-server: $schema=../schema/film.schema.json",
           f"# made by bin/film from-script from a Fountain screenplay: check it (bin/film check), then fix every TODO"]
    out += [f"# TODO: {t}" for t in todo]
    out.append(f"title: {q(doc['title'] or name.replace('-', ' ').capitalize())}")
    out.append(f"set: {set_name}")
    if env:
        out.append("env: " + flow(env))
    out.append("cast:")
    def where(k):                                                     # a mark's spot, near enough: its prop's place
        pr = pids.get(str(marks[k].get("at", "")).split(".")[0]) or {}
        return pr.get("at") or [0, 0]
    chosen = []
    for key in order:
        c = cast[key]
        at = ""
        if c["id"] not in enters and free:
            k = max(free, key=lambda k: (min([((where(k)[0] - where(j)[0]) ** 2 + (where(k)[1] - where(j)[1]) ** 2) for j in chosen] or [0]),
                                         -bool(marks[k].get("sit"))))   # the free mark farthest from the others' (standing ones first)
            free.remove(k)
            chosen.append(k)
            at = f", at: {marks[k]['at']}"
        out.append(f"  {c['id']}: {{from: {c['from']}, name: {q(c['name'])}{at}}}")
    if not order:
        out.append("  someone: {kind: human}   # TODO: no character speaks or acts in the script")
    out.append("action:")
    if not any(s[0] == "step" for s in steps):
        first = cast[order[0]]["id"] if order else "someone"
        steps.append(("step", {"who": first, "do": "wait", "dur": 2}))
    for kind, v in steps:
        out.append(f"  # TODO: {v}" if kind == "# TODO" else f"  - {flow(v)}")
    out += ["cameras:", "  wide: {preset: master}", "edits:", "  cut: {auto: true, seed: 1}", ""]
    return "\n".join(out)
