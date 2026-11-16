"""Audio merging, pause insertion, and loudness normalization module."""

import logging
import os
from pathlib import Path
import shutil
import subprocess
from typing import List, Optional, Tuple

_FFMPEG_PATH: Optional[str] = None


def find_ffmpeg() -> str:
    """Find a valid FFmpeg executable path.

    Checks:
    1. System PATH
    2. imageio-ffmpeg bundled binary
    3. Standard Windows/Linux locations

    Returns:
        Absolute path to ffmpeg binary.

    Raises:
        RuntimeError: If FFmpeg cannot be located anywhere.
    """
    global _FFMPEG_PATH
    if _FFMPEG_PATH and os.path.exists(_FFMPEG_PATH):
        return _FFMPEG_PATH

    # 1. System PATH
    system_path = shutil.which("ffmpeg")
    if system_path:
        _FFMPEG_PATH = system_path
        return _FFMPEG_PATH

    # 2. imageio-ffmpeg package
    try:
        import imageio_ffmpeg
        bundled = imageio_ffmpeg.get_ffmpeg_exe()
        if bundled and os.path.exists(bundled):
            _FFMPEG_PATH = bundled
            return _FFMPEG_PATH
    except ImportError:
        pass

    # 3. Common environment or local paths
    for cand in ["C:\\ffmpeg\\bin\\ffmpeg.exe", "/usr/bin/ffmpeg", "/usr/local/bin/ffmpeg"]:
        if os.path.exists(cand):
            _FFMPEG_PATH = cand
            return _FFMPEG_PATH

    raise RuntimeError(
        "FFmpeg binary not found!\n"
        "Please install FFmpeg:\n"
        "  - Windows: winget install Gyan.FFmpeg or choco install ffmpeg\n"
        "  - Mac: brew install ffmpeg\n"
        "  - Linux: sudo apt update && sudo apt install -y ffmpeg\n"
        "Alternatively, run: pip install imageio-ffmpeg"
    )


# Automatically inject FFmpeg into PATH before importing pydub
try:
    _found = find_ffmpeg()
    _dir = os.path.dirname(_found)
    if _dir not in os.environ.get("PATH", ""):
        os.environ["PATH"] = _dir + os.pathsep + os.environ.get("PATH", "")
except Exception:
    pass

import pydub
from pydub import AudioSegment
import pydub.audio_segment
import pydub.effects
import pydub.utils

if _FFMPEG_PATH:
    AudioSegment.converter = _FFMPEG_PATH
    AudioSegment.ffmpeg = _FFMPEG_PATH

# Gracefully handle environments where ffmpeg is present but ffprobe is not installed
_orig_mediainfo_json = pydub.utils.mediainfo_json


def _safe_mediainfo_json(*args, **kwargs):
    try:
        if shutil.which("ffprobe"):
            return _orig_mediainfo_json(*args, **kwargs)
        return None
    except Exception:
        return None


pydub.utils.mediainfo_json = _safe_mediainfo_json
pydub.audio_segment.mediainfo_json = _safe_mediainfo_json
pydub.utils.mediainfo = _safe_mediainfo_json
pydub.audio_segment.mediainfo = _safe_mediainfo_json

logger = logging.getLogger(__name__)



def setup_pydub() -> str:
    """Configure pydub to use the discovered FFmpeg binary."""
    ffmpeg_exe = find_ffmpeg()
    ffmpeg_dir = os.path.dirname(ffmpeg_exe)

    if ffmpeg_dir not in os.environ.get("PATH", ""):
        os.environ["PATH"] = ffmpeg_dir + os.pathsep + os.environ.get("PATH", "")

    AudioSegment.converter = ffmpeg_exe
    AudioSegment.ffmpeg = ffmpeg_exe
    return ffmpeg_exe


def create_silence(duration_ms: int, frame_rate: int = 24000, channels: int = 1) -> AudioSegment:
    """Generate a silent AudioSegment of specified duration.

    Args:
        duration_ms: Silence duration in milliseconds.
        frame_rate: Sampling rate in Hz (default 24000).
        channels: Channel count (1 = mono, 2 = stereo).

    Returns:
        Silent AudioSegment.
    """
    setup_pydub()
    if duration_ms <= 0:
        return AudioSegment.empty()
    return AudioSegment.silent(duration=duration_ms, frame_rate=frame_rate)


def load_audio_segment(file_path: str) -> AudioSegment:
    """Load an audio file into an AudioSegment.

    Args:
        file_path: Path to MP3 or WAV file.

    Returns:
        Loaded AudioSegment.
    """
    setup_pydub()
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Audio file not found: {file_path}")
    fmt = path.suffix.lstrip(".").lower() or "mp3"
    return AudioSegment.from_file(str(path), format=fmt)


def normalize_loudness(audio: AudioSegment, target_lufs: float = -16.0) -> AudioSegment:
    """Normalize audio loudness to target LUFS / dBFS standard for YouTube narration.

    Adjusts gain towards target LUFS while applying peak limiting to prevent clipping.

    Args:
        audio: Input AudioSegment.
        target_lufs: Target loudness level in LUFS / dBFS (default -16.0).

    Returns:
        Normalized AudioSegment.
    """
    if len(audio) == 0:
        return audio

    # Initial peak normalization with 1dB headroom
    peak_normalized = pydub.effects.normalize(audio, headroom=1.0)

    # Calculate gain difference towards target LUFS
    # Note: For speech narration, RMS dBFS approximates integrated LUFS closely
    current_db = peak_normalized.dBFS
    if current_db == float("-inf"):
        return audio

    gain_needed = target_lufs - current_db

    # Ensure gain doesn't cause clipping over -0.5 dBFS peak
    max_safe_gain = -peak_normalized.max_dBFS - 0.5
    applied_gain = min(gain_needed, max_safe_gain)

    return peak_normalized.apply_gain(applied_gain)


def apply_ffmpeg_loudnorm(input_path: str, output_path: str, target_i: float = -16.0) -> bool:
    """Apply broadcast-standard EBU R128 loudnorm filter via FFmpeg if available.

    Args:
        input_path: Path to source audio file.
        output_path: Path for normalized output.
        target_i: Target integrated loudness (LUFS).

    Returns:
        True if successful, False if fallback should be used.
    """
    try:
        ffmpeg_exe = find_ffmpeg()
        cmd = [
            ffmpeg_exe,
            "-y",
            "-i",
            input_path,
            "-af",
            f"loudnorm=I={target_i}:TP=-1.5:LRA=11",
            output_path,
        ]
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
        return os.path.exists(output_path) and os.path.getsize(output_path) > 0
    except Exception as e:
        logger.warning(f"FFmpeg loudnorm failed, using internal normalizer: {e}")
        return False


def merge_chunks(
    chunk_paths: List[str],
    is_paragraph_end_flags: List[bool],
    sentence_pause_ms: int = 300,
    paragraph_pause_ms: int = 600,
    target_lufs: float = -16.0,
    output_path: str = "output.mp3",
    output_format: str = "mp3",
    bitrate: str = "192k",
) -> Tuple[str, List[int]]:
    """Merge a sequence of audio chunks, inserting appropriate pauses between them.

    Args:
        chunk_paths: List of file paths to individual synthesized chunk audios.
        is_paragraph_end_flags: Boolean for each chunk indicating if it ends a paragraph.
        sentence_pause_ms: Pause inserted between chunks in the same paragraph.
        paragraph_pause_ms: Pause inserted at the end of a paragraph.
        target_lufs: Target loudness normalization (default -16.0 LUFS).
        output_path: Final output file path.
        output_format: Output format ('mp3' or 'wav').
        bitrate: Output MP3 bitrate (e.g. '192k').

    Returns:
        Tuple of (output_path, chunk_start_times_ms).
        chunk_start_times_ms maps each chunk index to its start offset in the merged audio.
    """
    setup_pydub()

    if not chunk_paths:
        raise ValueError("No audio chunks provided for merging.")

    combined = AudioSegment.empty()
    chunk_offsets: List[int] = []

    for i, (path, is_end) in enumerate(zip(chunk_paths, is_paragraph_end_flags)):
        seg = load_audio_segment(path)
        current_offset = len(combined)
        chunk_offsets.append(current_offset)

        combined += seg

        # Insert pause after chunk (except after the very last chunk)
        if i < len(chunk_paths) - 1:
            pause_len = paragraph_pause_ms if is_end else sentence_pause_ms
            if pause_len > 0:
                combined += create_silence(pause_len, frame_rate=seg.frame_rate)

    # Normalize loudness
    normalized = normalize_loudness(combined, target_lufs=target_lufs)

    # Save to final output
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    export_kwargs = {"format": output_format}
    if output_format.lower() == "mp3":
        export_kwargs["bitrate"] = bitrate

    normalized.export(str(out), **export_kwargs)
    logger.info(f"Merged {len(chunk_paths)} chunks -> {output_path} (Duration: {len(normalized)}ms)")

    return str(out), chunk_offsets
