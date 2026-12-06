"""Google TTS (gTTS) Engine — Free, lightweight online speech synthesis."""

import logging
import os
from pathlib import Path
import re
import subprocess
import tempfile
from typing import Any, Dict, List, Tuple

from gtts import gTTS

from narrator.audio import find_ffmpeg, setup_pydub
from narrator.engines.base import TTSEngine

logger = logging.getLogger(__name__)

# Curated gTTS voice profiles mapped to (lang, tld, label)
GTTS_VOICES: Dict[str, Tuple[str, str, str]] = {
    "gtts-hi-IN": ("hi", "co.in", "Google Hindi (India) - Standard"),
    "gtts-en-IN": ("en", "co.in", "Google English (India) - Indian Accent"),
    "gtts-en-US": ("en", "com", "Google English (US) - American Accent"),
    "gtts-en-GB": ("en", "co.uk", "Google English (UK) - British Accent"),
    "gtts-en-AU": ("en", "com.au", "Google English (Australia) - Australian Accent"),
}


def _parse_rate_to_tempo(rate: str) -> float:
    """Convert percentage rate string (e.g. '-10%', '+15%') into tempo multiplier."""
    try:
        val = float(rate.strip().rstrip("%"))
        # Clamp within safe FFmpeg atempo bounds (0.5 to 2.0)
        return max(0.5, min(2.0, 1.0 + (val / 100.0)))
    except Exception:
        return 1.0


def _contains_devanagari(text: str) -> bool:
    """Return True if text contains Hindi Devanagari characters."""
    return bool(re.search(r"[\u0900-\u097F]", text))


class GTTSEngine(TTSEngine):
    """Engine powered by Google Translate's free TTS service (gTTS)."""

    def __init__(
        self,
        voice: str = "gtts-hi-IN",
        rate: str = "+0%",
        volume: str = "+0%",
    ):
        super().__init__(name="gtts")
        self.voice = voice if voice in GTTS_VOICES else "gtts-hi-IN"
        self.rate = rate
        self.volume = volume

    def _resolve_lang_tld(self, text: str) -> Tuple[str, str]:
        """Resolve language and top-level domain for gTTS based on voice and text."""
        lang, tld, _ = GTTS_VOICES.get(self.voice, ("hi", "co.in", ""))
        # If text has Devanagari script and user selected an English gTTS voice,
        # keep Hindi pronunciation support so it doesn't skip Devanagari words.
        if _contains_devanagari(text) and lang != "hi":
            logger.info("Devanagari text detected; switching gTTS language to 'hi' for clear pronunciation.")
            return "hi", "co.in"
        return lang, tld

    def synthesize(self, text: str, out_path: str) -> None:
        """Synthesize text using gTTS and apply optional speed adjustment."""
        if not text or not text.strip():
            raise ValueError("Cannot synthesize empty text.")

        out = Path(out_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        fmt = out.suffix.lstrip(".").lower() or "mp3"

        lang, tld = self._resolve_lang_tld(text)
        tempo = _parse_rate_to_tempo(self.rate)

        try:
            tts = gTTS(text=text, lang=lang, tld=tld, slow=False)
        except Exception as e:
            raise ConnectionError(f"Failed to initialize gTTS synthesis: {e}") from e

        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
            tmp_mp3 = tmp.name

        try:
            tts.save(tmp_mp3)

            # Apply speed adjustment or format conversion via FFmpeg if needed
            if abs(tempo - 1.0) > 0.02 or fmt != "mp3":
                ffmpeg_exe = find_ffmpeg()
                cmd = [ffmpeg_exe, "-y", "-i", tmp_mp3]
                if abs(tempo - 1.0) > 0.02:
                    cmd.extend(["-filter:a", f"atempo={tempo:.3f}"])
                if fmt == "mp3":
                    cmd.extend(["-b:a", "192k"])
                cmd.append(str(out))
                subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
            else:
                setup_pydub()
                Path(tmp_mp3).replace(out)
        except Exception as e:
            err_str = str(e).lower()
            if "connection" in err_str or "failed to connect" in err_str or "name resolution" in err_str:
                raise ConnectionError(f"Network error during gTTS synthesis: {e}") from e
            raise RuntimeError(f"gTTS synthesis failed: {e}") from e
        finally:
            if os.path.exists(tmp_mp3):
                try:
                    os.remove(tmp_mp3)
                except OSError:
                    pass

    def list_voices(self) -> List[Dict[str, Any]]:
        """List curated gTTS voices."""
        return [
            {
                "ShortName": short_name,
                "FriendlyName": label,
                "Locale": f"{lang}-{tld}",
            }
            for short_name, (lang, tld, label) in GTTS_VOICES.items()
        ]
