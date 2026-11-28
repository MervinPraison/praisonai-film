"""Per film, the automatic cut's shots that settled for a least-bad camera ('nothing passed every rule', unmeasured:
bin/film check without the measured edit, so a lower bound) and how many of them cite each rule's words. JSON lines.

    python3 tools/preqa/_least_bad.py [FILM ...]"""
import importlib.util
import json
import sys
from importlib.machinery import SourceFileLoader
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 and Path(sys.argv[1]).is_dir() else Path(__file__).resolve().parents[2]
names = [a for a in sys.argv[1:] if not Path(a).is_dir()]
sys.path.insert(0, str(ROOT / "bin"))
loader = SourceFileLoader("film_cli_lb", str(ROOT / "bin" / "film"))
spec = importlib.util.spec_from_loader("film_cli_lb", loader)
fm = importlib.util.module_from_spec(spec)
loader.exec_module(fm)
cat = fm.catalog()
for f in sorted((ROOT / "films").glob("*.yaml")):
    if names and f.stem not in names:
        continue
    film = fm.Film(f)
    sp, probs, ex, _ = fm.check_film(film, cat=cat, measure=False)
    rows = [(e, s["t0"], s["why"]) for e, shots in ex.items() for s in shots if s["why"].startswith("nothing passed")]
    print(json.dumps({"root": ROOT.name, "film": f.stem, "shots": sum(map(len, ex.values())), "least_bad": len(rows),
                      "cite_empty_ground": sum("empty ground" in w for _, _, w in rows),
                      "rows": [[e, round(t, 2), w[:300]] for e, t, w in rows]}), flush=True)
