"""Parler TTS Engine for Indian languages using ai4bharat/indic-parler-tts.

Loads PyTorch and Transformers lazily so the project functions seamlessly
when only edge-tts is used. Auto-detects CUDA and provides CPU fallback with clear warnings.
"""

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from narrator.engines.base import TTSEngine
from narrator.subtitles import SubtitleCue, estimate_sentence_cues

logger = logging.getLogger(__name__)


class ParlerTTSEngine(TTSEngine):
    """Engine interface for Hugging Face Indic-Parler-TTS model."""

    DEFAULT_MODEL = "ai4bharat/indic-parler-tts"

    def __init__(
        self,
        model_id: str = DEFAULT_MODEL,
        voice_description: str = "A clear and expressive female speaker narrates a mystery story.",
        device: Optional[str] = None,
    ):
        super().__init__(name="parler")
        self.model_id = model_id
        self.voice_description = voice_description
        self.requested_device = device

        # Internal state for lazy loading
        self._model = None
        self._tokenizer = None
        self._description_tokenizer = None
        self._device = None

    def _ensure_dependencies(self) -> None:
        """Verify that torch and transformers are installed."""
        try:
            import torch  # noqa: F401
            import transformers  # noqa: F401
        except ImportError as e:
            raise ImportError(
                "ParlerTTSEngine requires PyTorch and Hugging Face Transformers.\n"
                "To enable Indic-Parler-TTS, run:\n"
                "    pip install torch transformers soundfile scipy\n"
                "If you are on a GPU server (Google Colab / Kaggle), ensure CUDA is available."
            ) from e

    def _load_model(self) -> None:
        """Lazy-load the model and tokenizer upon first synthesis call."""
        if self._model is not None:
            return

        self._ensure_dependencies()
        import torch
        from transformers import AutoTokenizer

        # Device selection and warning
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
                    "Synthesis will be significantly slower. For best results, use a GPU (e.g. Google Colab / Kaggle)."
                )

        logger.info(f"Loading Indic-Parler-TTS model '{self.model_id}' onto {self._device}...")

        try:
            # Try importing ParlerTTSForConditionalGeneration
            from transformers import ParlerTTSForConditionalGeneration

            self._model = ParlerTTSForConditionalGeneration.from_pretrained(self.model_id).to(self._device)
            self._tokenizer = AutoTokenizer.from_pretrained(self.model_id)
            self._description_tokenizer = AutoTokenizer.from_pretrained(self._model.config.text_encoder._name_or_path)
        except Exception as e:
            raise RuntimeError(
                f"Failed to load Parler-TTS model '{self.model_id}': {e}. "
                "Ensure internet access to Hugging Face or specify a local model path."
            ) from e

    def synthesize(self, text: str, out_path: str) -> None:
        """Synthesize text using Indic-Parler-TTS and export to out_path."""
        self._load_model()
        import torch

        out = Path(out_path)
        out.parent.mkdir(parents=True, exist_ok=True)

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

        # Save audio using soundfile or scipy
        try:
            import soundfile as sf
            sf.write(str(out), audio_arr, sample_rate)
        except ImportError:
            import scipy.io.wavfile as wav
            import numpy as np
            int_audio = (audio_arr * 32767).astype(np.int16)
            wav.write(str(out), sample_rate, int_audio)

    def synthesize_chunk(
        self,
        text: str,
        out_path: str,
        sentences: Optional[List[str]] = None,
    ) -> Tuple[str, int, List[SubtitleCue]]:
        """Synthesize chunk and calculate estimated subtitle cues."""
        self.synthesize(text, out_path)

        from narrator.audio import load_audio_segment

        seg = load_audio_segment(out_path)
        duration_ms = len(seg)

        s_list = sentences if sentences else [text]
        cues = estimate_sentence_cues(s_list, total_duration_ms=duration_ms, base_offset_ms=0)
        return out_path, duration_ms, cues

    def list_voices(self) -> List[Dict[str, Any]]:
        """List indicative voice description presets."""
        return [
            {
                "ShortName": "indic-parler-female",
                "FriendlyName": "Indic Parler - Expressive Storyteller (Female)",
                "Description": "A clear, warm, expressive female voice narrating a mystery tale.",
            },
            {
                "ShortName": "indic-parler-male",
                "FriendlyName": "Indic Parler - Deep Storyteller (Male)",
                "Description": "A deep, authoritative male voice narrating a dramatic thriller.",
            },
        ]

