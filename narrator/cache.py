"""Hash-based audio chunk caching system for interruption and resume support."""

from dataclasses import asdict
import hashlib
import json
import logging
import os
from pathlib import Path
import shutil
from typing import List, Optional, Tuple

from narrator.subtitles import SubtitleCue

logger = logging.getLogger(__name__)


def compute_chunk_hash(
    text: str,
    voice: str,
    rate: str = "+0%",
    pitch: str = "+0Hz",
    volume: str = "+0%",
    engine: str = "edge",
    fmt: str = "mp3",
) -> str:
    """Compute a deterministic SHA-256 hash key representing the synthesis parameters.

    Args:
        text: Chunk script text.
        voice: Voice identifier.
        rate: Speed/rate setting.
        pitch: Pitch setting.
        volume: Volume setting.
        engine: TTS engine name.
        fmt: Audio output format ('mp3' or 'wav').

    Returns:
        Hexadecimal hash string.
    """
    raw = f"{engine}:{voice}:{rate}:{pitch}:{volume}:{fmt}:{text.strip()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class ChunkCache:
    """Manages reading and writing cached synthesized chunks and their subtitle cues."""

    def __init__(self, cache_dir: str = ".cache_tts"):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def get_audio_path(self, key: str, fmt: str = "mp3") -> Path:
        """Return the filesystem path for a cached audio chunk."""
        return self.cache_dir / f"{key}.{fmt}"

    def get_meta_path(self, key: str) -> Path:
        """Return the filesystem path for a cached chunk's metadata JSON."""
        return self.cache_dir / f"{key}.json"

    def is_cached(self, key: str, fmt: str = "mp3") -> bool:
        """Check whether both audio and metadata exist and are non-empty for key."""
        audio_file = self.get_audio_path(key, fmt)
        meta_file = self.get_meta_path(key)
        return (
            audio_file.exists()
            and audio_file.stat().st_size > 0
            and meta_file.exists()
            and meta_file.stat().st_size > 0
        )

    def load(self, key: str, fmt: str = "mp3") -> Optional[Tuple[str, int, List[SubtitleCue]]]:
        """Load cached audio path, duration in ms, and subtitle cues.

        Args:
            key: Hash key.
            fmt: Audio format.

        Returns:
            Tuple of (audio_path, duration_ms, cues) or None if not found or corrupted.
        """
        if not self.is_cached(key, fmt):
            return None

        audio_file = self.get_audio_path(key, fmt)
        meta_file = self.get_meta_path(key)

        try:
            with open(meta_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            duration_ms = data.get("duration_ms", 0)
            raw_cues = data.get("cues", [])
            cues = [
                SubtitleCue(start_ms=c["start_ms"], end_ms=c["end_ms"], text=c["text"])
                for c in raw_cues
            ]
            return str(audio_file), duration_ms, cues
        except Exception as e:
            logger.warning(f"Failed to read cache file {meta_file}: {e}")
            return None

    def store(
        self,
        key: str,
        source_audio_path: str,
        duration_ms: int,
        cues: List[SubtitleCue],
        fmt: str = "mp3",
    ) -> str:
        """Store synthesized audio chunk and its metadata in cache.

        Args:
            key: Hash key.
            source_audio_path: Path to freshly generated audio file.
            duration_ms: Duration in milliseconds.
            cues: Subtitle cues generated for this chunk.
            fmt: Audio format.

        Returns:
            Persistent path to cached audio file.
        """
        dest_audio = self.get_audio_path(key, fmt)
        dest_meta = self.get_meta_path(key)

        # Copy audio if not already in target location
        if Path(source_audio_path).resolve() != dest_audio.resolve():
            shutil.copy2(source_audio_path, dest_audio)

        # Write metadata
        meta_dict = {
            "duration_ms": duration_ms,
            "cues": [{"start_ms": c.start_ms, "end_ms": c.end_ms, "text": c.text} for c in cues],
        }
        with open(dest_meta, "w", encoding="utf-8") as f:
            json.dump(meta_dict, f, ensure_ascii=False, indent=2)

        return str(dest_audio)

    def clear(self) -> int:
        """Clear all cached files.

        Returns:
            Count of deleted files.
        """
        count = 0
        if self.cache_dir.exists():
            for f in self.cache_dir.iterdir():
                if f.is_file():
                    try:
                        f.unlink()
                        count += 1
                    except Exception:
                        pass
        return count

