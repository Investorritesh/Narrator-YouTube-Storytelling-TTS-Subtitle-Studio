"""Subtitle generation and SRT formatting module.

Provides precise timestamp formatting and alignment compatible with CapCut,
VLC, Premiere Pro, and YouTube caption standards.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional


@dataclass
class SubtitleCue:
    """Represents a single subtitle cue with millisecond timestamps."""

    start_ms: int
    end_ms: int
    text: str

    def shift(self, offset_ms: int) -> "SubtitleCue":
        """Return a new SubtitleCue shifted by offset_ms."""
        return SubtitleCue(
            start_ms=max(0, self.start_ms + offset_ms),
            end_ms=max(0, self.end_ms + offset_ms),
            text=self.text,
        )

    def to_srt_block(self, index: int) -> str:
        """Render cue as an SRT subtitle block with 1-based index."""
        start_str = format_srt_timestamp(self.start_ms)
        end_str = format_srt_timestamp(self.end_ms)
        return f"{index}\n{start_str} --> {end_str}\n{self.text.strip()}\n"


def format_srt_timestamp(milliseconds: int) -> str:
    """Format milliseconds into standard SubRip timestamp (HH:MM:SS,mmm).

    Args:
        milliseconds: Time offset in milliseconds.

    Returns:
        Formatted string, e.g. '00:01:23,456'.
    """
    total_ms = max(0, int(milliseconds))
    hours = total_ms // 3600000
    remainder = total_ms % 3600000
    minutes = remainder // 60000
    remainder = remainder % 60000
    seconds = remainder // 1000
    ms = remainder % 1000
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{ms:03d}"


def estimate_sentence_cues(
    sentences: List[str],
    total_duration_ms: int,
    base_offset_ms: int = 0,
) -> List[SubtitleCue]:
    """Estimate subtitle timestamps proportionally based on sentence character lengths.

    Used when TTS engine does not provide exact native boundary timestamps.

    Args:
        sentences: List of sentences in the chunk.
        total_duration_ms: Total audio duration of the chunk in milliseconds.
        base_offset_ms: Starting offset in the global narration timeline.

    Returns:
        List of SubtitleCue objects spanning the chunk duration.
    """
    if not sentences or total_duration_ms <= 0:
        return []

    total_chars = sum(len(s.strip()) for s in sentences)
    if total_chars == 0:
        return []

    cues: List[SubtitleCue] = []
    current_time = base_offset_ms

    for idx, sentence in enumerate(sentences):
        clean_s = sentence.strip()
        if not clean_s:
            continue
        # Allocate time proportionally to character length
        char_ratio = len(clean_s) / total_chars
        duration = int(total_duration_ms * char_ratio)

        # Ensure last sentence reaches exactly the end of the duration
        if idx == len(sentences) - 1:
            end_time = base_offset_ms + total_duration_ms
        else:
            end_time = current_time + duration

        cues.append(
            SubtitleCue(
                start_ms=current_time,
                end_ms=max(current_time + 100, end_time),
                text=clean_s,
            )
        )
        current_time = end_time

    return cues


def generate_srt_content(cues: List[SubtitleCue]) -> str:
    """Generate complete SRT file content from a list of subtitle cues.

    Ensures chronological ordering, non-empty text, and continuous 1-based indexing.

    Args:
        cues: List of SubtitleCue instances.

    Returns:
        Full SRT format string.
    """
    if not cues:
        return ""

    # Filter empty cues and sort chronologically
    valid_cues = [
        SubtitleCue(start_ms=c.start_ms, end_ms=c.end_ms, text=c.text.strip())
        for c in cues
        if c.text and c.text.strip()
    ]
    if not valid_cues:
        return ""

    valid_cues.sort(key=lambda c: (c.start_ms, c.end_ms))

    # Clamp overlapping cue end timestamps so video editors never reject or flicker captions
    for i in range(len(valid_cues) - 1):
        curr = valid_cues[i]
        nxt = valid_cues[i + 1]
        if curr.end_ms > nxt.start_ms:
            if nxt.start_ms > curr.start_ms:
                curr.end_ms = nxt.start_ms
            else:
                nxt.start_ms = curr.end_ms
                nxt.end_ms = max(nxt.start_ms + 100, nxt.end_ms)

    blocks: List[str] = [
        cue.to_srt_block(idx) for idx, cue in enumerate(valid_cues, start=1)
    ]

    return "\n".join(blocks).strip() + "\n"


def save_srt_file(cues: List[SubtitleCue], out_path: str) -> None:
    """Save subtitle cues to an .srt file.

    Args:
        cues: List of SubtitleCue instances.
        out_path: Output file path.
    """
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    content = generate_srt_content(cues)
    path.write_text(content, encoding="utf-8")

