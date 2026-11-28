"""unproven_rules (static): a rule (src/rules/*.js) or check (src/checks/*.py) never shown to fail without itself: no
mutation in tools/mutations/*.yaml edits its file, or every such mutation's tests are listed in tests/known (strict
xfails: they fail anyway, so switching the rule off cannot make them fail). out/mutate/results.jsonl, when present,
adds the last verdict."""
import json
import re

import yaml


def _known(root):
    ids = set()
    for f in (root / "tests" / "known").glob("*.yaml"):
        ids |= {k.rpartition("::")[2].split("[")[0] for k in (yaml.safe_load(f.read_text()) or {})}
    return ids


def run(pc):
    root = pc.root
    muts = []
    for mf in sorted((root / "tools" / "mutations").glob("*.yaml")):
        muts += yaml.safe_load(mf.read_text()) or []
    known = _known(root)
    verdict = {}
    log = root / "out" / "mutate" / "results.jsonl"
    if log.is_file():
        for line in log.read_text().splitlines():
            try:
                r = json.loads(line)
                verdict[str(r.get("name", "")).split(" ")[0]] = r.get("verdict")
            except ValueError:
                pass
    files = sorted(p for p in (root / "src" / "rules").glob("[!_]*.js")) + sorted(p for p in (root / "src" / "checks").glob("[!_]*.py"))
    out = []
    for f in files:
        rel = f.relative_to(root).as_posix()
        mine = [m for m in muts if any(e["file"] == rel for e in m["edits"])]
        if not mine:
            out.append(dict(rule=f.stem, severity="warn", fix="engine", measured=0, bar=1, gap="R1",
                            what=f"{rel}: no mutation in tools/mutations/*.yaml edits it: never shown to fail without the rule"))
            continue
        frag = lambda k: [x.strip() for x in re.split(r"\bor\b", str(k).split("::")[-1]) if x.strip()]
        only_known = lambda m: all(any(x in kid for kid in known) for x in frag(m["k"]))
        usable = [m for m in mine if not only_known(m)]
        if not usable:
            out.append(dict(rule=f.stem, severity="warn", fix="engine", gap="R1", measured=len(mine), bar=1,
                            what=f"{rel}: its mutations ({', '.join(m['name'].split(' ')[0] for m in mine)}) run only tests listed in tests/known, "
                                 "which fail anyway: the rule is never shown to fail without itself"))
            continue
        v = [verdict.get(m["name"].split(" ")[0]) for m in usable]
        out.append(dict(rule=f.stem, severity="info", fix=None, gap="R1",
                        what=f"{rel}: mutation(s) {', '.join(m['name'].split(' ')[0] for m in usable)}; last verdict "
                             f"{', '.join(x or 'NOT RUN here' for x in v)}"))
    return out
