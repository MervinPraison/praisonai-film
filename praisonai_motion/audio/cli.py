"""CLI subcommands for discovering and testing PraisonAI Film audio providers."""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from .mix import probe_duration
from .providers import AudioError, PROVIDERS, default_voice_for_actor, list_providers, pick_auto_provider, synthesize_line


def add_parser(sub) -> None:
    p = sub.add_parser("audio", help="list available voice providers or synthesize a quick test clip")
    asub = p.add_subparsers(dest="audio_cmd", required=True)
    pl = asub.add_parser("providers", help="show every TTS provider and which ones are ready right now")
    pl.add_argument("--json", action="store_true")

    pt = asub.add_parser("test", help="generate a short test voice clip to verify a provider")
    pt.add_argument("--provider", default="auto", choices=PROVIDERS)
    pt.add_argument("--voice", help="voice name or ID (optional; defaults to provider's first voice)")
    pt.add_argument("--model", help="model name (e.g. phonon, gpt-4o-mini-tts, eleven_multilingual_v2)")
    pt.add_argument("--base-url", help="custom OpenAI-compatible base URL (e.g. http://localhost:11434/v1)")
    pt.add_argument("--speed", type=float, default=1.0)
    pt.add_argument("--text", default="Hello from PraisonAI Film! Every line stays in sync.")
    pt.add_argument("--out", type=Path, default=Path("voice-test.mp3"))


def cmd(args) -> int:
    if args.audio_cmd == "providers":
        rows = list_providers()
        if args.json:
            print(json.dumps(rows, indent=2))
            return 0
        print(f"{'PROVIDER':<19} {'STATUS':<10} {'LOCAL':<7} {'COST':<10} DETAILS")
        print("-" * 92)
        for r in rows:
            status = "READY" if r["ready"] else "setup"
            loc = "local" if r["local"] else "cloud"
            print(f"{r['name']:<19} {status:<10} {loc:<7} {r['cost']:<10} {r['detail']}")
        print("\nTip: Add `audio: true` to film.yaml (uses `auto`), or run `aifilm render film.yaml --out movie.mp4 --audio`.")
        return 0

    if args.audio_cmd == "test":
        cfg = {"speed": args.speed}
        if args.model:
            cfg["model"] = args.model
        if args.base_url:
            cfg["base_url"] = args.base_url
        prov = pick_auto_provider(cfg) if args.provider == "auto" else args.provider
        voice = args.voice or default_voice_for_actor(prov, 0)
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="aifilm-test-") as td:
            wav = Path(td) / "test.wav"
            synthesize_line(prov, args.text, voice, wav, cfg)
            dur = probe_duration(wav)
            if out.suffix.lower() == ".wav":
                shutil.copyfile(wav, out)
            else:
                ffmpeg = shutil.which("ffmpeg")
                if not ffmpeg:
                    raise AudioError("FFmpeg is required to encode .mp3 test clips (or pass --out test.wav).")
                proc = subprocess.run(
                    [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(wav), "-b:a", "192k", str(out)],
                    capture_output=True,
                    text=True,
                )
                if proc.returncode != 0:
                    raise AudioError(f"FFmpeg encode failed: {proc.stderr.strip()}")
        print(f"wrote {out} ({dur:.2f} s; provider={prov}, voice={voice})")
        return 0

    raise AudioError(f"Unknown audio subcommand: {args.audio_cmd}")
