"""Configuration management for Narrator TTS."""

from dataclasses import asdict, dataclass, field
import os
from pathlib import Path
from typing import Any, Dict, Optional
import yaml


@dataclass
class NarratorConfig:
    """Holds configuration parameters for text processing, TTS synthesis, and audio merging."""

    engine: str = "edge"
    voice: str = "hi-IN-MadhurNeural"
    rate: str = "+0%"
    pitch: str = "+0Hz"
    volume: str = "+0%"

    sentence_pause_ms: int = 300
    paragraph_pause_ms: int = 600

    max_chars: int = 600
    min_sentences_per_chunk: int = 1
    max_sentences_per_chunk: int = 4

    concurrency: int = 3
    retry_attempts: int = 3
    retry_delay_seconds: float = 1.5

    target_lufs: float = -16.0
    output_format: str = "mp3"
    bitrate: str = "192k"
    sample_rate: int = 24000

    cache_dir: str = ".cache_tts"

    def validate(self) -> None:
        """Validate configuration values and raise ValueError if invalid."""
        if self.sentence_pause_ms < 0:
            raise ValueError("sentence_pause_ms must be non-negative")
        if self.paragraph_pause_ms < 0:
            raise ValueError("paragraph_pause_ms must be non-negative")
        if self.max_chars < 50:
            raise ValueError("max_chars must be at least 50 characters")
        if self.max_sentences_per_chunk < 1:
            raise ValueError("max_sentences_per_chunk must be >= 1")
        if self.concurrency < 1:
            raise ValueError("concurrency must be at least 1")
        if self.retry_attempts < 1:
            raise ValueError("retry_attempts must be at least 1")

        valid_engines = {"edge", "parler", "kokoro", "gtts", "offline"}
        if self.engine.lower() not in valid_engines:
            raise ValueError(f"Unknown engine '{self.engine}'. Must be one of {valid_engines}")

        valid_formats = {"mp3", "wav"}
        if self.output_format.lower() not in valid_formats:
            raise ValueError(f"Unknown output format '{self.output_format}'. Must be one of {valid_formats}")

        # Rate normalization check (e.g. -5%, +10%)
        rate_val = self.rate.strip()
        if not rate_val.endswith("%"):
            if rate_val.startswith(("+", "-")) or rate_val.isdigit():
                self.rate = f"{rate_val}%"
            else:
                raise ValueError(f"Invalid rate format '{self.rate}'. Example: '+0%', '-10%'")

        # Pitch normalization check (e.g. +0Hz, -5Hz)
        pitch_val = self.pitch.strip()
        if not pitch_val.lower().endswith("hz"):
            if pitch_val.startswith(("+", "-")) or pitch_val.isdigit():
                self.pitch = f"{pitch_val}Hz"
            else:
                raise ValueError(f"Invalid pitch format '{self.pitch}'. Example: '+0Hz', '-5Hz'")

        # Volume normalization check (e.g. +0%, -10%)
        vol_val = self.volume.strip()
        if not vol_val.endswith("%"):
            if vol_val.startswith(("+", "-")) or vol_val.isdigit():
                self.volume = f"{vol_val}%"
            else:
                raise ValueError(f"Invalid volume format '{self.volume}'. Example: '+0%', '-10%'")

    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary."""
        return asdict(self)


def load_config(config_path: Optional[str] = None) -> NarratorConfig:
    """Load configuration from a YAML file, falling back to defaults if not found.

    Args:
        config_path: Optional path to YAML config file. If None, checks default 'config.yaml'.

    Returns:
        NarratorConfig instance with validated settings.
    """
    cfg = NarratorConfig()
    target_path = Path(config_path) if config_path else Path("config.yaml")

    if target_path.exists():
        with open(target_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
            for k, v in data.items():
                if hasattr(cfg, k):
                    setattr(cfg, k, v)

    cfg.validate()
    return cfg


def merge_config_with_args(config: NarratorConfig, **kwargs: Any) -> NarratorConfig:
    """Merge an existing NarratorConfig with keyword overrides (e.g. from CLI flags).

    Args:
        config: Base configuration.
        kwargs: Overriding parameters. None values are ignored.

    Returns:
        Updated and validated NarratorConfig.
    """
    for k, v in kwargs.items():
        if v is not None and hasattr(config, k):
            setattr(config, k, v)
    config.validate()
    return config

