"""Audio-first synthesis, SHA-256 caching, timeline sync, and FFmpeg muxing."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from .providers import (
    AudioError,
    PROVIDERS,
    _to_standard_wav,
    _validate_http_url,
    default_voice_for_actor,
    pick_auto_provider,
    synthesize_line,
)


def audio_cache_dir() -> Path:
    base = os.environ.get("FILM_CACHE_DIR")
    if base:
        return Path(base) / "audio"
    xdg = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(xdg) / "aifilm" / "audio"


def probe_duration(path: Path) -> float:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise AudioError("ffprobe is required to measure audio duration. Install FFmpeg and retry.")
    proc = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise AudioError(f"ffprobe failed on {path}: {proc.stderr.strip()}")
    try:
        return float(proc.stdout.strip())
    except ValueError as exc:
        raise AudioError(f"Could not parse duration of {path}: {proc.stdout!r}") from exc


def resolve_config(spec_audio: Any, cli_audio: str | bool | None = None, no_audio: bool = False) -> dict[str, Any] | None:
    """Merge film.yaml `audio:` with CLI `--audio` / `--no-audio` into a normalized dict (or None if silent)."""
    if no_audio:
        return None
    base: dict[str, Any] | None = None
    if spec_audio is True:
        base = {"provider": "auto"}
    elif isinstance(spec_audio, str) and spec_audio.strip():
        base = {"provider": spec_audio.strip().lower()}
    elif isinstance(spec_audio, dict):
        base = dict(spec_audio)
        if base.get("enabled") is False:
            return None
        base.setdefault("provider", "auto")
    elif spec_audio is False or spec_audio is None:
        base = None

    if cli_audio is True:
        base = dict(base or {})
        base.setdefault("provider", "auto")
    elif isinstance(cli_audio, str) and cli_audio.strip():
        val = cli_audio.strip().lower()
        if val in ("off", "none", "false", "0"):
            return None
        base = dict(base or {})
        base["provider"] = "auto" if val in ("true", "1", "on") else val

    if base is None:
        return None
    prov = str(base.get("provider") or "auto").strip().lower()
    if prov not in PROVIDERS:
        raise AudioError(f"Unknown audio provider {prov!r}. Valid providers: {', '.join(PROVIDERS)}")
    base["provider"] = prov
    base.setdefault("sync", True)
    base.setdefault("pad", 0.35)
    base.setdefault("volume", 1.0)
    return base


def _resolve_music(music_val: Any, film_dir: Path) -> dict[str, Any] | None:
    if not music_val:
        return None
    if isinstance(music_val, str):
        cfg = {"file": music_val}
    elif isinstance(music_val, dict):
        cfg = dict(music_val)
    else:
        raise AudioError("audio.music must be a file path string or a map `{file: ..., volume: 0.18, ...}`")
    raw_file = cfg.get("file")
    if not raw_file:
        raise AudioError("audio.music requires `file:` (path to an .mp3 or .wav)")
    p = Path(str(raw_file))
    if not p.is_absolute():
        p = (film_dir / p).resolve()
    if not p.is_file():
        raise AudioError(f"Background music file not found: {p}")
    return {
        "file": p,
        "volume": float(cfg.get("volume", 0.18)),
        "duck": float(cfg.get("duck", 0.35)),
        "fade_in": float(cfg.get("fade_in", 0.6)),
        "fade_out": float(cfg.get("fade_out", 1.2)),
        "loop": bool(cfg.get("loop", True)),
    }


def validate_film_audio(film_data: dict[str, Any], film_dir: Path) -> list[tuple[tuple, str]]:
    """Fast static checks on `audio:` and `say.audio:` for `bin/film check` / G0 lint."""
    problems: list[tuple[tuple, str]] = []
    raw_audio = film_data.get("audio")
    action = film_data.get("action") or []

    # Validate any per-step pre-recorded `audio:` file paths even if top-level audio: is omitted
    for i, st in enumerate(action):
        if isinstance(st, dict) and st.get("do") == "say" and st.get("audio"):
            p = Path(str(st["audio"]))
            resolved = p if p.is_absolute() else (film_dir / p).resolve()
            if not resolved.is_file():
                problems.append((("action", i, "audio"), f"audio file not found: {st['audio']} (resolved: {resolved})"))

    if raw_audio in (None, False):
        return problems

    try:
        cfg = resolve_config(raw_audio)
    except AudioError as exc:
        problems.append((("audio",), str(exc)))
        return problems
    if not cfg:
        return problems

    prov = cfg["provider"]
    if cfg.get("base_url"):
        try:
            _validate_http_url(str(cfg["base_url"]))
        except AudioError as exc:
            problems.append((("audio", "base_url"), str(exc)))
    elif prov == "openai-compatible":
        problems.append((("audio", "base_url"), "`openai-compatible` requires `base_url:` (e.g. http://localhost:8880/v1)"))

    if cfg.get("speed") is not None:
        sp = float(cfg["speed"])
        if not (0.25 <= sp <= 4.0):
            problems.append((("audio", "speed"), f"speed must be between 0.25 and 4.0 (got {sp})"))

    if cfg.get("volume") is not None and float(cfg["volume"]) < 0:
        problems.append((("audio", "volume"), f"volume must be >= 0 (got {cfg['volume']})"))

    if cfg.get("music"):
        m = cfg["music"]
        raw_file = m if isinstance(m, str) else (m.get("file") if isinstance(m, dict) else None)
        if raw_file:
            mp = Path(str(raw_file))
            resolved_m = mp if mp.is_absolute() else (film_dir / mp).resolve()
            if not resolved_m.is_file():
                problems.append((("audio", "music"), f"background music file not found: {raw_file} (resolved: {resolved_m})"))

    if prov == "file":
        for i, st in enumerate(action):
            if isinstance(st, dict) and st.get("do") == "say" and st.get("text") and not st.get("audio"):
                problems.append((("action", i), "`audio.provider` is `file`, so every `say` step needs `audio: ./line.wav`"))

    return problems


def _cache_key(provider: str, model: str, voice: str, speed: Any, instructions: Any, text: str) -> str:
    blob = json.dumps(
        {
            "v": 1,
            "provider": provider,
            "model": model,
            "voice": voice,
            "speed": speed,
            "instructions": instructions,
            "text": text,
        },
        sort_keys=True,
    ).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()[:24]


def prepare_film_audio(
    film_data: dict[str, Any],
    film_dir: Path,
    audio_cfg: dict[str, Any],
    *,
    cache_dir: Path | None = None,
) -> dict[str, Any]:
    """Synthesize (or load) every `say` line's audio and return a manifest + synced durations.

    Mutates nothing in `film_data`; returns:
        {
          "provider": resolved_provider,
          "lines": {step_index: {"wav": Path, "duration": float, "voice": str, "who": str, "text": str}},
          "step_durations": {step_index: float},   # only for say steps without explicit dur: when sync=True
          "music": resolved_music_dict | None,
          "volume": float,
        }
    """
    action = film_data.get("action") or []
    cast = film_data.get("cast") or {}
    voices_map = dict(audio_cfg.get("voices") or {})
    default_voice = audio_cfg.get("voice")
    sync = bool(audio_cfg.get("sync", True))
    pad = float(audio_cfg.get("pad", 0.35))
    cdir = cache_dir or audio_cache_dir()
    cdir.mkdir(parents=True, exist_ok=True)

    # Check if any say steps need TTS synthesis
    say_steps = [(i, st) for i, st in enumerate(action) if isinstance(st, dict) and st.get("do") == "say" and st.get("text")]
    needs_tts = any(not st.get("audio") for _, st in say_steps)

    provider = audio_cfg["provider"]
    if needs_tts and provider == "auto":
        provider = pick_auto_provider(audio_cfg)

    # Stable actor ordering so each character automatically receives a distinct voice
    actor_order: list[str] = list(cast.keys())
    for _, st in say_steps:
        who = st.get("who")
        if who and who not in actor_order:
            actor_order.append(who)

    lines: dict[int, dict[str, Any]] = {}
    step_durations: dict[int, float] = {}

    for idx, st in say_steps:
        who = str(st.get("who") or "")
        text = str(st.get("text") or "").strip()
        if not text:
            continue

        if st.get("audio"):
            raw_path = Path(str(st["audio"]))
            if not raw_path.is_absolute():
                raw_path = (film_dir / raw_path).resolve()
            if not raw_path.is_file():
                raise AudioError(f"action[{idx}].audio file not found: {raw_path}")
            key = hashlib.sha256(f"{raw_path}:{raw_path.stat().st_mtime_ns}:{raw_path.stat().st_size}".encode()).hexdigest()[:24]
            wav = cdir / f"file-{key}.wav"
            if not wav.is_file():
                _to_standard_wav(raw_path, wav)
            voice_used = f"file:{raw_path.name}"
        else:
            if provider == "file":
                raise AudioError(
                    f"action[{idx}] ({who}: {text[:30]!r}) has no `audio:` file path, "
                    "but `audio.provider` is `file`. Add `audio: ./line.mp3` on the step or pick a TTS provider."
                )
            actor_cfg = cast.get(who) if isinstance(cast.get(who), dict) else {}
            actor_idx = actor_order.index(who) if who in actor_order else idx
            voice_used = str(
                st.get("voice")
                or voices_map.get(who)
                or actor_cfg.get("voice")
                or default_voice
                or default_voice_for_actor(provider, actor_idx)
            )
            model_used = str(audio_cfg.get("model") or "")
            key = _cache_key(
                provider,
                model_used,
                voice_used,
                audio_cfg.get("speed"),
                audio_cfg.get("instructions"),
                text,
            )
            wav = cdir / f"{provider}-{key}.wav"
            if not wav.is_file():
                tmp_wav = cdir / f".tmp-{provider}-{key}-{os.getpid()}.wav"
                try:
                    synthesize_line(provider, text, voice_used, tmp_wav, audio_cfg)
                    os.replace(tmp_wav, wav)
                finally:
                    tmp_wav.unlink(missing_ok=True)

        dur = probe_duration(wav)
        lines[idx] = {"wav": wav, "duration": dur, "voice": voice_used, "who": who, "text": text}
        if sync and st.get("dur") is None:
            step_durations[idx] = round(max(dur + pad, 1.2), 2)

    music = _resolve_music(audio_cfg.get("music"), film_dir)
    fixed_dur = film_data.get("duration")
    if isinstance(fixed_dur, (int, float)) and lines:
        spoken_total = sum(v["duration"] for v in lines.values())
        if float(fixed_dur) < spoken_total - 0.1:
            print(
                f"audio: warning: film duration ({fixed_dur}s) is shorter than total dialogue ({spoken_total:.1f}s); "
                "set `duration: auto` so spoken lines are not cut off.",
                file=sys.stderr,
            )
    return {
        "provider": provider,
        "lines": lines,
        "step_durations": step_durations,
        "music": music,
        "volume": float(audio_cfg.get("volume", 1.0)),
    }


def mux_audio(
    video_mp4: Path,
    out_mp4: Path,
    manifest: dict[str, Any],
    steps: list[dict[str, Any]],
    total_duration: float | None = None,
) -> Path:
    """Place every spoken line at its exact compiled start time, mix optional music, and mux AAC into `out_mp4`."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise AudioError("FFmpeg is required to mux audio into MP4.")

    vid_dur = float(total_duration or probe_duration(video_mp4))
    lines = manifest.get("lines") or {}
    music = manifest.get("music")
    voice_vol = float(manifest.get("volume", 1.0))

    # Match each synthesized line to its compiled step timing from window.__STEPS
    scheduled: list[tuple[float, Path]] = []
    for st in steps:
        if st.get("do") != "say":
            continue
        idx = st.get("i")
        if idx in lines:
            t_start = max(0.0, float(st.get("start") or 0.0))
            scheduled.append((t_start, Path(lines[idx]["wav"])))

    if not scheduled and not music:
        if video_mp4.resolve() != out_mp4.resolve():
            shutil.copyfile(video_mp4, out_mp4)
        return out_mp4

    cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(video_mp4)]
    filter_parts: list[str] = []
    input_idx = 1

    # Add speech inputs
    speech_labels: list[str] = []
    for t_start, wav_path in scheduled:
        cmd += ["-i", str(wav_path)]
        delay_ms = int(round(t_start * 1000))
        lbl = f"s{input_idx}"
        filter_parts.append(
            f"[{input_idx}:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
            f"adelay={delay_ms}|{delay_ms},apad=whole_dur={vid_dur:.3f}[{lbl}]"
        )
        speech_labels.append(f"[{lbl}]")
        input_idx += 1

    has_speech = bool(speech_labels)
    if has_speech:
        if len(speech_labels) == 1:
            filter_parts.append(
                f"{speech_labels[0]}volume={voice_vol:.3f},atrim=0:{vid_dur:.3f},asetpts=PTS-STARTPTS[speech]"
            )
        else:
            filter_parts.append(
                f"{''.join(speech_labels)}amix=inputs={len(speech_labels)}:duration=longest:normalize=0,"
                f"volume={voice_vol:.3f},atrim=0:{vid_dur:.3f},asetpts=PTS-STARTPTS[speech]"
            )

    if music:
        if music["loop"]:
            cmd += ["-stream_loop", "-1", "-i", str(music["file"])]
        else:
            cmd += ["-i", str(music["file"])]
        m_idx = input_idx
        input_idx += 1
        fade_in = max(0.0, float(music["fade_in"]))
        fade_out = max(0.0, float(music["fade_out"]))
        fade_out_start = max(0.0, vid_dur - fade_out)
        m_chain = [
            "aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo",
            f"atrim=0:{vid_dur:.3f}",
            "asetpts=PTS-STARTPTS",
            f"volume={float(music['volume']):.3f}",
        ]
        if fade_in > 0:
            m_chain.append(f"afade=t=in:st=0:d={min(fade_in, vid_dur):.3f}")
        if fade_out > 0 and vid_dur > 0.2:
            m_chain.append(f"afade=t=out:st={fade_out_start:.3f}:d={min(fade_out, vid_dur):.3f}")
        filter_parts.append(f"[{m_idx}:a]{','.join(m_chain)}[music_raw]")

        if has_speech:
            # Smoothly duck music under dialogue via sidechain compression
            duck = max(0.0, min(1.0, float(music["duck"])))
            if duck > 0.01:
                ratio = round(1.0 + duck * 12.0, 2)
                filter_parts.append("[speech]asplit=2[sp_mix][sp_sc]")
                filter_parts.append(
                    f"[music_raw][sp_sc]sidechaincompress=threshold=0.02:ratio={ratio}:attack=25:release=350[music_duck]"
                )
                filter_parts.append(
                    "[sp_mix][music_duck]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[aout]"
                )
            else:
                filter_parts.append(
                    "[speech][music_raw]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[aout]"
                )
        else:
            filter_parts.append("[music_raw]alimiter=limit=0.95[aout]")
    else:
        filter_parts.append("[speech]alimiter=limit=0.95[aout]")

    with tempfile.TemporaryDirectory(prefix="aifilm-mux-", dir=out_mp4.parent) as td:
        tmp_out = Path(td) / "muxed.mp4"
        cmd += [
            "-filter_complex",
            ";".join(filter_parts),
            "-map",
            "0:v:0",
            "-map",
            "[aout]",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-shortest",
            "-movflags",
            "+faststart",
            str(tmp_out),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0 or not tmp_out.is_file():
            raise AudioError(f"FFmpeg audio mux failed: {proc.stderr.strip()}")
        os.replace(tmp_out, out_mp4)
    return out_mp4
