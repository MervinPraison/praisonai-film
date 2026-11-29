"""SDK validation on brand-new unseen story YAMLs (pure story/set/cast/action + auto edit, zero custom cameras or
hand-tuned coordinates). Verifies that arbitrary new stories across different sets (park, garden, living_room,
street_corner) compile with 0 problems, 0 least-bad shots, and pass the full G0-G3 quality gate automatically."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_film import ROOT, cat, fm  # noqa: E402,F401

STORIES: dict[str, str] = {
    "park_meetup": """title: Park meetup
set: park
cast:
  nana: {from: nana-rose, at: bench.front, facing: pond}
  leo: {from: leo, at: pond.front, facing: bench}
  rex: {from: rex, at: rock.front, facing: nana}
action:
  - {who: nana, do: sit, on: bench.seat_l}
  - {who: leo, do: say, text: "Watch Rex jump, Nana!", to: nana, mood: happy, after: prev}
  - {who: rex, do: jump, anticipate: 0.4, dur: 2.0, squash: 0.4, after: prev}
  - {who: nana, do: say, text: "What a great jump, Rex!", to: leo, mood: happy, after: prev}
  - {who: nana, do: wave, to: leo}
edits:
  cut: {auto: true, seed: 1}
""",
    "garden_visit": """title: Garden visit
set: garden
cast:
  mira: {from: mira, at: house.front, facing: tree}
  sam: {from: sam, at: tree.front, facing: house}
action:
  - {who: sam, do: say, text: "Good morning, Mira! Lovely garden.", to: mira, mood: happy}
  - {who: mira, do: say, text: "Thanks Sam! Come see the flowers.", to: sam, mood: happy, after: prev}
  - {who: mira, do: wave, to: sam, after: prev}
edits:
  cut: {auto: true, seed: 1}
""",
    "living_room_evening": """title: Evening show
set: living_room
env: {time: dusk}
cast:
  ada: {from: ada, at: sofa.front, facing: tv}
  leo: {from: leo, at: chair.front, facing: ada}
action:
  - {who: ada, do: sit, on: sofa.seat_l}
  - {who: leo, do: sit, on: chair.seat}
  - {who: ada, do: say, text: "Come sit down, the film is starting!", to: leo, mood: happy, after: prev}
  - {who: leo, do: say, text: "Ooh, this is my favourite part!", to: ada, mood: happy, after: prev}
  - {who: leo, do: point, at: tv}
edits:
  cut: {auto: true, seed: 1}
""",
    "kitchen_morning": """title: Kitchen morning
set: kitchen
cast:
  nana: {from: nana-rose, at: counter.front}
  leo: {from: leo, at: table.front, facing: nana}
action:
  - {who: nana, do: say, text: "Breakfast is almost ready!", to: leo, at: 2.5, mood: happy}
  - {who: leo, do: say, text: "Smells wonderful, Nana!", to: nana, after: prev, mood: happy}
  - {who: leo, do: jump, after: prev}
edits:
  cut: {auto: true, seed: 1}
""",
    "street_hello": """title: Street hello
set: street_corner
cast:
  priya: {from: priya, at: bench.front, facing: main_road}
  sam: {from: sam, at: bakery.front, facing: bench}
action:
  - {who: priya, do: sit, on: bench.seat_l}
  - {who: sam, do: say, text: "Good morning, Priya! Fresh bread today.", to: priya, mood: happy, after: prev}
  - {who: priya, do: say, text: "Save me a warm loaf, Sam!", to: sam, mood: happy, after: prev}
  - {who: sam, do: wave, to: priya, after: prev}
edits:
  cut: {auto: true, seed: 1}
""",
}


@pytest.mark.parametrize("name", sorted(STORIES))
def test_unseen_sdk_story_compiles_cleanly_with_zero_least_bad(tmp_path, cat, name):
    """Any brand-new story authored with only set/cast/action + auto edit compiles with 0 problems and 0 least-bad."""
    f = tmp_path / f"{name}.yaml"
    f.write_text(STORIES[name])
    film = fm.Film(f)
    _, probs, ex_all, _ = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], (name, probs)
    rows = ex_all["cut"]
    assert len(rows) >= 2, rows
    bad = [r for r in rows if r.get("why", "").startswith("nothing passed")]
    assert bad == [], (name, [(r["t0"], r["idiom"], r["camera"], r["why"]) for r in bad])
    back = [r for r in rows if "back in a two-shot" in r.get("why", "")]
    assert back == [], (name, [(r["t0"], r["idiom"], r["camera"], r["why"]) for r in back])


def test_child_sitting_on_sofa_seat_keeps_knees_clear_of_sofa_base(tmp_path, cat):
    """(SDK1d) A child (leo) seated on sofa.seat_r must not have knees interpenetrating the sofa base."""
    f = tmp_path / "sofa_child.yaml"
    f.write_text("""title: Sofa child
set: living_room
cast:
  leo: {from: leo, at: sofa.front, facing: tv}
action:
  - {who: leo, do: sit, on: sofa.seat_r}
  - {who: leo, do: wave}
edits:
  cut: {auto: true, seed: 1}
""")
    film = fm.Film(f)
    _, probs, ex_all, _ = fm.check_film(film, cat=cat, measure=False)
    assert probs == [], probs
    bad = [r for r in ex_all["cut"] if "drawn inside the sofa" in r.get("why", "")]
    assert bad == [], bad


def test_every_library_set_mark_stays_clear_of_props_at_every_heading(tmp_path, cat):
    """(SDK1g) Standing at any advertised mark.* of any library set must keep feet clear of props at every heading."""
    import yaml
    bad = []
    for p in sorted((ROOT / "library" / "sets").glob("*.yaml")):
        marks = list((yaml.safe_load(p.read_text()).get("marks") or {}).keys())
        for m in marks:
            for h in (0, 90, 180, 270):
                f = tmp_path / f"{p.stem}_{m}_{h}.yaml"
                f.write_text(f"title: Mark {p.stem} {m}\nset: {p.stem}\ncast:\n  ada: {{from: ada, at: mark.{m}, h: {h}}}\n"
                             "action:\n  - {who: ada, do: wave, dur: 1}\ncameras:\n  wide: {preset: master}\nedits:\n  cut: [[0, wide]]\n")
                _, probs, _, _ = fm.check_film(fm.Film(f), cat=cat, measure=False)
                if probs:
                    bad.append((p.stem, m, h, probs[0]))
                    break
    assert bad == [], bad
