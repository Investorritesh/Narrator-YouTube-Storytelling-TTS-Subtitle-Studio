"""TTS engine factory, registry, and dynamic voice/capability helpers."""

import importlib.util
from typing import Dict, List, Tuple, Type

from narrator.config import NarratorConfig
from narrator.engines.base import TTSEngine
from narrator.engines.edge_engine import EdgeTTSEngine, RECOMMENDED_VOICES as EDGE_VOICES
from narrator.engines.gtts_engine import GTTSEngine
from narrator.engines.kokoro_engine import KokoroEngine, KOKORO_VOICES
from narrator.engines.offline_engine import OfflineTTSEngine
from narrator.engines.parler_engine import ParlerTTSEngine

ENGINE_REGISTRY: Dict[str, Type[TTSEngine]] = {
    "edge": EdgeTTSEngine,
    "kokoro": KokoroEngine,
    "gtts": GTTSEngine,
    "offline": OfflineTTSEngine,
    "parler": ParlerTTSEngine,
}


def is_parler_ready() -> bool:
    """Return True if PyTorch and Transformers/parler_tts are available locally."""
    return (
        importlib.util.find_spec("torch") is not None
        and importlib.util.find_spec("transformers") is not None
    )


def get_available_engines(include_uninstalled: bool = False) -> List[Tuple[str, str]]:
    """Return list of (label, engine_key) pairs ready for the Gradio UI / CLI."""
    engines: List[Tuple[str, str]] = [
        ("Edge Neural TTS (Free Microsoft Neural · Hindi/English/Hinglish)", "edge"),
        ("Kokoro-82M Neural (Local ONNX · Hindi & English)", "kokoro"),
        ("Google Speech TTS (gTTS · Fast Online Hindi/English)", "gtts"),
        ("Offline System TTS (100% Local OS Voices · Zero Internet)", "offline"),
    ]
    if include_uninstalled or is_parler_ready():
        engines.append(("Indic-Parler-TTS (Hugging Face GPU Model)", "parler"))
    return engines


def get_voices_for_engine(engine_name: str) -> List[Tuple[str, str]]:
    """Return (display_label, voice_id) choices for a given engine."""
    key = (engine_name or "edge").lower().strip()

    if key == "edge":
        return [(f"{vid} · {desc}", vid) for vid, desc in EDGE_VOICES.items()]
    if key == "kokoro":
        return [(f"{vid} · {desc}", vid) for vid, desc in KOKORO_VOICES.items()]
    if key == "gtts":
        raw = GTTSEngine().list_voices()
        return [(f"{v['FriendlyName']}", v["ShortName"]) for v in raw]
    if key == "offline":
        raw = OfflineTTSEngine().list_voices()
        return [(f"{v.get('DisplayName', v['ShortName'])} ({v.get('Locale', 'OS')})", v["ShortName"]) for v in raw]
    if key == "parler":
        raw = ParlerTTSEngine().list_voices()
        return [(v["FriendlyName"], v["ShortName"]) for v in raw]

    return [(f"{vid} · {desc}", vid) for vid, desc in EDGE_VOICES.items()]


def get_engine(config: NarratorConfig) -> TTSEngine:
    """Create and configure a TTSEngine instance from configuration.

    Args:
        config: NarratorConfig with engine selection and parameters.

    Returns:
        Configured TTSEngine subclass instance.

    Raises:
        ValueError: If specified engine name is unknown.
    """
    engine_name = config.engine.lower().strip()
    if engine_name not in ENGINE_REGISTRY:
        raise ValueError(
            f"Unknown engine '{config.engine}'. Available engines: {list(ENGINE_REGISTRY.keys())}"
        )

    if engine_name == "edge":
        return EdgeTTSEngine(
            voice=config.voice,
            rate=config.rate,
            pitch=config.pitch,
            volume=config.volume,
            concurrency=config.concurrency,
            retry_attempts=config.retry_attempts,
            retry_delay_seconds=config.retry_delay_seconds,
        )
    if engine_name == "kokoro":
        return KokoroEngine(voice=config.voice, rate=config.rate)
    if engine_name == "gtts":
        return GTTSEngine(voice=config.voice, rate=config.rate, volume=config.volume)
    if engine_name == "offline":
        return OfflineTTSEngine(voice=config.voice, rate=config.rate, volume=config.volume)
    if engine_name == "parler":
        return ParlerTTSEngine(voice=config.voice)

    raise ValueError(f"Unhandled engine '{engine_name}'")


__all__ = [
    "TTSEngine",
    "EdgeTTSEngine",
    "KokoroEngine",
    "GTTSEngine",
    "OfflineTTSEngine",
    "ParlerTTSEngine",
    "get_engine",
    "get_available_engines",
    "get_voices_for_engine",
    "is_parler_ready",
    "ENGINE_REGISTRY",
]
