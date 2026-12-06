"""Kokoro-82M Neural TTS Engine powered by kokoro-onnx (fast CPU/local inference)."""

import logging
import os
from pathlib import Path
import re
import tempfile
from typing import Any, Dict, List, Optional, Tuple
import urllib.request

from narrator.audio import load_audio_segment, setup_pydub
from narrator.engines.base import TTSEngine

logger = logging.getLogger(__name__)

# Official lightweight int8 ONNX release assets (~88 MB model + ~27 MB voices)
MODEL_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.int8.onnx"
VOICES_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin"

KOKORO_VOICES: Dict[str, str] = {
    "hf_alpha": "Kokoro Hindi Female (Alpha) - Clear Storytelling",
    "hf_beta": "Kokoro Hindi Female (Beta) - Warm Expressive",
    "hm_omega": "Kokoro Hindi Male (Omega) - Deep Narrator",
    "hm_psi": "Kokoro Hindi Male (Psi) - Calm Narration",
    "af_heart": "Kokoro US Female (Heart) - Natural & Expressive",
    "af_bella": "Kokoro US Female (Bella) - Smooth Storyteller",
    "am_adam": "Kokoro US Male (Adam) - Deep Documentary",
    "am_michael": "Kokoro US Male (Michael) - Rich Baritone",
    "bf_emma": "Kokoro UK Female (Emma) - Refined British",
    "bm_george": "Kokoro UK Male (George) - Classic British Narrator",
}


def _parse_rate_to_speed(rate: str) -> float:
    """Convert percentage rate string (e.g. '-10%', '+15%') into Kokoro speed float."""
    try:
        val = float(rate.strip().rstrip("%"))
        return max(0.5, min(2.0, 1.0 + (val / 100.0)))
    except Exception:
        return 1.0


def _resolve_kokoro_lang(voice: str, text: str) -> str:
    """Determine phonemizer language code for Kokoro ('hi', 'en-us', 'en-gb')."""
    if re.search(r"[\u0900-\u097F]", text) or voice.startswith(("hf_", "hm_")):
        return "hi"
    if voice.startswith(("bf_", "bm_")):
        return "en-gb"
    return "en-us"


class KokoroEngine(TTSEngine):
    """Local neural TTS engine running Kokoro-82M via ONNX Runtime."""

    def __init__(
        self,
        voice: str = "hf_alpha",
        rate: str = "+0%",
        model_dir: Optional[str] = None,
    ):
        super().__init__(name="kokoro")
        self.voice = voice if voice in KOKORO_VOICES else "hf_alpha"
        self.rate = rate
        self.speed = _parse_rate_to_speed(rate)
        self.model_dir = Path(model_dir or ".cache_tts/kokoro_models")
        self._kokoro = None

    def _ensure_model_files(self) -> Tuple[str, str]:
        """Download Kokoro ONNX model and voices binary if not already cached locally."""
        self.model_dir.mkdir(parents=True, exist_ok=True)
        model_path = self.model_dir / "kokoro-v1.0.int8.onnx"
        voices_path = self.model_dir / "voices-v1.0.bin"

        for target_path, url, label in [
            (model_path, MODEL_URL, "Kokoro v1.0 ONNX model (~88 MB)"),
            (voices_path, VOICES_URL, "Kokoro voices bundle (~27 MB)"),
        ]:
            if not target_path.exists() or target_path.stat().st_size == 0:
                logger.info(f"Downloading {label} to {target_path}...")
                tmp_download = target_path.with_suffix(".tmp")
                try:
                    urllib.request.urlretrieve(url, str(tmp_download))
                    tmp_download.replace(target_path)
                except Exception as e:
                    if tmp_download.exists():
                        tmp_download.unlink()
                    raise ConnectionError(
                        f"Failed to download {label} from GitHub Releases: {e}"
                    ) from e

        return str(model_path), str(voices_path)

    def _load_engine(self):
        """Lazily initialize the Kokoro ONNX session."""
        if self._kokoro is not None:
            return self._kokoro

        try:
            from kokoro_onnx import Kokoro
        except ImportError as e:
            raise ImportError(
                "KokoroEngine requires 'kokoro-onnx'. Install it with:\n"
                "    pip install kokoro-onnx"
            ) from e

        model_path, voices_path = self._ensure_model_files()
        self._kokoro = Kokoro(model_path, voices_path)
        return self._kokoro

    def synthesize(self, text: str, out_path: str) -> None:
        """Synthesize text using Kokoro-82M ONNX and export to MP3 or WAV."""
        if not text or not text.strip():
            raise ValueError("Cannot synthesize empty text.")

        kokoro = self._load_engine()
        out = Path(out_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        fmt = out.suffix.lstrip(".").lower() or "mp3"

        lang = _resolve_kokoro_lang(self.voice, text)
        # If Devanagari text is passed with an English Kokoro voice, switch to Hindi voice automatically
        active_voice = self.voice
        if lang == "hi" and not active_voice.startswith(("hf_", "hm_")):
            active_voice = "hf_alpha"
            logger.info("Devanagari text detected; using Kokoro Hindi voice 'hf_alpha'.")

        samples, sample_rate = kokoro.create(
            text=text,
            voice=active_voice,
            speed=self.speed,
            lang=lang,
        )

        import numpy as np
        import scipy.io.wavfile as wav

        # Normalize float32 array to int16 PCM WAV
        clipped = np.clip(samples, -1.0, 1.0)
        int_samples = (clipped * 32767).astype(np.int16)

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_wav = tmp.name

        try:
            wav.write(tmp_wav, sample_rate, int_samples)
            if fmt == "wav":
                Path(tmp_wav).replace(out)
            else:
                setup_pydub()
                seg = load_audio_segment(tmp_wav)
                seg.export(str(out), format=fmt, bitrate="192k" if fmt == "mp3" else None)
        finally:
            if os.path.exists(tmp_wav):
                try:
                    os.remove(tmp_wav)
                except OSError:
                    pass

    def list_voices(self) -> List[Dict[str, Any]]:
        """List available Kokoro-82M voices."""
        return [
            {
                "ShortName": voice_id,
                "FriendlyName": desc,
                "Locale": "hi-IN" if voice_id.startswith(("hf_", "hm_")) else ("en-GB" if voice_id.startswith(("bf_", "bm_")) else "en-US"),
            }
            for voice_id, desc in KOKORO_VOICES.items()
        ]
