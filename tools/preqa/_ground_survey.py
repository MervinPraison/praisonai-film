"""The G4 calibration survey (docs/gaps.md G4): empty_frame's share (src/rules/empty_frame.js) on every shot of every
film's automatic cut, unmeasured (bin/film check without the measured edit: seconds a film, no render), at each shot's
start + 0.25 s, middle, end - 0.25 s, and at the reviewer's labelled times (tests/labels). JSON lines to stdout.

    python3 tools/preqa/_ground_survey.py [FILM ...]"""
import importlib.util
import json
import sys
from importlib.machinery import SourceFileLoader
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "bin"))
sys.path.insert(0, str(Path(__file__).parent))
loader = SourceFileLoader("film_cli_survey", str(ROOT / "bin" / "film"))
spec = importlib.util.spec_from_loader("film_cli_survey", loader)
fm = importlib.util.module_from_spec(spec)
loader.exec_module(fm)
import labels as L  # noqa: E402

JS = """([cam, ts]) => { const C = window.__COMPILED, W = C.world, R = PM.get('rule', 'empty_frame');
  return ts.map(t => R.share(W, t, PM.autoEdit.builtAt(t), window.__film.camAt(cam, t))); }"""
labs = L.load()
cat = fm.catalog()
for f in sorted((ROOT / "films").glob("*.yaml")):
    if sys.argv[1:] and f.stem not in sys.argv[1:]:
        continue
    film = fm.Film(f)
    sp, probs, ex, _ = fm.check_film(film, cat=cat, measure=False)
    with fm.Page(fm.page_html("gs", fm.plugin_files(film.plugins), film.library, sp, True), (480, 270)) as p:
        for edit, shots in ex.items():
            for i, s in enumerate(shots):
                ts = [t for t in (s["t0"] + .25, (s["t0"] + s["t1"]) / 2, s["t1"] - .25) if s["t0"] <= t < s["t1"]]
                sh = p.pg.evaluate(JS, [s["camera"], ts])
                print(json.dumps({"film": f.stem, "edit": edit, "i": i, "t0": round(s["t0"], 2), "t1": round(s["t1"], 2), "camera": s["camera"],
                                  "idiom": s.get("idiom"), "shares": [round(x, 4) for x in sh]}), flush=True)
        shots = ex.get("cut") or next(iter(ex.values()), [])
        lab = labs.get(f.stem) or {}
        for kind, items in (("fault", lab.get("faults") or []), ("ok", [{"t0": t, "t1": t} for t in lab.get("ok") or []])):
            for it in items:
                ts = sorted({it["t0"], (it["t0"] + it["t1"]) / 2, it["t1"]})
                vals = []
                for t in ts:
                    s = next((x for x in shots if x["t0"] <= t < x["t1"]), shots[-1])
                    vals.append(p.pg.evaluate(JS, [s["camera"], [t]])[0])
                print(json.dumps({"film": f.stem, "label": kind, "t0": it["t0"], "class": it.get("class"), "rules": it.get("rules"),
                                  "shares": [round(x, 4) for x in vals]}), flush=True)
