#!/usr/bin/env python3
"""Build the live film review page (the "Film Review Live" artifact) from round folders of renders.

Usage: tools/review_page.py --out DIR [--names-only r3,r4,...] ROOT [ROOT ...] > files.json

Each ROOT is a round folder (…/examples-r3, …/examples-r9). For every MP4 (a film or one shot) the page shows the clip,
its stills, its sheet and its review.md; a folder with stills and a review.md but no MP4 gets a stills-only section.
Published names are stable (img/<round>-<film>-<clip>…), so a republish only uploads what is new: rounds listed in
--names-only are named but not transcoded (their images are already published), and stdout lists only the files this
run made. Kept in the repo (it lived in a scratch folder and was lost when that was cleared, 22 Nov 2026).
"""
from __future__ import annotations

import argparse
import html
import json
import pathlib
import re
import subprocess
import sys


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--names-only", type=lambda s: [x for x in s.split(",") if x], default=[], help="rounds (r3, r4 …) already published: name, don't transcode")
    ap.add_argument("roots", nargs="+")
    a = ap.parse_args(argv)
    srcs, out = [pathlib.Path(r) for r in a.roots], pathlib.Path(a.out)
    img = out / "img"
    img.mkdir(parents=True, exist_ok=True)
    files, sections = {}, []

    def rnd_of(p: pathlib.Path) -> str:
        return next((s.name.split("-")[-1] for s in srcs if s in p.parents or s == p), "")

    def add(p: pathlib.Path, name: str, rnd: str, video=False) -> str:
        dst = img / name
        if rnd not in a.names_only and (not dst.exists() or dst.stat().st_mtime < p.stat().st_mtime):
            if video:
                cmd = ["-i", str(p), "-vf", "scale=960:-2", "-c:v", "libx264", "-crf", "28", "-preset", "veryfast",
                       "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", str(dst)]
            else:
                cmd = ["-i", str(p), "-vf", "scale='min(960,iw)':-1", "-q:v", "4", str(dst)]
            subprocess.run(["ffmpeg", "-v", "error", "-y", *cmd], check=True)
            files[f"img/{name}"] = str(dst)
        return f"img/{name}"

    def notes(d: pathlib.Path) -> str:
        rev = d / "review.md"
        return html.escape(rev.read_text()[:2500]) if rev.exists() else "No review notes yet."

    mp4s = [m for s in srcs for m in s.rglob("*.mp4") if not m.stem.endswith((".prev", "-prev"))]
    for mp4 in sorted(mp4s, key=lambda p: p.stat().st_mtime):
        d, rnd = mp4.parent, rnd_of(mp4)
        sub = d / mp4.stem.split("-")[-1]                    # demo-cams-hand.mp4 -> demo-cams/hand/ stills
        if sub.is_dir():
            d = sub
        late = rnd not in ("", "r3")
        key = re.sub(r"[^a-z0-9]+", "-", (f"{rnd}-{mp4.parent.name}-{mp4.stem}" if late else mp4.stem).lower()).strip("-")
        vid = add(mp4, f"{key}.mp4", rnd, video=True)
        sheet = next(iter(sorted(d.glob("sheet*.jpg"))), None)
        sheet_rel = add(sheet, f"{key}-sheet.jpg", rnd) if sheet else ""
        m = re.fullmatch(r"shot-(\d+)", mp4.stem)
        if m:
            pat = f"s{m[1]}-*.png" if any(d.glob(f"s{m[1]}-*.png")) else f"shot-{m[1]}-s*.png"
        elif any(d.glob(f"s-{mp4.stem}-*.png")):
            pat = f"s-{mp4.stem}-*.png"
        else:
            pat = "*.png"
        stills = [(s.stem, add(s, f"{key}-{s.stem}.jpg", rnd)) for s in sorted(d.glob(pat))]
        if m and m[1] != "3":
            sheet_rel = ""
        title = (f"{rnd} {mp4.parent.name} " if late else "") + mp4.stem
        figs = "".join(f'<figure><img src="{r}" alt="{html.escape(n)}" loading="lazy"><figcaption>{html.escape(n)}</figcaption></figure>' for n, r in stills)
        sections.append(f'''<section class="f" id="{key}"><h2>{html.escape(title)}</h2>
<div class="top"><video controls preload="metadata" playsinline src="{vid}"{f' poster="{sheet_rel}"' if sheet_rel else ''}></video>
<pre class="n">{notes(d)}</pre></div>{f'<img class="sheet" src="{sheet_rel}" alt="contact sheet">' if sheet_rel else ''}
<div class="st">{figs}</div></section>''')

    for s in srcs[1:]:
        rnd = s.name.split("-")[-1]
        for d in sorted(x for x in s.iterdir() if x.is_dir()):
            pngs = [q for q in sorted(d.rglob("*.png")) if "/old" not in str(q) and not q.stem.endswith("sheet")]
            if not pngs or any(d.rglob("*.mp4")):
                continue
            if rnd not in ("r4",) and not (d / "review.md").exists():
                continue
            key = f"{rnd}-{d.name}-stills"
            figs = "".join(f'<figure><img src="{add(q, f"{key}-{q.stem}.jpg", rnd)}" alt="{html.escape(q.stem)}" loading="lazy"><figcaption>{html.escape(q.stem)}</figcaption></figure>' for q in pngs)
            rv = f'<pre class="n">{notes(d)}</pre>' if (d / "review.md").exists() else ""
            sections.append(f'<section class="f" id="{key}"><h2>{html.escape(rnd + " " + d.name)} (stills of changed shots)</h2>{rv}<div class="st">{figs}</div></section>')

    page = f'''<title>Film Review Live</title>
<meta name="claude:viewport-fit-sides" content="cover">
<style>
:root{{--bg:#f4f5f7;--card:#fff;--fg:#17202b;--mut:#5f6b7a;--line:#dde2e8}}
@media (prefers-color-scheme:dark){{:root:not([data-theme="light"]){{--bg:#12161c;--card:#1a2029;--fg:#e6e9ee;--mut:#9aa4b1;--line:#2b333e;color-scheme:dark}}}}
:root[data-theme="dark"]{{--bg:#12161c;--card:#1a2029;--fg:#e6e9ee;--mut:#9aa4b1;--line:#2b333e;color-scheme:dark}}
body{{background:var(--bg);color:var(--fg);font:14px/1.45 system-ui,sans-serif}}
.w{{max-width:1080px;margin:0 auto;padding-block:20px 40px;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px));display:grid;gap:16px}}
h1{{margin:0;font-size:1.5rem}}h2{{margin:0 0 8px;font-size:1.05rem}}.m{{color:var(--mut);font-size:.85rem}}
.f{{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:14px;display:grid;gap:10px}}
.top{{display:grid;grid-template-columns:minmax(0,3fr) minmax(0,2fr);gap:12px}}@media(max-width:760px){{.top{{grid-template-columns:1fr}}}}
video,.sheet{{width:100%;border-radius:6px;border:1px solid var(--line);background:#000;display:block}}
.n{{margin:0;white-space:pre-wrap;font-size:.8rem;max-height:340px;overflow:auto;background:var(--bg);padding:8px;border-radius:6px}}
.st{{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:10px}}
figure{{margin:0}}figure img{{width:100%;border-radius:6px;border:1px solid var(--line)}}figcaption{{font-size:.78rem;color:var(--mut)}}
</style>
<div class="w"><header><h1>Film Review Live</h1><div class="m">Each film appears here as soon as it is rendered and reviewed. Leave a comment on anything you want changed. Newest at the bottom.</div></header>
{''.join(sections) or '<p class="m">No films yet.</p>'}</div>'''
    (out / "index.html").write_text(page)
    json.dump(files, sys.stdout)
    return 0


if __name__ == "__main__":
    sys.exit(main())
