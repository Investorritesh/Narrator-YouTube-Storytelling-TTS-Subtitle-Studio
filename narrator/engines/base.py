"""Abstract base class for TTS engines."""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple

from narrator.subtitles import SubtitleCue, estimate_sentence_cues


class TTSEngine(ABC):
    """Abstract base class for text-to-speech synthesis engines."""

    def __init__(self, name: str):
        self.name = name

    @abstractmethod
    def synthesize(self, text: str, out_path: str) -> None:
        """Synthesize text into an audio file at out_path.

        Args:
            text: Text to speak.
            out_path: Destination file path (.mp3 or .wav).
        """
        pass

    def synthesize_chunk(
        self,
        text: str,
        out_path: str,
        sentences: Optional[List[str]] = None,
    ) -> Tuple[str, int, List[SubtitleCue]]:
        """Synthesize a text chunk, returning audio path, duration in ms, and subtitle cues.

        Default implementation calls `synthesize()` and estimates subtitle timing
        proportional to sentence lengths. Subclasses may override to extract native
        word or sentence boundary events from the engine.

        Args:
            text: Chunk text.
            out_path: Output audio file path.
            sentences: Optional individual sentences within the chunk for cue estimation.

        Returns:
            Tuple of (audio_path, duration_ms, subtitle_cues).
        """
        # Call the required synthesize method
        self.synthesize(text, out_path)

        # Get audio duration using audio module
        from narrator.audio import load_audio_segment

        seg = load_audio_segment(out_path)
        duration_ms = len(seg)

        # Estimate sentence-level cues
        s_list = sentences if sentences else [text]
        cues = estimate_sentence_cues(s_list, total_duration_ms=duration_ms, base_offset_ms=0)
        return out_path, duration_ms, cues

    def list_voices(self) -> List[Dict[str, Any]]:
        """List available voices for this engine."""
        return []

    def preview(self, text: str, out_path: str) -> str:
        """Generate a short audio preview for testing voice and settings."""
        self.synthesize(text, out_path)
        return out_path

