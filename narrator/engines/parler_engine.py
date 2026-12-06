"""Parler TTS Engine for Indian languages using ai4bharat/indic-parler-tts.

Loads PyTorch and Transformers/parler_tts lazily so the project functions seamlessly
when only lightweight engines are used. Auto-detects CUDA and provides CPU fallback with clear warnings.
"""

import logging
import os
from pathlib import Path
import tempfile
from typing import Any, Dict, List, Optional, Tuple

from narrator.audio import load_audio_segment, setup_pydub
from narrator.engines.base import TTSEngine
from narrator.subtitles import SubtitleCue, estimate_sentence_cues

logger = logging.getLogger(__name__)

PARLER_VOICES: Dict[str, Tuple[str, str]] = {
    "indic-parler-female": (
        "Indic Parler - Expressive Storyteller (Female)",
        "A clear, warm, expressive female speaker narrates a mystery story with natural pauses.",
    ),
    "indic-parler-male": (
        "Indic Parler - Deep Storyteller (Male)",
        "A deep, authoritative male speaker narrates a dramatic thriller story cleanly.",
    ),
    "indic-parler-calm": (
        "Indic Parler - Calm Documentary (Neutral)",
        "A calm, measured, studio-quality speaker narrates clearly with very clear audio.",
    ),
}


class ParlerTTSEngine(TTSEngine):
    """Engine interface for Hugging Face Indic-Parler-TTS model."""

    DEFAULT_MODEL = "ai4bharat/indic-parler-tts"

    def __init__(
        self,
        model_id: str = DEFAULT_MODEL,
        voice: str = "indic-parler-female",
        voice_description: Optional[str] = None,
        device: Optional[str] = None,
    ):
        super().__init__(name="parler")
        self.model_id = model_id
        self.voice = voice
        if voice_description:
            self.voice_description = voice_description
        else:
            self.voice_description = PARLER_VOICES.get(
                voice, PARLER_VOICES["indic-parler-female"]
            )[1]
        self.requested_device = device

        # Internal state for lazy loading
        self._model = None
        self._tokenizer = None
        self._description_tokenizer = None
        self._device = None

    def _ensure_dependencies(self) -> None:
        """Verify that torch and transformers/parler_tts are installed."""
        try:
            import torch  # noqa: F401
            import transformers  # noqa: F401
        except ImportError as e:
            raise ImportError(
                "ParlerTTSEngine requires PyTorch, Transformers, and parler-tts.\n"
                "To enable Indic-Parler-TTS, run:\n"
                "    pip install torch transformers parler-tts soundfile scipy\n"
                "For best speed, run on a GPU (e.g. Google Colab / Kaggle)."
            ) from e

    def _load_model(self) -> None:
        """Lazy-load the model and tokenizer upon first synthesis call."""
        if self._model is not None:
            return

        self._ensure_dependencies()
        import torch
        from transformers import AutoTokenizer

        if self.requested_device:
            self._device = self.requested_device
        else:
            if torch.cuda.is_available():
                self._device = "cuda:0"
                logger.info(f"ParlerTTSEngine: GPU detected ({torch.cuda.get_device_name(0)}).")
            else:
                self._device = "cpu"
                logger.warning(
                    "CUDA is not available! ParlerTTSEngine is running on CPU. "
                    "Synthesis will be significantly slower. For best results, use a GPU."
                )

        logger.info(f"Loading Indic-Parler-TTS model '{self.model_id}' onto {self._device}...")

        try:
            try:
                from parler_tts import ParlerTTSForConditionalGeneration  # type: ignore
            except ImportError:
                from transformers import ParlerTTSForConditionalGeneration  # type: ignore

            self._model = ParlerTTSForConditionalGeneration.from_pretrained(self.model_id).to(self._device)
            self._tokenizer = AutoTokenizer.from_pretrained(self.model_id)
            self._description_tokenizer = AutoTokenizer.from_pretrained(
                self._model.config.text_encoder._name_or_path
            )
        except Exception as e:
            raise RuntimeError(
                f"Failed to load Parler-TTS model '{self.model_id}': {e}. "
                "Ensure 'parler-tts' is installed and Hugging Face is reachable."
            ) from e

    def synthesize(self, text: str, out_path: str) -> None:
        """Synthesize text using Indic-Parler-TTS and export to out_path."""
        self._load_model()
        import numpy as np
        import scipy.io.wavfile as wav
        import torch

        out = Path(out_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        fmt = out.suffix.lstrip(".").lower() or "mp3"

        prompt_input_ids = self._description_tokenizer(
            self.voice_description, return_tensors="pt"
        ).input_ids.to(self._device)
        input_ids = self._tokenizer(text, return_tensors="pt").input_ids.to(self._device)

        with torch.no_grad():
            generation = self._model.generate(
                input_ids=input_ids,
                prompt_input_ids=prompt_input_ids,
            )

        audio_arr = generation.cpu().numpy().squeeze()
        sample_rate = self._model.config.sampling_rate

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_wav = tmp.name

        try:
            int_audio = (np.clip(audio_arr, -1.0, 1.0) * 32767).astype(np.int16)
            wav.write(tmp_wav, sample_rate, int_audio)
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

    def synthesize_chunk(
        self,
        text: str,
        out_path: str,
        sentences: Optional[List[str]] = None,
    ) -> Tuple[str, int, List[SubtitleCue]]:
        """Synthesize chunk and calculate estimated subtitle cues."""
        self.synthesize(text, out_path)

        seg = load_audio_segment(out_path)
        duration_ms = len(seg)

        s_list = sentences if sentences else [text]
        cues = estimate_sentence_cues(s_list, total_duration_ms=duration_ms, base_offset_ms=0)
        return out_path, duration_ms, cues

    def list_voices(self) -> List[Dict[str, Any]]:
        """List indicative voice description presets."""
        return [
            {
                "ShortName": voice_id,
                "FriendlyName": label,
                "Description": desc,
                "Locale": "hi-IN",
            }
            for voice_id, (label, desc) in PARLER_VOICES.items()
        ]
