"""Unit tests for chunk cache."""

import pytest
from pathlib import Path
from narrator.cache import ChunkCache, compute_chunk_hash
from narrator.subtitles import SubtitleCue


def test_compute_chunk_hash() -> None:
    h1 = compute_chunk_hash("यह एक वाक्य है।", "hi-IN-MadhurNeural", "-5%", "+0Hz")
    h2 = compute_chunk_hash("यह एक वाक्य है।", "hi-IN-MadhurNeural", "-5%", "+0Hz")
    h3 = compute_chunk_hash("यह एक वाक्य है।", "hi-IN-SwaraNeural", "-5%", "+0Hz")
    assert h1 == h2
    assert h1 != h3


def test_chunk_cache_store_and_load(tmp_path: Path) -> None:
    cache = ChunkCache(str(tmp_path / "cache"))
    dummy_audio = tmp_path / "test.mp3"
    dummy_audio.write_bytes(b"dummy mp3 data")

    key = "test_key_123"
    cues = [SubtitleCue(start_ms=0, end_ms=1000, text="टेस्ट")]

    saved_path = cache.store(key, str(dummy_audio), 1000, cues, fmt="mp3")
    assert cache.is_cached(key, fmt="mp3")

    loaded = cache.load(key, fmt="mp3")
    assert loaded is not None
    audio_path, dur, loaded_cues = loaded
    assert dur == 1000
    assert len(loaded_cues) == 1
    assert loaded_cues[0].text == "टेस्ट"

    # Test clearing
    deleted = cache.clear()
    assert deleted >= 2
    assert not cache.is_cached(key, fmt="mp3")

