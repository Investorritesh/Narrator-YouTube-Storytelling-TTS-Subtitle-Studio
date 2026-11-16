"""TTS engine factory and registry."""

from typing import Dict, Type
from narrator.config import NarratorConfig
from narrator.engines.base import TTSEngine
from narrator.engines.edge_engine import EdgeTTSEngine
from narrator.engines.parler_engine import ParlerTTSEngine
from narrator.engines.kokoro_engine import KokoroEngine

ENGINE_REGISTRY: Dict[str, Type[TTSEngine]] = {
    "edge": EdgeTTSEngine,
    "parler": ParlerTTSEngine,
    "kokoro": KokoroEngine,
}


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
    elif engine_name == "parler":
        return ParlerTTSEngine()
    elif engine_name == "kokoro":
        return KokoroEngine()
    else:
        raise ValueError(f"Unhandled engine '{engine_name}'")


__all__ = [
    "TTSEngine",
    "EdgeTTSEngine",
    "ParlerTTSEngine",
    "KokoroEngine",
    "get_engine",
    "ENGINE_REGISTRY",
]

