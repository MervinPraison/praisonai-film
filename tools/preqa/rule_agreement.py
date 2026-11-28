"""rule_agreement (global): the rules against the reviewer's labels (tests/labels, from label_verdicts). Per rule:
labelled faults it should catch and does (flagged at any of the fault's start, middle, end), and ok frames it flags.
A fault class no rule is mapped to is a missing rule (warn); a mapped fault no rule flags is a miss (warn). Per rule
also the round's stills it flags outside every fault naming it (`stills_flagged`, labels --ok-from-stills), and both
counts per half (HALVES: bars are chosen on one half and scored on the other, docs/gaps.md "Calibration"). The table
goes to out/preqa/issues.yaml under data.agreement."""

HALVES = {"A": ("demo-cams", "demo-life", "demo-worlds", "street-corner", "park-day"),
          "B": ("demo-chars", "demo-street", "miras-letter", "tea-time")}


def half(film):
    return next((h for h, fs in HALVES.items() if film in fs), "?")


def run(pc):
    stats, out, classes = {}, [], {}
    nok = 0
    for film, d in sorted(pc.films.items()):
        lv = d.get("label_verdicts")
        if not lv:
            continue
        for f in lv["faults"]:
            flagged = {r for j in f["judged"] for r in j["flags"] if not r.startswith("_")}
            classes.setdefault(f["class"], {"n": 0, "caught": 0, "rules": f["rules"]})
            classes[f["class"]]["n"] += 1
            if not f["rules"]:
                out.append(dict(film=film, time_s=f["t0"], rule="none", gap="G", severity="warn", fix="engine",
                                what=f"missing rule: reviewer fault '{f['class']}' no rule judges: {f['text'][:140]}"))
                continue
            hit = flagged & set(f["rules"])
            classes[f["class"]]["caught"] += bool(hit)
            for r in f["rules"]:
                s = stats.setdefault(r, {"faults": 0, "caught": 0, "ok": 0, "ok_flagged": 0})
                s["faults"] += 1
                s["caught"] += r in flagged
                hs = s.setdefault("half", {}).setdefault(half(film), {"faults": 0, "caught": 0, "stills": 0, "stills_flagged": 0})
                hs["faults"] += 1
                hs["caught"] += r in flagged
            if not hit:
                out.append(dict(film=film, time_s=f["t0"], rule="/".join(f["rules"]), gap="G", severity="warn", fix="rule-calibration",
                                shot=f["judged"][0]["camera"], what=f"labelled fault not caught ({f['class']}): {f['text'][:140]}"))
        for o in lv["ok"]:
            nok += 1
            for r in o["flags"]:
                if r.startswith("_"):
                    continue
                stats.setdefault(r, {"faults": 0, "caught": 0, "ok": 0, "ok_flagged": 0})["ok_flagged"] += 1
    names = set(stats) | {r for d in pc.films.values() for st in ((d.get("label_verdicts") or {}).get("stills") or [])
                          for r in st["flags"] if not r.startswith("_")}
    for film, d in sorted(pc.films.items()):     # second pass: every rule's negatives over the same stills
        for st in (d.get("label_verdicts") or {}).get("stills") or []:
            flags = {r for r in st["flags"] if not r.startswith("_")}
            for r in names:
                if r in st["in_faults"]:
                    continue
                s = stats.setdefault(r, {"faults": 0, "caught": 0, "ok": 0, "ok_flagged": 0})
                s["stills"] = s.get("stills", 0) + 1
                s["stills_flagged"] = s.get("stills_flagged", 0) + (r in flags)
                hs = s.setdefault("half", {}).setdefault(half(film), {"faults": 0, "caught": 0, "stills": 0, "stills_flagged": 0})
                hs["stills"] += 1
                hs["stills_flagged"] += r in flags
    for s in stats.values():
        s["ok"] = nok
    pc.agreement = {"rules": stats, "classes": classes, "ok_frames": nok}
    for r, s in sorted(stats.items()):
        out.append(dict(rule=r, severity="info", measured=f"{s['caught']}/{s['faults']}", bar=f"{s['ok_flagged']}/{s['ok']} ok flagged",
                        what=f"rule {r}: caught {s['caught']} of {s['faults']} labelled faults; flagged {s['ok_flagged']} of {s['ok']} ok frames"
                             + (f"; {s.get('stills_flagged', 0)} of {s['stills']} stills outside its faults" if s.get("stills") else "")
                             + "".join(f"; {h}: {v['caught']}/{v['faults']} caught, {v['stills_flagged']}/{v['stills']} stills"
                                       for h, v in sorted((s.get("half") or {}).items()))))
    return out
