"""KathaVox Studio — Professional Gradio Web UI for AI Storytelling & Subtitles.

By DevRitesh.
"""

import os
import sys
from pathlib import Path

# Ensure project root is in sys.path for direct execution
_root = str(Path(__file__).resolve().parent.parent)
if _root not in sys.path:
    sys.path.insert(0, _root)

os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")

import logging
from typing import Any, Dict, List, Optional, Tuple

import gradio as gr

from narrator.chunker import split_into_sentences
from narrator.cleaner import clean_text
from narrator.config import NarratorConfig
from narrator.engines import (
    get_available_engines,
    get_engine,
    get_voices_for_engine,
)
from narrator.pipeline import NarrationPipeline

logger = logging.getLogger(__name__)

APP_NAME = "KathaVox Studio"
APP_TAGLINE = "Pro AI Storytelling Voice & Subtitle Studio"

ENGINE_DETAILS: Dict[str, str] = {
    "edge": (
        "🟢 **Edge Neural TTS (Active):** Studio-grade Microsoft neural voices. "
        "Supports **Hindi, English & Hinglish**, native sentence timestamps, speed, pitch, and volume."
    ),
    "kokoro": (
        "🟢 **Kokoro-82M Neural (Active):** Fast local ONNX neural model (no GPU required). "
        "Supports **Hindi & English** natural narration offline after first model load."
    ),
    "gtts": (
        "🟢 **Google Speech TTS (Active):** Lightweight, reliable online synthesizer. "
        "Supports **Hindi & multiple English accents** with FFmpeg tempo control."
    ),
    "offline": (
        "🟢 **Offline System TTS (Active):** 100% local OS speech synthesis (zero internet required). "
        "Ideal for fast offline English drafts and previews."
    ),
    "parler": (
        "🟢 **Indic-Parler-TTS (Active):** Expressive AI4Bharat Hugging Face neural model "
        "supporting **Hindi & Indian languages** with prompt-styled narration."
    ),
}

SAMPLE_SCRIPTS: Dict[str, str] = {
    "hindi": """# काली हवेली का रहस्य

रात के बारह बज चुके थे। पहाड़ी रास्ते पर घना कोहरा छाया हुआ था और दूर-दूर तक कोई परिंदा भी नज़र नहीं आ रहा था।

डॉ. कबीर अपनी पुरानी जीप रोककर बाहर निकले। सामने खड़ी थी वह प्राचीन 'काली हवेली', जिसके बारे में गाँव में कई खौफनाक किस्से मशहूर थे।

जैसे ही उन्होंने हवेली का भारी लोहे का दरवाज़ा छुआ, वह भयानक चरमराहट के साथ खुद-ब-खुद खुल गया! अंदर का सन्नाटा बाहर की हवा से भी ज़्यादा डरावना था।""",
    "hinglish": """Raat ke 2 baje the, aur shehar ki sabse purani library mein sirf ek table lamp jal raha tha.

Aarav ne apni diary kholi, jisme pichle chaalis saalon ke sabse bade unsolved cases chhupe the. Suddenly, piche ke corridor se kisi ke footsteps ki aahat aayi!

Kya koi aur bhi ussi file ki talaash mein tha, ya yeh library ka apna koi dark secret tha?""",
    "english": """At precisely midnight, the fog rolled over Blackwood Pier, swallowing the harbor lights one by one.

Detective Vance adjusted his coat and stepped onto the creaking wooden planks. For twelve years, no ship had returned from Sector Nine—until tonight.

A faint Morse code signal blinked from the abandoned lighthouse ahead. Someone was still inside.""",
}

CUSTOM_CSS = """
.kv-header {
    background: linear-gradient(135deg, #1e1b4b 0%, #312e81 55%, #0f172a 100%);
    border: 1px solid rgba(129, 140, 248, 0.35);
    border-radius: 16px;
    padding: 24px 28px;
    margin-bottom: 18px;
    color: #f8fafc;
    box-shadow: 0 10px 30px rgba(15, 23, 42, 0.25);
}
.kv-header h1 {
    margin: 0 0 6px 0 !important;
    font-size: 2.0rem !important;
    font-weight: 800 !important;
    letter-spacing: -0.02em;
    color: #ffffff !important;
}
.kv-header p {
    margin: 0 0 12px 0 !important;
    color: #cbd5e1 !important;
    font-size: 1.0rem !important;
}
.kv-badges {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
}
.kv-badge {
    display: inline-block;
    background: rgba(255, 255, 255, 0.12);
    border: 1px solid rgba(255, 255, 255, 0.2);
    color: #e0e7ff;
    padding: 4px 12px;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 600;
}
.kv-engine-card {
    background: rgba(99, 102, 241, 0.08);
    border-left: 4px solid #6366f1;
    border-radius: 8px;
    padding: 10px 14px;
    margin-top: 6px;
    margin-bottom: 10px;
    font-size: 0.9rem;
}
.kv-footer {
    text-align: center;
    padding: 18px 12px 8px 12px;
    margin-top: 20px;
    border-top: 1px solid rgba(148, 163, 184, 0.25);
    font-size: 0.95rem;
    color: #64748b;
}
.kv-footer strong {
    color: #4f46e5;
    font-weight: 700;
}
"""


def _read_uploaded_script(file_input: Any) -> Optional[str]:
    """Read UTF-8 text from an uploaded Gradio file input."""
    if file_input is None:
        return None
    file_path = getattr(file_input, "name", None) or str(file_input)
    if isinstance(file_path, str) and os.path.exists(file_path):
        try:
            return Path(file_path).read_text(encoding="utf-8")
        except UnicodeDecodeError:
            return Path(file_path).read_text(encoding="utf-8-sig")
    return None


def on_engine_change(engine_choice: str) -> Tuple[Any, str]:
    """Update voice dropdown choices and engine info card when user switches TTS engine."""
    voices = get_voices_for_engine(engine_choice)
    default_voice = voices[0][1] if voices else "hi-IN-MadhurNeural"
    info_md = ENGINE_DETAILS.get(engine_choice, f"🟢 **{engine_choice.upper()}** engine active.")
    return gr.update(choices=voices, value=default_voice), info_md


def on_switch_voice(engine_choice: str, current_voice: str) -> Tuple[Any, str]:
    """Cycle to the next available voice for the currently selected TTS engine."""
    voices = get_voices_for_engine(engine_choice)
    if not voices:
        return gr.update(), "⚠️ No voices available to switch for this engine."

    voice_ids = [v[1] for v in voices]
    try:
        idx = voice_ids.index(current_voice)
        next_idx = (idx + 1) % len(voice_ids)
    except ValueError:
        next_idx = 0

    next_label, next_id = voices[next_idx]
    return gr.update(value=next_id), f"🔄 Switched voice to **{next_label}** (`{next_id}`)"


def on_preview_voice(
    engine_choice: str,
    voice_choice: str,
    speed_percent: int,
    pitch_hz: int,
    volume_percent: int,
    text_input: str,
) -> Tuple[Optional[str], str]:
    """Generate a quick 1-sentence audio sample so the user can audition a voice immediately."""
    cleaned = clean_text(text_input or "")
    sentences = split_into_sentences(cleaned) if cleaned else []

    offline_note = ""
    if engine_choice == "offline":
        # Windows/OS offline voices typically require Latin text unless a Hindi OS voice pack is installed
        first_sent = sentences[0][:220] if sentences else ""
        if first_sent and not any("\u0900" <= ch <= "\u097f" for ch in first_sent):
            sample_text = first_sent
        else:
            sample_text = "Welcome to KathaVox Studio. This is a quick offline voice preview."
            if first_sent:
                offline_note = " *(Previewed in English for OS offline voice compatibility)*"
    elif sentences:
        sample_text = sentences[0][:220]
    else:
        sample_text = "नमस्कार दोस्तों, कथावॉक्स स्टूडियो में आपका स्वागत है।"

    rate_str = f"{speed_percent:+d}%" if speed_percent != 0 else "+0%"
    pitch_str = f"{pitch_hz:+d}Hz" if pitch_hz != 0 else "+0Hz"
    vol_str = f"{volume_percent:+d}%" if volume_percent != 0 else "+0%"

    out_dir = Path("out")
    out_dir.mkdir(parents=True, exist_ok=True)
    preview_path = str(out_dir / f"preview_{engine_choice}.mp3")

    try:
        config = NarratorConfig(
            engine=engine_choice,
            voice=voice_choice,
            rate=rate_str,
            pitch=pitch_str,
            volume=vol_str,
        )
        engine = get_engine(config)
        engine.synthesize(sample_text, preview_path)
        return preview_path, (
            f"🔊 **Voice Preview Ready** — Engine: `{engine_choice.upper()}` · "
            f"Voice: `{voice_choice}` · Speed: `{rate_str}`{offline_note}"
        )
    except Exception as e:
        logger.exception("Voice preview failed")
        return None, f"❌ Preview failed for `{engine_choice}` / `{voice_choice}`: {e}"


def generate_narration(
    text_input: str,
    file_input: Any,
    engine_choice: str,
    voice_choice: str,
    output_format: str,
    speed_percent: int,
    pitch_hz: int,
    volume_percent: int,
    sentence_pause: int,
    paragraph_pause: int,
    max_chars: int,
    progress=gr.Progress(track_tqdm=False),
) -> Tuple[Optional[str], Optional[str], Optional[str], Optional[str], str]:
    """Generate full narration audio and synchronized SRT subtitles."""
    script = _read_uploaded_script(file_input) or text_input

    if not script or not script.strip():
        return None, None, None, None, "⚠️ Please enter a story script or upload a `.txt` file."

    rate_str = f"{speed_percent:+d}%" if speed_percent != 0 else "+0%"
    pitch_str = f"{pitch_hz:+d}Hz" if pitch_hz != 0 else "+0Hz"
    vol_str = f"{volume_percent:+d}%" if volume_percent != 0 else "+0%"
    fmt = (output_format or "mp3").lower().strip()

    out_dir = Path("out")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_audio = str(out_dir / f"kathavox_story.{fmt}")
    out_srt = str(out_dir / "kathavox_story.srt")

    config = NarratorConfig(
        engine=engine_choice,
        voice=voice_choice,
        rate=rate_str,
        pitch=pitch_str,
        volume=vol_str,
        sentence_pause_ms=int(sentence_pause),
        paragraph_pause_ms=int(paragraph_pause),
        max_chars=int(max_chars),
        output_format=fmt,
    )

    def _on_progress(step: int, total: int, msg: str) -> None:
        progress(step / max(1, total), desc=msg)

    try:
        progress(0.05, desc=f"Initializing {engine_choice.upper()} engine...")
        pipeline = NarrationPipeline(config)
        result = pipeline.process_script(
            script_text=script,
            output_audio_path=out_audio,
            generate_srt=True,
            output_srt_path=out_srt,
            progress_callback=_on_progress,
        )

        srt_content = ""
        if result.srt_path and os.path.exists(result.srt_path):
            srt_content = Path(result.srt_path).read_text(encoding="utf-8")

        dur_sec = result.duration_ms / 1000.0
        status = (
            f"✅ **Production Complete — {APP_NAME}**\n\n"
            f"| Metric | Details |\n"
            f"|---|---|\n"
            f"| **Engine & Voice** | `{engine_choice.upper()}` · `{voice_choice}` |\n"
            f"| **Total Duration** | `{dur_sec:.2f}s` (`{result.duration_ms} ms`) |\n"
            f"| **Chunks** | `{result.chunk_count}` total (`{result.cached_chunks_count}` from cache) |\n"
            f"| **Subtitles** | `{result.cues_count}` aligned SRT cues |\n"
            f"| **Audio Spec** | `{fmt.upper()}` · Normalized to `-16 LUFS` |"
        )

        return result.audio_path, result.audio_path, result.srt_path, srt_content, status

    except Exception as e:
        logger.exception("Gradio generation failed")
        return None, None, None, None, f"❌ **Error generating narration:** {str(e)}"


def build_app() -> gr.Blocks:
    """Build the KathaVox Studio Gradio Blocks interface."""
    engine_choices = get_available_engines(include_uninstalled=False)
    default_engine = engine_choices[0][1]
    initial_voices = get_voices_for_engine(default_engine)
    default_voice = initial_voices[0][1] if initial_voices else "hi-IN-MadhurNeural"

    with gr.Blocks(title=f"{APP_NAME} — By DevRitesh") as app:
        gr.HTML(
            f"""
            <div class="kv-header">
                <h1>🎙️ {APP_NAME}</h1>
                <p>{APP_TAGLINE} — Convert Hindi, English &amp; Hinglish scripts into broadcast-ready narration and synchronized subtitles.</p>
                <div class="kv-badges">
                    <span class="kv-badge">100% Free &amp; Open-Source</span>
                    <span class="kv-badge">Multi-Engine TTS</span>
                    <span class="kv-badge">Hindi Danda &amp; Hinglish Smart Chunker</span>
                    <span class="kv-badge">-16 LUFS Loudness</span>
                    <span class="kv-badge">Synchronized .SRT</span>
                    <span class="kv-badge">By DevRitesh</span>
                </div>
            </div>
            """
        )

        with gr.Row(equal_height=False):
            # Left column: Studio Controls & Script Editor
            with gr.Column(scale=7):
                with gr.Group():
                    with gr.Tabs():
                        with gr.Tab("✍️ Story Script Editor"):
                            text_input = gr.Textbox(
                                label="Story Script (Hindi Devanagari, English, or Hinglish)",
                                value=SAMPLE_SCRIPTS["hindi"],
                                lines=10,
                                placeholder="Paste or write your story here. Supports Hindi danda (।), dialogue quotes, and paragraphs...",
                            )
                            with gr.Row():
                                sample_hi_btn = gr.Button("🇮🇳 Load Hindi Mystery", size="sm")
                                sample_hinglish_btn = gr.Button("🌐 Load Hinglish Thriller", size="sm")
                                sample_en_btn = gr.Button("🇬🇧 Load English Noir", size="sm")

                        with gr.Tab("📁 Upload .TXT Script"):
                            file_input = gr.File(
                                label="Upload Story Script (.txt, UTF-8)",
                                file_types=[".txt"],
                            )

                with gr.Group():
                    gr.Markdown("### 🎛️ Engine & Voice Selection")
                    with gr.Row():
                        engine_choice = gr.Dropdown(
                            label="TTS Engine",
                            choices=engine_choices,
                            value=default_engine,
                            scale=3,
                        )
                        output_format = gr.Dropdown(
                            label="Export Format",
                            choices=[("MP3 (192 kbps)", "mp3"), ("WAV (Lossless)", "wav")],
                            value="mp3",
                            scale=1,
                        )

                    engine_info_box = gr.Markdown(
                        value=ENGINE_DETAILS[default_engine],
                        elem_classes=["kv-engine-card"],
                    )

                    with gr.Row():
                        voice_choice = gr.Dropdown(
                            label="Narrator Voice (Select or Switch)",
                            choices=initial_voices,
                            value=default_voice,
                            allow_custom_value=True,
                            scale=4,
                        )
                        switch_voice_btn = gr.Button("🔄 Switch Voice", variant="secondary", scale=1)
                        preview_voice_btn = gr.Button("🔊 Preview", variant="secondary", scale=1)

                with gr.Accordion("🎚️ Voice Pacing, Pitch & Pause Controls", open=False):
                    with gr.Row():
                        speed_slider = gr.Slider(
                            label="Speech Speed (%)",
                            minimum=-50,
                            maximum=50,
                            value=-5,
                            step=5,
                            info="-5% to -10% creates natural suspenseful storytelling",
                        )
                        pitch_slider = gr.Slider(
                            label="Pitch Adjustment (Hz)",
                            minimum=-20,
                            maximum=20,
                            value=0,
                            step=1,
                            info="Supported by Edge Neural TTS",
                        )
                        volume_slider = gr.Slider(
                            label="Volume Gain (%)",
                            minimum=-50,
                            maximum=50,
                            value=0,
                            step=5,
                        )

                    with gr.Row():
                        sentence_pause_slider = gr.Slider(
                            label="Sentence Pause (ms)",
                            minimum=0,
                            maximum=1500,
                            value=300,
                            step=50,
                        )
                        paragraph_pause_slider = gr.Slider(
                            label="Paragraph Pause (ms)",
                            minimum=0,
                            maximum=2500,
                            value=600,
                            step=50,
                        )
                        max_chars_slider = gr.Slider(
                            label="Max Chunk Size (chars)",
                            minimum=200,
                            maximum=1200,
                            value=600,
                            step=50,
                        )

                generate_btn = gr.Button(
                    "🚀 Generate Full Narration & Subtitles",
                    variant="primary",
                    size="lg",
                )

            # Right column: Studio Preview, Player, Subtitles & Downloads
            with gr.Column(scale=5):
                status_box = gr.Markdown(
                    value="*Ready. Select your engine and voice, then click **Preview** or **Generate**.*"
                )

                audio_player = gr.Audio(
                    label="🎧 Studio Audio Player",
                    type="filepath",
                    interactive=False,
                )

                with gr.Row():
                    download_audio_btn = gr.File(label="⬇️ Download Audio (MP3/WAV)")
                    download_srt_btn = gr.File(label="⬇️ Download Subtitles (.srt)")

                srt_preview = gr.Textbox(
                    label="📝 Synchronized SRT Subtitles Preview",
                    lines=11,
                    interactive=False,
                    placeholder="Timestamped SRT subtitles will appear here...",
                )

        # Sample script loaders
        sample_hi_btn.click(lambda: SAMPLE_SCRIPTS["hindi"], outputs=[text_input])
        sample_hinglish_btn.click(lambda: SAMPLE_SCRIPTS["hinglish"], outputs=[text_input])
        sample_en_btn.click(lambda: SAMPLE_SCRIPTS["english"], outputs=[text_input])

        # Engine & Voice switching events
        engine_choice.change(
            fn=on_engine_change,
            inputs=[engine_choice],
            outputs=[voice_choice, engine_info_box],
        )

        switch_voice_btn.click(
            fn=on_switch_voice,
            inputs=[engine_choice, voice_choice],
            outputs=[voice_choice, status_box],
        )

        preview_voice_btn.click(
            fn=on_preview_voice,
            inputs=[
                engine_choice,
                voice_choice,
                speed_slider,
                pitch_slider,
                volume_slider,
                text_input,
            ],
            outputs=[audio_player, status_box],
        )

        # Full generation event
        generate_btn.click(
            fn=generate_narration,
            inputs=[
                text_input,
                file_input,
                engine_choice,
                voice_choice,
                output_format,
                speed_slider,
                pitch_slider,
                volume_slider,
                sentence_pause_slider,
                paragraph_pause_slider,
                max_chars_slider,
            ],
            outputs=[
                audio_player,
                download_audio_btn,
                download_srt_btn,
                srt_preview,
                status_box,
            ],
        )

        gr.HTML(
            f"""
            <div class="kv-footer">
                <strong>{APP_NAME}</strong> &bull; AI Storytelling Narration &amp; Subtitle Suite &bull;
                <strong>By DevRitesh</strong>
            </div>
            """
        )

    return app


def launch(
    server_name: Optional[str] = None,
    server_port: Optional[int] = None,
    share: Optional[bool] = None,
    app_instance: Optional[gr.Blocks] = None,
) -> None:
    """Launch KathaVox Studio Gradio Web application with environment-aware deployment defaults."""
    host = server_name or os.environ.get("SERVER_NAME") or os.environ.get("GRADIO_SERVER_NAME", "0.0.0.0")
    port = server_port or int(os.environ.get("PORT") or os.environ.get("GRADIO_SERVER_PORT", "7860"))
    public_share = (
        share
        if share is not None
        else (os.environ.get("GRADIO_SHARE", "false").lower() in ("true", "1"))
    )

    app = app_instance if app_instance is not None else build_app()
    theme = gr.themes.Soft(primary_hue="indigo", secondary_hue="slate")
    display_host = "localhost" if host == "0.0.0.0" else host
    print(
        f"\n🚀 Launching {APP_NAME} (By DevRitesh) at http://{display_host}:{port} (binding {host}:{port})\n",
        flush=True,
    )
    app.launch(
        server_name=host,
        server_port=port,
        share=public_share,
        theme=theme,
        css=CUSTOM_CSS,
    )


if __name__ == "__main__":
    launch()
