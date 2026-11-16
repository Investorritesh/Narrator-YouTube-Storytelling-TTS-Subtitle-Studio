"""Kokoro TTS Engine stub for future integration with Kokoro-82M open-weight model."""

import logging
from typing import Any, Dict, List, Optional
from narrator.engines.base import TTSEngine

logger = logging.getLogger(__name__)


class KokoroEngine(TTSEngine):
    """Stub engine for future integration of Kokoro-82M text-to-speech.

    Kokoro is a high-performance, Apache-2.0 / open-weight 82M parameter TTS model
    designed for ultra-fast local inference.
    """

    def __init__(
        self,
        voice: str = "af_bella",
        speed: float = 1.0,
        model_path: Optional[str] = None,
    ):
        super().__init__(name="kokoro")
        self.voice = voice
        self.speed = speed
        self.model_path = model_path

    def synthesize(self, text: str, out_path: str) -> None:
        """Synthesize text using Kokoro-82M.

        Raises:
            NotImplementedError: Kokoro engine is currently a placeholder stub.
        """
        raise NotImplementedError(
            "KokoroEngine is a planned future engine stub.\n"
            "To use Kokoro when available:\n"
            "  1. Install kokoro via pip: pip install kokoro\n"
            "  2. Provide a Kokoro voice model weight file or ONNX runtime.\n"
            "Please use '--engine edge' (default) or '--engine parler' for current synthesis."
        )

    def list_voices(self) -> List[Dict[str, Any]]:
        """List planned voices for Kokoro."""
        return [
            {"ShortName": "af_bella", "FriendlyName": "Kokoro Bella (American Female)"},
            {"ShortName": "am_adam", "FriendlyName": "Kokoro Adam (American Male)"},
            {"ShortName": "bf_emma", "FriendlyName": "Kokoro Emma (British Female)"},
            {"ShortName": "bm_george", "FriendlyName": "Kokoro George (British Male)"},
        ]

