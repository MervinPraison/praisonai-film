"""Base classes for render plugins. A host draws a frame range of a built page into PNGs (bin/render --png-dir); a
frame encoder turns a PNG folder into one clip; a joiner joins clips into the film."""
from __future__ import annotations

import hashlib
import os
import json
import shlex
import subprocess
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RENDER = ROOT / "bin" / "render"


# ---------- hosts ----------
def caps_refusal(name: str) -> str | None:
    """Why the guarded runner's caps (tools/hosts.yaml: the one host registry for load and heavy runs, docs/gaps.md J6)
    refuse a shot render on this host now, or None. A render host the file does not list is refused: add it there."""
    sys.path.insert(0, str(ROOT / "tools"))
    import run as guard                                   # tools/run.py
    _, hosts = guard.load_hosts(os.environ.get("FILM_HOSTS") or guard.HOSTS_FILE)
    if name not in hosts:
        return f"{name} is not in tools/hosts.yaml (its load cap and heavy-run cap): add it there"
    return guard.refuse(hosts[name], f"render-{name}-{os.getpid()}", heavy=True)


def text_on_mac() -> bool:
    """True: shots with text are final only on the Mac (the old rule), so a final render sends Linux hosts text-free
    shots and adds the Mac. Off by default since every page draws text with the bundled fonts (src/fonts.js) and bin/render
    refuses a page whose fonts did not load: measured (tools/pixel_check.py, 22 Nov 2026, docs/gaps.md "Same pixels on
    Mac and Linux"), text on both tested Linux workers is within 11/255 of the Mac in every 4x4 block that holds
    text (the pixel-reference tolerance is 32), closer than the text-free drawing already sent to Linux (21).
    Turn it back on with FILM_TEXT_ON_MAC=1, `text_on_mac: true` in render/render.yaml, or `bin/film render --text-on-mac`."""
    v = os.environ.get("FILM_TEXT_ON_MAC", "").strip().lower()
    if v:
        return v not in ("0", "false", "no", "off")
    from render import plugins
    return bool(plugins.config().get("text_on_mac", False))


class Host:
    name, file, doc = "?", "", ""
    platform = sys.platform          # "darwin": the reference machine; "linux": text within the pixel tolerance of it
    workers = 1

    def final_text(self) -> bool:
        """True when shots with text rendered here are final: every host, unless text_on_mac() is set (then darwin only)."""
        return self.platform == "darwin" or not text_on_mac()

    def available(self) -> str | None:
        return None

    def setup(self, page: Path) -> None:
        pass

    def render(self, page: Path, clip: str, f0: int, f1: int, fps: int, size: str, dest: Path) -> None:
        raise NotImplementedError


def shot_timeout(f0: int, f1: int) -> int:
    """Seconds one shot's render may take before it is killed (docs/next-round.md "Running long jobs"): 5 min plus 20 s a
    frame, or FILM_SHOT_TIMEOUT. A render over ssh had no limit and could hang for hours."""
    return int(os.environ.get("FILM_SHOT_TIMEOUT") or 300 + 20 * max(1, f1 - f0))


class LocalHost(Host):
    def __init__(self, workers=1, doc="this machine"):
        self.workers, self.doc = workers, doc

    def render(self, page, clip, f0, f1, fps, size, dest):
        subprocess.run([sys.executable, str(RENDER), str(page), "--clip", clip, "--frames", f"{f0}:{f1}", "--fps", str(fps),
                        "--size", size, "--png-dir", str(dest)], check=True, stdout=subprocess.DEVNULL, timeout=shot_timeout(f0, f1))


class SshHost(Host):
    """A machine over ssh: the repo synced with rsync (no .git, no out/) to `root`, Playwright in `python`'s venv. Frames
    come back as PNGs and are encoded on this machine (the remote hosts have no ffmpeg)."""

    def __init__(self, ssh, root=None, python="~/film-check/venv/bin/python", platform="linux", workers=2, doc=""):
        # one folder per checkout: a shared one was rsynced --delete by every lane, so a render could run another
        # lane's bin/render (textlx, 22 Nov 2026)
        root = root or f"~/film-check/render-host-{ROOT.name}"
        self.ssh, self.root, self.python, self.platform, self.workers, self.doc = ssh, root.rstrip("/"), python, platform, workers, doc
        self._pages: dict[str, str] = {}
        self._lock = threading.Lock()

    def _run(self, cmd: str, **kw):
        return subprocess.run(["ssh", "-o", "ConnectTimeout=10", "-o", "BatchMode=yes", self.ssh, cmd], check=True, **kw)

    def available(self):
        why = caps_refusal(self.ssh)                     # over its load cap or its heavy runs: skipped, like an unreachable host
        if why:
            return why
        r = subprocess.run(["ssh", "-o", "ConnectTimeout=8", "-o", "BatchMode=yes", self.ssh, f"test -x {self.python} && echo ok"],
                           capture_output=True, text=True)
        return None if r.stdout.strip() == "ok" else f"{self.ssh}: not reachable or no {self.python} ({r.stderr.strip()[:120]})"

    def setup(self, page):
        with self._lock:
            if not self._pages:
                self._run(f"mkdir -p {self.root}/out/pages {self.root}/out/shots")
                subprocess.run(["rsync", "-a", "--delete", "--exclude", ".git", "--exclude", "out", f"{ROOT}/", f"{self.ssh}:{self.root}/"],
                               check=True)
            key = str(page)
            if key not in self._pages:
                name = hashlib.sha256(Path(page).read_bytes()).hexdigest()[:16] + ".html"
                subprocess.run(["rsync", "-a", str(page), f"{self.ssh}:{self.root}/out/pages/{name}"], check=True)
                self._pages[key] = f"out/pages/{name}"

    def render(self, page, clip, f0, f1, fps, size, dest):
        self.setup(page)
        tag = f"{Path(dest).name}-{f0}-{f1}"
        rd = f"out/shots/{tag}"
        t = shot_timeout(f0, f1)          # on the far side too: it ends even if this machine or the link dies
        self._run(f"cd {self.root} && rm -rf {rd} && FILM_PAGE_TIMEOUT_MS=240000 timeout -k 30 {t} {self.python} bin/render {self._pages[str(page)]} "
                  f"--clip {shlex.quote(clip)} --frames {f0}:{f1} --fps {fps} --size {size} --png-dir {rd}", stdout=subprocess.DEVNULL, timeout=t + 60)
        Path(dest).mkdir(parents=True, exist_ok=True)
        subprocess.run(["rsync", "-a", f"{self.ssh}:{self.root}/{rd}/", f"{dest}/"], check=True)
        self._run(f"rm -rf {self.root}/{rd}")


# ---------- encoders ----------
class FrameEncoder:
    """PNG folder (f00000.png, ...) -> one clip. params() goes into each shot's fingerprint."""
    name, file, ext = "?", "", ".mp4"

    def params(self) -> dict:
        return {}

    def encode(self, png_dir: Path, fps: int, out: Path) -> None:
        raise NotImplementedError

    def ffmpeg_args(self) -> list[str] | None:
        """Output codec arguments, for a joiner that has to re-encode (None: cannot)."""
        return None


class Joiner:
    name, file = "?", ""

    def join(self, clips: list[Path], out: Path, encoder: FrameEncoder) -> str:
        """-> how it joined ('copy' or 're-encode')."""
        raise NotImplementedError


def probe(path: Path, entries="stream=codec_name,profile,width,height,pix_fmt,r_frame_rate,time_base") -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", entries, "-of", "json", str(path)],
                       capture_output=True, text=True, check=True)
    return (json.loads(r.stdout).get("streams") or [{}])[0]


def frame_count(path: Path) -> int:
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                        "stream=nb_read_packets", "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True)
    return int(r.stdout.strip().split(",")[0])
