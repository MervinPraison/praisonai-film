"""Multi-provider audio synthesis, timeline synchronization, and FFmpeg muxing for PraisonAI Film."""
from . import cli
from .mix import audio_cache_dir, mux_audio, prepare_film_audio, probe_duration, resolve_config, validate_film_audio
from .providers import (
    AudioError,
    DEFAULT_MODELS,
    DEFAULT_ROSTERS,
    ELEVENLABS_VOICES,
    PROVIDERS,
    default_voice_for_actor,
    list_providers,
    pick_auto_provider,
    synthesize_line,
)

__all__ = [
    "AudioError",
    "DEFAULT_MODELS",
    "DEFAULT_ROSTERS",
    "ELEVENLABS_VOICES",
    "PROVIDERS",
    "audio_cache_dir",
    "cli",
    "default_voice_for_actor",
    "list_providers",
    "mux_audio",
    "pick_auto_provider",
    "prepare_film_audio",
    "probe_duration",
    "resolve_config",
    "synthesize_line",
    "validate_film_audio",
]
