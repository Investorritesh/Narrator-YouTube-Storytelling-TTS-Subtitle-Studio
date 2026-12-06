"""Unit tests for subtitles module."""

import pytest
from narrator.subtitles import (
    SubtitleCue,
    estimate_sentence_cues,
    format_srt_timestamp,
    generate_srt_content,
    save_srt_file,
)


def test_format_srt_timestamp() -> None:
    assert format_srt_timestamp(0) == "00:00:00,000"
    assert format_srt_timestamp(1500) == "00:00:01,500"
    assert format_srt_timestamp(65432) == "00:01:05,432"
    assert format_srt_timestamp(3661005) == "01:01:01,005"


def test_cue_shift() -> None:
    cue = SubtitleCue(start_ms=1000, end_ms=3000, text="हवेली")
    shifted = cue.shift(500)
    assert shifted.start_ms == 1500
    assert shifted.end_ms == 3500
    assert shifted.text == "हवेली"


def test_estimate_sentence_cues() -> None:
    sentences = ["पहला वाक्य।", "दूसरा लंबा वाक्य यहाँ है।"]
    cues = estimate_sentence_cues(sentences, total_duration_ms=4000, base_offset_ms=1000)
    assert len(cues) == 2
    assert cues[0].start_ms == 1000
    assert cues[1].end_ms == 5000
    assert cues[0].text == "पहला वाक्य।"
    assert cues[1].text == "दूसरा लंबा वाक्य यहाँ है।"


def test_generate_srt_content() -> None:
    cues = [
        SubtitleCue(start_ms=500, end_ms=2500, text="रात बहुत अंधेरी थी।"),
        SubtitleCue(start_ms=2800, end_ms=5000, text="हवा सनसनाने लगी।"),
    ]
    srt = generate_srt_content(cues)
    expected_part = "1\n00:00:00,500 --> 00:00:02,500\nरात बहुत अंधेरी थी.\n"
    assert "1\n00:00:00,500 --> 00:00:02,500\nरात बहुत अंधेरी थी।" in srt
    assert "2\n00:00:02,800 --> 00:00:05,000\nहवा सनसनाने लगी।" in srt


def test_generate_srt_clamps_overlap() -> None:
    cues = [
        SubtitleCue(start_ms=1000, end_ms=3050, text="पहला वाक्य।"),
        SubtitleCue(start_ms=3000, end_ms=5000, text="दूसरा वाक्य।"),
    ]
    srt = generate_srt_content(cues)
    assert "00:00:01,000 --> 00:00:03,000" in srt
    assert "00:00:03,000 --> 00:00:05,000" in srt


def test_save_srt_file(tmp_path) -> None:
    cues = [SubtitleCue(start_ms=0, end_ms=1000, text="नमस्ते दुनिया")]
    out_file = tmp_path / "test.srt"
    save_srt_file(cues, str(out_file))
    assert out_file.exists()
    content = out_file.read_text(encoding="utf-8")
    assert "नमस्ते दुनिया" in content

