"""The shared on-disk cache of rendered frames and measurements (bin/film, the tests, every pytest-xdist worker).

A frame of a film page is a pure function of the built page, the edit or camera, the time and the size; so is every
measurement bin/film takes of it. Each value is stored under a key made of:

    the built page   sha256 of the page's HTML (core + every src/ file + the library + the film's spec) and its size
    the code         sha256 of the engine's bin/ files (src/load.yaml `engine:`: bin/film, bin/*.py, the measuring code)
    the question     what was measured (a frame, measure_frame, paper_share, the whole measured edit) and where (clip, t)

so a change to any src/ file, library file, film or to the measuring code gives new keys: nothing is ever invalidated by
hand and a stale value cannot be read. Writes go to a temporary file in the same folder and are renamed into place
(atomic on one file system), so parallel workers and runs share the folder safely; a torn or unreadable entry is a miss.

    FILM_CACHE=0            off (every value computed; nothing read or written)
    FILM_CACHE_DIR=PATH     where (default: out/film-cache in the repo)
    FILM_CACHE_VERIFY=1     compute every value even on a hit and fail if it differs from the stored one
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
from pathlib import Path

try:
    import fcntl as _fcntl
except ImportError:
    _fcntl = None

try:
    import msvcrt as _msvcrt
except ImportError:
    _msvcrt = None

ROOT = Path(__file__).resolve().parents[1]


def engine_globs(root: Path = ROOT) -> list:
    """src/load.yaml `engine:`, the one list of the files a film's result depends on (gate stamp, cache, impact: M7)."""
    import yaml
    return list(yaml.safe_load((root / "src" / "load.yaml").read_text())["engine"])


def code_files(root: Path = ROOT) -> list:
    """The measuring code: the engine files under bin/ (bin/film, every bin/*.py, this file among them, bin/render)."""
    return sorted({p for g in engine_globs(root) if g.startswith("bin/") for p in root.glob(g)
                   if p.is_file() and "__pycache__" not in p.parts})


CODE_FILES = code_files()
STATS = {"hit": 0, "miss": 0, "put": 0}


class CacheMismatch(AssertionError):
    pass


def enabled() -> bool:
    return os.environ.get("FILM_CACHE", "1").strip().lower() not in ("0", "off", "no", "false")


def verify() -> bool:
    return os.environ.get("FILM_CACHE_VERIFY", "").strip().lower() in ("1", "on", "yes", "true")


def cache_dir() -> Path:
    return Path(os.environ.get("FILM_CACHE_DIR") or ROOT / "out" / "film-cache")


_CODE: dict = {}


def code_key() -> str:
    """The measuring code's own hash (read once per process: a mutation run starts a new process for each mutation)."""
    sig = tuple((str(f), f.stat().st_mtime_ns, f.stat().st_size) for f in CODE_FILES if f.is_file())
    if sig not in _CODE:
        h = hashlib.sha256()
        for f in CODE_FILES:
            if f.is_file():
                h.update(f.name.encode() + b"\0" + f.read_bytes() + b"\0")
        _CODE.clear()
        _CODE[sig] = h.hexdigest()
    return _CODE[sig]


def page_key(html: str | bytes, size, machine: str = "") -> str:
    """The built page at a size, drawn on this kind of machine and browser (text draws differently on Linux and macOS)."""
    b = html.encode() if isinstance(html, str) else html
    return hashlib.sha256(b + f"\0{size[0]}x{size[1]}\0{machine}".encode()).hexdigest()


def key(*parts) -> str:
    return hashlib.sha256(json.dumps([code_key(), *parts], sort_keys=True, default=str).encode()).hexdigest()


def _path(kind: str, k: str, ext: str) -> Path:
    return cache_dir() / kind / k[:2] / f"{k[2:]}{ext}"


def get(kind: str, k: str, ext: str = ".bin") -> bytes | None:
    if not enabled():
        return None
    try:
        return _path(kind, k, ext).read_bytes()
    except OSError:
        return None


def put(kind: str, k: str, data: bytes, ext: str = ".bin"):
    if not enabled():
        return
    p = _path(kind, k, ext)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".tmp-")
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        os.replace(tmp, p)
        STATS["put"] += 1
    except OSError:                                    # a full disk or a read-only folder: the value is only not kept
        try:
            os.unlink(tmp)
        except (OSError, UnboundLocalError):
            pass


class locked:
    """Hold the key's lock (a cross-platform file lock beside the entry) while a value is looked up and, on a miss,
    computed: a second process asking for the same key waits, then reads what the first stored, instead of computing it
    again. Uses `fcntl.flock` on POSIX, `msvcrt.locking` on Windows, and an atomic `O_CREAT|O_EXCL` lockfile fallback
    if neither OS primitive is present. Off when the cache is off."""

    def __init__(self, kind: str, k: str):
        self.kind, self.k = kind, k
        self.fh = None
        self._mode = None
        self._lock_path: Path | None = None

    def __enter__(self):
        if not enabled():
            return self
        p = _path(self.kind, self.k, ".lock")
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
        except OSError:                                # a read-only folder: no lock, each process computes (as before)
            return self
        if _fcntl is not None:
            try:
                self.fh = open(p, "a")
            except OSError:
                return self
            _fcntl.flock(self.fh, _fcntl.LOCK_EX)
            self._mode = "fcntl"
            return self
        if _msvcrt is not None:
            try:
                self.fh = open(p, "a+b")
                self.fh.seek(0, os.SEEK_END)
                if self.fh.tell() == 0:
                    self.fh.write(b"\0")
                    self.fh.flush()
            except OSError:
                if self.fh is not None:
                    self.fh.close()
                    self.fh = None
                return self
            # LK_LOCK times out after ~10 s with EDEADLK on Windows; poll LK_NBLCK so long renders wait cleanly.
            while True:
                try:
                    self.fh.seek(0)
                    _msvcrt.locking(self.fh.fileno(), _msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    time.sleep(0.05)
            self._mode = "msvcrt"
            return self
        # Pure-Python atomic lockfile fallback when neither fcntl nor msvcrt exists.
        self._lock_path = p
        while True:
            try:
                fd = os.open(str(p), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, f"{os.getpid()}\n".encode())
                os.close(fd)
                self._mode = "atomic"
                return self
            except FileExistsError:
                try:
                    if time.time() - p.stat().st_mtime > 3600:
                        p.unlink(missing_ok=True)
                        continue
                except OSError:
                    pass
                time.sleep(0.05)
            except OSError:
                self._lock_path = None
                return self

    def __exit__(self, *exc):
        if self._mode == "fcntl" and self.fh is not None:
            try:
                _fcntl.flock(self.fh, _fcntl.LOCK_UN)
            finally:
                self.fh.close()
                self.fh = None
        elif self._mode == "msvcrt" and self.fh is not None:
            try:
                self.fh.seek(0)
                _msvcrt.locking(self.fh.fileno(), _msvcrt.LK_UNLCK, 1)
            except OSError:
                pass
            finally:
                self.fh.close()
                self.fh = None
        elif self._mode == "atomic" and self._lock_path is not None:
            try:
                self._lock_path.unlink(missing_ok=True)
            except OSError:
                pass
            self._lock_path = None
        self._mode = None
        return False


def get_json(kind: str, k: str):
    raw = get(kind, k, ".json")
    if raw is None:
        return None
    try:
        return json.loads(raw)["v"]
    except (ValueError, KeyError, TypeError):           # torn or foreign: a miss
        return None


def put_json(kind: str, k: str, value):
    # Preserve the author's object order. Replayed edit specs also form part of the next page's content hash.
    put(kind, k, json.dumps({"v": value}).encode(), ".json")


def cached_json(kind: str, k: str, compute, replay=None):
    """The value under k, or compute() stored under it. replay() runs on a hit to leave the page as compute() would."""
    if not enabled():
        return compute()
    v = get_json(kind, k)
    if v is not None and not verify():
        STATS["hit"] += 1
        if replay:
            replay()
        return v
    r = json.loads(json.dumps(compute()))           # the stored form (tuples as lists), so a hit and a miss look alike
    if v is not None and v != r:
        raise CacheMismatch(f"film cache {kind}/{k[:12]}: the stored value differs from a fresh one: {str(v)[:200]} != {str(r)[:200]}")
    STATS["miss"] += 1
    put_json(kind, k, r)
    return r


def cached_bytes(kind: str, k: str, compute, ext=".png", replay=None) -> bytes:
    if not enabled():
        return compute()
    v = get(kind, k, ext)
    if v is not None and not verify():
        STATS["hit"] += 1
        if replay:
            replay()
        return v
    r = compute()
    if v is not None and v != r:
        raise CacheMismatch(f"film cache {kind}/{k[:12]}: stored bytes differ from a fresh render")
    STATS["miss"] += 1
    put(kind, k, r, ext)
    return r
