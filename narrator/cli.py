"""Command Line Interface for Narrator TTS."""

import argparse
import logging
import os
from pathlib import Path
import sys
from typing import List, Optional

from narrator.cache import ChunkCache
from narrator.config import load_config, merge_config_with_args
from narrator.engines import EdgeTTSEngine, get_engine
from narrator.pipeline import NarrationPipeline

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("narrator")


def create_parser() -> argparse.ArgumentParser:
    """Create and configure the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="narrator",
        description="KathaVox Studio (By DevRitesh) — Production-grade TTS narration & subtitle tool for YouTube storytellers.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )

    # Core Inputs & Outputs
    parser.add_argument(
        "--input", "-i",
        type=str,
        help="Path to input script text file (.txt, UTF-8 supported).",
    )
    parser.add_argument(
        "--output", "-o",
        type=str,
        default="out/story.mp3",
        help="Path for output narration audio file (.mp3 or .wav).",
    )
    parser.add_argument(
        "--srt",
        action="store_true",
        help="Generate synchronized .srt subtitle file.",
    )
    parser.add_argument(
        "--srt-output",
        type=str,
        default=None,
        help="Custom destination path for .srt file (defaults to matching --output name).",
    )

    # Engine & Voice Options
    parser.add_argument(
        "--engine", "-e",
        type=str,
        choices=["edge", "kokoro", "gtts", "offline", "parler"],
        default=None,
        help="TTS engine: 'edge' (Microsoft Neural), 'kokoro' (local ONNX), 'gtts' (Google TTS), 'offline' (OS SAPI5/eSpeak), or 'parler' (Indic HF model).",
    )
    parser.add_argument(
        "--voice",
        type=str,
        default=None,
        help="Voice model (e.g. 'hi-IN-MadhurNeural', 'hi-IN-SwaraNeural', 'en-IN-NeerjaNeural').",
    )
    parser.add_argument(
        "--rate",
        type=str,
        default=None,
        help="Speech speed/rate adjustment (e.g. '-5%%', '+10%%').",
    )
    parser.add_argument(
        "--pitch",
        type=str,
        default=None,
        help="Pitch adjustment (e.g. '+0Hz', '-5Hz').",
    )
    parser.add_argument(
        "--volume",
        type=str,
        default=None,
        help="Volume adjustment (e.g. '+0%%', '-10%%').",
    )

    # Timing & Chunking
    parser.add_argument(
        "--sentence-pause",
        type=int,
        default=None,
        help="Silence pause between sentences within a paragraph (ms).",
    )
    parser.add_argument(
        "--paragraph-pause",
        type=int,
        default=None,
        help="Silence pause between distinct paragraphs (ms).",
    )
    parser.add_argument(
        "--max-chars",
        type=int,
        default=None,
        help="Maximum characters per chunk without splitting sentences.",
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=None,
        help="Maximum concurrent network synthesis tasks.",
    )

    # Utilities
    parser.add_argument(
        "--config", "-c",
        type=str,
        default=None,
        help="Path to YAML configuration file.",
    )
    parser.add_argument(
        "--list-voices",
        action="store_true",
        help="List available voices for the selected engine and exit.",
    )
    parser.add_argument(
        "--language",
        type=str,
        default=None,
        help="Language filter for voice listing (e.g. 'hi', 'en').",
    )
    parser.add_argument(
        "--preview",
        type=str,
        default=None,
        help="Synthesize a short preview phrase to out/preview.mp3 and exit.",
    )
    parser.add_argument(
        "--clear-cache",
        action="store_true",
        help="Clear cached chunk audio files and exit.",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable detailed debug logs.",
    )

    return parser


def handle_list_voices(engine_name: str, language_filter: Optional[str]) -> None:
    """Print available voices cleanly."""
    from narrator.config import NarratorConfig
    cfg = NarratorConfig(engine=engine_name)
    engine = get_engine(cfg)
    voices = engine.list_voices()

    print(f"\n=== Available Voices for Engine: '{engine_name.upper()}' ===")
    if not voices:
        print("No voices listed.")
        return

    count = 0
    for v in voices:
        short_name = v.get("ShortName", "")
        friendly_name = v.get("FriendlyName", "")
        locale = v.get("Locale", "")

        if language_filter:
            flt = language_filter.lower().strip()
            # Match language prefix in locale (e.g. 'hi-IN') or short_name
            if not (locale.lower().startswith(flt) or short_name.lower().startswith(flt)):
                continue

        print(f" • {short_name:<30} | {friendly_name}")
        count += 1

    print(f"\nTotal: {count} voices displayed.\n")


def handle_preview(text: str, config) -> None:
    """Synthesize a quick preview sample."""
    engine = get_engine(config)
    preview_file = "out/preview.mp3"
    Path(preview_file).parent.mkdir(parents=True, exist_ok=True)
    print(f"Generating preview with voice '{config.voice}' ({config.rate})...")
    engine.synthesize(text, preview_file)
    print(f"Preview generated successfully: {preview_file}")


def handle_clear_cache(config) -> None:
    """Purge temporary chunk cache."""
    cache = ChunkCache(config.cache_dir)
    count = cache.clear()
    print(f"Cleared {count} cached files from '{config.cache_dir}'.")


def preprocess_argv(argv: List[str]) -> List[str]:
    """Handle flags with negative values like '--rate -5%' or '--pitch -5Hz' seamlessly.

    Standard argparse treats values starting with '-' as potential flag options
    unless passed as '--rate=-5%'. This preprocessor ensures '--rate -5%' works.
    """
    flags_with_negatives = {"--rate", "--pitch", "--volume"}
    processed: List[str] = []
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg in flags_with_negatives and i + 1 < len(argv) and argv[i + 1].startswith("-"):
            processed.append(f"{arg}={argv[i + 1]}")
            i += 2
        else:
            processed.append(arg)
            i += 1
    return processed


def main(argv: Optional[List[str]] = None) -> int:
    """Main CLI entry point."""
    if argv is None:
        argv = sys.argv[1:]
    argv = preprocess_argv(argv)

    parser = create_parser()
    args = parser.parse_args(argv)

    if args.verbose:
        logger.setLevel(logging.DEBUG)

    # 1. Load base config from YAML
    config = load_config(args.config)

    # 2. Apply CLI overrides
    overrides = {
        "engine": args.engine,
        "voice": args.voice,
        "rate": args.rate,
        "pitch": args.pitch,
        "volume": args.volume,
        "sentence_pause_ms": args.sentence_pause,
        "paragraph_pause_ms": args.paragraph_pause,
        "max_chars": args.max_chars,
        "concurrency": args.concurrency,
    }
    config = merge_config_with_args(config, **overrides)

    # 3. Handle utility commands
    if args.clear_cache:
        handle_clear_cache(config)
        return 0

    if args.list_voices:
        engine_target = args.engine or config.engine
        handle_list_voices(engine_target, args.language)
        return 0

    if args.preview:
        handle_preview(args.preview, config)
        return 0

    # 4. Standard narration run
    if not args.input:
        parser.error("Missing required argument: --input <script.txt> (or use --preview / --list-voices)")

    input_path = Path(args.input)
    if not input_path.exists():
        logger.error(f"Input file not found: {args.input}")
        return 1

    try:
        script_text = input_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        try:
            script_text = input_path.read_text(encoding="utf-8-sig")
        except Exception as e:
            logger.error(f"Could not read input file '{args.input}': {e}")
            return 1

    if not script_text.strip():
        logger.error(f"Input file '{args.input}' is empty!")
        return 1

    print("\n" + "=" * 62)
    print(" 🎙️  KATHAVOX STUDIO — AI Storytelling & Subtitle Engine")
    print("     By DevRitesh")
    print("=" * 62)
    print(f" • Input Script : {args.input} ({len(script_text)} chars)")
    print(f" • Output Audio : {args.output}")
    print(f" • Subtitles SRT: {args.srt} ({args.srt_output or Path(args.output).with_suffix('.srt')})")
    print(f" • Engine       : {config.engine}")
    print(f" • Voice        : {config.voice}")
    print(f" • Speed/Rate   : {config.rate}")
    print(f" • Pauses       : Sentence={config.sentence_pause_ms}ms, Paragraph={config.paragraph_pause_ms}ms")
    print("=" * 60 + "\n")

    try:
        pipeline = NarrationPipeline(config)
        result = pipeline.process_script(
            script_text=script_text,
            output_audio_path=args.output,
            generate_srt=args.srt,
            output_srt_path=args.srt_output,
        )

        duration_sec = result.duration_ms / 1000.0
        print("\n" + "✨" * 30)
        print(" ✅ Narration generated successfully!")
        print(f" • Audio file     : {result.audio_path}")
        print(f" • Duration       : {duration_sec:.2f} seconds ({result.duration_ms} ms)")
        print(f" • Total Chunks   : {result.chunk_count} (Cached reused: {result.cached_chunks_count})")
        if result.srt_path:
            print(f" • Subtitles file : {result.srt_path} ({result.cues_count} cues)")
            print("   👉 Synchronized SRT subtitles generated!")
        print("   ✨ By DevRitesh")
        print("✨" * 30 + "\n")
        return 0

    except Exception as e:
        logger.exception(f"Narration failed: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
