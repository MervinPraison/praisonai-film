"""Tests for multi-provider audio synthesis, timeline sync, and voiced MP4 rendering."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from unittest import mock

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from praisonai_motion import audio as audio_mod  # noqa: E402


def _has_audio_stream(mp4: Path) -> tuple[bool, float]:
    proc = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "stream=codec_type,codec_name:format=duration",
            "-of",
            "json",
            str(mp4),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    info = json.loads(proc.stdout)
    streams = info.get("streams") or []
    has_aac = any(s.get("codec_type") == "audio" and s.get("codec_name") == "aac" for s in streams)
    dur = float((info.get("format") or {}).get("duration") or 0.0)
    return has_aac, dur


def _max_volume_db(mp4: Path) -> float:
    proc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(mp4), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True,
        text=True,
    )
    for line in proc.stderr.splitlines():
        if "max_volume:" in line:
            return float(line.split("max_volume:")[1].strip().split()[0])
    return -99.0


def test_resolve_config_variants():
    assert audio_mod.resolve_config(None) is None
    assert audio_mod.resolve_config(False) is None
    assert audio_mod.resolve_config(True)["provider"] == "auto"
    assert audio_mod.resolve_config("elevenlabs")["provider"] == "elevenlabs"
    assert audio_mod.resolve_config({"provider": "ollama", "model": "phonon"})["model"] == "phonon"
    assert audio_mod.resolve_config(True, no_audio=True) is None
    assert audio_mod.resolve_config(None, cli_audio="system")["provider"] == "system"
    assert audio_mod.resolve_config({"provider": "system"}, cli_audio="openai")["provider"] == "openai"
    with pytest.raises(audio_mod.AudioError):
        audio_mod.resolve_config("not-a-provider")


def test_http_payloads_for_elevenlabs_openai_ollama_lmstudio(tmp_path):
    # Generate a tiny valid 0.3 s tone WAV to return from mocked HTTP endpoints
    sample_wav = tmp_path / "tone.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=0.3", str(sample_wav)],
        check=True,
    )
    wav_bytes = sample_wav.read_bytes()

    captured = []

    def fake_post(url, headers, payload, timeout=90.0):
        captured.append((url, headers, payload))
        return wav_bytes

    with mock.patch("praisonai_motion.audio.providers._post_binary", side_effect=fake_post):
        with mock.patch.dict(os.environ, {"ELEVENLABS_API_KEY": "test-el", "OPENAI_API_KEY": "test-oa"}):
            audio_mod.synthesize_line("elevenlabs", "Hello world", "rachel", tmp_path / "el.wav", {})
            audio_mod.synthesize_line("openai", "Hello world", "coral", tmp_path / "oa.wav", {"instructions": "Warm"})
            audio_mod.synthesize_line("ollama", "Hello world", "Zoey", tmp_path / "ol.wav", {})
            audio_mod.synthesize_line("lmstudio", "Hello world", "alloy", tmp_path / "lm.wav", {})
            audio_mod.synthesize_line(
                "openai-compatible",
                "Hello world",
                "af_heart",
                tmp_path / "compat.wav",
                {"base_url": "http://127.0.0.1:8880/v1", "model": "kokoro"},
            )

    assert len(captured) == 5
    # ElevenLabs
    assert "text-to-speech/21m00Tcm4TlvDq8ikWAM" in captured[0][0]
    assert captured[0][1]["xi-api-key"] == "test-el"
    assert captured[0][2]["model_id"] == "eleven_multilingual_v2"
    # OpenAI
    assert captured[1][0] == "https://api.openai.com/v1/audio/speech"
    assert captured[1][2]["model"] == "gpt-4o-mini-tts"
    assert captured[1][2]["voice"] == "coral"
    assert captured[1][2]["instructions"] == "Warm"
    # Ollama
    assert captured[2][0].endswith("/v1/audio/speech")
    assert captured[2][2]["model"] == "phonon"
    assert captured[2][2]["voice"] == "Zoey"
    # LM Studio
    assert captured[3][0] == "http://127.0.0.1:1234/v1/audio/speech"
    # Custom OpenAI-compatible (Kokoro-FastAPI)
    assert captured[4][0] == "http://127.0.0.1:8880/v1/audio/speech"
    assert captured[4][2]["model"] == "kokoro"
    assert all((tmp_path / f).is_file() for f in ("el.wav", "oa.wav", "ol.wav", "lm.wav", "compat.wav"))


def test_real_system_voice_and_music_render_end_to_end(tmp_path):
    if not (shutil.which("say") or shutil.which("espeak-ng") or shutil.which("espeak")):
        pytest.skip("No local system TTS binary available on this machine")

    # Create a tiny synthetic background music loop (warm chord)
    bg_mp3 = tmp_path / "score.mp3"
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "sine=frequency=220:duration=3",
            "-b:a", "128k", str(bg_mp3),
        ],
        check=True,
    )

    film_yaml = tmp_path / "talk.yaml"
    film_yaml.write_text(
        """title: Audio Sync Test
card: false
set: cafe
audio:
  provider: system
  music:
    file: ./score.mp3
    volume: 0.16
    duck: 0.4
cast:
  mira: {from: mira, at: mark.A}
  leo: {from: leo, at: mark.B}
action:
  - {who: mira, do: say, text: "Hello Leo! Ready for coffee?", to: leo}
  - {who: leo, do: say, text: "Always ready.", to: mira, after: prev}
edits:
  cut: auto
"""
    )

    out_mp4 = tmp_path / "talk.mp4"
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "packages" / "pypi" / "aifilm" / "src")
    proc = subprocess.run(
        [sys.executable, "-m", "aifilm.cli", "render", str(film_yaml), "--out", str(out_mp4), "--overwrite"],
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert out_mp4.is_file()
    has_aac, dur = _has_audio_stream(out_mp4)
    assert has_aac, "Rendered MP4 is missing AAC audio stream"
    assert dur >= 3.0, f"Expected synced film duration >= 3s, got {dur}"
    max_db = _max_volume_db(out_mp4)
    assert max_db > -30.0, f"Audio stream appears silent (max_volume={max_db} dB)"

    # Verify --no-audio produces silent MP4
    silent_mp4 = tmp_path / "silent.mp4"
    proc2 = subprocess.run(
        [sys.executable, "-m", "aifilm.cli", "render", str(film_yaml), "--out", str(silent_mp4), "--no-audio", "--overwrite"],
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc2.returncode == 0, proc2.stderr + proc2.stdout
    has_aac_silent, _ = _has_audio_stream(silent_mp4)
    assert not has_aac_silent, "--no-audio should produce a silent MP4"


def test_real_file_provider_render(tmp_path):
    line_wav = tmp_path / "custom-line.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=523.25:duration=1.6", str(line_wav)],
        check=True,
    )
    film_yaml = tmp_path / "prerecorded.yaml"
    film_yaml.write_text(
        """title: Pre-recorded Audio
card: false
set: garden
audio: file
cast:
  mira: {from: mira, at: mark.A}
action:
  - {who: mira, do: say, text: "My own recorded voice!", audio: ./custom-line.wav}
cameras:
  cam: {preset: medium, who: mira}
edits:
  cut: [[0, cam]]
"""
    )
    out_mp4 = tmp_path / "prerecorded.mp4"
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "packages" / "pypi" / "aifilm" / "src")
    proc = subprocess.run(
        [sys.executable, "-m", "aifilm.cli", "render", str(film_yaml), "--out", str(out_mp4), "--overwrite"],
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    has_aac, dur = _has_audio_stream(out_mp4)
    assert has_aac and dur >= 1.8 and _max_volume_db(out_mp4) > -25.0


def test_audio_cli_providers_and_test_clip(tmp_path):
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT / "packages" / "pypi" / "aifilm" / "src")
    p1 = subprocess.run(
        [sys.executable, "-m", "aifilm.cli", "audio", "providers", "--json"],
        env=env,
        capture_output=True,
        text=True,
    )
    assert p1.returncode == 0, p1.stderr
    rows = json.loads(p1.stdout)
    names = {r["name"] for r in rows}
    assert {"auto", "system", "edge", "ollama", "lmstudio", "openai-compatible", "kokoro", "piper", "openai", "elevenlabs", "file"} <= names

    if shutil.which("say") or shutil.which("espeak-ng") or shutil.which("espeak"):
        clip = tmp_path / "sample.mp3"
        p2 = subprocess.run(
            [sys.executable, "-m", "aifilm.cli", "audio", "test", "--provider", "system", "--text", "Testing PraisonAI Film.", "--out", str(clip)],
            env=env,
            capture_output=True,
            text=True,
        )
        assert p2.returncode == 0, p2.stderr
        assert clip.is_file() and clip.stat().st_size > 2000
