"""stale_xfail (global): an id in tests/known whose test now passes would fail the suite as XPASS(strict). The
tests/test_rules_g.py ids are read from rule_verdicts (the same measure, shots, times and counts as the test): no
fault for the film's rule -> stale (error). Every other id is NOT VERIFIED unless --run-known, which runs those tests
(pytest --runxfail) and reads PASSED / FAILED."""
import re
import subprocess
import sys

import yaml

RULE_OF = {"no_body_is_drawn_through": "interpenetration", "a_named_action_is_seen": "action_seen",
           "mostly_empty_ground": "empty_frame", "cut_by_the_frame_edge": "edge_crop", "last_shot_keeps": "last_shot_medium"}


def run(pc):
    root, out, rest = pc.root, [], []
    for f in sorted((root / "tests" / "known").glob("*.yaml")):
        for k, gap in (yaml.safe_load(f.read_text()) or {}).items():
            fname, _, tid = k.rpartition("::")
            m = re.search(r"\[([^\]]+)\]$", tid)
            film = m.group(1) if m else (f.stem if f.stem != "_engine" else None)
            rule = next((r for frag, r in RULE_OF.items() if frag in tid), None) if fname == "test_rules_g.py" else None
            if rule and film in pc.films and "rule_verdicts" in pc.films[film]:
                rv = pc.films[film]["rule_verdicts"]["edits"]
                edit = "cut" if "cut" in rv else next(iter(rv), None)
                bad = [r for r in rv.get(edit, []) if r["rule"] == rule and r["bad"]]
                if not bad:
                    out.append(dict(film=film, rule=rule, gap=str(gap), severity="error", fix="rule-calibration", measured=0, bar=1,
                                    what=f"tests/known/{f.name}: {k} is stale: rule_verdicts finds no {rule} fault on edit {edit}, "
                                         "so the test passes and XPASS(strict) fails the suite: remove the line"))
                else:
                    out.append(dict(film=film, rule=rule, gap=str(gap), severity="info", measured=len(bad),
                                    what=f"{k}: still fails ({len(bad)} shot(s), first {bad[0]['t0']} s: {bad[0]['bad'][0]})"))
            else:
                rest.append((f, k, gap, film, (fname or "test_film.py"), tid))
    if not rest:
        return out
    if not getattr(pc.args, "run_known", False):
        out += [dict(film=film, rule="stale_xfail", gap=str(gap), severity="info",
                     what=f"{k}: NOT VERIFIED (not a rule test; bin/film preqa --run-known runs it)") for f, k, gap, film, _, _ in rest]
        return out
    ids = [f"tests/{fn}::{tid}" for _, _, _, _, fn, tid in rest]
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "--runxfail", "-rA", "-p", "no:cacheprovider", *ids],
                       capture_output=True, text=True, cwd=root, timeout=getattr(pc.args, "film_timeout", 1800) * 2)
    passed = set(re.findall(r"^PASSED (\S+)", r.stdout, re.M))
    for (f, k, gap, film, fn, tid), nid in zip(rest, ids):
        if nid in passed:
            out.append(dict(film=film, rule="stale_xfail", gap=str(gap), severity="error", fix="rule-calibration",
                            what=f"tests/known/{f.name}: {k} passes now (--run-known): XPASS(strict) fails the suite; remove the line"))
    return out
