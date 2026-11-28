"""Boot time and the cut's fingerprint of every film (or those named): the seconds PM.boot takes in the page and a sha256
of the compiled edits, the edit's explain rows (every shot, camera, why) and the page's problems, so a speed-up can be
shown to change nothing (docs/gaps.md P, boot). JSON lines: {film, boot_s, sha, shots}.

    python3 tools/preqa/_boot_check.py [--no-memo] [FILM ...]

--no-memo: the page's W.at memo turned off (every world state folded fresh): the truth a memo must reproduce.
--profile: where the boot time goes (FILM_PROFILE: each compile stage, rule and measure, ms and calls; docs/gaps.md P-B4).
--cached: let the page use the edit cache (bin/film Page; off by default here, so boot_s is the edit's real cost)."""
import hashlib
import importlib.util
import json
import os
import sys
import time
from importlib.machinery import SourceFileLoader
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "bin"))
loader = SourceFileLoader("film_cli_boot", str(ROOT / "bin" / "film"))
spec = importlib.util.spec_from_loader("film_cli_boot", loader)
fm = importlib.util.module_from_spec(spec)
loader.exec_module(fm)
FP = """() => JSON.stringify({edits: window.__COMPILED && window.__COMPILED.cfg ? window.__COMPILED.cfg.edits : null,
  explain: window.__EXPLAIN || null, problems: (window.__PROBLEMS || []).map(p => p.msg)})"""
NOMEMO, PROFILE, CACHED = ("--no-memo" in sys.argv), ("--profile" in sys.argv), ("--cached" in sys.argv)
sys.argv = [a for a in sys.argv if a not in ("--no-memo", "--profile", "--cached")]
if PROFILE:
    os.environ["FILM_PROFILE"] = "1"
if not CACHED:
    os.environ["FILM_EDIT_CACHE"] = "0"
MEMO = "let F = W._memo.get(k); if (F) return F;"
cat = fm.catalog()
for f in sorted((ROOT / "films").glob("*.yaml")):
    if sys.argv[1:] and f.stem not in sys.argv[1:]:
        continue
    film = fm.Film(f)
    sp, probs, ex, _ = fm.check_film(film, cat=cat, measure=False)
    html = fm.page_html("bc", fm.plugin_files(film.plugins), film.library, sp, True)
    if NOMEMO:
        assert html.count(MEMO) == 1, "the W.at memo line was not found exactly once"
        html = html.replace(MEMO, "let F = null;")
    t = time.time()
    with fm.Page(html, (480, 270)) as p:
        boot = time.time() - t
        s = p.pg.evaluate(FP)
        prof = p.pg.evaluate("() => window.__PROF || null") if PROFILE else None
    if prof:
        rows = sorted(prof.items(), key=lambda kv: -kv[1]["ms"])
        print(f"# {f.stem}: boot {boot:.1f} s", flush=True)
        for k, v in rows[:60]:
            print(f"{v['ms'] / 1000:9.2f} s {v['n']:9d}  {k}", flush=True)
    print(json.dumps({"film": f.stem, "memo": not NOMEMO, "boot_s": round(boot, 1), "sha": hashlib.sha256(s.encode()).hexdigest()[:16],
                      "shots": sum(len(v) for v in json.loads(s)["explain"].values())}), flush=True)
