#!/usr/bin/env python3
"""Render a fixed set of frames (text-heavy: speech bubbles, captions, labels) and record their pixels, so two machines
can be compared exactly.

    python3 tools/pixel_check.py render DIR [--arg=--some-chromium-flag ...]   # DIR/frames/*.png + DIR/frames.json
    python3 tools/pixel_check.py compare DIR_A DIR_B                           # per frame: same, or how far apart

compare prints, for each frame that differs: the number of differing pixels, the largest channel difference, and how
many of the differing pixels fall outside every text box (bubbles, captions, cards, SVG <text>) recorded in DIR_A:
0 outside means the difference is in the glyphs only."""
from __future__ import annotations

import argparse
import hashlib
import importlib.machinery
import importlib.util
import io
import json
import platform
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT_BOXES_JS = """() => { const out = [], w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = w.nextNode(); n; n = w.nextNode()){ if (!n.textContent.trim() || n.parentElement.closest('script,style')) continue;
    const r = document.createRange(); r.selectNodeContents(n);
    for (const b of r.getClientRects()) if (b.width > 0 && b.height > 0) out.push([b.x, b.y, b.width, b.height]); }
  return out; }"""


STRIP_FILTERS_JS = """() => { document.querySelectorAll('[filter]').forEach(e => e.removeAttribute('filter'));
  document.querySelectorAll('*').forEach(e => { if (getComputedStyle(e).filter !== 'none') e.style.filter = 'none'; });
  document.body.style.backgroundImage = 'none'; }"""
STRIP_TEXT_JS = """() => { if (document.getElementById('pc-notext')) return; const s = document.createElement('style'); s.id = 'pc-notext';
  s.textContent = '*{color:transparent !important} svg text{fill:transparent !important;stroke:none !important}'; document.head.appendChild(s); }"""


def _fm():
    loader = importlib.machinery.SourceFileLoader("film_cli", str(ROOT / "bin" / "film"))
    spec = importlib.util.spec_from_loader("film_cli", loader)
    m = importlib.util.module_from_spec(spec)
    loader.exec_module(m)
    return m


def frames(fm):
    """(name, page html or path, viewport, clip, t) for every frame checked."""
    out = [(f"miras-scene-film@{t}", ROOT / "scenes/miras-letter/miras-letter.html", (960, 540), "film", t)
           for t in (0.3, 3.0, 6.0, 11.0, 15.5)]
    for name in ("demo-chars", "tea-time", "miras-letter"):
        film = fm.Film(ROOT / "films" / f"{name}.yaml")
        spec, probs, _, _ = fm.check_film(film, measure=False)
        assert not probs, probs
        html = fm.page_html(name, fm.plugin_files(film.plugins), film.library, spec, True)
        out.append((name, html, (1280, 720), None, None))
    return out


def render(out: Path, extra_args: list[str], strip: list[str] = ()):
    fm = _fm()
    from playwright.sync_api import sync_playwright
    (out / "frames").mkdir(parents=True, exist_ok=True)
    rec = {"machine": platform.platform(), "args": fm.CHROMIUM_ARGS + extra_args, "strip": list(strip), "frames": {}}
    todo = frames(fm)                  # compiling a film opens bin/film's own browser: close it before starting ours
    fm.close_browser()
    with sync_playwright() as pw:
        b = pw.chromium.launch(args=fm.CHROMIUM_ARGS + extra_args)
        rec["chromium"] = b.version
        for name, page, size, clip, t in todo:
            pg = b.new_page(viewport={"width": size[0], "height": size[1]})
            if isinstance(page, Path):
                pg.goto(page.resolve().as_uri())
            else:
                tmp = out / f"{name}.html"
                tmp.write_text(page)
                pg.goto(tmp.resolve().as_uri())
            pg.evaluate(fm.FONTS_READY_JS)
            shots = [(clip, t)] if clip else []
            if not clip:                       # a film: the middle of each of its first six lines, on its first edit
                edit = next(iter(pg.evaluate("() => Object.keys(window.__clips)")))
                shots = [(edit, ts) for ts in pg.evaluate("() => window.__COMPILED.world.lines.slice(0, 6).map(l => +((l.t0 + l.t1) / 2).toFixed(2))")]
            if "fonts" in strip:               # diagnosis: the state before the fonts were bundled (each machine's own fonts)
                pg.evaluate("() => document.fonts.clear()")
            for c, tt in shots:
                pg.evaluate("([n, t]) => window.__seek(n, t)", [c, tt])
                if "filters" in strip:
                    pg.evaluate(STRIP_FILTERS_JS)
                if "text" in strip:
                    pg.evaluate(STRIP_TEXT_JS)
                png = pg.screenshot()
                key = f"{name}:{c}@{tt}"
                fn = key.replace(":", "_").replace("@", "_") + ".png"
                (out / "frames" / fn).write_bytes(png)
                rec["frames"][key] = {"file": fn, "sha256": hashlib.sha256(png).hexdigest(), "text_boxes": pg.evaluate(TEXT_BOXES_JS)}
            pg.close()
        b.close()
    (out / "frames.json").write_text(json.dumps(rec, indent=1))
    print(f"{len(rec['frames'])} frames -> {out}  ({rec['machine']}, Chromium {rec['chromium']})")


def compare(a: Path, b: Path) -> int:
    from PIL import Image, ImageChops
    ra, rb = json.loads((a / "frames.json").read_text()), json.loads((b / "frames.json").read_text())
    print(f"A: {ra['machine']} Chromium {ra['chromium']}\nB: {rb['machine']} Chromium {rb['chromium']}")
    same = worst = blocks = 0
    for k, fa in ra["frames"].items():
        fb = rb["frames"].get(k)
        if fb is None:
            print(f"  {k}: missing in B"); continue
        if fa["sha256"] == fb["sha256"]:
            same += 1; continue
        ia = Image.open(a / "frames" / fa["file"]).convert("RGB")
        ib = Image.open(b / "frames" / fb["file"]).convert("RGB")
        d = ImageChops.difference(ia, ib)
        px = [max(p) for p in d.get_flattened_data()]
        W = ia.size[0]
        diff = [i for i, v in enumerate(px) if v]
        boxes = fa["text_boxes"] + fb["text_boxes"]
        inside = lambda x, y: any(bx - 2 <= x <= bx + bw + 2 and by - 2 <= y <= by + bh + 2 for bx, by, bw, bh in boxes)
        out_n = [i for i in diff if not inside(i % W, i // W)]
        mx = max(px)
        worst = max(worst, mx)
        big = sum(1 for v in px if v > 16)
        blk = max(e[1] for e in ImageChops.difference(ia.reduce(4), ib.reduce(4)).getextrema())
        blocks = max(blocks, blk)
        print(f"  {k}: {len(diff)} px differ, max {mx}/255, {big} px over 16, 4x4 block max {blk}, {len(out_n)} px outside text boxes"
              + (f" (max {max(px[i] for i in out_n)} there, e.g. at {out_n[0] % W},{out_n[0] // W})" if out_n else ""))
    print(f"{same}/{len(ra['frames'])} frames identical; largest channel difference {worst}/255; "
          f"largest 4x4-block mean difference {blocks}/255 (tolerance 32)")
    return 0 if same == len(ra["frames"]) else 1


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    r = sp.add_parser("render"); r.add_argument("dir", type=Path); r.add_argument("--arg", action="append", default=[])
    r.add_argument("--strip", action="append", default=[], choices=["filters", "text", "fonts"],
                   help="diagnosis: draw without the SVG filters / paper noise, with every glyph transparent, or with the "
                        "machine's own fonts instead of the bundled ones")
    c = sp.add_parser("compare"); c.add_argument("a", type=Path); c.add_argument("b", type=Path)
    a = ap.parse_args()
    sys.exit(render(a.dir, a.arg, a.strip) if a.cmd == "render" else compare(a.a, a.b))


if __name__ == "__main__":
    main()
