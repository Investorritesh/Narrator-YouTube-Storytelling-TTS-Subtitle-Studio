"""Unit tests for the audio processing module."""

import pytest
from pathlib import Path
from pydub import AudioSegment
from narrator.audio import (
    find_ffmpeg,
    create_silence,
    merge_chunks,
    normalize_loudness,
    setup_pydub,
)


def test_find_ffmpeg() -> None:
    ffmpeg = find_ffmpeg()
    assert ffmpeg is not None
    assert Path(ffmpeg).exists()


def test_setup_pydub() -> None:
    exe = setup_pydub()
    assert AudioSegment.converter == exe


def test_create_silence() -> None:
    silence = create_silence(400)
    assert len(silence) == 400


def test_merge_chunks_with_pauses(tmp_path: Path) -> None:
    setup_pydub()
    # Create two dummy audio segments (500ms tone or sound)
    chunk1_path = str(tmp_path / "chunk1.wav")
    chunk2_path = str(tmp_path / "chunk2.wav")

    seg1 = create_silence(500)
    seg1.export(chunk1_path, format="wav")

    seg2 = create_silence(500)
    seg2.export(chunk2_path, format="wav")

    out_path = str(tmp_path / "merged.mp3")
    final_path, offsets = merge_chunks(
        chunk_paths=[chunk1_path, chunk2_path],
        is_paragraph_end_flags=[False, True],
        sentence_pause_ms=300,
        paragraph_pause_ms=600,
        output_path=out_path,
        output_format="mp3",
    )

    assert Path(final_path).exists()
    assert len(offsets) == 2
    # chunk 0 starts at 0ms
    assert offsets[0] == 0
    # chunk 1 starts after chunk 0 (500ms) + sentence pause (300ms) = 800ms
    assert offsets[1] == 800


def test_normalize_loudness() -> None:
    seg = create_silence(300)
    norm = normalize_loudness(seg, target_lufs=-16.0)
    assert len(norm) == len(seg)

