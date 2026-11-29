"""Per film and edit (lane hand): every shot of bin/film check's explain (measure off), with its faults, whether it is
least bad, pinned or adjusted. JSON lines; the same script runs at any root (before/after a change).

    python3 tools/preqa/_hand_probe.py [ROOT] [FILM ...]"""
import importlib.util
import json
import sys
from importlib.machinery import SourceFileLoader
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 and Path(sys.argv[1]).is_dir() else Path(__file__).resolve().parents[2]
names = [a for a in sys.argv[1:] if not Path(a).is_dir()]
sys.path.insert(0, str(ROOT / "bin"))
loader = SourceFileLoader("film_cli_hp", str(ROOT / "bin" / "film"))
spec = importlib.util.spec_from_loader("film_cli_hp", loader)
fm = importlib.util.module_from_spec(spec)
loader.exec_module(fm)
cat = fm.catalog()
for f in sorted((ROOT / "films").glob("*.yaml")):
    if names and f.stem not in names:
        continue
    film = fm.Film(f)
    sp, probs, ex, _ = fm.check_film(film, cat=cat, measure=False)
    out = {"root": str(ROOT), "film": f.stem, "problems": [str(p)[:200] for p in probs][:20], "edits": {}}
    for e, shots in ex.items():
        out["edits"][e] = [{"t0": s["t0"], "t1": s["t1"], "camera": s["camera"], "idiom": s["idiom"], "least_bad": s["why"].startswith("nothing passed"),
                            "pinned": bool(s.get("pinned")), "adjusted": s.get("adjusted"), "faults": s.get("faults") or (s["why"][:300] if s["why"].startswith("nothing passed") else [])}
                           for s in shots]
    print(json.dumps(out), flush=True)
