"""check: shot_geometry (G2): what bin/film check measures now, on every shot of the gated edit. The automatic edit is
measured as it is cut (blank paper over 25%, someone cut by the frame, a face hidden: that camera is turned down); a
shot the author pinned keeps the rules' faults (they are reported here); a hand-written edit (a list of [seconds,
camera]) is measured shot by shot at its start, middle and end. Plus the edit's and cameras' own problems."""
NAME = "shot_geometry"
KIND = "check"
TIER = "G2"
DOC = "blank paper, frame edges, hidden faces and pinned-shot faults per shot"


def run(ctx):
    out = list(ctx.problems("shot"))
    fm = ctx.fm
    for s in ctx.shots():
        where = f"edit {ctx.edit} {s['t0']:.1f}-{s['t1']:.1f} s ({s['camera']})"
        if s.get("exact"):
            # exact: true on a pin or a hand row: the author's camera is wanted as written and its faults are accepted
            # (docs/gaps.md R11b, owner 22 Nov 2026): listed as a warning, never an error that stops the gate
            for f in s.get("faults") or []:
                ctx.warn(f"{where}: exact pin, fault accepted: {f}")
            continue
        for f in s.get("faults") or []:
            out.append(f"{where}: pinned, but {f}")
        if s.get("auto"):
            p = (s.get("fill") or {}).get("paper_px")
            if p is not None and p > fm.PAPER:
                out.append(f"{where}: {p:.0%} blank paper (measured)")
            continue
        pg = ctx.full_page()
        a, b = s["t0"] + .25, s["t1"] - .25
        ts = [x for x in (a, (s["t0"] + s["t1"]) / 2, b) if s["t0"] <= x <= s["t1"]] or [(s["t0"] + s["t1"]) / 2]
        share = max(fm.paper_share(pg, ctx.edit, x) for x in ts)
        if share > fm.PAPER:
            out.append(f"{where}: {share:.0%} blank paper (measured)")
            continue
        for x in ts:
            faults = fm.picture_faults(pg, ctx.edit, x, s.get("subject") or ())
            if faults:
                out.append(f"{where}: {'; '.join(faults)} at {x:.1f} s (measured on the frame)")
                break
    return out
