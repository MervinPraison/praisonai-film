"""inline_rules (static): the edit's camera rules still written inline in src/edit.js (docs/gaps.md M5): every
`why.push(` of a written reason (a string or template literal) there is one rule a new film cannot change without
editing the engine core. The runners that push what a plugin returned (src/rules, src/cuts) are not rules. One warn
row with the count."""
import re


def count(src: str) -> int:
    return len(re.findall(r"\bwhy\.push\(\s*[`'\"]", src))


def run(pc):
    n = count((pc.root / "src" / "edit.js").read_text())
    plugins = sorted(p.stem for p in (pc.root / "src" / "rules").glob("[!_]*.js"))
    cuts = sorted(p.stem for p in (pc.root / "src" / "cuts").glob("[!_]*.js"))
    return [dict(rule="inline_rules", gap="M5", severity="warn" if n else "info", measured=n, bar=0, fix="modularity",
                 what=f"{n} camera rules still inline in src/edit.js (why.push); {len(plugins)} are plugins in src/rules "
                      f"({', '.join(plugins)}), {len(cuts)} in src/cuts ({', '.join(cuts)})")]
