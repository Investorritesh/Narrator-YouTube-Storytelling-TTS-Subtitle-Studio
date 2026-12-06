"""Unit tests for TTS engine abstractions, registry, and voice switching."""

import pytest
from narrator.config import NarratorConfig
from narrator.engines import (
    EdgeTTSEngine,
    GTTSEngine,
    KokoroEngine,
    OfflineTTSEngine,
    ParlerTTSEngine,
    get_available_engines,
    get_engine,
    get_voices_for_engine,
)


def test_get_edge_engine() -> None:
    cfg = NarratorConfig(engine="edge", voice="hi-IN-MadhurNeural", rate="-5%")
    engine = get_engine(cfg)
    assert isinstance(engine, EdgeTTSEngine)
    assert engine.voice == "hi-IN-MadhurNeural"
    assert engine.rate == "-5%"


def test_get_kokoro_engine() -> None:
    cfg = NarratorConfig(engine="kokoro", voice="hf_alpha", rate="-10%")
    engine = get_engine(cfg)
    assert isinstance(engine, KokoroEngine)
    assert engine.voice == "hf_alpha"
    assert abs(engine.speed - 0.9) < 1e-6
    voices = engine.list_voices()
    assert any(v["ShortName"] == "hf_alpha" for v in voices)


def test_get_gtts_engine() -> None:
    cfg = NarratorConfig(engine="gtts", voice="gtts-en-IN", rate="+10%")
    engine = get_engine(cfg)
    assert isinstance(engine, GTTSEngine)
    assert engine.voice == "gtts-en-IN"
    voices = engine.list_voices()
    assert len(voices) >= 5


def test_get_offline_engine() -> None:
    cfg = NarratorConfig(engine="offline", voice="offline-default")
    engine = get_engine(cfg)
    assert isinstance(engine, OfflineTTSEngine)
    assert engine.name == "offline"


def test_parler_lazy_loading() -> None:
    # Verifies creating ParlerTTSEngine does not fail or crash if torch is not yet used
    cfg = NarratorConfig(engine="parler", voice="indic-parler-male")
    engine = get_engine(cfg)
    assert isinstance(engine, ParlerTTSEngine)
    assert engine._model is None  # Model is not loaded until synthesis is invoked
    assert "male" in engine.voice_description.lower()


def test_available_engines_and_voices() -> None:
    engines = get_available_engines()
    keys = {k for _, k in engines}
    assert {"edge", "kokoro", "gtts", "offline"}.issubset(keys)

    edge_voices = get_voices_for_engine("edge")
    # At least 8+ voices including newly added storytelling voices
    assert len(edge_voices) >= 8
    edge_ids = {v_id for _, v_id in edge_voices}
    assert "en-IN-NeerjaExpressiveNeural" in edge_ids
    assert "en-US-AndrewMultilingualNeural" in edge_ids
    assert "en-US-AvaMultilingualNeural" in edge_ids
    assert "en-GB-RyanNeural" in edge_ids


def test_invalid_engine() -> None:
    cfg = NarratorConfig(engine="unknown_engine")
    with pytest.raises(ValueError):
        get_engine(cfg)
