"""Multi-provider text-to-speech backends for PraisonAI Film (zero required third-party deps)."""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


class AudioError(RuntimeError):
    """Raised when audio synthesis, validation, or FFmpeg mixing fails."""


PROVIDERS = (
    "auto",
    "system",
    "edge",
    "ollama",
    "lmstudio",
    "openai-compatible",
    "kokoro",
    "piper",
    "openai",
    "elevenlabs",
    "file",
)

# Built-in friendly aliases for popular ElevenLabs pre-made voices (users may also pass any raw voice_id).
ELEVENLABS_VOICES: dict[str, str] = {
    "rachel": "21m00Tcm4TlvDq8ikWAM",
    "adam": "pNInz6obpgDQGcFmaJgB",
    "aria": "9BWtsMINqrJLrRacOk9x",
    "sarah": "EXAVITQu4vr4xnSDxMaL",
    "charlie": "IKne3meq5aSn9XLyUdCD",
    "george": "JBFqnCBsd6RMkjVDRZzb",
    "callum": "N2lVS1w4EtoT3dr4eOWO",
    "lily": "pFZP5JQG7iQjIQuC4Bku",
    "daniel": "onwK4e9ZLuTAKqWW03F9",
    "jessica": "cgSgspJ2msm6clMCkdW9",
    "chris": "iP95p4xoKVk53GoZ742B",
    "eric": "cjVigY5qzO86Huf0OWal",
    "brian": "nPczCjzI2devNBz1zQrb",
    "matilda": "XrExE9yKIg1WjnnlVkGX",
    "will": "bIHbv24MWmeRgasZH58o",
    "laura": "FGY2WhTYpPnrIDTdsKH5",
    "bella": "EXAVITQu4vr4xnSDxMaL",
    "josh": "TxGEqnHWrfWFTfGW9XjX",
}

DEFAULT_ROSTERS: dict[str, tuple[str, ...]] = {
    "system": ("Samantha", "Daniel", "Karen", "Rishi", "Moira", "Tessa"),
    "edge": (
        "en-US-AriaNeural",
        "en-US-GuyNeural",
        "en-GB-SoniaNeural",
        "en-GB-RyanNeural",
        "en-AU-NatashaNeural",
        "en-US-JennyNeural",
    ),
    "ollama": ("Zoey", "Easton", "Freya", "default"),
    "lmstudio": ("alloy", "echo", "nova", "onyx", "fable", "shimmer"),
    "openai-compatible": ("alloy", "echo", "nova", "onyx", "fable", "shimmer"),
    "kokoro": ("af_heart", "am_michael", "bf_emma", "bm_george", "af_bella", "am_adam"),
    "piper": ("default",),
    "openai": ("coral", "ash", "nova", "onyx", "sage", "echo", "alloy", "shimmer"),
    "elevenlabs": ("rachel", "adam", "aria", "george", "sarah", "daniel", "lily", "charlie"),
}

DEFAULT_MODELS: dict[str, str] = {
    "ollama": "phonon",
    "lmstudio": "tts-1",
    "openai-compatible": "tts-1",
    "kokoro": "kokoro",
    "openai": "gpt-4o-mini-tts",
    "elevenlabs": "eleven_multilingual_v2",
}


def _validate_http_url(url: str, label: str = "base_url") -> str:
    parsed = urllib.parse.urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise AudioError(f"{label} must be a valid http:// or https:// URL (got {url!r})")
    return url.strip().rstrip("/")


def _ollama_base_url(cfg: dict[str, Any]) -> str:
    if cfg.get("base_url"):
        return _validate_http_url(str(cfg["base_url"]))
    host = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").strip()
    if not host.startswith(("http://", "https://")):
        host = "http://" + host
    base = _validate_http_url(host, "OLLAMA_HOST")
    return base if base.endswith("/v1") else f"{base}/v1"


def _ollama_speech_models(base_url: str | None = None, timeout: float = 1.5) -> list[str]:
    """Return installed Ollama speech models (best-effort probe; never raises)."""
    try:
        raw = base_url or os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
        if not raw.startswith(("http://", "https://")):
            raw = "http://" + raw
        root = raw.rstrip("/")
        if root.endswith("/v1"):
            root = root[:-3]
        req = urllib.request.Request(f"{root}/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        names = [m.get("name", "") for m in data.get("models", []) if isinstance(m, dict)]
        speech_hints = ("phonon", "kokoro", "tts", "speech", "orpheus", "parler", "bark", "chatterbox", "lfm-audio")
        return [n for n in names if any(h in n.lower() for h in speech_hints)]
    except Exception:
        return []


def _http_reachable(url: str, timeout: float = 1.0) -> bool:
    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=timeout):
            return True
    except urllib.error.HTTPError:
        return True
    except Exception:
        return False


def _has_python_module(name: str) -> bool:
    import importlib.util
    return importlib.util.find_spec(name) is not None


def _system_tts_binary() -> str | None:
    sys_name = platform.system().lower()
    if sys_name == "darwin":
        return shutil.which("say")
    if sys_name == "windows":
        return shutil.which("powershell") or shutil.which("pwsh")
    for cmd in ("espeak-ng", "espeak", "spd-say"):
        found = shutil.which(cmd)
        if found:
            return found
    return None


def _macos_available_voices() -> list[str]:
    if platform.system().lower() != "darwin" or not shutil.which("say"):
        return []
    try:
        proc = subprocess.run(["say", "-v", "?"], capture_output=True, text=True, timeout=5)
        voices = []
        for line in proc.stdout.splitlines():
            parts = line.split()
            if parts:
                voices.append(parts[0])
        return voices
    except Exception:
        return []


def pick_auto_provider(cfg: dict[str, Any] | None = None) -> str:
    """Choose the best immediately usable TTS provider on this machine."""
    cfg = cfg or {}
    if os.environ.get("ELEVENLABS_API_KEY"):
        return "elevenlabs"
    if os.environ.get("OPENAI_API_KEY"):
        return "openai"
    if _ollama_speech_models(cfg.get("base_url")):
        return "ollama"
    if _has_python_module("edge_tts"):
        return "edge"
    if _has_python_module("kokoro_onnx") or _has_python_module("kokoro") or _http_reachable("http://127.0.0.1:8880/v1/models"):
        return "kokoro"
    if shutil.which("piper") or _has_python_module("piper"):
        return "piper"
    if _system_tts_binary():
        return "system"
    raise AudioError(
        "No TTS provider is ready. Set ELEVENLABS_API_KEY or OPENAI_API_KEY, "
        "pull a speech model in Ollama (`ollama pull phonon`), or install `pip install edge-tts`."
    )


def list_providers() -> list[dict[str, Any]]:
    """Return status metadata for every supported audio provider."""
    el_ready = bool(os.environ.get("ELEVENLABS_API_KEY"))
    oa_ready = bool(os.environ.get("OPENAI_API_KEY"))
    ollama_models = _ollama_speech_models()
    edge_ready = _has_python_module("edge_tts")
    kokoro_srv = _http_reachable("http://127.0.0.1:8880/v1/models")
    kokoro_ready = _has_python_module("kokoro_onnx") or _has_python_module("kokoro") or kokoro_srv
    piper_ready = bool(shutil.which("piper") or _has_python_module("piper"))
    lm_ready = _http_reachable("http://127.0.0.1:1234/v1/models")
    sys_bin = _system_tts_binary()
    return [
        {
            "name": "auto",
            "ready": any([el_ready, oa_ready, ollama_models, edge_ready, kokoro_ready, piper_ready, sys_bin]),
            "local": True,
            "cost": "Varies",
            "detail": f"Picks the best ready provider automatically (currently: {pick_auto_provider() if any([el_ready, oa_ready, ollama_models, edge_ready, kokoro_ready, piper_ready, sys_bin]) else 'none'})",
            "setup": "audio: true",
        },
        {
            "name": "system",
            "ready": bool(sys_bin),
            "local": True,
            "cost": "Free",
            "detail": f"Built-in OS voices ({sys_bin or 'not found'}) — zero install, 100% offline",
            "setup": "audio: system",
        },
        {
            "name": "edge",
            "ready": edge_ready,
            "local": False,
            "cost": "Free",
            "detail": "Microsoft Edge neural voices — free, no API key required",
            "setup": "pip install edge-tts  # then audio: edge",
        },
        {
            "name": "ollama",
            "ready": bool(ollama_models),
            "local": True,
            "cost": "Free",
            "detail": f"Local Ollama /v1/audio/speech ({', '.join(ollama_models) if ollama_models else 'no speech model pulled yet'})",
            "setup": "ollama pull phonon  # then audio: {provider: ollama, model: phonon}",
        },
        {
            "name": "kokoro",
            "ready": kokoro_ready,
            "local": True,
            "cost": "Free",
            "detail": "Open-weight Kokoro-82M neural voices (Apache-2.0, local Python or Kokoro-FastAPI on :8880)",
            "setup": "pip install kokoro-onnx  # or run Kokoro-FastAPI on http://localhost:8880/v1",
        },
        {
            "name": "piper",
            "ready": piper_ready,
            "local": True,
            "cost": "Free",
            "detail": "Ultra-fast offline CPU ONNX TTS (great on laptops & Raspberry Pi)",
            "setup": "pip install piper-tts  # then audio: {provider: piper, model: en_US-lessac-medium.onnx}",
        },
        {
            "name": "lmstudio",
            "ready": lm_ready,
            "local": True,
            "cost": "Free",
            "detail": "LM Studio local server (:1234/v1) when paired with a TTS plugin (or any local /v1/audio/speech server)",
            "setup": "audio: {provider: lmstudio, base_url: http://localhost:1234/v1}",
        },
        {
            "name": "openai-compatible",
            "ready": True,
            "local": True,
            "cost": "Varies",
            "detail": "Any OpenAI-compatible /v1/audio/speech server (Speaches, Kokoro-FastAPI, OpenedAI-Speech, LiteLLM)",
            "setup": "audio: {provider: openai-compatible, base_url: http://localhost:8880/v1, model: kokoro}",
        },
        {
            "name": "openai",
            "ready": oa_ready,
            "local": False,
            "cost": "Paid API",
            "detail": "OpenAI TTS (gpt-4o-mini-tts / tts-1 / tts-1-hd) via OPENAI_API_KEY",
            "setup": 'export OPENAI_API_KEY="sk-..."  # then audio: openai',
        },
        {
            "name": "elevenlabs",
            "ready": el_ready,
            "local": False,
            "cost": "Paid API",
            "detail": "ElevenLabs cinema-grade voices (eleven_multilingual_v2) via ELEVENLABS_API_KEY",
            "setup": 'export ELEVENLABS_API_KEY="sk_..."  # then audio: elevenlabs',
        },
        {
            "name": "file",
            "ready": True,
            "local": True,
            "cost": "Free",
            "detail": "Use your own pre-recorded .wav/.mp3 files on say steps (audio: ./line1.mp3)",
            "setup": "audio: file  # plus audio: ./lines/line1.mp3 on each say step",
        },
    ]


def default_voice_for_actor(provider: str, actor_index: int) -> str:
    roster = DEFAULT_ROSTERS.get(provider, ("default",))
    if provider == "system" and platform.system().lower() == "darwin":
        avail = set(_macos_available_voices())
        if avail:
            curated = [v for v in roster if v in avail]
            if curated:
                roster = tuple(curated)
    return roster[actor_index % len(roster)]


def _to_standard_wav(src: Path, dst_wav: Path, speed: float | None = None) -> None:
    """Convert any synthesized audio file to 48 kHz stereo PCM WAV for glitch-free FFmpeg mixing."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise AudioError("FFmpeg is required for audio processing. Install FFmpeg and retry.")
    af = []
    if speed is not None and abs(float(speed) - 1.0) > 1e-3:
        sp = max(0.5, min(2.0, float(speed)))
        af.append(f"atempo={sp:.3f}")
    cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(src)]
    if af:
        cmd += ["-af", ",".join(af)]
    cmd += ["-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(dst_wav)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not dst_wav.is_file():
        raise AudioError(f"FFmpeg could not decode audio from {src.name}: {proc.stderr.strip()}")


def _post_binary(url: str, headers: dict[str, str], payload: dict[str, Any], timeout: float = 90.0) -> bytes:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")[:400]
        raise AudioError(f"TTS request to {url} failed (HTTP {exc.code}): {err_body}") from None
    except urllib.error.URLError as exc:
        raise AudioError(f"Could not reach TTS server at {url}: {exc.reason}") from None


def _synth_system(text: str, voice: str, out_wav: Path, cfg: dict[str, Any]) -> None:
    sys_name = platform.system().lower()
    speed = float(cfg.get("speed") or 1.0)
    with tempfile.TemporaryDirectory(prefix="aifilm-sys-") as td:
        if sys_name == "darwin":
            say_bin = shutil.which("say")
            if not say_bin:
                raise AudioError("macOS `say` command not found.")
            raw = Path(td) / "line.aiff"
            rate = int(round(175 * max(0.5, min(2.0, speed))))
            avail = set(_macos_available_voices())
            cmd = [say_bin, "-r", str(rate), "-o", str(raw)]
            if voice and (not avail or voice in avail):
                cmd += ["-v", voice]
            cmd.append(text)
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode != 0:
                raise AudioError(f"macOS `say` failed: {proc.stderr.strip()}")
            _to_standard_wav(raw, out_wav)
            return
        if sys_name == "windows":
            ps = shutil.which("powershell") or shutil.which("pwsh")
            if not ps:
                raise AudioError("Windows PowerShell is required for `system` TTS.")
            raw = Path(td) / "line.wav"
            rate_val = max(-10, min(10, int(round((speed - 1.0) * 5))))
            script = (
                "Add-Type -AssemblyName System.Speech; "
                "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                f"$s.Rate = {rate_val}; "
                "$s.SetOutputToWaveFile($env:AIFILM_TTS_OUT); "
                "$s.Speak($env:AIFILM_TTS_TEXT); "
                "$s.Dispose();"
            )
            env = os.environ.copy()
            env["AIFILM_TTS_OUT"] = str(raw)
            env["AIFILM_TTS_TEXT"] = text
            proc = subprocess.run([ps, "-NoProfile", "-Command", script], env=env, capture_output=True, text=True)
            if proc.returncode != 0:
                raise AudioError(f"Windows SpeechSynthesizer failed: {proc.stderr.strip()}")
            _to_standard_wav(raw, out_wav)
            return
        espeak = shutil.which("espeak-ng") or shutil.which("espeak")
        if espeak:
            raw = Path(td) / "line.wav"
            wpm = int(round(165 * max(0.5, min(2.0, speed))))
            cmd = [espeak, "-s", str(wpm), "-w", str(raw)]
            if voice and voice not in ("default", "Samantha", "Daniel"):
                cmd += ["-v", voice]
            cmd.append(text)
            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode != 0:
                raise AudioError(f"{espeak} failed: {proc.stderr.strip()}")
            _to_standard_wav(raw, out_wav)
            return
        raise AudioError("No system TTS engine found. Install `espeak-ng` (Linux) or choose another provider (`edge`, `ollama`, `openai`, `elevenlabs`).")


def _synth_edge(text: str, voice: str, out_wav: Path, cfg: dict[str, Any]) -> None:
    try:
        import asyncio
        import edge_tts  # type: ignore
    except ImportError:
        raise AudioError("`edge` provider requires `edge-tts`. Install it with: pip install edge-tts") from None
    speed = float(cfg.get("speed") or 1.0)
    pct = int(round((max(0.5, min(2.0, speed)) - 1.0) * 100))
    rate = f"{pct:+d}%"
    with tempfile.TemporaryDirectory(prefix="aifilm-edge-") as td:
        raw = Path(td) / "line.mp3"
        async def _run():
            comm = edge_tts.Communicate(text, voice=voice or "en-US-AriaNeural", rate=rate)
            await comm.save(str(raw))
        asyncio.run(_run())
        _to_standard_wav(raw, out_wav)


def _synth_openai_compat(text: str, voice: str, out_wav: Path, cfg: dict[str, Any], provider: str) -> None:
    if provider == "openai":
        base_url = _validate_http_url(str(cfg.get("base_url") or "https://api.openai.com/v1"))
        key_env = str(cfg.get("api_key_env") or "OPENAI_API_KEY")
        api_key = os.environ.get(key_env, "").strip()
        if not api_key:
            raise AudioError(f"OpenAI TTS requires {key_env}. Run: export {key_env}=\"sk-...\"")
        model = str(cfg.get("model") or DEFAULT_MODELS["openai"])
        voice_name = voice or "coral"
    elif provider == "ollama":
        base_url = _ollama_base_url(cfg)
        key_env = str(cfg.get("api_key_env") or "OLLAMA_API_KEY")
        api_key = os.environ.get(key_env, "").strip() or "ollama"
        model = str(cfg.get("model") or DEFAULT_MODELS["ollama"])
        voice_name = voice or "default"
    elif provider == "lmstudio":
        base_url = _validate_http_url(str(cfg.get("base_url") or "http://127.0.0.1:1234/v1"))
        key_env = str(cfg.get("api_key_env") or "LMSTUDIO_API_KEY")
        api_key = os.environ.get(key_env, "").strip() or "lm-studio"
        model = str(cfg.get("model") or DEFAULT_MODELS["lmstudio"])
        voice_name = voice or "alloy"
    elif provider == "kokoro":
        base_url = _validate_http_url(str(cfg.get("base_url") or "http://127.0.0.1:8880/v1"))
        key_env = str(cfg.get("api_key_env") or "KOKORO_API_KEY")
        api_key = os.environ.get(key_env, "").strip() or "kokoro"
        model = str(cfg.get("model") or "kokoro")
        voice_name = voice or "af_heart"
    else:
        if not cfg.get("base_url"):
            raise AudioError("`openai-compatible` provider requires `base_url:` (e.g. http://localhost:8880/v1)")
        base_url = _validate_http_url(str(cfg["base_url"]))
        key_env = str(cfg.get("api_key_env") or "OPENAI_API_KEY")
        api_key = os.environ.get(key_env, "").strip() or "not-needed"
        model = str(cfg.get("model") or "tts-1")
        voice_name = voice or "alloy"

    url = f"{base_url}/audio/speech"
    payload: dict[str, Any] = {
        "model": model,
        "input": text,
        "voice": voice_name,
        "response_format": "wav" if provider == "ollama" else "mp3",
    }
    if cfg.get("speed") is not None:
        payload["speed"] = float(cfg["speed"])
    if cfg.get("instructions") and provider == "openai":
        payload["instructions"] = str(cfg["instructions"])

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    try:
        audio_bytes = _post_binary(url, headers, payload)
    except AudioError as exc:
        if provider == "ollama":
            raise AudioError(
                f"{exc}\nHint: Start Ollama and pull a speech model first: `ollama pull {model}`"
            ) from None
        if provider == "lmstudio":
            raise AudioError(
                f"{exc}\nHint: LM Studio needs a TTS plugin exposing `/v1/audio/speech` on {base_url}, "
                "or use `provider: ollama` / `kokoro` / `system` for local voices."
            ) from None
        raise
    ext = ".wav" if payload["response_format"] == "wav" else ".mp3"
    with tempfile.TemporaryDirectory(prefix="aifilm-http-") as td:
        raw = Path(td) / f"line{ext}"
        raw.write_bytes(audio_bytes)
        _to_standard_wav(raw, out_wav)


def _synth_elevenlabs(text: str, voice: str, out_wav: Path, cfg: dict[str, Any]) -> None:
    key_env = str(cfg.get("api_key_env") or "ELEVENLABS_API_KEY")
    api_key = os.environ.get(key_env, "").strip()
    if not api_key:
        raise AudioError(f"ElevenLabs TTS requires {key_env}. Run: export {key_env}=\"sk_...\"")
    raw_voice = (voice or "rachel").strip()
    voice_id = ELEVENLABS_VOICES.get(raw_voice.lower(), raw_voice)
    model = str(cfg.get("model") or DEFAULT_MODELS["elevenlabs"])
    base_url = _validate_http_url(str(cfg.get("base_url") or "https://api.elevenlabs.io/v1"))
    url = f"{base_url}/text-to-speech/{urllib.parse.quote(voice_id, safe='')}"
    payload: dict[str, Any] = {
        "text": text,
        "model_id": model,
        "voice_settings": {
            "stability": float(cfg.get("stability", 0.5)),
            "similarity_boost": float(cfg.get("similarity_boost", 0.75)),
        },
    }
    headers = {
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
        "xi-api-key": api_key,
    }
    audio_bytes = _post_binary(url, headers, payload)
    speed = cfg.get("speed")
    with tempfile.TemporaryDirectory(prefix="aifilm-el-") as td:
        raw = Path(td) / "line.mp3"
        raw.write_bytes(audio_bytes)
        _to_standard_wav(raw, out_wav, speed=float(speed) if speed is not None else None)


def _synth_kokoro(text: str, voice: str, out_wav: Path, cfg: dict[str, Any]) -> None:
    # Prefer local Kokoro-FastAPI server if base_url given or port 8880 is running.
    if cfg.get("base_url") or _http_reachable("http://127.0.0.1:8880/v1/models", timeout=0.6):
        _synth_openai_compat(text, voice or "af_heart", out_wav, cfg, "kokoro")
        return
    try:
        from kokoro_onnx import Kokoro  # type: ignore
        import soundfile as sf  # type: ignore
    except ImportError:
        raise AudioError(
            "`kokoro` needs either a local Kokoro-FastAPI server (http://localhost:8880/v1) "
            "or `pip install kokoro-onnx soundfile` with model/voices files."
        ) from None
    model_path = cfg.get("model") or os.environ.get("KOKORO_MODEL_PATH", "kokoro-v1.0.onnx")
    voices_path = cfg.get("voices_file") or os.environ.get("KOKORO_VOICES_PATH", "voices-v1.0.bin")
    if not Path(model_path).is_file() or not Path(voices_path).is_file():
        raise AudioError(
            f"Kokoro ONNX files not found ({model_path}, {voices_path}). "
            "Download kokoro-v1.0.onnx & voices-v1.0.bin or run Kokoro-FastAPI on http://localhost:8880/v1."
        )
    kokoro = Kokoro(str(model_path), str(voices_path))
    samples, sample_rate = kokoro.create(text, voice=voice or "af_heart", speed=float(cfg.get("speed") or 1.0))
    with tempfile.TemporaryDirectory(prefix="aifilm-kokoro-") as td:
        raw = Path(td) / "line.wav"
        sf.write(str(raw), samples, sample_rate)
        _to_standard_wav(raw, out_wav)


def _synth_piper(text: str, voice: str, out_wav: Path, cfg: dict[str, Any]) -> None:
    piper_bin = shutil.which("piper")
    model = cfg.get("model") or (voice if voice and voice.endswith(".onnx") else None) or os.environ.get("PIPER_MODEL")
    if not model:
        raise AudioError(
            "`piper` requires a local `.onnx` voice model via `audio: {provider: piper, model: path/to/en_US-lessac-medium.onnx}` "
            "or `PIPER_MODEL`."
        )
    with tempfile.TemporaryDirectory(prefix="aifilm-piper-") as td:
        raw = Path(td) / "line.wav"
        if piper_bin:
            cmd = [piper_bin, "--model", str(model), "--output_file", str(raw)]
        else:
            cmd = [sys.executable, "-m", "piper", "--model", str(model), "--output_file", str(raw)]
        proc = subprocess.run(cmd, input=text, capture_output=True, text=True)
        if proc.returncode != 0 or not raw.is_file():
            raise AudioError(f"Piper TTS failed: {proc.stderr.strip() or 'install with pip install piper-tts'}")
        speed = cfg.get("speed")
        _to_standard_wav(raw, out_wav, speed=float(speed) if speed is not None else None)


def synthesize_line(
    provider: str,
    text: str,
    voice: str,
    out_wav: Path,
    cfg: dict[str, Any] | None = None,
) -> Path:
    """Synthesize one line of speech to a 48 kHz stereo PCM WAV at `out_wav`."""
    cfg = cfg or {}
    prov = provider.strip().lower()
    if prov == "auto":
        prov = pick_auto_provider(cfg)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    if prov == "system":
        _synth_system(text, voice, out_wav, cfg)
    elif prov == "edge":
        _synth_edge(text, voice, out_wav, cfg)
    elif prov in ("openai", "ollama", "lmstudio", "openai-compatible"):
        _synth_openai_compat(text, voice, out_wav, cfg, prov)
    elif prov == "elevenlabs":
        _synth_elevenlabs(text, voice, out_wav, cfg)
    elif prov == "kokoro":
        _synth_kokoro(text, voice, out_wav, cfg)
    elif prov == "piper":
        _synth_piper(text, voice, out_wav, cfg)
    else:
        raise AudioError(f"Unknown audio provider {provider!r}. Valid providers: {', '.join(PROVIDERS)}")
    return out_wav
