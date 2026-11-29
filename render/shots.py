"""A film rendered shot by shot (docs/films.md "Modular render").

plan()   the edit's shots from the built page: index, camera, start, end, frame range, fingerprint
render() renders only the shots whose fingerprint has no clip in the cache folder (on the hosts given), then joins

A frame is a pure function of time (window.__seek), and frame i is always drawn at t = i / fps, so a shot's clip holds
exactly the frames a whole render would and the joined film equals it.

The fingerprint of a shot hashes what its pixels depend on:
  engine  every page source file (core.js, src/**/*.js, the film's plugins), bin/render, the library and the browser build
  world   the film's spec with `edits` and `cameras` taken out (cast, set, action, look, card, ...): any change re-renders all
  camera  the shot's camera name, its settings, and the camera itself SAMPLED at every frame of the shot (position, aim,
          zoom, roll, what it hides); a camera made for the automatic edit is covered the same way
  frames  first and end frame, fps, size, and the encoder's settings
So changing one shot's camera (in the edit list or in the camera's settings) re-renders only the shots that camera's
frames change. Not tracked finer: a change to the world (one actor's step) still re-renders every shot.
"""
from __future__ import annotations

import hashlib
import json
import math
import shutil
import tempfile
import threading
import time
from pathlib import Path

from render import plugins
from render.base import RENDER, frame_count, text_on_mac

FP_VERSION = 1
TEXT_EVERY = 6         # frames between text probes (a bubble or caption shows far longer than 6 frames)

INFO_JS = """(edit) => { const F = window.__film, cfg = F.cfg;
  const rows = F.edits[edit] ? F.edits[edit] : (edit.startsWith('cam:') && cfg.cameras[edit.slice(4)] ? [[0, edit.slice(4)]] : null);
  const s = Object.assign({}, window.__SPEC || {}); delete s.edits; delete s.cameras;
  return { dur: cfg.duration, rows, world: JSON.stringify(s), lib: JSON.stringify(window.__LIBRARY || {}), ua: navigator.userAgent }; }"""

CAM_JS = """([name, fps, f0, f1]) => { const F = window.__film, cam = F.cfg.cameras[name];
  const def = {}; if (cam && !Array.isArray(cam)) for (const [k, v] of Object.entries(cam)) { if (typeof v === 'function') { def[k] = 'fn'; continue; }
    try { const j = JSON.stringify(v); def[k] = j && j.length < 4000 ? v : 'big'; } catch (e) { def[k] = 'cycle'; } }
  const out = [];
  for (let f = f0; f < f1; f++) { const t = f / fps, c = F.camAt(name, t);
    const hide = Array.isArray(cam) ? [] : typeof cam.hide === 'function' ? cam.hide(t) : (cam.hide || []);
    out.push(JSON.stringify([c, hide])); }
  return { def: Array.isArray(cam) ? cam : def, samples: out.join('\\n') }; }"""

TEXT_JS = """([edit, ts]) => ts.some(t => { window.__seek(edit, t);
  const card = document.getElementById('card'), over = document.getElementById('pm-over');
  return (card && +card.style.opacity > 0 && card.textContent.trim()) || (over && over.innerText.trim())
    || [...document.querySelectorAll('#fig text')].some(e => e.textContent.trim()); })"""


def _sha(*parts) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(p if isinstance(p, bytes) else str(p).encode())
        h.update(b"\0")
    return h.hexdigest()


def first_frame(t0: float, fps: int) -> int:
    """The first frame i with i / fps >= t0 (the edit's own test, film.shotAt: t >= t0)."""
    f = max(0, math.ceil(t0 * fps))
    while f > 0 and (f - 1) / fps >= t0:
        f -= 1
    while f / fps < t0:
        f += 1
    return f


def engine_hash(fm, film, info) -> str:
    files = fm.plugin_files(film.plugins) + [RENDER]
    return _sha(*(f.read_bytes() for f in files), info["lib"], info["ua"])


def build_key(fm, film) -> str:
    """Everything a built page comes from: the film file, its plugins, and every file under src/, library/, vendor/ and
    bin/ (the checker included). Equal key: the page from last time is the same page, so the check need not run again."""
    files = [film.path, *film.plugins, *film.py_plugins]
    for d in ("src", "library", "vendor", "bin"):
        files += sorted(f for f in (fm.ROOT / d).rglob("*") if f.is_file() and "__pycache__" not in f.parts)
    return _sha(*(str(f.relative_to(fm.ROOT) if f.is_relative_to(fm.ROOT) else f).encode() + b"\0" + f.read_bytes() for f in files))


def built_page(fm, film, log=None) -> Path:
    """The film's page, rebuilt (with its full check) only when build_key changed."""
    d = fm.work_dir(film) / "page"
    key, kf, page = build_key(fm, film), d / "build.key", d / f"{film.name}.html"
    if page.is_file() and kf.is_file() and kf.read_text() == key:
        if log:
            log("page: unchanged since the last build, check skipped")
        return page
    page = fm.build(film, d, quiet=True)
    kf.write_text(key)
    return page


def plan(fm, film, edit="cut", fps=24, encoder=None, text=False, page: Path | None = None) -> dict:
    """-> {film, edit, fps, size, frames, duration, page, engine, shots: [{index, id, camera, start, end, f0, f1, frames,
    fingerprint[, text]}]}. text=True also probes each shot for text (speech bubbles, captions, the card, signs)."""
    encoder = encoder or plugins.load("encoders", plugins.config().get("encoder", "x264"))
    page = page or built_page(fm, film)
    W, H = fm.SIZES.get(str(film.data.get("size", "16x9")), fm.SIZES["16x9"])
    size = f"{W}x{H}"
    with fm.Page("", (W, H), keep=page) as p:
        info = p.pg.evaluate(INFO_JS, edit)
        if not info["rows"]:
            raise fm.FilmError(f"no edit or camera {edit} (edits: {', '.join(getattr(film, 'edits', None) or [])})")
        n = int(round(float(info["dur"]) * fps))                    # bin/render's count
        rows = sorted(info["rows"], key=lambda r: r[0])
        eng, world = engine_hash(fm, film, info), _sha(info["world"])
        shots = []
        for i, (t0, cam) in enumerate(rows):
            f0 = 0 if i == 0 else first_frame(t0, fps)
            f1 = first_frame(rows[i + 1][0], fps) if i + 1 < len(rows) else n
            f0, f1 = min(f0, n), min(f1, n)
            if f1 <= f0:
                continue                                            # a row overruled by the next one at the same frame
            c = p.pg.evaluate(CAM_JS, [cam, fps, f0, f1])
            fp = _sha(json.dumps({"v": FP_VERSION, "engine": eng, "world": world, "cam": cam,
                                  "def": json.dumps(c["def"], sort_keys=True), "samples": _sha(c["samples"]),
                                  "f0": f0, "f1": f1, "fps": fps, "size": size,
                                  "encoder": [encoder.name, encoder.params()]}, sort_keys=True))[:20]
            s = {"index": len(shots) + 1, "id": f"{len(shots) + 1:02d}-{cam}", "camera": cam, "start": round(f0 / fps, 4),
                 "end": round(f1 / fps, 4), "f0": f0, "f1": f1, "frames": f1 - f0, "fingerprint": fp}
            if text:
                ts = [f / fps for f in range(f0, f1, TEXT_EVERY)] + [(f1 - 1) / fps]
                s["text"] = bool(p.pg.evaluate(TEXT_JS, [edit, ts]))
            shots.append(s)
    return {"film": film.name, "edit": edit, "fps": fps, "size": size, "frames": n, "duration": n / fps, "page": str(page),
            "engine": eng[:16], "world": world[:16], "encoder": encoder.name, "shots": shots}


def pick(pl: dict, which: str) -> dict:
    """--shot N (1-based, as `bin/film shots` lists) or ID (01-wide) or a camera name (its only shot)."""
    for s in pl["shots"]:
        if which in (str(s["index"]), s["id"]):
            return s
    hits = [s for s in pl["shots"] if s["camera"] == which]
    if len(hits) == 1:
        return hits[0]
    raise ValueError(f"no shot {which!r}" + (f" ({len(hits)} shots use camera {which}: give the number)" if hits else "")
                     + f"; shots: {', '.join(s['id'] for s in pl['shots'])}")


# ---------- the cache ----------
def cached_clip(cache: Path, shot: dict, ext: str, preview: bool) -> Path | None:
    """A clip in the cache for this fingerprint: one made on the reference machine (darwin) first, else one made
    elsewhere (with text_on_mac() set: only when the shot has no text, or for a preview)."""
    best, strict = None, text_on_mac()
    for meta_f in sorted(Path(cache).glob(f"{shot['fingerprint']}.*.json")):
        meta = json.loads(meta_f.read_text())
        clip = meta_f.with_suffix(ext)
        if not clip.exists():          # a file, or a folder for an encoder that keeps frames
            continue
        if meta.get("platform") == "darwin":
            return clip
        if preview or not strict or meta.get("text") is False:
            best = clip
    return best


def _store(cache: Path, shot: dict, host, tmp_clip: Path, ext: str, seconds: float, pl: dict) -> Path:
    tag = f"{shot['fingerprint']}.{host.platform}"
    clip = Path(cache) / (tag + ext)
    shutil.move(str(tmp_clip), clip)
    (Path(cache) / (tag + ".json")).write_text(json.dumps(
        {**shot, "host": host.name, "platform": host.platform, "seconds": round(seconds, 2), "film": pl["film"],
         "edit": pl["edit"], "made": time.strftime("%Y-%m-%d %H:%M:%S")}, indent=1))
    return clip


def render_shot(host, encoder, pl, shot, cache: Path) -> tuple[Path, float]:
    t0 = time.time()
    with tempfile.TemporaryDirectory(prefix="shot-") as td:
        png = Path(td) / shot["fingerprint"]
        host.render(Path(pl["page"]), pl["edit"], shot["f0"], shot["f1"], pl["fps"], pl["size"], png)
        got = len(list(png.glob("f*.png")))
        if got != shot["frames"]:
            raise RuntimeError(f"{host.name}: shot {shot['id']} came back with {got} of {shot['frames']} frames")
        tmp = Path(td) / ("clip" + encoder.ext)
        encoder.encode(png, pl["fps"], tmp)                          # always here: the remote hosts have no ffmpeg
        dt = time.time() - t0
        return _store(cache, shot, host, tmp, encoder.ext, dt, pl), dt


def run(pl: dict, cache: Path, hosts: list, encoder, preview=False, only: list | None = None, log=print, add_reference=True) -> dict:
    """Render every shot (or `only` these) missing from `cache` over `hosts`. -> {shot id: {clip, host, seconds, cached}}."""
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    todo, done = [], {}
    for s in (only or pl["shots"]):
        c = cached_clip(cache, s, encoder.ext, preview)
        if c:
            done[s["id"]] = {"clip": c, "host": "cache", "seconds": 0.0, "cached": True}
        else:
            todo.append(s)
    live = []
    for h in hosts:
        why = h.available()
        if why:
            log(f"host {h.name}: skipped ({why})")
        else:
            live.append(h)
    if add_reference and todo and not any(h.final_text() for h in live) and not preview and any(s.get("text", True) for s in todo):
        live.append(plugins.load("hosts", "mac"))                    # text_on_mac: a shot with text needs the reference machine
        log("host mac: added (text_on_mac is set: shots with text are final only on the Mac)")
    jobs = sorted(todo, key=lambda s: -s["frames"])
    lock, errors = threading.Condition(), []
    busy, alive = [0], {id(h): max(1, h.workers) for h in live}     # shots being drawn; worker threads left per host

    def may(h, s):
        return preview or h.final_text() or s.get("text") is False

    def take(h):
        """The next shot this host may draw; waits while a shot is out on another host (it may fail and come back)."""
        with lock:
            while True:
                for k, s in enumerate(jobs):
                    if may(h, s):
                        busy[0] += 1
                        return jobs.pop(k)
                if not busy[0]:
                    return None
                lock.wait()

    def worker(h):
        try:
            while True:
                s = take(h)
                if s is None:
                    return
                try:
                    clip, dt = render_shot(h, encoder, pl, s, cache)
                    with lock:
                        done[s["id"]] = {"clip": clip, "host": h.name, "seconds": round(dt, 1), "cached": False}
                    log(f"  shot {s['id']:<24} {s['frames']:4d} frames  {h.name:<18} {dt:6.1f} s")
                except Exception as e:                               # a failed shot goes back for another host
                    with lock:
                        errors.append(f"{h.name}: {s['id']}: {e}")
                        if any(x is not h and alive[id(x)] and may(x, s) for x in live):
                            jobs.append(s)
                    return
                finally:
                    with lock:
                        busy[0] -= 1
                        lock.notify_all()
        finally:
            with lock:
                alive[id(h)] -= 1
                lock.notify_all()

    threads = [threading.Thread(target=worker, args=(h,)) for h in live for _ in range(max(1, h.workers))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    if jobs or len(done) < len(only or pl["shots"]):
        missing = [s["id"] for s in (only or pl["shots"]) if s["id"] not in done]
        why = errors[:4] or ["no host here may draw a shot with text as final (text_on_mac is set: only a darwin host; or --preview)"]
        raise RuntimeError(f"shots not rendered: {', '.join(missing)}; " + "; ".join(why))
    for e in errors:
        log(f"  retried elsewhere: {e}")
    return done


def join(pl: dict, done: dict, out: Path, joiner, encoder) -> dict:
    clips = [done[s["id"]]["clip"] for s in pl["shots"]]
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    how = joiner.join(clips, out, encoder)
    n = frame_count(out)
    if n != pl["frames"]:
        raise RuntimeError(f"joined {out}: {n} frames, the film has {pl['frames']}")
    return {"out": str(out), "frames": n, "how": how}


def limits(pl: dict, done: dict) -> list[str]:
    """What the output cannot claim: shots drawn on Linux are not bit-identical to the Mac's; with text_on_mac() set,
    the ones with text are previews."""
    by, remote, pre, strict = {s["id"]: s for s in pl["shots"]}, [], [], text_on_mac()
    for i, d in done.items():
        meta = json.loads(Path(d["clip"]).with_suffix(".json").read_text())
        if meta.get("platform") != "darwin":
            remote.append(i)
            if strict and by[i].get("text", meta.get("text")) is not False:
                pre.append(i)
    out = []
    if remote:
        out.append(f"{len(remote)} shot(s) drawn on Linux: the same drawing and layout as the Mac (bundled fonts), but not "
                   f"bit-identical: glyphs (FreeType vs CoreText) and path edges land a few levels apart, every 4x4 block within "
                   f"21/255 of the Mac (text within 11; tools/pixel_check.py, 22 Nov 2026)")
    if pre:
        out.append(f"PREVIEW: {len(pre)} shot(s) with text drawn on Linux ({', '.join(pre)}): not final (text_on_mac is set)")
    return out


def main_render(fm, film, edit, out, fps, crf, shot=None, cache=None, hosts=None, encoder_name=None, joiner_name=None,
                preview=False, log=print) -> dict:
    """bin/film render with --shot / --cached / --hosts."""
    cfg = plugins.config()
    encoder = plugins.load("encoders", encoder_name or cfg.get("encoder", "x264"), {"crf": crf})
    joiner = plugins.load("encoders", joiner_name or cfg.get("joiner", "concat"))
    host_objs = plugins.host_list(hosts) if hosts else plugins.host_list(None)
    needs_text = any(not h.final_text() for h in host_objs) and not preview
    t0 = time.time()
    pl = plan(fm, film, edit, fps, encoder, text=needs_text)
    log(f"plan: {len(pl['shots'])} shots, {pl['frames']} frames ({time.time() - t0:.1f} s)")
    cache = Path(cache) if cache else fm.work_dir(film) / "shots"
    only = [pick(pl, str(shot))] if shot is not None else None
    done = run(pl, cache, host_objs, encoder, preview, only, log)
    res = {"plan": pl, "done": {k: {**v, "clip": str(v["clip"])} for k, v in done.items()}, "cache": str(cache)}
    if shot is not None:
        s = only[0]
        clip = Path(done[s["id"]]["clip"])
        if out:
            out = Path(out)
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(clip, out)
        res["out"] = str(out or clip)
        log(f"shot {s['id']}: {s['frames']} frames {s['start']:.2f}-{s['end']:.2f} s -> {res['out']}"
            f" ({'cached' if done[s['id']]['cached'] else done[s['id']]['host']})")
    else:
        res.update(join(pl, done, out, joiner, encoder))
        hit = sum(1 for d in done.values() if d["cached"])
        log(f"wrote {res['out']}: {res['frames']} frames, {len(done) - hit} shot(s) rendered, {hit} from the cache, "
            f"joined by {res['how']}, {time.time() - t0:.1f} s in all")
    res["limits"] = limits(pl, done)
    for m in res["limits"]:
        log("limit: " + m)
    res["seconds"] = round(time.time() - t0, 1)
    return res


