"""Edge TTS Engine using Microsoft Edge's high-quality online neural voices."""

import asyncio
import logging
import os
from pathlib import Path
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

import edge_tts
from narrator.engines.base import TTSEngine
from narrator.subtitles import SubtitleCue, estimate_sentence_cues

logger = logging.getLogger(__name__)

# Recommended storytelling voices
RECOMMENDED_VOICES = {
    "hi-IN-MadhurNeural": "Hindi (India) - Male, deep natural storyteller",
    "hi-IN-SwaraNeural": "Hindi (India) - Female, warm expressive narrator",
    "en-IN-NeerjaExpressiveNeural": "English (India) - Female, dramatic expressive voice",
    "en-IN-NeerjaNeural": "English (India) - Female, clear Indian accent",
    "en-IN-PrabhatNeural": "English (India) - Male, professional Indian accent",
    "en-US-AndrewMultilingualNeural": "Multilingual (Hindi + English) - Male, natural storyteller",
    "en-US-AvaMultilingualNeural": "Multilingual (Hindi + English) - Female, engaging narrator",
    "en-GB-RyanNeural": "English (UK) - Male, cinematic thriller voice",
    "en-US-GuyNeural": "English (US) - Male, deep documentary voice",
    "en-US-JennyNeural": "English (US) - Female, clear narration voice",
}


class EdgeTTSEngine(TTSEngine):
    """Engine using Microsoft Edge TTS with boundary event subtitle extraction."""

    def __init__(
        self,
        voice: str = "hi-IN-MadhurNeural",
        rate: str = "+0%",
        pitch: str = "+0Hz",
        volume: str = "+0%",
        concurrency: int = 3,
        retry_attempts: int = 3,
        retry_delay_seconds: float = 1.5,
    ):
        super().__init__(name="edge")
        self.voice = voice
        self.rate = rate
        self.pitch = pitch
        self.volume = volume
        self.concurrency = max(1, concurrency)
        self.retry_attempts = max(1, retry_attempts)
        self.retry_delay_seconds = max(0.5, retry_delay_seconds)

    async def _synthesize_async(
        self,
        text: str,
        out_path: str,
    ) -> List[SubtitleCue]:
        """Synthesize text asynchronously via edge_tts, capturing audio and boundary events."""
        out = Path(out_path)
        out.parent.mkdir(parents=True, exist_ok=True)

        communicate = edge_tts.Communicate(
            text=text,
            voice=self.voice,
            rate=self.rate,
            pitch=self.pitch,
            volume=self.volume,
        )

        cues: List[SubtitleCue] = []
        audio_bytes = bytearray()

        try:
            async for chunk in communicate.stream():
                chunk_type = chunk.get("type")
                if chunk_type == "audio":
                    audio_bytes.extend(chunk.get("data", b""))
                elif chunk_type in ("SentenceBoundary", "WordBoundary"):
                    offset_100ns = chunk.get("offset", 0)
                    duration_100ns = chunk.get("duration", 0)
                    cue_text = chunk.get("text", "").strip()

                    start_ms = offset_100ns // 10000
                    end_ms = (offset_100ns + duration_100ns) // 10000

                    if cue_text:
                        cues.append(
                            SubtitleCue(
                                start_ms=start_ms,
                                end_ms=max(start_ms + 100, end_ms),
                                text=cue_text,
                            )
                        )
        except Exception as e:
            err_msg = str(e).lower()
            if "connection" in err_msg or "socket" in err_msg or "network" in err_msg or "10013" in err_msg:
                raise ConnectionError(
                    f"Failed to connect to Microsoft Edge TTS service: {e}. Check internet connection."
                ) from e
            if "voice" in err_msg or "not found" in err_msg or "invalid" in err_msg:
                raise ValueError(
                    f"Voice '{self.voice}' may not be supported by Edge TTS: {e}"
                ) from e
            raise

        if not audio_bytes:
            raise RuntimeError(f"No audio data returned by Edge TTS for text: '{text[:50]}...'")

        out.write_bytes(audio_bytes)
        return cues

    async def _synthesize_with_retry(
        self,
        text: str,
        out_path: str,
    ) -> List[SubtitleCue]:
        """Execute synthesis with exponential backoff retry mechanism."""
        last_err: Optional[Exception] = None

        for attempt in range(1, self.retry_attempts + 1):
            try:
                return await self._synthesize_async(text, out_path)
            except Exception as e:
                last_err = e
                if attempt < self.retry_attempts:
                    backoff = self.retry_delay_seconds * (2 ** (attempt - 1))
                    logger.warning(
                        f"Synthesis attempt {attempt}/{self.retry_attempts} failed: {e}. Retrying in {backoff:.1f}s..."
                    )
                    await asyncio.sleep(backoff)
                else:
                    logger.error(f"All {self.retry_attempts} attempts failed for chunk: '{text[:40]}...'")

        raise last_err or RuntimeError("Synthesis failed after retries.")

    def synthesize(self, text: str, out_path: str) -> None:
        """Synchronously synthesize text to an audio file."""
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

        if loop.is_running():
            # If already inside an active event loop (e.g. Jupyter or Gradio), use a separate thread or runner
            import concurrent.futures

            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                pool.submit(lambda: asyncio.run(self._synthesize_with_retry(text, out_path))).result()
        else:
            loop.run_until_complete(self._synthesize_with_retry(text, out_path))

    def synthesize_chunk(
        self,
        text: str,
        out_path: str,
        sentences: Optional[List[str]] = None,
    ) -> Tuple[str, int, List[SubtitleCue]]:
        """Synthesize chunk and extract native boundary cues if available."""
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

        if loop.is_running():
            import concurrent.futures

            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                cues = pool.submit(
                    lambda: asyncio.run(self._synthesize_with_retry(text, out_path))
                ).result()
        else:
            cues = loop.run_until_complete(self._synthesize_with_retry(text, out_path))

        from narrator.audio import load_audio_segment

        seg = load_audio_segment(out_path)
        duration_ms = len(seg)

        # If engine returned boundary cues, use them; otherwise fallback to sentence estimation
        if not cues:
            s_list = sentences if sentences else [text]
            cues = estimate_sentence_cues(s_list, total_duration_ms=duration_ms, base_offset_ms=0)

        return out_path, duration_ms, cues

    async def synthesize_chunks_async(
        self,
        chunks: List[Any],
        cache_manager: Any,
        cache_dir: str,
        fmt: str = "mp3",
        progress_callback: Optional[Callable[[int, int, bool], None]] = None,
    ) -> List[Tuple[str, int, List[SubtitleCue]]]:
        """Synthesize multiple chunks concurrently using an async Semaphore."""
        semaphore = asyncio.Semaphore(self.concurrency)
        total = len(chunks)
        results: List[Optional[Tuple[str, int, List[SubtitleCue]]]] = [None] * total

        async def worker(index: int, chunk: Any) -> None:
            from narrator.cache import compute_chunk_hash

            key = compute_chunk_hash(
                text=chunk.text,
                voice=self.voice,
                rate=self.rate,
                pitch=self.pitch,
                volume=self.volume,
                engine=self.name,
                fmt=fmt,
            )

            # Check cache
            cached = cache_manager.load(key, fmt=fmt)
            if cached is not None:
                results[index] = cached
                if progress_callback:
                    progress_callback(index, total, True)
                return

            # Synthesize with semaphore
            async with semaphore:
                tmp_out = str(Path(cache_dir) / f"temp_{key}.{fmt}")
                cues = await self._synthesize_with_retry(chunk.text, tmp_out)

                from narrator.audio import load_audio_segment

                seg = load_audio_segment(tmp_out)
                duration_ms = len(seg)

                # Fallback if no cues returned
                if not cues:
                    cues = estimate_sentence_cues(
                        chunk.sentences or [chunk.text],
                        total_duration_ms=duration_ms,
                        base_offset_ms=0,
                    )

                saved_path = cache_manager.store(key, tmp_out, duration_ms, cues, fmt=fmt)
                if os.path.exists(tmp_out) and Path(tmp_out).resolve() != Path(saved_path).resolve():
                    try:
                        os.remove(tmp_out)
                    except OSError:
                        pass

                results[index] = (saved_path, duration_ms, cues)
                if progress_callback:
                    progress_callback(index, total, False)

        tasks = [worker(i, ch) for i, ch in enumerate(chunks)]
        await asyncio.gather(*tasks)

        final_results: List[Tuple[str, int, List[SubtitleCue]]] = []
        for r in results:
            if r is None:
                raise RuntimeError("Failed to synthesize one or more chunks.")
            final_results.append(r)
        return final_results

    def list_voices(self) -> List[Dict[str, Any]]:
        """List all available voices from Microsoft Edge TTS."""
        try:
            voices = asyncio.run(edge_tts.list_voices())
            return voices
        except Exception as e:
            logger.warning(f"Could not fetch online voices: {e}")
            return [
                {"ShortName": k, "FriendlyName": v, "Locale": k.split("-")[0]}
                for k, v in RECOMMENDED_VOICES.items()
            ]

