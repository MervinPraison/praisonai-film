"""Lane stg (analysis only): least-bad per film, this checkout against a saved base (tools/preqa/_least_bad.py JSON
lines). python3 tools/preqa/_stg_compare.py BASE.jsonl NEW.jsonl"""
import json
import sys

b = {json.loads(x)["film"]: json.loads(x) for x in open(sys.argv[1]) if x.startswith("{")}
a = {json.loads(x)["film"]: json.loads(x) for x in open(sys.argv[2]) if x.startswith("{")}
tb = ta = 0
for f in sorted(b):
    nb, na = b[f]["least_bad"], a.get(f, {}).get("least_bad")
    tb += nb; ta += na or 0
    flag = "WORSE" if na is None or na > nb else ("better" if na < nb else "")
    print(f"{f:14} {nb} -> {na} {flag}  {[r[1] for r in a.get(f, {}).get('rows', [])]}")
    old = {(r[1], r[2]) for r in b[f]["rows"]}
    for r in a.get(f, {}).get("rows", []):
        if (r[1], r[2]) not in old:
            print("   changed/new:", r[1], r[2][:160])
print(f"total {tb} -> {ta}")
