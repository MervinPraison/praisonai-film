#!/bin/sh
# The rules against tests/labels on every film (lane cal2): one preqa worker per film in parallel (label_verdicts and
# rule_verdicts), then rule_agreement over them. Per-film JSON in out/agree-w/<film>.json, printed between markers.
#   python3 tools/run.py --host auto --cpus 9 --timeout 1800 --name NAME -- sh tools/preqa/_agree_all.sh
set -e
mkdir -p out/agree-w
ls films/*.yaml | xargs -P 5 -I{} sh -c 'f=$(basename {} .yaml); python3 bin/film preqa --worker {} --worker-out out/agree-w/$f.json --only rule_verdicts,label_verdicts >/dev/null 2>out/agree-w/$f.err || echo "worker $f failed"'
python3 bin/film preqa --from-films out/agree-w --only rule_agreement --json > out/agree-w/_agreement.json || true
for j in out/agree-w/*.json; do echo "@@FILE $j"; cat "$j"; echo; done
