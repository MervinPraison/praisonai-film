"""check: no_clean_camera (G1, docs/gaps.md Z2h). After staging, every shot of an automatic edit has at least one
candidate camera that passes every rule; a shot where none passes (the edit settles for a least-bad camera) fails the
gate here, naming the shot and the rules the least-bad camera breaks, in seconds, before the measured camera search
and any render. The verdicts are the edit's own: its candidate cameras judged by its rules on the staged scene (the
unmeasured compile, bin/film check without the measured render). A shot least bad only by the measured render is
caught later, at G2.

Strict per film: an error only for the films listed in src/checks/no_clean_camera.yaml (strict:, those at 0 least-bad
shots); every other film gets the same lines as warnings (ctx.warn), so the gate goes on until its shots are cleared."""
import os
from pathlib import Path

import yaml

LIST = Path(__file__).with_suffix(".yaml")


def strict() -> set:
    f = Path(os.environ.get("FILM_NO_CLEAN_CAMERA_LIST") or LIST)       # a test's own list
    return set((yaml.safe_load(f.read_text()) or {}).get("strict") or [])
NAME = "no_clean_camera"
KIND = "check"
TIER = "G1"
DOC = "every automatic shot has a camera that passes every rule on the staged scene"


def run(ctx):
    out = []
    for edit, shots in sorted(ctx.pre_explain().items()):
        for s in shots:
            why = s.get("why") or ""
            if not why.startswith("nothing passed"):
                continue
            rules = why.split("least bad: ", 1)[1] if "least bad: " in why else why
            who = s.get("subject") or s.get("who") or ""
            out.append(f"edit {edit}: shot {s['t0']:.2f}-{s['t1']:.2f} s ({s.get('idiom', '?')}{' ' + who if who else ''}): "
                       f"no camera passes every rule; the least bad breaks: {rules[:240]}")
    if Path(str(ctx.path)).stem in strict():
        return out
    for m in out:
        ctx.warn(f"[{NAME}] {m}")
    return []
