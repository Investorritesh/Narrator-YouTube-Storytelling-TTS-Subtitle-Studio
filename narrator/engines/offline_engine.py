"""Offline System TTS Engine via pyttsx3 (Windows SAPI5 / macOS NSSpeech / Linux eSpeak)."""

import logging
import os
from pathlib import Path
import tempfile
from typing import Any, Dict, List, Optional

from narrator.audio import load_audio_segment, setup_pydub
from narrator.engines.base import TTSEngine

logger = logging.getLogger(__name__)


def _parse_rate_multiplier(rate: str) -> float:
    """Convert percentage rate string (e.g. '-10%', '+20%') into speed factor."""
    try:
        val = float(rate.strip().rstrip("%"))
        return max(0.5, min(2.0, 1.0 + (val / 100.0)))
    except Exception:
        return 1.0


def _configure_comtypes_cache() -> None:
    """Ensure comtypes writes generated wrappers to a writable temp/cache directory on Windows."""
    try:
        cache_dir = Path(".cache_tts") / "comtypes_cache"
        cache_dir.mkdir(parents=True, exist_ok=True)
        import comtypes.client  # type: ignore

        comtypes.client.gen_dir = str(cache_dir.resolve())
    except Exception:
        pass


class OfflineTTSEngine(TTSEngine):
    """100% offline TTS engine powered by the operating system's native speech synthesizer."""

    BASE_WPM = 175

    def __init__(
        self,
        voice: str = "offline-default",
        rate: str = "+0%",
        volume: str = "+0%",
    ):
        super().__init__(name="offline")
        self.voice = voice
        self.rate = rate
        self.volume = volume

    def _init_driver(self):
        """Initialize pyttsx3 driver safely (with Windows COM thread initialization)."""
        _configure_comtypes_cache()
        try:
            import pythoncom  # type: ignore
            pythoncom.CoInitialize()
        except Exception:
            pass

        try:
            import pyttsx3
        except ImportError as e:
            raise ImportError(
                "OfflineTTSEngine requires 'pyttsx3'. Install it with: pip install pyttsx3"
            ) from e

        # Clear cached engine reference so worker threads initialize COM cleanly
        try:
            if hasattr(pyttsx3, "_activeEngines"):
                pyttsx3._activeEngines.clear()
        except Exception:
            pass

        return pyttsx3.init()

    def _select_voice(self, engine: Any) -> None:
        """Select matching OS voice by ID, FriendlyName, or preset."""
        voices = engine.getProperty("voices") or []
        if not voices:
            return

        target = (self.voice or "").strip().lower()
        if not target or target in ("offline-default", "default"):
            return

        # Direct ID match
        for v in voices:
            if v.id.lower() == target:
                engine.setProperty("voice", v.id)
                return

        # Name / short alias match (e.g. 'david', 'zira', 'hazel', 'male', 'female')
        for v in voices:
            v_name = (v.name or "").lower()
            v_id = (v.id or "").lower()
            if target in v_name or target in v_id:
                engine.setProperty("voice", v.id)
                return

        # Gender keyword fallback
        if "female" in target:
            for v in voices:
                if any(k in (v.name or "").lower() for k in ("zira", "hazel", "female", "eva", "samantha")):
                    engine.setProperty("voice", v.id)
                    return
        elif "male" in target:
            for v in voices:
                if any(k in (v.name or "").lower() for k in ("david", "mark", "george", "male", "alex")):
                    engine.setProperty("voice", v.id)
                    return

    def synthesize(self, text: str, out_path: str) -> None:
        """Synthesize text offline via OS speech engine and convert to target format."""
        if not text or not text.strip():
            raise ValueError("Cannot synthesize empty text.")

        out = Path(out_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        fmt = out.suffix.lstrip(".").lower() or "mp3"

        engine = self._init_driver()
        self._select_voice(engine)

        # Configure speech rate (WPM)
        multiplier = _parse_rate_multiplier(self.rate)
        engine.setProperty("rate", int(self.BASE_WPM * multiplier))

        # Configure volume (0.0 to 1.0)
        try:
            vol_pct = float(self.volume.strip().rstrip("%"))
            engine.setProperty("volume", max(0.1, min(1.0, 1.0 + (vol_pct / 100.0))))
        except Exception:
            engine.setProperty("volume", 1.0)

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_wav = tmp.name

        try:
            engine.save_to_file(text, tmp_wav)
            engine.runAndWait()

            if not os.path.exists(tmp_wav) or os.path.getsize(tmp_wav) == 0:
                raise RuntimeError(
                    "Offline TTS produced empty audio. Note: Windows SAPI5 English voices "
                    "cannot read Devanagari script unless a Hindi OS voice pack is installed."
                )

            setup_pydub()
            seg = load_audio_segment(tmp_wav)
            if fmt == "mp3":
                seg.export(str(out), format="mp3", bitrate="192k")
            else:
                seg.export(str(out), format=fmt)
        finally:
            try:
                engine.stop()
            except Exception:
                pass
            if os.path.exists(tmp_wav):
                try:
                    os.remove(tmp_wav)
                except OSError:
                    pass

    def list_voices(self) -> List[Dict[str, Any]]:
        """List installed OS voices available to pyttsx3."""
        try:
            engine = self._init_driver()
            voices = engine.getProperty("voices") or []
            result = []
            for v in voices:
                # Extract concise label
                short = v.name.split(" - ")[0].replace("Microsoft ", "").strip()
                langs = getattr(v, "languages", []) or []
                locale = str(langs[0]) if langs else "OS"
                result.append(
                    {
                        "ShortName": v.id,
                        "FriendlyName": f"{v.name} (Offline)",
                        "DisplayName": short,
                        "Locale": locale,
                    }
                )
            if result:
                return result
        except Exception as e:
            logger.warning(f"Could not enumerate OS voices: {e}")

        return [
            {"ShortName": "offline-default", "FriendlyName": "System Default Voice (Offline)", "Locale": "OS"},
            {"ShortName": "david", "FriendlyName": "System Male Voice (Offline)", "Locale": "en-US"},
            {"ShortName": "zira", "FriendlyName": "System Female Voice (Offline)", "Locale": "en-US"},
        ]
