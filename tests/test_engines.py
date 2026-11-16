"""Unit tests for TTS engine abstractions and factory."""

import pytest
from narrator.config import NarratorConfig
from narrator.engines import EdgeTTSEngine, KokoroEngine, ParlerTTSEngine, get_engine


def test_get_edge_engine() -> None:
    cfg = NarratorConfig(engine="edge", voice="hi-IN-MadhurNeural", rate="-5%")
    engine = get_engine(cfg)
    assert isinstance(engine, EdgeTTSEngine)
    assert engine.voice == "hi-IN-MadhurNeural"
    assert engine.rate == "-5%"


def test_get_kokoro_engine_stub() -> None:
    cfg = NarratorConfig(engine="kokoro")
    engine = get_engine(cfg)
    assert isinstance(engine, KokoroEngine)
    with pytest.raises(NotImplementedError) as exc_info:
        engine.synthesize("Hello", "out.mp3")
    assert "KokoroEngine is a planned future engine stub" in str(exc_info.value)


def test_parler_lazy_loading() -> None:
    # Verifies creating ParlerTTSEngine does not fail or crash if torch is not yet used
    cfg = NarratorConfig(engine="parler")
    engine = get_engine(cfg)
    assert isinstance(engine, ParlerTTSEngine)
    assert engine._model is None  # Model is not loaded until synthesis is invoked


def test_invalid_engine() -> None:
    cfg = NarratorConfig(engine="unknown_engine")
    with pytest.raises(ValueError):
        get_engine(cfg)

