"""Pipeline orchestrating script cleaning, chunking, TTS generation, merging, and subtitles."""

from dataclasses import dataclass
import logging
import os
from pathlib import Path
import time
from typing import Callable, List, Optional, Tuple

from tqdm import tqdm

from narrator.audio import merge_chunks
from narrator.cache import ChunkCache, compute_chunk_hash
from narrator.chunker import TextChunk, create_chunks
from narrator.cleaner import clean_text
from narrator.config import NarratorConfig
from narrator.engines import EdgeTTSEngine, get_engine
from narrator.engines.base import TTSEngine
from narrator.subtitles import SubtitleCue, save_srt_file

logger = logging.getLogger(__name__)


@dataclass
class NarrationResult:
    """Summary result of a narration generation pipeline run."""

    audio_path: str
    srt_path: Optional[str]
    duration_ms: int
    chunk_count: int
    cached_chunks_count: int
    cues_count: int


class NarrationPipeline:
    """End-to-end pipeline for converting storytelling scripts into narration audio and subtitles."""

    def __init__(self, config: NarratorConfig):
        self.config = config
        self.cache = ChunkCache(config.cache_dir)
        self.engine = get_engine(config)

    def process_script(
        self,
        script_text: str,
        output_audio_path: str,
        generate_srt: bool = True,
        output_srt_path: Optional[str] = None,
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
    ) -> NarrationResult:
        """Run full narration generation pipeline from text to audio and SRT.

        Args:
            script_text: Raw script text (UTF-8, English/Hindi/Hinglish).
            output_audio_path: Destination path for merged audio (.mp3 or .wav).
            generate_srt: Whether to produce an .srt subtitle file.
            output_srt_path: Optional custom path for .srt file. If None, derives from audio path.
            progress_callback: Optional callback(current_step, total_steps, message).

        Returns:
            NarrationResult containing paths and metrics.
        """
        # 1. Clean script
        logger.info("Cleaning script text...")
        if progress_callback:
            progress_callback(1, 5, "Cleaning and normalizing text...")

        cleaned = clean_text(script_text)
        if not cleaned:
            raise ValueError("Script is empty or contains no spoken text after cleaning.")

        # 2. Smart Chunking
        logger.info("Chunking script into narration segments...")
        if progress_callback:
            progress_callback(2, 5, "Chunking into sentences and paragraphs...")

        chunks = create_chunks(
            cleaned,
            max_chars=self.config.max_chars,
            min_sentences=self.config.min_sentences_per_chunk,
            max_sentences=self.config.max_sentences_per_chunk,
        )

        if not chunks:
            raise ValueError("No valid narration chunks could be generated from script.")

        logger.info(f"Created {len(chunks)} chunks across paragraphs.")

        # 3. Synthesize chunks (with caching and concurrency)
        if progress_callback:
            progress_callback(3, 5, f"Synthesizing {len(chunks)} audio chunks...")

        chunk_results, cached_count = self._synthesize_all_chunks(chunks)

        chunk_audio_paths: List[str] = [r[0] for r in chunk_results]
        chunk_cues_list: List[List[SubtitleCue]] = [r[2] for r in chunk_results]
        is_paragraph_ends = [ch.is_paragraph_end for ch in chunks]

        # 4. Merge audio chunks with pauses and loudness normalization
        logger.info("Merging audio chunks and normalizing loudness...")
        if progress_callback:
            progress_callback(4, 5, "Merging audio with pauses and normalizing loudness (-16 LUFS)...")

        merged_audio_path, chunk_offsets = merge_chunks(
            chunk_paths=chunk_audio_paths,
            is_paragraph_end_flags=is_paragraph_ends,
            sentence_pause_ms=self.config.sentence_pause_ms,
            paragraph_pause_ms=self.config.paragraph_pause_ms,
            target_lufs=self.config.target_lufs,
            output_path=output_audio_path,
            output_format=self.config.output_format,
            bitrate=self.config.bitrate,
        )

        # 5. Generate and align subtitles
        final_srt_path = None
        total_cues = 0

        if generate_srt:
            if progress_callback:
                progress_callback(5, 5, "Generating and aligning subtitles...")

            if not output_srt_path:
                audio_p = Path(output_audio_path)
                final_srt_path = str(audio_p.with_suffix(".srt"))
            else:
                final_srt_path = output_srt_path

            aligned_cues: List[SubtitleCue] = []
            for chunk_idx, cues in enumerate(chunk_cues_list):
                base_offset = chunk_offsets[chunk_idx]
                for cue in cues:
                    aligned_cues.append(cue.shift(base_offset))

            save_srt_file(aligned_cues, final_srt_path)
            total_cues = len(aligned_cues)
            logger.info(f"Saved aligned SRT subtitles to {final_srt_path} ({total_cues} cues)")

        from narrator.audio import load_audio_segment

        final_seg = load_audio_segment(merged_audio_path)
        total_dur_ms = len(final_seg)

        return NarrationResult(
            audio_path=merged_audio_path,
            srt_path=final_srt_path,
            duration_ms=total_dur_ms,
            chunk_count=len(chunks),
            cached_chunks_count=cached_count,
            cues_count=total_cues,
        )

    def _synthesize_all_chunks(
        self,
        chunks: List[TextChunk],
    ) -> Tuple[List[Tuple[str, int, List[SubtitleCue]]], int]:
        """Synthesize all chunks using engine, utilizing async concurrency if edge-tts."""
        total = len(chunks)
        cached_count = 0

        # Fast path: EdgeTTSEngine supports async concurrent batch generation
        if isinstance(self.engine, EdgeTTSEngine):
            pbar = tqdm(total=total, desc="Synthesizing chunks", unit="chunk")

            def on_progress(idx: int, tot: int, from_cache: bool) -> None:
                nonlocal cached_count
                if from_cache:
                    cached_count += 1
                pbar.update(1)

            import asyncio

            try:
                loop = asyncio.get_event_loop()
            except RuntimeError:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)

            if loop.is_running():
                import concurrent.futures

                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                    results = pool.submit(
                        lambda: asyncio.run(
                            self.engine.synthesize_chunks_async(
                                chunks=chunks,
                                cache_manager=self.cache,
                                cache_dir=self.config.cache_dir,
                                fmt=self.config.output_format,
                                progress_callback=on_progress,
                            )
                        )
                    ).result()
            else:
                results = loop.run_until_complete(
                    self.engine.synthesize_chunks_async(
                        chunks=chunks,
                        cache_manager=self.cache,
                        cache_dir=self.config.cache_dir,
                        fmt=self.config.output_format,
                        progress_callback=on_progress,
                    )
                )
            pbar.close()
            return results, cached_count

        # Generic synchronous path for other engines (e.g. Parler)
        results: List[Tuple[str, int, List[SubtitleCue]]] = []
        with tqdm(total=total, desc=f"Synthesizing ({self.engine.name})", unit="chunk") as pbar:
            for idx, chunk in enumerate(chunks):
                key = compute_chunk_hash(
                    text=chunk.text,
                    voice=getattr(self.engine, "voice", "default"),
                    rate=getattr(self.engine, "rate", "+0%"),
                    pitch=getattr(self.engine, "pitch", "+0Hz"),
                    volume=getattr(self.engine, "volume", "+0%"),
                    engine=self.engine.name,
                    fmt=self.config.output_format,
                )

                cached = self.cache.load(key, fmt=self.config.output_format)
                if cached is not None:
                    results.append(cached)
                    cached_count += 1
                else:
                    tmp_out = str(
                        Path(self.config.cache_dir) / f"temp_{key}.{self.config.output_format}"
                    )
                    _, dur_ms, cues = self.engine.synthesize_chunk(
                        chunk.text, tmp_out, chunk.sentences
                    )
                    saved_path = self.cache.store(
                        key, tmp_out, dur_ms, cues, fmt=self.config.output_format
                    )
                    if (
                        os.path.exists(tmp_out)
                        and Path(tmp_out).resolve() != Path(saved_path).resolve()
                    ):
                        try:
                            os.remove(tmp_out)
                        except OSError:
                            pass
                    results.append((saved_path, dur_ms, cues))

                pbar.update(1)

        return results, cached_count

