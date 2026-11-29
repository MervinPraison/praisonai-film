"""The labelled frame set (tests/labels/<film>.yaml): every `problem:` line of a reviewer's review.md as a fault label
{t0, t1, class, rules, text}, plus as many `ok` frames (times the reviewer did not flag) for the film.

    python3 tools/preqa/labels.py [ROUND_DIR] [--write]      (default: examples-r3 on the external drive)
    python3 tools/preqa/labels.py examples-r10 --ok-from-stills --write --force   (the current labels, lane cal2)

--ok-from-stills (rounds 9+, one still every 1 s, every still read or carried as ok): the ok frames are every still
(s-NN.NNs.png) outside every fault's range, not a spread of n times. A round-10 review restates each round-9 line it
marks STILL as a `problem:` line, so the round-10 file alone is today's picture (`stills_restated` checks it).

A label's class comes from its words (CLASSES below, first match wins; `rules` lists every rule a phrase maps to);
`rules: []` means no rule plugin judges it (a missing rule). Written once and then read by hand: edit the YAML, not
this file, to correct a label (--write refuses to overwrite a file without --force)."""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
TMP = Path(os.environ.get("FILM_REVIEW_ROOT", str(Path.home() / ".cache" / "aifilm-review")))
LABELS = ROOT / "tests" / "labels"

# (class, rule ids or [], pattern on the lower-cased problem text[, rule ids it rules out]); every matching row's rules
# are kept, the first matching row names the class. A row's fourth item drops those rules whatever else matched:
# a pole in FRONT of someone is a screen fault, not a body through a prop (FK1: no world intersection), and an eye
# drawn on the hair is a drawing fault, not a back of the head (round 10).
CLASSES = [
    ("drawing fault", [], r"eye (?:on the side of his face )?(?:is )?drawn on", ["back_of_head"]),
    ("pole in front of the scene", [], r"post runs|pole through|post run|runs? full height|pole run|stands? in front of (?:\w+ )?as|stands right in front of the mailbox post", ["interpenetration"]),
    ("back of head", ["back_of_head"], r"from behind|backs? of (?:\w+'s |her |his |their )?(?:the )?(?:heads?|beanie)|back to camera|afro"),
    ("body through body or furniture", ["interpenetration"], r"through|inside|pressed|overlap|sinks into|pushed into|intersect|touching"),
    ("cut by the frame edge", ["edge_crop", "cut_by_frame_edge"], r"\bcut by|crops?\b|cuts in|cut by the|cropped"),
    ("mostly empty ground", ["empty_frame"], r"empty (?:paving|grass|ground|floor|dusk)|half the frame is empty|mostly empty|frame empty"),
    ("action not seen", ["action_seen"], r"not visible|nobody sits|never seen|no keys|unreadable|off frame"),
    ("last shot too wide", ["last_shot_medium"], r"last shot"),
    ("face hidden", ["face_hidden"], r"face hidden|half hidden"),
    ("bubble without tail", ["bubble_tail"], r"bubble"),
    ("hangs from", ["hangs_from"], r"hangs|hanging|detached"),
    ("speaker small on a wide", [], r"high wide|plays on (?:the )?(?:very high )?(?:establishing )?wides?|tiny|small \(|~\d+% (?:of )?frame height"),
    ("tangent behind a head", [], r"behind (?:\w+'s )?head|growing out"),
    ("pole in front of the scene", [], r"post runs|pole through|post run"),
    ("drawing fault", [], r"stick|disc|spike|blank back walls"),
]
SKIP = re.compile(r"doesn't load|timeout", re.I)
TIME = re.compile(r"(\d+(?:\.\d+)?)\s*(?:-\s*(\d+(?:\.\d+)?))?\s*s\b")


def classify(text: str):
    low, cls, rules, drop = text.lower(), None, [], set()
    for name, rs, pat, *no in CLASSES:
        if re.search(pat, low):
            cls = cls or name
            rules += [r for r in rs if r not in rules]
            drop |= set(no[0] if no else [])
    return cls or "unclassified", [r for r in rules if r not in drop]


def parse(review: Path) -> dict:
    """{film, duration_s, faults: [...], skipped: [...]} from one review.md."""
    text = review.read_text()
    dur = re.search(r"frames, ([\d.]+) s\b", text)
    out = {"film": review.parent.name, "round": review.parent.parent.name, "duration_s": float(dur.group(1)) if dur else None,
           "faults": [], "skipped": []}
    for line in text.splitlines():
        if not line.startswith("problem:"):
            continue
        body = line[len("problem:"):].strip()
        what, _, when = body.rpartition("time:") if "time:" in body else (body, "", "")
        if SKIP.search(body) or not when:
            out["skipped"].append(body)
            continue
        cls, rules = classify(what)
        for m in TIME.finditer(when):
            t0 = float(m.group(1))
            t1 = float(m.group(2)) if m.group(2) else t0
            out["faults"].append({"t0": t0, "t1": t1, "class": cls, "rules": rules, "text": what.strip().rstrip(";")})
    return out


def ok_frames(faults: list, dur: float, n: int) -> list:
    """n times spread over the film that are at least 0.5 s from every fault's range (the reviewer saw them and did not
    flag them: the review checked every shot's start, middle and end)."""
    if not dur or n <= 0:
        return []
    free = [round(x * .05, 2) for x in range(int(.4 / .05), int((dur - .4) / .05))]
    free = [t for t in free if all(t < f["t0"] - .5 or t > f["t1"] + .5 for f in faults)]
    if not free:
        return []
    step = max(1, len(free) // n)
    return free[::step][:n]


STILL = re.compile(r'^- r9 "(.*)" \(([^)]*)\): STILL', re.M)


def still_frames(folder: Path, faults: list) -> list:
    """every still the round saved (s-NN.NNs.png) outside every fault's range: the reviewer read it or carried an ok."""
    ts = sorted({float(m.group(1)) for p in folder.glob("s-*.png") if (m := re.match(r"s-(\d+(?:\.\d+)?)s\.png$", p.name))})
    return [t for t in ts if all(t < f["t0"] - .25 or t > f["t1"] + .25 for f in faults)]


def stills_restated(review: Path, faults: list) -> list:
    """round-9 lines a round-10 review marks STILL whose times no `problem:` line of this round covers (should be [])."""
    out = []
    for m in STILL.finditer(review.read_text()):
        for tm in TIME.finditer(m.group(2) + " s"):
            t0 = float(tm.group(1))
            if not any(f["t0"] - .01 <= t0 <= f["t1"] + .01 for f in faults):
                out.append({"t0": t0, "text": m.group(1)})
    return out


def build(review: Path, from_stills: bool = False) -> dict:
    r = parse(review)
    ok = still_frames(review.parent, r["faults"]) if from_stills else ok_frames(r["faults"], r["duration_s"], len(r["faults"]))
    lab = {"film": r["film"], "source": str(review), "duration_s": r["duration_s"], "faults": r["faults"], "ok": ok,
           "skipped": r["skipped"]}
    if from_stills:
        lab["ok_from"] = "every still outside every fault range"
        # every still of the round: a still outside every fault naming a rule is a negative for that rule
        lab["stills"] = still_frames(review.parent, [])
        miss = stills_restated(review, r["faults"])
        if miss:
            lab["still_not_restated"] = miss
    return lab


def load(folder: Path = LABELS) -> dict:
    return {p.stem: yaml.safe_load(p.read_text()) for p in sorted(Path(folder).glob("*.yaml"))}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("round", nargs="?", type=Path, default=TMP / "examples-r3")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--ok-from-stills", action="store_true", help="ok frames = every still outside every fault (rounds 9+)")
    a = ap.parse_args(argv)
    if not a.round.exists() and (TMP / a.round).exists():
        a.round = TMP / a.round
    for rv in sorted(a.round.glob("*/review.md")):
        lab = build(rv, a.ok_from_stills)
        n_none = sum(1 for f in lab["faults"] if not f["rules"])
        print(f"{lab['film']}: {len(lab['faults'])} faults ({n_none} no rule), {len(lab['ok'])} ok, {len(lab['skipped'])} skipped"
              + (f", {len(lab['still_not_restated'])} STILL lines not restated" if lab.get("still_not_restated") else ""))
        if a.write:
            p = LABELS / f"{lab['film']}.yaml"
            if p.exists() and not a.force:
                print(f"  {p} exists (--force to overwrite)", file=sys.stderr)
                continue
            LABELS.mkdir(parents=True, exist_ok=True)
            p.write_text(f"# Labelled frames of {lab['film']} from the reviewer's {rv.parent.parent.name}/{lab['film']}/review.md "
                         "(tools/preqa/labels.py; edit by hand to correct a label). faults: what the reviewer flagged, its\n"
                         "# class and the rule ids that should catch it ([] = no rule plugin judges it); ok: times not flagged.\n"
                         + yaml.safe_dump(lab, sort_keys=False, width=140, allow_unicode=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
